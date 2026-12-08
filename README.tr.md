# Hisse Özeti: BIST + ABD

[![tests](https://github.com/platongoktug/stock-snapshot-skill/actions/workflows/tests.yml/badge.svg)](https://github.com/platongoktug/stock-snapshot-skill/actions/workflows/tests.yml)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-2ea44f)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Hisse kodunu yaz; Borsa İstanbul veya ABD hissesi için kaynaklı, kural tabanlı bir özet al.
Tarayıcıda tıklayarak, komut satırından ya da bir yapay zekâ ajanının skill'i olarak
(SKILL.md: Claude Code, Codex, Cursor vb.) kullanılabilir.

[English](README.md)

<p align="center">
  <img src="assets/screenshots/report-tr.png" alt="THYAO raporu: temel analiz puanı kutusu, grafikler ve veri tabloları" width="860">
</p>
<p align="center">
  <img src="assets/screenshots/app-tr.png" alt="Uygulama penceresi: hisse, endeks taraması ve izleme listesi sekmeleri" width="560">
</p>

> Eğitim amaçlı bir karar destek aracıdır. Yatırım tavsiyesi, al-sat sinyali veya hedef fiyat
> vermez. Kaynakların bir kısmı resmî olmayan açık uç noktalardır ve haber verilmeden değişebilir.

## Başlatma

Python 3.8+ yeterli; başka kurulum veya API anahtarı gerekmez.

- **Windows:** `install-windows.bat` dosyasına bir kez çift tıkla. Masaüstüne ve Başlat menüsüne
  **Hisse Özeti** kısayolu ekler; sonrasında tek tıkla açılır. (`start.bat` de çalışır.)
- **macOS:** `start.command` dosyasına çift tıkla (ilk sefer: sağ tık → Aç)
- **Linux:** `sh start.sh`

Uygulama kendi penceresinde açılır (Edge veya Chrome uygulama modu, yoksa tarayıcın), yalnızca
senin bilgisayarında (`127.0.0.1`) çalışır ve pencereyi kapatınca kendiliğinden durur.
**Hisse**, **Endeks taraması** veya **İzleme listesi** sekmesini seç, **Raporu oluştur**'a bas;
istersen raporu HTML olarak kaydet. Arayüz ve rapor Türkçe veya İngilizce.

## Raporda neler var

- **Temel analiz puanı kutusu:** kural tabanlı puanın sade özeti (Güçlü / Orta / Zayıf) ve dört
  başlık: kârlılık, değerleme, sektöre göre, bilanço ve nakit. Veriyi özetler; al, sat veya tut demez.

- **Fiyat ve değerleme:** F/K, PD/DD, FD/FAVÖK, özsermaye kârlılığı, net kâr marjı ve sektör medyanları
- **Fiyat davranışı:** 1 yıllık getiri, 52 haftalık aralık, oynaklık, en büyük düşüş
- **Mali tablolar:** son 4 yıl (BIST için İş Yatırım, ABD için SEC EDGAR)
- **Çeyrekler:** son 8 çeyrek, yıllık değişim ve son 12 ay (TTM) toplamları
- **Türetilen oranlar:** büyüme, enflasyondan arındırılmış büyüme (ücretsiz TCMB EVDS anahtarıyla),
  borç/özsermaye, net borç, cari oran, serbest nakit akışı, temettü verimi
- **Bildirimler:** son KAP bildirimleri ve beklenen rapor tarihleri ya da son SEC başvuruları
- **Puan:** her puanı tek tek listelenen şeffaf, kural tabanlı puan
- **Grafikler:** haftalık fiyat, yıllık ve çeyreklik gelir/net kâr (açık ve koyu tema)
- **Kaynaklar:** kullanılan her kaynağın durumu ve bağlantısı

Ayrıca izleme listesi, BIST endeks taraması ve çalıştırmalar arası değişim takibi.

## Komut satırı

```bash
python scripts/snapshot.py THYAO --format md --lang tr
python scripts/snapshot.py --market us AAPL --format md --lang tr
python scripts/snapshot.py --index BIST30 --sort pe --format md --lang tr   # endeks taraması
python scripts/snapshot.py --watchlist listem.txt --format csv --out liste.csv
python scripts/snapshot.py THYAO --track --changes 7 --format md --lang tr  # zaman içinde takip
python scripts/snapshot.py THYAO AAPL --format html --lang tr --out rapor.html
```

İsteğe bağlı ortam değişkenleri: `EVDS_API_KEY`, `FRED_API_KEY`, `SEC_USER_AGENT`,
`STOCK_SNAPSHOT_HOME` (geçmiş kayıtların ve izleme listesinin tutulduğu yer, varsayılan `~/.stock-snapshot`).

## Ajan skill'i olarak

Bu klasörü ajanının skill klasörüne kopyala (Claude Code için `~/.claude/skills/stock-snapshot-bist-us`),
sonra düz cümleyle sor: *"THYAO ile ASELS'i karşılaştır"*. Ajan [SKILL.md](SKILL.md) kurallarına
uyar: yalnızca alınan verinin gösterdiğini anlatır, tavsiye vermez.

## Lisans

MIT © 2026 Göktuğ Kemaloğlu
