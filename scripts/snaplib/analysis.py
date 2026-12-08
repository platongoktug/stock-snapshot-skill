"""Derived ratios from official statements. Pure functions, no network."""
from datetime import date, timedelta

from .util import pct_change, r2, safe_div


def _at(items, key, i=0):
    v = items.get(key) or []
    return v[i] if len(v) > i else None


def derive(fin, close=None, dividends=None, cpi_by_year=None, is_bank=False):
    if not fin:
        return {}
    it, periods = fin.get("items") or {}, fin.get("periods") or []
    rev, rev_prev = _at(it, "revenue"), _at(it, "revenue", 1)
    ni, ni_prev = _at(it, "net_income"), _at(it, "net_income", 1)
    eq, debt, cash = _at(it, "total_equity"), _at(it, "financial_debt"), _at(it, "cash")
    ocf, capex = _at(it, "operating_cf"), _at(it, "capex")
    d = {"period": periods[0] if periods else None, "currency": fin.get("currency")}

    d["revenue"], d["net_income"] = rev, ni
    d["revenue_growth_yoy_pct"] = r2(pct_change(rev, rev_prev))
    d["net_income_growth_yoy_pct"] = r2(pct_change(ni, ni_prev))
    revs = [v for v in it.get("revenue") or [] if v is not None]
    if len(revs) >= 3 and revs[0] > 0 and revs[-1] > 0:
        n = len(revs) - 1
        d["revenue_cagr_pct"] = r2(((revs[0] / revs[-1]) ** (1 / n) - 1) * 100)
        d["revenue_cagr_years"] = n
    d["net_margin_reported_pct"] = r2(safe_div(ni, rev) * 100) if safe_div(ni, rev) is not None else None

    if cpi_by_year and d["period"] in cpi_by_year and d["revenue_growth_yoy_pct"] is not None:
        pi = cpi_by_year[d["period"]]
        d["cpi_inflation_same_year_pct"] = pi
        d["real_revenue_growth_pct"] = r2(((1 + d["revenue_growth_yoy_pct"] / 100) / (1 + pi / 100) - 1) * 100)

    if not is_bank:
        d["debt_to_equity"] = r2(safe_div(debt, eq)) if eq and eq > 0 else None
        d["net_debt"] = (debt - cash) if debt is not None and cash is not None else None
        d["current_ratio"] = r2(safe_div(_at(it, "current_assets"), _at(it, "current_liabilities")))
    else:
        d["bank_note"] = "Leverage and liquidity ratios are not meaningful for banks and are omitted."
    d["liabilities_to_assets"] = r2(safe_div(_at(it, "total_liabilities"), _at(it, "total_assets")))
    if ocf is not None and capex is not None:
        d["free_cash_flow"] = ocf - capex
        fm = safe_div(d["free_cash_flow"], rev)
        d["fcf_margin_pct"] = r2(fm * 100) if fm is not None else None
    d["operating_cf"] = ocf

    # Dividends: trailing 12 months (BIST, per-share list) or latest fiscal year (US, DPS).
    per_share = None
    if dividends and dividends.get("items"):
        cutoff = (date.today() - timedelta(days=365)).isoformat()
        per_share = sum(x.get("gross_per_share_try") or 0 for x in dividends["items"] if x["date"] >= cutoff)
        d["dividend_basis"] = "cash dividends paid in the last 12 months"
        d["last_dividend_date"] = dividends["items"][0]["date"]
    elif fin.get("dividends_per_share") and fin["dividends_per_share"][0] is not None:
        per_share = fin["dividends_per_share"][0]
        d["dividend_basis"] = f"declared per share, fiscal year {d['period']}"
    if per_share is not None:
        d["dividend_per_share"] = r2(per_share)
        y = safe_div(per_share, close)
        d["dividend_yield_pct"] = r2(y * 100) if y is not None else None
    return {k: v for k, v in d.items() if v is not None}
