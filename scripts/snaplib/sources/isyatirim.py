"""İş Yatırım public website endpoints (unofficial, no key): BIST financial statements
(balance sheet, income statement, cash flow) and cash dividend history.

Statements come from the MaliTablo endpoint. Rows are matched by their Turkish label,
so the label actually matched is reported in the output for transparency.
"""
import json
from datetime import datetime, timezone

from .. import http
from ..util import num, norm_label

NAME = "İş Yatırım"
BASE = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website"
GROUPS = ("XI_29", "UFRS")  # industrial companies, then banks
HEADERS = {"X-Requested-With": "XMLHttpRequest",
           "Referer": "https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/default.aspx",
           "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8"}

# metric -> (itemCode prefixes, candidate labels in order of preference, how to combine)
ROWS = {
    "revenue": (("3",), ["satis gelirleri", "hasilat", "net satislar", "faiz gelirleri"], "first"),
    "net_income": (("3",), ["ana ortaklik paylari", "donem net kar/zarari", "donem net kari veya zarari",
                            "net donem kari/zarari", "donem kari", "surdurulen faaliyetler donem kari"], "first"),
    "total_assets": (("1",), ["toplam varliklar", "aktif toplami"], "first"),
    "total_equity": (("2",), ["ozkaynaklar"], "first"),
    "total_liabilities_and_equity": (("2",), ["toplam kaynaklar", "pasif toplami"], "first"),
    "financial_debt": (("2",), ["finansal borclar"], "sum"),  # short-term + long-term rows
    "cash": (("1",), ["nakit ve nakit benzerleri", "nakit degerler ve merkez bankasi"], "first"),
    "current_assets": (("1",), ["donen varliklar"], "first"),
    "current_liabilities": (("2",), ["kisa vadeli yukumlulukler"], "first"),
    "operating_cf": (("4",), ["isletme faaliyetlerinden kaynaklanan net nakit",
                              "isletme faaliyetlerinden net nakit akislari"], "first"),
    "capex": (("4",), ["sabit sermaye yatirimlari"], "first"),
}


def _periods(today=None, count=4):
    """Last `count` completed fiscal years (statements for year Y are out by ~March Y+1)."""
    today = today or datetime.now()
    last = today.year - 1 if today.month >= 4 else today.year - 2
    return [last - i for i in range(count)]


def _fetch_table(sym, group, years, periods=None):
    """years/periods: up to 4 (year, month) columns; month 12 = full year."""
    params = {"companyCode": sym, "exchange": "TRY", "financialGroup": group}
    for i, y in enumerate(years, 1):
        params[f"year{i}"] = y
        params[f"period{i}"] = periods[i - 1] if periods else 12
    data = http.get_json(f"{BASE}/Common/Data.aspx/MaliTablo", params=params,
                         headers=HEADERS, ttl=http.TTL_FILINGS)
    return data.get("value") or [] if isinstance(data, dict) else []


def extract(items, n_periods):
    """Map raw MaliTablo rows to standard metrics. Returns (values, labels)."""
    rows = [(str(it.get("itemCode") or ""), norm_label(it.get("itemDescTr")), it) for it in items]
    values, labels = {}, {}
    for key, (prefixes, cands, how) in ROWS.items():
        pool = [r for r in rows if r[0].startswith(prefixes)]
        hits = []
        for cand in cands:
            hits = [r for r in pool if r[1] == cand]
            if hits:
                break
        if not hits:
            continue
        if how == "first":
            hits = hits[:1]
        vals = []
        for i in range(1, n_periods + 1):
            parts = [num(h[2].get(f"value{i}")) for h in hits]
            parts = [p for p in parts if p is not None]
            vals.append(sum(parts) if parts else None)
        if any(v is not None for v in vals):
            values[key] = vals
            labels[key] = " + ".join(str(h[2].get("itemDescTr", "")).strip() for h in hits)
    # Derived: total liabilities = total sources - equity
    tle, eq = values.get("total_liabilities_and_equity"), values.get("total_equity")
    if tle and eq:
        values["total_liabilities"] = [a - b if a is not None and b is not None else None
                                       for a, b in zip(tle, eq)]
    values.pop("total_liabilities_and_equity", None)
    # Capex is reported as an outflow (negative); store spend as a positive number.
    if "capex" in values:
        values["capex"] = [abs(v) if v is not None else None for v in values["capex"]]
    return values, labels


def fetch_financials(sym, today=None):
    years = _periods(today)
    last_err = None
    for group in GROUPS:
        try:
            items = _fetch_table(sym, group, years)
        except http.FetchError as e:
            last_err = e
            continue
        values, labels = extract(items, len(years))
        if values.get("total_assets") or values.get("revenue"):
            # Drop trailing years that have no data at all.
            keep = [i for i in range(len(years)) if any(v[i] is not None for v in values.values())]
            if not keep:
                continue
            n = max(keep) + 1
            return {
                "source": NAME, "basis": "annual (consolidated where reported)",
                "group_code": group,
                "statement_group": "bank (UFRS)" if group == "UFRS" else "industrial (XI_29)",
                "currency": "TRY", "unit": "TRY",
                "periods": [str(y) for y in years[:n]],
                "items": {k: v[:n] for k, v in values.items()},
                "matched_labels": labels,
                "inflation_accounting_note": ("Turkish companies report under TMS 29 (inflation "
                                              "accounting) since 2023; nominal TRY growth mostly "
                                              "reflects inflation."),
                "url": f"https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/sirket-karti.aspx?hisse={sym}",
            }
    if last_err:
        raise last_err
    return None


def fetch_dividends(sym, limit=8):
    url = f"{BASE}/StockInfo/CompanyInfoAjax.aspx/GetSermayeArttirimlari"
    payload = {"hisseKodu": sym, "hisseTanimKodu": "", "yil": 0, "zaman": "HEPSI",
               "endeksKodu": "09", "sektorKodu": ""}
    hdrs = dict(HEADERS, Origin="https://www.isyatirim.com.tr",
                Referer=f"https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/sirket-karti.aspx?hisse={sym}")
    data = http.post_json(url, payload, headers=hdrs, ttl=http.TTL_FILINGS)
    raw = data.get("d", "[]") if isinstance(data, dict) else "[]"
    items = json.loads(raw) if isinstance(raw, str) else (raw or [])
    out = []
    for it in items:
        if str(it.get("SHT_KODU", "")) != "04":  # 04 = cash dividend
            continue
        ts = num(it.get("SHHE_TARIH"))
        if not ts:
            continue
        gross = num(it.get("SHHE_NAKIT_TM_ORAN"))
        out.append({
            "date": datetime.fromtimestamp(ts / 1000, timezone.utc).date().isoformat(),
            "gross_rate_pct_of_nominal": gross,
            "gross_per_share_try": round(gross / 100, 4) if gross is not None else None,
            "total_try": num(it.get("SHHE_NAKIT_TM_TUTAR")),
        })
    out.sort(key=lambda x: x["date"], reverse=True)
    return {"source": NAME, "items": out[:limit],
            "note": "Per-share amount = gross rate / 100 (1 TRY nominal share)."}


def _quarter_ends(today, count):
    """Last `count` completed quarter ends as (year, month), newest first."""
    y, m = today.year, (today.month - 1) // 3 * 3
    if m == 0:
        y, m = y - 1, 12
    out = []
    while len(out) < count:
        out.append((y, m))
        m -= 3
        if m == 0:
            y, m = y - 1, 12
    return out  # the newest may not be reported yet; empty quarters are dropped later


def fetch_quarters(sym, group=None, today=None, quarters=8):
    """Single-quarter figures for the last `quarters` quarters (BIST reports are year-to-date).
    Tries the given statement group first, then the other one (industrial vs bank)."""
    order = [group] + [g for g in GROUPS if g != group] if group else list(GROUPS)
    for g in order:
        res = _fetch_quarters(sym, g, today, quarters)
        if res:
            return res
    return None


def _fetch_quarters(sym, group, today, quarters):
    from .. import quarterly
    today = today or datetime.now()
    ends = _quarter_ends(today, quarters + 4)  # extra room: newest may be unreported, Q2-Q4 need the prior YTD
    ytd, labels = {}, {}
    for i in range(0, len(ends), 4):
        chunk = ends[i:i + 4]
        items = _fetch_table(sym, group, [c[0] for c in chunk], [c[1] for c in chunk])
        if not items and i == 0:
            return None  # wrong statement group for this company
        values, lab = extract(items, len(chunk))
        labels.update(lab)
        for j, ym in enumerate(chunk):
            row = {k: v[j] for k, v in values.items() if v[j] is not None}
            if row.get("revenue") is not None or row.get("total_assets") is not None:
                ytd[ym] = row
    single = quarterly.decumulate(ytd)
    keys = sorted((k for k in single if single[k].get("revenue") is not None
                   or single[k].get("net_income") is not None), reverse=True)[:quarters]
    if not keys:
        return None
    return quarterly.build(
        [f"{y}Q{m // 3}" for y, m in keys], [single[k] for k in keys], NAME,
        labels={k: v for k, v in labels.items() if k in quarterly.FLOW_KEYS + quarterly.BALANCE_KEYS},
        note=("Turkish reports are year-to-date; single quarters are derived by subtraction. "
              "Under TMS 29 each report is in the purchasing power of its own date, so derived "
              "quarters and year-over-year changes are approximate."))
