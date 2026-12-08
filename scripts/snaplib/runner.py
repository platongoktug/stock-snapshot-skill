"""Shared run logic for the command line (snapshot.py) and the local app (app.py)."""
import sys

from . import core, history, http
from .sources import borsa_istanbul, tradingview

SECTIONS = ("quote", "history", "financials", "quarterly", "dividends", "disclosures", "macro")
SCREEN_SECTIONS = {"quote", "history"}
MAX_SINGLE, MAX_SCREEN = 10, 120


def parse_list(text):
    """Tickers from free text: commas, spaces, tabs, semicolons, new lines; '#' starts a comment."""
    out = []
    for line in str(text or "").splitlines():
        line = line.split("#", 1)[0]
        for sep in (";", "\t", " "):
            line = line.replace(sep, ",")
        out += [t.strip() for t in line.split(",") if t.strip()]
    return out


def read_watchlist(path):
    with open(path, encoding="utf-8-sig") as fh:
        return parse_list(fh.read())


class Plan:
    def __init__(self, tickers, screen, screen_name, sections, notes):
        self.tickers, self.screen, self.screen_name = tickers, screen, screen_name
        self.sections, self.notes = sections, notes


def plan(tickers=(), watchlist=None, index=None, only=None, full=False):
    """Resolve the ticker list and sections. Raises ValueError with a readable message."""
    tickers, notes = list(tickers), []
    screen, screen_name = False, None
    if watchlist:
        tickers += read_watchlist(watchlist) if isinstance(watchlist, str) else list(watchlist)
        screen = True
    if index:
        try:
            screen_name, members = borsa_istanbul.constituents(index)
        except http.FetchError as e:
            raise ValueError(f"could not load index {index}: {e}")
        tickers += [f"BIST:{t}" for t in members]
        screen = True
    tickers = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
    if not tickers:
        raise ValueError("give tickers, a watchlist or an index")
    cap = MAX_SCREEN if screen else MAX_SINGLE
    if len(tickers) > cap:
        notes.append(f"only the first {cap} tickers were processed")
        tickers = tickers[:cap]
    sections = None
    if only:
        sections = {x.strip() for x in only if x.strip()} if not isinstance(only, str) \
            else {x.strip() for x in only.split(",") if x.strip()}
        bad = sections - set(SECTIONS)
        if bad:
            raise ValueError(f"unknown section(s): {', '.join(sorted(bad))}")
        sections.add("quote")
    elif screen and len(tickers) > MAX_SINGLE and not full:
        sections = set(SCREEN_SECTIONS)
        notes.append("screen mode fetches quote + price history only; use full mode for statements")
    return Plan(tickers, screen, screen_name, sections, notes)


def run(p, market="bist", track=False, changes=None, history_dir=None, progress=None):
    """Build snapshots for a Plan. `progress(i, n, ticker)` is called before each ticker."""
    tradingview.reset()
    try:  # one batch call for all BIST tickers; only an optimisation
        parsed = [core.parse_ticker(t, market) for t in p.tickers]
        tradingview.prefetch("bist", [sym for m, _, sym in parsed if m == "bist"])
    except Exception:  # noqa: BLE001 - each ticker is still fetched on its own
        pass
    macro_cache, snaps = {}, []
    for i, t in enumerate(p.tickers):
        if progress:
            progress(i, len(p.tickers), t)
        try:
            s = core.build(t, market, macro_cache=macro_cache, sections=p.sections)
        except ValueError as e:
            s = {"input": t, "error": str(e)}
        if changes is not None and not s.get("error"):
            s["changes"] = history.changes_for(s, changes, history_dir)
        if track and not s.get("error"):
            try:
                history.save(s, history_dir)
            except OSError as e:
                print(f"note: could not save history for {t}: {e}", file=sys.stderr)
        snaps.append(s)
    return snaps


def title_for(p, snaps):
    if not p.screen_name:
        return None
    return f"{p.screen_name} ({len([s for s in snaps if not s.get('error')])} stocks)"


def show_cards(p, snaps):
    return not (p.screen and len(snaps) > MAX_SINGLE)
