"""Pure analytics processor: deduplication, authorship attribution, contributions vs commits.

Produces strictly privacy-safe aggregated statistics ready for Midnight Aurora
SVG rendering and deterministic no-op suppression.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Dict, List, Optional, Set, Tuple

from .collector import AccountSnapshot, CommitRecord, WorkItemRecord
from .config import DEFAULT_LANGUAGE_COLOR, EngineConfig

MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass
class LanguageStat:
    name: str
    bytes: int
    percentage: float
    color: str


@dataclass
class ActivityPoint:
    label: str
    key: str
    count: int


@dataclass
class AccountSummary:
    slot: str
    display_label: str
    status: str  # "ok", "partial", "auth_failed", "unavailable"
    is_primary: bool
    public_handle: Optional[str]
    owned_non_fork_repos: Optional[int]
    public_repos: Optional[int]
    private_repos: Optional[int]
    forks_excluded: Optional[int]
    accessible_repos: Optional[int]
    commits_total: Optional[int]
    commits_default_branch: Optional[int]
    commits_self_authored: Optional[int]
    commits_other_owned: Optional[int]
    commits_external_human: Optional[int]
    commits_bot: Optional[int]
    commits_unlinked: Optional[int]
    stars: Optional[int]
    forks: Optional[int]
    watchers: Optional[int]
    releases: Optional[int]
    branches: Optional[int]
    prs_total: Optional[int]
    prs_merged: Optional[int]
    prs_authored: Optional[int]
    issues_total: Optional[int]
    active_days: Optional[int]
    contributions_total: Optional[int]
    contributions_indexed: Optional[bool]
    contributions_note: Optional[str]
    error_reason: Optional[str]


@dataclass
class HeatmapCell:
    date: str
    count: int
    level: int  # 0..4


@dataclass
class StreakStats:
    current_streak: int
    current_start: Optional[str]
    current_end: Optional[str]
    longest_streak: int
    longest_start: Optional[str]
    longest_end: Optional[str]
    active_days_total: int
    total_days_since_first: int
    most_active_year: Optional[str]
    most_active_year_count: int
    most_active_month: Optional[str]
    most_active_month_count: int
    definition: str


@dataclass
class UnifiedAnalytics:
    """Strictly aggregated, privacy-safe analytics payload."""

    reference_date: str
    updated_at_display: str
    timezone_name: str
    overall_status: str  # "ok", "partial", "unavailable"
    accounts_ok: int
    accounts_total: int

    # Commits (strictly deduplicated by SHA across ALL branches of owned non-fork repos + own authored in forks)
    total_commits: int
    total_default_branch_commits: int
    non_default_branch_commits: int
    duplicate_commits_removed: int
    commits_self_authored: int  # authored by any of the 3 authenticated accounts
    commits_external_human: int
    commits_bot: int
    commits_unlinked: int
    commits_web_flow_committed: int
    commits_direct_committed: int

    # GitHub native contributionsCollection (NEVER substituted with raw commits)
    contributions_total: Optional[int]
    contributions_indexed_accounts: int
    contributions_suppressed_accounts: int
    contributions_active_days: int
    contributions_current_streak: int
    contributions_longest_streak: int
    contributions_restricted: int
    contributions_by_year: List[ActivityPoint] = field(default_factory=list)
    contributions_by_month: List[ActivityPoint] = field(default_factory=list)
    contributions_note: str = ""
    fork_self_authored_commits: int = 0
    upstream_fork_commits_excluded: int = 0
    combined_repo_history_incl_upstream: int = 0
    fork_upstream_breakdown: List[int] = field(default_factory=list)

    # Repositories
    total_repos_non_fork: int = 0
    total_repos_owned: int = 0
    total_repos_public: int = 0
    total_repos_private: int = 0
    total_repos_forks_excluded: int = 0
    total_repos_accessible: int = 0
    total_stars: int = 0
    total_forks: int = 0
    total_watchers: int = 0
    total_releases: int = 0
    total_branches: int = 0
    total_discussions: int = 0
    repos_created_by_year: List[ActivityPoint] = field(default_factory=list)

    # Pull Requests & Issues (PRs strictly excluded from issues)
    total_prs: int = 0
    prs_open: int = 0
    prs_merged: int = 0
    prs_closed: int = 0
    prs_authored_total: int = 0
    pr_reviews_total: int = 0
    total_issues: int = 0
    issues_open: int = 0
    issues_closed: int = 0
    bot_prs_excluded: int = 0
    bot_issues_excluded: int = 0

    # Distributions & Timelines
    languages: List[LanguageStat] = field(default_factory=list)
    heatmap_start: str = ""
    heatmap_end: str = ""
    heatmap_cells: List[HeatmapCell] = field(default_factory=list)
    heatmap_total: int = 0
    daily_activity: List[ActivityPoint] = field(default_factory=list)
    weekly_activity: List[ActivityPoint] = field(default_factory=list)
    monthly_activity: List[ActivityPoint] = field(default_factory=list)
    yearly_activity: List[ActivityPoint] = field(default_factory=list)
    streak: Optional[StreakStats] = None
    accounts: List[AccountSummary] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    state_hash: str = ""


def _parse_iso_to_local_date(iso_str: str, tz: tzinfo) -> Optional[date]:
    if not iso_str:
        return None
    normalized = iso_str.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(tz).date()
    except ValueError:
        if len(normalized) >= 10:
            try:
                return date.fromisoformat(normalized[:10])
            except ValueError:
                return None
        return None


def _compute_level(count: int, max_count: int) -> int:
    if count <= 0:
        return 0
    if max_count <= 4:
        return min(count, 4)
    ratio = count / max_count
    if ratio <= 0.25:
        return 1
    if ratio <= 0.50:
        return 2
    if ratio <= 0.75:
        return 3
    return 4


def compute_streaks(
    daily_counts: Dict[str, int],
    ref_date: date,
    definition: str = (
        "Consecutive local-timezone days with ≥1 unique commit across all branches "
        "of owned non-fork repos; current streak stays active if today or yesterday is active."
    ),
) -> StreakStats:
    """Compute current/longest streaks and peak year/month from daily counts."""
    active_dates = sorted(date.fromisoformat(d) for d, c in daily_counts.items() if c > 0)
    if not active_dates:
        return StreakStats(
            current_streak=0,
            current_start=None,
            current_end=None,
            longest_streak=0,
            longest_start=None,
            longest_end=None,
            active_days_total=0,
            total_days_since_first=0,
            most_active_year=None,
            most_active_year_count=0,
            most_active_month=None,
            most_active_month_count=0,
            definition=definition,
        )

    # Longest run scan
    longest_len = 1
    longest_start = active_dates[0]
    longest_end = active_dates[0]
    run_start = active_dates[0]
    run_len = 1

    for idx in range(1, len(active_dates)):
        if active_dates[idx] == active_dates[idx - 1] + timedelta(days=1):
            run_len += 1
        else:
            if run_len > longest_len or (run_len == longest_len and active_dates[idx - 1] > longest_end):
                longest_len = run_len
                longest_start = run_start
                longest_end = active_dates[idx - 1]
            run_start = active_dates[idx]
            run_len = 1

    if run_len > longest_len or (run_len == longest_len and active_dates[-1] > longest_end):
        longest_len = run_len
        longest_start = run_start
        longest_end = active_dates[-1]

    # Current streak scan
    active_set = set(active_dates)
    if ref_date in active_set:
        end_day: Optional[date] = ref_date
    elif (ref_date - timedelta(days=1)) in active_set:
        end_day = ref_date - timedelta(days=1)
    else:
        end_day = None

    curr_len = 0
    curr_start: Optional[date] = None
    if end_day is not None:
        cursor = end_day
        while cursor in active_set:
            curr_len += 1
            curr_start = cursor
            cursor -= timedelta(days=1)

    # Peak year & month
    by_year: Dict[str, int] = {}
    by_month: Dict[str, int] = {}
    for d_str, cnt in daily_counts.items():
        if cnt <= 0 or len(d_str) < 7:
            continue
        by_year[d_str[:4]] = by_year.get(d_str[:4], 0) + cnt
        by_month[d_str[:7]] = by_month.get(d_str[:7], 0) + cnt

    peak_yr = max(by_year.items(), key=lambda kv: (kv[1], kv[0])) if by_year else (None, 0)
    peak_mo = max(by_month.items(), key=lambda kv: (kv[1], kv[0])) if by_month else (None, 0)
    peak_mo_label = None
    if peak_mo[0]:
        yy, mm = peak_mo[0].split("-")
        peak_mo_label = f"{MONTH_NAMES[int(mm) - 1]} {yy}"

    total_days = max(1, (ref_date - active_dates[0]).days + 1)
    return StreakStats(
        current_streak=curr_len,
        current_start=curr_start.isoformat() if curr_start else None,
        current_end=end_day.isoformat() if end_day else None,
        longest_streak=longest_len,
        longest_start=longest_start.isoformat(),
        longest_end=longest_end.isoformat(),
        active_days_total=len(active_dates),
        total_days_since_first=total_days,
        most_active_year=peak_yr[0],
        most_active_year_count=peak_yr[1],
        most_active_month=peak_mo_label,
        most_active_month_count=peak_mo[1],
        definition=definition,
    )


def _aggregate_languages(
    lang_bytes: Dict[str, int],
    lang_colors: Dict[str, str],
    max_languages: int,
) -> List[LanguageStat]:
    total = sum(v for v in lang_bytes.values() if v > 0)
    if total <= 0:
        return []

    ordered = sorted(
        ((name, size) for name, size in lang_bytes.items() if size > 0),
        key=lambda kv: (-kv[1], kv[0].lower()),
    )

    result: List[LanguageStat] = []
    if len(ordered) > max_languages:
        top = ordered[: max_languages - 1]
        other_bytes = sum(size for _, size in ordered[max_languages - 1 :])
        for name, size in top:
            result.append(
                LanguageStat(
                    name=name,
                    bytes=size,
                    percentage=round((size / total) * 100.0, 2),
                    color=lang_colors.get(name, DEFAULT_LANGUAGE_COLOR),
                )
            )
        if other_bytes > 0:
            result.append(
                LanguageStat(
                    name="Other",
                    bytes=other_bytes,
                    percentage=round((other_bytes / total) * 100.0, 2),
                    color="#64748B",
                )
            )
    else:
        for name, size in ordered:
            result.append(
                LanguageStat(
                    name=name,
                    bytes=size,
                    percentage=round((size / total) * 100.0, 2),
                    color=lang_colors.get(name, DEFAULT_LANGUAGE_COLOR),
                )
            )
    return result


def _compute_state_hash(analytics: UnifiedAnalytics) -> str:
    """Deterministic SHA-256 hash of semantic metrics (excludes volatile wall clock)."""
    payload = {
        "overall_status": analytics.overall_status,
        "accounts_ok": analytics.accounts_ok,
        "total_commits": analytics.total_commits,
        "total_default_branch_commits": analytics.total_default_branch_commits,
        "fork_self_authored_commits": analytics.fork_self_authored_commits,
        "upstream_fork_commits_excluded": analytics.upstream_fork_commits_excluded,
        "commits_self_authored": analytics.commits_self_authored,
        "commits_external_human": analytics.commits_external_human,
        "commits_bot": analytics.commits_bot,
        "commits_unlinked": analytics.commits_unlinked,
        "commits_web_flow_committed": analytics.commits_web_flow_committed,
        "contributions_total": analytics.contributions_total,
        "contributions_indexed_accounts": analytics.contributions_indexed_accounts,
        "total_repos_non_fork": analytics.total_repos_non_fork,
        "total_repos_public": analytics.total_repos_public,
        "total_repos_private": analytics.total_repos_private,
        "total_repos_accessible": analytics.total_repos_accessible,
        "total_stars": analytics.total_stars,
        "total_forks": analytics.total_forks,
        "total_watchers": analytics.total_watchers,
        "total_releases": analytics.total_releases,
        "total_branches": analytics.total_branches,
        "total_prs": analytics.total_prs,
        "prs_merged": analytics.prs_merged,
        "prs_open": analytics.prs_open,
        "pr_reviews_total": analytics.pr_reviews_total,
        "total_issues": analytics.total_issues,
        "languages": [(l.name, l.bytes) for l in analytics.languages],
        "streak": (
            analytics.streak.current_streak if analytics.streak else 0,
            analytics.streak.longest_streak if analytics.streak else 0,
            analytics.streak.active_days_total if analytics.streak else 0,
        ),
        "accounts": [
            (
                a.slot,
                a.status,
                a.owned_non_fork_repos,
                a.commits_total,
                a.commits_self_authored,
                a.stars,
                a.prs_total,
                a.issues_total,
                a.contributions_total,
            )
            for a in analytics.accounts
        ],
        "daily_activity": [(p.key, p.count) for p in analytics.daily_activity],
        "yearly_activity": [(p.key, p.count) for p in analytics.yearly_activity],
        "repos_created_by_year": [(p.key, p.count) for p in analytics.repos_created_by_year],
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def process_snapshots(
    snapshots: List[AccountSnapshot],
    config: EngineConfig,
) -> UnifiedAnalytics:
    """Merge, deduplicate, and aggregate snapshots from all accounts."""
    tz = config.get_tzinfo()
    now_local = datetime.now(tz=tz)
    ref_date = date.fromisoformat(config.reference_date) if config.reference_date else now_local.date()
    tz_short = "IST" if config.timezone_name == "Asia/Kolkata" else config.timezone_name
    updated_at_display = config.updated_at_override or now_local.strftime(f"%Y-%m-%d %H:%M {tz_short}")

    seen_repo_ids: Set[str] = set()
    seen_commit_oids: Dict[str, CommitRecord] = {}
    seen_pr_ids: Dict[str, Tuple[WorkItemRecord, str]] = {}
    seen_issue_ids: Dict[str, Tuple[WorkItemRecord, str]] = {}

    global_daily_commits: Dict[str, int] = {}
    global_daily_contributions: Dict[str, int] = {}
    contrib_by_year_map: Dict[str, int] = {}
    repos_created_year_map: Dict[str, int] = {}
    global_lang_bytes: Dict[str, int] = {}
    global_lang_colors: Dict[str, str] = {}

    total_repos_non_fork = 0
    total_repos_owned = 0
    total_repos_public = 0
    total_repos_private = 0
    total_repos_forks_excluded = 0
    total_repos_accessible = 0
    total_stars = 0
    total_forks = 0
    total_watchers = 0
    total_releases = 0
    total_branches = 0
    total_discussions = 0
    duplicate_commits_removed = 0
    upstream_fork_commits_excluded = 0
    fork_self_authored_commits = 0
    fork_upstream_breakdown: List[int] = []
    bot_prs_excluded = 0
    bot_issues_excluded = 0
    pr_reviews_from_prs = 0
    pr_review_contribs = 0
    prs_authored_total = 0

    contrib_indexed_accounts = 0
    contrib_suppressed_accounts = 0
    contrib_available_any = False
    contrib_total_sum = 0
    contrib_restricted_sum = 0

    account_summaries: List[AccountSummary] = []
    warnings: List[str] = []
    accounts_ok = 0
    accounts_partial = 0

    for snap in snapshots:
        warnings.extend(snap.warnings)

        if snap.status in ("auth_failed", "unavailable"):
            account_summaries.append(
                AccountSummary(
                    slot=snap.slot,
                    display_label=snap.display_label,
                    status=snap.status,
                    is_primary=snap.is_primary,
                    public_handle=snap.public_handle if not snap.hide_handle else None,
                    owned_non_fork_repos=None,
                    public_repos=None,
                    private_repos=None,
                    forks_excluded=None,
                    accessible_repos=None,
                    commits_total=None,
                    commits_default_branch=None,
                    commits_self_authored=None,
                    commits_other_owned=None,
                    commits_external_human=None,
                    commits_bot=None,
                    commits_unlinked=None,
                    stars=None,
                    forks=None,
                    watchers=None,
                    releases=None,
                    branches=None,
                    prs_total=None,
                    prs_merged=None,
                    prs_authored=None,
                    issues_total=None,
                    active_days=None,
                    contributions_total=None,
                    contributions_indexed=None,
                    contributions_note="Account unavailable",
                    error_reason=snap.error_reason,
                )
            )
            continue

        if snap.status == "ok":
            accounts_ok += 1
        else:
            accounts_partial += 1

        acc_owned_nf = 0
        acc_pub = 0
        acc_priv = 0
        acc_forks_excl = 0
        acc_stars = 0
        acc_forks = 0
        acc_watchers = 0
        acc_releases = 0
        acc_branches = 0
        acc_commits = 0
        acc_def_commits = 0
        acc_self = 0
        acc_other_owned = 0
        acc_ext = 0
        acc_bot = 0
        acc_unlinked = 0
        acc_active_dates: Set[str] = set()
        acc_pr_ids: Set[str] = set()
        acc_pr_merged_ids: Set[str] = set()
        acc_issue_ids: Set[str] = set()

        total_repos_accessible += snap.accessible_repo_count or 0
        total_discussions += snap.authored_discussions + snap.authored_discussion_comments
        pr_review_contribs += snap.pr_review_contributions

        for repo in snap.owned_repos:
            if repo.node_id in seen_repo_ids:
                continue
            seen_repo_ids.add(repo.node_id)

            total_repos_owned += 1
            if repo.is_fork:
                total_repos_forks_excluded += 1
                acc_forks_excl += 1
                upstream_fork_commits_excluded += repo.upstream_history_count
                fork_upstream_breakdown.append(repo.upstream_history_count)
                # Defense-in-depth: include ONLY genuine commits authored by our accounts inside the fork
                for c in repo.commits:
                    if not c.from_fork or c.author_kind not in ("self", "other_owned_account"):
                        continue
                    if c.oid in seen_commit_oids:
                        duplicate_commits_removed += 1
                        continue
                    seen_commit_oids[c.oid] = c
                    fork_self_authored_commits += 1
                    acc_commits += 1
                    acc_def_commits += 1
                    if c.author_kind == "self":
                        acc_self += 1
                    elif c.author_kind == "other_owned_account":
                        acc_other_owned += 1
                    local_day = _parse_iso_to_local_date(c.authored_date or c.committed_date, tz)
                    if local_day is not None:
                        key = local_day.isoformat()
                        global_daily_commits[key] = global_daily_commits.get(key, 0) + 1
                        acc_active_dates.add(key)
                continue

            total_repos_non_fork += 1
            acc_owned_nf += 1
            if repo.is_private:
                total_repos_private += 1
                acc_priv += 1
            else:
                total_repos_public += 1
                acc_pub += 1

            total_stars += repo.stars
            total_forks += repo.forks
            total_watchers += repo.watchers
            total_releases += repo.releases
            total_branches += repo.branch_count
            total_discussions += repo.discussions
            acc_stars += repo.stars
            acc_forks += repo.forks
            acc_watchers += repo.watchers
            acc_releases += repo.releases
            acc_branches += repo.branch_count

            if repo.created_at and len(repo.created_at) >= 4:
                yr = repo.created_at[:4]
                repos_created_year_map[yr] = repos_created_year_map.get(yr, 0) + 1

            for lang in repo.languages:
                global_lang_bytes[lang.name] = global_lang_bytes.get(lang.name, 0) + lang.size
                if lang.name not in global_lang_colors and lang.color:
                    global_lang_colors[lang.name] = lang.color

            for c in repo.commits:
                existing = seen_commit_oids.get(c.oid)
                if existing is not None:
                    duplicate_commits_removed += 1
                    # Keep default-branch tag if reachable from default anywhere
                    if c.is_default_branch and not existing.is_default_branch:
                        seen_commit_oids[c.oid] = CommitRecord(
                            oid=existing.oid,
                            committed_date=existing.committed_date,
                            authored_date=existing.authored_date,
                            is_private_repo=existing.is_private_repo,
                            is_default_branch=True,
                            author_kind=existing.author_kind,
                            committer_kind=existing.committer_kind,
                        )
                    continue

                seen_commit_oids[c.oid] = c
                acc_commits += 1
                if c.is_default_branch:
                    acc_def_commits += 1

                if c.author_kind == "self":
                    acc_self += 1
                elif c.author_kind == "other_owned_account":
                    acc_other_owned += 1
                elif c.author_kind == "external_human":
                    acc_ext += 1
                elif c.author_kind == "bot":
                    acc_bot += 1
                else:
                    acc_unlinked += 1

                local_day = _parse_iso_to_local_date(c.authored_date or c.committed_date, tz)
                if local_day is not None:
                    key = local_day.isoformat()
                    global_daily_commits[key] = global_daily_commits.get(key, 0) + 1
                    acc_active_dates.add(key)

            if config.include_repo_prs_in_owned_repos:
                for pr in repo.pull_requests:
                    if pr.is_bot and not config.include_bot_prs:
                        bot_prs_excluded += 1
                        continue
                    if pr.node_id not in seen_pr_ids:
                        seen_pr_ids[pr.node_id] = (pr, snap.slot)
                        acc_pr_ids.add(pr.node_id)
                        if pr.state == "MERGED":
                            acc_pr_merged_ids.add(pr.node_id)
                        pr_reviews_from_prs += pr.review_count
                for iss in repo.issues:
                    if iss.is_bot and not config.include_bot_prs:
                        bot_issues_excluded += 1
                        continue
                    if iss.node_id not in seen_issue_ids:
                        seen_issue_ids[iss.node_id] = (iss, snap.slot)
                        acc_issue_ids.add(iss.node_id)

            if repo.warnings:
                warnings.extend(repo.warnings)

        # Viewer-authored PRs & issues
        acc_authored_prs = 0
        for pr in snap.authored_prs:
            acc_authored_prs += 1
            if pr.node_id not in seen_pr_ids:
                seen_pr_ids[pr.node_id] = (pr, snap.slot)
                acc_pr_ids.add(pr.node_id)
                if pr.state == "MERGED":
                    acc_pr_merged_ids.add(pr.node_id)
                pr_reviews_from_prs += pr.review_count
        prs_authored_total += acc_authored_prs

        for iss in snap.authored_issues:
            if iss.node_id not in seen_issue_ids:
                seen_issue_ids[iss.node_id] = (iss, snap.slot)
                acc_issue_ids.add(iss.node_id)

        # Native GitHub contributionsCollection (kept STRICTLY separate from raw commits!)
        contrib_note: Optional[str] = None
        if snap.calendar_total_contributions is not None:
            contrib_available_any = True
            contrib_restricted_sum += snap.calendar_restricted_contributions
            if snap.contribution_indexed is False and acc_commits > 0:
                contrib_suppressed_accounts += 1
                contrib_note = "Graph returns 0 (unindexed/suppressed by GitHub)"
            else:
                contrib_indexed_accounts += 1
                contrib_total_sum += snap.calendar_total_contributions
                for d_str, cnt in snap.calendar_days.items():
                    global_daily_contributions[d_str] = global_daily_contributions.get(d_str, 0) + cnt
                for cy in snap.contribution_years:
                    yk = str(cy.year)
                    contrib_by_year_map[yk] = contrib_by_year_map.get(yk, 0) + cy.calendar_total
        else:
            contrib_note = "Contribution API unavailable"

        account_summaries.append(
            AccountSummary(
                slot=snap.slot,
                display_label=snap.display_label,
                status=snap.status,
                is_primary=snap.is_primary,
                public_handle=snap.public_handle if not snap.hide_handle else None,
                owned_non_fork_repos=acc_owned_nf,
                public_repos=acc_pub,
                private_repos=acc_priv,
                forks_excluded=acc_forks_excl,
                accessible_repos=snap.accessible_repo_count,
                commits_total=acc_commits,
                commits_default_branch=acc_def_commits,
                commits_self_authored=acc_self,
                commits_other_owned=acc_other_owned,
                commits_external_human=acc_ext,
                commits_bot=acc_bot,
                commits_unlinked=acc_unlinked,
                stars=acc_stars,
                forks=acc_forks,
                watchers=acc_watchers,
                releases=acc_releases,
                branches=acc_branches,
                prs_total=len(acc_pr_ids),
                prs_merged=len(acc_pr_merged_ids),
                prs_authored=acc_authored_prs,
                issues_total=len(acc_issue_ids),
                active_days=len(acc_active_dates),
                contributions_total=snap.calendar_total_contributions,
                contributions_indexed=snap.contribution_indexed,
                contributions_note=contrib_note,
                error_reason=snap.error_reason,
            )
        )

    # Combined commit authorship & committer totals (deduplicated across all repos/accounts)
    total_unique_commits = len(seen_commit_oids)
    total_default_commits = sum(1 for c in seen_commit_oids.values() if c.is_default_branch)
    non_default_commits = total_unique_commits - total_default_commits
    commits_self_authored = sum(
        1 for c in seen_commit_oids.values() if c.author_kind in ("self", "other_owned_account")
    )
    commits_external_human = sum(1 for c in seen_commit_oids.values() if c.author_kind == "external_human")
    commits_bot = sum(1 for c in seen_commit_oids.values() if c.author_kind == "bot")
    commits_unlinked = sum(1 for c in seen_commit_oids.values() if c.author_kind == "unlinked")
    commits_web_flow = sum(1 for c in seen_commit_oids.values() if c.committer_kind == "github_web_flow")
    commits_direct = total_unique_commits - commits_web_flow

    # PR / Issue state breakdown
    prs_open = sum(1 for pr, _ in seen_pr_ids.values() if pr.state == "OPEN")
    prs_merged = sum(1 for pr, _ in seen_pr_ids.values() if pr.state == "MERGED")
    prs_closed = sum(1 for pr, _ in seen_pr_ids.values() if pr.state == "CLOSED")
    issues_open = sum(1 for iss, _ in seen_issue_ids.values() if iss.state == "OPEN")
    issues_closed = sum(1 for iss, _ in seen_issue_ids.values() if iss.state == "CLOSED")

    if accounts_ok == len(snapshots) and len(snapshots) > 0:
        overall_status = "ok"
    elif accounts_ok == 0 and accounts_partial == 0:
        overall_status = "unavailable"
    else:
        overall_status = "partial"

    # Heatmap (53-week Sunday-aligned grid ending on ref_date, using deduplicated commits)
    days_since_sunday = (ref_date.weekday() + 1) % 7
    grid_start = ref_date - timedelta(days=days_since_sunday + (config.heatmap_weeks - 1) * 7)
    raw_heatmap: List[Tuple[str, int]] = []
    cursor = grid_start
    while cursor <= ref_date:
        key = cursor.isoformat()
        raw_heatmap.append((key, global_daily_commits.get(key, 0)))
        cursor += timedelta(days=1)
    max_heat = max((c for _, c in raw_heatmap), default=0)
    heatmap_cells = [HeatmapCell(date=d, count=c, level=_compute_level(c, max_heat)) for d, c in raw_heatmap]
    heatmap_total = sum(c.count for c in heatmap_cells)

    # Daily, Weekly, Monthly, Yearly commit timelines
    daily_activity: List[ActivityPoint] = []
    for offset in range(config.daily_window_days - 1, -1, -1):
        d = ref_date - timedelta(days=offset)
        key = d.isoformat()
        daily_activity.append(
            ActivityPoint(label=f"{MONTH_NAMES[d.month - 1]} {d.day}", key=key, count=global_daily_commits.get(key, 0))
        )

    current_monday = ref_date - timedelta(days=ref_date.weekday())
    weekly_activity: List[ActivityPoint] = []
    for w in range(config.weekly_window_weeks - 1, -1, -1):
        week_start = current_monday - timedelta(days=7 * w)
        week_end = min(week_start + timedelta(days=6), ref_date)
        total_w = 0
        wc = week_start
        while wc <= week_end:
            total_w += global_daily_commits.get(wc.isoformat(), 0)
            wc += timedelta(days=1)
        weekly_activity.append(
            ActivityPoint(
                label=f"{MONTH_NAMES[week_start.month - 1]} {week_start.day}",
                key=f"{week_start.isocalendar().year}-W{week_start.isocalendar().week:02d}",
                count=total_w,
            )
        )

    monthly_counts: Dict[str, int] = {}
    yearly_counts: Dict[str, int] = {}
    for d_str, cnt in global_daily_commits.items():
        if len(d_str) >= 7:
            monthly_counts[d_str[:7]] = monthly_counts.get(d_str[:7], 0) + cnt
            yearly_counts[d_str[:4]] = yearly_counts.get(d_str[:4], 0) + cnt

    monthly_activity: List[ActivityPoint] = []
    y, m = ref_date.year, ref_date.month
    months_seq: List[Tuple[int, int]] = []
    for _ in range(12):
        months_seq.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    months_seq.reverse()
    for yy, mm in months_seq:
        key = f"{yy:04d}-{mm:02d}"
        monthly_activity.append(ActivityPoint(label=MONTH_NAMES[mm - 1], key=key, count=monthly_counts.get(key, 0)))

    yearly_counts.setdefault(f"{ref_date.year:04d}", 0)
    yearly_activity = [ActivityPoint(label=yr, key=yr, count=yearly_counts[yr]) for yr in sorted(yearly_counts.keys())]

    # Separate GitHub native contributions timeline & streak
    contrib_monthly_map: Dict[str, int] = {}
    for d_str, cnt in global_daily_contributions.items():
        if len(d_str) >= 7:
            contrib_monthly_map[d_str[:7]] = contrib_monthly_map.get(d_str[:7], 0) + cnt
    contrib_by_month = [
        ActivityPoint(label=MONTH_NAMES[mm - 1], key=f"{yy:04d}-{mm:02d}", count=contrib_monthly_map.get(f"{yy:04d}-{mm:02d}", 0))
        for yy, mm in months_seq
    ]
    contrib_by_year = [
        ActivityPoint(label=yr, key=yr, count=contrib_by_year_map[yr]) for yr in sorted(contrib_by_year_map.keys())
    ]
    contrib_streak = compute_streaks(
        global_daily_contributions,
        ref_date,
        definition="Consecutive days with ≥1 indexed GitHub contribution on native contribution calendar.",
    )
    if contrib_suppressed_accounts > 0:
        contrib_note = (
            f"{contrib_indexed_accounts}/{len(snapshots)} accounts indexed by GitHub's native graph; "
            f"{contrib_suppressed_accounts} return 0 despite linked commits (never replaced with raw commits)."
        )
    elif contrib_available_any:
        contrib_note = f"All {contrib_indexed_accounts} accounts indexed by GitHub's native contribution graph."
    else:
        contrib_note = "Native GitHub contribution graph unavailable."

    repos_created_by_year = [
        ActivityPoint(label=yr, key=yr, count=repos_created_year_map[yr])
        for yr in sorted(repos_created_year_map.keys())
    ]

    languages = _aggregate_languages(global_lang_bytes, global_lang_colors, config.max_languages)
    streak = compute_streaks(global_daily_commits, ref_date)

    result = UnifiedAnalytics(
        reference_date=ref_date.isoformat(),
        updated_at_display=updated_at_display,
        timezone_name=config.timezone_name,
        overall_status=overall_status,
        accounts_ok=accounts_ok,
        accounts_total=len(snapshots),
        total_commits=total_unique_commits,
        total_default_branch_commits=total_default_commits,
        non_default_branch_commits=non_default_commits,
        duplicate_commits_removed=duplicate_commits_removed,
        commits_self_authored=commits_self_authored,
        commits_external_human=commits_external_human,
        commits_bot=commits_bot,
        commits_unlinked=commits_unlinked,
        commits_web_flow_committed=commits_web_flow,
        commits_direct_committed=commits_direct,
        fork_self_authored_commits=fork_self_authored_commits,
        upstream_fork_commits_excluded=upstream_fork_commits_excluded,
        combined_repo_history_incl_upstream=total_unique_commits + upstream_fork_commits_excluded,
        fork_upstream_breakdown=sorted(fork_upstream_breakdown, reverse=True),
        contributions_total=contrib_total_sum if contrib_available_any else None,
        contributions_indexed_accounts=contrib_indexed_accounts,
        contributions_suppressed_accounts=contrib_suppressed_accounts,
        contributions_active_days=contrib_streak.active_days_total,
        contributions_current_streak=contrib_streak.current_streak,
        contributions_longest_streak=contrib_streak.longest_streak,
        contributions_restricted=contrib_restricted_sum,
        contributions_by_year=contrib_by_year,
        contributions_by_month=contrib_by_month,
        contributions_note=contrib_note,
        total_repos_non_fork=total_repos_non_fork,
        total_repos_owned=total_repos_owned,
        total_repos_public=total_repos_public,
        total_repos_private=total_repos_private,
        total_repos_forks_excluded=total_repos_forks_excluded,
        total_repos_accessible=total_repos_accessible,
        total_stars=total_stars,
        total_forks=total_forks,
        total_watchers=total_watchers,
        total_releases=total_releases,
        total_branches=total_branches,
        total_discussions=total_discussions,
        repos_created_by_year=repos_created_by_year,
        total_prs=len(seen_pr_ids),
        prs_open=prs_open,
        prs_merged=prs_merged,
        prs_closed=prs_closed,
        prs_authored_total=prs_authored_total,
        pr_reviews_total=max(pr_reviews_from_prs, pr_review_contribs),
        total_issues=len(seen_issue_ids),
        issues_open=issues_open,
        issues_closed=issues_closed,
        bot_prs_excluded=bot_prs_excluded,
        bot_issues_excluded=bot_issues_excluded,
        languages=languages,
        heatmap_start=grid_start.isoformat(),
        heatmap_end=ref_date.isoformat(),
        heatmap_cells=heatmap_cells,
        heatmap_total=heatmap_total,
        daily_activity=daily_activity,
        weekly_activity=weekly_activity,
        monthly_activity=monthly_activity,
        yearly_activity=yearly_activity,
        streak=streak,
        accounts=account_summaries,
        warnings=warnings,
    )
    result.state_hash = _compute_state_hash(result)
    return result


def to_public_state_dict(analytics: UnifiedAnalytics) -> Dict:
    """Serialize strictly non-sensitive summary metadata for `.state.json`."""
    return {
        "schema_version": 2,
        "state_hash": analytics.state_hash,
        "overall_status": analytics.overall_status,
        "reference_date": analytics.reference_date,
        "updated_at": analytics.updated_at_display,
        "timezone": analytics.timezone_name,
        "accounts_ok": analytics.accounts_ok,
        "accounts_total": analytics.accounts_total,
        "commits": {
            "unique_all_branches": analytics.total_commits,
            "default_branch": analytics.total_default_branch_commits,
            "non_default_branch": analytics.non_default_branch_commits,
            "duplicates_removed": analytics.duplicate_commits_removed,
            "self_authored_3_accounts": analytics.commits_self_authored,
            "self_authored_in_forks": analytics.fork_self_authored_commits,
            "upstream_fork_history_excluded": analytics.upstream_fork_commits_excluded,
            "upstream_fork_breakdown": analytics.fork_upstream_breakdown,
            "combined_repo_history_incl_upstream": analytics.combined_repo_history_incl_upstream,
            "external_human": analytics.commits_external_human,
            "bot": analytics.commits_bot,
            "unlinked_email": analytics.commits_unlinked,
            "github_web_flow_committed": analytics.commits_web_flow_committed,
            "direct_git_committed": analytics.commits_direct_committed,
        },
        "github_contributions": {
            "total_indexed": analytics.contributions_total,
            "indexed_accounts": analytics.contributions_indexed_accounts,
            "suppressed_accounts": analytics.contributions_suppressed_accounts,
            "active_days": analytics.contributions_active_days,
            "current_streak": analytics.contributions_current_streak,
            "longest_streak": analytics.contributions_longest_streak,
            "restricted_count": analytics.contributions_restricted,
            "note": analytics.contributions_note,
        },
        "repositories": {
            "owned_total": analytics.total_repos_owned,
            "owned_non_fork": analytics.total_repos_non_fork,
            "public": analytics.total_repos_public,
            "private": analytics.total_repos_private,
            "forks_excluded": analytics.total_repos_forks_excluded,
            "accessible": analytics.total_repos_accessible,
            "stars": analytics.total_stars,
            "forks": analytics.total_forks,
            "watchers": analytics.total_watchers,
            "releases": analytics.total_releases,
            "branches": analytics.total_branches,
            "discussions": analytics.total_discussions,
        },
        "pull_requests": {
            "total": analytics.total_prs,
            "open": analytics.prs_open,
            "merged": analytics.prs_merged,
            "closed": analytics.prs_closed,
            "authored_total": analytics.prs_authored_total,
            "reviews_total": analytics.pr_reviews_total,
            "bot_excluded": analytics.bot_prs_excluded,
        },
        "issues": {
            "total": analytics.total_issues,
            "open": analytics.issues_open,
            "closed": analytics.issues_closed,
            "bot_excluded": analytics.bot_issues_excluded,
        },
        "streak": asdict(analytics.streak) if analytics.streak else None,
        "accounts": [
            {
                "slot": a.slot,
                "label": a.display_label,
                "status": a.status,
                "repos": a.owned_non_fork_repos,
                "public_repos": a.public_repos,
                "private_repos": a.private_repos,
                "commits_total": a.commits_total,
                "commits_self_authored": a.commits_self_authored,
                "stars": a.stars,
                "forks": a.forks,
                "prs_total": a.prs_total,
                "prs_merged": a.prs_merged,
                "issues_total": a.issues_total,
                "contributions_total": a.contributions_total,
                "contributions_indexed": a.contributions_indexed,
            }
            for a in analytics.accounts
        ],
    }
