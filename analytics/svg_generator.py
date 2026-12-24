"""Deterministic, pure-vector SVG card generator for GitHub profile README.

All text is XML-escaped and cards use zero external network resources,
scripts, or embedded images so they render reliably via GitHub's Camo proxy.
"""

from __future__ import annotations

from datetime import date
from html import escape
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .config import THEME
from .processor import ActivityPoint, UnifiedAnalytics

MONTH_SHORT = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
FONT_FAMILY = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'Fira Code', 'JetBrains Mono', 'Cascadia Code', Consolas, monospace"


def _fmt_int(value: Optional[int]) -> str:
    if value is None:
        return "N/A"
    return f"{value:,}"


def _fmt_bytes(num_bytes: int) -> str:
    if num_bytes >= 1_000_000:
        return f"{num_bytes / 1_000_000:.1f} MB"
    if num_bytes >= 1_000:
        return f"{num_bytes / 1_000:.0f} KB"
    return f"{num_bytes} B"


def _esc(text: object) -> str:
    return escape(str(text), quote=True)


def _status_badge(status: str, ok_count: int, total_count: int) -> Tuple[str, str, str]:
    """Return (label, fg_color, bg_color) for header health pill."""
    if status == "ok":
        return f"{ok_count}/{total_count} ACCOUNTS SYNCED", THEME["ok"], "#0D281E"
    if status == "partial":
        return f"PARTIAL ({ok_count}/{total_count} OK)", THEME["warning"], "#2D220A"
    return "DATA UNAVAILABLE", THEME["error"], "#2D1214"


def _svg_shell(width: int, height: int, title: str, body: str, grad_id: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(title)}">\n'
        f"<title>{_esc(title)}</title>\n"
        "<defs>\n"
        f'  <linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="0%">\n'
        f'    <stop offset="0%" stop-color="{THEME["accent_violet"]}"/>\n'
        f'    <stop offset="50%" stop-color="{THEME["accent_cyan"]}"/>\n'
        f'    <stop offset="100%" stop-color="{THEME["accent_pink"]}"/>\n'
        "  </linearGradient>\n"
        f'  <linearGradient id="{grad_id}_area" x1="0%" y1="0%" x2="0%" y2="100%">\n'
        f'    <stop offset="0%" stop-color="{THEME["accent_cyan"]}" stop-opacity="0.35"/>\n'
        f'    <stop offset="100%" stop-color="{THEME["accent_violet"]}" stop-opacity="0.02"/>\n'
        "  </linearGradient>\n"
        "</defs>\n"
        f'<rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="12" '
        f'fill="{THEME["bg"]}" stroke="{THEME["border"]}" stroke-width="1.5"/>\n'
        f'<rect x="0.75" y="0.75" width="{width - 1.5}" height="3" rx="1.5" '
        f'fill="url(#{grad_id})"/>\n'
        f"{body}\n"
        "</svg>\n"
    )


def render_stats_overview(analytics: UnifiedAnalytics) -> str:
    """Card 1: KPI Overview across all accounts."""
    width, height = 900, 212
    pill_text, pill_fg, pill_bg = _status_badge(
        analytics.overall_status, analytics.accounts_ok, analytics.accounts_total
    )
    pill_w = max(156, int(len(pill_text) * 7.6) + 34)
    pill_x = width - 24 - pill_w

    active_days = analytics.streak.active_days_total if analytics.streak else 0
    kpis = [
        (
            "TOTAL COMMITS",
            _fmt_int(analytics.total_commits),
            f"{active_days} active days",
            THEME["accent_cyan"],
            "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 6a4 4 0 1 1 0 8 4 4 0 0 1 0-8z",
        ),
        (
            "REPOSITORIES",
            _fmt_int(analytics.total_repos_non_fork),
            f"{analytics.total_repos_public} pub · {analytics.total_repos_private} priv",
            THEME["title"],
            "M4 4h6l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z",
        ),
        (
            "TOTAL STARS",
            _fmt_int(analytics.total_stars),
            "on owned repos",
            THEME["accent_amber"],
            "M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21 7 14.2 2 9.3l6.9-1z",
        ),
        (
            "TOTAL FORKS",
            _fmt_int(analytics.total_forks),
            f"{analytics.total_repos_forks_excluded} forks excl.",
            THEME["accent_blue"],
            "M7 3a2 2 0 1 0 0 4 2 2 0 0 0 0-4zm10 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM7 7v3a3 3 0 0 0 3 3h4a3 3 0 0 0 3-3V7M12 13v4",
        ),
        (
            "PULL REQUESTS",
            _fmt_int(analytics.total_prs),
            f"{analytics.prs_merged} merged · {analytics.prs_open} open",
            THEME["accent_pink"],
            "M6 3v18M18 15a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM18 15V9a3 3 0 0 0-3-3h-3",
        ),
        (
            "ISSUES",
            _fmt_int(analytics.total_issues),
            f"{analytics.issues_open} open · {analytics.issues_closed} closed",
            THEME["accent_green"],
            "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 5v6m0 4h.01",
        ),
    ]

    parts: List[str] = [
        f'<text x="24" y="34" font-family="{FONT_FAMILY}" font-size="14" font-weight="700" '
        f'letter-spacing="1.2" fill="{THEME["title"]}">UNIFIED GITHUB ANALYTICS</text>',
        f'<text x="278" y="34" font-family="{FONT_FAMILY}" font-size="11.2" fill="{THEME["muted"]}">'
        f'Aggregated across {analytics.accounts_total} accounts</text>',
        f'<rect x="{pill_x}" y="17" width="{pill_w}" height="24" rx="12" fill="{pill_bg}" '
        f'stroke="{pill_fg}" stroke-opacity="0.4" stroke-width="1"/>',
        f'<circle cx="{pill_x + 12}" cy="29" r="3.5" fill="{pill_fg}"/>',
        f'<text x="{pill_x + 22}" y="33" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" '
        f'fill="{pill_fg}">{_esc(pill_text)}</text>',
    ]

    gap = 12
    card_w = (width - 48 - gap * 5) / 6
    card_y = 56
    card_h = 114

    for idx, (label, val, sub, accent, icon_path) in enumerate(kpis):
        x = 24 + idx * (card_w + gap)
        parts.append(
            f'<rect x="{x:.1f}" y="{card_y}" width="{card_w:.1f}" height="{card_h}" rx="9" '
            f'fill="{THEME["bg_elevated"]}" stroke="{THEME["border"]}" stroke-width="1"/>'
        )
        parts.append(
            f'<rect x="{x + 12:.1f}" y="{card_y + 12}" width="24" height="24" rx="6" '
            f'fill="{accent}" fill-opacity="0.14"/>'
        )
        parts.append(
            f'<g transform="translate({x + 16:.1f},{card_y + 16}) scale(0.67)">'
            f'<path d="{icon_path}" fill="none" stroke="{accent}" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round"/></g>'
        )
        parts.append(
            f'<text x="{x + 12:.1f}" y="{card_y + 54}" font-family="{FONT_FAMILY}" font-size="9.2" '
            f'font-weight="600" letter-spacing="0.7" fill="{THEME["muted"]}">{_esc(label)}</text>'
        )
        parts.append(
            f'<text x="{x + 12:.1f}" y="{card_y + 84}" font-family="{FONT_MONO}" font-size="23" '
            f'font-weight="700" fill="{THEME["text"]}">{_esc(val)}</text>'
        )
        parts.append(
            f'<text x="{x + 12:.1f}" y="{card_y + 102}" font-family="{FONT_FAMILY}" font-size="8.6" '
            f'fill="{THEME["text_secondary"]}" fill-opacity="0.78">{_esc(sub)}</text>'
        )

    footer_left = (
        f"Owned non-fork repos ({analytics.total_repos_owned} owned · "
        f"{analytics.total_repos_accessible} accessible) · SHA-deduplicated"
    )
    footer_right = (
        f"Bot PRs excl: {analytics.bot_prs_excluded} · "
        f"Private details masked · {analytics.timezone_name}"
    )
    parts.append(
        f'<text x="24" y="193" font-family="{FONT_FAMILY}" font-size="10" fill="{THEME["subtle"]}">'
        f"{_esc(footer_left)}</text>"
    )
    parts.append(
        f'<text x="{width - 24}" y="193" text-anchor="end" font-family="{FONT_FAMILY}" '
        f'font-size="10" fill="{THEME["subtle"]}">{_esc(footer_right)}</text>'
    )

    return _svg_shell(width, height, "Unified GitHub Analytics Overview", "\n".join(parts), "grad_overview")


def render_heatmap(analytics: UnifiedAnalytics) -> str:
    """Card 2: Combined 53-week contribution heatmap."""
    width, height = 900, 206
    heat_colors = (
        THEME["heat_0"],
        THEME["heat_1"],
        THEME["heat_2"],
        THEME["heat_3"],
        THEME["heat_4"],
    )

    parts: List[str] = [
        f'<text x="24" y="34" font-family="{FONT_FAMILY}" font-size="14" font-weight="700" '
        f'letter-spacing="1.2" fill="{THEME["title"]}">CONTRIBUTION HEATMAP</text>',
        f'<text x="248" y="34" font-family="{FONT_FAMILY}" font-size="11.2" fill="{THEME["muted"]}">'
        f'Combined commits · {analytics.heatmap_start} to {analytics.heatmap_end}</text>',
        f'<text x="{width - 24}" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" '
        f'font-weight="600" fill="{THEME["accent_cyan"]}">{_fmt_int(analytics.heatmap_total)} commits</text>',
    ]

    grid_x = 58
    grid_y = 66
    cell_size = 12.6
    cell_gap = 2.8
    step = cell_size + cell_gap

    # Weekday labels (Sunday-indexed rows: Mon=1, Wed=3, Fri=5)
    for row, lbl in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        y = grid_y + row * step + cell_size * 0.78
        parts.append(
            f'<text x="{grid_x - 8}" y="{y:.1f}" text-anchor="end" font-family="{FONT_FAMILY}" '
            f'font-size="9.5" fill="{THEME["muted"]}">{lbl}</text>'
        )

    # Month labels placed above first column containing a new month (with collision guard)
    last_label_x = -40.0
    prev_month: Optional[int] = None
    for idx, cell in enumerate(analytics.heatmap_cells):
        col = idx // 7
        row = idx % 7
        x = grid_x + col * step
        y = grid_y + row * step

        if row == 0:
            try:
                m_num = date.fromisoformat(cell.date).month
            except ValueError:
                m_num = None
            if m_num is not None and m_num != prev_month and (x - last_label_x) >= 34:
                parts.append(
                    f'<text x="{x:.1f}" y="{grid_y - 8}" font-family="{FONT_FAMILY}" '
                    f'font-size="9.5" fill="{THEME["muted"]}">{MONTH_SHORT[m_num - 1]}</text>'
                )
                last_label_x = x
                prev_month = m_num

        color = heat_colors[max(0, min(4, cell.level))]
        label_word = "commit" if cell.count == 1 else "commits"
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_size:.1f}" height="{cell_size:.1f}" '
            f'rx="2.6" fill="{color}"><title>{_esc(cell.date)}: {cell.count} {label_word}</title></rect>'
        )

    # Footer: streak summary left, legend right
    streak_txt = ""
    if analytics.streak:
        streak_txt = (
            f"Current streak: {analytics.streak.current_streak}d · "
            f"Longest streak: {analytics.streak.longest_streak}d · "
            f"Active days: {analytics.streak.active_days_total}"
        )
    parts.append(
        f'<text x="24" y="188" font-family="{FONT_FAMILY}" font-size="10.2" fill="{THEME["text_secondary"]}">'
        f"{_esc(streak_txt)}</text>"
    )

    leg_x = width - 24 - (5 * 13 + 72)
    parts.append(
        f'<text x="{leg_x}" y="188" font-family="{FONT_FAMILY}" font-size="9.5" fill="{THEME["muted"]}">Less</text>'
    )
    for lvl, color in enumerate(heat_colors):
        lx = leg_x + 28 + lvl * 13
        parts.append(
            f'<rect x="{lx}" y="178" width="10" height="10" rx="2" fill="{color}"/>'
        )
    parts.append(
        f'<text x="{leg_x + 28 + 5 * 13 + 4}" y="188" font-family="{FONT_FAMILY}" '
        f'font-size="9.5" fill="{THEME["muted"]}">More</text>'
    )

    return _svg_shell(width, height, "Combined Contribution Heatmap", "\n".join(parts), "grad_heatmap")


def render_languages(analytics: UnifiedAnalytics) -> str:
    """Card 3: Combined programming language distribution."""
    width, height = 440, 326
    total_bytes = sum(l.bytes for l in analytics.languages)

    parts: List[str] = [
        f'<text x="22" y="34" font-family="{FONT_FAMILY}" font-size="13.5" font-weight="700" '
        f'letter-spacing="1.1" fill="{THEME["title"]}">LANGUAGE DISTRIBUTION</text>',
        f'<text x="{width - 22}" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" '
        f'fill="{THEME["accent_cyan"]}">{_fmt_bytes(total_bytes)}</text>',
    ]

    if not analytics.languages:
        parts.append(
            f'<text x="{width / 2}" y="{height / 2}" text-anchor="middle" '
            f'font-family="{FONT_FAMILY}" font-size="12" fill="{THEME["muted"]}">'
            "No language data available</text>"
        )
        return _svg_shell(width, height, "Combined Programming Languages", "\n".join(parts), "grad_langs")

    # Stacked proportional bar with clip path
    bar_x, bar_y, bar_w, bar_h = 22, 54, width - 44, 12
    parts.append(
        f'<clipPath id="lang_bar_clip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" '
        f'height="{bar_h}" rx="6"/></clipPath>'
    )
    parts.append(
        f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" fill="{THEME["track"]}"/>'
    )
    parts.append('<g clip-path="url(#lang_bar_clip)">')
    cursor_x = float(bar_x)
    for lang in analytics.languages:
        seg_w = max(1.5, (lang.bytes / total_bytes) * bar_w) if total_bytes > 0 else 0
        parts.append(
            f'<rect x="{cursor_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_h}" '
            f'fill="{_esc(lang.color)}"><title>{_esc(lang.name)}: {lang.percentage:.2f}%</title></rect>'
        )
        cursor_x += seg_w
    parts.append("</g>")

    # Detailed rows
    row_start_y = 90
    row_step = 26
    for idx, lang in enumerate(analytics.languages[:8]):
        ry = row_start_y + idx * row_step
        parts.append(
            f'<circle cx="28" cy="{ry - 3}" r="4.5" fill="{_esc(lang.color)}"/>'
        )
        parts.append(
            f'<text x="42" y="{ry}" font-family="{FONT_FAMILY}" font-size="11.5" font-weight="600" '
            f'fill="{THEME["text"]}">{_esc(lang.name)}</text>'
        )
        # Mini horizontal progress track
        mini_x, mini_w = 160, 155
        fill_w = max(2.0, (lang.percentage / 100.0) * mini_w)
        parts.append(
            f'<rect x="{mini_x}" y="{ry - 7}" width="{mini_w}" height="6" rx="3" fill="{THEME["track"]}"/>'
        )
        parts.append(
            f'<rect x="{mini_x}" y="{ry - 7}" width="{fill_w:.1f}" height="6" rx="3" fill="{_esc(lang.color)}"/>'
        )
        parts.append(
            f'<text x="{width - 22}" y="{ry}" text-anchor="end" font-family="{FONT_MONO}" '
            f'font-size="10.8" fill="{THEME["text_secondary"]}">{lang.percentage:.1f}%</text>'
        )

    parts.append(
        f'<text x="22" y="{height - 16}" font-family="{FONT_FAMILY}" font-size="9" fill="{THEME["subtle"]}">'
        f"Combined byte share · Owned non-fork repos ({analytics.accounts_total} accounts)</text>"
    )

    return _svg_shell(width, height, "Combined Programming Languages", "\n".join(parts), "grad_langs")


def render_streak_and_accounts(analytics: UnifiedAnalytics) -> str:
    """Card 4: Combined streak stats + masked per-account breakdown."""
    width, height = 440, 326
    s = analytics.streak
    curr = s.current_streak if s else 0
    longest = s.longest_streak if s else 0
    active_days = s.active_days_total if s else 0
    curr_range = (
        f"{s.current_start[5:]} → {s.current_end[5:]}"
        if (s and s.current_start and s.current_end)
        else "No active run"
    )
    long_range = (
        f"{s.longest_start[5:]} → {s.longest_end[5:]}"
        if (s and s.longest_start and s.longest_end)
        else "—"
    )

    parts: List[str] = [
        f'<text x="22" y="34" font-family="{FONT_FAMILY}" font-size="13.5" font-weight="700" '
        f'letter-spacing="1.1" fill="{THEME["title"]}">STREAK &amp; ACCOUNTS</text>',
        f'<text x="{width - 22}" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="10" '
        f'fill="{THEME["muted"]}">{_esc(analytics.timezone_name)}</text>',
    ]

    # Top streak panel (3 tiles)
    panel_w = (width - 44 - 20) / 3
    streak_tiles = [
        ("CURRENT", f"{curr}d", curr_range, THEME["accent_pink"]),
        ("LONGEST", f"{longest}d", long_range, THEME["accent_cyan"]),
        ("ACTIVE DAYS", f"{active_days}", "commit days", THEME["accent_green"]),
    ]
    for idx, (lbl, val, sub, color) in enumerate(streak_tiles):
        tx = 22 + idx * (panel_w + 10)
        parts.append(
            f'<rect x="{tx:.1f}" y="50" width="{panel_w:.1f}" height="80" rx="8" '
            f'fill="{THEME["bg_elevated"]}" stroke="{color}" stroke-opacity="0.35" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{tx + panel_w / 2:.1f}" y="68" text-anchor="middle" font-family="{FONT_FAMILY}" '
            f'font-size="9" font-weight="600" letter-spacing="0.8" fill="{THEME["muted"]}">{lbl}</text>'
        )
        parts.append(
            f'<text x="{tx + panel_w / 2:.1f}" y="99" text-anchor="middle" font-family="{FONT_MONO}" '
            f'font-size="24" font-weight="700" fill="{color}">{_esc(val)}</text>'
        )
        parts.append(
            f'<text x="{tx + panel_w / 2:.1f}" y="118" text-anchor="middle" font-family="{FONT_FAMILY}" '
            f'font-size="8.8" fill="{THEME["text_secondary"]}" fill-opacity="0.8">{_esc(sub)}</text>'
        )

    # Account breakdown table
    parts.append(
        f'<text x="22" y="156" font-family="{FONT_FAMILY}" font-size="10.2" font-weight="700" '
        f'letter-spacing="0.9" fill="{THEME["text_secondary"]}">ACCOUNT-WISE BREAKDOWN (MASKED)</text>'
    )
    # Column headers
    col_x = {"label": 30, "status": 144, "repos": 236, "commits": 298, "stars": 352, "pr": 412}
    hdr_y = 176
    parts.append(
        f'<line x1="22" y1="{hdr_y + 6}" x2="{width - 22}" y2="{hdr_y + 6}" stroke="{THEME["border"]}" stroke-width="1"/>'
    )
    for txt, x, anchor in (
        ("Account", col_x["label"], "start"),
        ("Status", col_x["status"], "start"),
        ("Repos", col_x["repos"], "end"),
        ("Commits", col_x["commits"], "end"),
        ("Stars", col_x["stars"], "end"),
        ("PR/Iss", col_x["pr"], "end"),
    ):
        parts.append(
            f'<text x="{x}" y="{hdr_y}" text-anchor="{anchor}" font-family="{FONT_FAMILY}" '
            f'font-size="9.2" font-weight="600" fill="{THEME["muted"]}">{txt}</text>'
        )

    for idx, acc in enumerate(analytics.accounts[:4]):
        ry = 204 + idx * 34
        st_color = (
            THEME["ok"]
            if acc.status == "ok"
            else (THEME["warning"] if acc.status == "partial" else THEME["error"])
        )
        st_label = "OK" if acc.status == "ok" else ("PARTIAL" if acc.status == "partial" else "N/A")
        pr_iss = (
            f"{acc.prs}/{acc.issues}"
            if (acc.prs is not None and acc.issues is not None)
            else "N/A"
        )
        label_main = acc.display_label.replace("Secondary Account ", "Secondary ").replace("Main Account", "Main")
        parts.append(
            f'<rect x="22" y="{ry - 16}" width="{width - 44}" height="28" rx="6" fill="{THEME["bg_elevated"]}"/>'
        )
        parts.append(
            f'<text x="30" y="{ry + 2}" font-family="{FONT_FAMILY}" font-size="10.5" font-weight="600" '
            f'fill="{THEME["text"]}">{_esc(label_main)}</text>'
        )
        parts.append(
            f'<circle cx="{col_x["status"] + 4}" cy="{ry - 2}" r="3" fill="{st_color}"/>'
        )
        parts.append(
            f'<text x="{col_x["status"] + 12}" y="{ry + 2}" font-family="{FONT_MONO}" font-size="9" '
            f'font-weight="600" fill="{st_color}">{st_label}</text>'
        )
        parts.append(
            f'<text x="{col_x["repos"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_MONO}" '
            f'font-size="10.2" fill="{THEME["text_secondary"]}">{_fmt_int(acc.owned_non_fork_repos)}</text>'
        )
        parts.append(
            f'<text x="{col_x["commits"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_MONO}" '
            f'font-size="10.2" font-weight="700" fill="{THEME["accent_cyan"]}">{_fmt_int(acc.commits)}</text>'
        )
        parts.append(
            f'<text x="{col_x["stars"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_MONO}" '
            f'font-size="10.2" fill="{THEME["accent_amber"]}">{_fmt_int(acc.stars)}</text>'
        )
        parts.append(
            f'<text x="{col_x["pr"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_MONO}" '
            f'font-size="10" fill="{THEME["accent_pink"]}">{_esc(pr_iss)}</text>'
        )

    parts.append(
        f'<text x="22" y="{height - 16}" font-family="{FONT_FAMILY}" font-size="8.8" fill="{THEME["subtle"]}">'
        "Streak: consecutive local days with ≥1 unique commit.</text>"
    )

    return _svg_shell(width, height, "Combined Streak and Account Breakdown", "\n".join(parts), "grad_streak")


def _draw_bar_panel(
    points: List[ActivityPoint],
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    accent: str,
    show_every: int = 1,
) -> List[str]:
    els: List[str] = []
    total = sum(p.count for p in points)
    peak = max((p.count for p in points), default=0)

    els.append(
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="8" '
        f'fill="{THEME["bg_elevated"]}" stroke="{THEME["border"]}" stroke-width="1"/>'
    )
    els.append(
        f'<text x="{x + 12:.1f}" y="{y + 20:.1f}" font-family="{FONT_FAMILY}" font-size="10" '
        f'font-weight="700" letter-spacing="0.7" fill="{THEME["text_secondary"]}">{_esc(title)}</text>'
    )
    els.append(
        f'<text x="{x + w - 12:.1f}" y="{y + 20:.1f}" text-anchor="end" font-family="{FONT_MONO}" '
        f'font-size="10" font-weight="600" fill="{accent}">{total:,} · peak {peak}</text>'
    )

    plot_x = x + 12
    plot_y = y + 34
    plot_w = w - 24
    plot_h = h - 62

    # Baseline
    els.append(
        f'<line x1="{plot_x:.1f}" y1="{plot_y + plot_h:.1f}" x2="{plot_x + plot_w:.1f}" '
        f'y2="{plot_y + plot_h:.1f}" stroke="{THEME["border"]}" stroke-width="1"/>'
    )

    if not points:
        return els

    slot_w = plot_w / len(points)
    bar_w = max(2.0, slot_w * 0.68)
    max_val = max(peak, 1)

    for idx, p in enumerate(points):
        bh = (p.count / max_val) * plot_h if p.count > 0 else 1.5
        bx = plot_x + idx * slot_w + (slot_w - bar_w) / 2
        by = plot_y + plot_h - bh
        fill = accent if p.count > 0 else THEME["track"]
        opacity = "0.92" if p.count > 0 else "0.8"
        els.append(
            f'<rect x="{bx:.2f}" y="{by:.2f}" width="{bar_w:.2f}" height="{bh:.2f}" '
            f'rx="2" fill="{fill}" fill-opacity="{opacity}">'
            f"<title>{_esc(p.label)}: {p.count} commits</title></rect>"
        )
        if show_every > 0 and (idx % show_every == 0 or idx == len(points) - 1):
            els.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{plot_y + plot_h + 15:.1f}" '
                f'text-anchor="middle" font-family="{FONT_FAMILY}" font-size="8.2" '
                f'fill="{THEME["muted"]}">{_esc(p.label)}</text>'
            )
    return els


def _draw_area_panel(
    points: List[ActivityPoint],
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    accent: str,
    grad_id: str,
) -> List[str]:
    els: List[str] = []
    total = sum(p.count for p in points)
    peak = max((p.count for p in points), default=0)

    els.append(
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="8" '
        f'fill="{THEME["bg_elevated"]}" stroke="{THEME["border"]}" stroke-width="1"/>'
    )
    els.append(
        f'<text x="{x + 12:.1f}" y="{y + 20:.1f}" font-family="{FONT_FAMILY}" font-size="10" '
        f'font-weight="700" letter-spacing="0.7" fill="{THEME["text_secondary"]}">{_esc(title)}</text>'
    )
    els.append(
        f'<text x="{x + w - 12:.1f}" y="{y + 20:.1f}" text-anchor="end" font-family="{FONT_MONO}" '
        f'font-size="10" font-weight="600" fill="{accent}">{total:,} · peak {peak}</text>'
    )

    plot_x = x + 14
    plot_y = y + 36
    plot_w = w - 28
    plot_h = h - 64
    base_y = plot_y + plot_h

    els.append(
        f'<line x1="{plot_x:.1f}" y1="{base_y:.1f}" x2="{plot_x + plot_w:.1f}" '
        f'y2="{base_y:.1f}" stroke="{THEME["border"]}" stroke-width="1"/>'
    )

    if len(points) < 2:
        return els

    max_val = max(peak, 1)
    coords: List[Tuple[float, float, ActivityPoint]] = []
    for idx, p in enumerate(points):
        px = plot_x + (idx / (len(points) - 1)) * plot_w
        py = base_y - (p.count / max_val) * plot_h
        coords.append((px, py, p))

    line_d = " ".join(
        (f"M{cx:.2f},{cy:.2f}" if i == 0 else f"L{cx:.2f},{cy:.2f}")
        for i, (cx, cy, _) in enumerate(coords)
    )
    area_d = f"{line_d} L{coords[-1][0]:.2f},{base_y:.2f} L{coords[0][0]:.2f},{base_y:.2f} Z"
    els.append(f'<path d="{area_d}" fill="url(#{grad_id}_area)"/>')
    els.append(
        f'<path d="{line_d}" fill="none" stroke="{accent}" stroke-width="2.2" '
        f'stroke-linecap="round" stroke-linejoin="round"/>'
    )

    for idx, (cx, cy, p) in enumerate(coords):
        dot_color = THEME["accent_pink"] if p.count == peak and peak > 0 else accent
        els.append(
            f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="3" fill="{dot_color}" stroke="{THEME["bg_elevated"]}" stroke-width="1">'
            f"<title>{_esc(p.key)}: {p.count} commits</title></circle>"
        )
        if idx in (0, len(coords) // 2, len(coords) - 1):
            anchor = "start" if idx == 0 else ("end" if idx == len(coords) - 1 else "middle")
            els.append(
                f'<text x="{cx:.1f}" y="{base_y + 15:.1f}" text-anchor="{anchor}" '
                f'font-family="{FONT_FAMILY}" font-size="8.2" fill="{THEME["muted"]}">{_esc(p.label)}</text>'
            )
    return els


def _draw_yearly_panel(
    monthly: List[ActivityPoint],
    yearly: List[ActivityPoint],
    x: float,
    y: float,
    w: float,
    h: float,
) -> List[str]:
    els: List[str] = []
    total_y = sum(p.count for p in yearly)
    els.append(
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="8" '
        f'fill="{THEME["bg_elevated"]}" stroke="{THEME["border"]}" stroke-width="1"/>'
    )
    els.append(
        f'<text x="{x + 12:.1f}" y="{y + 20:.1f}" font-family="{FONT_FAMILY}" font-size="10" '
        f'font-weight="700" letter-spacing="0.7" fill="{THEME["text_secondary"]}">YEARLY &amp; MONTHLY</text>'
    )
    els.append(
        f'<text x="{x + w - 12:.1f}" y="{y + 20:.1f}" text-anchor="end" font-family="{FONT_MONO}" '
        f'font-size="10" font-weight="600" fill="{THEME["title"]}">{total_y:,} total</text>'
    )

    # Monthly bars (top 65%)
    plot_x = x + 12
    plot_y = y + 34
    plot_w = w - 24
    plot_h = 84
    base_y = plot_y + plot_h
    els.append(
        f'<line x1="{plot_x:.1f}" y1="{base_y:.1f}" x2="{plot_x + plot_w:.1f}" '
        f'y2="{base_y:.1f}" stroke="{THEME["border"]}" stroke-width="1"/>'
    )
    max_m = max((p.count for p in monthly), default=1) or 1
    slot_w = plot_w / max(len(monthly), 1)
    bar_w = max(4.0, slot_w * 0.65)
    for idx, p in enumerate(monthly):
        bh = (p.count / max_m) * plot_h if p.count > 0 else 1.5
        bx = plot_x + idx * slot_w + (slot_w - bar_w) / 2
        by = base_y - bh
        els.append(
            f'<rect x="{bx:.2f}" y="{by:.2f}" width="{bar_w:.2f}" height="{bh:.2f}" '
            f'rx="2" fill="{THEME["title"] if p.count > 0 else THEME["track"]}">'
            f"<title>{_esc(p.key)}: {p.count} commits</title></rect>"
        )
        if idx in (0, 3, 6, 9, len(monthly) - 1):
            els.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{base_y + 13:.1f}" text-anchor="middle" '
                f'font-family="{FONT_FAMILY}" font-size="8" fill="{THEME["muted"]}">{_esc(p.label)}</text>'
            )

    # Yearly summary pills (bottom area)
    pill_y = base_y + 24
    shown_years = yearly[-4:]
    pw = (plot_w - max(len(shown_years) - 1, 0) * 6) / max(len(shown_years), 1)
    for idx, yp in enumerate(shown_years):
        px = plot_x + idx * (pw + 6)
        els.append(
            f'<rect x="{px:.1f}" y="{pill_y:.1f}" width="{pw:.1f}" height="28" rx="6" '
            f'fill="{THEME["bg"]}" stroke="{THEME["border_accent"]}" stroke-width="1"/>'
        )
        els.append(
            f'<text x="{px + 8:.1f}" y="{pill_y + 18:.1f}" font-family="{FONT_FAMILY}" '
            f'font-size="9.5" fill="{THEME["muted"]}">{_esc(yp.label)}</text>'
        )
        els.append(
            f'<text x="{px + pw - 8:.1f}" y="{pill_y + 18:.1f}" text-anchor="end" '
            f'font-family="{FONT_MONO}" font-size="10.5" font-weight="700" '
            f'fill="{THEME["accent_cyan"]}">{yp.count:,}</text>'
        )
    return els


def render_activity(analytics: UnifiedAnalytics) -> str:
    """Card 5: Combined daily, weekly, monthly, and yearly activity."""
    width, height = 900, 260
    grad_id = "grad_activity"
    parts: List[str] = [
        f'<text x="24" y="34" font-family="{FONT_FAMILY}" font-size="14" font-weight="700" '
        f'letter-spacing="1.2" fill="{THEME["title"]}">ACTIVITY TRENDS</text>',
        f'<text x="190" y="34" font-family="{FONT_FAMILY}" font-size="11.2" fill="{THEME["muted"]}">'
        f"Daily (30d) · Weekly (12w) · Yearly &amp; Monthly ({_esc(analytics.timezone_name)})</text>",
    ]

    gap = 12
    panel_w = (width - 48 - gap * 2) / 3
    panel_y = 50
    panel_h = 186

    parts.extend(
        _draw_bar_panel(
            analytics.daily_activity,
            24,
            panel_y,
            panel_w,
            panel_h,
            "DAILY (30D)",
            THEME["accent_pink"],
            show_every=10,
        )
    )
    parts.extend(
        _draw_area_panel(
            analytics.weekly_activity,
            24 + panel_w + gap,
            panel_y,
            panel_w,
            panel_h,
            "WEEKLY (12W)",
            THEME["accent_cyan"],
            grad_id,
        )
    )
    parts.extend(
        _draw_yearly_panel(
            analytics.monthly_activity,
            analytics.yearly_activity,
            24 + (panel_w + gap) * 2,
            panel_y,
            panel_w,
            panel_h,
        )
    )

    parts.append(
        f'<text x="24" y="{height - 10}" font-family="{FONT_FAMILY}" font-size="9.5" fill="{THEME["subtle"]}">'
        "Deduplicated commits attributed to author date in configured timezone · "
        f"Ref date: {_esc(analytics.reference_date)}</text>"
    )

    return _svg_shell(width, height, "Daily, Weekly and Yearly Activity", "\n".join(parts), grad_id)


def generate_all_svgs(analytics: UnifiedAnalytics) -> Dict[str, str]:
    """Return mapping of SVG filename -> deterministic SVG XML string."""
    return {
        "stats-overview.svg": render_stats_overview(analytics),
        "heatmap.svg": render_heatmap(analytics),
        "languages.svg": render_languages(analytics),
        "streak-accounts.svg": render_streak_and_accounts(analytics),
        "activity.svg": render_activity(analytics),
    }


def write_svgs_if_changed(output_dir: Path, svgs: Dict[str, str]) -> List[str]:
    """Write SVGs only when content differs. Returns list of updated filenames."""
    output_dir.mkdir(parents=True, exist_ok=True)
    updated: List[str] = []
    for filename, content in svgs.items():
        path = output_dir / filename
        if path.is_file() and path.read_text(encoding="utf-8") == content:
            continue
        path.write_text(content, encoding="utf-8", newline="\n")
        updated.append(filename)
    return updated
