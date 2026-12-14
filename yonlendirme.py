"""Uygulama ile arkadaşımızın yönlendirme motoru (app/birimler.py) arasındaki köprü.

Yönlendirme kuralları tek yerde, app/birimler.py içinde durur:
  - kategori -> birim tablosu (elektrikte yakaya göre BEDAŞ / AYEDAŞ, kapsam dışında Beyaz Masa)
  - güvenlik kuralı: su + elektrik birlikteyse kritik ve iki birime birden
  - veri setlerinin ham sınıf adlarını ("Pothole Issues", "D40", "manhole") kategoriye çevirme
Bu dosya yalnızca uygulamanın adlarını (ör. "İSKİ", aciliyet 1-5) motorun kodlarına çevirir.
"""
from app.birimler import kategori_cozumle, yonlendir

import sabitler as S


def kategori_cevir(ham) -> str | None:
    """AI/model çıktısını uygulamadaki kategori adına çevirir. Kapsam dışı/bilinmeyen -> None."""
    if not ham:
        return None
    ham = str(ham).strip()
    if ham in S.KATEGORI_KOD:                       # zaten uygulama adı
        return None if ham == "Kapsam dışı / diğer" else ham
    kod, _ = kategori_cozumle(ham)                   # kod ya da veri seti sınıf adı
    ad = S.KOD_KATEGORI.get(kod)
    return None if ad in (None, "Kapsam dışı / diğer") else ad


def aciliyet_cevir(ham, varsayilan: int = 3) -> int:
    """'kritik' / 'yuksek' / ... ya da 1-5 sayısını 1-5'e çevirir."""
    if isinstance(ham, str) and ham.strip().lower() in S.KOD_ACIL:
        return S.KOD_ACIL[ham.strip().lower()]
    try:
        return min(5, max(1, int(ham)))
    except (TypeError, ValueError):
        return varsayilan


def yonlendir_bildirim(kategoriler: list[str], aciliyet: int, metin: str,
                       enlem: float, boylam: float, ilce: str | None) -> dict:
    """Yönlendirme motorunu çalıştırır.

    Döner: {"kategoriler": [ad...], "birimler": [birim adı...], "aciliyet": 1-5, "notlar": [...]}
    """
    kodlar = [S.KATEGORI_KOD[k] for k in kategoriler if k in S.KATEGORI_KOD] or ["diger"]
    y = yonlendir(kodlar[0], S.ACIL_KOD[int(aciliyet)], metin, kodlar[1:], enlem, boylam, ilce)
    motor_aciliyet = S.KOD_ACIL.get(y["aciliyet"], 3)
    # Motor aciliyeti yalnızca yükseltebilir (ör. su + elektrik kuralı); 1-5 ölçeğindeki ince ayrım korunur
    son = max(int(aciliyet), motor_aciliyet) if motor_aciliyet > S.KOD_ACIL[S.ACIL_KOD[int(aciliyet)]] else int(aciliyet)
    return {
        "kategoriler": [S.KOD_KATEGORI[k] for k in y["kategoriler"] if k in S.KOD_KATEGORI],
        "birimler": [S.BIRIM_KOD_AD[b] for b in y["birimler"] if b in S.BIRIM_KOD_AD],
        "aciliyet": son,
        "notlar": y["notlar"],
    }


def vatandas_mesaji(aciliyet: int, birimler: list[str], birlesti: bool, toplam: int, takip: int) -> str:
    """Arkadaşımızın servisindeki vatandaş mesajı kurallarıyla aynı."""
    birim = birimler[0] if birimler else "ilgili birim"
    if aciliyet >= 5:
        return (f"Bildiriminiz KRİTİK olarak işaretlendi ve {birim} birimine iletildi. "
                "Can güvenliği riski varsa lütfen 112'yi de arayın.")
    if birlesti:
        return f"Bu sorun daha önce bildirilmiş; bildiriminiz #{takip} kaydına eklendi ({toplam}. bildirim)."
    return f"Bildiriminiz alındı ve {birim} birimine iletildi. Takip no: {takip}"
