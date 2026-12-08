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


COMPARE_COLS = [("Ticker", lambda s: s.get("ticker")), ("Exch.", lambda s: s.get("exchange")),
                ("Price", lambda s: f((s.get("quote") or {}).get("close"))),
                ("P/E", lambda s: f((s.get("quote") or {}).get("pe"))),
                ("Sector P/E", lambda s: f((s.get("sector_stats") or {}).get("median_pe"))),
                ("P/B", lambda s: f((s.get("quote") or {}).get("pb"))),
                ("ROE %", lambda s: f((s.get("quote") or {}).get("roe_pct"))),
                ("Net margin %", lambda s: f((s.get("quote") or {}).get("net_margin_pct"))),
                ("D/E", lambda s: f((s.get("derived") or {}).get("debt_to_equity"))),
                ("1y return %", lambda s: f((s.get("price_history") or {}).get("return_pct"))),
                ("Score", lambda s: (s.get("score") or {}).get("value")),
                ("Risk", lambda s: (s.get("score") or {}).get("risk_level"))]


def compare(snaps):
    ok = [s for s in snaps if not s.get("error")]
    if len(ok) < 2:
        return ""
    L = [_row(*[c for c, _ in COMPARE_COLS]), _row(*["---"] * len(COMPARE_COLS))]
    for s in ok:
        L.append(_row(*[fn(s) for _, fn in COMPARE_COLS]))
    note = ""
    if len({s["market"] for s in ok}) > 1:
        note = ("\n_BIST and US multiples are not directly comparable (inflation, rates, currency); "
                "compare each stock with its own sector median._\n")
    return "## Comparison\n\n" + "\n".join(L) + "\n" + note


def markdown(snaps, lang="en"):
    parts = [compare(snaps)] + [card(s, lang) for s in snaps]
    return "\n".join(p for p in parts if p)


def to_csv(snaps):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([c for c, _ in COMPARE_COLS] + ["Company", "Currency", "Fetched at", "Error"])
    for s in snaps:
        if s.get("error"):
            w.writerow([s.get("input")] + [""] * (len(COMPARE_COLS) - 1) + ["", "", s.get("fetched_at"), s["error"]])
        else:
            w.writerow([fn(s) for _, fn in COMPARE_COLS] + [s.get("company"), s.get("currency"), s.get("fetched_at"), ""])
    return buf.getvalue()


def to_html(snaps, lang="en"):
    """Self-contained HTML page: the Markdown cards rendered with a tiny converter."""
    md = markdown(snaps, lang)
    out, in_table = [], False
    for line in md.splitlines():
        if line.startswith("| ") and set(line.replace("|", "").strip()) <= {"-", " "}:
            continue
        if line.startswith("| "):
            if not in_table:
                out.append("<table>")
                in_table = True
            cells = [html.escape(c.strip()) for c in line.strip("|").split("|")]
            out.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
            continue
        if in_table:
            out.append("</table>")
            in_table = False
        esc = html.escape(line)
        if line.startswith("## "):
            out.append(f"<h2>{esc[3:]}</h2>")
        elif line.startswith("### "):
            out.append(f"<h3>{esc[4:]}</h3>")
        elif line.startswith("- "):
            out.append(f"<li>{_links(esc[2:])}</li>")
        elif line.strip():
            out.append(f"<p>{_links(esc)}</p>")
    if in_table:
        out.append("</table>")
    body = "\n".join(out).replace("**", "")
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>Stock snapshot</title>"
            "<style>body{font:15px/1.5 system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;color:#1a1a1a}"
            "table{border-collapse:collapse;margin:.5rem 0 1rem}td{border:1px solid #ddd;padding:4px 8px}"
            "tr:first-child td{font-weight:600;background:#f5f5f5}h2{margin-top:2.5rem;border-top:1px solid #ddd;padding-top:1rem}"
            "li{list-style:none}</style></head><body>" + body + "</body></html>")


def _links(text):
    import re
    return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"<a href='\2'>\1</a>",
                  re.sub(r"(?<![\('])(https?://[^\s<]+)", r"<a href='\1'>\1</a>", text))
