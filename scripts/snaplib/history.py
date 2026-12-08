"""Tracking over time: save a compact record of each snapshot (opt-in with --track) and
report what changed since an earlier record. Files are JSON Lines, one per ticker, in
STOCK_SNAPSHOT_HOME/history (default: ~/.stock-snapshot/history)."""
import json
import os
from datetime import datetime, timedelta, timezone

from .util import r2


def default_dir():
    base = os.environ.get("STOCK_SNAPSHOT_HOME", "").strip() or os.path.join(os.path.expanduser("~"), ".stock-snapshot")
    return os.path.join(base, "history")


def _path(folder, market, ticker):
    safe = "".join(c for c in ticker.upper() if c.isalnum() or c in "-_")
    return os.path.join(folder, f"{market}_{safe}.jsonl")


def compact(s):
    """The fields worth comparing later. Small on purpose."""
    q, sc = s.get("quote") or {}, s.get("score") or {}
    fin, qt = s.get("financials") or {}, s.get("quarterly") or {}
    disc, h, d = s.get("disclosures") or {}, s.get("price_history") or {}, s.get("derived") or {}
    return {
        "fetched_at": s.get("fetched_at"), "ticker": s.get("ticker"), "market": s.get("market"),
        "close": q.get("close") or h.get("last_close"), "market_cap": q.get("market_cap"),
        "pe": q.get("pe"), "pb": q.get("pb"), "ev_ebitda": q.get("ev_ebitda"),
        "roe_pct": q.get("roe_pct"), "net_margin_pct": q.get("net_margin_pct"), "rsi14": q.get("rsi14"),
        "score": sc.get("value"), "rules": [c["rule"] for c in sc.get("contributions", [])],
        "latest_fiscal_year": (fin.get("periods") or [None])[0],
        "latest_quarter": (qt.get("periods") or [None])[0],
        "disclosure_urls": [x.get("url") for x in disc.get("recent") or [] if x.get("url")],
        "last_dividend_date": d.get("last_dividend_date"),
    }


def save(s, folder=None):
    if s.get("error"):
        return None
    folder = folder or default_dir()
    os.makedirs(folder, exist_ok=True)
    p = _path(folder, s["market"], s["ticker"])
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(compact(s), ensure_ascii=False) + "\n")
    return p


def load(market, ticker, folder=None):
    p = _path(folder or default_dir(), market, ticker)
    out = []
    try:
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue  # a damaged line never stops the comparison
    except OSError:
        return []
    return out


def _ts(x):
    try:
        t = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def pick_baseline(records, days, now=None):
    """Latest record at least `days` old; else the oldest one (flagged as shorter window)."""
    now = now or datetime.now(timezone.utc)
    dated = [(t, r) for t, r in ((_ts(r.get("fetched_at")), r) for r in records) if t and t < now]
    if not dated:
        return None, False
    dated.sort(key=lambda x: x[0])
    cutoff = now - timedelta(days=days)
    older = [x for x in dated if x[0] <= cutoff]
    if older:
        return older[-1][1], True
    return dated[0][1], False


def diff(prev, cur_snap, days):
    cur = compact(cur_snap)
    out = {"since": prev.get("fetched_at"), "requested_days": days, "metrics": []}
    for key, label in (("close", "Price"), ("market_cap", "Market cap"), ("pe", "P/E"), ("pb", "P/B"),
                       ("ev_ebitda", "EV/EBITDA"), ("roe_pct", "ROE %"), ("net_margin_pct", "Net margin %"),
                       ("rsi14", "RSI(14)"), ("score", "Rule score")):
        a, b = prev.get(key), cur.get(key)
        if a is None or b is None:
            continue
        row = {"metric": label, "before": r2(a), "now": r2(b), "change": r2(b - a)}
        if key in ("close", "market_cap") and a:
            row["change_pct"] = r2((b / a - 1) * 100)
        out["metrics"].append(row)
    before, now_rules = set(prev.get("rules") or []), set(cur.get("rules") or [])
    out["score_rules_added"] = sorted(now_rules - before)
    out["score_rules_removed"] = sorted(before - now_rules)
    seen = set(prev.get("disclosure_urls") or [])
    recent = (cur_snap.get("disclosures") or {}).get("recent") or []
    out["new_disclosures"] = [x for x in recent if x.get("url") and x["url"] not in seen]
    for key, label in (("latest_fiscal_year", "new_fiscal_year"), ("latest_quarter", "new_quarter"),
                       ("last_dividend_date", "new_dividend")):
        if cur.get(key) and cur.get(key) != prev.get(key):
            out[label] = {"before": prev.get(key), "now": cur.get(key)}
    return out


def changes_for(s, days, folder=None, now=None):
    """Compare the snapshot with saved history. Call before saving the new record."""
    if s.get("error"):
        return None
    records = load(s["market"], s["ticker"], folder)
    base, full = pick_baseline(records, days, now)
    if not base:
        return {"status": "no earlier record", "hint": "run with --track to start saving history"}
    d = diff(base, s, days)
    d["status"] = "ok" if full else "shorter window: no record that old yet, compared with the oldest one"
    return d
