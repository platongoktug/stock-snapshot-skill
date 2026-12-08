"""HTTP helpers with a small on-disk cache, timeouts and one retry.

Cache: JSON files in <system temp>/stock-snapshot-cache, keyed by a hash of the
request. Disable with --no-cache or STOCK_SNAPSHOT_NO_CACHE=1.
"""
import gzip
import hashlib
import json
import os
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36")
CACHE_DIR = os.path.join(tempfile.gettempdir(), "stock-snapshot-cache")
CACHE_ENABLED = os.environ.get("STOCK_SNAPSHOT_NO_CACHE", "") not in ("1", "true", "yes")
TIMEOUT = 25

# TTLs in seconds
TTL_QUOTE = 15 * 60
TTL_DAILY = 6 * 3600
TTL_FILINGS = 24 * 3600
TTL_STATIC = 7 * 24 * 3600


class FetchError(Exception):
    pass


def set_cache(enabled):
    global CACHE_ENABLED
    CACHE_ENABLED = bool(enabled)


def _cache_path(key):
    return os.path.join(CACHE_DIR, hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".json")


def _cache_get(key, ttl):
    if not CACHE_ENABLED or not ttl:
        return None
    p = _cache_path(key)
    try:
        if time.time() - os.path.getmtime(p) > ttl:
            return None
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)["body"]
    except (OSError, ValueError, KeyError):
        return None


def _cache_set(key, body):
    if not CACHE_ENABLED:
        return
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        tmp = _cache_path(key) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"body": body}, f)
        os.replace(tmp, _cache_path(key))
    except OSError:
        pass  # cache is best-effort


def request(url, *, method="GET", params=None, data=None, json_body=None, headers=None,
            ttl=0, raw_path=False):
    """Return the response body as text. Raises FetchError on failure.

    raw_path=True appends `params` as given (no '?'), for APIs with path-style queries.
    """
    if params:
        if raw_path:
            url = url + "&".join(f"{k}={v}" for k, v in params)
        else:
            url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    body = None
    hdrs = {"User-Agent": BROWSER_UA, "Accept": "*/*", "Accept-Encoding": "gzip"}
    if json_body is not None:
        body = json.dumps(json_body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    elif data is not None:
        body = data.encode("utf-8") if isinstance(data, str) else data
    if headers:
        hdrs.update(headers)

    secret_free_headers = {k: v for k, v in hdrs.items() if k.lower() not in ("key", "authorization")}
    cache_key = json.dumps([method, url, body.decode("utf-8") if body else "", secret_free_headers],
                           sort_keys=True)
    cached = _cache_get(cache_key, ttl)
    if cached is not None:
        return cached

    last = None
    for attempt in range(2):
        req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                text = raw.decode(resp.headers.get_content_charset() or "utf-8", errors="replace")
                if ttl:
                    _cache_set(cache_key, text)
                return text
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code not in (429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = f"{type(e).__name__}: {getattr(e, 'reason', e)}"
        if attempt == 0:
            time.sleep(1.5)
    host = urllib.parse.urlparse(url).netloc
    raise FetchError(f"{host}: {last}")


def get_json(url, **kw):
    text = request(url, **kw)
    try:
        return json.loads(text)
    except ValueError as e:
        raise FetchError(f"invalid JSON from {urllib.parse.urlparse(url).netloc}: {e}")


def post_json(url, payload, **kw):
    return get_json(url, method="POST", json_body=payload, **kw)
