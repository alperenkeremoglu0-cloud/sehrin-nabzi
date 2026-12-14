"""Kötü niyetli / alakasız bildirim kontrolü testleri:  pytest -q testler/

Gemini çağrılmaz: yapay zekâ modülünün yerine sahte bir sınıflandırıcı konur.
  alakasiz -> bildirim kaydedilmez, vatandaşa uyarı mesajı döner, fotoğraf silinir
  supheli  -> Beyaz Masa'ya gider; etiketler ve vatandaş derecesi aciliyeti yükseltemez;
              yakındaki gerçek kayıtlarla birleşmez
  gecerli  -> eskisi gibi ilgili birime gider
Ayrıca: vatandaşın seçtiği kategori yalnızca ipucudur. Yapay zekâ çalıştıysa bildirim yalnızca yapay
zekânın fotoğraf/metinde gördüğü kategorilerin birimlerine gider; yapay zekâ yoksa vatandaşın seçimi kullanılır.
"""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    import ai
    import db
    import guvenlik
    import server
    monkeypatch.setattr(db, "DB_YOLU", tmp_path / "test.db")
    monkeypatch.setattr(guvenlik, "YUKLEME_KLASORU", tmp_path / "uploads")
    monkeypatch.setattr(server, "ANAHTAR_DOSYASI", tmp_path / "anahtar.txt")
    server._denemeler.clear()
    db.tablo_olustur()
    db.kullanici_ekle("vat", "v@x.com", "Ali Veli", "Guclu1234")
    cevap = {}  # testin sahte yapay zekâya söyleteceği sonuç
    monkeypatch.setattr(ai, "_model_fn", lambda metin, foto_yolu: dict(cevap))
    return server, cevap, tmp_path / "uploads"


def giris(server, kadi="vat", sifre="Guclu1234"):
    c = TestClient(server.app)
    r = c.post("/api/giris", json={"kullanici_adi": kadi, "sifre": sifre})
    assert r.status_code == 200, r.text
    return c, {"X-CSRF-Token": r.json()["csrf"]}


def foto():
    b = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 30, 30)).save(b, "JPEG")
    return {"foto": ("a.jpg", b.getvalue(), "image/jpeg")}


def bildir(c, h, fotolu=True, **ek):  # fotoğraf zorunlu
    veri = {"metin": "Sokakta büyük çukur var, tehlikeli", "ilce": "Fatih", "enlem": "41.0100", "boylam": "28.9500",
            "kategoriler": ["Yol ve kaldırım"], **ek}
    return c.post("/api/bildirim", headers=h, data=veri, files=foto() if fotolu else None)


def test_alakasiz_bildirim_reddedilir_ve_foto_silinir(ortam):
    server, cevap, uploads = ortam
    import db
    cevap.update(kategori="diger", aciliyet="dusuk", gerekce="Maç kutlaması",
                 gecerlilik="alakasiz", uyari="Eklediğiniz fotoğraf bir altyapı sorunu göstermiyor.")
    c, h = giris(server)
    r = bildir(c, h, fotolu=True, metin="fenerbahçe şampiyon bu sene",
               etiketler=["Acil müdahale gerekli"], vatandas_derecesi="5")
    assert r.status_code == 400
    assert r.json()["hata"] == "Eklediğiniz fotoğraf bir altyapı sorunu göstermiyor."
    assert db.tum_bildirimler() == []
    assert not uploads.exists() or not any(uploads.iterdir())


def test_supheli_bildirim_beyaz_masaya_gider_ve_etiketler_yukseltemez(ortam):
    server, cevap, _ = ortam
    cevap.update(kategori="yol_kaldirim", aciliyet="orta", gerekce="Çukur anlatılmış",
                 gecerlilik="supheli", uyari="Fotoğraf açıklamadaki sorunu göstermiyor.")
    c, h = giris(server)
    r = bildir(c, h, fotolu=True, etiketler=["Acil müdahale gerekli"], vatandas_derecesi="5")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["birimler"] == ["Beyaz Masa"]
    assert j["aciliyet"] == 3  # yapay zekânın aciliyeti; etiket (4) ve derece (5) uygulanmadı
    assert j["gecerlilik"] == "supheli"
    assert "Beyaz Masa" in j["vatandasa_mesaj"] and "Fotoğraf açıklamadaki sorunu göstermiyor." in j["vatandasa_mesaj"]


def test_supheli_bildirim_gercek_kayitla_birlesmez(ortam):
    server, cevap, _ = ortam
    c, h = giris(server)
    cevap.update(kategori="yol_kaldirim", aciliyet="yuksek", gerekce="Çukur", gecerlilik="gecerli", uyari="")
    gercek = bildir(c, h).json()
    cevap.update(gecerlilik="supheli", uyari="Fotoğraf uyuşmuyor.")
    sahte = bildir(c, h, enlem="41.0101", boylam="28.9501").json()
    assert not sahte["birlesti"] and sahte["kayit_id"] != gercek["kayit_id"]
    assert sahte["birimler"] == ["Beyaz Masa"]


def test_gecerli_bildirim_eskisi_gibi(ortam):
    server, cevap, _ = ortam
    cevap.update(kategori="yol_kaldirim", aciliyet="orta", gerekce="Çukur", gecerlilik="gecerli", uyari="")
    c, h = giris(server)
    j = bildir(c, h, etiketler=["Güvenlik riski"]).json()
    assert j["birimler"] == ["İBB Yol Bakım"] and j["aciliyet"] == 4 and j["gecerlilik"] == "gecerli"


# ---------- Vatandaşın seçtiği kategori ipucudur, kararı yapay zekâ verir ----------

def test_yanlis_secilen_kategoriler_o_birimlere_gitmez(ortam):
    """Ekran görüntüsündeki durum: yola taşan kanalizasyon; vatandaş Su'yu seçmeyip diğer üçünü seçti."""
    server, cevap, _ = ortam
    import db
    cevap.update(kategori="su_kanalizasyon", ek_kategoriler=[], aciliyet="kritik",
                 gerekce="Su baskını ve çevreye pis su yayılma riski.", gecerlilik="gecerli", uyari="")
    c, h = giris(server)
    j = bildir(c, h, fotolu=True, metin="su taşmış rezil olduk",
               kategoriler=["Yol ve kaldırım", "Çöp ve temizlik", "Elektrik ve aydınlatma"],
               etiketler=["Trafiği engelliyor", "Güvenlik riski", "Acil müdahale gerekli"],
               vatandas_derecesi="5").json()
    assert j["birimler"] == ["İSKİ"]
    assert j["kategoriler"] == ["Su ve kanalizasyon"]
    assert j["aciliyet"] == 5
    assert "gönderilmedi" in j["gerekce"]
    kayit = next(b for b in db.tum_bildirimler() if b["id"] == j["kayit_id"])
    assert kayit["kategori"] == "Su ve kanalizasyon"
    assert any("Vatandaş ayrıca" in n for n in j["kurallar"])


def test_yapay_zekanin_gordugu_ek_sorun_ikinci_birime_gider(ortam):
    server, cevap, _ = ortam
    cevap.update(kategori="su_kanalizasyon", ek_kategoriler=["yol_kaldirim"], aciliyet="yuksek",
                 gerekce="Patlak boru yolu çökertmiş.", gecerlilik="gecerli", uyari="")
    c, h = giris(server)
    j = bildir(c, h, metin="Su borusu patladı, sular asfaltı oydu, yol çöktü",
               kategoriler=["Su ve kanalizasyon", "Yol ve kaldırım"]).json()
    assert set(j["birimler"]) == {"İSKİ", "İBB Yol Bakım"}
    assert j["birimler"][0] == "İSKİ"
    assert "gönderilmedi" not in j["gerekce"]


def test_yapay_zeka_diger_derse_beyaz_masa_yonlendirir(ortam):
    server, cevap, _ = ortam
    cevap.update(kategori="diger", ek_kategoriler=[], aciliyet="dusuk",
                 gerekce="Hatalı park.", gecerlilik="gecerli", uyari="")
    c, h = giris(server)
    j = bildir(c, h, metin="Kaldırıma araç park edilmiş, geçemiyoruz",
               kategoriler=["Yol ve kaldırım"]).json()
    assert j["birimler"] == ["Beyaz Masa"]
    assert "Beyaz Masa" in j["gerekce"]


def test_yapay_zeka_yoksa_vatandasin_secimi_kullanilir(ortam, monkeypatch):
    """Gemini cevap veremezse (kota, internet) eskisi gibi: vatandaşın seçtiği kategoriler."""
    server, _, _ = ortam
    import ai

    def bozuk(metin, foto_yolu):
        raise RuntimeError("Gemini cevap vermedi")
    monkeypatch.setattr(ai, "_model_fn", bozuk)
    c, h = giris(server)
    j = bildir(c, h, metin="Çukur var, yanında çöpler birikmiş",
               kategoriler=["Yol ve kaldırım", "Çöp ve temizlik"]).json()
    assert {"İBB Yol Bakım", "İSTAÇ"} <= set(j["birimler"])
    assert j["kaynak"] == "kural tabanlı yedek"
