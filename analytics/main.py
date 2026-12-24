"""CLI entry point for the Unified GitHub Analytics Engine."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .collector import collect_all_accounts
from .config import load_config
from .github_client import GitHubClient, resolve_token
from .privacy import PrivacyBlocklist, audit_directory, sanitize_message, scan_text_for_leaks
from .processor import process_snapshots, to_public_state_dict
from .readme_updater import build_readme_block, update_readme_file
from .svg_generator import generate_all_svgs, write_svgs_if_changed

# Legacy SVG filenames replaced by the 4-card Bento analytics section
LEGACY_SVGS = (
    "languages.svg",
    "streak-accounts.svg",
    "activity.svg",
    "hero.svg",
    "divider.svg",
    "stats-overview.svg",
    "heatmap.svg",
    "activity-timeline.svg",
    "account-breakdown.svg",
    "repo-insights.svg",
    "consistency.svg",
)


def _print_safe(msg: str, blocklist: PrivacyBlocklist) -> None:
    print(sanitize_message(msg, blocklist.tokens))


def _validate_only(config, auth_mode: str) -> int:
    """Independently validate authentication & scopes for each configured account."""
    blocklist = PrivacyBlocklist()
    all_ok = True
    query = """
    query {
      rateLimit { remaining limit resetAt }
      viewer {
        login
        allOwned: repositories(ownerAffiliations: [OWNER]) { totalCount }
        privOwned: repositories(ownerAffiliations: [OWNER], privacy: PRIVATE) { totalCount }
      }
    }
    """
    for acc in config.accounts:
        res = resolve_token(acc, mode=auth_mode)
        if not res.token:
            _print_safe(f"[FAIL] {acc.display_label} ({acc.slot}): {res.error}", blocklist)
            all_ok = False
            continue
        blocklist.add_token(res.token)
        client = GitHubClient(token=res.token, slot=acc.slot)
        try:
            data, _ = client.graphql(query)
            scopes = client.get_scopes()
            rl = data.get("rateLimit") or {}
            viewer = data.get("viewer") or {}
            login = str(viewer.get("login") or "")
            if acc.hide_handle and login:
                blocklist.add_secondary_handle(login)
            owned_cnt = (viewer.get("allOwned") or {}).get("totalCount", 0)
            priv_cnt = (viewer.get("privOwned") or {}).get("totalCount", 0)
            scope_str = ", ".join(scopes) if scopes else "fine-grained/unknown"
            shown_login = login if not acc.hide_handle else "[MASKED]"
            _print_safe(
                f"[OK]   {acc.display_label} ({acc.slot}) | user={shown_login} | "
                f"source={res.source} | owned={owned_cnt} (private={priv_cnt}) | "
                f"scopes=[{scope_str}] | rate={rl.get('remaining')}/{rl.get('limit')}",
                blocklist,
            )
        except Exception as exc:
            _print_safe(f"[FAIL] {acc.display_label} ({acc.slot}): {exc}", blocklist)
            all_ok = False
    return 0 if all_ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="analytics",
        description="Unified GitHub Analytics Engine — aggregates 3 accounts into privacy-safe SVGs.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Root directory of the profile repository",
    )
    parser.add_argument("--config", type=Path, default=None, help="Optional explicit JSON config path")
    parser.add_argument("--auth-mode", choices=("auto", "env", "gh"), default="auto")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--skip-readme", action="store_true")
    parser.add_argument("--default-branch-only", action="store_true")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config(repo_root=args.repo_root, config_path=args.config)
    if args.default_branch_only:
        config.collect_all_branches = False

    if args.validate_only:
        return _validate_only(config, args.auth_mode)

    blocklist = PrivacyBlocklist()
    _print_safe(
        f"Collecting analytics for {len(config.accounts)} account slots "
        f"(mode={args.auth_mode}, all_branches={config.collect_all_branches})...",
        blocklist,
    )
    snapshots = collect_all_accounts(
        accounts=config.accounts,
        blocklist=blocklist,
        auth_mode=args.auth_mode,
        include_repo_work_items=config.include_repo_prs_in_owned_repos,
        collect_all_branches=config.collect_all_branches,
    )
    analytics = process_snapshots(snapshots, config)

    _print_safe(
        f"Status: {analytics.overall_status.upper()} "
        f"({analytics.accounts_ok}/{analytics.accounts_total} accounts OK)",
        blocklist,
    )
    for acc in analytics.accounts:
        if acc.status in ("auth_failed", "unavailable"):
            _print_safe(f"  - {acc.display_label}: {acc.status.upper()} ({acc.error_reason})", blocklist)
        else:
            note = f" [{acc.contributions_note}]" if acc.contributions_note else ""
            _print_safe(
                f"  - {acc.display_label}: {acc.status.upper()} | "
                f"repos={acc.owned_non_fork_repos} (pub={acc.public_repos}, priv={acc.private_repos}, forks_excl={acc.forks_excluded}) | "
                f"commits={acc.commits_total} (def={acc.commits_default_branch}, self={acc.commits_self_authored}, ext={acc.commits_external_human}, bot={acc.commits_bot}) | "
                f"stars={acc.stars} | rel={acc.releases} | br={acc.branches} | "
                f"prs={acc.prs_total} (merged={acc.prs_merged}) | iss={acc.issues_total} | "
                f"contrib={acc.contributions_total}{note}",
                blocklist,
            )

    _print_safe(
        f"Totals: unique_commits={analytics.total_commits} (def={analytics.total_default_branch_commits}, "
        f"non_def={analytics.non_default_branch_commits}, fork_own={analytics.fork_self_authored_commits}, "
        f"upstream_excl={analytics.upstream_fork_commits_excluded}, dups_rm={analytics.duplicate_commits_removed}) | "
        f"self_authored={analytics.commits_self_authored} | ext={analytics.commits_external_human} | "
        f"bot={analytics.commits_bot} | unlinked={analytics.commits_unlinked} | "
        f"web_flow={analytics.commits_web_flow_committed} | "
        f"contributions={analytics.contributions_total} ({analytics.contributions_indexed_accounts}/{analytics.accounts_total} indexed) | "
        f"repos={analytics.total_repos_non_fork} (pub={analytics.total_repos_public}, priv={analytics.total_repos_private}) | "
        f"stars={analytics.total_stars} | forks={analytics.total_forks} | watchers={analytics.total_watchers} | "
        f"releases={analytics.total_releases} | branches={analytics.total_branches} | "
        f"prs={analytics.total_prs} (merged={analytics.prs_merged}, bot_excl={analytics.bot_prs_excluded}) | "
        f"issues={analytics.total_issues}",
        blocklist,
    )
    if analytics.streak:
        _print_safe(
            f"Streak: current={analytics.streak.current_streak}d | "
            f"longest={analytics.streak.longest_streak}d | "
            f"active_days={analytics.streak.active_days_total} | "
            f"peak_year={analytics.streak.most_active_year} ({analytics.streak.most_active_year_count}) | "
            f"peak_month={analytics.streak.most_active_month} ({analytics.streak.most_active_month_count})",
            blocklist,
        )

    for warn in analytics.warnings:
        _print_safe(f"[WARN] {warn}", blocklist)

    if analytics.overall_status == "unavailable":
        _print_safe("[ERROR] All accounts unavailable. Aborting without modifying outputs.", blocklist)
        return 1
    if analytics.overall_status == "partial" and not args.allow_partial:
        _print_safe(
            "[ERROR] One or more accounts failed or were incomplete. "
            "Preserving existing SVGs (pass --allow-partial to override).",
            blocklist,
        )
        return 1

    # Skip rewriting when semantic state hash matches previous run (avoids noisy daily commits)
    prev_hash = None
    if config.state_file.is_file():
        try:
            prev_hash = json.loads(config.state_file.read_text(encoding="utf-8")).get("state_hash")
        except (ValueError, OSError):
            prev_hash = None

    if prev_hash == analytics.state_hash and not args.force and not args.dry_run:
        _print_safe(
            f"[OK]   No analytics changes detected (state_hash={analytics.state_hash[:12]}). Skipping writes.",
            blocklist,
        )
        return 0

    svgs = generate_all_svgs(analytics)
    state_json = json.dumps(to_public_state_dict(analytics), indent=2) + "\n"

    # In-memory privacy audit before writing ANY file to disk
    violations = []
    for name, svg in svgs.items():
        violations.extend(scan_text_for_leaks(svg, blocklist, file_path=name, check_emails=True))
    violations.extend(scan_text_for_leaks(state_json, blocklist, file_path=".state.json", check_emails=True))
    if not args.skip_readme:
        readme_block = build_readme_block(analytics)
        violations.extend(
            scan_text_for_leaks(
                readme_block, blocklist, file_path="README.md [generated block]", check_emails=True
            )
        )

    if violations:
        _print_safe(
            f"[ERROR] Privacy audit FAILED with {len(violations)} violation(s); refusing to write outputs.",
            blocklist,
        )
        for v in violations:
            _print_safe(f"  - {v.file_path} [{v.category}]: {v.detail}", blocklist)
        return 2

    _print_safe("[OK]   Privacy audit passed (0 leaks detected).", blocklist)

    if args.dry_run:
        _print_safe("[DRY-RUN] Verified in memory; no files modified.", blocklist)
        return 0

    # Clean up legacy v1 SVGs no longer referenced by v2 dashboard
    for legacy_name in LEGACY_SVGS:
        lp = config.output_dir / legacy_name
        if lp.is_file():
            lp.unlink()

    updated_svgs = write_svgs_if_changed(config.output_dir, svgs)
    config.state_file.parent.mkdir(parents=True, exist_ok=True)
    config.state_file.write_text(state_json, encoding="utf-8", newline="\n")

    readme_changed = False
    if not args.skip_readme and config.readme_path.is_file():
        readme_changed = update_readme_file(config.readme_path, analytics)

    disk_violations = audit_directory(config.output_dir, blocklist)
    if disk_violations:
        _print_safe(
            f"[ERROR] Post-write privacy audit detected {len(disk_violations)} issue(s)!",
            blocklist,
        )
        for v in disk_violations:
            _print_safe(f"  - {v.file_path} [{v.category}]: {v.detail}", blocklist)
        return 2

    _print_safe(
        f"[OK]   Updated {len(updated_svgs)} SVG(s): {', '.join(updated_svgs) or 'none'} | "
        f"README updated: {readme_changed} | state_hash={analytics.state_hash[:12]}",
        blocklist,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
