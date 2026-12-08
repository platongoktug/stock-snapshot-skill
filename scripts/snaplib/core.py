"""Builds one snapshot per ticker from all sources. A failing source never stops the run:
its outcome is recorded in `sources_status` and the other sections are still filled."""
from . import analysis, scoring
from .http import FetchError
from .sources import isyatirim, kap, macro, sec, tradingview, yahoo
from .util import now_iso

US_EXCHANGES = ("NASDAQ", "NYSE", "AMEX")
CURRENCY = {"bist": "TRY", "us": "USD"}

DISCLAIMER = {
    "en": ("Educational, rule-based snapshot built only from the data above. "
           "It is not investment advice and makes no buy, sell or hold recommendation."),
    "tr": ("Yalnızca yukarıdaki verilerden kurallarla üretilmiş, eğitim amaçlı bir özettir. "
           "Yatırım tavsiyesi değildir; al, sat veya tut önerisi içermez."),
}
NOT_COVERED = ["news, guidance and management commentary", "analyst opinions and price targets",
               "segment and geographic breakdown", "valuation models (DCF etc.)",
               "ownership changes and insider trades", "anything after the fetch time"]


def parse_ticker(raw, default_market):
    """Return (market, exchange_or_None, symbol)."""
    t = raw.strip().upper()
    if t.endswith(".IS"):
        return "bist", None, t[:-3]
    if ":" in t:
        prefix, sym = t.split(":", 1)
        if prefix == "BIST":
            return "bist", None, sym
        if prefix == "US":
            return "us", None, sym
        if prefix in US_EXCHANGES:
            return "us", prefix, sym
        raise ValueError(f"Unknown prefix '{prefix}'. Use BIST:, US:, NASDAQ:, NYSE: or AMEX:.")
    return default_market, None, t


class Status:
    def __init__(self):
        self.items = []

    def run(self, name, fn, *a, **kw):
        try:
            res = fn(*a, **kw)
            self.items.append({"source": name, "ok": res is not None,
                               "detail": "ok" if res is not None else "no data"})
            return res
        except FetchError as e:
            self.items.append({"source": name, "ok": False, "detail": str(e)})
        except Exception as e:  # parsing changes on unofficial endpoints
            self.items.append({"source": name, "ok": False, "detail": f"{type(e).__name__}: {e}"})
        return None


def build(raw, default_market="bist", macro_cache=None, sections=None):
    market, exchange, sym = parse_ticker(raw, default_market)
    st = Status()
    want = sections or {"quote", "history", "financials", "quarterly", "dividends", "disclosures", "macro"}

    tv = st.run(tradingview.NAME, tradingview.fetch, market, exchange, sym)
    hist = st.run(yahoo.NAME, yahoo.fetch, market, sym) if "history" in want else None
    if not tv and not hist:
        unreachable = all(i["detail"] != "no data" for i in st.items)
        msg = ("Could not reach the price sources (network blocked or sites down); see sources_status."
               if unreachable else
               f"No data for '{sym}' on {'Borsa Istanbul' if market == 'bist' else 'US exchanges'}. "
               "Check the ticker and market.")
        return {"input": raw, "market": market, "error": msg,
                "sources_status": st.items, "fetched_at": now_iso()}

    fin = qtr = divs = disc = mac = None
    if market == "bist":
        if "financials" in want:
            fin = st.run(isyatirim.NAME + " statements", isyatirim.fetch_financials, sym)
        if "quarterly" in want:
            qtr = st.run(isyatirim.NAME + " quarterly", isyatirim.fetch_quarters, sym,
                         (fin or {}).get("group_code", "XI_29"))
        if "dividends" in want:
            divs = st.run(isyatirim.NAME + " dividends", isyatirim.fetch_dividends, sym)
        if "disclosures" in want:
            disc = st.run(kap.NAME, kap.fetch, sym)
    elif {"financials", "quarterly", "dividends", "disclosures"} & want:
        s = st.run(sec.NAME, sec.fetch, sym, with_quarters="quarterly" in want)
        if s:
            fin, disc, qtr = s.get("financials"), s.get("filings"), s.get("quarterly")

    if "macro" in want:
        cache = macro_cache if macro_cache is not None else {}
        if market not in cache:
            fn = macro.turkey if market == "bist" else macro.usa
            name = "TCMB EVDS (optional key)" if market == "bist" else "FRED (optional key)"
            cache[market] = st.run(name, fn)
            if cache[market] is None:
                st.items[-1]["detail"] = st.items[-1]["detail"].replace(
                    "no data", "skipped: no API key set" if not _has_key(market) else "no data")
        mac = cache.get(market)

    quote = (tv or {}).get("quote")
    is_bank = bool(fin and str(fin.get("statement_group", "")).startswith("bank"))
    close = (quote or {}).get("close") or (hist or {}).get("last_close")
    derived = analysis.derive(fin, close=close, dividends=divs,
                              cpi_by_year=(mac or {}).get("annual_avg_cpi_inflation_pct"),
                              is_bank=is_bank)
    score = scoring.compute(market, quote, (tv or {}).get("sector_stats"), derived,
                            has_statements=bool(fin), is_bank=is_bank)

    missing = [k for k in ("close", "pe", "pb", "ev_ebitda", "roe_pct", "net_margin_pct",
                           "rsi14", "sma50", "sma200") if (quote or {}).get(k) is None]
    return {
        "input": raw, "ticker": (tv or {}).get("ticker", sym), "market": market,
        "exchange": (tv or {}).get("exchange") or ("BIST" if market == "bist" else exchange),
        "company": (tv or {}).get("company") or ((fin or {}).get("company")),
        "sector": (tv or {}).get("sector"), "currency": CURRENCY[market],
        "quote": quote, "sector_stats": (tv or {}).get("sector_stats"),
        "price_history": hist, "financials": fin, "quarterly": qtr, "derived": derived or None,
        "dividends": divs, "disclosures": disc, "macro": mac,
        "score": score, "technical_notes": scoring.technical_notes(quote, hist),
        "missing_quote_fields": missing, "not_covered": NOT_COVERED,
        "sources_status": st.items, "fetched_at": now_iso(),
        "data_limits": ("Screener and website data may be delayed and can change without notice. "
                        "Official statements: KAP-based (via İş Yatırım) for BIST, SEC EDGAR for US."),
        "disclaimer": DISCLAIMER,
    }


def _has_key(market):
    import os
    return bool(os.environ.get("EVDS_API_KEY" if market == "bist" else "FRED_API_KEY", "").strip())
