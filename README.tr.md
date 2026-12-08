# Hisse Özeti: BIST + ABD

Hisse kodunu yaz; Borsa İstanbul veya ABD hissesi için kaynaklı, kural tabanlı bir özet al.
Tarayıcıda tıklayarak, komut satırından ya da bir yapay zekâ ajanının skill'i olarak
(SKILL.md: Claude Code, Codex, Cursor vb.) kullanılabilir.

[English](README.md)

> Eğitim amaçlı bir karar destek aracıdır. Yatırım tavsiyesi, al-sat sinyali veya hedef fiyat
> vermez. Kaynakların bir kısmı resmî olmayan açık uç noktalardır ve haber verilmeden değişebilir.

## Başlatma

Python 3.8+ yeterli; başka kurulum veya API anahtarı gerekmez.

- **Windows:** `start.bat` dosyasına çift tıkla
- **macOS:** `start.command` dosyasına çift tıkla (ilk sefer: sağ tık → Aç)
- **Linux:** `sh start.sh`

Tarayıcında bir sayfa açılır (yalnızca senin bilgisayarında, `127.0.0.1` üzerinde çalışır).
**Hisse**, **Endeks taraması** veya **İzleme listesi** sekmesini seç, **Raporu oluştur**'a bas;
istersen raporu HTML olarak kaydet. Kapatmak için siyah pencereyi kapat.

## Raporda neler var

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
