"""Idempotent marker-based README updater for the unified analytics section."""

from __future__ import annotations

from pathlib import Path

from .processor import UnifiedAnalytics

START_MARKER = "<!-- UNIFIED-ANALYTICS:START -->"
END_MARKER = "<!-- UNIFIED-ANALYTICS:END -->"


def build_readme_block(analytics: UnifiedAnalytics) -> str:
    """Build the unified analytics section adapted to the original README layout."""
    status_note = ""
    if analytics.overall_status == "partial":
        status_note = (
            f"\n> **Status:** Partial snapshot ({analytics.accounts_ok}/{analytics.accounts_total} "
            "accounts healthy). Unavailable accounts are labeled `N/A`, never `0`.\n"
        )
    elif analytics.overall_status == "unavailable":
        status_note = (
            "\n> **Status:** Analytics temporarily unavailable — previous verified values preserved.\n"
        )

    lines = [
        START_MARKER,
        "",
        '<div align="center">',
        "",
        '<img width="100%" src="./assets/analytics/stats-overview.svg" alt="Unified Developer Intelligence Overview" />',
        "",
        "<br/>",
        "",
        '<img width="100%" src="./assets/analytics/heatmap.svg" alt="Combined Commit Activity Heatmap" />',
        "",
        "<br/>",
        "",
        '<img width="100%" src="./assets/analytics/activity-timeline.svg" alt="Yearly, Monthly, Weekly and Daily Activity Timeline" />',
        "",
        "<br/>",
        "",
        '<img width="49.2%" src="./assets/analytics/account-breakdown.svg" alt="Account-Wise Breakdown" />',
        '<img width="49.2%" src="./assets/analytics/repo-insights.svg" alt="Repository Insights and Language Distribution" />',
        "",
        "<br/>",
        "",
        '<img width="100%" src="./assets/analytics/consistency.svg" alt="Engineering Consistency and Commit Authorship Scope" />',
        "",
        "</div>",
        status_note,
        "",
        f"<sub>Unified across <b>{analytics.accounts_total} GitHub accounts</b> · "
        f"All branches of owned non-fork repositories, deduplicated by commit SHA · "
        f"Bot PRs excluded · Native GitHub contributions reported separately from commits · "
        f"Private repository identities &amp; messages never published · "
        f"Timezone: <code>{analytics.timezone_name}</code> · "
        f"Last updated: <code>{analytics.updated_at_display}</code>.</sub>",
        "",
        END_MARKER,
    ]
    return "\n".join(lines)


def update_readme_content(
    existing_readme: str,
    analytics: UnifiedAnalytics,
    legacy_section_heading: str = '<h2 align="center">📊 GITHUB ANALYTICS</h2>',
) -> str:
    """Update ONLY the analytics block between START/END markers idempotently."""
    block = build_readme_block(analytics)

    if START_MARKER in existing_readme and END_MARKER in existing_readme:
        start_idx = existing_readme.index(START_MARKER)
        end_idx = existing_readme.index(END_MARKER) + len(END_MARKER)
        return existing_readme[:start_idx] + block + existing_readme[end_idx:]

    if legacy_section_heading in existing_readme:
        h_idx = existing_readme.index(legacy_section_heading)
        after_h = h_idx + len(legacy_section_heading)
        next_hr = existing_readme.find("\n---", after_h)
        if next_hr != -1:
            return existing_readme[:after_h] + "\n\n" + block + "\n" + existing_readme[next_hr:]

    sep = "\n\n" if existing_readme.strip() else ""
    return existing_readme.rstrip() + sep + "<h2>Unified GitHub Analytics</h2>\n\n" + block + "\n"


def update_readme_file(readme_path: Path, analytics: UnifiedAnalytics) -> bool:
    """Update README.md on disk. Returns True if file contents changed."""
    original = readme_path.read_text(encoding="utf-8")
    updated = update_readme_content(original, analytics)
    if updated == original:
        return False
    readme_path.write_text(updated, encoding="utf-8", newline="\n")
    return True
