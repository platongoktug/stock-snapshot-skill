"""Report language (English / Turkish): labels, number format and translation of the fixed
texts the data layer produces (notes, score rules, sector names, source status).

The active language is per thread, so the local app can serve several pages at once:

    with i18n.use("tr"):
        text = render.markdown(snaps)
"""
import re
import threading
from contextlib import contextmanager

_state = threading.local()


def lang():
    return getattr(_state, "lang", "en")


@contextmanager
def use(language):
    prev = lang()
    _state.lang = language if language in ("en", "tr") else "en"
    try:
        yield
    finally:
        _state.lang = prev


TR = {
    # headings and labels
    "Comparison": "Karşılaştırma", "Sector": "Sektör", "fetched": "veri zamanı",
    "Price & valuation": "Fiyat ve değerleme", "Metric": "Gösterge", "Value": "Değer",
    "Sector median": "Sektör medyanı", "Price": "Fiyat", "Market cap": "Piyasa değeri",
    "P/E": "F/K", "P/B": "PD/DD", "EV/EBITDA": "FD/FAVÖK", "ROE": "Özsermaye kârlılığı",
    "Net margin": "Net kâr marjı", "Sector peers": "Sektördeki şirket sayısı",
    "all listed in sector": "sektördeki tüm şirketler", "largest 500 by market cap": "piyasa değerine göre en büyük 500",
    "Price behaviour": "Fiyat davranışı", "1-year return": "1 yıllık getiri", "52-week range": "52 haftalık aralık",
    "Below high": "Zirveye uzaklık", "Volatility (ann.)": "Oynaklık (yıllık)", "Max drawdown": "En büyük düşüş",
    "Financial statements": "Mali tablolar", "Item": "Kalem",
    "annual (consolidated where reported)": "yıllık (varsa konsolide)",
    "annual (10-K / 20-F / 40-F, audited)": "yıllık (10-K / 20-F / 40-F, denetimli)",
    "Revenue": "Hasılat", "Net income": "Net kâr", "Total assets": "Toplam varlıklar",
    "Total liabilities": "Toplam yükümlülükler", "Equity": "Özkaynaklar", "Financial debt": "Finansal borç",
    "Cash": "Nakit", "Current assets": "Dönen varlıklar", "Current liabilities": "Kısa vadeli yükümlülükler",
    "Operating cash flow": "Faaliyet nakit akışı", "Capital expenditure": "Yatırım harcaması",
    "Derived from statements": "Mali tablolardan hesaplananlar",
    "Revenue growth (YoY)": "Hasılat büyümesi (yıllık)", "Net income growth (YoY)": "Net kâr büyümesi (yıllık)",
    "Revenue CAGR": "Hasılat bileşik büyümesi", "Real revenue growth (CPI-adj.)": "Reel hasılat büyümesi (TÜFE'den arındırılmış)",
    "Debt / equity": "Borç / özsermaye", "Net debt": "Net borç", "Current ratio": "Cari oran",
    "Liabilities / assets": "Yükümlülük / varlık", "Free cash flow": "Serbest nakit akışı",
    "FCF margin": "Serbest nakit akışı marjı", "Dividend per share": "Hisse başına temettü",
    "Dividend yield": "Temettü verimi", "Last cash dividend": "Son nakit temettü",
    "Quarterly": "Çeyreklik", "Quarter": "Çeyrek", "Revenue YoY": "Hasılat (yıllık değişim)",
    "Net income YoY": "Net kâr (yıllık değişim)", "TTM revenue": "Son 12 ay hasılat",
    "TTM net income": "Son 12 ay net kâr", "vs prior TTM": "önceki 12 aya göre",
    "Recent filings / disclosures": "Son bildirimler", "Expected": "Beklenen",
    "Macro context": "Makro bağlam", "CPI inflation": "TÜFE enflasyonu", "Fed funds": "Fed faizi",
    "Rule-based score": "Kural tabanlı puan", "Score breakdown": "Puan dökümü", "risk level": "risk seviyesi", "starts at": "başlangıç",
    "Technical notes": "Teknik notlar", "Sources": "Kaynaklar",
    "Ticker": "Hisse", "Exch.": "Borsa", "Mkt cap": "Piyasa değeri", "Sector P/E": "Sektör F/K",
    "ROE %": "ÖK kârlılığı %", "Net margin %": "Net marj %", "D/E": "Borç/ÖK", "1y return %": "1 yıl getiri %",
    "Volatility %": "Oynaklık %", "Score": "Puan",
    "Changes since": "Şu tarihten beri değişenler", "Before": "Önce", "Now": "Şimdi", "Change": "Değişim",
    "Rule score": "Kural puanı", "RSI(14)": "RSI(14)", "ROE %_m": "ÖK kârlılığı %",
    "Score rules now met": "Artık sağlanan puan kuralları", "Score rules no longer met": "Artık sağlanmayan puan kuralları",
    "New annual statements": "Yeni yıllık mali tablolar", "New quarter": "Yeni çeyrek",
    "New cash dividend": "Yeni nakit temettü", "New filing": "Yeni bildirim", "none": "yok",
    "Changes: no earlier record saved yet": "Değişim: henüz kaydedilmiş önceki bir kayıt yok",
    "run with --track to start saving history": "kayıt tutmak için takibi aç",
    "shorter window: no record that old yet, compared with the oldest one":
        "daha kısa aralık: o kadar eski kayıt yok, en eski kayıtla karşılaştırıldı",
    "No data": "Veri yok",
    # notes
    "Scores use screener data only (no statements fetched), so they include the larger prudence penalty and are not comparable with full snapshots.":
        "Puanlar yalnızca tarama verisiyle hesaplandı (mali tablolar alınmadı); bu yüzden daha büyük ihtiyat kesintisi içerir ve tam özetlerle karşılaştırılamaz.",
    "Sorting is a view of the data, not a ranking of investments.":
        "Sıralama verinin bir görünümüdür, yatırımların sıralaması değildir.",
    "Sorted by": "Sıralama",
    "BIST and US multiples are not directly comparable (inflation, rates, currency); compare each stock with its own sector median.":
        "BIST ve ABD çarpanları doğrudan karşılaştırılamaz (enflasyon, faiz, para birimi); her hisseyi kendi sektör medyanıyla karşılaştır.",
    "Turkish companies report under TMS 29 (inflation accounting) since 2023; nominal TRY growth mostly reflects inflation.":
        "Türk şirketleri 2023'ten beri TMS 29 (enflasyon muhasebesi) ile raporluyor; nominal TL büyümesinin büyük kısmı enflasyonu yansıtır.",
    "Leverage and liquidity ratios are not meaningful for banks and are omitted.":
        "Borçluluk ve likidite oranları bankalar için anlamlı olmadığından gösterilmez.",
    "Turkish reports are year-to-date; single quarters are derived by subtraction. Under TMS 29 each report is in the purchasing power of its own date, so derived quarters and year-over-year changes are approximate.":
        "Türk şirketlerinin raporları yıl başından kümülatiftir; tek çeyrekler fark alınarak hesaplanır. TMS 29 nedeniyle her rapor kendi tarihinin satın alma gücüyle hazırlandığından bu çeyrekler ve yıllık değişimler yaklaşıktır.",
    "Fiscal quarters; Q4 is derived as full year minus the first three quarters.":
        "Mali çeyrekler; 4. çeyrek, yıllık rakamdan ilk üç çeyrek çıkarılarak hesaplanır.",
    "cash dividends paid in the last 12 months": "son 12 ayda ödenen nakit temettü",
    # source status
    "ok": "tamam", "no data": "veri yok", "skipped: no API key set": "atlandı: API anahtarı tanımlı değil",
    "TradingView screener": "TradingView tarayıcı", "İş Yatırım statements": "İş Yatırım mali tablolar",
    "İş Yatırım quarterly": "İş Yatırım çeyreklik", "İş Yatırım dividends": "İş Yatırım temettü",
    "TCMB EVDS (optional key)": "TCMB EVDS (isteğe bağlı anahtar)", "FRED (optional key)": "FRED (isteğe bağlı anahtar)",
    # risk levels and technical notes
    "Medium": "Orta", "High": "Yüksek", "Critical": "Kritik",
    "RSI overbought (>=70)": "RSI aşırı alım bölgesinde (>=70)", "RSI oversold (<=30)": "RSI aşırı satım bölgesinde (<=30)",
    "RSI neutral (30-70)": "RSI nötr (30-70)", "price above 50-day average": "fiyat 50 günlük ortalamanın üstünde",
    "price below 50-day average": "fiyat 50 günlük ortalamanın altında",
    "price above 200-day average": "fiyat 200 günlük ortalamanın üstünde",
    "price below 200-day average": "fiyat 200 günlük ortalamanın altında",
    # charts
    "weekly close, last 12 months": "haftalık kapanış, son 12 ay",
    "Annual revenue and net income": "Yıllık hasılat ve net kâr",
    "Quarterly revenue and net income": "Çeyreklik hasılat ve net kâr",
    "Stock snapshot": "Hisse özeti",
    "Educational, rule-based summary of public data. Not investment advice; no buy, sell or hold recommendation.":
        "Açık verilerin eğitim amaçlı, kural tabanlı özetidir. Yatırım tavsiyesi değildir; al, sat veya tut önerisi içermez.",
    # TradingView sectors
    "Finance": "Finans", "Transportation": "Ulaştırma", "Energy Minerals": "Enerji madenleri",
    "Communications": "İletişim", "Consumer Durables": "Dayanıklı tüketim", "Non-Energy Minerals": "Enerji dışı madenler",
    "Consumer Non-Durables": "Dayanıksız tüketim", "Process Industries": "Proses endüstrisi",
    "Retail Trade": "Perakende", "Industrial Services": "Endüstriyel hizmetler", "Electronic Technology": "Elektronik teknoloji",
    "Producer Manufacturing": "Üretici imalat", "Utilities": "Kamu hizmetleri", "Health Technology": "Sağlık teknolojisi",
    "Technology Services": "Teknoloji hizmetleri", "Commercial Services": "Ticari hizmetler",
    "Consumer Services": "Tüketici hizmetleri", "Distribution Services": "Dağıtım hizmetleri",
    "Health Services": "Sağlık hizmetleri", "Miscellaneous": "Diğer",
}

SUMMARY = {
    "en": {"title": "Fundamentals score", "strong": "Strong", "moderate": "Moderate", "weak": "Weak",
           "very_weak": "Very weak", "na": "not enough data",
           "profitability": ("Profitability", "ROE and net margin"),
           "valuation": ("Valuation", "P/E, P/B and EV/EBITDA against fixed thresholds"),
           "sector": ("Versus sector", "multiples and ROE against the sector median"),
           "balance": ("Balance sheet & cash", "debt, liquidity and free cash flow"),
           "range": "points in a range of",
           "disclaimer": ("Not advice: this box summarises the data above with fixed rules. "
                          "It does not say whether to buy, sell or hold."),
           "how": "How it is calculated: reference/scoring.md"},
    "tr": {"title": "Temel analiz puanı", "strong": "Güçlü", "moderate": "Orta", "weak": "Zayıf",
           "very_weak": "Çok zayıf", "na": "yeterli veri yok",
           "profitability": ("Kârlılık", "özsermaye kârlılığı ve net kâr marjı"),
           "valuation": ("Değerleme", "F/K, PD/DD ve FD/FAVÖK sabit eşiklere göre"),
           "sector": ("Sektöre göre", "çarpanlar ve kârlılık sektör medyanına göre"),
           "balance": ("Bilanço ve nakit", "borçluluk, likidite ve serbest nakit akışı"),
           "range": "puan; aralık",
           "disclaimer": ("Tavsiye değildir: bu kutu yukarıdaki verileri sabit kurallarla özetler. "
                          "Al, sat veya tut demez."),
           "how": "Nasıl hesaplandığı: reference/scoring.md"},
}


def sm(key):
    return SUMMARY[lang()][key]


# Score rule fragments, applied in order (longest first where they overlap).
RULE_PHRASES = [
    ("Prudence penalty (screener data, no audited statements)", "İhtiyat kesintisi (tarama verisi, denetimli tablo yok)"),
    ("Prudence penalty (statements used, but no full analysis)", "İhtiyat kesintisi (mali tablolar kullanıldı, tam analiz değil)"),
    ("Free cash flow positive", "Serbest nakit akışı pozitif"), ("Free cash flow negative", "Serbest nakit akışı negatif"),
    ("x sector median", "x sektör medyanı"), ("sector median + 5 pts", "sektör medyanı + 5 puan"),
    ("sector median - 5 pts", "sektör medyanı - 5 puan"), ("missing or not positive", "yok veya pozitif değil"),
    ("Net margin missing", "Net kâr marjı yok"), ("ROE missing", "Özsermaye kârlılığı yok"),
    ("Net margin", "Net kâr marjı"), ("Debt/equity", "Borç/özsermaye"), ("Current ratio", "Cari oran"),
    ("EV/EBITDA", "FD/FAVÖK"), ("P/E", "F/K"), ("P/B", "PD/DD"), ("ROE", "Özsermaye kârlılığı"),
]

_NUM_IN_TEXT = re.compile(r"(?<![\w/])(-?\d+)\.(\d+)")


def _(text):
    if lang() != "tr" or text is None:
        return text
    return TR.get(text, text)


def rule(text):
    if lang() != "tr":
        return text
    for en, tr in RULE_PHRASES:
        text = text.replace(en, tr)
    text = _NUM_IN_TEXT.sub(r"\1,\2", text)
    return re.sub(r"(-?)(\d+(?:,\d+)?)%", r"\1%\2", text)  # Turkish puts % before the number


def note(text):
    """Translate a fixed note or a templated technical note."""
    if lang() != "tr" or not text:
        return text
    if text in TR:
        return TR[text]
    m = re.match(r"^(-?[\d.]+)% below 1-year high$", text)
    if m:
        return f"1 yıllık zirvenin %{m.group(1).replace('.', ',')} altında"
    m = re.match(r"^declared per share, fiscal year (\S+)$", text)
    if m:
        return f"hisse başına ilan edilen, {m.group(1)} mali yılı"
    return text


def number(v, nd=2):
    """Grouped number in the active language (1,234.56 / 1.234,56)."""
    s = f"{v:,.{nd}f}"
    if lang() == "tr":
        s = s.replace(",", "\0").replace(".", ",").replace("\0", ".")
    return s


def suffixes():
    return (((1e12, "trn"), (1e9, "mr"), (1e6, "mn"), (1e3, "bin")) if lang() == "tr"
            else ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")))


def pct(v, nd=2):
    """Percent in the active language: 12.50% / %12,50."""
    if lang() == "tr":
        return f"-%{number(abs(v), nd)}" if v < 0 else f"%{number(v, nd)}"
    return f"{number(v, nd)}%"


def na():
    return "yok" if lang() == "tr" else "n/a"
