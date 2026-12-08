"""Borsa Istanbul (official, public, no key): index constituents from the daily CSV that
Borsa Istanbul publishes on its website (hisse_endeks_ds.csv)."""
import csv
import io

from .. import http

NAME = "Borsa İstanbul index list"
URL = "https://www.borsaistanbul.com/datum/hisse_endeks_ds.csv"
ALIASES = {"BIST30": "XU030", "BIST50": "XU050", "BIST100": "XU100", "BISTTUM": "XUTUM",
           "BIST-30": "XU030", "BIST-50": "XU050", "BIST-100": "XU100"}


def normalize(code):
    c = code.strip().upper().replace(" ", "")
    return ALIASES.get(c, c)


def parse(text):
    """{index_code: [tickers]} from the semicolon-separated CSV."""
    rows = list(csv.reader(io.StringIO(text), delimiter=";"))
    if not rows:
        return {}
    head = [h.strip().upper() for h in rows[0]]
    try:
        i_idx, i_sym = head.index("ENDEKS KODU"), head.index("BILESEN KODU")
    except ValueError:
        raise http.FetchError("Borsa İstanbul CSV: unexpected columns")
    out = {}
    for r in rows[1:]:
        if len(r) <= max(i_idx, i_sym):
            continue
        idx, sym = r[i_idx].strip().upper(), r[i_sym].strip().upper()
        if not idx or not sym or idx == "INDEX CODE" or sym.startswith("CONSTITUENT"):
            continue  # second header row in English
        idx = idx.split(".")[0]
        sym = sym[:-2] if sym.endswith(".E") else sym
        lst = out.setdefault(idx, [])
        if sym not in lst:
            lst.append(sym)
    return out


def constituents(code):
    code = normalize(code)
    data = parse(http.request(URL, ttl=http.TTL_DAILY))
    if code not in data:
        known = ", ".join(sorted(k for k in data if k.startswith("XU"))[:12])
        raise http.FetchError(f"index {code} not found (examples: {known})")
    return code, data[code]
