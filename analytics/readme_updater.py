"""Idempotent marker-based README updater.

Replaces ONLY the block between `<!-- UNIFIED-ANALYTICS:START -->` and
`<!-- UNIFIED-ANALYTICS:END -->`, leaving every other section untouched.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from .processor import UnifiedAnalytics

START_MARKER = "<!-- UNIFIED-ANALYTICS:START -->"
END_MARKER = "<!-- UNIFIED-ANALYTICS:END -->"


def build_readme_block(analytics: UnifiedAnalytics) -> str:
    """Build the clean Markdown/HTML analytics section for the main README."""
    status_note = ""
    if analytics.overall_status == "partial":
        status_note = (
            f"\n> **Note:** Partial snapshot ({analytics.accounts_ok}/{analytics.accounts_total} "
            "accounts healthy). Unavailable accounts are shown as `N/A` rather than `0`.\n"
        )
    elif analytics.overall_status == "unavailable":
        status_note = (
            "\n> **Note:** Analytics data temporarily unavailable — previous verified values preserved.\n"
        )

    lines = [
        START_MARKER,
        "",
        '<div align="center">',
        "",
        '<img width="100%" src="./assets/analytics/stats-overview.svg" alt="Unified GitHub Analytics Overview" />',
        "",
        "<br/>",
        "",
        '<img width="100%" src="./assets/analytics/heatmap.svg" alt="Combined Contribution Heatmap" />',
        "",
        "<br/>",
        "",
        '<img width="49%" src="./assets/analytics/languages.svg" alt="Combined Programming Languages" />',
        '<img width="49%" src="./assets/analytics/streak-accounts.svg" alt="Combined Streak and Account Breakdown" />',
        "",
        "<br/>",
        "",
        '<img width="100%" src="./assets/analytics/activity.svg" alt="Daily, Weekly and Yearly Activity" />',
        "",
        "</div>",
        status_note,
        "",
        f"<sub>Unified across <b>{analytics.accounts_total} GitHub accounts</b> "
        f"(owned non-fork repositories, deduplicated by commit SHA; bot PRs excluded; "
        f"private repository names, URLs &amp; messages never exposed). "
        f"Timezone: <code>{analytics.timezone_name}</code> · "
        f"Updated automatically via GitHub Actions.</sub>",
        "",
        END_MARKER,
    ]
    return "\n".join(lines)


def update_readme_content(
    existing_readme: str,
    analytics: UnifiedAnalytics,
    legacy_section_heading: str = '<h2 align="center">📊 GITHUB ANALYTICS</h2>',
) -> str:
    """Update README content idempotently without disturbing unrelated sections."""
    block = build_readme_block(analytics)

    if START_MARKER in existing_readme and END_MARKER in existing_readme:
        start_idx = existing_readme.index(START_MARKER)
        end_idx = existing_readme.index(END_MARKER) + len(END_MARKER)
        return existing_readme[:start_idx] + block + existing_readme[end_idx:]

    # Replace the existing GitHub Analytics div right beneath its heading
    if legacy_section_heading in existing_readme:
        h_idx = existing_readme.index(legacy_section_heading)
        after_h = h_idx + len(legacy_section_heading)
        next_hr = existing_readme.find("\n---", after_h)
        if next_hr != -1:
            return (
                existing_readme[:after_h]
                + "\n\n"
                + block
                + "\n"
                + existing_readme[next_hr:]
            )

    # Otherwise append cleanly
    sep = "\n\n---\n\n" if existing_readme.strip() else ""
    return (
        existing_readme.rstrip()
        + sep
        + '<h2 align="center">📊 GITHUB ANALYTICS</h2>\n\n'
        + block
        + "\n"
    )


def update_readme_file(readme_path: Path, analytics: UnifiedAnalytics) -> bool:
    """Update README.md on disk. Returns True if content changed."""
    original = readme_path.read_text(encoding="utf-8")
    updated = update_readme_content(original, analytics)
    if updated == original:
        return False
    readme_path.write_text(updated, encoding="utf-8", newline="\n")
    return True
