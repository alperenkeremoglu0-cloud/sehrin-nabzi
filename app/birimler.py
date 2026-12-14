"""Kategori -> birim eşlemesi ve yönlendirme kuralları.

Proje 4 ana kategori üzerinden ilerliyor:
  Yol ve kaldırım         -> İBB Yol Bakım
  Çöp ve temizlik         -> İSTAÇ
  Su ve kanalizasyon      -> İSKİ
  Elektrik ve aydınlatma  -> Elektrik dağıtım şirketi (BEDAŞ / AYEDAŞ)
Bu dördüne girmeyen her şey "diger" olur ve Beyaz Masa'ya gider.
"""

from __future__ import annotations

from .veri_seti_eslemesi import sinif_bul

ACILIYET_SIRASI = ["dusuk", "orta", "yuksek", "kritik"]

ACILIYET_ETIKET = {
    "kritik": "Kritik",
    "yuksek": "Yüksek",
    "orta": "Orta",
    "dusuk": "Düşük",
}

BIRIMLER = {
    "YOL_BAKIM": "İBB Yol Bakım",
    "ISTAC": "İSTAÇ",
    "ISKI": "İSKİ",
    "BEDAS": "BEDAŞ (Avrupa Yakası Elektrik)",
    "AYEDAS": "AYEDAŞ (Anadolu Yakası Elektrik)",
    "BEYAZ_MASA": "Beyaz Masa (kapsam dışı / manuel inceleme)",
}

# "ELEKTRIK" özel bir koddur: bildirimin yakasına göre BEDAS veya AYEDAS olur.
KATEGORILER = {
    "yol_kaldirim":        {"ad": "Yol ve kaldırım",        "birimler": ["YOL_BAKIM"]},
    "cop_temizlik":        {"ad": "Çöp ve temizlik",        "birimler": ["ISTAC"]},
    "su_kanalizasyon":     {"ad": "Su ve kanalizasyon",     "birimler": ["ISKI"]},
    "elektrik_aydinlatma": {"ad": "Elektrik ve aydınlatma", "birimler": ["ELEKTRIK"]},
    "diger":               {"ad": "Kapsam dışı / diğer",    "birimler": ["BEYAZ_MASA"]},
}

ANADOLU_ILCELERI = {
    "adalar", "atasehir", "beykoz", "cekmekoy", "kadikoy", "kartal", "maltepe",
    "pendik", "sancaktepe", "sultanbeyli", "sile", "tuzla", "umraniye", "uskudar",
}

# Kelimeler küçük harfe ve Türkçe karaktersiz hâle çevrilerek aranır.
# Çok genel kelimelerden ("yağmur", "çarptı", "direk") kaçınıldı; yanlış alarm üretiyorlar.
SU_KELIMELERI = ["birikinti", "su bas", "su doldu", "sular", "gole don", "gol gibi",
                 "islak", "su kacag", "su sizi", "su fiskir", "boru patla"]
ELEKTRIK_KELIMELERI = ["kablo", "elektrik", "akim", "carpil", "karincalan",
                       "kivilcim", "trafo", "pano", "tel sark", "tel kop"]


def _normal(s: str) -> str:
    tablo = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return s.translate(tablo).lower()


def yaka_bul(lat: float | None, lng: float | None, ilce: str | None) -> str:
    """Elektrik dağıtım şirketini seçmek için yakayı bul.

    Önce ilçe adına bakar (en güvenilir). İlçe yoksa kaba bir boylam
    tahmini yapar. Bu tahmin Boğaz kıyısında yanılabilir, o yüzden mobil
    uygulama ilçeyi de göndermeli.
    """
    if ilce:
        return "anadolu" if _normal(ilce).replace(" ", "") in ANADOLU_ILCELERI else "avrupa"
    if lng is None:
        return "bilinmiyor"
    return "anadolu" if lng > 29.02 else "avrupa"


def aciliyet_yukselt(a: str, b: str) -> str:
    """İki aciliyetten yüksek olanı döndür."""
    return a if ACILIYET_SIRASI.index(a) >= ACILIYET_SIRASI.index(b) else b


def bir_seviye_artir(a: str) -> str:
    i = ACILIYET_SIRASI.index(a)
    return ACILIYET_SIRASI[min(i + 1, len(ACILIYET_SIRASI) - 1)]


def kategori_cozumle(kategori: str) -> tuple[str, str | None]:
    """AI çıktısını bizim kategori koduna çevir.

    Bizim kodumuzsa aynen döner. Veri setindeki ham sınıf adıysa ("Pothole Issues",
    "D40", "manhole") eşlenir. Döner: (kategori, not ya da None)
    """
    if kategori in KATEGORILER:
        return kategori, None
    e = sinif_bul(kategori)
    if e:
        return e[0], f"Model sınıfı '{kategori}' → {KATEGORILER[e[0]]['ad']}"
    return kategori, None


def yonlendir(kategori: str, aciliyet: str, metin: str = "",
              ek_kategoriler: list[str] | None = None,
              lat: float | None = None, lng: float | None = None,
              ilce: str | None = None) -> dict:
    """Bildirimin gideceği birimleri ve son aciliyeti hesapla.

    Döner: {"birimler": [...], "aciliyet": "...", "kategoriler": [...], "notlar": [...]}
    notlar: hangi kuralın devreye girdiğini panelde göstermek için.
    """
    notlar: list[str] = []
    kategori, n = kategori_cozumle(kategori)
    if n:
        notlar.append(n)
    if kategori not in KATEGORILER:
        notlar.append(f"Bilinmeyen kategori '{kategori}', Beyaz Masa'ya yönlendirildi")
        kategori = "diger"
    if aciliyet not in ACILIYET_SIRASI:
        notlar.append(f"Bilinmeyen aciliyet '{aciliyet}', 'orta' kabul edildi")
        aciliyet = "orta"

    ek = [kategori_cozumle(k)[0] for k in (ek_kategoriler or [])]
    kategoriler = [kategori] + [k for k in dict.fromkeys(ek) if k in KATEGORILER and k != kategori]
    m = _normal(metin)

    # Güvenlik kuralı 1: su + elektrik birlikte -> kritik, İSKİ + elektrik şirketi
    su_var = any(k in m for k in SU_KELIMELERI) or "su_kanalizasyon" in kategoriler
    elektrik_var = any(k in m for k in ELEKTRIK_KELIMELERI) or "elektrik_aydinlatma" in kategoriler
    if su_var and elektrik_var:
        if aciliyet != "kritik":
            notlar.append("Su + elektrik birlikte: aciliyet kritik'e yükseltildi")
        aciliyet = "kritik"
        for k in ("elektrik_aydinlatma", "su_kanalizasyon"):
            if k not in kategoriler:
                kategoriler.append(k)

    # Bir kural ana kategori bulduysa "diger" ana kategori olmasın
    if kategoriler[0] == "diger" and len(kategoriler) > 1:
        kategoriler = kategoriler[1:] + ["diger"]

    yaka = yaka_bul(lat, lng, ilce)
    birimler: list[str] = []
    for k in kategoriler:
        for b in KATEGORILER[k]["birimler"]:
            if b == "ELEKTRIK":
                secim = {"anadolu": ["AYEDAS"], "avrupa": ["BEDAS"]}.get(yaka, ["BEDAS", "AYEDAS"])
            else:
                secim = [b]
            for x in secim:
                if x not in birimler:
                    birimler.append(x)

    return {"birimler": birimler, "aciliyet": aciliyet, "kategoriler": kategoriler, "notlar": notlar}
