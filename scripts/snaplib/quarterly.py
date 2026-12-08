"""Quarterly figures: turning year-to-date reports into single quarters, plus YoY and TTM.
Pure functions, no network."""
from .util import pct_change, r2, safe_div

FLOW_KEYS = ("revenue", "net_income", "operating_cf", "capex")
BALANCE_KEYS = ("total_assets", "total_equity", "financial_debt", "cash")


def decumulate(ytd):
    """ytd: {(year, month): {key: value}} with month in 3/6/9/12 (year-to-date flows).
    Returns {(year, month): {key: single-quarter value}} for every quarter whose
    previous YTD point (same year) is known, or Q1 (which is its own YTD)."""
    out = {}
    for (y, m), vals in ytd.items():
        q = {}
        prev = ytd.get((y, m - 3)) if m > 3 else None
        for k in FLOW_KEYS:
            v = vals.get(k)
            if v is None:
                continue
            if m == 3:
                q[k] = v
            elif prev is not None and prev.get(k) is not None:
                q[k] = v - prev[k]
        for k in BALANCE_KEYS:
            if vals.get(k) is not None:
                q[k] = vals[k]
        if q:
            out[(y, m)] = q
    return out


def build(periods, rows, source, labels=None, note=None, period_end_dates=None):
    """periods: newest-first labels; rows: list of {key: value} aligned with periods."""
    keys = [k for k in FLOW_KEYS + BALANCE_KEYS if any(r.get(k) is not None for r in rows)]
    items = {k: [r.get(k) for r in rows] for k in keys}
    out = {"source": source, "periods": periods, "items": items}
    if period_end_dates:
        out["period_end_dates"] = period_end_dates
    rev, ni = items.get("revenue"), items.get("net_income")
    if rev and ni:
        out["net_margin_pct"] = [r2(safe_div(n, r) * 100) if safe_div(n, r) is not None else None
                                 for r, n in zip(rev, ni)]
    yoy = {}
    for k in ("revenue", "net_income"):
        v = items.get(k)
        if v and len(v) > 4:
            yoy[k] = [r2(pct_change(v[i], v[i + 4])) if i + 4 < len(v) else None for i in range(len(v))]
    if yoy:
        out["yoy_pct"] = yoy
    ttm = {}
    for k in ("revenue", "net_income", "operating_cf"):
        v = items.get(k) or []
        if len(v) >= 4 and all(x is not None for x in v[:4]):
            ttm[k] = sum(v[:4])
            if len(v) >= 8 and all(x is not None for x in v[4:8]):
                ttm[k + "_prev"] = sum(v[4:8])
                g = pct_change(ttm[k], ttm[k + "_prev"])
                if g is not None:
                    ttm[k + "_growth_pct"] = r2(g)
    if ttm:
        out["ttm"] = ttm
    if labels:
        out["matched_labels"] = labels
    if note:
        out["note"] = note
    return out
