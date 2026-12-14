"""Yapay zekâ analizi.

>>> YAPAY ZEKÂ EKİBİ İÇİN: Gemini (ya da başka bir ücretsiz model) modülünüzü bağlamak için
    dosyanızı  yapay_zeka/siniflandirici.py  olarak koyun. İçinde şu fonksiyon olsun:
        siniflandir(metin: str, foto_yolu: str | None) -> dict
        dönüş: {"kategori": "yol_kaldirim" | ... | ham sınıf adı ("Pothole Issues", "D40"),
                "aciliyet": "kritik" | "yuksek" | "orta" | "dusuk",  "gerekce": "tek cümle",
                isteğe bağlı: "ek_kategoriler": [...], "gecerlilik": ..., "uyari": ...}
    Yapay zekâ modülü çalıştığında bildirim, modelin fotoğraf/metinde gördüğü kategorilere gider
    (model_kategori + ek_kategoriler); vatandaşın seçtiği kategoriler yalnızca ipucudur (server.py).
    Uygulama dosyayı otomatik bulur ve kullanır; testler/dogruluk_testi.py ile aynı imza.
    API anahtarını koda yazmayın: ortam değişkeninden okuyun (os.environ["..."]); git'e göndermeyin.

Şimdilik uygulamanın uçtan uca çalışması için anahtar kelimeye dayalı basit bir
yedek sınıflandırıcı var. Yapay zekâ çalışmazsa (internet yok, limit doldu) uygulama
bu yedeğe düşer; böylece demo hiçbir zaman çökmez.
"""
import importlib.util
import sys
from pathlib import Path

import sabitler as S

# Dönüş formatı (değiştirmeyin):
# {"kategori": <S.KATEGORILER'den biri>, "aciliyet": 1-5, "gerekce": "kısa açıklama", "kaynak": "model adı"}


def analiz_et(metin: str, foto_yolu: str | None = None, kategori_ipucu=None) -> dict:
    """Bildirimi analiz eder.

    metin: vatandaşın açıklaması (temizlenmiş)
    foto_yolu: kaydedilmiş fotoğrafın tam yolu (yoksa None)
    kategori_ipucu: vatandaşın seçtiği kategori(ler): tek kategori (str) ya da en fazla 3 kategorilik liste.
                    Liste verilirse model birincil kategoriyi bu listeden seçer.
    """
    try:
        sonuc = _model_ile_analiz(metin, foto_yolu, kategori_ipucu)
    except NotImplementedError:
        sonuc = _yedek_analiz(metin, kategori_ipucu)
    except Exception:
        sonuc = _yedek_analiz(metin, kategori_ipucu)
    return _sonucu_dogrula(sonuc, kategori_ipucu)


_MODEL_DOSYASI = Path(__file__).parent / "yapay_zeka" / "siniflandirici.py"
_model_fn = None


def _model_yukle():
    """yapay_zeka/siniflandirici.py içindeki siniflandir fonksiyonunu (varsa) bir kez yükler."""
    global _model_fn
    if _model_fn is None and _MODEL_DOSYASI.is_file():
        spec = importlib.util.spec_from_file_location("siniflandirici", _MODEL_DOSYASI)
        mod = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(_MODEL_DOSYASI.parent))
        spec.loader.exec_module(mod)
        _model_fn = getattr(mod, "siniflandir", None)
    return _model_fn


def model_bagli_mi() -> bool:
    try:
        return _model_yukle() is not None
    except Exception:  # noqa: BLE001
        return False


def _model_ile_analiz(metin, foto_yolu, kategori_ipucu) -> dict:
    fn = _model_yukle()
    if fn is None:
        raise NotImplementedError
    from yonlendirme import aciliyet_cevir, kategori_cevir  # döngüsel içe aktarmayı önlemek için burada
    r = fn(metin, foto_yolu) or {}
    return {"kategori": kategori_cevir(r.get("kategori")), "aciliyet": aciliyet_cevir(r.get("aciliyet"), 3),
            "ek_kategoriler": [kategori_cevir(x) for x in (r.get("ek_kategoriler") or [])],
            "gerekce": r.get("gerekce", ""), "kaynak": "yapay zekâ modülü",
            "gecerlilik": r.get("gecerlilik", "gecerli"), "uyari": r.get("uyari", "")}


# ---------- Yedek: anahtar kelimeyle sınıflandırma ----------
_ANAHTAR = {
    "Yol ve kaldırım": ["çukur", "asfalt", "kaldırım", "yol ", "yolda", "rögar", "logar", "tabela", "levha", "trafik lamba"],
    "Çöp ve temizlik": ["çöp", "konteyner", "moloz", "pislik", "koku", "atık", "temizlen"],
    "Su ve kanalizasyon": ["su ", "suyu", "kaçak", "boru", "kanalizasyon", "mazgal", "baskın", "lağım", "patlak"],
    "Elektrik ve aydınlatma": ["elektrik", "lamba", "aydınlatma", "kablo", "direk", "karanlık", "trafo"],
}
_ACIL5 = ["rögar kapağı açık", "açık rögar", "kablo sark", "sarkan kablo", "çıplak kablo", "elektrik çarp",
          "su baskını", "su bastı", "çökme", "çöktü", "yaralı", "kıvılcım", "yangın"]
_ACIL4 = ["patlak", "büyük çukur", "kaza", "tehlike", "trafik lamba", "kanalizasyon taş", "akıyor", "çocuk"]
_ACIL3 = ["yanmıyor", "taşıyor", "taşan", "toplanmadı", "koku", "günlerdir", "gündür"]


def _adaylar(kategori_ipucu) -> list[str]:
    if isinstance(kategori_ipucu, (list, tuple)):
        return [k for k in kategori_ipucu if k in S.KATEGORILER]
    return [kategori_ipucu] if kategori_ipucu in S.KATEGORILER else []


def _yedek_analiz(metin: str, kategori_ipucu) -> dict:
    t = f" {metin.lower()} "
    adaylar = _adaylar(kategori_ipucu) or S.KATEGORILER
    puan = {k: sum(t.count(a) for a in _ANAHTAR[k]) for k in adaylar}
    if max(puan.values()) > 0:
        kategori = max(puan, key=puan.get)
    else:
        kategori = adaylar[0] if adaylar is not S.KATEGORILER else None
    if any(a in t for a in _ACIL5):
        aciliyet, neden = 5, "Can güvenliği riski içeren ifade tespit edildi."
    elif any(a in t for a in _ACIL4):
        aciliyet, neden = 4, "Kaza veya hasar riski içeren ifade tespit edildi."
    elif any(a in t for a in _ACIL3):
        aciliyet, neden = 3, "Süregelen ve yaşamı etkileyen bir sorun."
    else:
        aciliyet, neden = 2, "Acil risk ifadesi bulunmadı; planlı müdahale önerilir."
    return {"kategori": kategori, "aciliyet": aciliyet, "gerekce": neden, "kaynak": "kural tabanlı yedek"}


def _sonucu_dogrula(sonuc: dict, kategori_ipucu) -> dict:
    """Model ne döndürürse döndürsün, uygulamaya yalnızca geçerli değerler girer."""
    kategori = sonuc.get("kategori")
    model_kategori = kategori if kategori in S.KATEGORILER else None  # modelin kendi gördüğü kategori
    adaylar = _adaylar(kategori_ipucu)
    if kategori not in S.KATEGORILER or (adaylar and kategori not in adaylar):
        kategori = adaylar[0] if adaylar else None
    try:
        aciliyet = min(5, max(1, int(sonuc.get("aciliyet", 2))))
    except (TypeError, ValueError):
        aciliyet = 2
    gerekce = str(sonuc.get("gerekce") or "")[:300]
    # Kötü niyetli / alakasız bildirim kontrolü (yalnızca yapay zekâ verir; kural tabanlı yedekte hep "gecerli")
    gecerlilik = sonuc.get("gecerlilik") if sonuc.get("gecerlilik") in ("gecerli", "supheli", "alakasiz") else "gecerli"
    uyari = str(sonuc.get("uyari") or "")[:200] if gecerlilik != "gecerli" else ""
    # Modelin aynı bildirimde ayrıca gördüğü sorunlar (vatandaşın seçiminden bağımsız); en fazla 2
    ek = sonuc.get("ek_kategoriler") if isinstance(sonuc.get("ek_kategoriler"), (list, tuple)) else []
    ek_kategoriler = [] if gecerlilik == "alakasiz" else [
        x for x in dict.fromkeys(ek) if x in S.KATEGORILER and x != model_kategori][:2]
    return {"kategori": kategori, "model_kategori": model_kategori, "ek_kategoriler": ek_kategoriler,
            "aciliyet": aciliyet, "gerekce": gerekce,
            "kaynak": str(sonuc.get("kaynak") or "model")[:50], "gecerlilik": gecerlilik, "uyari": uyari}
