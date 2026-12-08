"""TradingView public screener (unofficial, no key): live multiples, RSI, SMAs, sector peers."""
from .. import http
from ..util import num, r2, median

NAME = "TradingView screener"
SCANNER = {"bist": "turkey", "us": "america"}
US_EXCHANGES = ("NASDAQ", "NYSE", "AMEX")

COLUMNS = [
    "name", "description", "sector", "close", "market_cap_basic",
    "price_earnings_ttm", "price_book_fq", "enterprise_value_ebitda_ttm",
    "return_on_equity_fq", "net_margin_ttm", "RSI", "SMA50", "SMA200",
]
SECTOR_COLUMNS = ["name", "price_earnings_ttm", "price_book_fq",
                  "return_on_equity_fq", "net_margin_ttm"]


# In-run memo: rows prefetched in one batch call, and sector medians per sector.
_ROWS, _SECTORS = {}, {}


def reset():
    _ROWS.clear()
    _SECTORS.clear()


def prefetch(market, syms):
    """Fetch many BIST rows in one call (screens and watchlists). US needs the exchange
    per ticker, so only BIST is batched."""
    if market != "bist" or not syms:
        return
    for i in range(0, len(syms), 200):
        chunk = syms[i:i + 200]
        data = _scan(market, {"symbols": {"tickers": [f"BIST:{s}" for s in chunk], "query": {"types": []}},
                              "columns": COLUMNS})
        for r in data.get("data") or []:
            sym = (r.get("s") or ":").split(":")[1]
            _ROWS[(market, sym)] = (r["d"], "BIST")


def _scan(market, body):
    return http.post_json(f"https://scanner.tradingview.com/{SCANNER[market]}/scan", body,
                          ttl=http.TTL_QUOTE)


def _row(market, exchange, sym):
    if (market, sym) in _ROWS and not exchange:
        return _ROWS[(market, sym)]
    if market == "bist" or exchange:
        ex = "BIST" if market == "bist" else exchange
        data = _scan(market, {"symbols": {"tickers": [f"{ex}:{sym}"], "query": {"types": []}},
                              "columns": COLUMNS})
        rows = data.get("data") or []
        return (rows[0]["d"], ex) if rows else (None, None)

    # Bare US ticker: search by name, keep the main-exchange listing with the largest cap.
    data = _scan(market, {"filter": [{"left": "name", "operation": "equal", "right": sym}],
                          "markets": ["america"], "symbols": {"query": {"types": []}},
                          "columns": COLUMNS, "range": [0, 20]})
    best = None
    for r in data.get("data") or []:
        ex = (r.get("s") or ":").split(":")[0]
        if ex in US_EXCHANGES and r["d"][0] == sym:
            if best is None or (num(r["d"][4]) or 0) > (num(best[0][4]) or 0):
                best = (r["d"], ex)
    return best or (None, None)


def fetch(market, exchange, sym):
    """Return dict with identity, market multiples and sector medians, or None if not found."""
    d, exchange = _row(market, exchange, sym)
    if not d or len(d) < 13 or d[3] is None:
        return None
    out = {
        "ticker": d[0], "exchange": exchange, "company": d[1], "sector": d[2],
        "quote": {
            "close": num(d[3]), "market_cap": num(d[4]),
            "pe": num(d[5]), "pb": num(d[6]), "ev_ebitda": num(d[7]),
            "roe_pct": num(d[8]), "net_margin_pct": num(d[9]),
            "rsi14": r2(num(d[10])), "sma50": r2(num(d[11])), "sma200": r2(num(d[12])),
            "source": NAME,
            "url": f"https://www.tradingview.com/symbols/{exchange}-{d[0]}/",
        },
    }
    if d[2] and (market, d[2]) in _SECTORS:
        out["sector_stats"] = dict(_SECTORS[(market, d[2])])
        return out
    rows = []
    if d[2]:
        sec = _scan(market, {
            "filter": [{"left": "sector", "operation": "equal", "right": d[2]}],
            "markets": [SCANNER[market]], "symbols": {"query": {"types": ["stock"]}},
            "columns": SECTOR_COLUMNS, "range": [0, 500],
            "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"},
        })
        rows = [r["d"] for r in sec.get("data") or []]
    out["sector_stats"] = {
        "median_pe": r2(median(v for v in (num(r[1]) for r in rows) if v is not None and 0 < v < 200)),
        "median_pb": r2(median(v for v in (num(r[2]) for r in rows) if v is not None and 0 < v < 50)),
        "median_roe_pct": r2(median(num(r[3]) for r in rows)),
        "median_net_margin_pct": r2(median(num(r[4]) for r in rows)),
        "peer_count": len(rows),
        "scope": "largest 500 by market cap" if market == "us" else "all listed in sector",
        "source": NAME,
    }
    if d[2]:
        _SECTORS[(market, d[2])] = dict(out["sector_stats"])
    return out
