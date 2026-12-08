"""Optional macro context (needs a free API key; skipped silently without one).

- TCMB EVDS (EVDS_API_KEY): Turkish CPI (annual average inflation per year) and USD/TRY.
  Used to show inflation-adjusted (real) growth for BIST companies.
- FRED (FRED_API_KEY): US effective federal funds rate and CPI inflation.
"""
import os
from datetime import datetime

from .. import http
from ..util import num, r2

EVDS = "https://evds3.tcmb.gov.tr/igmevdsms-dis/"
CPI_SERIES = "TP.FG.J0"          # CPI index (2003=100)
USDTRY_SERIES = "TP.DK.USD.A.YTL"  # USD/TRY buying rate


def _evds(series, start, end, key, frequency=None):
    parts = [("series", series), ("startDate", start), ("endDate", end), ("type", "json")]
    if frequency:
        parts.append(("frequency", str(frequency)))
    data = http.get_json(EVDS, params=parts, raw_path=True, headers={"key": key}, ttl=http.TTL_DAILY)
    return data.get("items") or [] if isinstance(data, dict) else []


def _first_value(item, prefix):
    for k, v in item.items():
        if k.upper().startswith(prefix) and num(v) is not None:
            return num(v)
    return None


def annual_avg_inflation(items):
    """{year: avg-over-avg CPI inflation %} from monthly CPI index items."""
    by_year = {}
    for it in items:
        tarih = str(it.get("Tarih") or "")
        year = tarih.split("-")[0]
        v = _first_value(it, "TP_FG_J0")
        if year.isdigit() and v is not None:
            by_year.setdefault(int(year), []).append(v)
    avgs = {y: sum(v) / len(v) for y, v in by_year.items() if len(v) == 12}
    return {str(y): r2((avgs[y] / avgs[y - 1] - 1) * 100) for y in avgs if y - 1 in avgs}


def turkey(key=None):
    key = key or os.environ.get("EVDS_API_KEY", "").strip()
    if not key:
        return None
    now = datetime.now()
    start = f"01-01-{now.year - 6}"
    end = now.strftime("%d-%m-%Y")
    cpi_items = _evds(CPI_SERIES, start, end, key, frequency=5)
    out = {"source": "TCMB EVDS", "annual_avg_cpi_inflation_pct": annual_avg_inflation(cpi_items),
           "url": "https://evds3.tcmb.gov.tr"}
    last = [i for i in cpi_items if _first_value(i, "TP_FG_J0") is not None]
    if len(last) >= 13:
        a, b = _first_value(last[-1], "TP_FG_J0"), _first_value(last[-13], "TP_FG_J0")
        out["latest_cpi_yoy_pct"] = r2((a / b - 1) * 100)
        out["latest_cpi_month"] = last[-1].get("Tarih")
    try:
        fx = [i for i in _evds(USDTRY_SERIES, f"01-{now.month:02d}-{now.year}", end, key)
              if _first_value(i, "TP_DK_USD") is not None]
        if fx:
            out["usdtry"] = _first_value(fx[-1], "TP_DK_USD")
            out["usdtry_date"] = fx[-1].get("Tarih")
    except http.FetchError:
        pass
    return out


def _fred(series_id, key, units=None):
    params = {"series_id": series_id, "api_key": key, "file_type": "json",
              "sort_order": "desc", "limit": 1}
    if units:
        params["units"] = units
    data = http.get_json("https://api.stlouisfed.org/fred/series/observations",
                         params=params, ttl=http.TTL_DAILY)
    obs = (data.get("observations") or [{}])[0]
    return num(obs.get("value")), obs.get("date")


def usa(key=None):
    key = key or os.environ.get("FRED_API_KEY", "").strip()
    if not key:
        return None
    ff, ff_date = _fred("FEDFUNDS", key)
    cpi, cpi_date = _fred("CPIAUCSL", key, units="pc1")
    return {"source": "FRED (St. Louis Fed)", "fed_funds_rate_pct": ff, "fed_funds_date": ff_date,
            "latest_cpi_yoy_pct": r2(cpi), "latest_cpi_month": cpi_date,
            "url": "https://fred.stlouisfed.org"}
