# Stock Snapshot: BIST + US (agent skill)

An agent skill (SKILL.md standard: Claude Code, Codex, Cursor and others) that turns a
ticker into a sourced, rule-based snapshot of a Borsa Istanbul or US stock.

```bash
python3 scripts/snapshot.py THYAO --format md
python3 scripts/snapshot.py --market us AAPL MSFT --format md
python3 scripts/snapshot.py BIST:THYAO NASDAQ:AAPL --format html --out report.html
python3 scripts/snapshot.py --index BIST30 --sort pe --format md        # index screen
python3 scripts/snapshot.py --watchlist my_list.txt --format csv --out list.csv
python3 scripts/snapshot.py THYAO --track --changes 7 --format md      # follow over time
```

What one card contains:

- **Price & valuation:** P/E, P/B, EV/EBITDA, ROE, net margin vs sector medians (TradingView)
- **Price behaviour:** 1-year return, 52-week range, volatility, max drawdown (Yahoo Finance)
- **Statements:** 4 years of revenue, net income, assets, liabilities, equity, debt, cash,
  operating cash flow, capex (İş Yatırım for BIST, SEC EDGAR for US)
- **Quarters:** last 8 quarters with year-over-year change and trailing-twelve-month totals
- **Derived:** growth, real growth after inflation (with a free TCMB EVDS key), debt/equity,
  net debt, current ratio, free cash flow, dividend yield
- **Filings:** latest KAP disclosures and expected report dates, or latest SEC filings
- **Score:** a transparent rule-based score where every point is listed
- **Sources:** status and link for every source used

Plus: watchlists and BIST index screens (constituents from Borsa İstanbul's public file),
change tracking between runs (`--track`, `--changes`), and a standalone HTML report with
dependency-free SVG charts (light and dark mode).

Python 3.8+ standard library only. No API key required. Optional: `SEC_USER_AGENT`,
`EVDS_API_KEY`, `FRED_API_KEY`.

> Educational decision-support tool. It does not give investment advice, buy/sell signals or
> price targets. Several sources are unofficial public endpoints that can change without notice.

- Scoring rules: [reference/scoring.md](reference/scoring.md)
- Sources and what was left out: [reference/sources.md](reference/sources.md)
- Tests (offline): `python3 -m unittest discover -s tests -v`

Part of [bist-ai-notion-automation](https://github.com/platongoktug/bist-ai-notion-automation),
the n8n + local LLM + Notion version of the same idea.

## License

MIT © 2026 Göktuğ Kemaloğlu — see [LICENSE](../LICENSE).
