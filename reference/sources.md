# Data sources

Every source is read-only and public. Only ticker symbols, sector names and company
identifiers are sent. If a source fails, the snapshot records it in `sources_status` and
continues with the others.

## Used without a key

| Source | Market | Endpoint | Data | Status |
|---|---|---|---|---|
| TradingView screener | BIST, US | `POST scanner.tradingview.com/{turkey,america}/scan` | price, market cap, P/E, P/B, EV/EBITDA, ROE, net margin, RSI(14), SMA50/200, sector medians | unofficial |
| Yahoo Finance | BIST (`.IS`), US | `GET query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1y` | 1-year adjusted daily closes → return, 52-week range, volatility, max drawdown | unofficial; the chart endpoint needs no cookie/crumb |
| İş Yatırım | BIST | `GET …/Common/Data.aspx/MaliTablo` | annual balance sheet, income statement, cash flow (last 4 years) | unofficial; data originates from KAP filings |
| İş Yatırım | BIST | `POST …/CompanyInfoAjax.aspx/GetSermayeArttirimlari` | cash dividend history | unofficial |
| İş Yatırım | BIST | same `MaliTablo` endpoint with periods 3/6/9/12 | quarterly statements (year-to-date; single quarters derived by subtraction) | unofficial |
| Borsa İstanbul | BIST | `GET www.borsaistanbul.com/datum/hisse_endeks_ds.csv` | index constituents (XU030, XU100, sector indices …) | official public file |
| KAP | BIST | `kap.org.tr/tr/bist-sirketler`, `/tr/bildirim-sorgu-sonuc`, `/tr/api/expected-disclosure-inquiry/company` | recent disclosures, expected report dates | public pages |
| SEC EDGAR | US | `www.sec.gov/files/company_tickers.json`, `data.sec.gov/api/xbrl/companyfacts/CIK##########.json`, `data.sec.gov/submissions/CIK##########.json` | audited annual figures (10-K / 20-F / 40-F), quarterly figures (10-Q; Q4 = year minus three quarters), dividends per share, recent filings | official; send a User-Agent with contact email (`SEC_USER_AGENT`), max 10 requests/s |

## Used with an optional free key

| Source | Env var | Data | Why |
|---|---|---|---|
| TCMB EVDS (evds3.tcmb.gov.tr) | `EVDS_API_KEY` | monthly CPI index (TP.FG.J0), USD/TRY (TP.DK.USD.A.YTL) | turns nominal TRY growth into real growth; key goes in the request header |
| FRED (St. Louis Fed) | `FRED_API_KEY` | effective fed funds rate (FEDFUNDS), CPI YoY (CPIAUCSL, pc1) | US rate and inflation context |

## How rows are matched

- **İş Yatırım:** rows are matched by their Turkish label (accents ignored), restricted to the
  right statement by item-code prefix (1 = assets, 2 = liabilities and equity, 3 = income,
  4 = cash flow). The label actually used is returned in `financials.matched_labels`.
  Financial debt = short-term + long-term "Finansal Borçlar" rows. Banks (UFRS group) use a
  different layout; leverage and liquidity ratios are omitted for them.
- **Quarters:** BIST and US cash-flow items are reported year-to-date, so single quarters are
  derived by subtracting the previous year-to-date figure. Under TMS 29 each Turkish report is
  in the purchasing power of its own date, so derived BIST quarters are approximate.
- **SEC EDGAR:** for each fiscal year the first available XBRL concept per item (companies switch
  concepts over time, e.g. Revenues → RevenueFromContractWithCustomer…) (see `scripts/snaplib/sources/sec.py`),
  annual filings only, full-year periods only, latest filing wins. Debt is assembled from
  several concepts and labelled "approximate".

## Evaluated and not included

| Source | Reason |
|---|---|
| hedeffiyat.com.tr, analyst ratings and price targets | recommendation-type content; the skill gives no advice |
| Investing.com, Google Finance | no public API; terms of use restrict scraping |
| Yahoo quoteSummary / v7 quote | needs cookie + crumb since 2026; unstable |
| X / Twitter, forums | unverified content |
| Paid APIs (FMP, Finnhub, Polygon, Alpha Vantage) | require accounts; free tiers are rate-limited; could be added later as optional |
| Full KAP financial report Excel files | heavy downloads; İş Yatırım already exposes the same statements |

## Acknowledgements

Endpoint details for İş Yatırım and KAP were cross-checked against the open-source
[borsapy](https://github.com/saidsurucu/borsapy) project (Apache-2.0). This skill's code is
an independent, standard-library implementation.
