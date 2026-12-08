"""Offline tests: every network call is answered by a fake router with recorded-style
responses, so the parsers, ratios, scoring and renderers are checked without internet.

Run:  python3 -m unittest discover -s tests -v
"""
import json
import os
import sys
import unittest
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from snaplib import analysis, core, http, render, scoring  # noqa: E402
from snaplib.sources import isyatirim, macro, sec, yahoo  # noqa: E402
from snaplib.util import norm_label  # noqa: E402

http.set_cache(False)


# ---------------------------------------------------------------- fixtures
def tv_row(name, sector="Transportation", close=300.0, pe=3.5, pb=0.6, ev=4.0, roe=18.0, nm=12.0):
    return [name, "Test Co", sector, close, 4.1e11, pe, pb, ev, roe, nm, 55.2, 290.0, 310.0]


def yahoo_chart(n=252, start=100.0, end=130.0, currency="TRY"):
    t0 = int(datetime(2025, 12, 1, tzinfo=timezone.utc).timestamp())
    ts = [t0 + i * 86400 for i in range(n)]
    closes = [start + (end - start) * i / (n - 1) + (5 if i == n // 2 else 0) for i in range(n)]
    closes[n // 3] = start * 0.8  # a dip to create a drawdown
    return {"chart": {"result": [{"meta": {"currency": currency}, "timestamp": ts,
                                  "indicators": {"quote": [{"close": closes}],
                                                 "adjclose": [{"adjclose": closes}]}}], "error": None}}


def malitablo():
    rows = [
        ("1A", "Dönen Varlıklar", [500, 400]), ("1AA", "Nakit ve Nakit Benzerleri", [120, 90]),
        ("1BL", "TOPLAM VARLIKLAR", [2000, 1600]),
        ("2A", "Kısa Vadeli Yükümlülükler", [300, 280]), ("2AA", "Finansal Borçlar", [100, 80]),
        ("2BA", " Finansal Borçlar", [200, 220]), ("2N", "Özkaynaklar", [1000, 800]),
        ("2O", "Ana Ortaklığa Ait Özkaynaklar", [950, 760]), ("2ODF", "TOPLAM KAYNAKLAR", [2000, 1600]),
        ("3C", "Satış Gelirleri", [1500, 1000]), ("3L", "DÖNEM KARI (ZARARI)", [210, 150]),
        ("3Z", "Ana Ortaklık Payları", [200, 140]),
        ("4C", "İşletme Faaliyetlerinden Kaynaklanan Net Nakit", [260, 180]),
        ("4CAI", "Sabit Sermaye Yatırımları", [-110, -90]),
    ]
    return {"ok": True, "value": [
        {"itemCode": c, "itemDescTr": d, "itemDescEng": "", "value1": str(v[0]), "value2": str(v[1]),
         "value3": None, "value4": ""} for c, d, v in rows]}


def sermaye():
    recent = int(datetime.combine(date.today() - timedelta(days=60), datetime.min.time()).timestamp() * 1000)
    old = int(datetime(2020, 5, 1).timestamp() * 1000)
    items = [{"SHT_KODU": "04", "SHHE_TARIH": recent, "SHHE_NAKIT_TM_ORAN": 300, "SHHE_NAKIT_TM_TUTAR": 3e9},
             {"SHT_KODU": "04", "SHHE_TARIH": old, "SHHE_NAKIT_TM_ORAN": 100, "SHHE_NAKIT_TM_TUTAR": 1e9},
             {"SHT_KODU": "03", "SHHE_TARIH": recent, "SHHE_NAKIT_TM_ORAN": 0}]
    return {"d": json.dumps(items)}


def malitablo_quarters(q):
    """YTD columns: single-quarter revenue = 100 + 10*(year-2024) + quarter, so YTD sums them."""
    cols = []
    for i in range(1, 5):
        if f"year{i}" in q:
            cols.append((int(q[f"year{i}"]), int(q[f"period{i}"])))

    def ytd(y, m, scale=1):
        if y > 2026 or (y == 2026 and m > 9):
            return None  # not reported yet
        return sum((100 + 10 * (y - 2024) + k) * scale for k in range(1, m // 3 + 1))
    rows = [("3C", "Satış Gelirleri", 1), ("3Z", "Ana Ortaklık Payları", 0.1),
            ("4C", "İşletme Faaliyetlerinden Kaynaklanan Net Nakit", 0.2)]
    value = []
    for code, desc, scale in rows:
        item = {"itemCode": code, "itemDescTr": desc}
        for i, (y, m) in enumerate(cols, 1):
            v = ytd(y, m, scale)
            item[f"value{i}"] = None if v is None else str(v)
        value.append(item)
    bal = {"itemCode": "1BL", "itemDescTr": "TOPLAM VARLIKLAR"}
    for i, (y, m) in enumerate(cols, 1):
        bal[f"value{i}"] = None if ytd(y, m) is None else str(1000 + y + m)
    value.append(bal)
    return {"value": value}


INDEX_CSV = ("ENDEKS KODU;ENDEKS ADI;BILESEN KODU;BULTEN_ADI\n"
             "INDEX CODE;INDEX NAME;CONSTITUENT CODE;NAME\n"
             "XU030;BIST 30;THYAO.E;TURK HAVA YOLLARI\n"
             "XU030;BIST 30;AKBNK.E;AKBANK\n"
             "XU100;BIST 100;THYAO.E;TURK HAVA YOLLARI\n")


KAP_COMPANIES = ('x\\"mkkMemberOid\\":\\"OID123\\",\\"kapMemberTitle\\":\\"TEST HAVA\\",'
                 '\\"relatedMemberTitle\\":\\"\\",\\"stockCode\\":\\"THYAO, THY\\",y')
KAP_DISCLOSURES = ('publishDate\\":\\"05.12.2026 18:01:02\\",\\"disclosureIndex\\":1600001,\\"a\\":1,'
                   '\\"title\\":\\"Finansal Rapor \\u00d6zeti\\"}'
                   'publishDate\\":\\"03.12.2026 17:59:45\\",\\"disclosureIndex\\":1599999,\\"title\\":\\"SPK İşlem Yasağı Nedeniyle Pay Duyurusu\\"'
                   'publishDate\\":\\"01.12.2026 09:00:00\\",\\"disclosureIndex\\":1600000,\\"title\\":\\"Özel Durum Açıklaması\\"')
KAP_CALENDAR = [{"startDate": "2027-02-01", "endDate": "2027-03-11", "subject": "Finansal Rapor",
                 "ruleTypeTerm": "Yıllık", "year": "2026"}] * 2  # consolidated + solo duplicates


def fact(end, val, form="10-K", fp="FY", start=None, filed="2026-11-01"):
    e = {"end": end, "val": val, "form": form, "fp": fp, "filed": filed}
    if start:
        e["start"] = start
    return e


def companyfacts():
    def dur(vals, noise=True):
        out = []
        for y, v in vals.items():
            out.append(fact(f"{y}-09-27", v, start=f"{y - 1}-09-29", filed=f"{y}-11-01"))
            if noise:  # a 10-Q fact that must never be read as an annual figure
                out.append(fact(f"{y}-06-28", v / 4, form="10-Q", fp="Q3", start=f"{y}-03-30"))
        return out

    def inst(vals):
        return [fact(f"{y}-09-27", v, filed=f"{y}-11-01") for y, v in vals.items()]

    def quarters(fy, base):
        """Fiscal year ending fy-09-27: Q1 ends Dec, Q2 Mar, Q3 Jun (10-Q, 3-month facts)."""
        s0 = f"{fy - 1}-09-29"
        ends = [f"{fy - 1}-12-27", f"{fy}-03-28", f"{fy}-06-27"]
        starts = [s0, f"{fy - 1}-12-28", f"{fy}-03-29"]
        return [fact(e, base + i * 1e9, form="10-Q", fp=f"Q{i + 1}", start=st, filed=e)
                for i, (e, st) in enumerate(zip(ends, starts))]

    def ytd_cf(fy, per_q):
        s0 = f"{fy - 1}-09-29"
        ends = [f"{fy - 1}-12-27", f"{fy}-03-28", f"{fy}-06-27"]
        return [fact(e, per_q * (i + 1), form="10-Q", fp=f"Q{i + 1}", start=s0, filed=e) for i, e in enumerate(ends)]

    g = {
        "Revenues": {"units": {"USD": dur({2018: 265e9, 2017: 229e9})}},  # old concept, stops in 2018
        "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": dur({2026: 420e9, 2025: 400e9, 2024: 380e9}, noise=False)
                                                                         + quarters(2026, 100e9) + quarters(2025, 95e9)}},
        "NetIncomeLoss": {"units": {"USD": dur({2026: 110e9, 2025: 100e9, 2024: 95e9})}},
        "Assets": {"units": {"USD": inst({2026: 360e9, 2025: 350e9, 2024: 340e9})}},
        "Liabilities": {"units": {"USD": inst({2026: 290e9, 2025: 300e9, 2024: 280e9})}},
        "StockholdersEquity": {"units": {"USD": inst({2026: 70e9, 2025: 50e9, 2024: 60e9})}},
        "CashAndCashEquivalentsAtCarryingValue": {"units": {"USD": inst({2026: 30e9, 2025: 28e9})}},
        "AssetsCurrent": {"units": {"USD": inst({2026: 150e9, 2025: 140e9})}},
        "LiabilitiesCurrent": {"units": {"USD": inst({2026: 160e9, 2025: 150e9})}},
        "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": dur({2026: 120e9, 2025: 110e9}, noise=False)
                                                                  + ytd_cf(2026, 25e9)}},
        "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": dur({2026: 12e9, 2025: 10e9})}},
        "LongTermDebt": {"units": {"USD": inst({2026: 90e9})}},  # includes current portion
        "LongTermDebtNoncurrent": {"units": {"USD": inst({2026: 80e9, 2025: 85e9})}},
        "LongTermDebtCurrent": {"units": {"USD": inst({2026: 10e9, 2025: 9e9})}},
        "CommonStockDividendsPerShareDeclared": {"units": {"USD/shares": dur({2026: 1.04, 2025: 1.0})}},
    }
    return {"cik": 320193, "entityName": "Test Inc", "facts": {"us-gaap": g}}


SUBMISSIONS = {"filings": {"recent": {
    "form": ["8-K", "4", "10-K", "10-Q"], "accessionNumber": ["0001-26-1", "0001-26-2", "0001-26-3", "0001-26-4"],
    "filingDate": ["2026-11-20", "2026-11-15", "2026-11-01", "2026-08-01"],
    "primaryDocument": ["a.htm", "b.xml", "c.htm", "d.htm"],
    "primaryDocDescription": ["8-K", "", "10-K annual report", ""]}}}


def evds_cpi():
    items, v = [], 100.0
    for y in range(2020, 2027):
        for m in range(1, 13):
            if y == 2026 and m > 11:
                break
            items.append({"Tarih": f"{y}-{m}", "TP_FG_J0": f"{v:.2f}"})
            v *= 1.03
    return {"items": items}


class Router:
    """Fake network: maps URL fragments to responses and records calls."""

    def __init__(self, fail=()):
        self.calls, self.fail = [], set(fail)

    def __call__(self, url, method="GET", params=None, data=None, json_body=None, headers=None,
                 ttl=0, raw_path=False):
        if params:
            import urllib.parse
            url = url + ("&".join(f"{k}={v}" for k, v in params) if raw_path
                         else ("&" if "?" in url else "?") + urllib.parse.urlencode(params))
        self.calls.append(url)
        for frag in self.fail:
            if frag in url:
                raise http.FetchError(f"{frag}: simulated outage")
        body = json_body or {}
        if "scanner.tradingview.com" in url:
            if body.get("filter") and body["filter"][0]["left"] == "name":
                sym = body["filter"][0]["right"]
                return json.dumps({"data": [
                    {"s": f"OTC:{sym}", "d": tv_row(sym, "Technology", 1, 1, 1, 1)},
                    {"s": f"NASDAQ:{sym}", "d": tv_row(sym, "Technology", 200, 28, 40, 22, 150, 25)}]})
            if body.get("filter"):
                return json.dumps({"data": [{"d": ["X", 5 + i, 0.8 + i * 0.1, 10 + i, 5]} for i in range(8)]})
            rows = []
            for full in body["symbols"]["tickers"]:
                t = full.split(":")[1]
                if t != "NOPE":
                    rows.append({"s": full, "d": tv_row(t)})
            return json.dumps({"data": rows})
        if "finance.yahoo.com" in url:
            if "NOPE" in url:
                raise http.FetchError("query1.finance.yahoo.com: HTTP 404")
            return json.dumps(yahoo_chart())
        if "MaliTablo" in url:
            import urllib.parse as up
            q = dict(up.parse_qsl(up.urlparse(url).query))
            if all(q.get(f"period{i}") == "12" for i in range(1, 5) if f"period{i}" in q):
                return json.dumps(malitablo())
            return json.dumps(malitablo_quarters(q))
        if "GetSermayeArttirimlari" in url:
            return json.dumps(sermaye())
        if "bist-sirketler" in url:
            return KAP_COMPANIES
        if "bildirim-sorgu-sonuc" in url:
            return KAP_DISCLOSURES
        if "expected-disclosure-inquiry" in url:
            return json.dumps(KAP_CALENDAR)
        if "hisse_endeks_ds.csv" in url:
            return INDEX_CSV
        if "company_tickers.json" in url:
            return json.dumps({"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Test Inc"}})
        if "companyfacts" in url:
            return json.dumps(companyfacts())
        if "submissions" in url:
            return json.dumps(SUBMISSIONS)
        if "evds3.tcmb.gov.tr" in url:
            assert headers and headers.get("key") == "K", "EVDS key must go in the header"
            if "TP.FG.J0" in url:
                return json.dumps(evds_cpi())
            return json.dumps({"items": [{"Tarih": "05-12-2026", "TP_DK_USD_A_YTL": "42.1"}]})
        if "stlouisfed" in url:
            return json.dumps({"observations": [{"date": "2026-11-01", "value": "3.9"}]})
        raise AssertionError("unexpected URL " + url)


class Base(unittest.TestCase):
    def setUp(self):
        self.router = Router()
        self._orig = http.request
        http.request = self.router
        from snaplib.sources import tradingview
        tradingview.reset()
        for k in ("EVDS_API_KEY", "FRED_API_KEY"):
            os.environ.pop(k, None)

    def tearDown(self):
        http.request = self._orig


# ---------------------------------------------------------------- unit tests
class TestHelpers(unittest.TestCase):
    def test_norm_label(self):
        self.assertEqual(norm_label(" Finansal Borçlar"), "finansal borclar")
        self.assertEqual(norm_label("XVI. ÖZKAYNAKLAR"), "ozkaynaklar")
        self.assertEqual(norm_label("DÖNEM KARI (ZARARI)"), "donem kari")
        self.assertEqual(norm_label("İşletme Faaliyetlerinden Kaynaklanan Net Nakit"),
                         "isletme faaliyetlerinden kaynaklanan net nakit")

    def test_parse_ticker(self):
        self.assertEqual(core.parse_ticker("thyao.is", "us"), ("bist", None, "THYAO"))
        self.assertEqual(core.parse_ticker("NYSE:KO", "bist"), ("us", "NYSE", "KO"))
        self.assertEqual(core.parse_ticker("AAPL", "us"), ("us", None, "AAPL"))
        with self.assertRaises(ValueError):
            core.parse_ticker("LSE:VOD", "us")

    def test_isyatirim_extract(self):
        vals, labels = isyatirim.extract(malitablo()["value"], 4)
        self.assertEqual(vals["financial_debt"][:2], [300, 300])  # short + long rows summed
        self.assertEqual(vals["net_income"][:2], [200, 140])       # parent share preferred
        self.assertEqual(vals["total_equity"][:2], [1000, 800])    # not 'Ana Ortaklığa Ait'
        self.assertEqual(vals["total_liabilities"][:2], [1000, 800])
        self.assertEqual(vals["capex"][:2], [110, 90])            # stored as positive spend
        self.assertIn("Finansal Borçlar", labels["financial_debt"])

    def test_isyatirim_periods(self):
        self.assertEqual(isyatirim._periods(datetime(2026, 12, 8)), [2025, 2024, 2023, 2022])
        self.assertEqual(isyatirim._periods(datetime(2026, 2, 1)), [2024, 2023, 2022, 2021])

    def test_sec_annual_only(self):
        ends, items, labels = sec.extract(companyfacts())
        self.assertEqual(ends[0], "2026-09-27")
        self.assertEqual(items["revenue"][:3], [420e9, 400e9, 380e9])  # 10-Q noise ignored
        self.assertEqual(items["financial_debt"][:2], [90e9, 94e9])  # no double count
        self.assertEqual(ends[3], "2018-09-27")                       # concepts merged across years
        self.assertIn("RevenueFromContract", labels["revenue"])
        self.assertIn("approximate", labels["financial_debt"])

    def test_yahoo_summary(self):
        res = yahoo_chart()["chart"]["result"][0]
        pts = list(zip(res["timestamp"], res["indicators"]["adjclose"][0]["adjclose"]))
        s = yahoo.summarize(pts, {"currency": "TRY"}, "X.IS", adjusted=True)
        self.assertAlmostEqual(s["return_pct"], 30.0, places=1)
        self.assertLess(s["max_drawdown_pct"], -15)
        self.assertGreater(s["volatility_annualized_pct"], 0)

    def test_inflation_and_real_growth(self):
        infl = macro.annual_avg_inflation(evds_cpi()["items"])
        expected = (1.03 ** 12 - 1) * 100
        self.assertAlmostEqual(infl["2025"], expected, delta=0.05)
        fin = {"periods": ["2025", "2024"], "currency": "TRY",
               "items": {"revenue": [1500, 1000]}}
        d = analysis.derive(fin, cpi_by_year={"2025": 50.0})
        self.assertEqual(d["revenue_growth_yoy_pct"], 50.0)
        self.assertEqual(d["real_revenue_growth_pct"], 0.0)

    def test_growth_not_computed_from_negative_base(self):
        d = analysis.derive({"periods": ["2025", "2024"], "items": {"net_income": [10, -5]}})
        self.assertNotIn("net_income_growth_yoy_pct", d)

    def test_score_is_explainable(self):
        q = {"roe_pct": 18, "net_margin_pct": 12, "pe": 3.5, "pb": 0.6, "ev_ebitda": 4}
        sec_ = {"peer_count": 8, "median_pe": 8.5, "median_pb": 1.15, "median_roe_pct": 13.5}
        s = scoring.compute("bist", q, sec_, {}, has_statements=False)
        self.assertEqual(s["value"], 87)  # same result as the original n8n rules
        self.assertEqual(50 + sum(c["points"] for c in s["contributions"]), 87)
        s2 = scoring.compute("bist", q, sec_, {"debt_to_equity": 3, "current_ratio": 0.8,
                                                 "free_cash_flow": -1}, has_statements=True)
        self.assertEqual(s2["value"], 87 + 5 - 5 - 3 - 3)

    def test_bank_skips_ev_and_leverage(self):
        s = scoring.compute("bist", {"roe_pct": 30, "net_margin_pct": 20, "pe": 5, "pb": 1, "ev_ebitda": None},
                            {}, {"debt_to_equity": 9}, has_statements=True, is_bank=True)
        rules = " ".join(c["rule"] for c in s["contributions"])
        self.assertNotIn("EV/EBITDA", rules)
        self.assertNotIn("Debt/equity", rules)


# ---------------------------------------------------------------- end-to-end
class TestEndToEnd(Base):
    def test_bist_full(self):
        s = core.build("THYAO")
        self.assertNotIn("error", s)
        self.assertEqual(s["currency"], "TRY")
        self.assertEqual(s["financials"]["periods"][:2], ["2025", "2024"])
        d = s["derived"]
        self.assertEqual(d["debt_to_equity"], 0.3)
        self.assertEqual(d["free_cash_flow"], 150)
        self.assertEqual(d["dividend_per_share"], 3.0)          # only the last-12-month payment
        self.assertEqual(d["dividend_yield_pct"], 1.0)          # 3 / 300
        self.assertEqual(s["disclosures"]["recent"][0]["title"], "Finansal Rapor Özeti")
        titles = [x["title"] for x in s["disclosures"]["recent"]]
        self.assertEqual(titles, ["Finansal Rapor Özeti", "Özel Durum Açıklaması"])  # market notice dropped
        self.assertEqual(d["last_dividend_date"], s["dividends"]["items"][0]["date"])
        self.assertEqual(len(s["disclosures"]["upcoming"]), 1)
        names = {x["source"]: x for x in s["sources_status"]}
        self.assertTrue(names["İş Yatırım statements"]["ok"])
        self.assertIn("skipped: no API key set", names["TCMB EVDS (optional key)"]["detail"])
        self.assertIn("Prudence penalty (statements used", json.dumps(s["score"]))

    def test_us_full_with_fred(self):
        os.environ["FRED_API_KEY"] = "F"
        s = core.build("AAPL", "us")
        self.assertEqual(s["exchange"], "NASDAQ")              # OTC listing skipped
        self.assertEqual(s["financials"]["source"], "SEC EDGAR")
        self.assertEqual(s["derived"]["revenue_growth_yoy_pct"], 5.0)
        self.assertEqual(s["derived"]["dividend_per_share"], 1.04)
        self.assertEqual([f["form"] for f in s["disclosures"]["recent"]], ["8-K", "10-K", "10-Q"])
        self.assertEqual(s["macro"]["fed_funds_rate_pct"], 3.9)

    def test_evds_key_in_header_and_real_growth(self):
        os.environ["EVDS_API_KEY"] = "K"
        s = core.build("THYAO")
        self.assertIn("real_revenue_growth_pct", s["derived"])
        self.assertTrue(any("evds3" in u for u in self.router.calls))
        self.assertFalse(any("key=K" in u for u in self.router.calls))

    def test_source_outage_degrades_gracefully(self):
        self.router.fail = {"MaliTablo", "kap.org.tr"}
        s = core.build("THYAO")
        self.assertNotIn("error", s)
        self.assertIsNone(s["financials"])
        self.assertIn("screener data, no audited statements", json.dumps(s["score"]))
        failed = [x["source"] for x in s["sources_status"] if not x["ok"]]
        self.assertIn("İş Yatırım statements", failed)
        self.assertIn("KAP", failed)

    def test_unknown_ticker(self):
        s = core.build("NOPE")
        self.assertIn("No data for 'NOPE'", s["error"])

    def test_all_sources_down(self):
        self.router.fail = {"tradingview", "yahoo"}
        self.assertIn("Could not reach", core.build("THYAO")["error"])

    def test_only_sections(self):
        core.build("THYAO", sections={"quote"})
        self.assertFalse(any("MaliTablo" in u or "yahoo" in u for u in self.router.calls))

    def test_renderers(self):
        snaps = [core.build("THYAO"), core.build("NASDAQ:AAPL")]
        md = render.markdown(snaps, "tr")
        self.assertIn("## Karşılaştırma", md)
        self.assertIn("doğrudan karşılaştırılamaz", md)
        self.assertIn("Yatırım tavsiyesi değildir", md)
        self.assertIn("Puan dökümü", md)
        self.assertIn("Temel analiz puanı", md)
        csv_text = render.to_csv(snaps)
        self.assertEqual(len(csv_text.strip().splitlines()), 3)
        page = render.to_html(snaps)
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("<table>", page)
        for bad in ("strong buy", "price target", "hedef fiyat", "kesin al"):
            self.assertNotIn(bad, md.lower())

    def test_cli_json(self):
        import io
        import contextlib
        sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
        import snapshot
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            snapshot.main(["THYAO", "--market", "bist", "--no-cache"])
        data = json.loads(buf.getvalue())
        self.assertEqual(data[0]["ticker"], "THYAO")


class TestQuarterly(Base):
    def test_decumulate_and_ttm(self):
        from snaplib import quarterly
        ytd = {(2025, 3): {"revenue": 10}, (2025, 6): {"revenue": 25}, (2025, 9): {"revenue": 45},
               (2025, 12): {"revenue": 70}, (2026, 3): {"revenue": 12}, (2026, 9): {"revenue": 50}}
        q = quarterly.decumulate(ytd)
        self.assertEqual([q[(2025, m)]["revenue"] for m in (3, 6, 9, 12)], [10, 15, 20, 25])
        self.assertNotIn((2026, 9), q)  # 6M missing, cannot derive Q3
        rows = [{"revenue": v} for v in (30, 28, 26, 24, 25, 20, 15, 10)]
        b = quarterly.build([str(i) for i in range(8)], rows, "x")
        self.assertEqual(b["ttm"]["revenue"], 108)
        self.assertEqual(b["ttm"]["revenue_growth_pct"], 54.29)
        self.assertEqual(b["yoy_pct"]["revenue"][0], 20.0)

    def test_bist_quarters_from_ytd(self):
        from snaplib.sources import isyatirim
        q = isyatirim.fetch_quarters("THYAO", today=datetime(2026, 12, 8))
        self.assertEqual(q["periods"][0], "2026Q3")  # Q4 2026 not reported yet
        self.assertEqual(q["items"]["revenue"][:4], [123, 122, 121, 114])  # single quarters, not YTD
        self.assertEqual(q["yoy_pct"]["revenue"][0], round((123 / 113 - 1) * 100, 2))
        self.assertEqual(q["items"]["total_assets"][0], 1000 + 2026 + 9)  # balance items not subtracted

    def test_us_quarters_q4_and_ytd_cashflow(self):
        q = sec.extract_quarters(companyfacts())
        self.assertEqual(q["periods"][:4], ["2026-09-27", "2026-06-27", "2026-03-28", "2025-12-27"])
        rev = q["items"]["revenue"]
        self.assertEqual(rev[1:4], [102e9, 101e9, 100e9])
        self.assertEqual(rev[0], 420e9 - 303e9)                 # Q4 = FY - 9M
        self.assertEqual(q["items"]["operating_cf"][:4], [45e9, 25e9, 25e9, 25e9])  # from YTD facts

    def test_quarterly_in_card(self):
        md = render.card(core.build("THYAO"))
        self.assertIn("**Quarterly (İş Yatırım", md)


class TestScreens(Base):
    def test_index_csv(self):
        from snaplib.sources import borsa_istanbul
        self.assertEqual(borsa_istanbul.constituents("bist30"), ("XU030", ["THYAO", "AKBNK"]))
        with self.assertRaises(http.FetchError):
            borsa_istanbul.constituents("XU999")

    def test_watchlist_file(self):
        import tempfile
        import snapshot
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
            fh.write("# my list\nTHYAO, AKBNK\nNASDAQ:AAPL  # us\n\n")
        try:
            self.assertEqual(snapshot.read_watchlist(fh.name), ["THYAO", "AKBNK", "NASDAQ:AAPL"])
        finally:
            os.unlink(fh.name)

    def test_index_screen_cli_batches_and_sorts(self):
        import io
        import contextlib
        import snapshot
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            snapshot.main(["--index", "XU030", "--only", "quote,history", "--format", "md", "--sort", "pe", "--no-cache"])
        out = buf.getvalue()
        self.assertIn("## XU030 (2 stocks)", out)
        self.assertIn("not a ranking of investments", out)
        self.assertIn("Scores use screener data only", out)
        self.assertNotIn("| D/E |", out)  # empty column dropped in screen mode
        tv_calls = [u for u in self.router.calls if "tradingview" in u]
        self.assertLessEqual(len(tv_calls), 3)  # 1 batch + 1 sector (memoised), not 2 per ticker

    def test_sort_puts_missing_last(self):
        a = {"ticker": "A", "market": "bist", "quote": {"pe": 5}}
        b = {"ticker": "B", "market": "bist", "quote": {"pe": None}}
        c = {"ticker": "C", "market": "bist", "quote": {"pe": 2}}
        self.assertEqual([s["ticker"] for s in render.sort_snaps([a, b, c], "pe")], ["C", "A", "B"])


class TestHistory(Base):
    def test_track_and_changes(self):
        import tempfile
        from datetime import timezone as tz
        from snaplib import history
        with tempfile.TemporaryDirectory() as d:
            s1 = core.build("THYAO")
            s1["fetched_at"] = "2026-11-20T10:00:00+00:00"
            s1["disclosures"]["recent"] = s1["disclosures"]["recent"][1:]   # pretend one filing is new
            s1["quote"]["close"] = 250.0
            history.save(s1, d)
            s2 = core.build("THYAO")
            ch = history.changes_for(s2, 7, d, now=datetime(2026, 12, 8, tzinfo=tz.utc))
            self.assertEqual(ch["status"], "ok")
            price = next(m for m in ch["metrics"] if m["metric"] == "Price")
            self.assertEqual(price["change_pct"], 20.0)
            self.assertEqual(len(ch["new_disclosures"]), 1)
            md = render.card(dict(s2, changes=ch))
            self.assertIn("**Changes since 2026-11-20", md)
            empty = history.changes_for(core.build("AKBNK"), 7, d)
            self.assertTrue(empty["status"].startswith("no earlier"))

    def test_baseline_shorter_window(self):
        from datetime import timezone as tz
        from snaplib import history
        recs = [{"fetched_at": "2026-12-06T00:00:00+00:00"}, {"fetched_at": "2026-12-07T00:00:00+00:00"}]
        base, full = history.pick_baseline(recs, 7, now=datetime(2026, 12, 8, tzinfo=tz.utc))
        self.assertFalse(full)
        self.assertEqual(base["fetched_at"], "2026-12-06T00:00:00+00:00")


class TestLanguageAndSummary(Base):
    def test_turkish_numbers_and_labels(self):
        from snaplib import i18n
        with i18n.use("tr"):
            self.assertEqual(render.f(1234.5), "1.234,50")
            self.assertEqual(render.f(-27.22, "%"), "-%27,22")
            self.assertEqual(render.big(4.1e11), "410,00 mr")
            self.assertEqual(i18n.rule("ROE 18.0% >= 10"), "Özsermaye kârlılığı %18,0 >= 10")
            self.assertEqual(i18n.rule("P/E < 0.8 x sector median"), "F/K < 0,8 x sektör medyanı")
        self.assertEqual(render.f(1234.5), "1,234.50")  # English outside the block
        md = render.card(core.build("THYAO"), "tr")
        for en in ("Price & valuation", "Financial statements", "Derived from statements", "Sources"):
            self.assertNotIn(en, md)

    def test_summary_groups_add_up(self):
        s = core.build("THYAO")
        sc = s["score"]
        cats = {c["key"]: c for c in sc["summary"]["categories"]}
        grouped = sum(c["points"] for c in cats.values() if c["available"])
        prudence = sum(c["points"] for c in sc["contributions"] if c["rule"].startswith("Prudence"))
        self.assertEqual(50 + grouped + prudence, sc["value"])  # nothing lost in grouping
        self.assertEqual(sc["summary"]["band"], "strong")
        self.assertTrue(all(0 <= c["pct"] <= 100 for c in cats.values() if c["available"]))

    def test_summary_bands_and_missing_groups(self):
        weak = scoring.compute("bist", {"roe_pct": -5, "net_margin_pct": -2, "pe": None, "pb": 5, "ev_ebitda": 20},
                               {}, {}, has_statements=False)
        cats = {c["key"]: c for c in weak["summary"]["categories"]}
        self.assertEqual(weak["summary"]["band"], "very_weak")
        self.assertEqual(cats["profitability"]["band"], "weak")
        self.assertFalse(cats["sector"]["available"])    # fewer than 5 peers
        self.assertFalse(cats["balance"]["available"])   # no statements
        self.assertEqual(scoring.band(75), "strong")
        self.assertEqual(scoring.band(74), "moderate")

    def test_html_summary_box(self):
        page = render.to_html([core.build("THYAO")], "tr")
        self.assertIn('class="summary strong"', page)
        self.assertIn("Al, sat veya tut demez", page)


class TestCharts(Base):
    def test_html_report_has_charts(self):
        page = render.to_html([core.build("THYAO"), core.build("NASDAQ:AAPL")], "tr")
        self.assertEqual(page.count("<svg"), 6)   # price + annual + quarterly for each
        self.assertIn("prefers-color-scheme:dark", page)
        self.assertIn("<title>", page)
        self.assertNotIn("**", page)

    def test_nice_ticks_and_negative_bars(self):
        from snaplib import charts
        self.assertEqual(charts.nice_ticks(0, 95), [0, 25, 50, 75, 100])
        self.assertEqual(charts.nice_ticks(0, 123)[-1], 150)  # top tick covers the max
        self.assertEqual(charts.axis_label(50.0), "50")
        svg = charts.bar_chart(["a", "b"], [("Net income", [10, -5])], "t")
        self.assertEqual(svg.count('class="s1 fill"'), 2)
        self.assertEqual(charts.compact(1.5e12), "1.5T")
        small = charts.bar_chart(["a", "b"], [("Net income", [500e9, -2e9])], "t")
        self.assertNotIn(">-", small)  # no negative tick band for a tiny negative bar


if __name__ == "__main__":
    unittest.main()
