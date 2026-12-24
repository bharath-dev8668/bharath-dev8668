"""Exhaustive, privacy-safe GitHub data collector across multiple accounts.

By design, this module NEVER persists or returns private repository names,
private repository URLs, commit messages, author emails, collaborator logins,
or PR/issue text.
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple

from .config import AccountConfig, DEFAULT_LANGUAGE_COLOR
from .github_client import GitHubAPIError, GitHubClient, resolve_token
from .privacy import PrivacyBlocklist, sanitize_message

# ---------------------------------------------------------------------------
# GraphQL Queries (minimal fields — zero messages, bodies, titles, or emails)
# ---------------------------------------------------------------------------

QUERY_VIEWER_AUTH = """
query {
  rateLimit { limit remaining resetAt }
  viewer {
    login
    createdAt
    accessible: repositories(ownerAffiliations: [OWNER, COLLABORATOR, ORGANIZATION_MEMBER]) {
      totalCount
    }
    repositoryDiscussions { totalCount }
    repositoryDiscussionComments { totalCount }
  }
}
"""

QUERY_OWNED_REPOS = """
query($cursor: String) {
  viewer {
    repositories(
      first: 100
      after: $cursor
      ownerAffiliations: [OWNER]
      orderBy: { field: PUSHED_AT, direction: DESC }
    ) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        id
        name
        url
        owner { login }
        isPrivate
        isFork
        isEmpty
        createdAt
        pushedAt
        stargazerCount
        forkCount
        watchers { totalCount }
        releases { totalCount }
        discussions { totalCount }
        pullRequests { totalCount }
        issues { totalCount }
        defaultBranchRef {
          name
          target {
            ... on Commit {
              history(first: 1) { totalCount }
            }
          }
        }
        refs(refPrefix: "refs/heads/") { totalCount }
        languages(first: 100, orderBy: { field: SIZE, direction: DESC }) {
          pageInfo { hasNextPage endCursor }
          edges {
            size
            node { name color }
          }
        }
      }
    }
  }
}
"""

QUERY_REPO_BRANCHES = """
query($nodeId: ID!, $cursor: String) {
  node(id: $nodeId) {
    ... on Repository {
      defaultBranchRef { name }
      refs(refPrefix: "refs/heads/", first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          name
          target {
            __typename
            ... on Commit {
              oid
            }
          }
        }
      }
    }
  }
}
"""

QUERY_BRANCH_COMMITS = """
query($nodeId: ID!, $branchRef: String!, $cursor: String) {
  node(id: $nodeId) {
    ... on Repository {
      ref(qualifiedName: $branchRef) {
        target {
          ... on Commit {
            history(first: 100, after: $cursor) {
              pageInfo { hasNextPage endCursor }
              nodes {
                oid
                committedDate
                authoredDate
                author {
                  user { __typename login }
                }
                committer {
                  user { __typename login }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""

QUERY_REPO_LANGUAGES = """
query($nodeId: ID!, $cursor: String) {
  node(id: $nodeId) {
    ... on Repository {
      languages(first: 100, after: $cursor, orderBy: { field: SIZE, direction: DESC }) {
        pageInfo { hasNextPage endCursor }
        edges {
          size
          node { name color }
        }
      }
    }
  }
}
"""

QUERY_REPO_PRS = """
query($nodeId: ID!, $cursor: String) {
  node(id: $nodeId) {
    ... on Repository {
      pullRequests(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          state
          createdAt
          author { __typename login }
          reviews { totalCount }
        }
      }
    }
  }
}
"""

QUERY_REPO_ISSUES = """
query($nodeId: ID!, $cursor: String) {
  node(id: $nodeId) {
    ... on Repository {
      issues(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          state
          createdAt
          author { __typename login }
        }
      }
    }
  }
}
"""

QUERY_VIEWER_PRS = """
query($cursor: String) {
  viewer {
    pullRequests(first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        id
        state
        createdAt
        repository { isFork }
        reviews { totalCount }
      }
    }
  }
}
"""

QUERY_VIEWER_ISSUES = """
query($cursor: String) {
  viewer {
    issues(first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        id
        state
        createdAt
        repository { isFork }
      }
    }
  }
}
"""

QUERY_CONTRIBUTION_CALENDAR = """
query($from: DateTime!, $to: DateTime!) {
  viewer {
    contributionsCollection(from: $from, to: $to) {
      hasAnyContributions
      hasActivityInThePast
      hasAnyRestrictedContributions
      restrictedContributionsCount
      totalCommitContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalIssueContributions
      totalRepositoryContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


# ---------------------------------------------------------------------------
# Privacy-Safe Raw Data Records
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CommitRecord:
    """Minimal commit record — never stores commit message, email, or raw login."""

    oid: str
    committed_date: str
    authored_date: str
    is_private_repo: bool
    is_default_branch: bool = True
    author_kind: str = "unlinked"  # self | other_owned_account | bot | external_human | unlinked
    committer_kind: str = "unlinked"  # self | other_owned_account | github_web_flow | bot | external_human | unlinked
    from_fork: bool = False


@dataclass(frozen=True)
class WorkItemRecord:
    """Minimal PR or Issue record — never stores title, body, or URL."""

    node_id: str
    state: str
    created_at: str
    is_bot: bool
    in_fork: bool
    source: str  # "authored" or "owned_repo"
    review_count: int = 0


@dataclass
class LanguageByteEntry:
    name: str
    size: int
    color: str


@dataclass
class RepoRecord:
    """Privacy-safe repository record (intentionally omits name, URL, and description)."""

    node_id: str
    is_private: bool
    is_fork: bool
    is_empty: bool
    stars: int
    forks: int
    watchers: int = 0
    releases: int = 0
    discussions: int = 0
    branch_count: int = 0
    created_at: str = ""
    pushed_at: str = ""
    languages: List[LanguageByteEntry] = field(default_factory=list)
    default_branch_commit_count: int = 0
    upstream_history_count: int = 0
    commits: List[CommitRecord] = field(default_factory=list)
    pull_requests: List[WorkItemRecord] = field(default_factory=list)
    issues: List[WorkItemRecord] = field(default_factory=list)
    commits_unavailable: bool = False
    warnings: List[str] = field(default_factory=list)


@dataclass
class ContributionYearData:
    """GitHub native contributionsCollection data for one calendar year."""

    year: int
    has_any_contributions: bool = False
    has_activity_in_past: bool = False
    has_any_restricted: bool = False
    restricted_count: int = 0
    commit_contributions: int = 0
    pr_contributions: int = 0
    pr_review_contributions: int = 0
    issue_contributions: int = 0
    repository_contributions: int = 0
    calendar_total: int = 0


@dataclass
class AccountSnapshot:
    """Collected data and health status for a single GitHub account."""

    slot: str
    display_label: str
    is_primary: bool
    hide_handle: bool
    status: str  # "ok", "partial", "auth_failed", "unavailable"
    public_handle: Optional[str] = None
    created_at: Optional[str] = None
    scopes: List[str] = field(default_factory=list)
    accessible_repo_count: Optional[int] = None
    authored_discussions: int = 0
    authored_discussion_comments: int = 0
    owned_repos: List[RepoRecord] = field(default_factory=list)
    authored_prs: List[WorkItemRecord] = field(default_factory=list)
    authored_issues: List[WorkItemRecord] = field(default_factory=list)
    calendar_days: Dict[str, int] = field(default_factory=dict)
    calendar_total_contributions: Optional[int] = None
    calendar_restricted_contributions: int = 0
    contribution_years: List[ContributionYearData] = field(default_factory=list)
    contribution_indexed: Optional[bool] = None  # None = API unavailable
    pr_review_contributions: int = 0
    repo_contributions: int = 0
    token_source: str = "missing"
    rate_limit_remaining: Optional[int] = None
    error_reason: Optional[str] = None
    warnings: List[str] = field(default_factory=list)


def _hash_login(login: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{login.lower()}".encode("utf-8")).hexdigest()


def _is_bot_author(author: Optional[Dict]) -> bool:
    if not author:
        return False
    typename = str(author.get("__typename") or "")
    login = str(author.get("login") or "").lower()
    return typename == "Bot" or login.endswith("[bot]") or login in {
        "dependabot",
        "renovate",
        "github-actions",
        "dependabot-preview",
        "snyk-bot",
    }


def _classify_git_actor(
    actor_block: Optional[Dict],
    owner_login_lower: str,
    owned_login_hashes: Set[str],
    salt: str,
    allow_web_flow: bool = False,
) -> str:
    user = (actor_block or {}).get("user") if actor_block else None
    if not user or not user.get("login"):
        return "unlinked"
    typename = str(user.get("__typename") or "")
    login_lower = str(user["login"]).lower()
    if allow_web_flow and login_lower == "web-flow":
        return "github_web_flow"
    if typename == "Bot" or login_lower.endswith("[bot]") or login_lower in {
        "dependabot",
        "renovate",
        "github-actions",
        "dependabot-preview",
    }:
        return "bot"
    if login_lower == owner_login_lower:
        return "self"
    if owned_login_hashes and _hash_login(login_lower, salt) in owned_login_hashes:
        return "other_owned_account"
    return "external_human"


def _safe_int(val: object, default: int = 0) -> int:
    try:
        return int(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _paginate_languages(
    client: GitHubClient,
    repo_node_id: str,
    initial: Dict,
) -> List[LanguageByteEntry]:
    entries: List[LanguageByteEntry] = []
    for edge in initial.get("edges") or []:
        node = edge.get("node") or {}
        name = str(node.get("name") or "").strip()
        size = _safe_int(edge.get("size"), 0)
        color = str(node.get("color") or DEFAULT_LANGUAGE_COLOR)
        if name and size > 0:
            entries.append(LanguageByteEntry(name=name, size=size, color=color))

    page_info = initial.get("pageInfo") or {}
    cursor = page_info.get("endCursor")
    has_next = bool(page_info.get("hasNextPage"))
    seen_cursors: Set[str] = set()

    while has_next and cursor and cursor not in seen_cursors:
        seen_cursors.add(cursor)
        data, _ = client.graphql(
            QUERY_REPO_LANGUAGES,
            {"nodeId": repo_node_id, "cursor": cursor},
        )
        lang_block = ((data.get("node") or {}).get("languages")) or {}
        for edge in lang_block.get("edges") or []:
            node = edge.get("node") or {}
            name = str(node.get("name") or "").strip()
            size = _safe_int(edge.get("size"), 0)
            color = str(node.get("color") or DEFAULT_LANGUAGE_COLOR)
            if name and size > 0:
                entries.append(LanguageByteEntry(name=name, size=size, color=color))
        pi = lang_block.get("pageInfo") or {}
        has_next = bool(pi.get("hasNextPage"))
        cursor = pi.get("endCursor")

    return entries


def _fetch_repo_branch_names(
    client: GitHubClient,
    repo_node_id: str,
) -> Tuple[Optional[str], List[str]]:
    """Exhaustively paginate all branch ref names for a repository."""
    default_branch: Optional[str] = None
    branches: List[str] = []
    cursor: Optional[str] = None
    seen_cursors: Set[str] = set()

    while True:
        data, _ = client.graphql(
            QUERY_REPO_BRANCHES,
            {"nodeId": repo_node_id, "cursor": cursor},
        )
        node = data.get("node") or {}
        if default_branch is None and node.get("defaultBranchRef"):
            default_branch = str(node["defaultBranchRef"].get("name") or "") or None
        refs_conn = node.get("refs") or {}
        for ref_node in refs_conn.get("nodes") or []:
            name = str((ref_node or {}).get("name") or "").strip()
            target = (ref_node or {}).get("target") or {}
            if name and target.get("__typename") == "Commit":
                branches.append(name)
        pi = refs_conn.get("pageInfo") or {}
        next_cursor = pi.get("endCursor")
        if not pi.get("hasNextPage") or not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(str(next_cursor))
        cursor = str(next_cursor)

    return default_branch, branches


def _fetch_branch_commits(
    client: GitHubClient,
    repo_node_id: str,
    branch_name: str,
    is_default: bool,
    is_private: bool,
    owner_login_lower: str,
    owned_login_hashes: Set[str],
    salt: str,
    blocklist: PrivacyBlocklist,
    repo_seen_oids: Dict[str, CommitRecord],
) -> Tuple[int, bool, Optional[str]]:
    """Exhaustively paginate every commit on a single branch.

    Deduplicates inside `repo_seen_oids` (preserving `is_default_branch=True`
    if a commit is reachable from both default and feature branches).
    """
    branch_ref = f"refs/heads/{branch_name}"
    cursor: Optional[str] = None
    seen_cursors: Set[str] = set()
    added_or_seen = 0

    while True:
        data, errors = client.graphql(
            QUERY_BRANCH_COMMITS,
            {"nodeId": repo_node_id, "branchRef": branch_ref, "cursor": cursor},
            allow_partial_errors=True,
        )
        if errors and not data.get("node"):
            return added_or_seen, True, "Partial commit history error on repository branch"

        node = data.get("node") or {}
        ref = node.get("ref") or {}
        target = ref.get("target") or {}
        history = target.get("history") or {}

        for item in history.get("nodes") or []:
            if not item or not item.get("oid"):
                continue
            oid = str(item["oid"])
            added_or_seen += 1
            if is_private:
                blocklist.add_commit_sha(oid)

            existing = repo_seen_oids.get(oid)
            if existing is not None:
                # Promote to default branch if discovered on default branch later
                if is_default and not existing.is_default_branch:
                    repo_seen_oids[oid] = CommitRecord(
                        oid=existing.oid,
                        committed_date=existing.committed_date,
                        authored_date=existing.authored_date,
                        is_private_repo=existing.is_private_repo,
                        is_default_branch=True,
                        author_kind=existing.author_kind,
                        committer_kind=existing.committer_kind,
                    )
                continue

            repo_seen_oids[oid] = CommitRecord(
                oid=oid,
                committed_date=str(item.get("committedDate") or ""),
                authored_date=str(item.get("authoredDate") or ""),
                is_private_repo=is_private,
                is_default_branch=is_default,
                author_kind=_classify_git_actor(
                    item.get("author"), owner_login_lower, owned_login_hashes, salt, allow_web_flow=False
                ),
                committer_kind=_classify_git_actor(
                    item.get("committer"), owner_login_lower, owned_login_hashes, salt, allow_web_flow=True
                ),
            )

        pi = history.get("pageInfo") or {}
        next_cursor = pi.get("endCursor")
        if not pi.get("hasNextPage") or not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(str(next_cursor))
        cursor = str(next_cursor)

    return added_or_seen, False, None


def _fetch_repo_commits_all_branches(
    client: GitHubClient,
    repo_node_id: str,
    default_branch_hint: Optional[str],
    is_private: bool,
    owner_login_lower: str,
    owned_login_hashes: Set[str],
    salt: str,
    blocklist: PrivacyBlocklist,
    collect_all_branches: bool = True,
) -> Tuple[List[CommitRecord], int, bool, List[str]]:
    """Collect commits across default branch (and optionally all non-default branches)."""
    warnings: List[str] = []
    repo_seen_oids: Dict[str, CommitRecord] = {}
    had_incomplete = False

    if collect_all_branches:
        default_branch, branches = _fetch_repo_branch_names(client, repo_node_id)
    else:
        default_branch = default_branch_hint
        branches = [default_branch_hint] if default_branch_hint else []

    if not default_branch:
        default_branch = default_branch_hint

    # Always traverse default branch FIRST so commits reachable from default get tagged accurately
    ordered_branches: List[str] = []
    if default_branch and default_branch in branches:
        ordered_branches.append(default_branch)
    elif default_branch:
        ordered_branches.append(default_branch)
    for br in branches:
        if br != default_branch:
            ordered_branches.append(br)

    default_count = 0
    for br in ordered_branches:
        is_def = (br == default_branch)
        cnt, incomplete, warn = _fetch_branch_commits(
            client=client,
            repo_node_id=repo_node_id,
            branch_name=br,
            is_default=is_def,
            is_private=is_private,
            owner_login_lower=owner_login_lower,
            owned_login_hashes=owned_login_hashes,
            salt=salt,
            blocklist=blocklist,
            repo_seen_oids=repo_seen_oids,
        )
        if is_def:
            default_count = cnt
        if incomplete:
            had_incomplete = True
        if warn:
            warnings.append(warn)

    return list(repo_seen_oids.values()), default_count, had_incomplete, warnings


def _fetch_repo_work_items(
    client: GitHubClient,
    repo_node_id: str,
    query: str,
    field_name: str,
) -> List[WorkItemRecord]:
    """Exhaustively paginate PRs or issues inside an owned repository."""
    items: List[WorkItemRecord] = []
    cursor: Optional[str] = None
    seen_cursors: Set[str] = set()

    while True:
        data, _ = client.graphql(query, {"nodeId": repo_node_id, "cursor": cursor})
        conn = ((data.get("node") or {}).get(field_name)) or {}
        for raw in conn.get("nodes") or []:
            if not raw or not raw.get("id"):
                continue
            reviews_obj = raw.get("reviews") or {}
            items.append(
                WorkItemRecord(
                    node_id=str(raw["id"]),
                    state=str(raw.get("state") or "UNKNOWN"),
                    created_at=str(raw.get("createdAt") or ""),
                    is_bot=_is_bot_author(raw.get("author")),
                    in_fork=False,
                    source="owned_repo",
                    review_count=_safe_int(reviews_obj.get("totalCount"), 0),
                )
            )
        pi = conn.get("pageInfo") or {}
        next_cursor = pi.get("endCursor")
        if not pi.get("hasNextPage") or not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(str(next_cursor))
        cursor = str(next_cursor)

    return items


def _fetch_viewer_work_items(
    client: GitHubClient,
    query: str,
    field_name: str,
) -> List[WorkItemRecord]:
    """Exhaustively paginate viewer-authored PRs or issues."""
    items: List[WorkItemRecord] = []
    cursor: Optional[str] = None
    seen_cursors: Set[str] = set()

    while True:
        data, _ = client.graphql(query, {"cursor": cursor})
        conn = ((data.get("viewer") or {}).get(field_name)) or {}
        for raw in conn.get("nodes") or []:
            if not raw or not raw.get("id"):
                continue
            repo = raw.get("repository") or {}
            reviews_obj = raw.get("reviews") or {}
            items.append(
                WorkItemRecord(
                    node_id=str(raw["id"]),
                    state=str(raw.get("state") or "UNKNOWN"),
                    created_at=str(raw.get("createdAt") or ""),
                    is_bot=False,
                    in_fork=bool(repo.get("isFork", False)),
                    source="authored",
                    review_count=_safe_int(reviews_obj.get("totalCount"), 0),
                )
            )
        pi = conn.get("pageInfo") or {}
        next_cursor = pi.get("endCursor")
        if not pi.get("hasNextPage") or not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(str(next_cursor))
        cursor = str(next_cursor)

    return items


def _fetch_contribution_calendar(
    client: GitHubClient,
    created_at_iso: Optional[str],
    now_utc: datetime,
) -> Tuple[Dict[str, int], int, int, List[ContributionYearData], bool, int, int]:
    """Fetch GitHub's native contribution calendar across full account lifetime."""
    start_year = now_utc.year
    if created_at_iso:
        try:
            start_year = int(created_at_iso[:4])
        except ValueError:
            start_year = now_utc.year

    daily: Dict[str, int] = {}
    total_all = 0
    restricted_all = 0
    review_all = 0
    repo_contrib_all = 0
    indexed_any = False
    year_records: List[ContributionYearData] = []

    for year in range(start_year, now_utc.year + 1):
        from_dt = f"{year}-01-01T00:00:00Z"
        to_dt = f"{year}-12-31T23:59:59Z"
        if year == now_utc.year:
            to_dt = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        data, _ = client.graphql(
            QUERY_CONTRIBUTION_CALENDAR,
            {"from": from_dt, "to": to_dt},
        )
        cc = ((data.get("viewer") or {}).get("contributionsCollection")) or {}
        cal = cc.get("contributionCalendar") or {}
        cal_total = _safe_int(cal.get("totalContributions"), 0)
        restricted = _safe_int(cc.get("restrictedContributionsCount"), 0)
        has_any = bool(cc.get("hasAnyContributions", False))
        has_past = bool(cc.get("hasActivityInThePast", False))
        has_restr = bool(cc.get("hasAnyRestrictedContributions", False))
        commit_c = _safe_int(cc.get("totalCommitContributions"), 0)
        pr_c = _safe_int(cc.get("totalPullRequestContributions"), 0)
        rev_c = _safe_int(cc.get("totalPullRequestReviewContributions"), 0)
        iss_c = _safe_int(cc.get("totalIssueContributions"), 0)
        rep_c = _safe_int(cc.get("totalRepositoryContributions"), 0)

        if has_any or has_past or cal_total > 0 or commit_c > 0 or pr_c > 0 or iss_c > 0 or rep_c > 0:
            indexed_any = True

        total_all += cal_total
        restricted_all += restricted
        review_all += rev_c
        repo_contrib_all += rep_c
        year_records.append(
            ContributionYearData(
                year=year,
                has_any_contributions=has_any,
                has_activity_in_past=has_past,
                has_any_restricted=has_restr,
                restricted_count=restricted,
                commit_contributions=commit_c,
                pr_contributions=pr_c,
                pr_review_contributions=rev_c,
                issue_contributions=iss_c,
                repository_contributions=rep_c,
                calendar_total=cal_total,
            )
        )

        for week in cal.get("weeks") or []:
            for day in week.get("contributionDays") or []:
                d = str(day.get("date") or "")
                c = _safe_int(day.get("contributionCount"), 0)
                if d and c > 0:
                    daily[d] = max(daily.get(d, 0), c)

    return daily, total_all, restricted_all, year_records, indexed_any, review_all, repo_contrib_all


def _authenticate_account(
    account: AccountConfig,
    blocklist: PrivacyBlocklist,
    auth_mode: str,
) -> Tuple[Optional[GitHubClient], Optional[Dict], AccountSnapshot]:
    """Perform independent authentication for one account slot."""
    snap = AccountSnapshot(
        slot=account.slot,
        display_label=account.display_label,
        is_primary=account.is_primary,
        hide_handle=account.hide_handle,
        status="unavailable",
    )
    if account.gh_user and account.hide_handle:
        blocklist.add_secondary_handle(account.gh_user)

    token_res = resolve_token(account, mode=auth_mode)
    snap.token_source = token_res.source
    if not token_res.token:
        snap.status = "auth_failed"
        snap.error_reason = token_res.error or f"No token found for {account.slot}"
        return None, None, snap

    token = token_res.token
    blocklist.add_token(token)
    client = GitHubClient(token=token, slot=account.slot)

    try:
        auth_data, _ = client.graphql(QUERY_VIEWER_AUTH)
    except GitHubAPIError as exc:
        snap.status = "auth_failed" if exc.is_auth_error else "unavailable"
        snap.error_reason = sanitize_message(str(exc), (token,))
        return None, None, snap

    viewer = auth_data.get("viewer") or {}
    login = str(viewer.get("login") or "")
    if not login:
        snap.status = "auth_failed"
        snap.error_reason = f"[{account.slot}] Could not resolve authenticated viewer"
        return None, None, snap

    if account.hide_handle:
        blocklist.add_secondary_handle(login)
    else:
        snap.public_handle = login

    snap.created_at = viewer.get("createdAt")
    snap.accessible_repo_count = _safe_int((viewer.get("accessible") or {}).get("totalCount"), 0)
    snap.authored_discussions = _safe_int((viewer.get("repositoryDiscussions") or {}).get("totalCount"), 0)
    snap.authored_discussion_comments = _safe_int(
        (viewer.get("repositoryDiscussionComments") or {}).get("totalCount"), 0
    )
    snap.scopes = client.get_scopes()
    if client.rate_limit.remaining is not None:
        snap.rate_limit_remaining = client.rate_limit.remaining

    if snap.scopes and "repo" not in snap.scopes:
        snap.warnings.append(
            f"[{account.slot}] Token does not report 'repo' OAuth scope; private repositories may be unavailable."
        )

    return client, viewer, snap


def _fetch_fork_authored_commits(
    client: GitHubClient,
    owner_login: str,
    repo_name: str,
    is_private: bool,
    owner_login_lower: str,
    owned_logins: Set[str],
    blocklist: PrivacyBlocklist,
) -> List[CommitRecord]:
    """Collect ONLY commits authored by the authenticated accounts inside a fork.

    Inherited upstream commits are intentionally NOT fetched or counted as personal work.
    """
    seen_oids: Set[str] = set()
    records: List[CommitRecord] = []

    for author_login in sorted(owned_logins):
        page = 1
        while True:
            path = f"repos/{owner_login}/{repo_name}/commits?author={author_login}&per_page=100&page={page}"
            try:
                batch = client.rest_get(path)
            except GitHubAPIError:
                break
            if not isinstance(batch, list) or not batch:
                break
            for item in batch:
                oid = str(item.get("sha") or "")
                if not oid or oid in seen_oids:
                    continue
                seen_oids.add(oid)
                if is_private:
                    blocklist.add_commit_sha(oid)
                c_meta = item.get("commit") or {}
                authored = str((c_meta.get("author") or {}).get("date") or "")
                committed = str((c_meta.get("committer") or {}).get("date") or authored)
                a_kind = "self" if author_login == owner_login_lower else "other_owned_account"
                comm_obj = item.get("committer") or {}
                comm_login = str(comm_obj.get("login") or "").lower()
                if comm_login == "web-flow":
                    cm_kind = "github_web_flow"
                elif comm_login == owner_login_lower:
                    cm_kind = "self"
                elif comm_login in owned_logins:
                    cm_kind = "other_owned_account"
                elif not comm_login:
                    cm_kind = "unlinked"
                else:
                    cm_kind = "external_human"
                records.append(
                    CommitRecord(
                        oid=oid,
                        committed_date=committed,
                        authored_date=authored,
                        is_private_repo=is_private,
                        is_default_branch=True,
                        author_kind=a_kind,
                        committer_kind=cm_kind,
                        from_fork=True,
                    )
                )
            if len(batch) < 100:
                break
            page += 1
    return records


def _collect_account_data(
    account: AccountConfig,
    client: GitHubClient,
    login: str,
    snap: AccountSnapshot,
    blocklist: PrivacyBlocklist,
    owned_login_hashes: Set[str],
    salt: str,
    include_repo_work_items: bool,
    collect_all_branches: bool,
    now_utc: datetime,
    owned_logins: Optional[Set[str]] = None,
) -> AccountSnapshot:
    had_partial_error = False
    login_lower = login.lower()

    # 1. Owned repositories (exhaustively paginated)
    try:
        cursor: Optional[str] = None
        seen_cursors: Set[str] = set()
        while True:
            repo_data, _ = client.graphql(QUERY_OWNED_REPOS, {"cursor": cursor})
            repos_conn = ((repo_data.get("viewer") or {}).get("repositories")) or {}
            for raw_repo in repos_conn.get("nodes") or []:
                if not raw_repo or not raw_repo.get("id"):
                    continue
                is_private = bool(raw_repo.get("isPrivate", False))
                is_fork = bool(raw_repo.get("isFork", False))
                is_empty = bool(raw_repo.get("isEmpty", False))
                owner_login = str((raw_repo.get("owner") or {}).get("login") or login)
                repo_name = str(raw_repo.get("name") or "")
                repo_url = str(raw_repo.get("url") or "")

                if is_private:
                    blocklist.add_private_repo(owner_login, repo_name, repo_url)

                node_id = str(raw_repo["id"])
                branch_ref = raw_repo.get("defaultBranchRef")
                default_branch_name = str(branch_ref["name"]) if (branch_ref and branch_ref.get("name")) else None
                raw_def_count = 0
                if branch_ref and branch_ref.get("target"):
                    raw_def_count = _safe_int(
                        (branch_ref["target"].get("history") or {}).get("totalCount"), 0
                    )

                langs: List[LanguageByteEntry] = []
                if not is_fork:
                    try:
                        langs = _paginate_languages(client, node_id, raw_repo.get("languages") or {})
                    except GitHubAPIError:
                        had_partial_error = True
                        snap.warnings.append(f"[{account.slot}] Language fetch incomplete on one repository")

                record = RepoRecord(
                    node_id=node_id,
                    is_private=is_private,
                    is_fork=is_fork,
                    is_empty=is_empty,
                    stars=_safe_int(raw_repo.get("stargazerCount"), 0),
                    forks=_safe_int(raw_repo.get("forkCount"), 0),
                    watchers=_safe_int((raw_repo.get("watchers") or {}).get("totalCount"), 0),
                    releases=_safe_int((raw_repo.get("releases") or {}).get("totalCount"), 0),
                    discussions=_safe_int((raw_repo.get("discussions") or {}).get("totalCount"), 0),
                    branch_count=_safe_int((raw_repo.get("refs") or {}).get("totalCount"), 0),
                    created_at=str(raw_repo.get("createdAt") or ""),
                    pushed_at=str(raw_repo.get("pushedAt") or ""),
                    languages=langs,
                )

                if is_fork and not is_empty and default_branch_name is not None:
                    # Keep inherited upstream history separate, while still capturing genuine own commits in forks
                    fork_own = _fetch_fork_authored_commits(
                        client=client,
                        owner_login=owner_login,
                        repo_name=repo_name,
                        is_private=is_private,
                        owner_login_lower=login_lower,
                        owned_logins=(owned_logins or {login_lower}),
                        blocklist=blocklist,
                    )
                    record.commits = fork_own
                    record.upstream_history_count = max(0, raw_def_count - len(fork_own))

                elif not is_fork and not is_empty and default_branch_name is not None:
                    try:
                        commits, def_cnt, incomplete, branch_warns = _fetch_repo_commits_all_branches(
                            client=client,
                            repo_node_id=node_id,
                            default_branch_hint=default_branch_name,
                            is_private=is_private,
                            owner_login_lower=login_lower,
                            owned_login_hashes=owned_login_hashes,
                            salt=salt,
                            blocklist=blocklist,
                            collect_all_branches=collect_all_branches,
                        )
                        record.commits = commits
                        record.default_branch_commit_count = def_cnt
                        record.commits_unavailable = incomplete
                        if incomplete:
                            had_partial_error = True
                        record.warnings.extend(branch_warns)
                    except GitHubAPIError:
                        record.commits_unavailable = True
                        had_partial_error = True
                        snap.warnings.append(f"[{account.slot}] Commit history unavailable on one repository")

                    if include_repo_work_items:
                        pr_total = _safe_int((raw_repo.get("pullRequests") or {}).get("totalCount"), 0)
                        iss_total = _safe_int((raw_repo.get("issues") or {}).get("totalCount"), 0)
                        try:
                            if pr_total > 0:
                                record.pull_requests = _fetch_repo_work_items(
                                    client, node_id, QUERY_REPO_PRS, "pullRequests"
                                )
                            if iss_total > 0:
                                record.issues = _fetch_repo_work_items(
                                    client, node_id, QUERY_REPO_ISSUES, "issues"
                                )
                        except GitHubAPIError:
                            had_partial_error = True
                            snap.warnings.append(
                                f"[{account.slot}] PR/issue fetch incomplete on one repository"
                            )

                snap.owned_repos.append(record)

            pi = repos_conn.get("pageInfo") or {}
            next_cursor = pi.get("endCursor")
            if not pi.get("hasNextPage") or not next_cursor or next_cursor in seen_cursors:
                break
            seen_cursors.add(str(next_cursor))
            cursor = str(next_cursor)
    except GitHubAPIError as exc:
        snap.status = "unavailable"
        snap.error_reason = sanitize_message(str(exc), (client.token,))
        return snap

    # 2. Viewer-authored PRs & issues (exhaustively paginated; PRs excluded from issues connection)
    try:
        snap.authored_prs = _fetch_viewer_work_items(client, QUERY_VIEWER_PRS, "pullRequests")
        snap.authored_issues = _fetch_viewer_work_items(client, QUERY_VIEWER_ISSUES, "issues")
    except GitHubAPIError:
        had_partial_error = True
        snap.warnings.append(f"[{account.slot}] Authored PR/issue collection incomplete")

    # 3. GitHub native contribution calendar (kept strictly separate from raw commits)
    try:
        (
            cal_days,
            cal_total,
            cal_restricted,
            year_records,
            indexed_any,
            review_all,
            repo_contrib_all,
        ) = _fetch_contribution_calendar(client, snap.created_at, now_utc)
        snap.calendar_days = cal_days
        snap.calendar_total_contributions = cal_total
        snap.calendar_restricted_contributions = cal_restricted
        snap.contribution_years = year_records
        snap.contribution_indexed = indexed_any
        snap.pr_review_contributions = review_all
        snap.repo_contributions = repo_contrib_all
    except GitHubAPIError:
        had_partial_error = True
        snap.contribution_indexed = None
        snap.warnings.append(f"[{account.slot}] Native contribution calendar unavailable")

    snap.rate_limit_remaining = client.rate_limit.remaining
    snap.status = "partial" if had_partial_error else "ok"
    return snap


def collect_account(
    account: AccountConfig,
    blocklist: PrivacyBlocklist,
    auth_mode: str = "auto",
    include_repo_work_items: bool = True,
    collect_all_branches: bool = True,
    now_utc: Optional[datetime] = None,
) -> AccountSnapshot:
    """Authenticate and collect all privacy-safe metrics for a single account."""
    now = now_utc or datetime.now(tz=timezone.utc)
    salt = secrets.token_hex(16)
    client, viewer, snap = _authenticate_account(account, blocklist, auth_mode)
    if client is None or viewer is None:
        return snap
    login = str(viewer.get("login") or "")
    return _collect_account_data(
        account=account,
        client=client,
        login=login,
        snap=snap,
        blocklist=blocklist,
        owned_login_hashes={_hash_login(login, salt)},
        salt=salt,
        include_repo_work_items=include_repo_work_items,
        collect_all_branches=collect_all_branches,
        now_utc=now,
    )


def collect_all_accounts(
    accounts: List[AccountConfig],
    blocklist: PrivacyBlocklist,
    auth_mode: str = "auto",
    include_repo_work_items: bool = True,
    collect_all_branches: bool = True,
    now_utc: Optional[datetime] = None,
) -> List[AccountSnapshot]:
    """Authenticate all accounts first (for salted cross-account authorship matching),
    then collect exhaustive privacy-safe snapshots independently.
    """
    now = now_utc or datetime.now(tz=timezone.utc)
    salt = secrets.token_hex(16)

    authed: List[Tuple[AccountConfig, Optional[GitHubClient], Optional[str], AccountSnapshot]] = []
    owned_login_hashes: Set[str] = set()
    owned_logins: Set[str] = set()

    for acc in accounts:
        client, viewer, snap = _authenticate_account(acc, blocklist, auth_mode)
        login = str(viewer.get("login") or "") if viewer else None
        if login:
            owned_login_hashes.add(_hash_login(login, salt))
            owned_logins.add(login.lower())
        authed.append((acc, client, login, snap))

    results: List[AccountSnapshot] = []
    for acc, client, login, snap in authed:
        if client is None or not login:
            results.append(snap)
            continue
        results.append(
            _collect_account_data(
                account=acc,
                client=client,
                login=login,
                snap=snap,
                blocklist=blocklist,
                owned_login_hashes=owned_login_hashes,
                salt=salt,
                include_repo_work_items=include_repo_work_items,
                collect_all_branches=collect_all_branches,
                now_utc=now,
                owned_logins=owned_logins,
            )
        )
    return results
