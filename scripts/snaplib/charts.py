"""Dependency-free inline SVG charts for the HTML report.

Colors come from CSS variables defined by the page (--series-1/2, --grid, --ink, --muted),
so light and dark mode are handled by the stylesheet. Each mark has a <title> tooltip and
an invisible, larger hit area; every chart has a text table elsewhere in the report."""
import html
import math

from . import i18n
from .i18n import _

W, H = 640, 220
PAD_L, PAD_R, PAD_T, PAD_B = 56, 16, 28, 32


def compact(v):
    if v is None:
        return i18n.na()
    a = abs(v)
    sep = " " if i18n.lang() == "tr" else ""
    for div, suf in i18n.suffixes():
        if a >= div:
            x = v / div
            return f"{i18n.number(x, 1 if abs(x) < 100 else 0)}{sep}{suf}"
    return i18n.number(v, 2 if a < 100 else 0)


def nice_ticks(lo, hi, n=4):
    if hi == lo:
        hi = lo + (abs(lo) or 1)
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = min((s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw), default=10 * mag)
    ticks = [round(math.floor(lo / step) * step, 10)]
    while ticks[-1] < hi - 1e-9:  # the top tick always covers the largest value
        ticks.append(round(ticks[-1] + step, 10))
    return ticks


def axis_label(v):
    if v == int(v) and abs(v) < 1000:
        return str(int(v))
    return compact(v)


def _frame(title, ticks, y, legend=""):
    e = html.escape
    out = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="{e(title)}">',
           f'<text x="{PAD_L}" y="16" class="ct">{e(title)}</text>{legend}']
    for t in ticks:
        yy = y(t)
        out.append(f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{yy:.1f}" y2="{yy:.1f}" class="grid"/>')
        out.append(f'<text x="{PAD_L - 8}" y="{yy + 4:.1f}" class="ax" text-anchor="end">{e(axis_label(t))}</text>')
    return out


def line_chart(points, title):
    """points: [(label, value)] oldest first."""
    pts = [(lab, v) for lab, v in points if v is not None]
    if len(pts) < 2:
        return ""
    vals = [v for _, v in pts]
    ticks = nice_ticks(min(vals), max(vals))
    lo, hi = ticks[0], ticks[-1]
    x = lambda i: PAD_L + i * (W - PAD_L - PAD_R) / (len(pts) - 1)
    y = lambda v: PAD_T + (hi - v) * (H - PAD_T - PAD_B) / ((hi - lo) or 1)
    out = _frame(title, ticks, y)
    d = " ".join(f"{'M' if i == 0 else 'L'}{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(pts))
    out.append(f'<path d="{d}" class="s1 line"/>')
    step = (W - PAD_L - PAD_R) / (len(pts) - 1)
    for i, (lab, v) in enumerate(pts):
        out.append(f'<g class="hit"><rect x="{x(i) - step / 2:.1f}" y="{PAD_T}" width="{step:.1f}" '
                   f'height="{H - PAD_T - PAD_B}"/><circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="4" class="s1 dot"/>'
                   f'<title>{html.escape(str(lab))}: {html.escape(compact(v))}</title></g>')
    for i in sorted({0, len(pts) // 2, len(pts) - 1}):
        anchor = "start" if i == 0 else "end" if i == len(pts) - 1 else "middle"
        out.append(f'<text x="{x(i):.1f}" y="{H - 10}" class="ax" text-anchor="{anchor}">{html.escape(str(pts[i][0]))}</text>')
    out.append("</svg>")
    return "".join(out)


def bar_chart(labels, series, title):
    """labels oldest first; series: [(name, values aligned with labels)] (max 2 shown)."""
    series = [(n, v) for n, v in series if v and any(x is not None for x in v)][:2]
    if not labels or not series:
        return ""
    allv = [x for _, v in series for x in v if x is not None] + [0]
    vmin, vmax = min(allv), max(allv)
    # A tiny negative value (e.g. one weak quarter) should not add a whole empty band below 0:
    # keep 0 as the bottom tick and stretch the plot just enough to show the bar.
    small_neg = vmin < 0 and -vmin < 0.08 * (vmax - vmin)
    ticks = nice_ticks(0 if small_neg else vmin, vmax)
    lo, hi = (vmin * 1.15 if small_neg else ticks[0]), ticks[-1]
    y = lambda v: PAD_T + (hi - v) * (H - PAD_T - PAD_B) / ((hi - lo) or 1)
    legend = "".join(
        f'<rect x="{W - PAD_R - 190 + i * 100}" y="7" width="10" height="10" rx="2" class="s{i + 1} fill"/>'
        f'<text x="{W - PAD_R - 175 + i * 100}" y="16" class="ax">{html.escape(n)}</text>'
        for i, (n, _) in enumerate(series)) if len(series) > 1 else ""
    out = _frame(title, ticks, y, legend)
    slot = (W - PAD_L - PAD_R) / len(labels)
    bw = min(24.0, (slot - 12) / len(series) - 2)
    group_w = len(series) * bw + (len(series) - 1) * 2
    for i, lab in enumerate(labels):
        gx = PAD_L + i * slot + (slot - group_w) / 2
        tip = [f"{lab}"]
        for j, (name, vals) in enumerate(series):
            v = vals[i] if i < len(vals) else None
            tip.append(f"{name}: {compact(v)}")
            if v is None:
                continue
            bx, top, base = gx + j * (bw + 2), y(max(v, 0)), y(min(v, 0))
            h = max(base - top, 1)
            r = min(4, h, bw / 2)
            if v >= 0:   # rounded data end on top, square at the baseline
                d = (f"M{bx:.1f},{base:.1f} V{top + r:.1f} Q{bx:.1f},{top:.1f} {bx + r:.1f},{top:.1f} "
                     f"H{bx + bw - r:.1f} Q{bx + bw:.1f},{top:.1f} {bx + bw:.1f},{top + r:.1f} V{base:.1f} Z")
            else:        # rounded data end at the bottom
                d = (f"M{bx:.1f},{top:.1f} V{base - r:.1f} Q{bx:.1f},{base:.1f} {bx + r:.1f},{base:.1f} "
                         f"H{bx + bw - r:.1f} Q{bx + bw:.1f},{base:.1f} {bx + bw:.1f},{base - r:.1f} V{top:.1f} Z")
            out.append(f'<path d="{d}" class="s{j + 1} fill"/>')
        out.append(f'<g class="hit"><rect x="{PAD_L + i * slot:.1f}" y="{PAD_T}" width="{slot:.1f}" '
                   f'height="{H - PAD_T - PAD_B}"/><title>{html.escape(" · ".join(tip))}</title></g>')
        out.append(f'<text x="{PAD_L + i * slot + slot / 2:.1f}" y="{H - 10}" class="ax" text-anchor="middle">{html.escape(str(lab))}</text>')
    zero = y(0)
    out.append(f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{zero:.1f}" y2="{zero:.1f}" class="base"/>')
    out.append("</svg>")
    return "".join(out)


STYLE = """
:root{--bg:#fff;--ink:#191919;--muted:#666;--grid:#e6e6e6;--series-1:#257de0;--series-2:#f47230}
@media (prefers-color-scheme:dark){:root{--bg:#191919;--ink:#efefef;--muted:#9c9c9c;--grid:#333;--series-1:#338ced;--series-2:#e76624}}
body{background:var(--bg);color:var(--ink)}
a{color:var(--series-1)}
.charts{display:grid;grid-template-columns:1fr;gap:12px;margin:8px 0 16px}
@media (min-width:900px){.charts{grid-template-columns:1fr 1fr}}
.chart{width:100%;height:auto;border:1px solid var(--grid);border-radius:12px}
.chart .ct{font:500 13px system-ui,sans-serif;fill:var(--ink)}
.chart .ax{font:11px system-ui,sans-serif;fill:var(--muted)}
.chart .grid{stroke:var(--grid);stroke-width:1}
.chart .base{stroke:var(--muted);stroke-width:1}
.chart .line{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.chart .s1.line{stroke:var(--series-1)} .chart .s1.fill,.chart .s1.dot{fill:var(--series-1)}
.chart .s2.fill{fill:var(--series-2)}
.chart .dot{opacity:0;stroke:var(--bg);stroke-width:2}
.chart .hit rect{fill:transparent}
.chart .hit:hover .dot{opacity:1}
.chart .hit:hover rect{fill:var(--grid);opacity:.35}
"""


def for_snapshot(s):
    """Charts for one snapshot: price, annual revenue/net income, quarterly revenue/net income."""
    out = []
    h = s.get("price_history") or {}
    if h.get("series"):
        out.append(line_chart([(d, v) for d, v in h["series"]],
                              f"{s['ticker']} {_('weekly close, last 12 months')} ({h.get('currency') or s.get('currency')})"))
    fin = s.get("financials") or {}
    it = fin.get("items") or {}
    if fin.get("periods") and (it.get("revenue") or it.get("net_income")):
        labels = list(reversed(fin["periods"]))
        out.append(bar_chart(labels, [(_("Revenue"), list(reversed(it.get("revenue") or []))),
                                      (_("Net income"), list(reversed(it.get("net_income") or [])))],
                             f"{_('Annual revenue and net income')} ({fin.get('unit')})"))
    qt = s.get("quarterly") or {}
    qi = qt.get("items") or {}
    if qt.get("periods") and (qi.get("revenue") or qi.get("net_income")):
        labels = [p[2:] if p[:2] == "20" and "Q" in p else p[2:7] for p in reversed(qt["periods"])]
        out.append(bar_chart(labels, [(_("Revenue"), list(reversed(qi.get("revenue") or []))),
                                      (_("Net income"), list(reversed(qi.get("net_income") or [])))],
                             f"{_('Quarterly revenue and net income')} ({s.get('currency')})"))
    out = [c for c in out if c]
    return f'<div class="charts">{"".join(out)}</div>' if out else ""
