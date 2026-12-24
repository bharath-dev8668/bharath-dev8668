"""Midnight Aurora SVG dashboard generator (pure vector, zero external deps).

All cards lock cleanly onto a 960px grid (960px full-width, 472px half-width).
Every text node is XML-escaped and cards contain zero scripts or remote URLs.
"""

from __future__ import annotations

from datetime import date
from html import escape
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .config import THEME
from .processor import ActivityPoint, UnifiedAnalytics

MONTH_SHORT = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
FONT_SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Inter', 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'Fira Code', 'JetBrains Mono', 'Cascadia Code', Consolas, monospace"


def _esc(val: object) -> str:
    return escape(str(val), quote=True)


def _fmt_int(val: Optional[int]) -> str:
    return "N/A" if val is None else f"{val:,}"


def _fmt_bytes(num_bytes: int) -> str:
    if num_bytes >= 1_000_000:
        return f"{num_bytes / 1_000_000:.1f} MB"
    if num_bytes >= 1_000:
        return f"{num_bytes / 1_000:.0f} KB"
    return f"{num_bytes} B"


def _status_pill(status: str, ok_count: int, total_count: int) -> Tuple[str, str, str]:
    if status == "ok":
        return f"{ok_count}/{total_count} SYNCED", THEME["ok"], "#06211B"
    if status == "partial":
        return f"PARTIAL {ok_count}/{total_count}", THEME["warning"], "#231A06"
    return "UNAVAILABLE", THEME["error"], "#260E12"


def _shell(width: int, height: int, title: str, body: str, gid: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(title)}">\n'
        f"<title>{_esc(title)}</title>\n"
        "<defs>\n"
        f'  <linearGradient id="{gid}_bar" x1="0%" y1="0%" x2="100%" y2="0%">\n'
        f'    <stop offset="0%" stop-color="{THEME["accent_violet"]}"/>\n'
        f'    <stop offset="50%" stop-color="{THEME["accent_cyan"]}"/>\n'
        f'    <stop offset="100%" stop-color="{THEME["accent_blue"]}"/>\n'
        "  </linearGradient>\n"
        f'  <linearGradient id="{gid}_bg" x1="0%" y1="0%" x2="100%" y2="100%">\n'
        f'    <stop offset="0%" stop-color="#090D18"/>\n'
        f'    <stop offset="100%" stop-color="{THEME["bg"]}"/>\n'
        "  </linearGradient>\n"
        f'  <linearGradient id="{gid}_area" x1="0%" y1="0%" x2="0%" y2="100%">\n'
        f'    <stop offset="0%" stop-color="{THEME["accent_cyan"]}" stop-opacity="0.32"/>\n'
        f'    <stop offset="100%" stop-color="{THEME["accent_violet"]}" stop-opacity="0.01"/>\n'
        "  </linearGradient>\n"
        f'  <linearGradient id="{gid}_vbar" x1="0%" y1="0%" x2="0%" y2="100%">\n'
        f'    <stop offset="0%" stop-color="{THEME["accent_cyan"]}"/>\n'
        f'    <stop offset="100%" stop-color="{THEME["accent_violet"]}"/>\n'
        "  </linearGradient>\n"
        "</defs>\n"
        f'<rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="14" '
        f'fill="url(#{gid}_bg)" stroke="{THEME["border"]}" stroke-width="1.2"/>\n'
        f'<rect x="16" y="0.75" width="{width - 32}" height="2" rx="1" fill="url(#{gid}_bar)" fill-opacity="0.85"/>\n'
        f"{body}\n"
        "</svg>\n"
    )


def render_hero(analytics: UnifiedAnalytics) -> str:
    """Minimal, premium Midnight Aurora developer hero banner."""
    w, h = 960, 196
    pill_txt = f"{analytics.accounts_ok}/{analytics.accounts_total} ACCOUNTS · UNIFIED ENGINE"
    pw = max(210, int(len(pill_txt) * 6.4) + 30)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        'role="img" aria-label="Bharath Thommandru — Midnight Aurora Header">\n'
        "<title>Bharath Thommandru — Founder, Full-Stack Developer</title>\n"
        "<defs>\n"
        '  <linearGradient id="hero_bg" x1="0%" y1="0%" x2="100%" y2="100%">\n'
        '    <stop offset="0%" stop-color="#060812"/>\n'
        '    <stop offset="55%" stop-color="#0B1020"/>\n'
        '    <stop offset="100%" stop-color="#070B16"/>\n'
        "  </linearGradient>\n"
        '  <radialGradient id="aurora_left" cx="18%" cy="15%" r="55%">\n'
        '    <stop offset="0%" stop-color="#7C3AED" stop-opacity="0.34"/>\n'
        '    <stop offset="55%" stop-color="#4338CA" stop-opacity="0.10"/>\n'
        '    <stop offset="100%" stop-color="#070A12" stop-opacity="0"/>\n'
        "  </radialGradient>\n"
        '  <radialGradient id="aurora_right" cx="84%" cy="30%" r="50%">\n'
        '    <stop offset="0%" stop-color="#06B6D4" stop-opacity="0.28"/>\n'
        '    <stop offset="55%" stop-color="#3B82F6" stop-opacity="0.09"/>\n'
        '    <stop offset="100%" stop-color="#070A12" stop-opacity="0"/>\n'
        "  </radialGradient>\n"
        '  <linearGradient id="name_grad" x1="0%" y1="0%" x2="100%" y2="0%">\n'
        '    <stop offset="0%" stop-color="#F8FAFC"/>\n'
        '    <stop offset="62%" stop-color="#E2E8F0"/>\n'
        '    <stop offset="100%" stop-color="#7DD3FC"/>\n'
        "  </linearGradient>\n"
        '  <linearGradient id="horizon" x1="0%" y1="0%" x2="100%" y2="0%">\n'
        '    <stop offset="0%" stop-color="#8B5CF6" stop-opacity="0"/>\n'
        '    <stop offset="28%" stop-color="#8B5CF6" stop-opacity="0.85"/>\n'
        '    <stop offset="55%" stop-color="#22D3EE" stop-opacity="0.95"/>\n'
        '    <stop offset="78%" stop-color="#60A5FA" stop-opacity="0.7"/>\n'
        '    <stop offset="100%" stop-color="#60A5FA" stop-opacity="0"/>\n'
        "  </linearGradient>\n"
        '  <pattern id="grid_mesh" width="32" height="32" patternUnits="userSpaceOnUse">\n'
        '    <path d="M 32 0 L 0 0 0 32" fill="none" stroke="#94A3B8" stroke-opacity="0.045" stroke-width="1"/>\n'
        "  </pattern>\n"
        "</defs>\n"
        f'<rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="url(#hero_bg)" stroke="{THEME["border"]}" stroke-width="1.2"/>\n'
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="16" fill="url(#grid_mesh)"/>\n'
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="16" fill="url(#aurora_left)"/>\n'
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="16" fill="url(#aurora_right)"/>\n'
        f'<rect x="{(w - pw) / 2:.1f}" y="30" width="{pw}" height="24" rx="12" fill="#0F172A" fill-opacity="0.8" stroke="#38BDF8" stroke-opacity="0.35" stroke-width="1"/>\n'
        f'<circle cx="{(w - pw) / 2 + 13:.1f}" cy="42" r="3" fill="{THEME["ok"]}"/>\n'
        f'<text x="{w / 2 + 6:.1f}" y="45.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.2" font-weight="600" letter-spacing="0.9" fill="{THEME["accent_cyan"]}">{_esc(pill_txt)}</text>\n'
        f'<text x="{w / 2}" y="106" text-anchor="middle" font-family="{FONT_SANS}" font-size="40" font-weight="800" letter-spacing="1.4" fill="url(#name_grad)">BHARATH THOMMANDRU</text>\n'
        f'<text x="{w / 2}" y="138" text-anchor="middle" font-family="{FONT_SANS}" font-size="14.5" font-weight="500" letter-spacing="0.5" fill="{THEME["text_secondary"]}">Founder  ·  Full-Stack Developer  ·  AI &amp; Automation</text>\n'
        f'<text x="{w / 2}" y="160" text-anchor="middle" font-family="{FONT_MONO}" font-size="10.5" fill="{THEME["muted"]}">Building practical SaaS platforms, desktop tools &amp; intelligent workflows from India</text>\n'
        f'<rect x="80" y="{h - 3}" width="{w - 160}" height="2" rx="1" fill="url(#horizon)"/>\n'
        "</svg>\n"
    )


def render_divider() -> str:
    """Thin Midnight Aurora gradient section divider."""
    w, h = 960, 4
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="presentation">\n'
        "<defs>\n"
        '  <linearGradient id="div_g" x1="0%" y1="0%" x2="100%" y2="0%">\n'
        '    <stop offset="0%" stop-color="#8B5CF6" stop-opacity="0"/>\n'
        '    <stop offset="30%" stop-color="#8B5CF6" stop-opacity="0.7"/>\n'
        '    <stop offset="50%" stop-color="#22D3EE" stop-opacity="0.9"/>\n'
        '    <stop offset="70%" stop-color="#60A5FA" stop-opacity="0.7"/>\n'
        '    <stop offset="100%" stop-color="#60A5FA" stop-opacity="0"/>\n'
        "  </linearGradient>\n"
        "</defs>\n"
        f'<rect x="0" y="1" width="{w}" height="1.8" rx="1" fill="url(#div_g)"/>\n'
        "</svg>\n"
    )


def render_stats_overview(analytics: UnifiedAnalytics) -> str:
    """Card A: Main unified overview (7 KPI tiles + intelligence ribbon)."""
    w, h = 960, 228
    pill_txt, pill_fg, pill_bg = _status_pill(
        analytics.overall_status, analytics.accounts_ok, analytics.accounts_total
    )
    pill_w = max(122, int(len(pill_txt) * 7.2) + 28)
    pill_x = w - 24 - pill_w

    contrib_val = _fmt_int(analytics.contributions_total)
    contrib_sub = f"{analytics.contributions_indexed_accounts}/{analytics.accounts_total} indexed*"

    kpis = [
        ("UNIQUE COMMITS", _fmt_int(analytics.total_commits), f"{analytics.non_default_branch_commits} non-default", THEME["accent_cyan"]),
        ("CONTRIBUTIONS", contrib_val, contrib_sub, THEME["accent_indigo"]),
        ("REPOSITORIES", _fmt_int(analytics.total_repos_non_fork), f"{analytics.total_repos_public} pub · {analytics.total_repos_private} priv", THEME["title"]),
        ("STARS", _fmt_int(analytics.total_stars), "owned repos", THEME["accent_amber"]),
        ("FORKS", _fmt_int(analytics.total_forks), f"{analytics.total_repos_forks_excluded} forks excl.", THEME["accent_blue"]),
        ("MERGED PRs", _fmt_int(analytics.prs_merged), f"{analytics.total_prs} total · {analytics.prs_open} open", THEME["accent_pink"]),
        ("ISSUES", _fmt_int(analytics.total_issues), f"{analytics.issues_open} open · {analytics.issues_closed} closed", THEME["accent_green"]),
    ]

    parts: List[str] = [
        f'<text x="24" y="34" font-family="{FONT_SANS}" font-size="13.5" font-weight="700" letter-spacing="1.2" fill="{THEME["title"]}">DEVELOPER INTELLIGENCE OVERVIEW</text>',
        f'<text x="328" y="34" font-family="{FONT_SANS}" font-size="11" fill="{THEME["muted"]}">Unified across {analytics.accounts_total} GitHub accounts</text>',
        f'<rect x="{pill_x}" y="17" width="{pill_w}" height="24" rx="12" fill="{pill_bg}" stroke="{pill_fg}" stroke-opacity="0.45" stroke-width="1"/>',
        f'<circle cx="{pill_x + 12}" cy="29" r="3.2" fill="{pill_fg}"/>',
        f'<text x="{pill_x + 22}" y="33" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{pill_fg}">{_esc(pill_txt)}</text>',
    ]

    gap = 10
    card_w = (w - 48 - gap * 6) / 7
    cy, ch = 54, 108

    for idx, (label, val, sub, accent) in enumerate(kpis):
        x = 24 + idx * (card_w + gap)
        parts.append(
            f'<rect x="{x:.1f}" y="{cy}" width="{card_w:.1f}" height="{ch}" rx="10" '
            f'fill="{THEME["bg_elevated"]}" stroke="{THEME["border"]}" stroke-width="1"/>'
        )
        parts.append(
            f'<rect x="{x + 12:.1f}" y="{cy + 13}" width="22" height="3" rx="1.5" fill="{accent}"/>'
        )
        parts.append(
            f'<text x="{x + 12:.1f}" y="{cy + 36}" font-family="{FONT_SANS}" font-size="8.6" '
            f'font-weight="700" letter-spacing="0.7" fill="{THEME["muted"]}">{_esc(label)}</text>'
        )
        parts.append(
            f'<text x="{x + 12:.1f}" y="{cy + 72}" font-family="{FONT_MONO}" font-size="22.5" '
            f'font-weight="700" fill="{THEME["text"]}">{_esc(val)}</text>'
        )
        parts.append(
            f'<text x="{x + 12:.1f}" y="{cy + 92}" font-family="{FONT_SANS}" font-size="8.6" '
            f'fill="{THEME["text_secondary"]}" fill-opacity="0.82">{_esc(sub)}</text>'
        )

    # Secondary telemetry ribbon
    ry = 175
    parts.append(
        f'<rect x="24" y="{ry}" width="{w - 48}" height="28" rx="7" fill="{THEME["bg_subtle"]}" '
        f'stroke="{THEME["border"]}" stroke-width="1"/>'
    )
    ribbon = (
        f"Self-authored: {analytics.commits_self_authored:,}  ·  "
        f"Branches: {analytics.total_branches:,}  ·  "
        f"Releases: {analytics.total_releases:,}  ·  "
        f"Watchers: {analytics.total_watchers:,}  ·  "
        f"PR reviews: {analytics.pr_reviews_total:,}  ·  "
        f"Bot PRs excl: {analytics.bot_prs_excluded:,}"
    )
    parts.append(
        f'<text x="36" y="{ry + 18}" font-family="{FONT_MONO}" font-size="9.3" fill="{THEME["text_secondary"]}">{_esc(ribbon)}</text>'
    )
    parts.append(
        f'<text x="{w - 36}" y="{ry + 18}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.2" '
        f'fill="{THEME["accent_cyan"]}">Updated {_esc(analytics.updated_at_display)}</text>'
    )

    note = "*Contributions reflect GitHub's native graph only (never substituted with raw commits). SHA-deduplicated across all branches."
    parts.append(
        f'<text x="24" y="218" font-family="{FONT_SANS}" font-size="8.9" fill="{THEME["subtle"]}">{_esc(note)}</text>'
    )
    return _shell(w, h, "Unified Developer Intelligence Overview", "\n".join(parts), "ov")


def render_heatmap(analytics: UnifiedAnalytics) -> str:
    """Card B: Combined 53-week commit heatmap with Midnight Aurora intensity ramp."""
    w, h = 960, 214
    ramps = (THEME["heat_0"], THEME["heat_1"], THEME["heat_2"], THEME["heat_3"], THEME["heat_4"])

    parts: List[str] = [
        f'<text x="24" y="34" font-family="{FONT_SANS}" font-size="13.5" font-weight="700" letter-spacing="1.2" fill="{THEME["title"]}">COMMIT ACTIVITY HEATMAP</text>',
        f'<text x="262" y="34" font-family="{FONT_SANS}" font-size="11" fill="{THEME["muted"]}">All branches · SHA-deduplicated · {_esc(analytics.heatmap_start)} → {_esc(analytics.heatmap_end)}</text>',
        f'<text x="{w - 24}" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" font-weight="700" fill="{THEME["accent_cyan"]}">{_fmt_int(analytics.heatmap_total)} commits</text>',
    ]

    gx, gy = 58, 68
    cs, cg = 13.7, 2.9
    step = cs + cg

    for row, lbl in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        parts.append(
            f'<text x="{gx - 9}" y="{gy + row * step + cs * 0.78:.1f}" text-anchor="end" '
            f'font-family="{FONT_SANS}" font-size="9.5" fill="{THEME["muted"]}">{lbl}</text>'
        )

    last_lbl_x = -40.0
    prev_m: Optional[int] = None
    for idx, cell in enumerate(analytics.heatmap_cells):
        col = idx // 7
        row = idx % 7
        x = gx + col * step
        y = gy + row * step
        if row == 0:
            try:
                m_num = date.fromisoformat(cell.date).month
            except ValueError:
                m_num = None
            if m_num is not None and m_num != prev_m and (x - last_lbl_x) >= 36:
                parts.append(
                    f'<text x="{x:.1f}" y="{gy - 9}" font-family="{FONT_SANS}" font-size="9.5" '
                    f'fill="{THEME["muted"]}">{MONTH_SHORT[m_num - 1]}</text>'
                )
                last_lbl_x = x
                prev_m = m_num
        fill = ramps[max(0, min(4, cell.level))]
        word = "commit" if cell.count == 1 else "commits"
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{cs:.1f}" height="{cs:.1f}" rx="3" fill="{fill}">'
            f"<title>{_esc(cell.date)}: {cell.count} {word}</title></rect>"
        )

    footer_left = (
        f"Native GitHub contributions: {_fmt_int(analytics.contributions_total)} "
        f"({analytics.contributions_indexed_accounts}/{analytics.accounts_total} accounts indexed, "
        f"{analytics.contributions_active_days} active days)"
    )
    parts.append(
        f'<text x="24" y="196" font-family="{FONT_SANS}" font-size="9.8" fill="{THEME["text_secondary"]}">{_esc(footer_left)}</text>'
    )

    lx = w - 24 - (5 * 13 + 74)
    parts.append(f'<text x="{lx}" y="196" font-family="{FONT_SANS}" font-size="9.5" fill="{THEME["muted"]}">Less</text>')
    for lvl, col_hex in enumerate(ramps):
        parts.append(f'<rect x="{lx + 28 + lvl * 13}" y="186" width="10" height="10" rx="2" fill="{col_hex}"/>')
    parts.append(f'<text x="{lx + 28 + 5 * 13 + 4}" y="196" font-family="{FONT_SANS}" font-size="9.5" fill="{THEME["muted"]}">More</text>')

    return _shell(w, h, "Combined Commit Activity Heatmap", "\n".join(parts), "hm")


def _panel_frame(x: float, y: float, w: float, h: float, title: str, right: str, accent: str) -> List[str]:
    return [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="10" fill="{THEME["bg_elevated"]}" stroke="{THEME["border"]}" stroke-width="1"/>',
        f'<text x="{x + 12:.1f}" y="{y + 21:.1f}" font-family="{FONT_SANS}" font-size="9.6" font-weight="700" letter-spacing="0.8" fill="{THEME["text_secondary"]}">{_esc(title)}</text>',
        f'<text x="{x + w - 12:.1f}" y="{y + 21:.1f}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.4" font-weight="600" fill="{accent}">{_esc(right)}</text>',
    ]


def _bar_chart_panel(
    points: List[ActivityPoint],
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    accent: str,
    label_indices: Tuple[int, ...],
    use_vgrad: Optional[str] = None,
) -> List[str]:
    total = sum(p.count for p in points)
    peak = max((p.count for p in points), default=0)
    els = _panel_frame(x, y, w, h, title, f"{total:,} · pk {peak}", accent)
    px, py, pw, ph = x + 12, y + 36, w - 24, h - 64
    base_y = py + ph
    els.append(f'<line x1="{px:.1f}" y1="{base_y:.1f}" x2="{px + pw:.1f}" y2="{base_y:.1f}" stroke="{THEME["border"]}" stroke-width="1"/>')
    if not points:
        return els
    slot_w = pw / len(points)
    bar_w = max(2.2, min(38.0, slot_w * 0.64))
    max_v = max(peak, 1)
    for idx, p in enumerate(points):
        bh = (p.count / max_v) * ph if p.count > 0 else 1.5
        bx = px + idx * slot_w + (slot_w - bar_w) / 2
        by = base_y - bh
        fill = (f"url(#{use_vgrad})" if (use_vgrad and p.count > 0) else (accent if p.count > 0 else THEME["track"]))
        els.append(
            f'<rect x="{bx:.2f}" y="{by:.2f}" width="{bar_w:.2f}" height="{bh:.2f}" rx="2.2" fill="{fill}">'
            f"<title>{_esc(p.key)}: {p.count} commits</title></rect>"
        )
        if idx in label_indices:
            els.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{base_y + 15:.1f}" text-anchor="middle" '
                f'font-family="{FONT_SANS}" font-size="8.2" fill="{THEME["muted"]}">{_esc(p.label)}</text>'
            )
    return els


def _area_chart_panel(
    points: List[ActivityPoint],
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    accent: str,
    gid: str,
) -> List[str]:
    total = sum(p.count for p in points)
    peak = max((p.count for p in points), default=0)
    els = _panel_frame(x, y, w, h, title, f"{total:,} · pk {peak}", accent)
    px, py, pw, ph = x + 12, y + 36, w - 24, h - 64
    base_y = py + ph
    els.append(f'<line x1="{px:.1f}" y1="{base_y:.1f}" x2="{px + pw:.1f}" y2="{base_y:.1f}" stroke="{THEME["border"]}" stroke-width="1"/>')
    if len(points) < 2:
        return els
    max_v = max(peak, 1)
    coords = [
        (px + (i / (len(points) - 1)) * pw, base_y - (p.count / max_v) * ph, p)
        for i, p in enumerate(points)
    ]
    line_d = " ".join((f"M{cx:.2f},{cy:.2f}" if i == 0 else f"L{cx:.2f},{cy:.2f}") for i, (cx, cy, _) in enumerate(coords))
    area_d = f"{line_d} L{coords[-1][0]:.2f},{base_y:.2f} L{coords[0][0]:.2f},{base_y:.2f} Z"
    els.append(f'<path d="{area_d}" fill="url(#{gid}_area)"/>')
    els.append(f'<path d="{line_d}" fill="none" stroke="{accent}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>')
    for i, (cx, cy, p) in enumerate(coords):
        dot_c = THEME["accent_pink"] if (p.count == peak and peak > 0) else accent
        els.append(
            f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="2.8" fill="{dot_c}" stroke="{THEME["bg_elevated"]}" stroke-width="1">'
            f"<title>{_esc(p.key)}: {p.count} commits</title></circle>"
        )
        if i in (0, len(coords) - 1):
            anc = "start" if i == 0 else "end"
            els.append(f'<text x="{cx:.1f}" y="{base_y + 15:.1f}" text-anchor="{anc}" font-family="{FONT_SANS}" font-size="8.2" fill="{THEME["muted"]}">{_esc(p.label)}</text>')
    return els


def render_activity_timeline(analytics: UnifiedAnalytics) -> str:
    """Card C: 4-panel timeline — Yearly, Monthly (12m), Weekly (12w), Daily (30d)."""
    w, h = 960, 276
    gid = "tl"
    parts: List[str] = [
        f'<text x="24" y="34" font-family="{FONT_SANS}" font-size="13.5" font-weight="700" letter-spacing="1.2" fill="{THEME["title"]}">ACTIVITY TIMELINE</text>',
        f'<text x="192" y="34" font-family="{FONT_SANS}" font-size="11" fill="{THEME["muted"]}">Yearly · Monthly (12m) · Weekly (12w) · Daily (30d) in {_esc(analytics.timezone_name)}</text>',
    ]

    gap = 12
    # Width split: Yearly narrow (170), Monthly (260), Weekly (245), Daily (213) -> total = 888 + 36 = 924 -> +24*2? wait 960-48 = 912!
    # 168 + 256 + 240 + 212 + 36 = 912 exact!
    pw_y, pw_m, pw_w, pw_d = 168, 256, 240, 212
    py, ph = 52, 194
    x0 = 24
    x1 = x0 + pw_y + gap
    x2 = x1 + pw_m + gap
    x3 = x2 + pw_w + gap

    y_pts = analytics.yearly_activity[-5:]
    parts.extend(_bar_chart_panel(y_pts, x0, py, pw_y, ph, "YEARLY", THEME["accent_blue"], tuple(range(len(y_pts))), use_vgrad=f"{gid}_vbar"))
    m_pts = analytics.monthly_activity
    parts.extend(_bar_chart_panel(m_pts, x1, py, pw_m, ph, "MONTHLY (12M)", THEME["title"], (0, 3, 6, 9, len(m_pts) - 1)))
    parts.extend(_area_chart_panel(analytics.weekly_activity, x2, py, pw_w, ph, "WEEKLY (12W)", THEME["accent_cyan"], gid))
    d_pts = analytics.daily_activity
    parts.extend(_bar_chart_panel(d_pts, x3, py, pw_d, ph, "DAILY (30D)", THEME["accent_pink"], (0, len(d_pts) // 2, len(d_pts) - 1)))

    parts.append(
        f'<text x="24" y="262" font-family="{FONT_SANS}" font-size="9" fill="{THEME["subtle"]}">'
        f"Commit timestamps bucketed to authored date in {_esc(analytics.timezone_name)} · "
        f"Repos created by year: "
        + ", ".join(f"{p.label}: {p.count}" for p in analytics.repos_created_by_year[-4:])
        + "</text>"
    )
    return _shell(w, h, "Activity Timeline", "\n".join(parts), gid)


def render_account_breakdown(analytics: UnifiedAnalytics) -> str:
    """Card D: Privacy-safe 3-account breakdown + combined totals."""
    w, h = 472, 326
    parts: List[str] = [
        f'<text x="22" y="34" font-family="{FONT_SANS}" font-size="13" font-weight="700" letter-spacing="1.1" fill="{THEME["title"]}">ACCOUNT BREAKDOWN</text>',
        f'<text x="{w - 22}" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{THEME["muted"]}">PRIVACY-MASKED</text>',
    ]

    cols = {"name": 28, "st": 128, "repos": 196, "uniq": 258, "auth": 324, "pr": 388, "contrib": 448}
    hy = 64
    for txt, cx, anc in (
        ("Account", cols["name"], "start"),
        ("Status", cols["st"], "start"),
        ("Repos", cols["repos"], "end"),
        ("Commits", cols["uniq"], "end"),
        ("Self", cols["auth"], "end"),
        ("PR/Iss", cols["pr"], "end"),
        ("Contrib*", cols["contrib"], "end"),
    ):
        parts.append(
            f'<text x="{cx}" y="{hy}" text-anchor="{anc}" font-family="{FONT_SANS}" font-size="9" font-weight="700" fill="{THEME["muted"]}">{txt}</text>'
        )
    parts.append(f'<line x1="20" y1="{hy + 8}" x2="{w - 20}" y2="{hy + 8}" stroke="{THEME["border"]}" stroke-width="1"/>')

    for idx, acc in enumerate(analytics.accounts[:3]):
        ry = 104 + idx * 44
        st_c = THEME["ok"] if acc.status == "ok" else (THEME["warning"] if acc.status == "partial" else THEME["error"])
        st_lbl = "OK" if acc.status == "ok" else ("PART" if acc.status == "partial" else "N/A")
        label = acc.display_label.replace("Main Account", "Main").replace("Secondary Account ", "Secondary ")
        pr_iss = f"{acc.prs_total}/{acc.issues_total}" if (acc.prs_total is not None and acc.issues_total is not None) else "N/A"
        if acc.contributions_total is None:
            c_txt = "N/A"
            c_col = THEME["warning"]
        elif acc.contributions_indexed is False:
            c_txt = "0*"
            c_col = THEME["muted"]
        else:
            c_txt = f"{acc.contributions_total:,}"
            c_col = THEME["accent_indigo"]

        parts.append(f'<rect x="20" y="{ry - 21}" width="{w - 40}" height="36" rx="8" fill="{THEME["bg_elevated"]}" stroke="{THEME["border"]}" stroke-width="0.9"/>')
        parts.append(f'<text x="{cols["name"]}" y="{ry + 1}" font-family="{FONT_SANS}" font-size="10.8" font-weight="700" fill="{THEME["text"]}">{_esc(label)}</text>')
        parts.append(f'<circle cx="{cols["st"] + 4}" cy="{ry - 3}" r="2.8" fill="{st_c}"/>')
        parts.append(f'<text x="{cols["st"] + 12}" y="{ry + 1}" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{st_c}">{st_lbl}</text>')
        parts.append(f'<text x="{cols["repos"]}" y="{ry + 1}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{THEME["text_secondary"]}">{_fmt_int(acc.owned_non_fork_repos)}</text>')
        parts.append(f'<text x="{cols["uniq"]}" y="{ry + 1}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" font-weight="700" fill="{THEME["accent_cyan"]}">{_fmt_int(acc.commits_total)}</text>')
        parts.append(f'<text x="{cols["auth"]}" y="{ry + 1}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{THEME["accent_blue"]}">{_fmt_int(acc.commits_self_authored)}</text>')
        parts.append(f'<text x="{cols["pr"]}" y="{ry + 1}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.6" fill="{THEME["accent_pink"]}">{_esc(pr_iss)}</text>')
        parts.append(f'<text x="{cols["contrib"]}" y="{ry + 1}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{c_col}">{_esc(c_txt)}</text>')

    # Combined summary row
    ty = 242
    parts.append(f'<rect x="20" y="{ty - 21}" width="{w - 40}" height="38" rx="8" fill="{THEME["bg_subtle"]}" stroke="{THEME["border_glow"]}" stroke-width="1"/>')
    parts.append(f'<text x="{cols["name"]}" y="{ty + 2}" font-family="{FONT_SANS}" font-size="10.8" font-weight="800" fill="{THEME["title"]}">Combined</text>')
    parts.append(f'<text x="{cols["st"]}" y="{ty + 2}" font-family="{FONT_MONO}" font-size="8.6" font-weight="600" fill="{THEME["muted"]}">{analytics.accounts_ok}/{analytics.accounts_total} OK</text>')
    parts.append(f'<text x="{cols["repos"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" font-weight="700" fill="{THEME["text"]}">{analytics.total_repos_non_fork:,}</text>')
    parts.append(f'<text x="{cols["uniq"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" font-weight="800" fill="{THEME["accent_cyan"]}">{analytics.total_commits:,}</text>')
    parts.append(f'<text x="{cols["auth"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" font-weight="700" fill="{THEME["accent_blue"]}">{analytics.commits_self_authored:,}</text>')
    parts.append(f'<text x="{cols["pr"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.8" font-weight="700" fill="{THEME["accent_pink"]}">{analytics.total_prs}/{analytics.total_issues}</text>')
    parts.append(f'<text x="{cols["contrib"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" font-weight="700" fill="{THEME["accent_indigo"]}">{_fmt_int(analytics.contributions_total)}</text>')

    parts.append(
        f'<text x="22" y="284" font-family="{FONT_SANS}" font-size="8.6" fill="{THEME["muted"]}">'
        "Self = commits authored by that account (combined includes cross-account authored).</text>"
    )
    parts.append(
        f'<text x="22" y="300" font-family="{FONT_SANS}" font-size="8.5" fill="{THEME["subtle"]}">'
        "*0* = GitHub native graph returned 0 (unindexed/suppressed) despite linked commits.</text>"
    )
    return _shell(w, h, "Account-Wise Breakdown", "\n".join(parts), "ab")


def render_repo_insights(analytics: UnifiedAnalytics) -> str:
    """Card E: Repository visibility, health chips, and combined language distribution."""
    w, h = 472, 326
    total_bytes = sum(l.bytes for l in analytics.languages)
    parts: List[str] = [
        f'<text x="22" y="34" font-family="{FONT_SANS}" font-size="13" font-weight="700" letter-spacing="1.1" fill="{THEME["title"]}">REPOSITORY INSIGHTS</text>',
        f'<text x="{w - 22}" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="9.8" fill="{THEME["accent_cyan"]}">{_fmt_bytes(total_bytes)}</text>',
    ]

    # Public vs Private split bar
    nf = max(analytics.total_repos_non_fork, 1)
    pub_w = (analytics.total_repos_public / nf) * (w - 44)
    parts.append(f'<text x="22" y="56" font-family="{FONT_SANS}" font-size="9.2" fill="{THEME["text_secondary"]}">Public: {analytics.total_repos_public}</text>')
    parts.append(f'<text x="{w - 22}" y="56" text-anchor="end" font-family="{FONT_SANS}" font-size="9.2" fill="{THEME["title"]}">Private: {analytics.total_repos_private}  (names hidden)</text>')
    parts.append('<clipPath id="vis_clip"><rect x="22" y="63" width="428" height="8" rx="4"/></clipPath>')
    parts.append('<g clip-path="url(#vis_clip)">')
    parts.append(f'<rect x="22" y="63" width="{pub_w:.1f}" height="8" fill="{THEME["accent_cyan"]}"/>')
    parts.append(f'<rect x="{22 + pub_w:.1f}" y="63" width="{max(0.0, 428 - pub_w):.1f}" height="8" fill="{THEME["accent_violet"]}"/>')
    parts.append("</g>")

    # Compact chips row
    chips = [
        ("STARS", analytics.total_stars, THEME["accent_amber"]),
        ("FORKS", analytics.total_forks, THEME["accent_blue"]),
        ("WATCH", analytics.total_watchers, THEME["accent_green"]),
        ("RELEASE", analytics.total_releases, THEME["accent_pink"]),
        ("BRANCH", analytics.total_branches, THEME["accent_cyan"]),
    ]
    cw = (w - 44 - 32) / 5
    for idx, (lbl, val, col) in enumerate(chips):
        cx = 22 + idx * (cw + 8)
        parts.append(f'<rect x="{cx:.1f}" y="82" width="{cw:.1f}" height="38" rx="7" fill="{THEME["bg_elevated"]}" stroke="{THEME["border"]}" stroke-width="0.9"/>')
        parts.append(f'<text x="{cx + cw / 2:.1f}" y="96" text-anchor="middle" font-family="{FONT_SANS}" font-size="7.8" font-weight="700" letter-spacing="0.6" fill="{THEME["muted"]}">{lbl}</text>')
        parts.append(f'<text x="{cx + cw / 2:.1f}" y="112" text-anchor="middle" font-family="{FONT_MONO}" font-size="13" font-weight="700" fill="{col}">{val:,}</text>')

    # Language stacked bar
    parts.append(f'<text x="22" y="142" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" letter-spacing="0.8" fill="{THEME["text_secondary"]}">COMBINED LANGUAGES</text>')
    bx, by, bw, bh = 22, 150, w - 44, 10
    parts.append(f'<clipPath id="lang_clip"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="5"/></clipPath>')
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="5" fill="{THEME["track"]}"/>')
    if total_bytes > 0:
        parts.append('<g clip-path="url(#lang_clip)">')
        cur_x = float(bx)
        for lang in analytics.languages:
            sw = max(1.5, (lang.bytes / total_bytes) * bw)
            parts.append(f'<rect x="{cur_x:.2f}" y="{by}" width="{sw:.2f}" height="{bh}" fill="{_esc(lang.color)}"/>')
            cur_x += sw
        parts.append("</g>")

    # 2-column compact legend (up to 8 languages)
    for idx, lang in enumerate(analytics.languages[:8]):
        col_i = idx % 2
        row_i = idx // 2
        lx = 22 + col_i * 222
        ly = 186 + row_i * 30
        parts.append(f'<circle cx="{lx + 5}" cy="{ly - 3}" r="4.2" fill="{_esc(lang.color)}"/>')
        parts.append(f'<text x="{lx + 16}" y="{ly}" font-family="{FONT_SANS}" font-size="10.8" font-weight="600" fill="{THEME["text"]}">{_esc(lang.name)}</text>')
        parts.append(f'<text x="{lx + 206}" y="{ly}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{THEME["text_secondary"]}">{lang.percentage:.1f}%</text>')
        # Mini bar underneath
        parts.append(f'<rect x="{lx + 16}" y="{ly + 6}" width="190" height="4" rx="2" fill="{THEME["track"]}"/>')
        fw = max(2.0, (lang.percentage / 100.0) * 190)
        parts.append(f'<rect x="{lx + 16}" y="{ly + 6}" width="{fw:.1f}" height="4" rx="2" fill="{_esc(lang.color)}"/>')

    parts.append(
        f'<text x="22" y="310" font-family="{FONT_SANS}" font-size="8.6" fill="{THEME["subtle"]}">'
        f"Owned non-fork repos ({analytics.total_repos_owned} owned · {analytics.total_repos_accessible} accessible) · Forks excluded.</text>"
    )
    return _shell(w, h, "Repository Insights and Language Distribution", "\n".join(parts), "ri")


def render_consistency(analytics: UnifiedAnalytics) -> str:
    """Card F: Engineering consistency (streaks, peaks) + commit authorship transparency."""
    w, h = 960, 186
    s = analytics.streak
    curr = s.current_streak if s else 0
    longest = s.longest_streak if s else 0
    active_days = s.active_days_total if s else 0
    peak_yr = f"{s.most_active_year}" if (s and s.most_active_year) else "—"
    peak_yr_sub = f"{s.most_active_year_count:,} commits" if (s and s.most_active_year) else "no data"
    peak_mo = f"{s.most_active_month}" if (s and s.most_active_month) else "—"
    peak_mo_sub = f"{s.most_active_month_count:,} commits" if (s and s.most_active_month) else "no data"

    parts: List[str] = [
        f'<text x="24" y="33" font-family="{FONT_SANS}" font-size="13.2" font-weight="700" letter-spacing="1.1" fill="{THEME["title"]}">ENGINEERING CONSISTENCY</text>',
        f'<text x="516" y="33" font-family="{FONT_SANS}" font-size="11.2" font-weight="700" letter-spacing="0.9" fill="{THEME["text_secondary"]}">COMMIT AUTHORSHIP &amp; SCOPE</text>',
    ]

    # Left half: 5 compact metric tiles (472px total from x=24 to x=496)
    tiles = [
        ("CURRENT", f"{curr}d", "streak", THEME["accent_pink"]),
        ("LONGEST", f"{longest}d", f"{s.longest_start[5:]}→{s.longest_end[5:]}" if (s and s.longest_start and s.longest_end) else "—", THEME["accent_cyan"]),
        ("ACTIVE DAYS", f"{active_days}", "commit days", THEME["accent_green"]),
        ("PEAK YEAR", peak_yr, peak_yr_sub, THEME["accent_blue"]),
        ("PEAK MONTH", peak_mo, peak_mo_sub, THEME["title"]),
    ]
    tw = (472 - 32) / 5
    for idx, (lbl, val, sub, accent) in enumerate(tiles):
        tx = 24 + idx * (tw + 8)
        fs = 12.6 if idx == 4 else (16.5 if idx == 3 else 20)
        parts.append(f'<rect x="{tx:.1f}" y="48" width="{tw:.1f}" height="88" rx="9" fill="{THEME["bg_elevated"]}" stroke="{accent}" stroke-opacity="0.3" stroke-width="1"/>')
        parts.append(f'<text x="{tx + tw / 2:.1f}" y="66" text-anchor="middle" font-family="{FONT_SANS}" font-size="7.8" font-weight="700" letter-spacing="0.6" fill="{THEME["muted"]}">{lbl}</text>')
        parts.append(f'<text x="{tx + tw / 2:.1f}" y="100" text-anchor="middle" font-family="{FONT_MONO}" font-size="{fs}" font-weight="700" fill="{accent}">{_esc(val)}</text>')
        parts.append(f'<text x="{tx + tw / 2:.1f}" y="120" text-anchor="middle" font-family="{FONT_SANS}" font-size="8" fill="{THEME["text_secondary"]}">{_esc(sub)}</text>')

    # Divider line between left and right halves
    parts.append(f'<line x1="504" y1="22" x2="504" y2="144" stroke="{THEME["border"]}" stroke-width="1"/>')

    # Right half: Segmented authorship bar (x=516, width=420)
    rx, rw = 516, 420
    tot = max(analytics.total_commits, 1)
    segs = [
        ("Self-authored (3 accounts)", analytics.commits_self_authored, THEME["accent_cyan"]),
        ("External collaborators", analytics.commits_external_human, THEME["accent_blue"]),
        ("Bot commits", analytics.commits_bot, THEME["accent_amber"]),
        ("Unlinked email", analytics.commits_unlinked, THEME["subtle"]),
    ]
    parts.append(f'<clipPath id="auth_clip"><rect x="{rx}" y="52" width="{rw}" height="12" rx="6"/></clipPath>')
    parts.append(f'<rect x="{rx}" y="52" width="{rw}" height="12" rx="6" fill="{THEME["track"]}"/>')
    parts.append('<g clip-path="url(#auth_clip)">')
    cx = float(rx)
    for _, cnt, col in segs:
        if cnt <= 0:
            continue
        sw = max(2.0, (cnt / tot) * rw)
        parts.append(f'<rect x="{cx:.2f}" y="52" width="{sw:.2f}" height="12" fill="{col}"/>')
        cx += sw
    parts.append("</g>")

    for idx, (lbl, cnt, col) in enumerate(segs):
        col_i = idx % 2
        row_i = idx // 2
        lx = rx + col_i * 218
        ly = 86 + row_i * 24
        pct = (cnt / tot) * 100.0 if analytics.total_commits > 0 else 0.0
        parts.append(f'<circle cx="{lx + 4}" cy="{ly - 3}" r="3.6" fill="{col}"/>')
        parts.append(f'<text x="{lx + 13}" y="{ly}" font-family="{FONT_SANS}" font-size="9.2" fill="{THEME["text_secondary"]}">{_esc(lbl)}</text>')
        parts.append(f'<text x="{lx + 200}" y="{ly}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.1" font-weight="700" fill="{THEME["text"]}">{cnt} ({pct:.0f}%)</text>')

    parts.append(
        f'<text x="{rx}" y="134" font-family="{FONT_MONO}" font-size="8.8" fill="{THEME["muted"]}">'
        f"Committer: {analytics.commits_direct_committed} direct Git · {analytics.commits_web_flow_committed} GitHub web/API</text>"
    )

    # Bottom transparency strip
    parts.append(
        f'<rect x="24" y="148" width="{w - 48}" height="24" rx="6" fill="{THEME["bg_subtle"]}" stroke="{THEME["border"]}" stroke-width="0.9"/>'
    )
    parts.append(
        f'<text x="36" y="164" font-family="{FONT_SANS}" font-size="8.8" fill="{THEME["muted"]}">'
        f"{_esc(analytics.contributions_note)}</text>"
    )
    return _shell(w, h, "Engineering Consistency and Authorship Scope", "\n".join(parts), "co")


def generate_all_svgs(analytics: UnifiedAnalytics) -> Dict[str, str]:
    """Generate the complete cohesive Midnight Aurora SVG asset suite."""
    return {
        "hero.svg": render_hero(analytics),
        "divider.svg": render_divider(),
        "stats-overview.svg": render_stats_overview(analytics),
        "heatmap.svg": render_heatmap(analytics),
        "activity-timeline.svg": render_activity_timeline(analytics),
        "account-breakdown.svg": render_account_breakdown(analytics),
        "repo-insights.svg": render_repo_insights(analytics),
        "consistency.svg": render_consistency(analytics),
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
