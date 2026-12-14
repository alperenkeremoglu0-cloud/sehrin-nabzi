"""v8.5: denizin üstüne konum seçilemez + örnek (demo) bildirimler 2'ye iner.   pytest -q testler/"""
import json
from pathlib import Path

import pytest

from test_entegrasyon import bildir, giris, ortam, vatandas  # noqa: F401  (ortam bir pytest fixture'ı)

DENIZ = {
    "Boğaz (Bebek açığı)": (41.078, 29.052),
    "Boğaz (Beşiktaş-Üsküdar arası)": (41.035, 29.01),
    "Marmara (Kadıköy açığı)": (40.965, 29.0),
    "Haliç": (41.032, 28.962),
    "Adalar-Kartal arası": (40.885, 29.16),
    "Karadeniz (Kilyos açığı)": (41.30, 29.03),
}
KARA = {
    "Moda": (40.983, 29.026),
    "Taksim": (41.037, 28.985),
    "Büyükada": (40.857, 29.12),
    "Beşiktaş sahili": (41.0418, 29.0050),
    "Bebek sahil yolu": (41.0768, 29.0437),
    "Eminönü": (41.0170, 28.9705),
}


def test_karada_mi_deniz_ve_kara_noktalari():
    import guvenlik as G
    for ad, (a, b) in DENIZ.items():
        assert not G.karada_mi(a, b), f"{ad} denizde olmalı"
    for ad, (a, b) in KARA.items():
        assert G.karada_mi(a, b), f"{ad} karada olmalı"


def test_tum_ilce_merkezleri_karada():
    import guvenlik as G
    import sabitler as S
    assert [i for i, (a, b) in S.ILCELER.items() if not G.karada_mi(a, b)] == []


def test_konum_kontrol_denizi_reddeder():
    import guvenlik as G
    import sabitler as S
    with pytest.raises(ValueError, match="denizde"):
        G.konum_kontrol(*DENIZ["Haliç"])
    assert G.konum_kontrol(*KARA["Moda"]) == KARA["Moda"]
    assert "denizde" in S.DENIZ_MESAJ


def test_denizdeki_noktaya_bildirim_400(ortam):
    import sabitler as S
    c, h = vatandas(ortam)
    enlem, boylam = DENIZ["Boğaz (Beşiktaş-Üsküdar arası)"]
    r = bildir(c, h, ilce="Beşiktaş", enlem=str(enlem), boylam=str(boylam))
    assert r.status_code == 400 and r.json()["hata"] == S.DENIZ_MESAJ
    assert c.get("/api/bildirimlerim").json() == []
    # karadaki nokta kabul edilir
    enlem, boylam = KARA["Beşiktaş sahili"]
    assert bildir(c, h, ilce="Beşiktaş", enlem=str(enlem), boylam=str(boylam)).status_code == 200
    # yakındaki bildirim sorgusu da denizdeki noktayı reddeder
    enlem, boylam = DENIZ["Haliç"]
    assert c.get(f"/api/yakindaki?enlem={enlem}&boylam={boylam}").status_code == 400


def test_kara_verisi_tarayiciya_sunulur(ortam):
    from fastapi.testclient import TestClient
    c = TestClient(ortam.app)
    sab = c.get("/api/sabitler").json()
    assert sab["kara_verisi"] == "/static/veri/istanbul-kara.json" and "denizde" in sab["deniz_mesaj"]
    r = c.get(sab["kara_verisi"])
    assert r.status_code == 200
    veri = r.json()
    assert len(veri["poligonlar"]) >= 2 and "OpenStreetMap" in veri["lisans"]


def _ornek_ekle(db, metin, kaynak="ornek", ana_id=None, kullanici_id=None, enlem=41.0429, boylam=29.0071):
    return db.bildirim_ekle({"metin": metin, "ilce": "Beşiktaş", "enlem": enlem, "boylam": boylam,
                             "kategori": "Yol ve kaldırım", "kategoriler": ["Yol ve kaldırım"],
                             "birimler": ["İBB Yol Bakım"], "aciliyet": 3, "notlar": [], "etiketler": [],
                             "gerekce": "test", "kaynak": kaynak, "kullanici_id": kullanici_id})


def test_ornek_bildirimler_ikiye_iner_gercekler_kalir(ortam):
    import db
    # eski kurulum: çok sayıda örnek + bir gerçek vatandaş bildirimi (bir örneğe eklenmiş olabilir)
    db.kullanici_ekle("gercek", "g@x.com", "Gerçek Vatandaş", "Guclu1234")
    with db.baglan() as con:
        vid = con.execute("SELECT id FROM kullanicilar WHERE kullanici_adi = 'gercek'").fetchone()[0]
    ilk = _ornek_ekle(db, "Rögar kapağı açık, gece hiç görünmüyor, biri düşecek.")
    for i in range(5):
        _ornek_ekle(db, f"Örnek bildirim {i}", enlem=40.99 + i * 0.01, boylam=28.90)
    _ornek_ekle(db, db.ORNEK_KALACAK[0], enlem=41.10, boylam=29.02)
    _ornek_ekle(db, db.ORNEK_KALACAK[1], enlem=40.9912, boylam=29.0302)
    gercek = _ornek_ekle(db, "Gerçek: aynı rögar hâlâ açık", kaynak="uygulama", kullanici_id=vid)  # 'ilk' örneğe eklenir
    with db.baglan() as con:
        ana = con.execute("SELECT ana_id FROM bildirimler WHERE id = ?", (gercek["id"],)).fetchone()[0]
    assert ana == ilk["id"]          # gerçekten bir örneğe eklenmiş olsun

    silinen = db.ornek_bildirimleri_azalt()
    assert silinen == 6
    with db.baglan() as con:
        ornekler = [r[0] for r in con.execute("SELECT metin FROM bildirimler WHERE kaynak = 'ornek'")]
        g = con.execute("SELECT ana_id FROM bildirimler WHERE id = ?", (gercek["id"],)).fetchone()
        birimler = [r[0] for r in con.execute("SELECT birim FROM bildirim_birim WHERE bildirim_id = ?", (gercek["id"],))]
        yetim = con.execute("SELECT COUNT(*) FROM bildirimler b WHERE ana_id IS NOT NULL AND NOT EXISTS "
                            "(SELECT 1 FROM bildirimler a WHERE a.id = b.ana_id)").fetchone()[0]
    assert sorted(ornekler) == sorted(db.ORNEK_KALACAK)
    assert g is not None and g["ana_id"] is None and birimler == ["İBB Yol Bakım"]   # gerçek bildirim korundu
    assert yetim == 0
    assert db.ornek_bildirimleri_azalt() == 0      # bir kez çalışır


def test_yeni_kurulumda_yalnizca_iki_ornek(ortam):
    import db
    import yonetim
    yonetim.ornek_veri()
    with db.baglan() as con:
        assert con.execute("SELECT COUNT(*) FROM bildirimler WHERE kaynak = 'ornek'").fetchone()[0] == 2
    assert db.ornek_bildirimleri_azalt() == 0      # yeni kurulumda temizlik gerekmez


def test_arayuzde_yeni_isim():
    kok = Path(__file__).resolve().parent.parent
    html = (kok / "static" / "index.html").read_text(encoding="utf-8")
    js = (kok / "static" / "app.js").read_text(encoding="utf-8")
    assert "<title>Şehrin Nabzı" in html and "Şehrin <b>Nabzı</b>" in html
    assert "ŞehirNabzı" not in html and "ŞehirNabzı" not in js
    assert json.loads((kok / "static" / "veri" / "istanbul-kara.json").read_text(encoding="utf-8"))["kiyi_toleransi_m"] == 40


def test_mobilde_deniz_kontrolu_ve_yeni_isim():
    kok = Path(__file__).resolve().parent.parent / "static" / "mobil"
    temel = (kok / "temel.js").read_text(encoding="utf-8")
    bildir = (kok / "ekranlar" / "bildir.js").read_text(encoding="utf-8")
    manifest = json.loads((kok / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert "karadaMi," in temel and "function karadaMi(" in temel          # SN.karadaMi dışa açık
    assert "SN.karadaMi" in bildir                                          # haritaya dokunma denizde engellenir
    assert "/static/veri/istanbul-kara.json" in (kok / "sw.js").read_text(encoding="utf-8")
    assert manifest["name"] == "Şehrin Nabzı" and manifest["short_name"] == "Şehrin Nabzı"
    assert "<title>Şehrin Nabzı</title>" in (kok / "index.html").read_text(encoding="utf-8")
