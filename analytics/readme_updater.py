"""Idempotent marker-based README updater (touches ONLY the analytics section)."""

from __future__ import annotations

from pathlib import Path

from .processor import UnifiedAnalytics

START_MARKER = "<!-- UNIFIED-ANALYTICS:START -->"
END_MARKER = "<!-- UNIFIED-ANALYTICS:END -->"


def build_readme_block(analytics: UnifiedAnalytics) -> str:
    """Build the clean 4-card Bento analytics block inside the original README."""
    status_note = ""
    if analytics.overall_status == "partial":
        status_note = (
            f"\n> **Status:** Partial snapshot ({analytics.accounts_ok}/{analytics.accounts_total} "
            "accounts healthy). Unavailable accounts show `N/A`.\n"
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
        '<img width="100%" src="./assets/analytics/dashboard-overview.svg" alt="GitHub Activity Overview" />',
        "",
        "<br/>",
        "",
        '<img width="100%" src="./assets/analytics/dashboard-forks.svg" alt="Fork History and Contributions" />',
        "",
        "<br/>",
        "",
        '<img width="100%" src="./assets/analytics/dashboard-activity.svg" alt="Contribution Heatmap and Activity Trends" />',
        "",
        "<br/>",
        "",
        '<img width="100%" src="./assets/analytics/dashboard-accounts.svg" alt="Account-Wise Breakdown" />',
        "",
        "<br/>",
        "",
        '<img width="100%" src="./assets/analytics/dashboard-languages.svg" alt="Language Distribution" />',
        "",
        "</div>",
        status_note,
        "",
        END_MARKER,
    ]
    return "\n".join(lines)


def update_readme_content(
    existing_readme: str,
    analytics: UnifiedAnalytics,
    legacy_section_heading: str = '<h2 align="center">📊 GITHUB ANALYTICS</h2>',
) -> str:
    """Replace ONLY content between START/END markers, preserving everything else verbatim."""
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
    return existing_readme.rstrip() + sep + '<h2 align="center">📊 GITHUB ANALYTICS</h2>\n\n' + block + "\n"


def update_readme_file(readme_path: Path, analytics: UnifiedAnalytics) -> bool:
    """Update README.md on disk. Returns True if file contents changed."""
    original = readme_path.read_text(encoding="utf-8")
    updated = update_readme_content(original, analytics)
    if updated == original:
        return False
    readme_path.write_text(updated, encoding="utf-8", newline="\n")
    return True
