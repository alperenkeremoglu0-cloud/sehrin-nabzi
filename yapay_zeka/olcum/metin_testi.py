"""Metin doğruluk testi: veri/ornek_bildirimler.csv içindeki bildirimleri analiz_et'e
sorar ve kategori/aciliyet doğruluğunu hesaplar.

Çalıştırma: bu klasördeki .bat dosyasına çift tıklayın ya da  python metin_testi.py

Ücretsiz katmanın dakikalık sınırına takılmamak için her istekten sonra bekler,
55 bildirim yaklaşık 6-7 dakika sürer. Sonuçlar metin_sonuclari.csv dosyasına yazılır.
"""

import contextlib
import csv
import io
import os
import sys
import time

OLCUM = os.path.dirname(os.path.abspath(__file__))  # bu klasör: yapay_zeka/olcum
YZ_KLASORU = os.path.dirname(OLCUM)  # gemini_analiz.py burada: yapay_zeka/
sys.path.insert(0, YZ_KLASORU)
from gemini_analiz import analiz_et  # noqa: E402

VERI = os.path.join(OLCUM, "veri", "ornek_bildirimler.csv")
SONUC = os.path.join(OLCUM, "metin_sonuclari.csv")
BEKLEME = 6  # saniye

with open(VERI, encoding="utf-8") as f:
    satirlar = list(csv.DictReader(f))

sonuclar = []
for i, satir in enumerate(satirlar, start=1):
    tampon = io.StringIO()
    with contextlib.redirect_stdout(tampon):  # ai.py'nin ara mesajlarını gizle
        cevap = analiz_et(satir["metin"])
    hatalar = [s for s in tampon.getvalue().splitlines() if "hatası" in s]
    son_hata = hatalar[-1] if hatalar else ""
    yapay_zeka_cevapladi = not cevap["gerekce"].startswith("Yapay zekâ yanıt veremedi")
    kategori_dogru = cevap["kategori"] == satir["beklenen_kategori"]
    fark = abs(cevap["aciliyet"] - int(satir["beklenen_aciliyet"]))
    sonuclar.append({
        "metin": satir["metin"],
        "beklenen_kategori": satir["beklenen_kategori"],
        "bulunan_kategori": cevap["kategori"],
        "beklenen_aciliyet": satir["beklenen_aciliyet"],
        "bulunan_aciliyet": cevap["aciliyet"],
        "kategori_dogru": kategori_dogru,
        "aciliyet_fark": fark,
        "yapay_zeka_cevapladi": yapay_zeka_cevapladi,
        "gerekce": cevap["gerekce"],
        "gecerlilik": cevap.get("gecerlilik", ""),
        "uyari": cevap.get("uyari", ""),
        "hata": son_hata,
    })
    isaret = "✓" if kategori_dogru else "✗"
    if not yapay_zeka_cevapladi:
        isaret = "!"
    print(f"[{i}/{len(satirlar)}] {isaret} {satir['metin'][:50]} -> "
          f"{cevap['kategori']} ({cevap['aciliyet']})")
    if son_hata and not yapay_zeka_cevapladi:
        print("     ", son_hata[:150])
    if i < len(satirlar):
        time.sleep(BEKLEME)

with open(SONUC, "w", encoding="utf-8-sig", newline="") as f:  # -sig: Excel Türkçe karakterleri doğru açsın
    yazici = csv.DictWriter(f, fieldnames=sonuclar[0].keys())
    yazici.writeheader()
    yazici.writerows(sonuclar)

# Yapay zekânın cevap veremediği satırlar hesaba katılmaz
gecerli = [s for s in sonuclar if s["yapay_zeka_cevapladi"]]
print()
print(f"Yapay zekâ {len(gecerli)}/{len(sonuclar)} bildirime cevap verdi.")
if gecerli:
    n = len(gecerli)
    kat = sum(s["kategori_dogru"] for s in gecerli)
    tam = sum(s["aciliyet_fark"] == 0 for s in gecerli)
    yakin = sum(s["aciliyet_fark"] <= 1 for s in gecerli)
    print(f"Kategori doğruluğu:      %{100 * kat / n:.0f}  ({kat}/{n})")
    print(f"Aciliyet tam isabet:     %{100 * tam / n:.0f}  ({tam}/{n})")
    print(f"Aciliyet ±1 içinde:      %{100 * yakin / n:.0f}  ({yakin}/{n})")
    # Hepsi gerçek bildirim: hiçbiri alakasız (reddedilir) ya da şüpheli (Beyaz Masa'ya gider) sayılmamalı
    red = sum(s["gecerlilik"] == "alakasiz" for s in gecerli)
    sup = sum(s["gecerlilik"] == "supheli" for s in gecerli)
    print(f"Yanlışlıkla reddedilen:  {red}/{n}   Yanlışlıkla şüpheli: {sup}/{n}")

    print("\nKategori bazında:")
    for k in sorted({s["beklenen_kategori"] for s in gecerli}):
        grup = [s for s in gecerli if s["beklenen_kategori"] == k]
        d = sum(s["kategori_dogru"] for s in grup)
        print(f"  {k:<25} %{100 * d / len(grup):.0f}  ({d}/{len(grup)})")
print(f"\nAyrıntılar: {SONUC}")
