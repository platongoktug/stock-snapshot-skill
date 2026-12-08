"""Yahoo Finance chart endpoint (unofficial, no key): 1-year daily price history.

Only /v8/finance/chart is used; it works without the cookie/crumb flow.
"""
import math
from datetime import datetime, timezone

from .. import http
from ..util import num, r2

NAME = "Yahoo Finance (chart)"


def yahoo_symbol(market, sym):
    if market == "bist":
        return sym + ".IS"
    return sym.replace(".", "-")  # BRK.B -> BRK-B


def fetch(market, sym):
    ysym = yahoo_symbol(market, sym)
    data = http.get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{ysym}",
                         params={"range": "1y", "interval": "1d", "events": "div,splits"},
                         ttl=http.TTL_DAILY)
    res = ((data.get("chart") or {}).get("result") or [None])[0]
    if not res:
        err = ((data.get("chart") or {}).get("error") or {}).get("description")
        raise http.FetchError(f"Yahoo: {err or 'no result'}")
    ts = res.get("timestamp") or []
    quote = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    adj = ((res.get("indicators") or {}).get("adjclose") or [{}])[0].get("adjclose")
    closes = adj or quote.get("close") or []
    pts = [(t, num(c)) for t, c in zip(ts, closes) if num(c) is not None and num(c) > 0]
    if len(pts) < 20:
        raise http.FetchError("Yahoo: not enough price history")
    return summarize(pts, res.get("meta") or {}, ysym, adjusted=bool(adj))


def summarize(pts, meta, ysym, adjusted=False):
    prices = [c for _, c in pts]
    first, last = prices[0], prices[-1]
    rets = [math.log(b / a) for a, b in zip(prices, prices[1:]) if a > 0 and b > 0]
    vol = None
    if len(rets) > 10:
        mean = sum(rets) / len(rets)
        var = sum((x - mean) ** 2 for x in rets) / (len(rets) - 1)
        vol = math.sqrt(var) * math.sqrt(252) * 100
    peak, mdd = prices[0], 0.0
    for p in prices:
        peak = max(peak, p)
        mdd = min(mdd, p / peak - 1)
    hi, lo = max(prices), min(prices)
    d = lambda t: datetime.fromtimestamp(t, timezone.utc).date().isoformat()
    return {
        "window": "1y daily",
        "start": d(pts[0][0]), "end": d(pts[-1][0]), "observations": len(prices),
        "currency": meta.get("currency"),
        "last_close": r2(last),
        "return_pct": r2((last / first - 1) * 100),
        "high": r2(hi), "low": r2(lo),
        "pct_below_high": r2((last / hi - 1) * 100),
        "pct_above_low": r2((last / lo - 1) * 100),
        "volatility_annualized_pct": r2(vol),
        "max_drawdown_pct": r2(mdd * 100),
        "adjusted_for_dividends_splits": adjusted,
        "series": [[d(t), r2(c)] for t, c in pts[::5]] + ([[d(pts[-1][0]), r2(pts[-1][1])]] if (len(pts) - 1) % 5 else []),
        "source": NAME,
        "url": f"https://finance.yahoo.com/quote/{ysym}",
    }
