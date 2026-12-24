"""Pure analytics processor: deduplication, aggregation, streaks, and hashing.

Produces strictly privacy-safe aggregated statistics ready for SVG rendering
and idempotent change detection.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Dict, List, Optional, Set, Tuple

from .collector import AccountSnapshot, RepoRecord, WorkItemRecord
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
    commits: Optional[int]
    stars: Optional[int]
    forks: Optional[int]
    prs: Optional[int]
    issues: Optional[int]
    active_days: Optional[int]
    calendar_contributions: Optional[int]
    calendar_note: Optional[str]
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
    definition: str


@dataclass
class UnifiedAnalytics:
    """Strictly aggregated, privacy-safe analytics payload."""

    reference_date: str
    timezone_name: str
    overall_status: str  # "ok", "partial", "unavailable"
    accounts_ok: int
    accounts_total: int
    total_commits: int
    duplicate_commits_removed: int
    total_repos_non_fork: int
    total_repos_owned: int
    total_repos_public: int
    total_repos_private: int
    total_repos_forks_excluded: int
    total_repos_accessible: int
    total_stars: int
    total_forks: int
    total_prs: int
    prs_open: int
    prs_merged: int
    prs_closed: int
    total_issues: int
    issues_open: int
    issues_closed: int
    bot_prs_excluded: int
    bot_issues_excluded: int
    calendar_contributions_total: int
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
) -> StreakStats:
    """Compute current and longest commit streaks from deduplicated daily counts.

    Definition:
      - An active day is a local-timezone calendar day with >= 1 unique commit.
      - Current streak counts consecutive active days ending on `ref_date`, or
        on `ref_date - 1 day` if no commit has occurred yet today.
      - Longest streak is the maximum run of consecutive active days across the
        full collected commit history.
    """
    definition = (
        "Consecutive local-timezone days with ≥1 unique commit on owned non-fork repos; "
        "current streak remains active if today or yesterday has a commit."
    )
    active_dates = sorted(
        date.fromisoformat(d) for d, c in daily_counts.items() if c > 0
    )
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
            definition=definition,
        )

    # Longest streak scan
    longest_len = 0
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

    # Current streak scan (active if ref_date or ref_date - 1 is active)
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
                    color="#6E7681",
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
    """Deterministic SHA-256 hash of semantic analytics data.

    Excludes `reference_date` rolling noise if daily/weekly/streak/totals are
    otherwise identical — wait, we include `heatmap_end` only when actual
    metrics change so daily no-op runs avoid noisy empty commits.
    """
    payload = {
        "overall_status": analytics.overall_status,
        "accounts_ok": analytics.accounts_ok,
        "total_commits": analytics.total_commits,
        "total_repos_non_fork": analytics.total_repos_non_fork,
        "total_repos_owned": analytics.total_repos_owned,
        "total_repos_public": analytics.total_repos_public,
        "total_repos_private": analytics.total_repos_private,
        "total_repos_accessible": analytics.total_repos_accessible,
        "total_stars": analytics.total_stars,
        "total_forks": analytics.total_forks,
        "total_prs": analytics.total_prs,
        "total_issues": analytics.total_issues,
        "calendar_contributions_total": analytics.calendar_contributions_total,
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
                a.commits,
                a.stars,
                a.forks,
                a.prs,
                a.issues,
            )
            for a in analytics.accounts
        ],
        "daily_activity": [(p.key, p.count) for p in analytics.daily_activity],
        "yearly_activity": [(p.key, p.count) for p in analytics.yearly_activity],
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def process_snapshots(
    snapshots: List[AccountSnapshot],
    config: EngineConfig,
) -> UnifiedAnalytics:
    """Merge, deduplicate, and aggregate snapshots from all accounts."""
    tz = config.get_tzinfo()
    if config.reference_date:
        ref_date = date.fromisoformat(config.reference_date)
    else:
        ref_date = datetime.now(tz=tz).date()

    seen_repo_ids: Set[str] = set()
    seen_commit_oids: Dict[str, str] = {}  # oid -> attributed slot
    seen_pr_ids: Dict[str, Tuple[WorkItemRecord, str]] = {}
    seen_issue_ids: Dict[str, Tuple[WorkItemRecord, str]] = {}

    global_daily_commits: Dict[str, int] = {}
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
    duplicate_commits_removed = 0
    bot_prs_excluded = 0
    bot_issues_excluded = 0
    calendar_total = 0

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
                    commits=None,
                    stars=None,
                    forks=None,
                    prs=None,
                    issues=None,
                    active_days=None,
                    calendar_contributions=None,
                    calendar_note=None,
                    error_reason=snap.error_reason,
                )
            )
            continue

        if snap.status == "ok":
            accounts_ok += 1
        else:
            accounts_partial += 1

        acc_owned_non_fork = 0
        acc_pub = 0
        acc_priv = 0
        acc_forks_excl = 0
        acc_stars = 0
        acc_forks = 0
        acc_commits = 0
        acc_active_dates: Set[str] = set()
        acc_pr_ids: Set[str] = set()
        acc_issue_ids: Set[str] = set()

        total_repos_accessible += snap.accessible_repo_count or 0

        for repo in snap.owned_repos:
            if repo.node_id in seen_repo_ids:
                continue
            seen_repo_ids.add(repo.node_id)

            total_repos_owned += 1
            if repo.is_fork:
                total_repos_forks_excluded += 1
                acc_forks_excl += 1
                continue

            total_repos_non_fork += 1
            acc_owned_non_fork += 1
            if repo.is_private:
                total_repos_private += 1
                acc_priv += 1
            else:
                total_repos_public += 1
                acc_pub += 1

            total_stars += repo.stars
            total_forks += repo.forks
            acc_stars += repo.stars
            acc_forks += repo.forks

            # Languages (owned non-fork only)
            for lang in repo.languages:
                global_lang_bytes[lang.name] = global_lang_bytes.get(lang.name, 0) + lang.size
                if lang.name not in global_lang_colors and lang.color:
                    global_lang_colors[lang.name] = lang.color

            # Commits deduplicated by SHA across all accounts & repos
            for c in repo.commits:
                if c.oid in seen_commit_oids:
                    duplicate_commits_removed += 1
                    continue
                seen_commit_oids[c.oid] = snap.slot
                acc_commits += 1

                # Prefer authored_date for developer activity timing, fall back to committed_date
                local_day = _parse_iso_to_local_date(c.authored_date or c.committed_date, tz)
                if local_day is not None:
                    key = local_day.isoformat()
                    global_daily_commits[key] = global_daily_commits.get(key, 0) + 1
                    acc_active_dates.add(key)

            # Repo-level PRs & Issues (deduplicated + bot filter)
            if config.include_repo_prs_in_owned_repos:
                for pr in repo.pull_requests:
                    if pr.is_bot and not config.include_bot_prs:
                        bot_prs_excluded += 1
                        continue
                    if pr.node_id not in seen_pr_ids:
                        seen_pr_ids[pr.node_id] = (pr, snap.slot)
                        acc_pr_ids.add(pr.node_id)
                for iss in repo.issues:
                    if iss.is_bot and not config.include_bot_prs:
                        bot_issues_excluded += 1
                        continue
                    if iss.node_id not in seen_issue_ids:
                        seen_issue_ids[iss.node_id] = (iss, snap.slot)
                        acc_issue_ids.add(iss.node_id)

            if repo.warnings:
                warnings.extend(repo.warnings)

        # Authored PRs & Issues (deduplicated by global node ID)
        for pr in snap.authored_prs:
            if pr.node_id not in seen_pr_ids:
                seen_pr_ids[pr.node_id] = (pr, snap.slot)
                acc_pr_ids.add(pr.node_id)
        for iss in snap.authored_issues:
            if iss.node_id not in seen_issue_ids:
                seen_issue_ids[iss.node_id] = (iss, snap.slot)
                acc_issue_ids.add(iss.node_id)

        cal_note: Optional[str] = None
        if snap.calendar_total_contributions is not None:
            calendar_total += snap.calendar_total_contributions
            if snap.calendar_total_contributions == 0 and acc_commits > 0:
                cal_note = "Commits detected via repo history (unlinked email on GitHub calendar)"

        account_summaries.append(
            AccountSummary(
                slot=snap.slot,
                display_label=snap.display_label,
                status=snap.status,
                is_primary=snap.is_primary,
                public_handle=snap.public_handle if not snap.hide_handle else None,
                owned_non_fork_repos=acc_owned_non_fork,
                public_repos=acc_pub,
                private_repos=acc_priv,
                forks_excluded=acc_forks_excl,
                accessible_repos=snap.accessible_repo_count,
                commits=acc_commits,
                stars=acc_stars,
                forks=acc_forks,
                prs=len(acc_pr_ids),
                issues=len(acc_issue_ids),
                active_days=len(acc_active_dates),
                calendar_contributions=snap.calendar_total_contributions,
                calendar_note=cal_note,
                error_reason=snap.error_reason,
            )
        )

    # PR / Issue state breakdown
    prs_open = sum(1 for pr, _ in seen_pr_ids.values() if pr.state == "OPEN")
    prs_merged = sum(1 for pr, _ in seen_pr_ids.values() if pr.state == "MERGED")
    prs_closed = sum(1 for pr, _ in seen_pr_ids.values() if pr.state == "CLOSED")
    issues_open = sum(1 for iss, _ in seen_issue_ids.values() if iss.state == "OPEN")
    issues_closed = sum(1 for iss, _ in seen_issue_ids.values() if iss.state == "CLOSED")

    # Overall status
    if accounts_ok == len(snapshots) and len(snapshots) > 0:
        overall_status = "ok"
    elif accounts_ok == 0 and accounts_partial == 0:
        overall_status = "unavailable"
    else:
        overall_status = "partial"

    # Heatmap (full Sunday-aligned grid ending on ref_date, default 53 weeks)
    days_since_sunday = (ref_date.weekday() + 1) % 7  # Sun=0, Mon=1, ..., Sat=6
    grid_start = ref_date - timedelta(days=days_since_sunday + (config.heatmap_weeks - 1) * 7)
    raw_heatmap: List[Tuple[str, int]] = []
    cursor = grid_start
    while cursor <= ref_date:
        key = cursor.isoformat()
        raw_heatmap.append((key, global_daily_commits.get(key, 0)))
        cursor += timedelta(days=1)

    max_heat = max((c for _, c in raw_heatmap), default=0)
    heatmap_cells = [
        HeatmapCell(date=d, count=c, level=_compute_level(c, max_heat))
        for d, c in raw_heatmap
    ]
    heatmap_total = sum(c.count for c in heatmap_cells)

    # Daily activity (last N days)
    daily_activity: List[ActivityPoint] = []
    for offset in range(config.daily_window_days - 1, -1, -1):
        d = ref_date - timedelta(days=offset)
        key = d.isoformat()
        daily_activity.append(
            ActivityPoint(
                label=f"{MONTH_NAMES[d.month - 1]} {d.day}",
                key=key,
                count=global_daily_commits.get(key, 0),
            )
        )

    # Weekly activity (last N ISO weeks ending on week of ref_date)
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

    # Monthly activity (last 12 calendar months)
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
        monthly_activity.append(
            ActivityPoint(
                label=MONTH_NAMES[mm - 1],
                key=key,
                count=monthly_counts.get(key, 0),
            )
        )

    # Yearly activity (all years seen, ensuring current year present)
    yearly_counts.setdefault(f"{ref_date.year:04d}", 0)
    yearly_activity = [
        ActivityPoint(label=yr, key=yr, count=yearly_counts[yr])
        for yr in sorted(yearly_counts.keys())
    ]

    languages = _aggregate_languages(
        global_lang_bytes, global_lang_colors, config.max_languages
    )
    streak = compute_streaks(global_daily_commits, ref_date)

    result = UnifiedAnalytics(
        reference_date=ref_date.isoformat(),
        timezone_name=config.timezone_name,
        overall_status=overall_status,
        accounts_ok=accounts_ok,
        accounts_total=len(snapshots),
        total_commits=len(seen_commit_oids),
        duplicate_commits_removed=duplicate_commits_removed,
        total_repos_non_fork=total_repos_non_fork,
        total_repos_owned=total_repos_owned,
        total_repos_public=total_repos_public,
        total_repos_private=total_repos_private,
        total_repos_forks_excluded=total_repos_forks_excluded,
        total_repos_accessible=total_repos_accessible,
        total_stars=total_stars,
        total_forks=total_forks,
        total_prs=len(seen_pr_ids),
        prs_open=prs_open,
        prs_merged=prs_merged,
        prs_closed=prs_closed,
        total_issues=len(seen_issue_ids),
        issues_open=issues_open,
        issues_closed=issues_closed,
        bot_prs_excluded=bot_prs_excluded,
        bot_issues_excluded=bot_issues_excluded,
        calendar_contributions_total=calendar_total,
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
        "state_hash": analytics.state_hash,
        "overall_status": analytics.overall_status,
        "reference_date": analytics.reference_date,
        "timezone": analytics.timezone_name,
        "accounts_ok": analytics.accounts_ok,
        "accounts_total": analytics.accounts_total,
        "totals": {
            "commits": analytics.total_commits,
            "repos_non_fork": analytics.total_repos_non_fork,
            "repos_public": analytics.total_repos_public,
            "repos_private": analytics.total_repos_private,
            "stars": analytics.total_stars,
            "forks": analytics.total_forks,
            "prs": analytics.total_prs,
            "issues": analytics.total_issues,
        },
        "streak": asdict(analytics.streak) if analytics.streak else None,
        "accounts": [
            {
                "slot": a.slot,
                "label": a.display_label,
                "status": a.status,
                "repos": a.owned_non_fork_repos,
                "commits": a.commits,
                "stars": a.stars,
                "forks": a.forks,
                "prs": a.prs,
                "issues": a.issues,
            }
            for a in analytics.accounts
        ],
    }
