"""Kanada (Calgary) testi: gerçek sokak lambası arıza kayıtlarıyla elektrik kategorisini dener.

Veri: City of Calgary "311 Service Requests" açık verisi (data.calgary.ca, iahh-g8bj).
İstanbul'da elektrik direği/aydınlatma bildirimi verisi olmadığı için mentör önerisiyle kullanıldı.
veri/kanada_elektrik_ornek.csv: 8 arıza türünden 5'er gerçek kayıt (toplam 40).

Ölçülenler:
  1. Kategori doğruluğu: hepsi "Elektrik ve aydınlatma" olmalı
  2. Aciliyet: bizim ölçeğimize göre beklenen değerle karşılaştırma
  3. Önceliklendirme: yapay zekânın ağır bulduğu türler, Calgary belediyesinin
     de daha hızlı kapattığı türler mi?

Çalıştırma: bu klasördeki .bat dosyasına çift tıklayın ya da  python kanada_testi.py
"""

import contextlib
import csv
import io
import os
import statistics
import sys
import time

OLCUM = os.path.dirname(os.path.abspath(__file__))  # bu klasör: yapay_zeka/olcum
YZ_KLASORU = os.path.dirname(OLCUM)  # gemini_analiz.py burada: yapay_zeka/
sys.path.insert(0, YZ_KLASORU)
from gemini_analiz import analiz_et  # noqa: E402

VERI = os.path.join(OLCUM, "veri", "kanada_elektrik_ornek.csv")
SONUC = os.path.join(OLCUM, "kanada_sonuclari.csv")
BEKLEME = 6  # saniye

with open(VERI, encoding="utf-8") as f:
    satirlar = list(csv.DictReader(f))

sonuclar = []
for i, satir in enumerate(satirlar, start=1):
    tampon = io.StringIO()
    with contextlib.redirect_stdout(tampon):
        cevap = analiz_et(satir["metin"])
    hatalar = [s for s in tampon.getvalue().splitlines() if "hatası" in s]
    cevapladi = not cevap["gerekce"].startswith("Yapay zekâ yanıt veremedi")
    tur = satir["metin"].split(". Location:")[0]
    sonuclar.append({
        "kayit_no": satir["kayit_no"],
        "tur": tur,
        "metin": satir["metin"],
        "bulunan_kategori": cevap["kategori"],
        "kategori_dogru": cevap["kategori"] == satir["beklenen_kategori"],
        "beklenen_aciliyet": int(satir["beklenen_aciliyet"]),
        "bulunan_aciliyet": cevap["aciliyet"],
        "calgary_medyan_gun": float(satir["calgary_medyan_gun"]),
        "yapay_zeka_cevapladi": cevapladi,
        "gerekce": cevap["gerekce"],
        "gecerlilik": cevap.get("gecerlilik", ""),
        "uyari": cevap.get("uyari", ""),
        "hata": hatalar[-1] if hatalar else "",
    })
    isaret = "!" if not cevapladi else ("✓" if sonuclar[-1]["kategori_dogru"] else "✗")
    print(f"[{i}/{len(satirlar)}] {isaret} {tur[:55]} -> {cevap['kategori']} ({cevap['aciliyet']})")
    if hatalar and not cevapladi:
        print("     ", hatalar[-1][:150])
    if i < len(satirlar):
        time.sleep(BEKLEME)

with open(SONUC, "w", encoding="utf-8-sig", newline="") as f:
    yazici = csv.DictWriter(f, fieldnames=sonuclar[0].keys())
    yazici.writeheader()
    yazici.writerows(sonuclar)

gecerli = [s for s in sonuclar if s["yapay_zeka_cevapladi"]]
print(f"\nYapay zekâ {len(gecerli)}/{len(sonuclar)} kayda cevap verdi.")
if gecerli:
    n = len(gecerli)
    kat = sum(s["kategori_dogru"] for s in gecerli)
    yakin = sum(abs(s["bulunan_aciliyet"] - s["beklenen_aciliyet"]) <= 1 for s in gecerli)
    print(f"Kategori doğruluğu (Elektrik): %{100 * kat / n:.0f}  ({kat}/{n})")
    print(f"Aciliyet ±1 içinde:            %{100 * yakin / n:.0f}  ({yakin}/{n})")
    red = sum(s["gecerlilik"] == "alakasiz" for s in gecerli)
    sup = sum(s["gecerlilik"] == "supheli" for s in gecerli)
    print(f"Yanlışlıkla reddedilen:        {red}/{n}   Yanlışlıkla şüpheli: {sup}/{n}")

    print("\nArıza türüne göre (yapay zekâ aciliyeti ↔ Calgary'nin kapatma süresi):")
    print(f"  {'Tür':<52} {'YZ ort.':>7} {'Calgary medyan':>15}")
    turler = {}
    for s in gecerli:
        turler.setdefault(s["tur"], []).append(s)
    for tur, grup in sorted(turler.items(), key=lambda kv: -statistics.mean(x["bulunan_aciliyet"] for x in kv[1])):
        ort = statistics.mean(x["bulunan_aciliyet"] for x in grup)
        print(f"  {tur[:52]:<52} {ort:>7.1f} {grup[0]['calgary_medyan_gun']:>11.1f} gün")
print(f"\nAyrıntılar: {SONUC}")
