"""Renders snapshots as Markdown cards, a comparison table, CSV or a standalone HTML page,
in English or Turkish. The renderer only prints fetched/computed values; it never adds opinions."""
import csv
import html
import io

from . import i18n
from .i18n import _

LABELS = {
    "revenue": "Revenue", "net_income": "Net income", "total_assets": "Total assets",
    "total_liabilities": "Total liabilities", "total_equity": "Equity",
    "financial_debt": "Financial debt", "cash": "Cash", "current_assets": "Current assets",
    "current_liabilities": "Current liabilities", "operating_cf": "Operating cash flow",
    "capex": "Capital expenditure",
}


def big(v):
    if v is None:
        return i18n.na()
    a = abs(v)
    for div, suf in i18n.suffixes():
        if a >= div:
            return f"{i18n.number(v / div)} {suf}"
    return i18n.number(v)


def f(v, suffix="", nd=2):
    if v is None:
        return i18n.na()
    if isinstance(v, (int, float)):
        return i18n.pct(v, nd) if suffix == "%" else f"{i18n.number(v, nd)}{suffix}"
    return str(v)


def _row(*cells):
    return "| " + " | ".join(str(c) for c in cells) + " |"


def _is_na(v):
    return v in (None, "", "n/a", "yok")


def card(s, lang=None):
    with i18n.use(lang or i18n.lang()):
        return _card(s)


def summary_lines(sc):
    """Markdown version of the plain-language summary box."""
    sm = (sc or {}).get("summary")
    if not sm:
        return []
    L = [f"**{i18n.sm('title')}: {sc.get('value')}/100 · {i18n.sm(sm['band'])}**\n"]
    for c in sm["categories"]:
        name, _desc = i18n.sm(c["key"])
        if not c["available"]:
            L.append(f"- {name}: {i18n.sm('na')}")
        else:
            L.append(f"- {name}: {i18n.sm(c['band'])} ({c['points']:+d} {i18n.sm('range')} "
                     f"{c['min']:+d}…{c['max']:+d})")
    L.append(f"\n_{i18n.sm('disclaimer')}_\n")
    return L


def _card(s, with_summary=True):
    if s.get("error"):
        return f"### {s.get('input')}\n\n{s['error']}\n"
    q, sec, h = s.get("quote") or {}, s.get("sector_stats") or {}, s.get("price_history") or {}
    d, fin, sc = s.get("derived") or {}, s.get("financials") or {}, s.get("score") or {}
    cur = s.get("currency", "")
    L = []
    L.append(f"## {s['ticker']} · {s.get('company') or ''} ({s.get('exchange')}, {cur})")
    L.append(f"{_('Sector')}: {_(s.get('sector')) or i18n.na()} · {_('fetched')} {s['fetched_at']}\n")
    L.extend(_changes_block(s.get("changes")))
    if with_summary:
        L.extend(summary_lines(sc))

    L.append(f"**{_('Price & valuation')}**\n")
    L.append(_row(_("Metric"), _("Value"), _("Sector median")))
    L.append(_row("---", "---", "---"))
    L.append(_row(_("Price"), f(q.get("close") or h.get("last_close")), ""))
    L.append(_row(_("Market cap"), big(q.get("market_cap")), ""))
    L.append(_row(_("P/E"), f(q.get("pe")), f(sec.get("median_pe"))))
    L.append(_row(_("P/B"), f(q.get("pb")), f(sec.get("median_pb"))))
    L.append(_row(_("EV/EBITDA"), f(q.get("ev_ebitda")), ""))
    L.append(_row(_("ROE"), f(q.get("roe_pct"), "%"), f(sec.get("median_roe_pct"), "%")))
    L.append(_row(_("Net margin"), f(q.get("net_margin_pct"), "%"), f(sec.get("median_net_margin_pct"), "%")))
    L.append(f"\n{_('Sector peers')}: {sec.get('peer_count', i18n.na())} ({_(sec.get('scope', ''))})\n")

    if h:
        L.append(f"**{_('Price behaviour')} ({h.get('start')} → {h.get('end')})**\n")
        L.append(_row(_("1-year return"), _("52-week range"), _("Below high"), _("Volatility (ann.)"), _("Max drawdown")))
        L.append(_row("---", "---", "---", "---", "---"))
        L.append(_row(f(h.get("return_pct"), "%"), f"{f(h.get('low'))} – {f(h.get('high'))}",
                      f(h.get("pct_below_high"), "%"), f(h.get("volatility_annualized_pct"), "%"),
                      f(h.get("max_drawdown_pct"), "%")))
        L.append("")
        L.append(f"RSI(14) {f(q.get('rsi14'))} · SMA50 {f(q.get('sma50'))} · SMA200 {f(q.get('sma200'))}\n")

    if fin:
        periods = fin.get("periods") or []
        L.append(f"**{_('Financial statements')} ({_(fin.get('basis'))}, {fin.get('unit')})**\n")
        L.append(_row(_("Item"), *periods))
        L.append(_row("---", *["---"] * len(periods)))
        for k, label in LABELS.items():
            vals = (fin.get("items") or {}).get(k)
            if vals:
                L.append(_row(_(label), *[big(v) for v in vals]))
        L.append("")
    if d:
        L.append(f"**{_('Derived from statements')}**\n")
        years = (f" ({d['revenue_cagr_years']} {'yıl' if i18n.lang() == 'tr' else 'y'})"
                 if d.get("revenue_cagr_years") else "")
        pairs = [("Revenue growth (YoY)", f(d.get("revenue_growth_yoy_pct"), "%")),
                 ("Net income growth (YoY)", f(d.get("net_income_growth_yoy_pct"), "%")),
                 ("Revenue CAGR", f(d.get("revenue_cagr_pct"), "%") + years if d.get("revenue_cagr_pct") is not None else i18n.na()),
                 ("Real revenue growth (CPI-adj.)", f(d.get("real_revenue_growth_pct"), "%")),
                 ("Debt / equity", f(d.get("debt_to_equity"))),
                 ("Net debt", big(d.get("net_debt"))),
                 ("Current ratio", f(d.get("current_ratio"))),
                 ("Liabilities / assets", f(d.get("liabilities_to_assets"))),
                 ("Free cash flow", big(d.get("free_cash_flow"))),
                 ("FCF margin", f(d.get("fcf_margin_pct"), "%")),
                 ("Dividend per share", f(d.get("dividend_per_share"))),
                 ("Dividend yield", f(d.get("dividend_yield_pct"), "%")),
                 ("Last cash dividend", d.get("last_dividend_date") or i18n.na())]
        L.append(_row(_("Metric"), _("Value")))
        L.append(_row("---", "---"))
        for k, v in pairs:
            if not _is_na(v):
                L.append(_row(_(k), v))
        if d.get("bank_note"):
            L.append(f"\n_{i18n.note(d['bank_note'])}_")
        if fin.get("inflation_accounting_note"):
            L.append(f"\n_{i18n.note(fin['inflation_accounting_note'])}_")
        L.append("")

    L.extend(_quarter_block(s.get("quarterly"), fin.get("unit") if fin else s.get("currency")))

    disc = s.get("disclosures") or {}
    if disc.get("recent") or disc.get("upcoming"):
        L.append(f"**{_('Recent filings / disclosures')} ({disc.get('source')})**\n")
        for x in (disc.get("recent") or [])[:5]:
            form = f"{x['form']} · " if x.get("form") else ""
            L.append(f"- {x['date']} · {form}[{x['title']}]({x['url']})")
        for x in (disc.get("upcoming") or [])[:3]:
            L.append(f"- {_('Expected')}: {x.get('subject')} {x.get('period') or ''} {x.get('year') or ''} "
                     f"({x.get('window_start')} – {x.get('window_end')})")
        L.append("")

    m = s.get("macro")
    if m:
        bits = []
        if m.get("latest_cpi_yoy_pct") is not None:
            bits.append(f"{_('CPI inflation')} {f(m['latest_cpi_yoy_pct'], '%')} ({m.get('latest_cpi_month')})")
        if m.get("usdtry"):
            bits.append(f"USD/TRY {f(m['usdtry'], nd=4)}")
        if m.get("fed_funds_rate_pct") is not None:
            bits.append(f"{_('Fed funds')} {f(m['fed_funds_rate_pct'], '%')}")
        if bits:
            L.append(f"**{_('Macro context')} ({m.get('source')})**: " + " · ".join(bits) + "\n")

    L.append(f"**{_('Score breakdown')}: {sc.get('value')}/100** ({_('starts at')} {sc.get('start')})\n")
    for c in sc.get("contributions", []):
        L.append(f"- {c['points']:+d} {i18n.rule(c['rule'])}")
    L.append("")
    if s.get("technical_notes"):
        L.append(f"{_('Technical notes')}: " + "; ".join(i18n.note(x) for x in s["technical_notes"]) + "\n")

    L.append(f"**{_('Sources')}**\n")
    for st in s.get("sources_status", []):
        mark = "✓" if st["ok"] else "✗"
        L.append(f"- {mark} {_(st['source'])}: {_(st['detail'])}")
    links = [x.get("url") for x in (q, h, fin, disc, s.get("dividends") or {}, m or {}) if x and x.get("url")]
    for u in dict.fromkeys(links):
        L.append(f"- {u}")
    L.append("")
    L.append(f"_{s['disclaimer'].get(i18n.lang(), s['disclaimer']['en'])}_\n")
    return "\n".join(L)


def _quarter_block(qt, unit):
    if not qt or not qt.get("periods"):
        return []
    periods = qt["periods"][:8]
    n = len(periods)
    it, yoy = qt.get("items") or {}, qt.get("yoy_pct") or {}
    L = [f"**{_('Quarterly')} ({qt.get('source')}, {unit or ''})**\n", _row(_("Quarter"), *periods),
         _row("---", *["---"] * n)]
    if it.get("revenue"):
        L.append(_row(_("Revenue"), *[big(v) for v in it["revenue"][:n]]))
    if yoy.get("revenue"):
        L.append(_row(_("Revenue YoY"), *[f(v, "%") for v in yoy["revenue"][:n]]))
    if it.get("net_income"):
        L.append(_row(_("Net income"), *[big(v) for v in it["net_income"][:n]]))
    if yoy.get("net_income"):
        L.append(_row(_("Net income YoY"), *[f(v, "%") for v in yoy["net_income"][:n]]))
    if qt.get("net_margin_pct"):
        L.append(_row(_("Net margin"), *[f(v, "%") for v in qt["net_margin_pct"][:n]]))
    t = qt.get("ttm") or {}
    bits = []
    for k, label in (("revenue", "TTM revenue"), ("net_income", "TTM net income")):
        if t.get(k) is not None:
            g = (f" ({f(t[k + '_growth_pct'], '%')} {_('vs prior TTM')})"
                 if t.get(k + "_growth_pct") is not None else "")
            bits.append(f"{_(label)} {big(t[k])}{g}")
    if bits:
        L.append("\n" + " · ".join(bits))
    if qt.get("note"):
        L.append(f"\n_{i18n.note(qt['note'])}_")
    L.append("")
    return L


def quarter_block(qt, unit, lang=None):
    with i18n.use(lang or i18n.lang()):
        return _quarter_block(qt, unit)


def _q(s, k):
    return (s.get("quote") or {}).get(k)


# (header, cell formatter, sort value)
COMPARE_COLS = [
    ("Ticker", lambda s: s.get("ticker"), lambda s: s.get("ticker") or ""),
    ("Exch.", lambda s: s.get("exchange"), None),
    ("Sector", lambda s: (_(s.get("sector")) or "")[:22], None),
    ("Price", lambda s: f(_q(s, "close")), None),
    ("Mkt cap", lambda s: big(_q(s, "market_cap")), lambda s: _q(s, "market_cap")),
    ("P/E", lambda s: f(_q(s, "pe")), lambda s: _q(s, "pe")),
    ("Sector P/E", lambda s: f((s.get("sector_stats") or {}).get("median_pe")), None),
    ("P/B", lambda s: f(_q(s, "pb")), lambda s: _q(s, "pb")),
    ("ROE %", lambda s: f(_q(s, "roe_pct")), lambda s: _q(s, "roe_pct")),
    ("Net margin %", lambda s: f(_q(s, "net_margin_pct")), lambda s: _q(s, "net_margin_pct")),
    ("D/E", lambda s: f((s.get("derived") or {}).get("debt_to_equity")),
     lambda s: (s.get("derived") or {}).get("debt_to_equity")),
    ("1y return %", lambda s: f((s.get("price_history") or {}).get("return_pct")),
     lambda s: (s.get("price_history") or {}).get("return_pct")),
    ("Volatility %", lambda s: f((s.get("price_history") or {}).get("volatility_annualized_pct")),
     lambda s: (s.get("price_history") or {}).get("volatility_annualized_pct")),
    ("Score", lambda s: (s.get("score") or {}).get("value"), lambda s: (s.get("score") or {}).get("value")),
]
SORT_KEYS = {"ticker": "Ticker", "mcap": "Mkt cap", "pe": "P/E", "pb": "P/B", "roe": "ROE %",
             "margin": "Net margin %", "de": "D/E", "return": "1y return %",
             "volatility": "Volatility %", "score": "Score"}


def sort_snaps(snaps, sort=None, desc=None):
    ok = [s for s in snaps if not s.get("error")]
    if not sort:
        return ok
    header = SORT_KEYS[sort]
    key = next(k for h, _x, k in COMPARE_COLS if h == header)
    if desc is None:
        desc = sort in ("mcap", "roe", "margin", "return", "score")
    have = [s for s in ok if key(s) is not None]
    miss = [s for s in ok if key(s) is None]
    return sorted(have, key=key, reverse=desc) + miss


def compare(snaps, sort=None, title=None, lang=None):
    with i18n.use(lang or i18n.lang()):
        return _compare(snaps, sort, title)


def _compare(snaps, sort=None, title=None):
    ok = sort_snaps(snaps, sort)
    if len(ok) < 2:
        return ""
    cells = [[fn(s) for _h, fn, _k in COMPARE_COLS] for s in ok]
    keep = [i for i, (h, _f, _k) in enumerate(COMPARE_COLS)  # drop columns with no data at all
            if h == "Ticker" or any(not _is_na(row[i]) for row in cells)]
    L = [_row(*[_(COMPARE_COLS[i][0]) for i in keep]), _row(*["---"] * len(keep))]
    for row in cells:
        L.append(_row(*[row[i] for i in keep]))
    notes = []
    if all(not s.get("financials") for s in ok):
        notes.append("_" + _("Scores use screener data only (no statements fetched), so they include the "
                             "larger prudence penalty and are not comparable with full snapshots.") + "_")
    if sort:
        notes.append(f"_{_('Sorted by')}: {_(SORT_KEYS[sort])}. "
                     + _("Sorting is a view of the data, not a ranking of investments.") + "_")
    failed = [s.get("input") for s in snaps if s.get("error")]
    if failed:
        notes.append(f"_{_('No data')}: {', '.join(failed)}._")
    if len({s["market"] for s in ok}) > 1:
        notes.append("_" + _("BIST and US multiples are not directly comparable (inflation, rates, currency); "
                             "compare each stock with its own sector median.") + "_")
    return f"## {title or _('Comparison')}\n\n" + "\n".join(L) + "\n\n" + "\n".join(notes) + "\n"


METRIC_LABELS = {"Price": "Price", "Market cap": "Market cap", "P/E": "P/E", "P/B": "P/B",
                 "EV/EBITDA": "EV/EBITDA", "ROE %": "ROE %_m", "Net margin %": "Net margin %",
                 "RSI(14)": "RSI(14)", "Rule score": "Rule score"}


def changes_block(ch, lang=None):
    with i18n.use(lang or i18n.lang()):
        return _changes_block(ch)


def _changes_block(ch):
    if not ch:
        return []
    if ch.get("status", "").startswith("no earlier"):
        return [f"_{_('Changes: no earlier record saved yet')} ({_(ch.get('hint'))})._\n"]
    status = f" ({_(ch['status'])})" if ch.get("status") != "ok" else ""
    L = [f"**{_('Changes since')} {ch.get('since')}**{status}\n"]
    if ch.get("metrics"):
        L += [_row(_("Metric"), _("Before"), _("Now"), _("Change")), _row("---", "---", "---", "---")]
        for m in ch["metrics"]:
            label = _(METRIC_LABELS.get(m["metric"], m["metric"]))
            pct = f(m["change_pct"], "%") if m.get("change_pct") is not None else ""
            if m["metric"] == "Market cap":
                L.append(_row(label, big(m["before"]), big(m["now"]), pct))
            else:
                chg = f(m["change"]) + (f" ({pct})" if pct else "")
                L.append(_row(label, f(m["before"]), f(m["now"]), chg))
        L.append("")
    for k, label in (("score_rules_added", "Score rules now met"), ("score_rules_removed", "Score rules no longer met")):
        if ch.get(k):
            L.append(f"- {_(label)}: " + "; ".join(i18n.rule(r) for r in ch[k]))
    for k, label in (("new_fiscal_year", "New annual statements"), ("new_quarter", "New quarter"),
                     ("new_dividend", "New cash dividend")):
        if ch.get(k):
            L.append(f"- {_(label)}: {ch[k]['before'] or _('none')} → {ch[k]['now']}")
    for x in (ch.get("new_disclosures") or [])[:5]:
        L.append(f"- {_('New filing')} {x['date']}: [{x['title']}]({x['url']})")
    L.append("")
    return L


def markdown(snaps, lang="en", sort=None, cards=True, title=None):
    with i18n.use(lang):
        parts = [_compare(snaps, sort, title)] + ([_card(s) for s in snaps] if cards else [])
        if not cards:
            dis = next((s["disclaimer"] for s in snaps if s.get("disclaimer")), None)
            if dis:
                parts.append(f"_{dis.get(lang, dis['en'])}_\n")
        return "\n".join(p for p in parts if p)


def to_csv(snaps, sort=None, lang="en"):
    """CSV keeps plain machine-readable numbers (dot decimals) whatever the language."""
    with i18n.use("en"):
        buf = io.StringIO()
        w = csv.writer(buf)
        heads = [c for c, _f, _k in COMPARE_COLS] + ["Company", "Currency", "Fetched at", "Error"]
        if lang == "tr":
            with i18n.use("tr"):
                heads = [_(h) for h in heads[:len(COMPARE_COLS)]] + ["Şirket", "Para birimi", "Veri zamanı", "Hata"]
        w.writerow(heads)
        for s in sort_snaps(snaps, sort):
            w.writerow([fn(s) for _h, fn, _k in COMPARE_COLS] + [s.get("company"), s.get("currency"), s.get("fetched_at"), ""])
        for s in snaps:
            if s.get("error"):
                w.writerow([s.get("input")] + [""] * (len(COMPARE_COLS) - 1) + ["", "", s.get("fetched_at"), s["error"]])
        return buf.getvalue()


def md_to_html(md):
    """Tiny Markdown subset -> HTML (headings, tables, lists, paragraphs, links, italics)."""
    out, in_table, in_list = [], False, False
    for line in md.splitlines():
        if line.startswith("| ") and set(line.replace("|", "").strip()) <= {"-", " "}:
            continue
        if in_list and not line.startswith("- "):
            out.append("</ul>")
            in_list = False
        if line.startswith("| "):
            if not in_table:
                out.append("<div class='tw'><table>")
                in_table = True
                cells = [html.escape(c.strip()) for c in line.strip("|").split("|")]
                out.append("<tr>" + "".join(f"<th>{c}</th>" for c in cells) + "</tr>")
                continue
            cells = [_inline(html.escape(c.strip())) for c in line.strip("|").split("|")]
            out.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
            continue
        if in_table:
            out.append("</table></div>")
            in_table = False
        esc = html.escape(line)
        if line.startswith("## "):
            out.append(f"<h2>{esc[3:]}</h2>")
        elif line.startswith("### "):
            out.append(f"<h3>{esc[4:]}</h3>")
        elif line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{_inline(esc[2:])}</li>")
        elif line.strip():
            out.append(f"<p>{_inline(esc)}</p>")
    if in_table:
        out.append("</table></div>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def _inline(text):
    import re
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w])_(.+?)_(?![\w])", r"<em>\1</em>", text)
    return _links(text)


def summary_html(s):
    sc = s.get("score") or {}
    sm = sc.get("summary")
    if not sm:
        return ""
    e = html.escape
    rows = []
    for c in sm["categories"]:
        name, desc = i18n.sm(c["key"])
        if not c["available"]:
            rows.append(f'<div class="cat na"><div class="cn">{e(name)}<span>{e(desc)}</span></div>'
                        f'<div class="cb"><i style="width:0"></i></div><div class="cv">{e(i18n.sm("na"))}</div></div>')
            continue
        rows.append(f'<div class="cat {c["band"]}" title="{c["points"]:+d} ({c["min"]:+d}…{c["max"]:+d})">'
                    f'<div class="cn">{e(name)}<span>{e(desc)}</span></div>'
                    f'<div class="cb"><i style="width:{max(c["pct"], 3)}%"></i></div>'
                    f'<div class="cv">{e(i18n.sm(c["band"]))}</div></div>')
    return (f'<div class="summary {sm["band"]}"><div class="big"><div class="lbl">{e(i18n.sm("title"))}</div>'
            f'<div class="num">{sc.get("value")}<small>/100</small></div>'
            f'<div class="pill">{e(i18n.sm(sm["band"]))}</div>'
            f'<div class="meter"><i style="width:{sc.get("value") or 0}%"></i></div></div>'
            f'<div class="cats">{"".join(rows)}</div>'
            f'<p class="disc">{e(i18n.sm("disclaimer"))}</p></div>')


def _header_html(s):
    e = html.escape
    chips = [s.get("exchange"), s.get("currency"), _(s.get("sector"))]
    chips = "".join(f"<span>{e(str(c))}</span>" for c in chips if c)
    return (f'<header class="sh"><div><div class="tk">{e(s.get("ticker") or "")}</div>'
            f'<div class="co">{e(s.get("company") or "")}</div></div>'
            f'<div class="meta"><div class="chips">{chips}</div>'
            f'<div class="ts">{e(_("fetched"))} {e(s.get("fetched_at") or "")}</div></div></header>')


def _blocks(fragment):
    """Wrap each '<p><strong>Heading</strong>…' group of the detail HTML in a card for the grid."""
    import re
    parts = re.split(r"(?=<p><strong>)", fragment)
    out = []
    for p in parts:
        if not p.strip():
            continue
        out.append(f'<div class="blk">{p}</div>' if p.startswith("<p><strong>") else p)
    return f'<div class="grid">{"".join(out)}</div>'


REPORT_CSS = """
body{font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;max-width:1180px;margin:0 auto;padding:24px 20px 60px}
h1.rt{font-size:22px;font-weight:600;margin:8px 0 4px}p.rs{color:var(--muted);margin:0 0 20px}
.tw{overflow-x:auto}table{border-collapse:collapse;margin:.4rem 0 .6rem;font-variant-numeric:tabular-nums;width:100%}
td,th{border-bottom:1px solid var(--grid);padding:5px 10px;text-align:right;white-space:nowrap}
td:first-child,th:first-child{text-align:left;white-space:normal}th{font-weight:600;color:var(--muted);font-size:13px}
section.stock,.cmp{background:var(--card);border:1px solid var(--grid);border-radius:16px;padding:20px 22px;margin:22px 0}
.cmp h2{margin-top:0}
.sh{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap;margin-bottom:14px}
.tk{font-size:30px;font-weight:700;letter-spacing:.5px;line-height:1.1}.co{color:var(--muted)}
.chips{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
.chips span{border:1px solid var(--grid);border-radius:999px;padding:2px 10px;font-size:12px;color:var(--muted)}
.ts{color:var(--muted);font-size:12px;text-align:right;margin-top:4px}
.summary{display:grid;grid-template-columns:230px 1fr;gap:18px 26px;border-radius:14px;padding:18px 20px;margin:6px 0 16px;background:var(--bg2);border:1px solid var(--grid)}
@media (max-width:720px){.summary{grid-template-columns:1fr}}
.summary .lbl{font-size:13px;color:var(--muted);font-weight:600}
.summary .num{font-size:46px;font-weight:700;line-height:1.1;font-variant-numeric:tabular-nums}.summary .num small{font-size:18px;color:var(--muted);font-weight:500}
.pill{display:inline-block;border-radius:999px;padding:2px 12px;font-weight:600;font-size:13px;margin:4px 0 10px}
.meter,.cb{height:8px;background:var(--grid);border-radius:999px;overflow:hidden}.meter i,.cb i{display:block;height:100%;border-radius:999px}
.cats{display:flex;flex-direction:column;gap:10px;justify-content:center}
.cat{display:grid;grid-template-columns:minmax(150px,1.2fr) 2fr 90px;gap:12px;align-items:center}
.cn{font-weight:600}.cn span{display:block;font-weight:400;font-size:12px;color:var(--muted)}
.cv{font-size:13px;font-weight:600;text-align:right}
@media (max-width:560px){.cat{grid-template-columns:1fr 80px;row-gap:4px}.cn{grid-column:1/-1}}
th{white-space:normal}
.summary .disc{grid-column:1/-1;margin:0;font-size:12px;color:var(--muted)}
.strong .pill,.cat.strong .cv{color:var(--good)}.strong .pill{background:var(--good-bg)}.strong .meter i,.cat.strong .cb i{background:var(--good)}
.moderate .pill,.cat.moderate .cv{color:var(--mid)}.moderate .pill{background:var(--mid-bg)}.moderate .meter i,.cat.moderate .cb i{background:var(--mid)}
.weak .pill,.very_weak .pill,.cat.weak .cv{color:var(--low)}.weak .pill,.very_weak .pill{background:var(--low-bg)}
.weak .meter i,.very_weak .meter i,.cat.weak .cb i{background:var(--low)}.cat.na .cv{color:var(--muted);font-weight:400}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(460px,1fr));gap:14px;margin-top:6px}
@media (max-width:560px){.grid{grid-template-columns:1fr}}
.blk{border:1px solid var(--grid);border-radius:12px;padding:12px 14px;min-width:0}.blk>p:first-child{margin-top:0}
ul{padding-left:1.1rem;margin:.3rem 0}em{color:var(--muted)}
"""
REPORT_VARS = """
:root{--card:#fff;--bg2:#f7f7f5;--good:#0f7a3d;--good-bg:#e3f4ea;--mid:#8a5a00;--mid-bg:#fbf0d9;--low:#b42318;--low-bg:#fdeceb}
@media (prefers-color-scheme:dark){:root{--card:#202020;--bg2:#262626;--good:#5fd08e;--good-bg:#173a26;--mid:#f0b64d;--mid-bg:#3b2d12;--low:#f2867c;--low-bg:#3d1b18}}
body{background:var(--bg2)}
"""


def to_html(snaps, lang="en", sort=None, cards=True, title=None):
    """Standalone HTML report: comparison table, then per stock its charts and data tables."""
    with i18n.use(lang):
        return _to_html(snaps, lang, sort, cards, title)


def _to_html(snaps, lang, sort, cards, table_title):
    from . import charts
    parts = []
    cmp = _compare(snaps, sort, table_title)
    if cmp:
        parts.append('<div class="cmp">' + md_to_html(cmp) + "</div>")
    if cards:
        for s in snaps:
            md = _card(s, with_summary=False)
            marker = f"**{_('Price & valuation')}**"
            if marker in md and not s.get("error"):
                head, rest = md.split(marker, 1)
                changes = "\n".join(head.split("\n")[2:])  # drop the title and sector lines
                parts.append('<section class="stock">' + _header_html(s) + md_to_html(changes)
                             + summary_html(s) + charts.for_snapshot(s)
                             + _blocks(md_to_html(marker + rest)) + "</section>")
            else:
                parts.append('<section class="stock">' + md_to_html(md) + "</section>")
    else:
        dis = next((s["disclaimer"] for s in snaps if s.get("disclaimer")), None)
        if dis:
            parts.append(f"<p><em>{html.escape(dis.get(lang, dis['en']))}</em></p>")
    title = _("Stock snapshot") + ": " + ", ".join(s.get("ticker") or s.get("input") for s in snaps[:6]) + ("…" if len(snaps) > 6 else "")
    return ("<!DOCTYPE html><html lang='" + lang + "'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)}</title><style>" + charts.STYLE + REPORT_VARS + REPORT_CSS +
            "</style></head><body>"
            f'<h1 class="rt">{html.escape(title)}</h1><p class="rs">{html.escape(_disclaimer(snaps))}</p>'
            + "\n".join(parts) + "</body></html>")


def _disclaimer(snaps):
    return _("Educational, rule-based summary of public data. Not investment advice; no buy, sell or hold recommendation.")


def _links(text):
    import re
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"<a href='\2'>\1</a>", text)
    return re.sub(r"(?<![\('>])(https?://[^\s<]+)", r"<a href='\1'>\1</a>", text)
