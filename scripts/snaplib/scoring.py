"""Transparent rule-based score. Every point added or removed is listed in `contributions`.
See reference/scoring.md for the full table. The score is a summary of the fetched
numbers, not a rating or a recommendation."""

# Absolute valuation cut-offs per market: (best_max, good_max, bad_min).
# BIST multiples are structurally lower (high inflation and rates).
THRESHOLDS = {
    "bist": {"pe": (10, 20, 30), "pb": (1, 2, 4), "ev": (6, 10, 15)},
    "us": {"pe": (15, 25, 40), "pb": (2, 4, 8), "ev": (10, 15, 25)},
}


def _tier(value, cuts, pts, label, missing_pts, add):
    best, good, bad = cuts
    if value is None or value <= 0:
        add(f"{label} missing or not positive", missing_pts)
    elif value <= best:
        add(f"{label} {value:.2f} <= {best}", pts[0])
    elif value <= good:
        add(f"{label} {value:.2f} <= {good}", pts[1])
    elif value > bad:
        add(f"{label} {value:.2f} > {bad}", pts[2])


def compute(market, quote, sector, derived, has_statements, is_bank=False):
    contributions = []

    def add(rule, points):
        if points:
            contributions.append({"rule": rule, "points": points})

    q = quote or {}
    roe, marj = q.get("roe_pct"), q.get("net_margin_pct")

    if roe is None: add("ROE missing", -5)
    elif roe >= 20: add(f"ROE {roe:.1f}% >= 20", 15)
    elif roe >= 10: add(f"ROE {roe:.1f}% >= 10", 10)
    elif roe > 0: add(f"ROE {roe:.1f}% > 0", 5)
    else: add(f"ROE {roe:.1f}% <= 0", -15)

    if marj is None: add("Net margin missing", -3)
    elif marj >= 15: add(f"Net margin {marj:.1f}% >= 15", 10)
    elif marj >= 5: add(f"Net margin {marj:.1f}% >= 5", 5)
    elif marj > 0: add(f"Net margin {marj:.1f}% > 0", 2)
    else: add(f"Net margin {marj:.1f}% <= 0", -10)

    th = THRESHOLDS[market]
    _tier(q.get("pe"), th["pe"], (8, 4, -5), "P/E", -10, add)
    _tier(q.get("pb"), th["pb"], (7, 3, -5), "P/B", -7, add)
    if not is_bank:  # EV/EBITDA is not meaningful for banks
        _tier(q.get("ev_ebitda"), th["ev"], (10, 5, -5), "EV/EBITDA", -5, add)

    s = sector or {}
    if (s.get("peer_count") or 0) >= 5:
        pe, pb = q.get("pe"), q.get("pb")
        if pe and pe > 0 and s.get("median_pe"):
            if pe < s["median_pe"] * 0.8: add("P/E < 0.8 x sector median", 4)
            elif pe > s["median_pe"] * 1.3: add("P/E > 1.3 x sector median", -4)
        if pb and pb > 0 and s.get("median_pb"):
            if pb < s["median_pb"] * 0.8: add("P/B < 0.8 x sector median", 3)
            elif pb > s["median_pb"] * 1.3: add("P/B > 1.3 x sector median", -3)
        if roe is not None and s.get("median_roe_pct") is not None:
            if roe > s["median_roe_pct"] + 5: add("ROE > sector median + 5 pts", 3)
            elif roe < s["median_roe_pct"] - 5: add("ROE < sector median - 5 pts", -3)

    d = derived or {}
    if has_statements and not is_bank:
        de = d.get("debt_to_equity")
        if de is not None:
            if de < 0.5: add(f"Debt/equity {de:.2f} < 0.5", 3)
            elif de > 2: add(f"Debt/equity {de:.2f} > 2", -5)
        cr = d.get("current_ratio")
        if cr is not None:
            if cr >= 1.5: add(f"Current ratio {cr:.2f} >= 1.5", 2)
            elif cr < 1: add(f"Current ratio {cr:.2f} < 1", -3)
        fcf = d.get("free_cash_flow")
        if fcf is not None:
            add("Free cash flow positive" if fcf > 0 else "Free cash flow negative",
                2 if fcf > 0 else -3)

    add("Prudence penalty (screener data, no audited statements)" if not has_statements
        else "Prudence penalty (statements used, but no full analysis)",
        -10 if not has_statements else -5)

    raw = 50 + sum(c["points"] for c in contributions)
    score = max(0, min(100, round(raw)))
    risk = "Medium" if score >= 75 else "High" if score >= 25 else "Critical"
    sector_used = (s.get("peer_count") or 0) >= 5
    return {"value": score, "risk_level": risk, "start": 50, "contributions": contributions,
            "summary": summary(score, contributions, is_bank, has_statements and not is_bank, sector_used),
            "note": "Fixed rules; not a rating, forecast or recommendation."}


# Plain-language summary: the same rules, grouped. Ranges are the lowest and highest
# points each group can contribute, so a group's position is shown on a 0-100 bar.
def _category(rule):
    if "sector median" in rule:
        return "sector"
    if rule.startswith(("ROE", "Net margin")):
        return "profitability"
    if rule.startswith(("P/E", "P/B", "EV/EBITDA")):
        return "valuation"
    if rule.startswith(("Debt/equity", "Current ratio", "Free cash flow")):
        return "balance"
    return None  # prudence penalty: applies to everything, shown separately


def band(score):
    return "strong" if score >= 75 else "moderate" if score >= 50 else "weak" if score >= 25 else "very_weak"


def summary(score, contributions, is_bank, balance_used, sector_used):
    ranges = {"profitability": (-25, 25),
              "valuation": (-17, 15) if is_bank else (-22, 25),
              "sector": (-10, 10) if sector_used else None,
              "balance": (-11, 7) if balance_used else None}
    pts = {k: 0 for k in ranges}
    for c in contributions:
        k = _category(c["rule"])
        if k:
            pts[k] += c["points"]
    cats = []
    for k, rng in ranges.items():
        if rng is None:
            cats.append({"key": k, "available": False})
            continue
        lo, hi = rng
        pct = round(max(0.0, min(1.0, (pts[k] - lo) / (hi - lo))) * 100)
        cats.append({"key": k, "available": True, "points": pts[k], "min": lo, "max": hi, "pct": pct,
                     "band": "strong" if pct >= 67 else "moderate" if pct >= 34 else "weak"})
    return {"band": band(score), "categories": cats}


def technical_notes(quote, history):
    q, t = quote or {}, []
    rsi, close = q.get("rsi14"), q.get("close")
    if rsi is not None:
        t.append("RSI overbought (>=70)" if rsi >= 70 else "RSI oversold (<=30)" if rsi <= 30 else "RSI neutral (30-70)")
    if close and q.get("sma50"):
        t.append("price above 50-day average" if close >= q["sma50"] else "price below 50-day average")
    if close and q.get("sma200"):
        t.append("price above 200-day average" if close >= q["sma200"] else "price below 200-day average")
    h = history or {}
    if h.get("pct_below_high") is not None:
        t.append(f"{abs(h['pct_below_high']):.1f}% below 1-year high")
    return t
