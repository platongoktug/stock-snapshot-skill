# Scoring rules

The score summarizes the fetched numbers with fixed rules. It is not a rating, a
forecast or a recommendation, and the agent may not change it. Every rule that fires is
listed in the output under `score.contributions`, so the total can be checked by hand.

Start at **50**, add each contribution, clamp to 0–100.

## 1. Profitability (screener data, same for both markets)

| Metric | Condition | Points |
|---|---|---|
| ROE % | missing | −5 |
| | ≥ 20 | +15 |
| | ≥ 10 | +10 |
| | > 0 | +5 |
| | ≤ 0 | −15 |
| Net margin % | missing | −3 |
| | ≥ 15 | +10 |
| | ≥ 5 | +5 |
| | > 0 | +2 |
| | ≤ 0 | −10 |

## 2. Valuation (thresholds depend on the market)

BIST multiples are structurally lower than US multiples (higher inflation and rates), so
each market has its own cut-offs. EV/EBITDA is skipped for banks.

| Metric | Condition | Points | BIST | US |
|---|---|---|---|---|
| P/E | missing or ≤ 0 | −10 | | |
| | ≤ A | +8 | A = 10 | A = 15 |
| | ≤ B | +4 | B = 20 | B = 25 |
| | > C | −5 | C = 30 | C = 40 |
| P/B | missing or ≤ 0 | −7 | | |
| | ≤ A | +7 | A = 1 | A = 2 |
| | ≤ B | +3 | B = 2 | B = 4 |
| | > C | −5 | C = 4 | C = 8 |
| EV/EBITDA | missing or ≤ 0 | −5 | | |
| | ≤ A | +10 | A = 6 | A = 10 |
| | ≤ B | +5 | B = 10 | B = 15 |
| | > C | −5 | C = 15 | C = 25 |

## 3. Sector-relative (only when the sector has ≥ 5 peers)

Peers: all sector stocks on BIST; the 500 largest by market cap in the sector for US.
Medians ignore outliers: P/E only between 0 and 200, P/B only between 0 and 50.

| Condition | Points |
|---|---|
| P/E < 0.8 × sector median | +4 |
| P/E > 1.3 × sector median | −4 |
| P/B < 0.8 × sector median | +3 |
| P/B > 1.3 × sector median | −3 |
| ROE > sector median + 5 pts | +3 |
| ROE < sector median − 5 pts | −3 |

## 4. Balance sheet and cash flow (only with official statements; skipped for banks)

Uses the latest fiscal year from İş Yatırım (BIST) or SEC EDGAR (US).

| Condition | Points |
|---|---|
| Financial debt / equity < 0.5 | +3 |
| Financial debt / equity > 2 | −5 |
| Current ratio ≥ 1.5 | +2 |
| Current ratio < 1 | −3 |
| Free cash flow (operating CF − capex) > 0 | +2 |
| Free cash flow < 0 | −3 |

## 5. Prudence penalty

| Situation | Points |
|---|---|
| No official statements available (screener data only) | −10 |
| Official statements used | −5 |

The snapshot is never a full analysis, so a penalty always applies.

## Not scored on purpose

- **Growth.** Nominal TRY growth is dominated by inflation, and one year of growth says
  little. Growth is shown (with the CPI-adjusted figure when available) but not scored.
- **Price behaviour** (return, RSI, averages, drawdown). It describes the past only.
- **Dividends.** A yield alone says nothing about whether it can be sustained.

## Risk level

| Score | Risk level |
|---|---|
| ≥ 75 | Medium |
| 25–74 | High |
| < 25 | Critical |

There is deliberately no "Low" level: public data alone cannot justify it.
