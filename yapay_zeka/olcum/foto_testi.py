"""Fotoğraf doğruluk testi: fotolar/<klasör>/ içindeki fotoğrafları analiz_et'e
gönderir ve doğru kategoriyi bulup bulmadığını ölçer.

Klasör adı = beklenen kategori:
    yol -> Yol ve kaldırım        cop -> Çöp ve temizlik
    su -> Su ve kanalizasyon      elektrik -> Elektrik ve aydınlatma
    diger -> Diğer

Metin olarak hep aynı nötr cümle gönderilir, böylece kategoriyi fotoğraf belirler.
Çalıştırma: bu klasördeki .bat dosyasına çift tıklayın ya da  python foto_testi.py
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

FOTO_KLASORU = os.path.join(OLCUM, "fotolar")
SONUC = os.path.join(OLCUM, "foto_sonuclari.csv")
NOTR_METIN = "Bu fotoğraftaki sorunu bildirmek istiyorum."
BEKLEME = 6  # saniye, ücretsiz katmanın dakikalık sınırı için

KLASORLER = {
    "yol": "Yol ve kaldırım",
    "cop": "Çöp ve temizlik",
    "su": "Su ve kanalizasyon",
    "elektrik": "Elektrik ve aydınlatma",
    "diger": "Diğer",
}
UZANTILAR = (".jpg", ".jpeg", ".png", ".webp")

isler = []
for klasor, kategori in KLASORLER.items():
    yol = os.path.join(FOTO_KLASORU, klasor)
    if os.path.isdir(yol):
        for ad in sorted(os.listdir(yol)):
            if ad.lower().endswith(UZANTILAR):
                isler.append((os.path.join(yol, ad), kategori))

if not isler:
    sys.exit(f"Fotoğraf bulunamadı. Önce {FOTO_KLASORU} içine fotoğraf koyun.")

sonuclar = []
for i, (foto, beklenen) in enumerate(isler, start=1):
    tampon = io.StringIO()
    with contextlib.redirect_stdout(tampon):
        cevap = analiz_et(NOTR_METIN, foto)
    hatalar = [s for s in tampon.getvalue().splitlines() if "hatası" in s]
    son_hata = hatalar[-1] if hatalar else ""
    cevapladi = not cevap["gerekce"].startswith("Yapay zekâ yanıt veremedi")
    dogru = cevap["kategori"] == beklenen
    sonuclar.append({
        "foto": os.path.relpath(foto, OLCUM),
        "beklenen_kategori": beklenen,
        "bulunan_kategori": cevap["kategori"],
        "aciliyet": cevap["aciliyet"],
        "kategori_dogru": dogru,
        "yapay_zeka_cevapladi": cevapladi,
        "gerekce": cevap["gerekce"],
        "hata": son_hata,
    })
    isaret = "!" if not cevapladi else ("✓" if dogru else "✗")
    print(f"[{i}/{len(isler)}] {isaret} {os.path.relpath(foto, FOTO_KLASORU)} -> "
          f"{cevap['kategori']} ({cevap['aciliyet']})")
    if son_hata and not cevapladi:
        print("     ", son_hata[:150])
    if i < len(isler):
        time.sleep(BEKLEME)

with open(SONUC, "w", encoding="utf-8-sig", newline="") as f:
    yazici = csv.DictWriter(f, fieldnames=sonuclar[0].keys())
    yazici.writeheader()
    yazici.writerows(sonuclar)

gecerli = [s for s in sonuclar if s["yapay_zeka_cevapladi"]]
print(f"\nYapay zekâ {len(gecerli)}/{len(sonuclar)} fotoğrafa cevap verdi.")
if gecerli:
    d = sum(s["kategori_dogru"] for s in gecerli)
    print(f"Fotoğraftan kategori doğruluğu: %{100 * d / len(gecerli):.0f}  ({d}/{len(gecerli)})")
    print("\nKategori bazında:")
    for k in KLASORLER.values():
        grup = [s for s in gecerli if s["beklenen_kategori"] == k]
        if grup:
            dk = sum(s["kategori_dogru"] for s in grup)
            print(f"  {k:<25} %{100 * dk / len(grup):.0f}  ({dk}/{len(grup)})")
print(f"\nAyrıntılar: {SONUC}")
