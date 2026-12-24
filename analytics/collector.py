"""Paginated, privacy-safe GitHub data collector across multiple accounts.

By design, this module NEVER persists or returns private repository names,
private repository URLs, commit messages, author emails, or PR/issue text.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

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
        stargazerCount
        forkCount
        defaultBranchRef {
          name
          target {
            ... on Commit {
              history(first: 1) { totalCount }
            }
          }
        }
        pullRequests { totalCount }
        issues { totalCount }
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

QUERY_REPO_COMMITS = """
query($nodeId: ID!, $cursor: String) {
  node(id: $nodeId) {
    ... on Repository {
      defaultBranchRef {
        target {
          ... on Commit {
            history(first: 100, after: $cursor) {
              pageInfo { hasNextPage endCursor }
              nodes {
                oid
                committedDate
                authoredDate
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
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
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
    """Minimal commit record — never stores commit message or author email."""

    oid: str
    committed_date: str
    authored_date: str
    is_private_repo: bool


@dataclass(frozen=True)
class WorkItemRecord:
    """Minimal PR or Issue record — never stores title, body, or URL."""

    node_id: str
    state: str
    created_at: str
    is_bot: bool
    in_fork: bool
    source: str  # "authored" or "owned_repo"


@dataclass
class LanguageByteEntry:
    name: str
    size: int
    color: str


@dataclass
class RepoRecord:
    """Privacy-safe repository record (intentionally omits name and URL)."""

    node_id: str
    is_private: bool
    is_fork: bool
    is_empty: bool
    stars: int
    forks: int
    languages: List[LanguageByteEntry] = field(default_factory=list)
    default_branch_commit_count: int = 0
    commits: List[CommitRecord] = field(default_factory=list)
    pull_requests: List[WorkItemRecord] = field(default_factory=list)
    issues: List[WorkItemRecord] = field(default_factory=list)
    commits_unavailable: bool = False
    warnings: List[str] = field(default_factory=list)


@dataclass
class AccountSnapshot:
    """Collected data and health status for a single GitHub account."""

    slot: str
    display_label: str
    is_primary: bool
    hide_handle: bool
    status: str  # "ok", "partial", "auth_failed", "unavailable"
    public_handle: Optional[str] = None  # populated ONLY when hide_handle is False
    created_at: Optional[str] = None
    scopes: List[str] = field(default_factory=list)
    accessible_repo_count: Optional[int] = None
    owned_repos: List[RepoRecord] = field(default_factory=list)
    authored_prs: List[WorkItemRecord] = field(default_factory=list)
    authored_issues: List[WorkItemRecord] = field(default_factory=list)
    calendar_days: Dict[str, int] = field(default_factory=dict)
    calendar_total_contributions: Optional[int] = None
    calendar_restricted_contributions: int = 0
    token_source: str = "missing"
    rate_limit_remaining: Optional[int] = None
    error_reason: Optional[str] = None
    warnings: List[str] = field(default_factory=list)


def _is_bot_author(author: Optional[Dict]) -> bool:
    if not author:
        return False
    typename = str(author.get("__typename") or "")
    login = str(author.get("login") or "").lower()
    return typename == "Bot" or login.endswith("[bot]") or login in {
        "dependabot",
        "renovate",
        "github-actions",
    }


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

    while has_next and cursor:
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


def _fetch_repo_commits(
    client: GitHubClient,
    repo_node_id: str,
    is_private: bool,
    blocklist: PrivacyBlocklist,
    max_pages: int = 200,
) -> Tuple[List[CommitRecord], bool, Optional[str]]:
    commits: List[CommitRecord] = []
    cursor: Optional[str] = None
    pages = 0

    while pages < max_pages:
        data, errors = client.graphql(
            QUERY_REPO_COMMITS,
            {"nodeId": repo_node_id, "cursor": cursor},
            allow_partial_errors=True,
        )
        if errors and not data.get("node"):
            return commits, True, "Partial commit history error on repository"

        node = data.get("node") or {}
        branch = node.get("defaultBranchRef")
        if not branch or not branch.get("target"):
            return commits, False, None

        history = branch["target"].get("history") or {}
        for item in history.get("nodes") or []:
            if not item or not item.get("oid"):
                continue
            oid = str(item["oid"])
            if is_private:
                blocklist.add_commit_sha(oid)
            commits.append(
                CommitRecord(
                    oid=oid,
                    committed_date=str(item.get("committedDate") or ""),
                    authored_date=str(item.get("authoredDate") or ""),
                    is_private_repo=is_private,
                )
            )

        pi = history.get("pageInfo") or {}
        pages += 1
        if not pi.get("hasNextPage") or not pi.get("endCursor"):
            break
        cursor = str(pi["endCursor"])

    if pages >= max_pages:
        return commits, False, f"Commit pagination capped at {max_pages * 100} commits"
    return commits, False, None


def _fetch_repo_work_items(
    client: GitHubClient,
    repo_node_id: str,
    query: str,
    field_name: str,
    max_pages: int = 50,
) -> List[WorkItemRecord]:
    items: List[WorkItemRecord] = []
    cursor: Optional[str] = None
    pages = 0

    while pages < max_pages:
        data, _ = client.graphql(
            query,
            {"nodeId": repo_node_id, "cursor": cursor},
        )
        conn = ((data.get("node") or {}).get(field_name)) or {}
        for raw in conn.get("nodes") or []:
            if not raw or not raw.get("id"):
                continue
            items.append(
                WorkItemRecord(
                    node_id=str(raw["id"]),
                    state=str(raw.get("state") or "UNKNOWN"),
                    created_at=str(raw.get("createdAt") or ""),
                    is_bot=_is_bot_author(raw.get("author")),
                    in_fork=False,
                    source="owned_repo",
                )
            )
        pi = conn.get("pageInfo") or {}
        pages += 1
        if not pi.get("hasNextPage") or not pi.get("endCursor"):
            break
        cursor = str(pi["endCursor"])

    return items


def _fetch_viewer_work_items(
    client: GitHubClient,
    query: str,
    field_name: str,
    max_pages: int = 50,
) -> List[WorkItemRecord]:
    items: List[WorkItemRecord] = []
    cursor: Optional[str] = None
    pages = 0

    while pages < max_pages:
        data, _ = client.graphql(query, {"cursor": cursor})
        conn = ((data.get("viewer") or {}).get(field_name)) or {}
        for raw in conn.get("nodes") or []:
            if not raw or not raw.get("id"):
                continue
            repo = raw.get("repository") or {}
            items.append(
                WorkItemRecord(
                    node_id=str(raw["id"]),
                    state=str(raw.get("state") or "UNKNOWN"),
                    created_at=str(raw.get("createdAt") or ""),
                    is_bot=False,
                    in_fork=bool(repo.get("isFork", False)),
                    source="authored",
                )
            )
        pi = conn.get("pageInfo") or {}
        pages += 1
        if not pi.get("hasNextPage") or not pi.get("endCursor"):
            break
        cursor = str(pi["endCursor"])

    return items


def _fetch_contribution_calendar(
    client: GitHubClient,
    created_at_iso: Optional[str],
    now_utc: datetime,
) -> Tuple[Dict[str, int], int, int]:
    """Fetch GitHub's native contribution calendar across account lifetime."""
    start_year = now_utc.year
    if created_at_iso:
        try:
            start_year = int(created_at_iso[:4])
        except ValueError:
            start_year = now_utc.year

    # GitHub caps contributionsCollection ranges at 1 year per query
    start_year = max(start_year, now_utc.year - 10)
    daily: Dict[str, int] = {}
    total_all = 0
    restricted_all = 0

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
        total_all += _safe_int(cal.get("totalContributions"), 0)
        restricted_all += _safe_int(cc.get("restrictedContributionsCount"), 0)
        for week in cal.get("weeks") or []:
            for day in week.get("contributionDays") or []:
                d = str(day.get("date") or "")
                c = _safe_int(day.get("contributionCount"), 0)
                if d and c > 0:
                    daily[d] = max(daily.get(d, 0), c)

    return daily, total_all, restricted_all


def collect_account(
    account: AccountConfig,
    blocklist: PrivacyBlocklist,
    auth_mode: str = "auto",
    include_repo_work_items: bool = True,
    now_utc: Optional[datetime] = None,
) -> AccountSnapshot:
    """Authenticate and collect all privacy-safe metrics for one account."""
    now = now_utc or datetime.now(tz=timezone.utc)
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
        return snap

    token = token_res.token
    blocklist.add_token(token)
    client = GitHubClient(token=token, slot=account.slot)

    # 1. Independent authentication check
    try:
        auth_data, _ = client.graphql(QUERY_VIEWER_AUTH)
    except GitHubAPIError as exc:
        snap.status = "auth_failed" if exc.is_auth_error else "unavailable"
        snap.error_reason = sanitize_message(str(exc), (token,))
        return snap

    viewer = auth_data.get("viewer") or {}
    login = str(viewer.get("login") or "")
    if not login:
        snap.status = "auth_failed"
        snap.error_reason = f"[{account.slot}] Could not resolve authenticated viewer"
        return snap

    if account.hide_handle:
        blocklist.add_secondary_handle(login)
    else:
        snap.public_handle = login

    snap.created_at = viewer.get("createdAt")
    snap.accessible_repo_count = _safe_int((viewer.get("accessible") or {}).get("totalCount"), 0)
    snap.scopes = client.get_scopes()
    if client.rate_limit.remaining is not None:
        snap.rate_limit_remaining = client.rate_limit.remaining

    # Warn if classic token lacks repo scope (cannot see private repositories)
    if snap.scopes and "repo" not in snap.scopes:
        snap.warnings.append(
            f"[{account.slot}] Token does not report 'repo' OAuth scope; private repositories may be unavailable."
        )

    had_partial_error = False

    # 2. Collect owned repositories (paginated)
    try:
        cursor: Optional[str] = None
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

                # Keep private names/URLs strictly inside the in-memory blocklist only
                if is_private:
                    blocklist.add_private_repo(owner_login, repo_name, repo_url)

                node_id = str(raw_repo["id"])
                branch_ref = raw_repo.get("defaultBranchRef")
                branch_count = 0
                if branch_ref and branch_ref.get("target"):
                    branch_count = _safe_int(
                        (branch_ref["target"].get("history") or {}).get("totalCount"), 0
                    )

                langs: List[LanguageByteEntry] = []
                if not is_fork:
                    try:
                        langs = _paginate_languages(
                            client, node_id, raw_repo.get("languages") or {}
                        )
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
                    languages=langs,
                    default_branch_commit_count=branch_count,
                )

                # Collect commit timestamps (never messages) on owned non-fork non-empty repos
                if not is_fork and not is_empty and branch_ref is not None:
                    try:
                        commits, incomplete, warn = _fetch_repo_commits(
                            client, node_id, is_private, blocklist
                        )
                        record.commits = commits
                        record.commits_unavailable = incomplete
                        if incomplete:
                            had_partial_error = True
                        if warn:
                            record.warnings.append(warn)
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
            if not pi.get("hasNextPage") or not pi.get("endCursor"):
                break
            cursor = str(pi["endCursor"])
    except GitHubAPIError as exc:
        snap.status = "unavailable"
        snap.error_reason = sanitize_message(str(exc), (token,))
        return snap

    # 3. Collect viewer-authored PRs & issues
    try:
        snap.authored_prs = _fetch_viewer_work_items(client, QUERY_VIEWER_PRS, "pullRequests")
        snap.authored_issues = _fetch_viewer_work_items(client, QUERY_VIEWER_ISSUES, "issues")
    except GitHubAPIError:
        had_partial_error = True
        snap.warnings.append(f"[{account.slot}] Authored PR/issue collection incomplete")

    # 4. Collect GitHub native contribution calendar (reconciliation reference)
    try:
        cal_days, cal_total, cal_restricted = _fetch_contribution_calendar(
            client, snap.created_at, now
        )
        snap.calendar_days = cal_days
        snap.calendar_total_contributions = cal_total
        snap.calendar_restricted_contributions = cal_restricted
    except GitHubAPIError:
        had_partial_error = True
        snap.warnings.append(f"[{account.slot}] Native contribution calendar unavailable")

    snap.rate_limit_remaining = client.rate_limit.remaining
    snap.status = "partial" if had_partial_error else "ok"
    return snap


def collect_all_accounts(
    accounts: List[AccountConfig],
    blocklist: PrivacyBlocklist,
    auth_mode: str = "auto",
    include_repo_work_items: bool = True,
    now_utc: Optional[datetime] = None,
) -> List[AccountSnapshot]:
    """Collect snapshots independently for all configured accounts."""
    now = now_utc or datetime.now(tz=timezone.utc)
    return [
        collect_account(
            account=acc,
            blocklist=blocklist,
            auth_mode=auth_mode,
            include_repo_work_items=include_repo_work_items,
            now_utc=now,
        )
        for acc in accounts
    ]
