"""Renders snapshots as Markdown cards, a comparison table, CSV or a standalone HTML page.
The renderer only prints fetched/computed values; it never adds opinions."""
import csv
import html
import io

LABELS = {
    "revenue": "Revenue", "net_income": "Net income", "total_assets": "Total assets",
    "total_liabilities": "Total liabilities", "total_equity": "Equity",
    "financial_debt": "Financial debt", "cash": "Cash", "current_assets": "Current assets",
    "current_liabilities": "Current liabilities", "operating_cf": "Operating cash flow",
    "capex": "Capital expenditure",
}


def big(v):
    if v is None:
        return "n/a"
    a = abs(v)
    for div, suf in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if a >= div:
            return f"{v / div:,.2f} {suf}"
    return f"{v:,.2f}"


def f(v, suffix="", nd=2):
    if v is None:
        return "n/a"
    if isinstance(v, (int, float)):
        return f"{v:,.{nd}f}{suffix}"
    return str(v)


def _row(*cells):
    return "| " + " | ".join(str(c) for c in cells) + " |"


def card(s, lang="en"):
    if s.get("error"):
        return f"### {s.get('input')}\n\n{s['error']}\n"
    q, sec, h = s.get("quote") or {}, s.get("sector_stats") or {}, s.get("price_history") or {}
    d, fin, sc = s.get("derived") or {}, s.get("financials") or {}, s.get("score") or {}
    cur = s.get("currency", "")
    L = []
    L.append(f"## {s['ticker']} · {s.get('company') or ''} ({s.get('exchange')}, {cur})")
    L.append(f"Sector: {s.get('sector') or 'n/a'} · fetched {s['fetched_at']}\n")
    L.extend(changes_block(s.get("changes")))

    L.append("**Price & valuation**\n")
    L.append(_row("Metric", "Value", "Sector median"))
    L.append(_row("---", "---", "---"))
    L.append(_row("Price", f(q.get("close") or h.get("last_close")), ""))
    L.append(_row("Market cap", big(q.get("market_cap")), ""))
    L.append(_row("P/E", f(q.get("pe")), f(sec.get("median_pe"))))
    L.append(_row("P/B", f(q.get("pb")), f(sec.get("median_pb"))))
    L.append(_row("EV/EBITDA", f(q.get("ev_ebitda")), ""))
    L.append(_row("ROE", f(q.get("roe_pct"), "%"), f(sec.get("median_roe_pct"), "%")))
    L.append(_row("Net margin", f(q.get("net_margin_pct"), "%"), f(sec.get("median_net_margin_pct"), "%")))
    L.append(f"\nSector peers: {sec.get('peer_count', 'n/a')} ({sec.get('scope', '')})\n")

    if h:
        L.append(f"**Price behaviour ({h.get('start')} → {h.get('end')})**\n")
        L.append(_row("1-year return", "52-week range", "Below high", "Volatility (ann.)", "Max drawdown"))
        L.append(_row("---", "---", "---", "---", "---"))
        L.append(_row(f(h.get("return_pct"), "%"), f"{f(h.get('low'))} – {f(h.get('high'))}",
                      f(h.get("pct_below_high"), "%"), f(h.get("volatility_annualized_pct"), "%"),
                      f(h.get("max_drawdown_pct"), "%")))
        L.append("")
        L.append(f"RSI(14) {f(q.get('rsi14'))} · SMA50 {f(q.get('sma50'))} · SMA200 {f(q.get('sma200'))}\n")

    if fin:
        periods = fin.get("periods") or []
        L.append(f"**Financial statements ({fin.get('basis')}, {fin.get('unit')})**\n")
        L.append(_row("Item", *periods))
        L.append(_row("---", *["---"] * len(periods)))
        for k, label in LABELS.items():
            vals = (fin.get("items") or {}).get(k)
            if vals:
                L.append(_row(label, *[big(v) for v in vals]))
        L.append("")
    if d:
        L.append("**Derived from statements**\n")
        pairs = [("Revenue growth (YoY)", f(d.get("revenue_growth_yoy_pct"), "%")),
                 ("Net income growth (YoY)", f(d.get("net_income_growth_yoy_pct"), "%")),
                 ("Revenue CAGR", f(d.get("revenue_cagr_pct"), "%") + (f" ({d['revenue_cagr_years']}y)" if d.get("revenue_cagr_years") else "")),
                 ("Real revenue growth (CPI-adj.)", f(d.get("real_revenue_growth_pct"), "%")),
                 ("Debt / equity", f(d.get("debt_to_equity"))),
                 ("Net debt", big(d.get("net_debt"))),
                 ("Current ratio", f(d.get("current_ratio"))),
                 ("Liabilities / assets", f(d.get("liabilities_to_assets"))),
                 ("Free cash flow", big(d.get("free_cash_flow"))),
                 ("FCF margin", f(d.get("fcf_margin_pct"), "%")),
                 ("Dividend per share", f(d.get("dividend_per_share"))),
                 ("Dividend yield", f(d.get("dividend_yield_pct"), "%")),
                 ("Last cash dividend", d.get("last_dividend_date") or "n/a")]
        L.append(_row("Metric", "Value"))
        L.append(_row("---", "---"))
        for k, v in pairs:
            if not v.startswith("n/a"):
                L.append(_row(k, v))
        if d.get("bank_note"):
            L.append(f"\n_{d['bank_note']}_")
        if fin.get("inflation_accounting_note"):
            L.append(f"\n_{fin['inflation_accounting_note']}_")
        L.append("")

    L.extend(quarter_block(s.get("quarterly"), fin.get("unit") if fin else s.get("currency")))

    disc = s.get("disclosures") or {}
    if disc.get("recent") or disc.get("upcoming"):
        L.append(f"**Recent filings / disclosures ({disc.get('source')})**\n")
        for x in (disc.get("recent") or [])[:5]:
            form = f"{x['form']} · " if x.get("form") else ""
            L.append(f"- {x['date']} · {form}[{x['title']}]({x['url']})")
        for x in (disc.get("upcoming") or [])[:3]:
            L.append(f"- Expected: {x.get('subject')} {x.get('period') or ''} {x.get('year') or ''} "
                     f"({x.get('window_start')} – {x.get('window_end')})")
        L.append("")

    m = s.get("macro")
    if m:
        bits = []
        if m.get("latest_cpi_yoy_pct") is not None:
            bits.append(f"CPI inflation {f(m['latest_cpi_yoy_pct'], '%')} ({m.get('latest_cpi_month')})")
        if m.get("usdtry"):
            bits.append(f"USD/TRY {f(m['usdtry'], nd=4)}")
        if m.get("fed_funds_rate_pct") is not None:
            bits.append(f"Fed funds {f(m['fed_funds_rate_pct'], '%')}")
        if bits:
            L.append(f"**Macro context ({m.get('source')})**: " + " · ".join(bits) + "\n")

    L.append(f"**Rule-based score: {sc.get('value')}/100 · risk level {sc.get('risk_level')}** "
             f"(starts at {sc.get('start')})\n")
    for c in sc.get("contributions", []):
        L.append(f"- {c['points']:+d} {c['rule']}")
    L.append("")
    if s.get("technical_notes"):
        L.append("Technical notes: " + "; ".join(s["technical_notes"]) + "\n")

    L.append("**Sources**\n")
    for st in s.get("sources_status", []):
        mark = "✓" if st["ok"] else "✗"
        L.append(f"- {mark} {st['source']}: {st['detail']}")
    links = [x.get("url") for x in (q, h, fin, disc, s.get("dividends") or {}, m or {}) if x and x.get("url")]
    for u in dict.fromkeys(links):
        L.append(f"- {u}")
    L.append("")
    L.append(f"_{s['disclaimer'].get(lang, s['disclaimer']['en'])}_\n")
    return "\n".join(L)


def quarter_block(qt, unit):
    if not qt or not qt.get("periods"):
        return []
    periods = qt["periods"][:8]
    n = len(periods)
    it, yoy = qt.get("items") or {}, qt.get("yoy_pct") or {}
    L = [f"**Quarterly ({qt.get('source')}, {unit or ''})**\n", _row("Quarter", *periods),
         _row("---", *["---"] * n)]
    if it.get("revenue"):
        L.append(_row("Revenue", *[big(v) for v in it["revenue"][:n]]))
    if yoy.get("revenue"):
        L.append(_row("Revenue YoY", *[f(v, "%") for v in yoy["revenue"][:n]]))
    if it.get("net_income"):
        L.append(_row("Net income", *[big(v) for v in it["net_income"][:n]]))
    if yoy.get("net_income"):
        L.append(_row("Net income YoY", *[f(v, "%") for v in yoy["net_income"][:n]]))
    if qt.get("net_margin_pct"):
        L.append(_row("Net margin", *[f(v, "%") for v in qt["net_margin_pct"][:n]]))
    t = qt.get("ttm") or {}
    bits = []
    for k, label in (("revenue", "revenue"), ("net_income", "net income")):
        if t.get(k) is not None:
            g = f" ({f(t[k + '_growth_pct'], '%')} vs prior TTM)" if t.get(k + "_growth_pct") is not None else ""
            bits.append(f"TTM {label} {big(t[k])}{g}")
    if bits:
        L.append("\n" + " · ".join(bits))
    if qt.get("note"):
        L.append(f"\n_{qt['note']}_")
    L.append("")
    return L


def _q(s, k):
    return (s.get("quote") or {}).get(k)


# (header, cell formatter, sort value)
COMPARE_COLS = [
    ("Ticker", lambda s: s.get("ticker"), lambda s: s.get("ticker") or ""),
    ("Exch.", lambda s: s.get("exchange"), None),
    ("Sector", lambda s: (s.get("sector") or "")[:22], None),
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
    key = next(k for h, _, k in COMPARE_COLS if h == header)
    if desc is None:
        desc = sort in ("mcap", "roe", "margin", "return", "score")
    have = [s for s in ok if key(s) is not None]
    miss = [s for s in ok if key(s) is None]
    return sorted(have, key=key, reverse=desc) + miss


def compare(snaps, sort=None, title="Comparison"):
    ok = sort_snaps(snaps, sort)
    if len(ok) < 2:
        return ""
    cells = [[fn(s) for _, fn, _ in COMPARE_COLS] for s in ok]
    keep = [i for i, (h, _, _) in enumerate(COMPARE_COLS)  # drop columns with no data at all
            if h == "Ticker" or any(row[i] not in (None, "", "n/a") for row in cells)]
    L = [_row(*[COMPARE_COLS[i][0] for i in keep]), _row(*["---"] * len(keep))]
    for row in cells:
        L.append(_row(*[row[i] for i in keep]))
    notes = []
    if all(not s.get("financials") for s in ok):
        notes.append("_Scores use screener data only (no statements fetched), so they include the "
                     "larger prudence penalty and are not comparable with full snapshots._")
    if sort:
        notes.append(f"_Sorted by {SORT_KEYS[sort]}. Sorting is a view of the data, not a ranking of investments._")
    failed = [s.get("input") for s in snaps if s.get("error")]
    if failed:
        notes.append(f"_No data: {', '.join(failed)}._")
    if len({s["market"] for s in ok}) > 1:
        notes.append("_BIST and US multiples are not directly comparable (inflation, rates, currency); "
                     "compare each stock with its own sector median._")
    return f"## {title}\n\n" + "\n".join(L) + "\n\n" + "\n".join(notes) + "\n"


def changes_block(ch):
    if not ch:
        return []
    if ch.get("status", "").startswith("no earlier"):
        return [f"_Changes: no earlier record saved yet ({ch.get('hint')})._\n"]
    L = [f"**Changes since {ch.get('since')}**" + (f" ({ch['status']})" if ch.get("status") != "ok" else "") + "\n"]
    if ch.get("metrics"):
        L += [_row("Metric", "Before", "Now", "Change"), _row("---", "---", "---", "---")]
        for m in ch["metrics"]:
            chg = f(m["change"]) + (f" ({f(m['change_pct'], '%')})" if m.get("change_pct") is not None else "")
            if m["metric"] == "Market cap":
                L.append(_row(m["metric"], big(m["before"]), big(m["now"]),
                              f"{f(m['change_pct'], '%')}" if m.get("change_pct") is not None else ""))
            else:
                L.append(_row(m["metric"], f(m["before"]), f(m["now"]), chg))
        L.append("")
    for k, label in (("score_rules_added", "Score rules now met"), ("score_rules_removed", "Score rules no longer met")):
        if ch.get(k):
            L.append(f"- {label}: " + "; ".join(ch[k]))
    for k, label in (("new_fiscal_year", "New annual statements"), ("new_quarter", "New quarter"),
                     ("new_dividend", "New cash dividend")):
        if ch.get(k):
            L.append(f"- {label}: {ch[k]['before'] or 'none'} → {ch[k]['now']}")
    for x in (ch.get("new_disclosures") or [])[:5]:
        L.append(f"- New filing {x['date']}: [{x['title']}]({x['url']})")
    L.append("")
    return L


def markdown(snaps, lang="en", sort=None, cards=True):
    parts = [compare(snaps, sort)] + ([card(s, lang) for s in snaps] if cards else [])
    if not cards:
        dis = next((s["disclaimer"] for s in snaps if s.get("disclaimer")), None)
        if dis:
            parts.append(f"_{dis.get(lang, dis['en'])}_\n")
    return "\n".join(p for p in parts if p)


def to_csv(snaps, sort=None):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([c for c, _, _ in COMPARE_COLS] + ["Company", "Currency", "Fetched at", "Error"])
    for s in sort_snaps(snaps, sort):
        w.writerow([fn(s) for _, fn, _ in COMPARE_COLS] + [s.get("company"), s.get("currency"), s.get("fetched_at"), ""])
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


def to_html(snaps, lang="en", sort=None, cards=True):
    """Standalone HTML report: comparison table, then per stock its charts and data tables."""
    from . import charts
    parts = []
    cmp = compare(snaps, sort)
    if cmp:
        parts.append(md_to_html(cmp))
    if cards:
        for s in snaps:
            md = card(s, lang)
            marker = "**Price & valuation**"
            if marker in md and not s.get("error"):
                head, rest = md.split(marker, 1)
                parts.append("<section>" + md_to_html(head) + charts.for_snapshot(s) + md_to_html(marker + rest) + "</section>")
            else:
                parts.append("<section>" + md_to_html(md) + "</section>")
    else:
        dis = next((s["disclaimer"] for s in snaps if s.get("disclaimer")), None)
        if dis:
            parts.append(f"<p><em>{html.escape(dis.get(lang, dis['en']))}</em></p>")
    title = "Stock snapshot: " + ", ".join(s.get("ticker") or s.get("input") for s in snaps[:6]) + ("…" if len(snaps) > 6 else "")
    return ("<!DOCTYPE html><html lang='" + lang + "'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)}</title><style>" + charts.STYLE +
            "body{font:15px/1.55 system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem}"
            ".tw{overflow-x:auto}table{border-collapse:collapse;margin:.5rem 0 1rem;font-variant-numeric:tabular-nums}"
            "td,th{border-bottom:1px solid var(--grid);padding:4px 10px;text-align:right;white-space:nowrap}"
            "td:first-child,th:first-child{text-align:left}th{font-weight:600;color:var(--muted)}"
            "section{border-top:1px solid var(--grid);margin-top:2.5rem;padding-top:.5rem}"
            "ul{padding-left:1.1rem}em{color:var(--muted)}"
            "</style></head><body>" + "\n".join(parts) + "</body></html>")


def _links(text):
    import re
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"<a href='\2'>\1</a>", text)
    return re.sub(r"(?<![\('>])(https?://[^\s<]+)", r"<a href='\1'>\1</a>", text)
