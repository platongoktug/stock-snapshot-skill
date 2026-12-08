"""SEC EDGAR (official, free, no key): audited annual figures from XBRL company facts,
dividends per share and the latest filings for US-listed companies.

The SEC asks automated clients to identify themselves in the User-Agent with a contact
email and to stay under 10 requests/second. Set SEC_USER_AGENT="Your Name you@mail.com";
a generic identifier is used otherwise.
"""
import os
from datetime import date

from .. import http
from ..util import num

NAME = "SEC EDGAR"
ANNUAL_FORMS = ("10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A")


def _headers():
    ua = os.environ.get("SEC_USER_AGENT", "").strip() or "stock-snapshot-skill research contact@example.com"
    return {"User-Agent": ua, "Accept": "application/json"}


# metric -> list of (taxonomy, concept, unit). First concept with data wins.
CONCEPTS = {
    "revenue": [("us-gaap", "Revenues", "USD"),
                ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax", "USD"),
                ("us-gaap", "SalesRevenueNet", "USD"),
                ("us-gaap", "RevenueFromContractWithCustomerIncludingAssessedTax", "USD"),
                ("ifrs-full", "Revenue", "USD")],
    "net_income": [("us-gaap", "NetIncomeLoss", "USD"), ("us-gaap", "ProfitLoss", "USD"),
                   ("ifrs-full", "ProfitLossAttributableToOwnersOfParent", "USD"),
                   ("ifrs-full", "ProfitLoss", "USD")],
    "total_assets": [("us-gaap", "Assets", "USD"), ("ifrs-full", "Assets", "USD")],
    "total_liabilities": [("us-gaap", "Liabilities", "USD"), ("ifrs-full", "Liabilities", "USD")],
    "total_equity": [("us-gaap", "StockholdersEquity", "USD"),
                     ("us-gaap", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "USD"),
                     ("ifrs-full", "EquityAttributableToOwnersOfParent", "USD"),
                     ("ifrs-full", "Equity", "USD")],
    "cash": [("us-gaap", "CashAndCashEquivalentsAtCarryingValue", "USD"),
             ("us-gaap", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "USD"),
             ("ifrs-full", "CashAndCashEquivalents", "USD")],
    "current_assets": [("us-gaap", "AssetsCurrent", "USD"), ("ifrs-full", "CurrentAssets", "USD")],
    "current_liabilities": [("us-gaap", "LiabilitiesCurrent", "USD"),
                            ("ifrs-full", "CurrentLiabilities", "USD")],
    "operating_cf": [("us-gaap", "NetCashProvidedByUsedInOperatingActivities", "USD"),
                     ("ifrs-full", "CashFlowsFromUsedInOperatingActivities", "USD")],
    "capex": [("us-gaap", "PaymentsToAcquirePropertyPlantAndEquipment", "USD"),
              ("ifrs-full", "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", "USD")],
    "dividends_per_share": [("us-gaap", "CommonStockDividendsPerShareDeclared", "USD/shares"),
                            ("us-gaap", "CommonStockDividendsPerShareCashPaid", "USD/shares")],
}
# Debt is assembled per fiscal year (approximate; companies tag debt differently):
# LongTermDebt already includes the current portion; LongTermDebtNoncurrent does not.
DEBT_TOTAL_LT = "LongTermDebt"
DEBT_NONCURRENT = ["LongTermDebtNoncurrent"]
DEBT_CURRENT_PORTION = ["LongTermDebtCurrent", "DebtCurrent"]
DEBT_SHORT_TERM = ["ShortTermBorrowings", "CommercialPaper"]


def cik_for(sym):
    data = http.get_json("https://www.sec.gov/files/company_tickers.json",
                         headers=_headers(), ttl=http.TTL_STATIC)
    want = sym.upper().replace(".", "-")
    for row in (data.values() if isinstance(data, dict) else data):
        if str(row.get("ticker", "")).upper() == want:
            return int(row["cik_str"]), row.get("title")
    return None, None


def _days(a, b):
    try:
        return (date.fromisoformat(b) - date.fromisoformat(a)).days
    except (TypeError, ValueError):
        return None


def annual_series(facts, taxonomy, concept, unit):
    """Return {fiscal_year_end: value} from annual filings (latest filing wins)."""
    units = (((facts.get("facts") or {}).get(taxonomy) or {}).get(concept) or {}).get("units") or {}
    best = {}
    for e in units.get(unit, []):
        if e.get("form") not in ANNUAL_FORMS or e.get("fp") not in ("FY", None):
            continue
        if e.get("start"):  # duration fact: keep full-year periods only
            d = _days(e["start"], e.get("end"))
            if d is None or not 330 <= d <= 400:
                continue
        end, val = e.get("end"), num(e.get("val"))
        if not end or val is None:
            continue
        if end not in best or (e.get("filed") or "") > best[end][1]:
            best[end] = (val, e.get("filed") or "")
    return {k: v[0] for k, v in best.items()}


QUARTER_FORMS = ("10-Q", "10-Q/A") + ANNUAL_FORMS


def _facts(facts, taxonomy, concept, unit):
    units = (((facts.get("facts") or {}).get(taxonomy) or {}).get(concept) or {}).get("units") or {}
    return units.get(unit, [])


def quarterly_flow(facts, taxonomy, concept, unit):
    """{quarter_end: value} for a flow item.

    Uses 3-month facts where filed; otherwise derives quarters from year-to-date facts
    that share a fiscal-year start (cash-flow items are only reported year-to-date):
    Q2 = 6M - 3M, Q3 = 9M - 6M, Q4 = FY - 9M."""
    direct, by_start = {}, {}
    for e in _facts(facts, taxonomy, concept, unit):
        if e.get("form") not in QUARTER_FORMS or not e.get("start"):
            continue
        d, val = _days(e["start"], e.get("end")), num(e.get("val"))
        if d is None or val is None or not 80 <= d <= 400:
            continue
        filed = e.get("filed") or ""
        if 80 <= d <= 100 and (e["end"] not in direct or filed > direct[e["end"]][1]):
            direct[e["end"]] = (val, filed)
        grp = by_start.setdefault(e["start"], {})
        if e["end"] not in grp or filed > grp[e["end"]][1]:
            grp[e["end"]] = (val, filed)
    out = {}
    for start, grp in by_start.items():
        prev_end, prev_val = None, None
        for end in sorted(grp):
            val = grp[end][0]
            if prev_end is None:
                if 80 <= (_days(start, end) or 0) <= 100:
                    out.setdefault(end, val)
            elif 80 <= (_days(prev_end, end) or 0) <= 100:
                out.setdefault(end, val - prev_val)
            prev_end, prev_val = end, val
    out.update({end: v[0] for end, v in direct.items()})  # reported 3-month figures win
    # Q4 when only 3-month quarters and the full year are filed: FY minus the three quarters.
    for start, grp in by_start.items():
        for end, (val, _) in grp.items():
            if end in out or not 330 <= (_days(start, end) or 0) <= 400:
                continue
            inside = [v for qe, v in out.items() if start < qe < end]
            if len(inside) == 3:
                out[end] = val - sum(inside)
    return out


def quarterly_instant(facts, taxonomy, concept, unit):
    best = {}
    for e in _facts(facts, taxonomy, concept, unit):
        if e.get("form") not in QUARTER_FORMS or e.get("start"):
            continue
        val, filed = num(e.get("val")), e.get("filed") or ""
        if val is not None and e.get("end") and (e["end"] not in best or filed > best[e["end"]][1]):
            best[e["end"]] = (val, filed)
    return {k: v[0] for k, v in best.items()}


def extract_quarters(facts, quarters=8):
    from .. import quarterly
    series = {}
    for key in quarterly.FLOW_KEYS + quarterly.BALANCE_KEYS:
        if key == "financial_debt":
            continue
        merged = {}
        fn = quarterly_flow if key in quarterly.FLOW_KEYS else quarterly_instant
        for tax, concept, unit in CONCEPTS.get(key, []):
            for end, val in fn(facts, tax, concept, unit).items():
                merged.setdefault(end, val)
        if merged:
            series[key] = merged
    anchor = series.get("revenue") or series.get("net_income") or {}
    ends = sorted(anchor, reverse=True)[:quarters]
    if not ends:
        return None
    rows = [{k: s.get(e) for k, s in series.items()} for e in ends]
    return quarterly.build(
        list(ends), rows, NAME, period_end_dates=ends,
        note="Fiscal quarters; Q4 is derived as full year minus the first three quarters.")


def merged_series(facts, cands):
    """Merge several candidate concepts into one {end: value} series.

    Companies switch concepts over time (e.g. Revenues -> RevenueFromContractWith...),
    so for each fiscal year end the first candidate that reports it wins.
    Returns (series, concepts_used)."""
    out, used = {}, []
    for tax, concept, unit in cands:
        s = annual_series(facts, tax, concept, unit)
        added = False
        for end, val in s.items():
            if end not in out:
                out[end] = val
                added = True
        if added:
            used.append(f"{tax}:{concept}")
    return out, used


def _debt(facts, ends):
    names = [DEBT_TOTAL_LT] + DEBT_NONCURRENT + DEBT_CURRENT_PORTION + DEBT_SHORT_TERM
    cache = {n: annual_series(facts, "us-gaap", n, "USD") for n in names}
    gaap = cache.__getitem__
    first = lambda names, e: next((v for v in (gaap(n).get(e) for n in names) if v is not None), None)
    lt_total = gaap(DEBT_TOTAL_LT)
    vals, used = [], set()
    for e in ends:
        parts = []
        if lt_total.get(e) is not None:
            parts.append(lt_total[e]); used.add(DEBT_TOTAL_LT)
        else:
            for names in (DEBT_NONCURRENT, DEBT_CURRENT_PORTION):
                v = first(names, e)
                if v is not None:
                    parts.append(v); used.update(n for n in names if gaap(n).get(e) is not None)
        for n in DEBT_SHORT_TERM:
            v = gaap(n).get(e)
            if v is not None:
                parts.append(v); used.add(n)
        vals.append(sum(parts) if parts else None)
    return vals, sorted(used)


def extract(facts, years=4):
    series, labels = {}, {}
    for key, cands in CONCEPTS.items():
        s, used = merged_series(facts, cands)
        if s:
            series[key], labels[key] = s, " / ".join(used)
    # Fiscal year ends from flow items (revenue / net income), newest first.
    anchor = series.get("revenue") or series.get("net_income") or series.get("total_assets") or {}
    ends = sorted(anchor, reverse=True)[:years]
    if not ends:
        return None
    items = {key: [s.get(e) for e in ends] for key, s in series.items()}
    debt, used = _debt(facts, ends)
    if any(v is not None for v in debt):
        items["financial_debt"] = debt
        labels["financial_debt"] = " + ".join(f"us-gaap:{c}" for c in used) + " (approximate)"
    return ends, items, labels


def fetch(sym, years=4, with_quarters=True):
    cik, title = cik_for(sym)
    if not cik:
        raise http.FetchError(f"SEC: ticker {sym} not found in EDGAR")
    facts = http.get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json",
                          headers=_headers(), ttl=http.TTL_FILINGS)
    ext = extract(facts, years)
    fin = None
    if ext:
        ends, items, labels = ext
        dps = items.pop("dividends_per_share", None)
        fin = {
            "source": NAME, "basis": "annual (10-K / 20-F / 40-F, audited)", "currency": "USD",
            "unit": "USD", "periods": [e[:4] for e in ends],
            "period_end_dates": ends, "items": items, "matched_labels": labels,
            "dividends_per_share": dps,
            "url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=10-K",
        }
    quarters = None
    if with_quarters:
        try:
            quarters = extract_quarters(facts)
        except (KeyError, TypeError, ValueError):
            quarters = None
    filings = None
    try:
        sub = http.get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json",
                            headers=_headers(), ttl=http.TTL_DAILY)
        rec = (sub.get("filings") or {}).get("recent") or {}
        out = []
        for i, form in enumerate(rec.get("form", [])[:60]):
            if form not in ("10-K", "10-Q", "8-K", "20-F", "6-K", "40-F", "DEF 14A"):
                continue
            acc = rec["accessionNumber"][i].replace("-", "")
            doc = rec.get("primaryDocument", [""] * (i + 1))[i]
            out.append({"date": rec["filingDate"][i], "form": form,
                        "title": rec.get("primaryDocDescription", [""] * (i + 1))[i] or form,
                        "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}"})
            if len(out) >= 8:
                break
        filings = {"source": NAME, "recent": out, "upcoming": [],
                   "url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}"}
    except http.FetchError:
        pass
    return {"cik": cik, "title": title, "financials": fin, "filings": filings, "quarterly": quarters}
