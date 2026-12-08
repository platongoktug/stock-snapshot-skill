#!/usr/bin/env python3
"""Point-and-click front end: a small local web page for the stock snapshot.

    python3 app.py            # opens http://127.0.0.1:<port>/ in your browser
    python3 app.py --window   # own app window (Edge/Chrome app mode); stops when it is closed
    python3 app.py --port 8765 --no-browser

Runs only on this computer (bound to 127.0.0.1). Close the window (or press Ctrl+C)
to stop it. Standard library only.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from snaplib import __version__, history, render, runner  # noqa: E402

APP_ID = "stock-snapshot"
ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "icon.png")
ICON_LINK = '<link rel="icon" href="/icon.png">'
PORTS = list(range(8765, 8785))
IDLE_SECONDS = 25  # window mode: stop this long after the last open page went away


class Activity:
    """Heartbeats from open pages and requests in progress, for the window-mode auto stop."""

    def __init__(self):
        self.lock = threading.Lock()
        self.last_ping = None
        self.busy = 0

    def ping(self):
        with self.lock:
            self.last_ping = time.monotonic()

    def start(self):
        with self.lock:
            self.busy += 1

    def end(self):
        with self.lock:
            self.busy -= 1
            self.last_ping = time.monotonic()

    def idle_for(self):
        with self.lock:
            if self.busy or self.last_ping is None:
                return 0
            return time.monotonic() - self.last_ping


ACTIVITY = Activity()
HEARTBEAT_JS = ("<script>(function(){function p(){fetch('/ping',{method:'POST',keepalive:true}).catch(function(){})}"
                "p();setInterval(p,5000);})();</script>")

TICKER_RE = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,11}(:[A-Z0-9.\-]{1,12})?$")
RUN_LOCK = threading.Lock()

T = {
    "tr": {
        "title": "Hisse Özeti", "sub": "BIST ve ABD hisseleri için kaynaklı, kural tabanlı özet",
        "disclaimer": "Eğitim amaçlıdır; yatırım tavsiyesi değildir, al-sat-tut önerisi içermez.",
        "tab_stock": "Hisse", "tab_index": "Endeks taraması", "tab_list": "İzleme listesi",
        "tickers": "Hisse kodları", "tickers_ph": "THYAO ASELS  ·  ABD için: AAPL MSFT",
        "tickers_help": "Boşluk veya virgülle ayır. En fazla 10 hisse. Karışık liste için NASDAQ:AAPL yaz.",
        "market": "Piyasa", "bist": "Borsa İstanbul", "us": "ABD (NYSE / NASDAQ)",
        "index": "Endeks", "full": "Mali tabloları da getir (yavaş: BIST 100 için birkaç dakika)",
        "list": "Listem", "list_help": "Her satıra bir hisse. # ile not ekleyebilirsin. Liste bu bilgisayarda saklanır.",
        "sort": "Tabloyu sırala", "sort_none": "Sıralama yok",
        "track": "Bu çalıştırmayı kaydet ve öncekiyle karşılaştır", "days": "gün önceki kayıtla",
        "go": "Raporu oluştur", "busy": "Veriler alınıyor…", "busy_long": "Veriler alınıyor… Endeks taramaları 15–60 saniye sürebilir.",
        "quit": "Uygulamayı kapat", "bye": "Uygulama kapatıldı. Bu sekmeyi kapatabilirsin.",
        "back": "← Yeni arama", "save": "Raporu kaydet (HTML)", "err": "Düzeltilmesi gereken bir şey var",
        "bad": "Geçersiz hisse kodu", "empty": "En az bir hisse kodu yaz.",
        "keys": "İsteğe bağlı anahtarlar", "evds_on": "TCMB EVDS anahtarı bulundu: reel büyüme hesaplanır.",
        "evds_off": "TCMB EVDS anahtarı yok: BIST için enflasyondan arındırılmış büyüme gösterilmez.",
        "sorts": {"mcap": "Piyasa değeri", "pe": "F/K", "pb": "PD/DD", "roe": "Özsermaye kârlılığı",
                  "margin": "Net kâr marjı", "de": "Borç/özsermaye", "return": "1 yıllık getiri",
                  "volatility": "Oynaklık", "score": "Kural puanı", "ticker": "Hisse kodu"},
    },
    "en": {
        "title": "Stock Snapshot", "sub": "Sourced, rule-based snapshots of BIST and US stocks",
        "disclaimer": "Educational only; not investment advice and no buy, sell or hold recommendation.",
        "tab_stock": "Stocks", "tab_index": "Index screen", "tab_list": "Watchlist",
        "tickers": "Tickers", "tickers_ph": "THYAO ASELS  ·  US: AAPL MSFT",
        "tickers_help": "Separate with spaces or commas. Up to 10. For a mixed list write NASDAQ:AAPL.",
        "market": "Market", "bist": "Borsa Istanbul", "us": "US (NYSE / NASDAQ)",
        "index": "Index", "full": "Also fetch statements (slow: a few minutes for BIST 100)",
        "list": "My list", "list_help": "One ticker per line, # for notes. The list is kept on this computer.",
        "sort": "Sort the table", "sort_none": "No sorting",
        "track": "Save this run and compare with an earlier one", "days": "days ago or older",
        "go": "Build report", "busy": "Fetching data…", "busy_long": "Fetching data… Index screens can take 15–60 seconds.",
        "quit": "Close the app", "bye": "The app has stopped. You can close this tab.",
        "back": "← New search", "save": "Save report (HTML)", "err": "Something needs fixing",
        "bad": "Invalid ticker", "empty": "Enter at least one ticker.",
        "keys": "Optional keys", "evds_on": "TCMB EVDS key found: real growth is computed.",
        "evds_off": "No TCMB EVDS key: inflation-adjusted growth is not shown for BIST.",
        "sorts": {"mcap": "Market cap", "pe": "P/E", "pb": "P/B", "roe": "ROE", "margin": "Net margin",
                  "de": "Debt/equity", "return": "1-year return", "volatility": "Volatility",
                  "score": "Rule score", "ticker": "Ticker"},
    },
}

STYLE = """
:root{--bg:#f7f7f5;--card:#fff;--ink:#1a1a1a;--muted:#6b6b6b;--line:#e4e4e0;--accent:#257de0;--accent-ink:#fff;--warn:#9a5b00;--err:#b42318}
@media (prefers-color-scheme:dark){:root{--bg:#161616;--card:#1f1f1f;--ink:#ededed;--muted:#a0a0a0;--line:#333;--accent:#338ced;--accent-ink:#fff;--warn:#e0a34a;--err:#f2867c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:760px;margin:0 auto;padding:40px 20px 60px}
h1{font-size:26px;font-weight:600;margin:0 0 4px}.sub{color:var(--muted);margin:0 0 28px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px}
.tabs{display:flex;gap:6px;background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:4px;margin-bottom:20px}
.tabs input{display:none}.tabs label{flex:1;text-align:center;padding:8px 6px;border-radius:7px;cursor:pointer;color:var(--muted);font-weight:500}
.tabs input:checked+label{background:var(--card);color:var(--ink);box-shadow:0 0 0 1px var(--line)}
.pane{display:none}#m-stock:checked~.panes .p-stock,#m-index:checked~.panes .p-index,#m-list:checked~.panes .p-list{display:block}
.field{margin-bottom:16px}.field>label,.lbl{display:block;font-weight:500;margin-bottom:6px}
input[type=text],select,textarea,input[type=number]{width:100%;font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px}
input[type=number]{width:80px;padding:6px 8px}
textarea{min-height:150px;font-family:ui-monospace,Consolas,monospace;font-size:14px}
input:focus,select:focus,textarea:focus{outline:2px solid var(--accent);outline-offset:1px;border-color:transparent}
.help{color:var(--muted);font-size:13px;margin-top:6px}
.seg{display:flex;gap:16px;flex-wrap:wrap}.seg label,.check{display:flex;align-items:center;gap:8px;cursor:pointer}
.row{display:flex;gap:16px;flex-wrap:wrap;align-items:flex-end;border-top:1px solid var(--line);padding-top:16px;margin-top:4px}
.row .field{flex:1;min-width:200px;margin-bottom:0}
button{font:inherit;font-weight:600;border:0;border-radius:9px;padding:12px 18px;cursor:pointer}
.go{background:var(--accent);color:var(--accent-ink);width:100%;margin-top:20px;font-size:16px}
.go[disabled]{opacity:.6;cursor:wait}
.ghost{background:transparent;color:var(--muted);border:1px solid var(--line);padding:8px 14px;font-weight:500}
.foot{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:18px;color:var(--muted);font-size:13px;flex-wrap:wrap}
a{color:var(--accent)}
.err{border:1px solid var(--err);color:var(--err);border-radius:10px;padding:10px 14px;margin-bottom:16px}
.note{color:var(--warn);font-size:13px}
.bar{position:sticky;top:0;z-index:5;display:flex;gap:10px;align-items:center;justify-content:space-between;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;font:14px system-ui,sans-serif}
.bar a,.bar button{color:var(--ink);text-decoration:none;font-weight:500}
.bar button{background:var(--card);border:1px solid var(--line);padding:7px 12px;border-radius:8px}
"""


def js(text):
    """A JavaScript string literal that is safe inside a <script> block."""
    return json.dumps(text).replace("</", "<\\/")


def tr(lang):
    return T.get(lang, T["tr"])


def watchlist_path():
    return os.path.join(os.path.dirname(history.default_dir()), "watchlist.txt")


def load_watchlist():
    try:
        with open(watchlist_path(), encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return "# Örnek liste / sample list\nTHYAO\nASELS\nBIMAS\nNASDAQ:AAPL\n"


def save_watchlist(text):
    os.makedirs(os.path.dirname(watchlist_path()), exist_ok=True)
    with open(watchlist_path(), "w", encoding="utf-8") as fh:
        fh.write(text)


def form_page(lang="tr", values=None, error=None):
    t, v, e = tr(lang), values or {}, html.escape
    mode = v.get("mode", "stock")
    market = v.get("market", "bist")
    idx = v.get("index", "XU030")
    sort = v.get("sort", "")
    other = "en" if lang == "tr" else "tr"
    evds = t["evds_on"] if os.environ.get("EVDS_API_KEY", "").strip() else t["evds_off"]
    opts = "".join(f'<option value="{k}"{" selected" if sort == k else ""}>{e(lbl)}</option>'
                   for k, lbl in t["sorts"].items())
    idx_opts = "".join(f'<option value="{c}"{" selected" if idx == c else ""}>{n}</option>'
                       for c, n in (("XU030", "BIST 30"), ("XU050", "BIST 50"), ("XU100", "BIST 100"),
                                    ("XBANK", "BIST Banka"), ("XUSIN", "BIST Sınai")))
    chk = lambda name: " checked" if v.get(name) else ""
    err_html = f'<div class="err"><strong>{e(t["err"])}:</strong> {e(error)}</div>' if error else ""
    return f"""<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(t['title'])}</title>{ICON_LINK}
<style>{STYLE}</style></head><body><main>
<h1>{e(t['title'])}</h1><p class="sub">{e(t['sub'])}</p>
<form class="card" method="post" action="/report?lang={lang}" id="f">
{err_html}
<input type="radio" name="mode" value="stock" id="m-stock"{" checked" if mode == "stock" else ""} hidden>
<input type="radio" name="mode" value="index" id="m-index"{" checked" if mode == "index" else ""} hidden>
<input type="radio" name="mode" value="list" id="m-list"{" checked" if mode == "list" else ""} hidden>
<div class="tabs" role="tablist">
 <input type="radio" name="_t" id="t1" {"checked" if mode == "stock" else ""}><label for="t1" onclick="pick('stock')">{e(t['tab_stock'])}</label>
 <input type="radio" name="_t" id="t2" {"checked" if mode == "index" else ""}><label for="t2" onclick="pick('index')">{e(t['tab_index'])}</label>
 <input type="radio" name="_t" id="t3" {"checked" if mode == "list" else ""}><label for="t3" onclick="pick('list')">{e(t['tab_list'])}</label>
</div>
<div class="panes">
 <div class="pane p-stock">
  <div class="field"><label for="tk">{e(t['tickers'])}</label>
   <input type="text" id="tk" name="tickers" value="{e(v.get('tickers', ''))}" placeholder="{e(t['tickers_ph'])}" autocomplete="off" autofocus>
   <div class="help">{e(t['tickers_help'])}</div></div>
  <div class="field"><span class="lbl">{e(t['market'])}</span><div class="seg">
   <label><input type="radio" name="market" value="bist"{" checked" if market == "bist" else ""}> {e(t['bist'])}</label>
   <label><input type="radio" name="market" value="us"{" checked" if market == "us" else ""}> {e(t['us'])}</label></div></div>
 </div>
 <div class="pane p-index">
  <div class="field"><label for="ix">{e(t['index'])}</label><select id="ix" name="index">{idx_opts}</select></div>
  <label class="check field"><input type="checkbox" name="full" value="1"{chk('full')}> {e(t['full'])}</label>
 </div>
 <div class="pane p-list">
  <div class="field"><label for="wl">{e(t['list'])}</label>
   <textarea id="wl" name="watchlist" spellcheck="false">{e(v.get('watchlist') or load_watchlist())}</textarea>
   <div class="help">{e(t['list_help'])}</div></div>
 </div>
</div>
<div class="row">
 <div class="field"><label for="so">{e(t['sort'])}</label><select id="so" name="sort"><option value="">{e(t['sort_none'])}</option>{opts}</select></div>
 <div class="field"><label class="check"><input type="checkbox" name="track" value="1"{chk('track')}> {e(t['track'])}</label>
  <div class="help" style="display:flex;gap:8px;align-items:center"><input type="number" name="days" min="0" max="3650" value="{e(str(v.get('days', 7)))}"> {e(t['days'])}</div></div>
</div>
<button class="go" id="go" type="submit">{e(t['go'])}</button>
</form>
<div class="foot"><span>{e(t['disclaimer'])}<br><span class="note">{e(evds)}</span></span>
<span><a href="/?lang={other}">{'English' if lang == 'tr' else 'Türkçe'}</a> &nbsp;
<button class="ghost" onclick="quitApp()">{e(t['quit'])}</button></span></div>
<p class="help">v{__version__}</p>
</main><script>
function pick(m){{document.getElementById('m-'+m).checked=true}}
document.getElementById('f').addEventListener('submit',function(){{
 var b=document.getElementById('go'),m=document.querySelector('input[name=mode]:checked').value;
 b.disabled=true;b.textContent=m==='stock'?{js(t['busy'])}:{js(t['busy_long'])};}});
function quitApp(){{fetch('/quit',{{method:'POST'}}).finally(function(){{document.body.innerHTML='<main><p>'+{js(t['bye'])}+'</p></main>';setTimeout(function(){{window.close()}},300)}})}}
window.addEventListener('pageshow',function(){{var b=document.getElementById('go');b.disabled=false;b.textContent={js(t['go'])}}});
</script>{HEARTBEAT_JS}</body></html>"""


def report_page(snaps, p, lang, sort):
    t = tr(lang)
    page = render.to_html(snaps, lang, sort=sort, cards=runner.show_cards(p, snaps),
                          title=runner.title_for(p, snaps))
    notes = "".join(f"<p><em>{html.escape(n)}</em></p>" for n in p.notes)
    bar = (f'<div class="bar"><a href="/?lang={lang}">{html.escape(t["back"])}</a>'
           f'<button onclick="saveReport()">{html.escape(t["save"])}</button></div>'
           "<style>.bar{position:sticky;top:0;z-index:5;display:flex;justify-content:space-between;"
           "align-items:center;background:var(--bg2);border-bottom:1px solid var(--grid);padding:10px 0;"
           "margin-bottom:8px}.bar a{color:var(--ink);text-decoration:none;font-weight:500}"
           ".bar button{font:inherit;background:transparent;color:var(--ink);border:1px solid var(--grid);"
           "padding:6px 12px;border-radius:8px;cursor:pointer}</style>")
    script = ("<script>function saveReport(){var c=document.documentElement.cloneNode(true);"
              "var b=c.querySelector('.bar');if(b)b.remove();c.querySelectorAll('script').forEach(function(s){s.remove()});"
              "var blob=new Blob(['<!DOCTYPE html>'+c.outerHTML],{type:'text/html'});var a=document.createElement('a');"
              "a.href=URL.createObjectURL(blob);a.download='stock-snapshot-'+new Date().toISOString().slice(0,10)+'.html';"
              "a.click();}</script>")
    page = page.replace("</head>", ICON_LINK + "</head>", 1)
    return page.replace("<body>", "<body>" + bar + notes, 1).replace("</body>", script + HEARTBEAT_JS + "</body>", 1)


def collect(form):
    """Validate the posted form. Returns (plan, options) or raises ValueError (message for the user)."""
    g = lambda k, d="": (form.get(k) or [d])[0]
    mode = g("mode", "stock")
    if mode not in ("stock", "index", "list"):
        mode = "stock"
    market = g("market", "bist") if g("market", "bist") in ("bist", "us") else "bist"
    sort = g("sort") if g("sort") in render.SORT_KEYS else None
    track = g("track") == "1"
    try:
        days = max(0, min(3650, int(g("days", "7") or 7)))
    except ValueError:
        days = 7
    values = {"mode": mode, "market": market, "sort": sort or "", "track": track, "days": days,
              "tickers": g("tickers")[:300], "index": g("index", "XU030"), "full": g("full") == "1",
              "watchlist": g("watchlist")[:5000]}
    if mode == "stock":
        tickers = [x.upper() for x in runner.parse_list(values["tickers"])]
        if not tickers:
            raise ValueError("empty", values)
        bad = [x for x in tickers if not TICKER_RE.match(x)]
        if bad:
            raise ValueError("bad:" + ", ".join(bad[:5]), values)
        p = runner.plan(tickers)
    elif mode == "index":
        code = values["index"].upper()
        if not re.match(r"^[A-Z0-9]{3,8}$", code):
            raise ValueError("bad:" + code, values)
        p = runner.plan(index=code, full=values["full"])
    else:
        tickers = [x.upper() for x in runner.parse_list(values["watchlist"])]
        bad = [x for x in tickers if not TICKER_RE.match(x)]
        if bad:
            raise ValueError("bad:" + ", ".join(bad[:5]), values)
        if not tickers:
            raise ValueError("empty", values)
        save_watchlist(values["watchlist"])
        p = runner.plan(watchlist=tickers)
    return p, values


class Handler(BaseHTTPRequestHandler):
    server_version = "StockSnapshot/" + __version__

    def log_message(self, fmt, *args):  # quiet console
        pass

    def _local(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        origin = self.headers.get("Origin")
        ok_host = host in ("127.0.0.1", "localhost")
        ok_origin = origin is None or urlparse(origin).hostname in ("127.0.0.1", "localhost")
        return ok_host and ok_origin

    def _send(self, body, status=200, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self._local():
            return self._send("Forbidden", 403, "text/plain")
        u = urlparse(self.path)
        lang = (parse_qs(u.query).get("lang") or ["tr"])[0]
        if u.path == "/":
            return self._send(form_page(lang if lang in T else "tr"))
        if u.path == "/health":
            return self._send(APP_ID, 200, "text/plain")
        if u.path in ("/icon.png", "/favicon.ico"):
            try:
                with open(ICON, "rb") as fh:
                    data = fh.read()
            except OSError:
                return self._send("Not found", 404, "text/plain")
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        return self._send("Not found", 404, "text/plain")

    def do_POST(self):
        if not self._local():
            return self._send("Forbidden", 403, "text/plain")
        u = urlparse(self.path)
        if u.path == "/ping":
            ACTIVITY.ping()
            return self._send("", 204, "text/plain")
        if u.path == "/quit":
            self._send("bye", 200, "text/plain")
            _forget_port(self.server.server_address[1])
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if u.path != "/report":
            return self._send("Not found", 404, "text/plain")
        lang = (parse_qs(u.query).get("lang") or ["tr"])[0]
        lang = lang if lang in T else "tr"
        n = min(int(self.headers.get("Content-Length") or 0), 20000)
        form = parse_qs(self.rfile.read(n).decode("utf-8", "replace"))
        t = tr(lang)
        try:
            p, values = collect(form)
        except ValueError as e:
            msg, values = (e.args + ({},))[:2] if len(e.args) > 1 else (str(e), {})
            text = t["empty"] if msg == "empty" else (f"{t['bad']}: {msg[4:]}" if str(msg).startswith("bad:") else str(msg))
            return self._send(form_page(lang, values, text), 400)
        log(f"  {len(p.tickers)} stock(s): {', '.join(p.tickers[:8])}{' …' if len(p.tickers) > 8 else ''}")
        ACTIVITY.start()
        try:
            with RUN_LOCK:
                snaps = runner.run(p, values["market"], track=values["track"],
                                   changes=values["days"] if values["track"] else None)
            return self._send(report_page(snaps, p, lang, values["sort"] or None))
        finally:
            ACTIVITY.end()


def log(msg):
    """Print when there is a console (pythonw has none)."""
    try:
        if sys.stdout:
            print(msg, flush=True)
    except (OSError, ValueError):
        pass


def _instance_file():
    return os.path.join(os.path.dirname(history.default_dir()), "app.port")


def _remember_port(port):
    try:
        os.makedirs(os.path.dirname(_instance_file()), exist_ok=True)
        with open(_instance_file(), "w", encoding="utf-8") as fh:
            fh.write(str(port))
    except OSError:
        pass


def _forget_port(port):
    try:
        with open(_instance_file(), encoding="utf-8") as fh:
            current = fh.read().strip()
        if current == str(port):  # close first: Windows cannot delete an open file
            os.remove(_instance_file())
    except OSError:
        pass


def running_instance():
    """URL of an app already running on this computer, if any. Only the port the running
    app wrote down is probed (probing a closed port on Windows takes about a second)."""
    try:
        with open(_instance_file(), encoding="utf-8") as fh:
            port = int(fh.read().strip())
    except (OSError, ValueError):
        return None
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1.5) as r:
            if r.read().decode("utf-8", "replace").strip() == APP_ID:
                return f"http://127.0.0.1:{port}/"
    except OSError:
        pass
    return None


def find_app_browser():
    """Edge or Chrome, which can open a page as a standalone app window (--app)."""
    names = ["msedge", "chrome", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
             "microsoft-edge", "microsoft-edge-stable", "brave-browser"]
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    candidates = []
    if sys.platform == "win32":
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                     os.environ.get("LOCALAPPDATA")):
            if base:
                candidates += [os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                               os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")]
    elif sys.platform == "darwin":
        candidates += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                       "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    return next((c for c in candidates if os.path.isfile(c)), None)


def open_window(url):
    """Open the page as an app window when Edge/Chrome is available, else in the browser."""
    exe = find_app_browser()
    if exe:
        profile = os.path.join(os.path.dirname(history.default_dir()), "window-profile")
        args = [exe, f"--app={url}", "--window-size=1240,920", f"--user-data-dir={profile}",
                "--no-first-run", "--no-default-browser-check", "--disable-features=Translate"]
        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
            return "window"
        except OSError:
            pass
    webbrowser.open(url)
    return "browser"


def _watchdog(srv):
    while True:
        time.sleep(3)
        if ACTIVITY.idle_for() > IDLE_SECONDS:
            log("No open window; stopping.")
            _forget_port(srv.server_address[1])
            srv.shutdown()
            return


def serve(port=0, open_browser=True, window=False):
    if window or open_browser:
        existing = running_instance()
        if existing:  # single instance: just show the running one
            open_window(existing) if window else webbrowser.open(existing)
            return existing
    srv = None
    for candidate in ([port] if port else PORTS + [0]):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", candidate), Handler)
            break
        except OSError:
            continue
    if srv is None:
        raise SystemExit("could not open a local port")
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    _remember_port(srv.server_address[1])
    log(f"Stock Snapshot {__version__} is running at {url}")
    log("Close this window (or press Ctrl+C) to stop it.  /  Durdurmak için bu pencereyi kapat.")
    if window:
        threading.Timer(0.4, lambda: open_window(url)).start()
        threading.Thread(target=_watchdog, args=(srv,), daemon=True).start()
    elif open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        _forget_port(srv.server_address[1])
    return url


def main(argv=None):
    ap = argparse.ArgumentParser(description="Local point-and-click page for the stock snapshot")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--window", action="store_true",
                    help="open as an app window and stop automatically when it is closed")
    a = ap.parse_args(argv)
    serve(a.port, not a.no_browser, a.window)


if __name__ == "__main__":
    main()
