"""Small numeric and text helpers."""
import math
import re
import unicodedata
from datetime import datetime, timezone


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def num(v):
    """Parse to float; None for missing, non-numeric, NaN or infinite values."""
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def r2(v):
    return None if v is None else round(v, 2)


def median(values):
    a = sorted(v for v in values if v is not None)
    if not a:
        return None
    m = len(a) // 2
    return a[m] if len(a) % 2 else (a[m - 1] + a[m]) / 2


def pct_change(new, old):
    """Percent change; None when the base is missing, zero or negative."""
    if new is None or old is None or old <= 0:
        return None
    return (new / old - 1) * 100


def safe_div(a, b):
    if a is None or b is None or b == 0:
        return None
    return a / b


_ROMAN_PREFIX = re.compile(r"^(?:[ivxlc]+|\d+|[a-z])[.)]\s+")


def norm_label(text):
    """Normalize a Turkish/English statement label for matching.

    Removes accents (ş->s, ı->i, İ->i ...), lowercases, drops a leading
    'XVI. ' / '1. ' style prefix and a trailing '(...)', collapses spaces.
    """
    if not text:
        return ""
    t = str(text).replace("ı", "i").replace("İ", "I")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower().strip()
    t = _ROMAN_PREFIX.sub("", t)
    t = re.sub(r"\s*\([^)]*\)\s*$", "", t)
    return re.sub(r"\s+", " ", t).strip()
