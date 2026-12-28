"""GitHub Obsidian & Ice Telemetry animated SVG dashboard generator.

Uses #0D1117 GitHub dark base with Ice Sky (#38BDF8), Signal Emerald (#10B981),
Amber (#F59E0B), and Platinum typography, including a live SMIL path-tracing
contribution runner gliding across the 3-account heatmap.
"""

from __future__ import annotations

import math
from datetime import date
from html import escape
from pathlib import Path
from typing import Dict, List, Optional

from .processor import UnifiedAnalytics

MONTH_SHORT = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "ui-monospace, 'Cascadia Code', 'JetBrains Mono', Menlo, Consolas, monospace"

GITHUB_MARK_PATH = (
    "M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 "
    "0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 "
    "3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 "
    "1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 "
    "0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23"
    ".96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23"
    ".645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92"
    ".42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57"
    "C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12"
)

PAL = {
    "bg": "#0D1117",
    "card": "#131922",
    "card_alt": "#18202C",
    "border": "#243042",
    "border_hi": "#34465F",
    "sky": "#38BDF8",
    "emerald": "#10B981",
    "amber": "#F59E0B",
    "ice": "#7DD3FC",
    "rose": "#F472B6",
    "text": "#F0F6FC",
    "text_2": "#C9D1D9",
    "muted": "#8B949E",
    "subtle": "#6E7681",
    "track": "#1B2330",
    "h0": "#161B22",
    "h1": "#0E4429",
    "h2": "#006D32",
    "h3": "#26A641",
    "h4": "#39D353",
    "err": "#F87171",
    "ok_bg": "#0D231B",
    "warn_bg": "#261B07",
    "err_bg": "#2B1215",
}


def _esc(val: object) -> str:
    return escape(str(val), quote=True)


def _fmt(val: Optional[int]) -> str:
    return "N/A" if val is None else f"{val:,}"


def _fmt_bytes(num_bytes: int) -> str:
    if num_bytes >= 1_000_000:
        return f"{num_bytes / 1_000_000:.1f} MB"
    if num_bytes >= 1_000:
        return f"{num_bytes / 1_000:.0f} KB"
    return f"{num_bytes} B"


def _gh_icon(x: float, y: float, size: float, fill: str) -> str:
    scale = size / 24.0
    return f'<g transform="translate({x:.1f},{y:.1f}) scale({scale:.4f})"><path fill="{fill}" d="{GITHUB_MARK_PATH}"/></g>'


def _shell(w: int, h: int, title: str, body: str, gid: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{_esc(title)}">\n'
        f"<title>{_esc(title)}</title>\n"
        "<defs>\n"
        f'  <linearGradient id="{gid}_accent" x1="0%" y1="0%" x2="200%" y2="0%">\n'
        f'    <stop offset="0%" stop-color="{PAL["sky"]}"/>\n'
        f'    <stop offset="40%" stop-color="{PAL["emerald"]}"/>\n'
        f'    <stop offset="75%" stop-color="{PAL["sky"]}"/>\n'
        f'    <stop offset="100%" stop-color="{PAL["sky"]}"/>\n'
        '    <animate attributeName="x1" values="0%;-100%;0%" dur="6s" repeatCount="indefinite"/>\n'
        '    <animate attributeName="x2" values="200%;100%;200%" dur="6s" repeatCount="indefinite"/>\n'
        "  </linearGradient>\n"
        f'  <linearGradient id="{gid}_area" x1="0%" y1="0%" x2="0%" y2="100%">\n'
        f'    <stop offset="0%" stop-color="{PAL["sky"]}" stop-opacity="0.32"/>\n'
        f'    <stop offset="100%" stop-color="{PAL["emerald"]}" stop-opacity="0.01"/>\n'
        "  </linearGradient>\n"
        f'  <linearGradient id="{gid}_vbar" x1="0%" y1="0%" x2="0%" y2="100%">\n'
        f'    <stop offset="0%" stop-color="{PAL["sky"]}"/>\n'
        f'    <stop offset="100%" stop-color="{PAL["emerald"]}" stop-opacity="0.82"/>\n'
        "  </linearGradient>\n"
        "</defs>\n"
        f'<rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" '
        f'fill="{PAL["bg"]}" stroke="{PAL["border"]}" stroke-width="1.3"/>\n'
        f'<rect x="24" y="0.75" width="{w - 48}" height="2.6" rx="1.3" fill="url(#{gid}_accent)"/>\n'
        f"{body}\n"
        "</svg>\n"
    )


def render_overview(analytics: UnifiedAnalytics) -> str:
    """Card 1 (920×252): Prominent hero metrics + 6 crisp KPI tiles."""
    w, h = 920, 252
    gid = "tel_ov"

    if analytics.overall_status == "ok":
        pill_txt, pill_fg, pill_bg = f"{analytics.accounts_ok}/{analytics.accounts_total} SYNCED", PAL["emerald"], PAL["ok_bg"]
    elif analytics.overall_status == "partial":
        pill_txt, pill_fg, pill_bg = f"PARTIAL {analytics.accounts_ok}/{analytics.accounts_total}", PAL["amber"], PAL["warn_bg"]
    else:
        pill_txt, pill_fg, pill_bg = "UNAVAILABLE", PAL["err"], PAL["err_bg"]

    pw = max(104, int(len(pill_txt) * 7.2) + 26)
    parts: List[str] = [
        _gh_icon(24, 18, 17, PAL["text"]),
        f'<text x="49" y="32" font-family="{FONT_SANS}" font-size="15.5" font-weight="800" fill="{PAL["text"]}">Activity Overview</text>',
        f'<rect x="196" y="17" width="{pw}" height="21" rx="10.5" fill="{pill_bg}" stroke="{pill_fg}" stroke-opacity="0.45" stroke-width="1"/>',
        f'<circle cx="208" cy="27.5" r="3" fill="{pill_fg}"><animate attributeName="opacity" values="1;0.25;1" dur="1.8s" repeatCount="indefinite"/></circle>',
        f'<text x="217" y="31" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{pill_fg}">{_esc(pill_txt)}</text>',
        f'<text x="{w - 24}" y="31" text-anchor="end" font-family="{FONT_SANS}" font-size="10.5" fill="{PAL["muted"]}">Updated {_esc(analytics.updated_at_display)}</text>',
    ]

    hy, hh, hw = 52, 94, 428
    parts.append(f'<rect x="24" y="{hy}" width="{hw}" height="{hh}" rx="12" fill="{PAL["card"]}" stroke="{PAL["border_hi"]}" stroke-width="1"/>')
    parts.append(f'<text x="42" y="{hy + 25}" font-family="{FONT_MONO}" font-size="9.4" font-weight="700" letter-spacing="0.8" fill="{PAL["sky"]}">MY UNIQUE COMMITS</text>')
    parts.append(f'<text x="42" y="{hy + 68}" font-family="{FONT_SANS}" font-size="40" font-weight="800" fill="{PAL["text"]}">{_fmt(analytics.commits_self_authored)}</text>')

    non_fork_own = max(0, analytics.commits_self_authored - analytics.fork_self_authored_commits)
    fork_own_txt = f"+{analytics.fork_self_authored_commits} in forks" if analytics.fork_self_authored_commits > 0 else "0 in forks"
    parts.append(f'<text x="192" y="{hy + 41}" font-family="{FONT_SANS}" font-size="10.8" font-weight="600" fill="{PAL["text_2"]}">{non_fork_own:,} in own repos · {fork_own_txt}</text>')
    other_txt = f"Contributors: {analytics.commits_external_human:,}  ·  Bots: {analytics.commits_bot:,}  ·  Unlinked: {analytics.commits_unlinked:,}"
    parts.append(f'<text x="192" y="{hy + 58}" font-family="{FONT_SANS}" font-size="9.5" fill="{PAL["muted"]}">{_esc(other_txt)}</text>')

    bx, by, bw = 192, hy + 69, 240
    tot_c = max(analytics.total_commits, 1)
    parts.append(f'<clipPath id="{gid}_ownclip"><rect x="{bx}" y="{by}" width="{bw}" height="6" rx="3"/></clipPath>')
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="6" rx="3" fill="{PAL["track"]}"/>')
    parts.append(f'<g clip-path="url(#{gid}_ownclip)">')
    cx = float(bx)
    for cnt, col in (
        (analytics.commits_self_authored, PAL["sky"]),
        (analytics.commits_external_human, PAL["emerald"]),
        (analytics.commits_bot, PAL["amber"]),
        (analytics.commits_unlinked, PAL["subtle"]),
    ):
        if cnt <= 0:
            continue
        sw = max(2.0, (cnt / tot_c) * bw)
        parts.append(f'<rect x="{cx:.2f}" y="{by}" width="{sw:.2f}" height="6" fill="{col}"/>')
        cx += sw
    parts.append("</g>")

    rx = 24 + hw + 16
    parts.append(f'<rect x="{rx}" y="{hy}" width="{hw}" height="{hh}" rx="12" fill="{PAL["card"]}" stroke="{PAL["border"]}" stroke-width="1"/>')
    parts.append(f'<text x="{rx + 18}" y="{hy + 25}" font-family="{FONT_MONO}" font-size="9.4" font-weight="700" letter-spacing="0.8" fill="{PAL["emerald"]}">GITHUB CONTRIBUTIONS</text>')
    parts.append(f'<rect x="{rx + hw - 134}" y="{hy + 12}" width="116" height="19" rx="9.5" fill="{PAL["card_alt"]}" stroke="{PAL["border"]}" stroke-width="1"/>')
    parts.append(f'<text x="{rx + hw - 76}" y="{hy + 24.5}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.9" font-weight="700" fill="{PAL["ice"]}">NATIVE GRAPH ONLY</text>')
    parts.append(f'<text x="{rx + 18}" y="{hy + 68}" font-family="{FONT_SANS}" font-size="40" font-weight="800" fill="{PAL["emerald"]}">{_fmt(analytics.contributions_total)}</text>')

    idx_txt = f"{analytics.contributions_indexed_accounts}/{analytics.accounts_total} accounts indexed"
    parts.append(f'<text x="{rx + 132}" y="{hy + 44}" font-family="{FONT_SANS}" font-size="10.8" font-weight="600" fill="{PAL["text_2"]}">{_esc(idx_txt)}</text>')
    sup_txt = (
        f"{analytics.contributions_suppressed_accounts} return 0 despite linked commits*"
        if analytics.contributions_suppressed_accounts > 0
        else "All accounts indexed on GitHub"
    )
    parts.append(f'<text x="{rx + 132}" y="{hy + 61}" font-family="{FONT_SANS}" font-size="9.5" fill="{PAL["muted"]}">{_esc(sup_txt)}</text>')
    idx_ratio = analytics.contributions_indexed_accounts / max(analytics.accounts_total, 1)
    parts.append(f'<rect x="{rx + 132}" y="{hy + 69}" width="276" height="6" rx="3" fill="{PAL["track"]}"/>')
    parts.append(f'<rect x="{rx + 132}" y="{hy + 69}" width="{max(6.0, 276 * idx_ratio):.1f}" height="6" rx="3" fill="{PAL["emerald"]}"/>')

    s = analytics.streak
    kpis = [
        ("ALL COMMIT SHAs", _fmt(analytics.total_commits), f"{analytics.non_default_branch_commits} non-default", PAL["sky"]),
        ("REPOSITORIES", _fmt(analytics.total_repos_non_fork), f"{analytics.total_repos_public} pub · {analytics.total_repos_private} priv", PAL["emerald"]),
        ("STARS / FORKS", f"{analytics.total_stars} / {analytics.total_forks}", f"{analytics.total_watchers} watchers", PAL["amber"]),
        ("PULL REQUESTS", f"{analytics.total_prs} / {analytics.prs_merged}", f"{analytics.prs_merged} merged · {analytics.bot_prs_excluded} bot excl", PAL["ice"]),
        ("ISSUES", _fmt(analytics.total_issues), f"{analytics.issues_open} open · {analytics.issues_closed} closed", PAL["emerald"]),
        ("STREAK / ACTIVE", f"{s.current_streak if s else 0}d / {s.active_days_total if s else 0}d", f"best {s.longest_streak if s else 0}d", PAL["sky"]),
    ]
    ty, th, gap = 160, 74, 10
    tw = (w - 48 - gap * 5) / 6
    for idx, (lbl, val, sub, acc) in enumerate(kpis):
        tx = 24 + idx * (tw + gap)
        parts.append(f'<rect x="{tx:.1f}" y="{ty}" width="{tw:.1f}" height="{th}" rx="10" fill="{PAL["card"]}" stroke="{PAL["border"]}" stroke-width="1"/>')
        parts.append(f'<circle cx="{tx + 14:.1f}" cy="{ty + 17}" r="2.8" fill="{acc}"/>')
        parts.append(f'<text x="{tx + 22:.1f}" y="{ty + 20.5}" font-family="{FONT_MONO}" font-size="7.6" font-weight="700" fill="{PAL["muted"]}">{_esc(lbl)}</text>')
        parts.append(f'<text x="{tx + 12:.1f}" y="{ty + 47}" font-family="{FONT_SANS}" font-size="19" font-weight="800" fill="{PAL["text"]}">{_esc(val)}</text>')
        parts.append(f'<text x="{tx + 12:.1f}" y="{ty + 64}" font-family="{FONT_SANS}" font-size="8.8" fill="{PAL["muted"]}">{_esc(sub)}</text>')

    return _shell(w, h, "GitHub Activity Overview", "\n".join(parts), gid)


def render_forks(analytics: UnifiedAnalytics) -> str:
    """Card 2 (920×176): Dedicated Fork History & Contributions card."""
    w, h = 920, 176
    gid = "tel_fk"
    parts: List[str] = [
        f'<text x="24" y="31" font-family="{FONT_SANS}" font-size="15" font-weight="800" fill="{PAL["text"]}">Fork History &amp; Contributions</text>',
        f'<text x="{w - 24}" y="31" text-anchor="end" font-family="{FONT_SANS}" font-size="10.2" fill="{PAL["muted"]}">{analytics.total_repos_forks_excluded} forked repos · {analytics.total_branches} branches · {analytics.total_releases} releases</text>',
    ]

    by, bh, bw = 48, 108, 428
    parts.append(f'<rect x="24" y="{by}" width="{bw}" height="{bh}" rx="12" fill="{PAL["card"]}" stroke="{PAL["amber"]}" stroke-opacity="0.48" stroke-width="1"/>')
    parts.append(f'<text x="42" y="{by + 23}" font-family="{FONT_MONO}" font-size="8.9" font-weight="700" letter-spacing="0.7" fill="{PAL["amber"]}">INHERITED UPSTREAM COMMITS</text>')
    parts.append(f'<rect x="{24 + bw - 148}" y="{by + 11}" width="132" height="18" rx="9" fill="{PAL["warn_bg"]}" stroke="{PAL["amber"]}" stroke-opacity="0.45" stroke-width="0.9"/>')
    parts.append(f'<text x="{24 + bw - 82}" y="{by + 23}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.5" font-weight="700" fill="{PAL["amber"]}">NOT PERSONAL WORK</text>')

    parts.append(f'<text x="42" y="{by + 68}" font-family="{FONT_SANS}" font-size="36" font-weight="800" fill="{PAL["text"]}">{analytics.upstream_fork_commits_excluded:,}</text>')

    up_list = analytics.fork_upstream_breakdown or [analytics.upstream_fork_commits_excluded]
    labels = ["Main upstream fork", "Other upstream fork", "Additional fork"]
    for idx, cnt in enumerate(up_list[:2]):
        ry = by + 48 + idx * 21
        lbl = labels[idx] if idx < len(labels) else f"Fork #{idx + 1}"
        parts.append(f'<text x="210" y="{ry}" font-family="{FONT_MONO}" font-size="10.8" font-weight="700" fill="{PAL["amber"]}">{cnt:,}</text>')
        parts.append(f'<text x="274" y="{ry}" font-family="{FONT_SANS}" font-size="10.2" fill="{PAL["muted"]}">{lbl}</text>')

    parts.append(
        f'<text x="42" y="{by + 93}" font-family="{FONT_SANS}" font-size="9.2" fill="{PAL["subtle"]}">'
        "Inherited from parent repos — excluded from personal commit totals.</text>"
    )

    rx = 24 + bw + 16
    parts.append(f'<rect x="{rx}" y="{by}" width="{bw}" height="{bh}" rx="12" fill="{PAL["card"]}" stroke="{PAL["border_hi"]}" stroke-width="1"/>')
    parts.append(f'<text x="{rx + 18}" y="{by + 23}" font-family="{FONT_MONO}" font-size="8.9" font-weight="700" letter-spacing="0.7" fill="{PAL["sky"]}">PERSONAL WORK &amp; COLLECTION TOTALS</text>')

    rows = [
        (f"{analytics.fork_self_authored_commits:,}", "My commits inside the fork", f"already in {analytics.commits_self_authored:,}", PAL["emerald"]),
        (f"{analytics.commits_self_authored:,}", "My unique authored commits", "all 3 accounts", PAL["sky"]),
        (f"{analytics.total_commits:,}", "All-branch unique commit SHAs", "collected total", PAL["ice"]),
    ]
    for idx, (num, label, tag, col) in enumerate(rows):
        ry = by + 48 + idx * 24
        parts.append(f'<circle cx="{rx + 22}" cy="{ry - 3.5}" r="3.2" fill="{col}"/>')
        parts.append(f'<text x="{rx + 33}" y="{ry}" font-family="{FONT_SANS}" font-size="13" font-weight="800" fill="{col}">{_esc(num)}</text>')
        parts.append(f'<text x="{rx + 82}" y="{ry}" font-family="{FONT_SANS}" font-size="10.3" fill="{PAL["text_2"]}">{_esc(label)}</text>')
        parts.append(f'<text x="{rx + bw - 18}" y="{ry}" text-anchor="end" font-family="{FONT_SANS}" font-size="9.2" fill="{PAL["muted"]}">{_esc(tag)}</text>')

    return _shell(w, h, "Fork History and Contributions", "\n".join(parts), gid)


def render_activity(analytics: UnifiedAnalytics) -> str:
    """Card 3 (920×290): 53-week commit heatmap WITH live SMIL contribution runner + charts."""
    w, h = 920, 290
    gid = "tel_act"
    ramps = (PAL["h0"], PAL["h1"], PAL["h2"], PAL["h3"], PAL["h4"])

    parts: List[str] = [
        f'<text x="24" y="31" font-family="{FONT_SANS}" font-size="15" font-weight="800" fill="{PAL["text"]}">Commit Activity</text>',
        f'<text x="152" y="31" font-family="{FONT_MONO}" font-size="9.8" fill="{PAL["muted"]}">{_esc(analytics.heatmap_start)} → {_esc(analytics.heatmap_end)}</text>',
        f'<text x="{w - 24}" y="31" text-anchor="end" font-family="{FONT_SANS}" font-size="11.5" font-weight="700" fill="{PAL["sky"]}">{_fmt(analytics.heatmap_total)} unique commits</text>',
    ]

    gx, gy, cs, cg = 56, 56, 13.1, 2.7
    step = cs + cg
    for row, lbl in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        parts.append(f'<text x="{gx - 8}" y="{gy + row * step + cs * 0.78:.1f}" text-anchor="end" font-family="{FONT_SANS}" font-size="9.2" fill="{PAL["muted"]}">{lbl}</text>')

    last_x = -40.0
    prev_m: Optional[int] = None
    max_col = max((idx // 7 for idx in range(len(analytics.heatmap_cells))), default=52)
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
            if m_num is not None and m_num != prev_m and (x - last_x) >= 36:
                parts.append(f'<text x="{x:.1f}" y="{gy - 7}" font-family="{FONT_SANS}" font-size="9.2" fill="{PAL["muted"]}">{MONTH_SHORT[m_num - 1]}</text>')
                last_x = x
                prev_m = m_num
        color = ramps[max(0, min(4, cell.level))]
        word = "commit" if cell.count == 1 else "commits"
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cs:.1f}" height="{cs:.1f}" rx="2.8" fill="{color}"><title>{_esc(cell.date)}: {cell.count} {word}</title></rect>')

    # Serpentine telemetry runner / snake gliding across the 53x7 heatmap grid!
    snake_pts = []
    for c in range(max_col + 1):
        cx_c = gx + c * step + cs / 2
        y_top = gy + cs / 2
        y_bot = gy + 6 * step + cs / 2
        if c % 2 == 0:
            snake_pts.extend([(cx_c, y_top), (cx_c, y_bot)])
        else:
            snake_pts.extend([(cx_c, y_bot), (cx_c, y_top)])
    if snake_pts:
        path_d = " ".join((f"M{px_:.1f},{py_:.1f}" if i == 0 else f"L{px_:.1f},{py_:.1f}") for i, (px_, py_) in enumerate(snake_pts))
        # Subtle glowing trace head + 2 trailing segments using SMIL animateMotion!
        parts.append(f'<path d="{path_d}" fill="none" stroke="{PAL["sky"]}" stroke-opacity="0.16" stroke-width="1.2" stroke-dasharray="3 4"/>')
        for lag, rad, col_s, op_s in ((0.0, 5.2, PAL["sky"], "0.95"), (0.3, 4.2, PAL["emerald"], "0.72"), (0.6, 3.2, PAL["h4"], "0.45")):
            parts.append(
                f'<circle r="{rad}" fill="{col_s}" fill-opacity="{op_s}">'
                f'<animateMotion dur="28s" begin="{lag}s" repeatCount="indefinite" path="{path_d}"/>'
                "</circle>"
            )

    lx = w - 24 - (5 * 11 + 66)
    parts.append(f'<text x="{lx}" y="177" font-family="{FONT_SANS}" font-size="8.8" fill="{PAL["subtle"]}">Less</text>')
    for lvl, col_hex in enumerate(ramps):
        parts.append(f'<rect x="{lx + 24 + lvl * 11}" y="169" width="9" height="9" rx="2" fill="{col_hex}"/>')
    parts.append(f'<text x="{lx + 24 + 5 * 11 + 4}" y="177" font-family="{FONT_SANS}" font-size="8.8" fill="{PAL["subtle"]}">More</text>')
    if analytics.streak:
        pk = f"Peak: {analytics.streak.most_active_month or '—'} ({analytics.streak.most_active_month_count})"
        parts.append(f'<text x="56" y="177" font-family="{FONT_SANS}" font-size="9.4" fill="{PAL["muted"]}">{_esc(pk)}  ·  {analytics.streak.active_days_total} active days</text>')

    by_y, bh = 190, 86
    m_pts = analytics.monthly_activity
    m_max = max((p.count for p in m_pts), default=1) or 1
    parts.append(f'<rect x="24" y="{by_y}" width="456" height="{bh}" rx="10" fill="{PAL["card"]}" stroke="{PAL["border"]}" stroke-width="1"/>')
    parts.append(f'<text x="36" y="{by_y + 18}" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{PAL["muted"]}">MONTHLY (12 MONTHS)</text>')
    parts.append(f'<text x="468" y="{by_y + 18}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.2" font-weight="700" fill="{PAL["sky"]}">{sum(p.count for p in m_pts):,} total · peak {m_max}</text>')
    mpx, mpy, mpw, mph = 36, by_y + 27, 432, 40
    slot_w = mpw / max(len(m_pts), 1)
    bar_w = max(8.0, slot_w * 0.62)
    for i, p in enumerate(m_pts):
        bar_h = (p.count / m_max) * mph if p.count > 0 else 1.5
        bx = mpx + i * slot_w + (slot_w - bar_w) / 2
        by = mpy + mph - bar_h
        fill = f"url(#{gid}_vbar)" if p.count > 0 else PAL["track"]
        parts.append(f'<rect x="{bx:.2f}" y="{by:.2f}" width="{bar_w:.2f}" height="{bar_h:.2f}" rx="2.5" fill="{fill}"><title>{_esc(p.key)}: {p.count}</title></rect>')
        if i in (0, 2, 4, 6, 8, 10, len(m_pts) - 1):
            parts.append(f'<text x="{bx + bar_w / 2:.1f}" y="{mpy + mph + 13}" text-anchor="middle" font-family="{FONT_SANS}" font-size="8.2" fill="{PAL["subtle"]}">{_esc(p.label)}</text>')

    wx, ww = 496, 400
    w_pts = analytics.weekly_activity
    w_max = max((p.count for p in w_pts), default=1) or 1
    parts.append(f'<rect x="{wx}" y="{by_y}" width="{ww}" height="{bh}" rx="10" fill="{PAL["card"]}" stroke="{PAL["border"]}" stroke-width="1"/>')
    parts.append(f'<text x="{wx + 12}" y="{by_y + 18}" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{PAL["muted"]}">WEEKLY (12 WEEKS) &amp; YEARLY</text>')
    yr_str = "  ·  ".join(f"{p.label}: {p.count:,}" for p in analytics.yearly_activity[-3:])
    parts.append(f'<text x="{wx + ww - 12}" y="{by_y + 18}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.2" font-weight="700" fill="{PAL["emerald"]}">{_esc(yr_str)}</text>')

    wpx, wpy, wpw, wph = wx + 14, by_y + 28, ww - 28, 38
    base_y = wpy + wph
    parts.append(f'<line x1="{wpx}" y1="{base_y}" x2="{wpx + wpw}" y2="{base_y}" stroke="{PAL["border"]}" stroke-width="1"/>')
    if len(w_pts) >= 2:
        coords = [(wpx + (i / (len(w_pts) - 1)) * wpw, base_y - (p.count / w_max) * wph, p) for i, p in enumerate(w_pts)]
        line_d = " ".join((f"M{cx:.2f},{cy:.2f}" if i == 0 else f"L{cx:.2f},{cy:.2f}") for i, (cx, cy, _) in enumerate(coords))
        area_d = f"{line_d} L{coords[-1][0]:.2f},{base_y:.2f} L{coords[0][0]:.2f},{base_y:.2f} Z"
        parts.append(f'<path d="{area_d}" fill="url(#{gid}_area)"/>')
        parts.append(f'<path d="{line_d}" fill="none" stroke="{PAL["sky"]}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>')
        # Traveling signal pulse along the weekly trend line!
        parts.append(f'<circle r="4.2" fill="{PAL["emerald"]}" fill-opacity="0.9"><animateMotion dur="6s" repeatCount="indefinite" path="{line_d}"/></circle>')
        for cx, cy, p in coords:
            dc = PAL["amber"] if (p.count == w_max and w_max > 0) else PAL["sky"]
            parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="2.7" fill="{dc}"><title>{_esc(p.key)}: {p.count}</title></circle>')
        parts.append(f'<text x="{wpx}" y="{base_y + 13}" font-family="{FONT_SANS}" font-size="8.2" fill="{PAL["subtle"]}">{_esc(w_pts[0].label)}</text>')
        parts.append(f'<text x="{wpx + wpw}" y="{base_y + 13}" text-anchor="end" font-family="{FONT_SANS}" font-size="8.2" fill="{PAL["subtle"]}">{_esc(w_pts[-1].label)}</text>')

    return _shell(w, h, "Commit Heatmap and Activity Trends", "\n".join(parts), gid)


def render_accounts(analytics: UnifiedAnalytics) -> str:
    """Card 4 (920×238): Full-width mobile-readable 3-account table + Combined row."""
    w, h = 920, 238
    parts: List[str] = [
        f'<text x="24" y="31" font-family="{FONT_SANS}" font-size="15" font-weight="800" fill="{PAL["text"]}">Accounts Breakdown</text>',
        f'<text x="{w - 24}" y="31" text-anchor="end" font-family="{FONT_MONO}" font-size="9.2" fill="{PAL["muted"]}">SECONDARY HANDLES MASKED FOR PRIVACY</text>',
    ]

    cols = {"lbl": 40, "repos": 296, "pub": 412, "uniq": 530, "self": 650, "pr": 768, "contrib": 878}
    hy = 58
    for txt, cx, anc in (
        ("Account", cols["lbl"], "start"),
        ("Repos", cols["repos"], "end"),
        ("Public / Private", cols["pub"], "end"),
        ("Unique SHAs", cols["uniq"], "end"),
        ("My Commits", cols["self"], "end"),
        ("PRs / Issues", cols["pr"], "end"),
        ("Contrib*", cols["contrib"], "end"),
    ):
        parts.append(f'<text x="{cx}" y="{hy}" text-anchor="{anc}" font-family="{FONT_SANS}" font-size="10.2" font-weight="700" fill="{PAL["muted"]}">{txt}</text>')
    parts.append(f'<line x1="24" y1="{hy + 8}" x2="{w - 24}" y2="{hy + 8}" stroke="{PAL["border"]}" stroke-width="1"/>')

    for idx, acc in enumerate(analytics.accounts[:3]):
        ry = 94 + idx * 36
        dot_c = PAL["emerald"] if acc.status == "ok" else (PAL["amber"] if acc.status == "partial" else PAL["err"])
        lbl = acc.display_label.replace("Main Account", "Main").replace("Secondary Account ", "Secondary ")
        repo_s = f"{acc.owned_non_fork_repos}" if acc.owned_non_fork_repos is not None else "N/A"
        pp_s = f"{acc.public_repos} / {acc.private_repos}" if (acc.public_repos is not None and acc.private_repos is not None) else "N/A"
        pr_s = f"{acc.prs_total} / {acc.issues_total}" if (acc.prs_total is not None and acc.issues_total is not None) else "N/A"
        if acc.contributions_total is None:
            ct, cc = "N/A", PAL["amber"]
        elif acc.contributions_indexed is False:
            ct, cc = "0*", PAL["subtle"]
        else:
            ct, cc = f"{acc.contributions_total:,}", PAL["emerald"]

        parts.append(f'<rect x="24" y="{ry - 18}" width="{w - 48}" height="30" rx="8" fill="{PAL["card"]}" stroke="{PAL["border"]}" stroke-width="0.9"/>')
        parts.append(f'<circle cx="38" cy="{ry - 3}" r="3.4" fill="{dot_c}"/>')
        parts.append(f'<text x="50" y="{ry + 2}" font-family="{FONT_SANS}" font-size="12.5" font-weight="700" fill="{PAL["text"]}">{_esc(lbl)}</text>')
        parts.append(f'<text x="{cols["repos"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="12" font-weight="600" fill="{PAL["text_2"]}">{_esc(repo_s)}</text>')
        parts.append(f'<text x="{cols["pub"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="11.2" fill="{PAL["muted"]}">{_esc(pp_s)}</text>')
        parts.append(f'<text x="{cols["uniq"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="12.2" font-weight="700" fill="{PAL["text"]}">{_fmt(acc.commits_total)}</text>')
        parts.append(f'<text x="{cols["self"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="12.2" font-weight="700" fill="{PAL["sky"]}">{_fmt(acc.commits_self_authored)}</text>')
        parts.append(f'<text x="{cols["pr"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="11.6" font-weight="600" fill="{PAL["ice"]}">{_esc(pr_s)}</text>')
        parts.append(f'<text x="{cols["contrib"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="12.2" font-weight="700" fill="{cc}">{_esc(ct)}</text>')

    ty = 202
    parts.append(f'<rect x="24" y="{ty - 19}" width="{w - 48}" height="32" rx="9" fill="{PAL["card_alt"]}" stroke="{PAL["border_hi"]}" stroke-width="1"/>')
    parts.append(f'<text x="38" y="{ty + 2}" font-family="{FONT_SANS}" font-size="12.6" font-weight="800" fill="{PAL["sky"]}">Combined</text>')
    parts.append(f'<text x="{cols["repos"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="12.4" font-weight="800" fill="{PAL["text"]}">{analytics.total_repos_non_fork:,}</text>')
    parts.append(f'<text x="{cols["pub"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="11.4" font-weight="600" fill="{PAL["text_2"]}">{analytics.total_repos_public} / {analytics.total_repos_private}</text>')
    parts.append(f'<text x="{cols["uniq"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="12.6" font-weight="800" fill="{PAL["text"]}">{analytics.total_commits:,}</text>')
    parts.append(f'<text x="{cols["self"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="12.6" font-weight="800" fill="{PAL["sky"]}">{analytics.commits_self_authored:,}</text>')
    parts.append(f'<text x="{cols["pr"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="12" font-weight="700" fill="{PAL["ice"]}">{analytics.total_prs} / {analytics.total_issues}</text>')
    parts.append(f'<text x="{cols["contrib"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_SANS}" font-size="12.6" font-weight="800" fill="{PAL["emerald"]}">{_fmt(analytics.contributions_total)}</text>')

    parts.append(f'<text x="24" y="229" font-family="{FONT_SANS}" font-size="9.2" fill="{PAL["subtle"]}">*0 = GitHub graph returned 0 despite linked commits. Combined includes cross-account authorship.</text>')
    return _shell(w, h, "Account Breakdown", "\n".join(parts), "tel_acc")


def render_languages(analytics: UnifiedAnalytics) -> str:
    """Card 5 (920×212): Full-width mobile-readable donut ring + 2-column ranked bars."""
    w, h = 920, 212
    total_bytes = sum(l.bytes for l in analytics.languages)
    parts: List[str] = [
        f'<text x="24" y="31" font-family="{FONT_SANS}" font-size="15" font-weight="800" fill="{PAL["text"]}">Languages &amp; Codebase</text>',
        f'<text x="{w - 24}" y="31" text-anchor="end" font-family="{FONT_SANS}" font-size="11.2" font-weight="600" fill="{PAL["emerald"]}">{_fmt_bytes(total_bytes)} · {analytics.total_repos_public} public · {analytics.total_repos_private} private (names hidden)</text>',
    ]

    cx, cy, r = 112.0, 120.0, 56.0
    circ = 2.0 * math.pi * r
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{PAL["track"]}" stroke-width="17"/>')
    if total_bytes > 0:
        offset = 0.0
        for lang in analytics.languages:
            frac = lang.bytes / total_bytes
            seg = max(0.0, frac * circ - 1.5) if len(analytics.languages) > 1 else frac * circ
            parts.append(
                f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{_esc(lang.color)}" '
                f'stroke-width="17" stroke-dasharray="{seg:.2f} {circ:.2f}" '
                f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {cx} {cy})">'
                f"<title>{_esc(lang.name)}: {lang.percentage:.1f}%</title></circle>"
            )
            offset += frac * circ
    parts.append(f'<text x="{cx}" y="{cy - 3}" text-anchor="middle" font-family="{FONT_SANS}" font-size="20" font-weight="800" fill="{PAL["text"]}">{len(analytics.languages)}</text>')
    parts.append(f'<text x="{cx}" y="{cy + 16}" text-anchor="middle" font-family="{FONT_SANS}" font-size="9.5" fill="{PAL["muted"]}">languages</text>')

    for idx, lang in enumerate(analytics.languages[:8]):
        col = idx // 4
        row = idx % 4
        lx = 228 + col * 340
        ly = 74 + row * 36
        bw = 304
        parts.append(f'<circle cx="{lx + 4}" cy="{ly - 4}" r="4.5" fill="{_esc(lang.color)}"/>')
        parts.append(f'<text x="{lx + 16}" y="{ly}" font-family="{FONT_SANS}" font-size="12.6" font-weight="700" fill="{PAL["text"]}">{_esc(lang.name)}</text>')
        parts.append(f'<text x="{lx + bw}" y="{ly}" text-anchor="end" font-family="{FONT_SANS}" font-size="12" font-weight="600" fill="{PAL["text_2"]}">{lang.percentage:.1f}%</text>')
        parts.append(f'<rect x="{lx + 16}" y="{ly + 6}" width="{bw - 16}" height="5" rx="2.5" fill="{PAL["track"]}"/>')
        fw = max(3.0, (lang.percentage / 100.0) * (bw - 16))
        parts.append(f'<rect x="{lx + 16}" y="{ly + 6}" width="{fw:.1f}" height="5" rx="2.5" fill="{_esc(lang.color)}"/>')

    return _shell(w, h, "Programming Language Distribution", "\n".join(parts), "tel_lang")


def render_profile_summary(analytics: UnifiedAnalytics) -> str:
    """Compact horizontal summary strip (640×126)."""
    w, h = 640, 126
    gid = "tel_sum"
    is_ok = analytics.overall_status == "ok"
    pill_txt = f"{analytics.accounts_ok}/{analytics.accounts_total} OK" if is_ok else (
        f"{analytics.accounts_ok}/{analytics.accounts_total}" if analytics.overall_status == "partial" else "N/A"
    )
    pill_fg = PAL["emerald"] if is_ok else (PAL["amber"] if analytics.overall_status == "partial" else PAL["err"])
    pill_bg = PAL["ok_bg"] if is_ok else (PAL["warn_bg"] if analytics.overall_status == "partial" else PAL["err_bg"])

    parts: List[str] = [
        _gh_icon(20, 16, 15, PAL["text"]),
        f'<text x="42" y="28.5" font-family="{FONT_SANS}" font-size="12.5" font-weight="800" fill="{PAL["text"]}">GITHUB STATS</text>',
        f'<text x="148" y="28" font-family="{FONT_SANS}" font-size="10.2" fill="{PAL["muted"]}">{analytics.accounts_total} accounts · private repos masked</text>',
        f'<rect x="{w - 20 - 60}" y="14" width="60" height="20" rx="10" fill="{pill_bg}" stroke="{pill_fg}" stroke-opacity="0.45" stroke-width="1"/>',
        f'<circle cx="{w - 20 - 48}" cy="24" r="2.8" fill="{pill_fg}"><animate attributeName="opacity" values="1;0.25;1" dur="1.8s" repeatCount="indefinite"/></circle>',
        f'<text x="{w - 20 - 40}" y="27.5" font-family="{FONT_MONO}" font-size="8.6" font-weight="700" fill="{pill_fg}">{_esc(pill_txt)}</text>',
        f'<line x1="20" y1="42" x2="{w - 20}" y2="42" stroke="{PAL["border"]}" stroke-width="1"/>',
    ]

    tiles = [
        ("Commits", _fmt(analytics.commits_self_authored), PAL["sky"]),
        ("Repos", _fmt(analytics.total_repos_non_fork), PAL["emerald"]),
        ("Stars", _fmt(analytics.total_stars), PAL["amber"]),
        ("PRs", _fmt(analytics.total_prs), PAL["ice"]),
        ("Merged", _fmt(analytics.prs_merged), PAL["sky"]),
        ("Issues", _fmt(analytics.total_issues), PAL["emerald"]),
    ]
    cw = (w - 40) / 6
    for idx, (lbl, val, col) in enumerate(tiles):
        tx = 20 + idx * cw + cw / 2
        if idx > 0:
            lx = 20 + idx * cw
            parts.append(f'<line x1="{lx:.1f}" y1="54" x2="{lx:.1f}" y2="106" stroke="{PAL["border"]}" stroke-width="0.9"/>')
        parts.append(f'<text x="{tx:.1f}" y="82" text-anchor="middle" font-family="{FONT_SANS}" font-size="24" font-weight="800" fill="{col}">{_esc(val)}</text>')
        parts.append(f'<text x="{tx:.1f}" y="102" text-anchor="middle" font-family="{FONT_SANS}" font-size="10.2" font-weight="600" fill="{PAL["muted"]}">{_esc(lbl)}</text>')

    return _shell(w, h, "GitHub Stats Summary", "\n".join(parts), gid)


def generate_all_svgs(analytics: UnifiedAnalytics) -> Dict[str, str]:
    return {
        "profile-summary.svg": render_profile_summary(analytics),
        "dashboard-overview.svg": render_overview(analytics),
        "dashboard-forks.svg": render_forks(analytics),
        "dashboard-activity.svg": render_activity(analytics),
        "dashboard-accounts.svg": render_accounts(analytics),
        "dashboard-languages.svg": render_languages(analytics),
    }


def write_svgs_if_changed(output_dir: Path, svgs: Dict[str, str]) -> List[str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    updated: List[str] = []
    for filename, content in svgs.items():
        path = output_dir / filename
        if path.is_file() and path.read_text(encoding="utf-8") == content:
            continue
        path.write_text(content, encoding="utf-8", newline="\n")
        updated.append(filename)
    return updated
