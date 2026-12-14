"""Kurulum kontrolü: yapay zekâ modülünün bu bilgisayarda çalışıp çalışmadığını adım adım dener.

Takımdaki herkes kendi bilgisayarında çalıştırabilir. Gemini'ye yalnızca 1 istek gönderir.
Çalıştırma: bu klasördeki .bat dosyasına çift tıklayın ya da  python kontrol.py
"""

import contextlib
import io
import os
import sys

OLCUM = os.path.dirname(os.path.abspath(__file__))  # bu klasör: yapay_zeka/olcum
YZ_KLASORU = os.path.dirname(OLCUM)  # gemini_analiz.py burada: yapay_zeka/
sys.path.insert(0, YZ_KLASORU)

sorunlar = []


def adim(ad, basarili, cozum=""):
    print(("  [TAMAM] " if basarili else "  [HATA]  ") + ad)
    if not basarili:
        sorunlar.append((ad, cozum))
    return basarili


print("Şehir Nabzı - yapay zekâ modülü kontrolü\n")

surum = sys.version_info
adim(f"Python sürümü {surum.major}.{surum.minor}", surum >= (3, 10),
     "Python 3.10 veya üstünü python.org'dan kurun.")

for modul, paket in [("google.genai", "google-genai"), ("PIL", "pillow"), ("pydantic", "pydantic")]:
    try:
        __import__(modul)
        adim(f"Kütüphane: {paket}", True)
    except ImportError:
        adim(f"Kütüphane: {paket}", False, f"pip install -U {paket}")

for dosya in ("gemini_analiz.py", "siniflandirici.py"):
    adim(f"Dosya: yapay_zeka/{dosya}", os.path.exists(os.path.join(YZ_KLASORU, dosya)),
         "yapay_zeka klasörünün tamamını projeye kopyalayın.")

try:
    sys.path.insert(0, YZ_KLASORU)
    import siniflandirici  # noqa: F401  (uygulamanın yapay zekâyı bulduğu dosya)
    adim("Uygulama bağlantısı (siniflandirici.py) yükleniyor", True)
except Exception as hata:  # noqa: BLE001
    adim("Uygulama bağlantısı (siniflandirici.py) yükleniyor", False, str(hata)[:200])

anahtar = os.environ.get("GEMINI_API_KEY", "")
adim("GEMINI_API_KEY tanımlı", bool(anahtar),
     "Komut İstemi'nde: setx GEMINI_API_KEY anahtariniz  (sonra pencereyi kapatıp yeniden açın)")

if not sorunlar:
    from gemini_analiz import MODEL, analiz_et

    print(f"\nGemini'ye deneme bildirimi gönderiliyor (model: {MODEL})...")
    tampon = io.StringIO()
    with contextlib.redirect_stdout(tampon):
        sonuc = analiz_et("Mahallede rögar kapağı açık, gece biri düşebilir")
    cevapladi = not sonuc["gerekce"].startswith("Yapay zekâ yanıt veremedi")
    hatalar = [s for s in tampon.getvalue().splitlines() if "hatası" in s]
    adim("Gemini cevap verdi", cevapladi,
         (hatalar[-1][:200] if hatalar else "Bilinmeyen hata") +
         "\n           429 = günlük kota doldu (İstanbul 11:00'de sıfırlanır), 401/403 = anahtar hatalı, "
         "503 = sunucu yoğun, biraz sonra tekrar deneyin.")
    if cevapladi:
        adim(f"Doğru kategori ({sonuc['kategori']}, aciliyet {sonuc['aciliyet']})",
             sonuc["kategori"] == "Su ve kanalizasyon",
             "Beklenen: Su ve kanalizasyon. Talimat (ai.py içindeki TALIMAT) kontrol edilmeli.")
        print(f"\n  Gerekçe: {sonuc['gerekce']}")

print()
if sorunlar:
    print("Düzeltilmesi gerekenler:")
    for ad, cozum in sorunlar:
        print(f"  - {ad}: {cozum}")
else:
    print("Her şey çalışıyor. Yapay zekâ modülü kullanıma hazır.")
