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

  Point-and-click: python3 app.py (opens a local page in the browser).

Formats: json (default, for agents), md, csv, html.
Optional env vars: SEC_USER_AGENT, EVDS_API_KEY, FRED_API_KEY, STOCK_SNAPSHOT_HOME,
STOCK_SNAPSHOT_NO_CACHE=1. Standard library only (Python 3.8+).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from snaplib import __version__, http, render, runner  # noqa: E402

SECTIONS = runner.SECTIONS
read_watchlist = runner.read_watchlist  # kept for callers and tests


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
    try:
        p = runner.plan(a.tickers, a.watchlist, a.index, a.only, a.full)
    except ValueError as e:
        ap.error(str(e))
    except OSError as e:
        ap.error(f"could not read watchlist: {e}")
    for n in p.notes:
        print(f"note: {n}", file=sys.stderr)

    snaps = runner.run(p, a.market, a.track, a.changes, a.history_dir)
    cards, title = runner.show_cards(p, snaps), runner.title_for(p, snaps)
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
