#!/usr/bin/env python3
"""Stock snapshot for Borsa Istanbul (BIST) and US stocks from several public sources.

Usage:
    python3 snapshot.py THYAO ASELS                      # BIST (default market)
    python3 snapshot.py --market us AAPL MSFT            # US
    python3 snapshot.py BIST:THYAO NASDAQ:AAPL           # prefixes override --market
    python3 snapshot.py THYAO --format md                # readable cards instead of JSON
    python3 snapshot.py THYAO AAPL --format html --out report.html   # report with charts
    python3 snapshot.py THYAO --only quote,history       # skip slower sections

  Watchlists and index screens:
    python3 snapshot.py --watchlist my_list.txt --format md
    python3 snapshot.py --index XU030 --sort pe --format md          # BIST 30, fast columns
    python3 snapshot.py --index BIST100 --full --format csv --out bist100.csv

  Tracking over time (opt-in, writes to ~/.stock-snapshot/history):
    python3 snapshot.py THYAO --track                    # save this run
    python3 snapshot.py THYAO --changes 7 --track        # what changed vs >= 7 days ago

Formats: json (default, for agents), md, csv, html.
Optional env vars: SEC_USER_AGENT, EVDS_API_KEY, FRED_API_KEY, STOCK_SNAPSHOT_HOME,
STOCK_SNAPSHOT_NO_CACHE=1. Standard library only (Python 3.8+).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from snaplib import __version__, core, history, http, render  # noqa: E402
from snaplib.sources import borsa_istanbul, tradingview  # noqa: E402

SECTIONS = ("quote", "history", "financials", "quarterly", "dividends", "disclosures", "macro")
SCREEN_SECTIONS = {"quote", "history"}
MAX_SINGLE, MAX_SCREEN = 10, 120


def read_watchlist(path):
    out = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.split("#", 1)[0]
            out += [t.strip() for t in line.replace(";", ",").replace("\t", ",").replace(" ", ",").split(",") if t.strip()]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="BIST + US stock snapshot (educational, not advice)")
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--market", choices=("bist", "us"), default="bist")
    ap.add_argument("--watchlist", help="text file with tickers (one per line or comma-separated, # comments)")
    ap.add_argument("--index", help="BIST index code: XU030 / BIST30, XU050, XU100 / BIST100, XBANK ...")
    ap.add_argument("--full", action="store_true", help="screens: fetch all sections (slower)")
    ap.add_argument("--sort", choices=sorted(render.SORT_KEYS), help="sort the comparison table")
    ap.add_argument("--format", choices=("json", "md", "csv", "html"), default="json")
    ap.add_argument("--lang", choices=("en", "tr"), default="en", help="disclaimer language in md/html")
    ap.add_argument("--out", help="write to this file instead of stdout")
    ap.add_argument("--only", help="comma-separated sections: " + ",".join(SECTIONS))
    ap.add_argument("--track", action="store_true", help="save a compact record of this run")
    ap.add_argument("--changes", type=int, metavar="DAYS", help="show changes vs a saved record >= DAYS old")
    ap.add_argument("--history-dir", help="folder for tracking records (default ~/.stock-snapshot/history)")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--version", action="version", version=__version__)
    a = ap.parse_args(argv)

    if a.no_cache:
        http.set_cache(False)
    tickers, screen, screen_name = list(a.tickers), False, None
    if a.watchlist:
        tickers += read_watchlist(a.watchlist)
        screen = True
    if a.index:
        try:
            screen_name, members = borsa_istanbul.constituents(a.index)
        except http.FetchError as e:
            ap.error(f"could not load index {a.index}: {e}")
        tickers += [f"BIST:{t}" for t in members]
        screen = True
    tickers = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
    if not tickers:
        ap.error("give tickers, --watchlist or --index")
    cap = MAX_SCREEN if screen else MAX_SINGLE
    if len(tickers) > cap:
        print(f"note: only the first {cap} tickers were processed", file=sys.stderr)
        tickers = tickers[:cap]

    sections = None
    if a.only:
        sections = {x.strip() for x in a.only.split(",") if x.strip()}
        bad = sections - set(SECTIONS)
        if bad:
            ap.error(f"unknown section(s): {', '.join(sorted(bad))}")
        sections.add("quote")
    elif screen and len(tickers) > MAX_SINGLE and not a.full:
        sections = set(SCREEN_SECTIONS)
        print("note: screen mode fetches quote + price history only; add --full for statements", file=sys.stderr)

    tradingview.reset()
    try:  # one batch call for all BIST tickers; only an optimisation
        parsed = [core.parse_ticker(t, a.market) for t in tickers]
        tradingview.prefetch("bist", [sym for m, _, sym in parsed if m == "bist"])
    except Exception:  # noqa: BLE001 - each ticker is still fetched on its own below
        pass

    macro_cache, snaps = {}, []
    for t in tickers:
        try:
            s = core.build(t, a.market, macro_cache=macro_cache, sections=sections)
        except ValueError as e:
            s = {"input": t, "error": str(e)}
        if a.changes is not None and not s.get("error"):
            s["changes"] = history.changes_for(s, a.changes, a.history_dir)
        if a.track and not s.get("error"):
            try:
                history.save(s, a.history_dir)
            except OSError as e:
                print(f"note: could not save history for {t}: {e}", file=sys.stderr)
        snaps.append(s)

    cards = not (screen and len(snaps) > MAX_SINGLE)
    title = None
    if screen_name:
        title = f"{screen_name} ({len([s for s in snaps if not s.get('error')])} stocks)"
    if a.format == "json":
        text = json.dumps(snaps, ensure_ascii=False, indent=2)
    elif a.format == "md":
        text = render.markdown(snaps, a.lang, sort=a.sort, cards=cards)
    elif a.format == "csv":
        text = render.to_csv(snaps, sort=a.sort)
    else:
        text = render.to_html(snaps, a.lang, sort=a.sort, cards=cards)
    if title and a.format in ("md", "html"):
        text = text.replace("## Comparison", f"## {title}", 1).replace("<h2>Comparison</h2>", f"<h2>{title}</h2>", 1)

    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        print(f"wrote {a.out}", file=sys.stderr)
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
