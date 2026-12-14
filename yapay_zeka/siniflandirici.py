"""Şehir Nabzı uygulamasının yapay zekâ bağlantısı (Alperen).

Uygulamanın ai.py dosyası bu dosyayı kendisi bulur ve siniflandir() fonksiyonunu çağırır;
testler/dogruluk_testi.py de aynı fonksiyonu kullanır.

Asıl iş gemini_analiz.py'de: metin ve fotoğraf Gemini'ye gider, kategori / aciliyet / gerekçe döner.
Bu dosya yalnızca sonucu uygulamanın kodlarına çevirir:
    kategori: yol_kaldirim, cop_temizlik, su_kanalizasyon, elektrik_aydinlatma, diger
    ek_kategoriler: aynı koddan liste; bildirimde açıkça görülen ayrı sorunlar (çoğu zaman boş)
    aciliyet: kritik (5), yuksek (4), orta (3), dusuk (2 ve 1)
    gecerlilik: gecerli | supheli | alakasiz  (+ uyari: vatandaşa gösterilecek tek cümle)

Gemini cevap veremezse (internet yok, kota doldu, anahtar yok) burada hata fırlatılır ve uygulama
kendi kural tabanlı yedeğine geçer. O yedek vatandaşın seçtiği kategorileri de dikkate alır;
bildirim kaybolmaz.

Gemini'yi kapatmak için (ör. internetsiz demo): YAPAY_ZEKA_KAPALI=1 ortam değişkeni.
pytest çalışırken de kendiliğinden kapanır: uygulamanın testleri kota harcamaz ve hep aynı sonucu verir.
"""
import os
import sys

_KLASOR = os.path.dirname(os.path.abspath(__file__))
if _KLASOR not in sys.path:
    sys.path.insert(0, _KLASOR)

from gemini_analiz import analiz_et  # noqa: E402

KATEGORI_KODU = {
    "Yol ve kaldırım": "yol_kaldirim",
    "Çöp ve temizlik": "cop_temizlik",
    "Su ve kanalizasyon": "su_kanalizasyon",
    "Elektrik ve aydınlatma": "elektrik_aydinlatma",
    "Diğer": "diger",
}
ACILIYET_KODU = {5: "kritik", 4: "yuksek", 3: "orta", 2: "dusuk", 1: "dusuk"}

# gemini_analiz.py yapay zekâ cevap veremediğinde gerekçeyi bununla başlatır
YEDEK_ISARETI = "Yapay zekâ yanıt veremedi"


def siniflandir(metin: str, foto_yolu: str | None = None) -> dict:
    if os.environ.get("YAPAY_ZEKA_KAPALI") == "1" or "pytest" in sys.modules:
        raise NotImplementedError("Yapay zekâ kapalı")  # uygulama kural tabanlı yedeğe geçer

    sonuc = analiz_et(metin, foto_yolu)
    if sonuc["gerekce"].startswith(YEDEK_ISARETI):
        raise RuntimeError("Gemini cevap vermedi")  # uygulama kendi yedeğine geçer

    return {
        "kategori": KATEGORI_KODU[sonuc["kategori"]],
        # aynı bildirimde açıkça görülen ayrı sorunlar (ör. boru patladı + yol çöktü); çoğu zaman boş
        "ek_kategoriler": [KATEGORI_KODU[k] for k in sonuc.get("ek_kategoriler", [])],
        "aciliyet": ACILIYET_KODU[sonuc["aciliyet"]],
        "aciliyet_puan": sonuc["aciliyet"],  # 1-5, daha ince ölçek (uygulama şimdilik kullanmıyor)
        "gerekce": sonuc["gerekce"],
        # Kötü niyetli / alakasız bildirim kontrolü: gecerli | supheli | alakasiz
        "gecerlilik": sonuc.get("gecerlilik", "gecerli"),
        "uyari": sonuc.get("uyari", ""),
    }
