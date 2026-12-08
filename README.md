# Stock Snapshot: BIST + US

[![tests](https://github.com/platongoktug/stock-snapshot-skill/actions/workflows/tests.yml/badge.svg)](https://github.com/platongoktug/stock-snapshot-skill/actions/workflows/tests.yml)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-2ea44f)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Type a ticker, get a sourced, rule-based snapshot of a Borsa Istanbul or US stock: as a
point-and-click page in your browser, from the command line, or as an agent skill
(SKILL.md standard: Claude Code, Codex, Cursor and others).

[Türkçe](README.tr.md)

<p align="center">
  <img src="assets/screenshots/report-en.png" alt="Report for THYAO: fundamentals score box, charts and data tables" width="860">
</p>
<p align="center">
  <img src="assets/screenshots/app-en.png" alt="The app window: stocks, index screen and watchlist tabs" width="560">
</p>

> Educational decision-support tool. It does not give investment advice, buy/sell signals or
> price targets. Several sources are unofficial public endpoints that can change without notice.

## Start

Requires Python 3.8+ and nothing else (standard library only, no API key).

- **Windows:** double-click `install-windows.bat` once. It adds a **Hisse Özeti** shortcut to
  the Desktop and the Start Menu; from then on one click opens the app. (`start.bat` also works.)
- **macOS:** double-click `start.command` (first time: right-click → Open)
- **Linux:** `sh start.sh`

The app opens in its own window (Edge or Chrome app mode, otherwise your browser), runs only on
your computer (`127.0.0.1`) and stops by itself when you close the window. Pick **Stocks**,
**Index screen** or **Watchlist**, press **Build report**, and save the report as HTML if you
like. The interface and the report are in Turkish or English.

## What a report contains

- **Fundamentals score box:** the rule-based score in plain words (Strong / Moderate / Weak)
  with four groups: profitability, valuation, versus sector, balance sheet & cash. It describes
  the data; it does not say whether to buy, sell or hold.

- **Price & valuation:** P/E, P/B, EV/EBITDA, ROE, net margin vs sector medians (TradingView)
- **Price behaviour:** 1-year return, 52-week range, volatility, max drawdown (Yahoo Finance)
- **Statements:** 4 years of revenue, net income, assets, liabilities, equity, debt, cash,
  operating cash flow, capex (İş Yatırım for BIST, SEC EDGAR for US)
- **Quarters:** last 8 quarters with year-over-year change and trailing-twelve-month totals
- **Derived:** growth, real growth after inflation (with a free TCMB EVDS key), debt/equity,
  net debt, current ratio, free cash flow, dividend yield
- **Filings:** latest KAP disclosures and expected report dates, or latest SEC filings
- **Score:** a transparent rule-based score where every point is listed
- **Charts:** weekly price, annual and quarterly revenue/net income (dependency-free SVG,
  light and dark mode)
- **Sources:** status and link for every source used

Plus watchlists, BIST index screens (constituents from Borsa İstanbul's public file) and
change tracking between runs.

## Command line

```bash
python3 scripts/snapshot.py THYAO --format md
python3 scripts/snapshot.py --market us AAPL MSFT --format md
python3 scripts/snapshot.py BIST:THYAO NASDAQ:AAPL --format html --out report.html
python3 scripts/snapshot.py --index BIST30 --sort pe --format md        # index screen
python3 scripts/snapshot.py --watchlist my_list.txt --format csv --out list.csv
python3 scripts/snapshot.py THYAO --track --changes 7 --format md      # follow over time
```

Optional environment variables: `SEC_USER_AGENT`, `EVDS_API_KEY`, `FRED_API_KEY`,
`STOCK_SNAPSHOT_HOME` (where history and the watchlist are kept, default `~/.stock-snapshot`).

## As an agent skill

Copy this folder to your agent's skills folder, e.g. `~/.claude/skills/stock-snapshot-bist-us`
for Claude Code, then ask in plain words: *"compare THYAO and ASELS"*. The agent follows
[SKILL.md](SKILL.md): it explains only what the fetched data shows and never gives advice.

## Docs

- Scoring rules: [reference/scoring.md](reference/scoring.md)
- Sources and what was left out: [reference/sources.md](reference/sources.md)
- Tests (offline): `python3 -m unittest discover -s tests -v`

Related: [bist-ai-notion-automation](https://github.com/platongoktug/bist-ai-notion-automation),
the n8n + local LLM + Notion version of the same idea.

## License

MIT © 2026 Göktuğ Kemaloğlu
