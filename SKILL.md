---
name: stock-snapshot-bist-us
description: Multi-source educational snapshot of Borsa Istanbul (BIST) and US stocks (NYSE, NASDAQ, AMEX). Type a ticker and get live multiples vs sector medians, 1-year price behaviour, official annual statements (İş Yatırım/KAP for BIST, SEC EDGAR for US), leverage, cash flow, growth, dividends, recent filings and a transparent rule-based score, each with its source. The agent then explains only what that data shows. Use when the user asks to analyze, compare or summarize stocks by ticker (THYAO, ASELS, AAPL, MSFT...). Never gives investment advice.
---

# Stock Snapshot: BIST + US

Type one or more tickers, get one card per stock built from several public sources.
**Numbers come from sources and fixed rules. Your words only explain those numbers.**

## When to use

- "Analyze THYAO", "AAPL vs MSFT", "BIMAS temel analiz", "show me ASELS and NVDA".
- Up to 10 tickers per run. BIST and US can be mixed with prefixes.

## Requirements

- Python 3.8+, standard library only. No install, no API key needed.
- Optional environment variables (the skill works without them):
  - `SEC_USER_AGENT="Name email@example.com"` – SEC asks automated clients to identify themselves.
  - `EVDS_API_KEY` – free key from evds3.tcmb.gov.tr; adds Turkish CPI so real (inflation-adjusted) growth can be shown.
  - `FRED_API_KEY` – free key from fred.stlouisfed.org; adds US rate and CPI context.
  Never ask the user to paste keys into the chat. Tell them to set the variable themselves.

## Steps

1. **Pick the market for each ticker.** Turkish ticker or `.IS` → BIST; US ticker → US.
   If ambiguous, or the user gives a company name, use a prefix (`BIST:`, `NASDAQ:`,
   `NYSE:`, `AMEX:`, `US:`) and say which ticker you used.
2. **Run the script** (JSON for you to read):
   ```bash
   python3 scripts/snapshot.py THYAO ASELS
   python3 scripts/snapshot.py --market us AAPL MSFT
   python3 scripts/snapshot.py BIST:THYAO NASDAQ:AAPL
   ```
   For a ready-made readable card add `--format md --lang tr|en`. To save a file the user
   asked for: `--format html --out report.html` or `--format csv --out report.csv`.
   `--only quote,history` skips the slower sections.
3. **Check `sources_status`.** If a source failed, say which one and that its section is
   missing. Never fill a missing section from memory. An item with `error` has no data.
4. **Answer** in the user's language with the template below.

## Answer template

> **Before you read:** Educational summary built only from the listed sources at the fetch
> time shown. Not investment advice; it does not say whether to buy, sell or hold.

1. **Data cards** – show the `--format md` output (or the same tables yourself).
2. **What the data shows** – 4 to 8 observations across the sections that have data
   (valuation vs sector, profitability, leverage and liquidity, cash flow, growth, price
   behaviour, dividends). Write each as:
   - *Observation:* number + comparison + source (e.g. "Debt/equity 0.30 (İş Yatırım, FY2025)").
   - *What it can mean:* one neutral, hedged sentence.
   - *What it cannot tell:* the limit of that number.
3. **Recent filings** – list titles and dates only. Do not summarize or interpret their
   content unless the user opens one and asks; never guess what a filing says.
4. **Rule-based score** – value, risk level and the `contributions` list. Say it comes from
   fixed rules (`reference/scoring.md`), not from you, and is not a rating.
5. **Not covered** – `not_covered`, failed sources and `data_limits`.
6. **Closing line** – `disclaimer.tr` or `disclaimer.en`, matching the user's language.

## Rules (must follow)

- **No investment advice.** No buy/sell/hold, no price targets, no "cheap so it will rise",
  no timing, no allocation, no ranking stocks as better or worse investments.
  Forbidden: "buy", "sell", "strong buy", "opportunity", "should invest", "price target",
  "will go up/down", "al", "sat", "tut", "kesin al", "hedef fiyat", "fırsat", "yükselir/düşer".
- **Only fetched data.** Every statement must point to a field and its source. No facts from
  memory (news, earnings dates, management, macro, analyst views), even if you know them.
- **Hedged inference only:** "can indicate / may reflect / is consistent with"; never
  "means / proves / will".
- **No forecasts.** RSI, averages, returns and drawdown describe the past only.
- **Never change the score**, the risk level or any number.
- **Inflation (BIST):** nominal TRY growth mostly reflects inflation (TMS 29). Use
  `real_revenue_growth_pct` when present; otherwise say real growth could not be computed.
- **Banks:** EV/EBITDA, debt/equity and current ratio are omitted; say so.
- **Cross-market:** BIST and US multiples are not directly comparable; compare each with its
  own sector median.
- If asked "should I buy?": say the skill does not give advice, show the snapshot, and
  suggest a licensed adviser for personal decisions.

## Sources and disclosure

Network calls (all public, read-only; only ticker, sector and company identifiers are sent):

| Source | Used for | Access |
|---|---|---|
| TradingView screener | live multiples, RSI, SMAs, sector medians | unofficial, no key |
| Yahoo Finance chart | 1-year price history (return, range, volatility, drawdown) | unofficial, no key |
| İş Yatırım | BIST annual statements, cash dividends | unofficial, no key |
| KAP (kap.org.tr) | BIST recent disclosures, expected report calendar | public pages, no key |
| SEC EDGAR | US audited annual figures, dividends per share, recent filings | official, no key |
| TCMB EVDS | Turkish CPI, USD/TRY | official, optional free key |
| FRED | US fed funds rate, CPI | official, optional free key |

- Responses are cached for 15 minutes to 7 days in the system temp folder
  (`stock-snapshot-cache`); disable with `--no-cache`. No other files are written unless
  `--out` is given. API keys are sent only to their own service (EVDS key in a header) and
  are never written to the cache or the output.
- Unofficial endpoints can change or rate-limit at any time; the script then reports the
  failure and continues with the other sources.
- Details, excluded sources and the reasons: `reference/sources.md`.

## Files

- `scripts/snapshot.py` – CLI. `scripts/snaplib/` – sources, ratios, scoring, rendering.
- `reference/scoring.md` – every scoring rule. `reference/sources.md` – every source.
- `tests/test_snapshot.py` – offline tests (`python3 -m unittest discover -s tests`).
