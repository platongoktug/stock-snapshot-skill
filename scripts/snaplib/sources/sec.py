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
# Debt is assembled from parts (approximate; companies tag debt differently).
DEBT_PARTS = {
    "long_term": ["LongTermDebt", "LongTermDebtNoncurrent"],
    "current": ["LongTermDebtCurrent", "DebtCurrent"],
    "short_term": ["ShortTermBorrowings", "CommercialPaper"],
}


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


def extract(facts, years=4):
    series, labels = {}, {}
    for key, cands in CONCEPTS.items():
        for tax, concept, unit in cands:
            s = annual_series(facts, tax, concept, unit)
            if s:
                series[key], labels[key] = s, f"{tax}:{concept}"
                break
    debt = {}
    for part, concepts in DEBT_PARTS.items():
        for c in concepts:
            s = annual_series(facts, "us-gaap", c, "USD")
            if s:
                debt[part] = (c, s)
                break
    # Fiscal year ends from flow items (revenue / net income), newest first.
    anchor = series.get("revenue") or series.get("net_income") or series.get("total_assets") or {}
    ends = sorted(anchor, reverse=True)[:years]
    if not ends:
        return None
    items = {}
    for key, s in series.items():
        items[key] = [s.get(e) for e in ends]
    if debt:
        vals = []
        for e in ends:
            parts = [s.get(e) for _, s in debt.values()]
            vals.append(sum(p for p in parts if p is not None) if any(p is not None for p in parts) else None)
        items["financial_debt"] = vals
        labels["financial_debt"] = " + ".join(f"us-gaap:{c}" for c, _ in debt.values()) + " (approximate)"
    return ends, items, labels


def fetch(sym, years=4):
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
    return {"cik": cik, "title": title, "financials": fin, "filings": filings}
