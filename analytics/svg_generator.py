"""Unique, uncluttered Bento SVG dashboard generator for the README analytics section.

Uses a #0D1117 base to blend seamlessly into the existing README while
introducing a distinctive Iris -> Glacier Cyan -> Rose -> Amber visual palette
with prominent hero metrics, a pure-SVG donut ring, and zero visual clutter.
"""

from __future__ import annotations

import math
from datetime import date
from html import escape
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .processor import ActivityPoint, UnifiedAnalytics

MONTH_SHORT = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
FONT_SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Inter', 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'Fira Code', 'JetBrains Mono', 'Cascadia Code', Consolas, monospace"

# Distinctive complementary palette tailored to #0D1117 GitHub Dark
PAL = {
    "bg": "#0D1117",
    "card": "#111824",
    "card_alt": "#141D2D",
    "border": "#1F2A3C",
    "border_hi": "#34306B",
    "iris": "#9D84FF",
    "violet": "#7C3AED",
    "cyan": "#26E3F0",
    "sky": "#56B4FF",
    "rose": "#F472B6",
    "amber": "#FBBF24",
    "mint": "#34D399",
    "text": "#F0F6FC",
    "text_2": "#C9D1D9",
    "muted": "#8B98A9",
    "subtle": "#5B6878",
    "track": "#161E2C",
    "h0": "#161E2C",
    "h1": "#2B1E5C",
    "h2": "#5B34C9",
    "h3": "#0E8AA8",
    "h4": "#26E3F0",
    "err": "#F87171",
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


def _shell(w: int, h: int, title: str, body: str, gid: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{_esc(title)}">\n'
        f"<title>{_esc(title)}</title>\n"
        "<defs>\n"
        f'  <linearGradient id="{gid}_accent" x1="0%" y1="0%" x2="100%" y2="0%">\n'
        f'    <stop offset="0%" stop-color="{PAL["iris"]}"/>\n'
        f'    <stop offset="52%" stop-color="{PAL["cyan"]}"/>\n'
        f'    <stop offset="100%" stop-color="{PAL["sky"]}"/>\n'
        "  </linearGradient>\n"
        f'  <linearGradient id="{gid}_hero" x1="0%" y1="0%" x2="100%" y2="0%">\n'
        f'    <stop offset="0%" stop-color="#C4B5FD"/>\n'
        f'    <stop offset="55%" stop-color="{PAL["cyan"]}"/>\n'
        f'    <stop offset="100%" stop-color="{PAL["sky"]}"/>\n'
        "  </linearGradient>\n"
        f'  <linearGradient id="{gid}_area" x1="0%" y1="0%" x2="0%" y2="100%">\n'
        f'    <stop offset="0%" stop-color="{PAL["cyan"]}" stop-opacity="0.30"/>\n'
        f'    <stop offset="100%" stop-color="{PAL["iris"]}" stop-opacity="0.01"/>\n'
        "  </linearGradient>\n"
        f'  <linearGradient id="{gid}_vbar" x1="0%" y1="0%" x2="0%" y2="100%">\n'
        f'    <stop offset="0%" stop-color="{PAL["cyan"]}"/>\n'
        f'    <stop offset="100%" stop-color="{PAL["iris"]}"/>\n'
        "  </linearGradient>\n"
        "</defs>\n"
        f'<rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" '
        f'fill="{PAL["bg"]}" stroke="{PAL["border"]}" stroke-width="1.3"/>\n'
        f'<rect x="20" y="0.75" width="{w - 40}" height="2.4" rx="1.2" fill="url(#{gid}_accent)"/>\n'
        f"{body}\n"
        "</svg>\n"
    )


def render_overview(analytics: UnifiedAnalytics) -> str:
    """Card 1 (920×248): Prominent hero metrics + 6 crisp KPI tiles (no tiny fork footer)."""
    w, h = 920, 248
    gid = "bento_ov"

    if analytics.overall_status == "ok":
        pill_txt, pill_fg, pill_bg = f"{analytics.accounts_ok}/{analytics.accounts_total} SYNCED", PAL["mint"], "#08241C"
    elif analytics.overall_status == "partial":
        pill_txt, pill_fg, pill_bg = f"PARTIAL {analytics.accounts_ok}/{analytics.accounts_total}", PAL["amber"], "#261B06"
    else:
        pill_txt, pill_fg, pill_bg = "UNAVAILABLE", PAL["err"], "#2A1014"

    pw = max(106, int(len(pill_txt) * 7) + 26)
    parts: List[str] = [
        f'<text x="24" y="32" font-family="{FONT_SANS}" font-size="12.5" font-weight="800" letter-spacing="1.4" fill="{PAL["iris"]}">UNIFIED ACTIVITY</text>',
        f'<rect x="172" y="17" width="{pw}" height="21" rx="10.5" fill="{pill_bg}" stroke="{pill_fg}" stroke-opacity="0.4" stroke-width="1"/>',
        f'<circle cx="183" cy="27.5" r="2.8" fill="{pill_fg}"/>',
        f'<text x="191" y="31" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{pill_fg}">{_esc(pill_txt)}</text>',
        f'<text x="{w - 24}" y="31" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{PAL["muted"]}">Updated {_esc(analytics.updated_at_display)}</text>',
    ]

    # Row 1: Two prominent hero blocks (428px + 16px gap + 428px = 872px)
    hy, hh, hw = 50, 94, 428
    # Hero Left: Self-Authored Commits
    parts.append(f'<rect x="24" y="{hy}" width="{hw}" height="{hh}" rx="12" fill="{PAL["card"]}" stroke="{PAL["border_hi"]}" stroke-width="1"/>')
    parts.append(f'<text x="42" y="{hy + 25}" font-family="{FONT_SANS}" font-size="9.2" font-weight="700" letter-spacing="1.0" fill="{PAL["muted"]}">MY UNIQUE COMMITS</text>')
    parts.append(f'<text x="42" y="{hy + 67}" font-family="{FONT_MONO}" font-size="38" font-weight="800" fill="url(#{gid}_hero)">{_fmt(analytics.commits_self_authored)}</text>')

    non_fork_own = max(0, analytics.commits_self_authored - analytics.fork_self_authored_commits)
    fork_own_txt = f"+{analytics.fork_self_authored_commits} in forks" if analytics.fork_self_authored_commits > 0 else "0 in forks"
    parts.append(f'<text x="196" y="{hy + 41}" font-family="{FONT_MONO}" font-size="9.6" fill="{PAL["text_2"]}">{non_fork_own:,} non-fork · {fork_own_txt}</text>')
    other_txt = f"Contributors: {analytics.commits_external_human:,}  ·  Bots: {analytics.commits_bot:,}  ·  Unlinked: {analytics.commits_unlinked:,}"
    parts.append(f'<text x="196" y="{hy + 58}" font-family="{FONT_SANS}" font-size="8.9" fill="{PAL["muted"]}">{_esc(other_txt)}</text>')

    # Mini proportional authorship bar inside left hero
    bx, by, bw = 196, hy + 68, 236
    tot_c = max(analytics.total_commits, 1)
    parts.append(f'<clipPath id="{gid}_ownclip"><rect x="{bx}" y="{by}" width="{bw}" height="6" rx="3"/></clipPath>')
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="6" rx="3" fill="{PAL["track"]}"/>')
    parts.append(f'<g clip-path="url(#{gid}_ownclip)">')
    cx = float(bx)
    for cnt, col in (
        (analytics.commits_self_authored, PAL["cyan"]),
        (analytics.commits_external_human, PAL["sky"]),
        (analytics.commits_bot, PAL["amber"]),
        (analytics.commits_unlinked, PAL["subtle"]),
    ):
        if cnt <= 0:
            continue
        sw = max(2.0, (cnt / tot_c) * bw)
        parts.append(f'<rect x="{cx:.2f}" y="{by}" width="{sw:.2f}" height="6" fill="{col}"/>')
        cx += sw
    parts.append("</g>")

    # Hero Right: Native GitHub Contributions (strictly separate!)
    rx = 24 + hw + 16
    parts.append(f'<rect x="{rx}" y="{hy}" width="{hw}" height="{hh}" rx="12" fill="{PAL["card"]}" stroke="{PAL["border"]}" stroke-width="1"/>')
    parts.append(f'<text x="{rx + 18}" y="{hy + 25}" font-family="{FONT_SANS}" font-size="9.2" font-weight="700" letter-spacing="1.0" fill="{PAL["muted"]}">GITHUB CONTRIBUTIONS</text>')
    parts.append(f'<rect x="{rx + hw - 134}" y="{hy + 12}" width="116" height="19" rx="9.5" fill="{PAL["card_alt"]}" stroke="{PAL["border"]}" stroke-width="1"/>')
    parts.append(f'<text x="{rx + hw - 76}" y="{hy + 24.5}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.8" font-weight="600" fill="{PAL["sky"]}">NATIVE GRAPH ONLY</text>')
    parts.append(f'<text x="{rx + 18}" y="{hy + 67}" font-family="{FONT_MONO}" font-size="38" font-weight="800" fill="{PAL["sky"]}">{_fmt(analytics.contributions_total)}</text>')

    idx_txt = f"{analytics.contributions_indexed_accounts}/{analytics.accounts_total} accounts indexed"
    parts.append(f'<text x="{rx + 132}" y="{hy + 44}" font-family="{FONT_MONO}" font-size="9.8" font-weight="600" fill="{PAL["text_2"]}">{_esc(idx_txt)}</text>')
    sup_txt = (
        f"{analytics.contributions_suppressed_accounts} return 0 despite linked commits*"
        if analytics.contributions_suppressed_accounts > 0
        else "All accounts indexed on GitHub"
    )
    parts.append(f'<text x="{rx + 132}" y="{hy + 61}" font-family="{FONT_SANS}" font-size="8.9" fill="{PAL["muted"]}">{_esc(sup_txt)}</text>')
    # Mini indigo accent fill bar showing indexed proportion
    idx_ratio = analytics.contributions_indexed_accounts / max(analytics.accounts_total, 1)
    parts.append(f'<rect x="{rx + 132}" y="{hy + 68}" width="276" height="6" rx="3" fill="{PAL["track"]}"/>')
    parts.append(f'<rect x="{rx + 132}" y="{hy + 68}" width="{max(6.0, 276 * idx_ratio):.1f}" height="6" rx="3" fill="{PAL["sky"]}"/>')

    # Row 2: 6 balanced compact KPI tiles (872px total, gap 10 -> 137px each)
    s = analytics.streak
    kpis = [
        ("ALL-BRANCH SHAs", _fmt(analytics.total_commits), f"{analytics.non_default_branch_commits} non-default", PAL["cyan"]),
        ("REPOSITORIES", _fmt(analytics.total_repos_non_fork), f"{analytics.total_repos_public} pub · {analytics.total_repos_private} priv", PAL["iris"]),
        ("STARS / FORKS", f"{analytics.total_stars} / {analytics.total_forks}", f"{analytics.total_watchers} watchers", PAL["amber"]),
        ("PRs / MERGED", f"{analytics.total_prs} / {analytics.prs_merged}", f"{analytics.prs_open} open · {analytics.bot_prs_excluded} bot excl", PAL["rose"]),
        ("ISSUES", _fmt(analytics.total_issues), f"{analytics.issues_open} open · {analytics.issues_closed} closed", PAL["mint"]),
        ("STREAK / ACTIVE", f"{s.current_streak if s else 0}d / {s.active_days_total if s else 0}d", f"best {s.longest_streak if s else 0}d", PAL["sky"]),
    ]
    ty, th, gap = 158, 72, 10
    tw = (w - 48 - gap * 5) / 6
    for idx, (lbl, val, sub, acc) in enumerate(kpis):
        tx = 24 + idx * (tw + gap)
        parts.append(f'<rect x="{tx:.1f}" y="{ty}" width="{tw:.1f}" height="{th}" rx="10" fill="{PAL["card"]}" stroke="{PAL["border"]}" stroke-width="1"/>')
        parts.append(f'<circle cx="{tx + 14:.1f}" cy="{ty + 17}" r="2.8" fill="{acc}"/>')
        parts.append(f'<text x="{tx + 22:.1f}" y="{ty + 20}" font-family="{FONT_SANS}" font-size="8" font-weight="700" letter-spacing="0.6" fill="{PAL["muted"]}">{_esc(lbl)}</text>')
        parts.append(f'<text x="{tx + 12:.1f}" y="{ty + 46}" font-family="{FONT_MONO}" font-size="17.5" font-weight="800" fill="{PAL["text"]}">{_esc(val)}</text>')
        parts.append(f'<text x="{tx + 12:.1f}" y="{ty + 62}" font-family="{FONT_SANS}" font-size="8.2" fill="{PAL["muted"]}">{_esc(sub)}</text>')

    return _shell(w, h, "Unified GitHub Analytics Overview", "\n".join(parts), gid)


def render_forks(analytics: UnifiedAnalytics) -> str:
    """Card 5 (920×174): Dedicated Fork History & Contributions card.

    Visually distinguishes inherited upstream history (amber/muted, excluded)
    from genuine authored work (iris/cyan, included in personal total).
    """
    w, h = 920, 174
    gid = "bento_fk"
    parts: List[str] = [
        f'<text x="24" y="30" font-family="{FONT_SANS}" font-size="12" font-weight="800" letter-spacing="1.2" fill="{PAL["amber"]}">FORK HISTORY &amp; CONTRIBUTIONS</text>',
        f'<text x="{w - 24}" y="30" text-anchor="end" font-family="{FONT_MONO}" font-size="9" fill="{PAL["subtle"]}">{analytics.total_repos_forks_excluded} forked repos · {analytics.total_branches} branches · {analytics.total_releases} releases</text>',
    ]

    # Left Card: Inherited Upstream History (prominent amber-accented block)
    by, bh, bw = 46, 108, 428
    parts.append(f'<rect x="24" y="{by}" width="{bw}" height="{bh}" rx="12" fill="{PAL["card"]}" stroke="{PAL["amber"]}" stroke-opacity="0.38" stroke-width="1"/>')
    parts.append(f'<text x="42" y="{by + 23}" font-family="{FONT_SANS}" font-size="8.8" font-weight="700" letter-spacing="0.9" fill="{PAL["amber"]}">INHERITED UPSTREAM COMMITS</text>')
    parts.append(f'<rect x="{24 + bw - 148}" y="{by + 11}" width="132" height="18" rx="9" fill="#261B06" stroke="{PAL["amber"]}" stroke-opacity="0.35" stroke-width="0.9"/>')
    parts.append(f'<text x="{24 + bw - 82}" y="{by + 23}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.4" font-weight="700" fill="{PAL["amber"]}">NOT PERSONAL WORK</text>')

    parts.append(f'<text x="42" y="{by + 67}" font-family="{FONT_MONO}" font-size="34" font-weight="800" fill="{PAL["text"]}">{analytics.upstream_fork_commits_excluded:,}</text>')

    # Per-fork upstream breakdown (dynamic, privacy-safe — never shows repo names)
    up_list = analytics.fork_upstream_breakdown or [analytics.upstream_fork_commits_excluded]
    labels = ["Main upstream fork", "Other upstream fork", "Additional fork"]
    for idx, cnt in enumerate(up_list[:2]):
        ry = by + 48 + idx * 20
        lbl = labels[idx] if idx < len(labels) else f"Fork #{idx + 1}"
        parts.append(f'<text x="210" y="{ry}" font-family="{FONT_MONO}" font-size="10.2" font-weight="700" fill="{PAL["amber"]}">{cnt:,}</text>')
        parts.append(f'<text x="274" y="{ry}" font-family="{FONT_SANS}" font-size="9.2" fill="{PAL["muted"]}">{lbl}</text>')

    parts.append(
        f'<text x="42" y="{by + 93}" font-family="{FONT_SANS}" font-size="8.6" fill="{PAL["subtle"]}">'
        "Inherited from parent repos — excluded from personal commit totals.</text>"
    )

    # Right Card: Genuine Personal Work (iris/cyan-accented block)
    rx = 24 + bw + 16
    parts.append(f'<rect x="{rx}" y="{by}" width="{bw}" height="{bh}" rx="12" fill="{PAL["card"]}" stroke="{PAL["border_hi"]}" stroke-width="1"/>')
    parts.append(f'<text x="{rx + 18}" y="{by + 23}" font-family="{FONT_SANS}" font-size="8.8" font-weight="700" letter-spacing="0.9" fill="{PAL["cyan"]}">PERSONAL WORK &amp; COLLECTION TOTALS</text>')

    rows = [
        (f"{analytics.fork_self_authored_commits:,}", "My genuine commits inside the fork", f"already in {analytics.commits_self_authored:,}", PAL["mint"]),
        (f"{analytics.commits_self_authored:,}", "My unique authored commits", "all 3 accounts", PAL["cyan"]),
        (f"{analytics.total_commits:,}", "All-branch unique commit SHAs", "collected total", PAL["iris"]),
    ]
    for idx, (num, label, tag, col) in enumerate(rows):
        ry = by + 48 + idx * 24
        parts.append(f'<circle cx="{rx + 22}" cy="{ry - 3.5}" r="3" fill="{col}"/>')
        parts.append(f'<text x="{rx + 33}" y="{ry}" font-family="{FONT_MONO}" font-size="12.5" font-weight="800" fill="{col}">{_esc(num)}</text>')
        parts.append(f'<text x="{rx + 82}" y="{ry}" font-family="{FONT_SANS}" font-size="9.5" fill="{PAL["text_2"]}">{_esc(label)}</text>')
        parts.append(f'<text x="{rx + bw - 18}" y="{ry}" text-anchor="end" font-family="{FONT_MONO}" font-size="8.3" fill="{PAL["muted"]}">{_esc(tag)}</text>')

    return _shell(w, h, "Fork History and Contributions", "\n".join(parts), gid)


def render_activity(analytics: UnifiedAnalytics) -> str:
    """Card 2 (920×286): 53-week commit heatmap + Monthly (12m) & Weekly/Yearly trend."""
    w, h = 920, 286
    gid = "bento_act"
    ramps = (PAL["h0"], PAL["h1"], PAL["h2"], PAL["h3"], PAL["h4"])

    parts: List[str] = [
        f'<text x="24" y="30" font-family="{FONT_SANS}" font-size="12" font-weight="800" letter-spacing="1.2" fill="{PAL["iris"]}">CONTRIBUTION HEATMAP</text>',
        f'<text x="206" y="30" font-family="{FONT_MONO}" font-size="9.5" fill="{PAL["muted"]}">{_esc(analytics.heatmap_start)} → {_esc(analytics.heatmap_end)}</text>',
        f'<text x="{w - 24}" y="30" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" font-weight="700" fill="{PAL["cyan"]}">{_fmt(analytics.heatmap_total)} unique commits</text>',
    ]

    gx, gy, cs, cg = 56, 56, 13.1, 2.7
    step = cs + cg
    for row, lbl in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        parts.append(f'<text x="{gx - 8}" y="{gy + row * step + cs * 0.78:.1f}" text-anchor="end" font-family="{FONT_SANS}" font-size="8.8" fill="{PAL["muted"]}">{lbl}</text>')

    last_x = -40.0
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
            if m_num is not None and m_num != prev_m and (x - last_x) >= 36:
                parts.append(f'<text x="{x:.1f}" y="{gy - 7}" font-family="{FONT_SANS}" font-size="8.8" fill="{PAL["muted"]}">{MONTH_SHORT[m_num - 1]}</text>')
                last_x = x
                prev_m = m_num
        color = ramps[max(0, min(4, cell.level))]
        word = "commit" if cell.count == 1 else "commits"
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cs:.1f}" height="{cs:.1f}" rx="2.8" fill="{color}"><title>{_esc(cell.date)}: {cell.count} {word}</title></rect>')

    # Legend inline at right below grid
    lx = w - 24 - (5 * 11 + 66)
    parts.append(f'<text x="{lx}" y="177" font-family="{FONT_SANS}" font-size="8.5" fill="{PAL["subtle"]}">Less</text>')
    for lvl, col_hex in enumerate(ramps):
        parts.append(f'<rect x="{lx + 24 + lvl * 11}" y="169" width="9" height="9" rx="2" fill="{col_hex}"/>')
    parts.append(f'<text x="{lx + 24 + 5 * 11 + 4}" y="177" font-family="{FONT_SANS}" font-size="8.5" fill="{PAL["subtle"]}">More</text>')
    if analytics.streak:
        pk = f"Peak: {analytics.streak.most_active_month or '—'} ({analytics.streak.most_active_month_count})"
        parts.append(f'<text x="56" y="177" font-family="{FONT_SANS}" font-size="8.8" fill="{PAL["muted"]}">{_esc(pk)}  ·  {analytics.streak.active_days_total} active days</text>')

    # Bottom band: Monthly (12M) left (456px) + Weekly (12W) & Yearly right (400px)
    by_y, bh = 188, 84
    m_pts = analytics.monthly_activity
    m_max = max((p.count for p in m_pts), default=1) or 1
    parts.append(f'<rect x="24" y="{by_y}" width="456" height="{bh}" rx="10" fill="{PAL["card"]}" stroke="{PAL["border"]}" stroke-width="1"/>')
    parts.append(f'<text x="36" y="{by_y + 17}" font-family="{FONT_SANS}" font-size="8.8" font-weight="700" letter-spacing="0.8" fill="{PAL["muted"]}">MONTHLY (12M)</text>')
    parts.append(f'<text x="468" y="{by_y + 17}" text-anchor="end" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{PAL["iris"]}">{sum(p.count for p in m_pts):,} · pk {m_max}</text>')
    mpx, mpy, mpw, mph = 36, by_y + 26, 432, 40
    slot_w = mpw / max(len(m_pts), 1)
    bar_w = max(8.0, slot_w * 0.62)
    for i, p in enumerate(m_pts):
        bar_h = (p.count / m_max) * mph if p.count > 0 else 1.5
        bx = mpx + i * slot_w + (slot_w - bar_w) / 2
        by = mpy + mph - bar_h
        fill = f"url(#{gid}_vbar)" if p.count > 0 else PAL["track"]
        parts.append(f'<rect x="{bx:.2f}" y="{by:.2f}" width="{bar_w:.2f}" height="{bar_h:.2f}" rx="2.5" fill="{fill}"><title>{_esc(p.key)}: {p.count}</title></rect>')
        if i in (0, 2, 4, 6, 8, 10, len(m_pts) - 1):
            parts.append(f'<text x="{bx + bar_w / 2:.1f}" y="{mpy + mph + 12}" text-anchor="middle" font-family="{FONT_SANS}" font-size="7.6" fill="{PAL["subtle"]}">{_esc(p.label)}</text>')

    # Right: Weekly area curve + compact Yearly summary chips
    wx, ww = 496, 400
    w_pts = analytics.weekly_activity
    w_max = max((p.count for p in w_pts), default=1) or 1
    parts.append(f'<rect x="{wx}" y="{by_y}" width="{ww}" height="{bh}" rx="10" fill="{PAL["card"]}" stroke="{PAL["border"]}" stroke-width="1"/>')
    parts.append(f'<text x="{wx + 12}" y="{by_y + 17}" font-family="{FONT_SANS}" font-size="8.8" font-weight="700" letter-spacing="0.8" fill="{PAL["muted"]}">WEEKLY (12W)  &amp;  YEARLY</text>')
    yr_str = "  ·  ".join(f"{p.label}: {p.count:,}" for p in analytics.yearly_activity[-3:])
    parts.append(f'<text x="{wx + ww - 12}" y="{by_y + 17}" text-anchor="end" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{PAL["cyan"]}">{_esc(yr_str)}</text>')

    wpx, wpy, wpw, wph = wx + 14, by_y + 27, ww - 28, 38
    base_y = wpy + wph
    parts.append(f'<line x1="{wpx}" y1="{base_y}" x2="{wpx + wpw}" y2="{base_y}" stroke="{PAL["border"]}" stroke-width="1"/>')
    if len(w_pts) >= 2:
        coords = [(wpx + (i / (len(w_pts) - 1)) * wpw, base_y - (p.count / w_max) * wph, p) for i, p in enumerate(w_pts)]
        line_d = " ".join((f"M{cx:.2f},{cy:.2f}" if i == 0 else f"L{cx:.2f},{cy:.2f}") for i, (cx, cy, _) in enumerate(coords))
        area_d = f"{line_d} L{coords[-1][0]:.2f},{base_y:.2f} L{coords[0][0]:.2f},{base_y:.2f} Z"
        parts.append(f'<path d="{area_d}" fill="url(#{gid}_area)"/>')
        parts.append(f'<path d="{line_d}" fill="none" stroke="{PAL["cyan"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
        for cx, cy, p in coords:
            dc = PAL["rose"] if (p.count == w_max and w_max > 0) else PAL["cyan"]
            parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="2.5" fill="{dc}"><title>{_esc(p.key)}: {p.count}</title></circle>')
        parts.append(f'<text x="{wpx}" y="{base_y + 12}" font-family="{FONT_SANS}" font-size="7.6" fill="{PAL["subtle"]}">{_esc(w_pts[0].label)}</text>')
        parts.append(f'<text x="{wpx + wpw}" y="{base_y + 12}" text-anchor="end" font-family="{FONT_SANS}" font-size="7.6" fill="{PAL["subtle"]}">{_esc(w_pts[-1].label)}</text>')

    return _shell(w, h, "Contribution Heatmap and Activity Trends", "\n".join(parts), gid)


def render_accounts(analytics: UnifiedAnalytics) -> str:
    """Card 3 (452×268): Clean 3-account comparison + Combined footer bar."""
    w, h = 452, 268
    parts: List[str] = [
        f'<text x="20" y="31" font-family="{FONT_SANS}" font-size="11.8" font-weight="800" letter-spacing="1.2" fill="{PAL["iris"]}">ACCOUNTS</text>',
        f'<text x="{w - 20}" y="31" text-anchor="end" font-family="{FONT_MONO}" font-size="8.6" fill="{PAL["subtle"]}">SECONDARY HANDLES MASKED</text>',
    ]

    cols = {"lbl": 26, "repos": 168, "uniq": 236, "self": 304, "pr": 366, "contrib": 426}
    hy = 56
    for txt, cx, anc in (
        ("Account", cols["lbl"], "start"),
        ("Repos", cols["repos"], "end"),
        ("Unique", cols["uniq"], "end"),
        ("Authored", cols["self"], "end"),
        ("PR/Iss", cols["pr"], "end"),
        ("Contrib*", cols["contrib"], "end"),
    ):
        parts.append(f'<text x="{cx}" y="{hy}" text-anchor="{anc}" font-family="{FONT_SANS}" font-size="8.5" font-weight="700" fill="{PAL["muted"]}">{txt}</text>')
    parts.append(f'<line x1="20" y1="{hy + 7}" x2="{w - 20}" y2="{hy + 7}" stroke="{PAL["border"]}" stroke-width="1"/>')

    for idx, acc in enumerate(analytics.accounts[:3]):
        ry = 92 + idx * 41
        dot_c = PAL["mint"] if acc.status == "ok" else (PAL["amber"] if acc.status == "partial" else PAL["err"])
        lbl = acc.display_label.replace("Main Account", "Main").replace("Secondary Account ", "Secondary ")
        repo_s = f"{acc.owned_non_fork_repos}" if acc.owned_non_fork_repos is not None else "N/A"
        pr_s = f"{acc.prs_total}/{acc.issues_total}" if (acc.prs_total is not None and acc.issues_total is not None) else "N/A"
        if acc.contributions_total is None:
            ct, cc = "N/A", PAL["amber"]
        elif acc.contributions_indexed is False:
            ct, cc = "0*", PAL["subtle"]
        else:
            ct, cc = f"{acc.contributions_total:,}", PAL["sky"]

        parts.append(f'<rect x="20" y="{ry - 19}" width="{w - 40}" height="34" rx="8" fill="{PAL["card"]}" stroke="{PAL["border"]}" stroke-width="0.9"/>')
        parts.append(f'<circle cx="31" cy="{ry - 2}" r="3" fill="{dot_c}"/>')
        parts.append(f'<text x="41" y="{ry + 2}" font-family="{FONT_SANS}" font-size="10.5" font-weight="700" fill="{PAL["text"]}">{_esc(lbl)}</text>')
        parts.append(f'<text x="{cols["repos"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.8" fill="{PAL["text_2"]}">{_esc(repo_s)}</text>')
        parts.append(f'<text x="{cols["uniq"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{PAL["cyan"]}">{_fmt(acc.commits_total)}</text>')
        parts.append(f'<text x="{cols["self"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{PAL["iris"]}">{_fmt(acc.commits_self_authored)}</text>')
        parts.append(f'<text x="{cols["pr"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.4" fill="{PAL["rose"]}">{_esc(pr_s)}</text>')
        parts.append(f'<text x="{cols["contrib"]}" y="{ry + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" font-weight="600" fill="{cc}">{_esc(ct)}</text>')

    # Combined Total Row
    ty = 219
    parts.append(f'<rect x="20" y="{ty - 20}" width="{w - 40}" height="36" rx="9" fill="{PAL["card_alt"]}" stroke="{PAL["border_hi"]}" stroke-width="1"/>')
    parts.append(f'<text x="30" y="{ty + 2}" font-family="{FONT_SANS}" font-size="10.6" font-weight="800" fill="{PAL["cyan"]}">Combined</text>')
    parts.append(f'<text x="{cols["repos"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{PAL["text"]}">{analytics.total_repos_non_fork:,}</text>')
    parts.append(f'<text x="{cols["uniq"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.4" font-weight="800" fill="{PAL["cyan"]}">{analytics.total_commits:,}</text>')
    parts.append(f'<text x="{cols["self"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" font-weight="800" fill="{PAL["iris"]}">{analytics.commits_self_authored:,}</text>')
    parts.append(f'<text x="{cols["pr"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.6" font-weight="700" fill="{PAL["rose"]}">{analytics.total_prs}/{analytics.total_issues}</text>')
    parts.append(f'<text x="{cols["contrib"]}" y="{ty + 2}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" font-weight="800" fill="{PAL["sky"]}">{_fmt(analytics.contributions_total)}</text>')

    parts.append(f'<text x="20" y="254" font-family="{FONT_SANS}" font-size="8.2" fill="{PAL["subtle"]}">*0 = GitHub graph returned 0 despite linked commits. Combined includes cross-account authorship.</text>')
    return _shell(w, h, "Account-Wise Statistics", "\n".join(parts), "bento_acc")


def render_languages(analytics: UnifiedAnalytics) -> str:
    """Card 4 (452×268): Pure-SVG Donut Ring + ranked language bars + repo summary."""
    w, h = 452, 268
    total_bytes = sum(l.bytes for l in analytics.languages)
    parts: List[str] = [
        f'<text x="20" y="31" font-family="{FONT_SANS}" font-size="11.8" font-weight="800" letter-spacing="1.2" fill="{PAL["iris"]}">LANGUAGES &amp; CODEBASE</text>',
        f'<text x="{w - 20}" y="31" text-anchor="end" font-family="{FONT_MONO}" font-size="9.2" fill="{PAL["cyan"]}">{_fmt_bytes(total_bytes)}</text>',
    ]

    # Donut ring centered at (104, 136), radius 60, stroke-width 17
    cx, cy, r = 104.0, 136.0, 60.0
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
    parts.append(f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" font-family="{FONT_MONO}" font-size="15.5" font-weight="800" fill="{PAL["text"]}">{len(analytics.languages)}</text>')
    parts.append(f'<text x="{cx}" y="{cy + 14}" text-anchor="middle" font-family="{FONT_SANS}" font-size="8.6" font-weight="600" fill="{PAL["muted"]}">languages</text>')

    # Ranked legend on right (x=196..432)
    lx = 196
    for idx, lang in enumerate(analytics.languages[:8]):
        ly = 62 + idx * 23
        parts.append(f'<circle cx="{lx + 4}" cy="{ly - 3}" r="3.8" fill="{_esc(lang.color)}"/>')
        parts.append(f'<text x="{lx + 15}" y="{ly}" font-family="{FONT_SANS}" font-size="10" font-weight="600" fill="{PAL["text"]}">{_esc(lang.name)}</text>')
        parts.append(f'<text x="{w - 22}" y="{ly}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{PAL["text_2"]}">{lang.percentage:.1f}%</text>')
        parts.append(f'<rect x="{lx + 15}" y="{ly + 4}" width="215" height="3.2" rx="1.6" fill="{PAL["track"]}"/>')
        fw = max(2.0, (lang.percentage / 100.0) * 215)
        parts.append(f'<rect x="{lx + 15}" y="{ly + 4}" width="{fw:.1f}" height="3.2" rx="1.6" fill="{_esc(lang.color)}"/>')

    # Clean 1-line footer (no duplicate upstream count)
    foot = f"Owned non-fork repos: {analytics.total_repos_public} public  ·  {analytics.total_repos_private} private (names hidden)"
    parts.append(f'<text x="20" y="254" font-family="{FONT_SANS}" font-size="8.3" fill="{PAL["subtle"]}">{_esc(foot)}</text>')
    return _shell(w, h, "Programming Language Distribution", "\n".join(parts), "bento_lang")


def render_profile_summary(analytics: UnifiedAnalytics) -> str:
    """Compact right-floating card (300×228) for THE PERSON BEHIND THE CODE.

    Generated directly from the exact same `UnifiedAnalytics` payload as the
    main GitHub Analytics dashboard (single source of truth).
    """
    w, h = 300, 228
    gid = "bento_sum"
    is_ok = analytics.overall_status == "ok"
    pill_txt = f"{analytics.accounts_ok}/{analytics.accounts_total} OK" if is_ok else (
        f"{analytics.accounts_ok}/{analytics.accounts_total}" if analytics.overall_status == "partial" else "N/A"
    )
    pill_fg = PAL["mint"] if is_ok else (PAL["amber"] if analytics.overall_status == "partial" else PAL["err"])
    pill_bg = "#08241C" if is_ok else ("#261B06" if analytics.overall_status == "partial" else "#2A1014")

    parts: List[str] = [
        f'<text x="18" y="29" font-family="{FONT_SANS}" font-size="11" font-weight="800" letter-spacing="1.1" fill="{PAL["iris"]}">UNIFIED STATS</text>',
        f'<rect x="{w - 18 - 54}" y="15" width="54" height="19" rx="9.5" fill="{pill_bg}" stroke="{pill_fg}" stroke-opacity="0.4" stroke-width="1"/>',
        f'<circle cx="{w - 18 - 44}" cy="24.5" r="2.5" fill="{pill_fg}"/>',
        f'<text x="{w - 18 - 37}" y="27.8" font-family="{FONT_MONO}" font-size="8.2" font-weight="700" fill="{pill_fg}">{_esc(pill_txt)}</text>',
        f'<line x1="18" y1="42" x2="{w - 18}" y2="42" stroke="{PAL["border"]}" stroke-width="1"/>',
    ]

    rows = [
        ("Unique Authored Commits", _fmt(analytics.commits_self_authored), PAL["cyan"]),
        ("Owned Repositories", _fmt(analytics.total_repos_non_fork), PAL["iris"]),
        ("Total Stars Earned", _fmt(analytics.total_stars), PAL["amber"]),
        ("Pull Requests", _fmt(analytics.total_prs), PAL["sky"]),
        ("Merged PRs", _fmt(analytics.prs_merged), PAL["rose"]),
        ("Issues", _fmt(analytics.total_issues), PAL["mint"]),
    ]

    for idx, (label, val, col) in enumerate(rows):
        ry = 64 + idx * 24
        parts.append(f'<circle cx="22" cy="{ry - 3.5}" r="2.6" fill="{col}"/>')
        parts.append(f'<text x="32" y="{ry}" font-family="{FONT_SANS}" font-size="10.2" fill="{PAL["text_2"]}">{_esc(label)}</text>')
        parts.append(f'<text x="{w - 18}" y="{ry}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.2" font-weight="800" fill="{col}">{_esc(val)}</text>')

    parts.append(f'<line x1="18" y1="201" x2="{w - 18}" y2="201" stroke="{PAL["border"]}" stroke-width="1"/>')
    parts.append(
        f'<text x="18" y="216" font-family="{FONT_SANS}" font-size="8.2" fill="{PAL["subtle"]}">'
        f"Combined across {analytics.accounts_total} accounts · Private hidden</text>"
    )
    return _shell(w, h, "Unified GitHub Stats Summary", "\n".join(parts), gid)


def generate_all_svgs(analytics: UnifiedAnalytics) -> Dict[str, str]:
    """Generate the 5 Bento dashboard cards plus compact top profile summary card."""
    return {
        "profile-summary.svg": render_profile_summary(analytics),
        "dashboard-overview.svg": render_overview(analytics),
        "dashboard-forks.svg": render_forks(analytics),
        "dashboard-activity.svg": render_activity(analytics),
        "dashboard-accounts.svg": render_accounts(analytics),
        "dashboard-languages.svg": render_languages(analytics),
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
