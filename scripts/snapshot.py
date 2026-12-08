#!/usr/bin/env python3
"""Stock snapshot for Borsa Istanbul (BIST) and US stocks from several public sources.

Usage:
    python3 snapshot.py THYAO ASELS                      # BIST (default market)
    python3 snapshot.py --market us AAPL MSFT            # US
    python3 snapshot.py BIST:THYAO NASDAQ:AAPL           # prefixes override --market
    python3 snapshot.py THYAO --format md                # readable cards instead of JSON
    python3 snapshot.py THYAO AAPL --format html --out report.html
    python3 snapshot.py THYAO --only quote,history       # skip slower sections

Formats: json (default, for agents), md, csv, html. Max 10 tickers per run.
Optional env vars: SEC_USER_AGENT, EVDS_API_KEY, FRED_API_KEY, STOCK_SNAPSHOT_NO_CACHE=1.
Standard library only (Python 3.8+).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from snaplib import __version__, core, http, render  # noqa: E402

SECTIONS = ("quote", "history", "financials", "quarterly", "dividends", "disclosures", "macro")


def main(argv=None):
    ap = argparse.ArgumentParser(description="BIST + US stock snapshot (educational, not advice)")
    ap.add_argument("tickers", nargs="+")
    ap.add_argument("--market", choices=("bist", "us"), default="bist")
    ap.add_argument("--format", choices=("json", "md", "csv", "html"), default="json")
    ap.add_argument("--lang", choices=("en", "tr"), default="en", help="disclaimer language in md/html")
    ap.add_argument("--out", help="write to this file instead of stdout")
    ap.add_argument("--only", help="comma-separated sections: " + ",".join(SECTIONS))
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--version", action="version", version=__version__)
    a = ap.parse_args(argv)

    if a.no_cache:
        http.set_cache(False)
    sections = None
    if a.only:
        sections = {x.strip() for x in a.only.split(",") if x.strip()}
        bad = sections - set(SECTIONS)
        if bad:
            ap.error(f"unknown section(s): {', '.join(sorted(bad))}")
        sections.add("quote")

    macro_cache, snaps = {}, []
    for t in a.tickers[:10]:
        try:
            snaps.append(core.build(t, a.market, macro_cache=macro_cache, sections=sections))
        except ValueError as e:
            snaps.append({"input": t, "error": str(e)})
    if len(a.tickers) > 10:
        print("note: only the first 10 tickers were processed", file=sys.stderr)

    if a.format == "json":
        text = json.dumps(snaps, ensure_ascii=False, indent=2)
    elif a.format == "md":
        text = render.markdown(snaps, a.lang)
    elif a.format == "csv":
        text = render.to_csv(snaps)
    else:
        text = render.to_html(snaps, a.lang)

    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        print(f"wrote {a.out}", file=sys.stderr)
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
