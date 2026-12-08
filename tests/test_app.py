"""Offline tests for the local app (app.py): the page, the form, validation and safety checks."""
import http.client as httpc
import os
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.parse import urlencode

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

import app  # noqa: E402
import test_snapshot as T  # noqa: E402
from snaplib import http as snap_http  # noqa: E402

snap_http.set_cache(False)


class TestApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["STOCK_SNAPSHOT_HOME"] = cls.tmp.name
        cls.router = T.Router()
        cls._orig = snap_http.request
        snap_http.request = cls.router
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        snap_http.request = cls._orig
        os.environ.pop("STOCK_SNAPSHOT_HOME", None)
        cls.tmp.cleanup()

    def req(self, method, path, form=None, host=None, origin=None):
        c = httpc.HTTPConnection("127.0.0.1", self.port, timeout=10)
        body = urlencode(form, doseq=True) if form is not None else None
        headers = {"Host": host or f"127.0.0.1:{self.port}"}
        if body is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        if origin:
            headers["Origin"] = origin
        c.request(method, path, body=body, headers=headers)
        r = c.getresponse()
        out = r.status, r.read().decode("utf-8")
        c.close()
        return out

    def test_form_page_tr_and_en(self):
        st, page = self.req("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn("Hisse Özeti", page)
        self.assertIn("yatırım tavsiyesi değildir", page)
        st, page = self.req("GET", "/?lang=en")
        self.assertIn("Stock Snapshot", page)

    def test_stock_report(self):
        st, page = self.req("POST", "/report?lang=tr", {"mode": "stock", "tickers": "thyao, NASDAQ:AAPL",
                                                         "market": "bist", "sort": "pe"})
        self.assertEqual(st, 200)
        self.assertIn("← Yeni arama", page)
        self.assertEqual(page.count("<svg"), 6)
        self.assertIn("Yatırım tavsiyesi değildir", page)

    def test_invalid_ticker_is_rejected(self):
        st, page = self.req("POST", "/report", {"mode": "stock", "tickers": "THYAO <script>"})
        self.assertEqual(st, 400)
        self.assertIn("Geçersiz hisse kodu", page)
        self.assertNotIn("<script>", page.split("</form>")[0].split("<form")[1])
        st, page = self.req("POST", "/report", {"mode": "stock", "tickers": "  "})
        self.assertEqual(st, 400)

    def test_index_screen(self):
        st, page = self.req("POST", "/report?lang=en", {"mode": "index", "index": "XU030"})
        self.assertEqual(st, 200)
        self.assertIn("XU030 (2 stocks)", page)

    def test_watchlist_is_saved(self):
        st, _ = self.req("POST", "/report", {"mode": "list", "watchlist": "# test\nTHYAO\nAKBNK"})
        self.assertEqual(st, 200)
        self.assertIn("AKBNK", app.load_watchlist())

    def test_track_writes_history(self):
        self.req("POST", "/report", {"mode": "stock", "tickers": "THYAO", "track": "1", "days": "0"})
        st, page = self.req("POST", "/report", {"mode": "stock", "tickers": "THYAO", "track": "1", "days": "0"})
        self.assertIn("Şu tarihten beri değişenler", page)
        self.assertTrue(os.listdir(os.path.join(self.tmp.name, "history")))

    def test_foreign_host_or_origin_blocked(self):
        self.assertEqual(self.req("GET", "/", host="evil.example")[0], 403)
        self.assertEqual(self.req("POST", "/report", {"mode": "stock", "tickers": "THYAO"},
                                  origin="https://evil.example")[0], 403)

    def test_report_is_turkish_with_summary(self):
        st, page = self.req("POST", "/report?lang=tr", {"mode": "stock", "tickers": "THYAO"})
        self.assertIn("Temel analiz puanı", page)
        self.assertIn("Tavsiye değildir", page)
        for en in ("Price &amp; valuation", "Financial statements", "Net income", "Sources"):
            self.assertNotIn(en, page)

    def test_health_ping_and_icon(self):
        self.assertEqual(self.req("GET", "/health"), (200, "stock-snapshot"))
        self.assertEqual(self.req("POST", "/ping")[0], 204)
        c = httpc.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", "/icon.png", headers={"Host": f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        self.assertEqual((r.status, r.getheader("Content-Type"), r.read()[:4]), (200, "image/png", b"\x89PNG"))
        c.close()
        st, page = self.req("GET", "/")
        self.assertIn("/ping", page)          # heartbeat keeps the window-mode app alive
        self.assertIn('rel="icon"', page)
        self.assertIn("a{color:var(--accent)}", page)  # language link readable in dark mode

    def test_single_instance_file(self):
        self.assertIsNone(app.running_instance())          # no file yet
        app._remember_port(self.port)
        self.assertEqual(app.running_instance(), f"http://127.0.0.1:{self.port}/")
        app._forget_port(self.port)
        self.assertIsNone(app.running_instance())
        app._remember_port(1)                               # stale file: nothing listens there
        self.assertIsNone(app.running_instance())
        app._forget_port(1)

    def test_idle_tracking(self):
        a = app.Activity()
        self.assertEqual(a.idle_for(), 0)     # never pinged: no auto stop yet
        a.ping()
        a.last_ping -= 60
        self.assertGreater(a.idle_for(), 30)
        a.start()
        self.assertEqual(a.idle_for(), 0)     # a report is being built: never stop
        a.end()
        self.assertLess(a.idle_for(), 5)

    def test_js_literal_is_safe(self):
        self.assertEqual(app.js("a</script>b"), '"a<\\/script>b"')


if __name__ == "__main__":
    unittest.main()
