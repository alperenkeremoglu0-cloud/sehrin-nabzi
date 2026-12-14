"""Birim testleri:  pytest -q"""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.birimler import yonlendir
from app.veritabani import Veritabani

SET = json.loads((Path(__file__).resolve().parent / "test_verisi" / "ornek_bildirimler.json")
                 .read_text(encoding="utf-8"))


# ---------- yönlendirme tablosu ----------
@pytest.mark.parametrize("o", SET["ornekler"], ids=lambda o: o["id"])
def test_dogru_ai_cikti_dogru_birime_gider(o):
    """AI doğru kategori/aciliyet verirse, yönlendirme beklenen birimleri bulmalı."""
    b, k = o["beklenen"], o["konum"]
    y = yonlendir(b["kategori"], b["aciliyet"], o["metin"], None, k["lat"], k["lng"], k["ilce"])
    assert set(y["birimler"]) == set(b["birimler"])
    assert y["aciliyet"] == b["aciliyet"]


def test_dort_kategori_dogru_birime_gider():
    assert yonlendir("yol_kaldirim", "orta", "", ilce="Fatih")["birimler"] == ["YOL_BAKIM"]
    assert yonlendir("cop_temizlik", "orta", "", ilce="Fatih")["birimler"] == ["ISTAC"]
    assert yonlendir("su_kanalizasyon", "orta", "", ilce="Fatih")["birimler"] == ["ISKI"]
    assert yonlendir("elektrik_aydinlatma", "orta", "", ilce="Fatih")["birimler"] == ["BEDAS"]
    assert yonlendir("diger", "orta", "")["birimler"] == ["BEYAZ_MASA"]


def test_eski_kategoriler_beyaz_masaya_duser():
    # AI modülü eski bir kategori adı gönderirse bildirim kaybolmaz
    y = yonlendir("tehlikeli_yapi", "yuksek", "")
    assert y["birimler"] == ["BEYAZ_MASA"] and y["notlar"]


def test_gaz_artik_ozel_kural_degil():
    y = yonlendir("diger", "dusuk", "merdivenlerde hafif gaz kokusu var")
    assert y["aciliyet"] == "dusuk" and y["birimler"] == ["BEYAZ_MASA"]


@pytest.mark.parametrize("ham,kategori", [
    ("Pothole Issues", "yol_kaldirim"), ("Damaged Road issues", "yol_kaldirim"),
    ("Littering Garbage on Public Places Issues", "cop_temizlik"), ("Vandalism Issues", "cop_temizlik"),
    ("Broken Road Sign Issues", "diger"), ("Illegal Parking Issues", "diger"), ("Mixed Issues", "diger"),
    ("pothole", "yol_kaldirim"), ("crack", "yol_kaldirim"), ("manhole", "su_kanalizasyon"),
    ("D00", "yol_kaldirim"), ("D40", "yol_kaldirim"), ("alligator crack", "yol_kaldirim"), ("flood", "su_kanalizasyon"),
    ("Roads - Streetlight Maintenance", "elektrik_aydinlatma"),
    ("Z - Roads - Streetlight - Lens Cover Open", "elektrik_aydinlatma"),
    ("Z - Roads - Streetlight - Flickering or Cycling ON/OFF", "elektrik_aydinlatma"),
])
def test_veri_seti_siniflari_eslenir(ham, kategori):
    y = yonlendir(ham, "orta", "", ilce="Fatih")
    assert y["kategoriler"][0] == kategori
    assert any("Model sınıfı" in n for n in y["notlar"])


def test_ek_kategorilerde_ham_sinif():
    y = yonlendir("Pothole Issues", "orta", "", ek_kategoriler=["Littering Garbage on Public Places Issues"], ilce="Fatih")
    assert y["birimler"] == ["YOL_BAKIM", "ISTAC"]


def test_su_ve_elektrik_iki_birime_gider():
    y = yonlendir("su_kanalizasyon", "orta", "Su birikintisinin içinde kablo var", lat=41.03, lng=28.95, ilce="Fatih")
    assert y["aciliyet"] == "kritik"
    assert set(y["birimler"]) == {"ISKI", "BEDAS"}


def test_yagmur_kelimesi_yanlis_alarm_vermez():
    y = yonlendir("elektrik_aydinlatma", "orta", "Yağmurdan sonra elektrikler gitti lamba yanmıyor", ilce="Fatih")
    # 'elektrik' geçiyor ama su birikintisi yok -> kritik olmamalı
    assert y["aciliyet"] == "orta"


def test_yol_cukurunda_su_alarm_vermez():
    y = yonlendir("yol_kaldirim", "yuksek", "Asfaltta çukurlar oluştu, içleri su dolu", ilce="Fatih")
    assert y["aciliyet"] == "yuksek" and y["birimler"] == ["YOL_BAKIM"]


def test_yaka_secimi():
    assert yonlendir("elektrik_aydinlatma", "orta", "", ilce="Kadıköy")["birimler"] == ["AYEDAS"]
    assert yonlendir("elektrik_aydinlatma", "orta", "", ilce="Fatih")["birimler"] == ["BEDAS"]
    assert yonlendir("elektrik_aydinlatma", "orta", "")["birimler"] == ["BEDAS", "AYEDAS"]  # konum yok -> ikisi


def test_bilinmeyen_kategori_beyaz_masaya():
    y = yonlendir("uzayli_istilasi", "orta", "")
    assert y["birimler"] == ["BEYAZ_MASA"] and y["notlar"]


# ---------- veritabanı ----------
@pytest.fixture
def db(tmp_path):
    return Veritabani(tmp_path / "test.db")


def test_tekrar_bildirimler_birlesir_ve_aciliyet_artar(db):
    sonuclar = [db.bildirim_kaydet(b) for b in SET["tekrar_testi"]]
    assert sonuclar[0]["yeni_olay"] and not sonuclar[1]["yeni_olay"] and not sonuclar[2]["yeni_olay"]
    olay = sonuclar[-1]["olay"]
    assert olay["bildirim_sayisi"] == 3
    assert olay["aciliyet"] == "yuksek"  # 3 kişi bildirdi: orta -> yuksek
    assert len(db.olaylari_listele()) == 1


def test_uzak_bildirim_ayri_olay(db):
    a = {"metin": "çukur", "konum": {"lat": 41.0, "lng": 28.95}, "ai": {"kategori": "yol_kaldirim", "aciliyet": "orta"}}
    b = {**a, "konum": {"lat": 41.01, "lng": 28.95}}  # ~1.1 km uzakta
    db.bildirim_kaydet(a)
    assert db.bildirim_kaydet(b)["yeni_olay"]


def test_ayni_kaynak_id_iki_kez_kaydedilmez(db):
    b = {"kaynak_id": "mobil-123", "metin": "çukur", "konum": {"lat": 41.0, "lng": 28.95},
         "ai": {"kategori": "yol_kaldirim", "aciliyet": "orta"}}
    db.bildirim_kaydet(b)
    r = db.bildirim_kaydet(b)
    assert r["tekrar_gonderim"] and r["olay"]["bildirim_sayisi"] == 1


def test_ai_yoksa_beyaz_masa(db):
    r = db.bildirim_kaydet({"metin": "bir sorun var", "konum": {"lat": 41.0, "lng": 28.95}, "ai": None})
    assert r["olay"]["birimler"] == ["BEYAZ_MASA"]
    assert db.istatistik()["ai_hatali_bildirim"] == 1


def test_ai_yoksa_bile_su_ve_elektrik_yakalanir(db):
    r = db.bildirim_kaydet({"metin": "su birikintisine kablo düşmüş", "konum": {"lat": 41.0, "lng": 28.95, "ilce": "Fatih"}, "ai": None})
    assert r["olay"]["aciliyet"] == "kritik" and {"ISKI", "BEDAS"} <= set(r["olay"]["birimler"])


def test_oncelik_sirasi(db):
    for kat, ac, lat in [("cop_temizlik", "dusuk", 41.00), ("su_kanalizasyon", "kritik", 41.02), ("yol_kaldirim", "orta", 41.04)]:
        db.bildirim_kaydet({"metin": "", "konum": {"lat": lat, "lng": 28.95}, "ai": {"kategori": kat, "aciliyet": ac}})
    assert [o["aciliyet"] for o in db.olaylari_listele()] == ["kritik", "orta", "dusuk"]


# ---------- API ----------
@pytest.fixture
def istemci(tmp_path, monkeypatch):
    import app.main as m
    monkeypatch.setattr(m, "db", Veritabani(tmp_path / "api.db"))
    return TestClient(m.app)


def test_api_bildirim_akisi(istemci):
    r = istemci.post("/bildirimler", json={
        "metin": "Yolda kapağı açık rögar var", "konum": {"lat": 41.0119, "lng": 28.9402, "ilce": "Fatih"},
        "ai": {"kategori": "su_kanalizasyon", "aciliyet": "kritik", "gerekce": "açık rögar", "guven": 0.93}})
    assert r.status_code == 201
    j = r.json()
    assert j["aciliyet"] == "kritik" and j["birimler"] == ["İSKİ"] and "112" in j["vatandasa_mesaj"]

    assert istemci.get("/birimler/ISKI/kuyruk").json()[0]["id"] == j["olay_id"]
    assert istemci.get("/birimler/ISTAC/kuyruk").json() == []

    r = istemci.patch(f"/olaylar/{j['olay_id']}/durum", json={"durum": "cozuldu", "not": "kapak takıldı"})
    assert r.json()["durum"] == "cozuldu"
    detay = istemci.get(f"/olaylar/{j['olay_id']}").json()
    assert [d["durum"] for d in detay["durum_gecmisi"]] == ["birime_iletildi", "cozuldu"]
    assert istemci.get("/birimler/ISKI/kuyruk").json() == []


def test_api_ham_sinif_adi_kabul_edilir(istemci):
    r = istemci.post("/bildirimler", json={"metin": "", "konum": {"lat": 41.03, "lng": 28.95, "ilce": "Fatih"},
                                            "ai": {"kategori": "Pothole Issues", "aciliyet": "yuksek"}})
    assert r.status_code == 201 and r.json()["birimler"] == ["İBB Yol Bakım"]


def test_api_gecersiz_veri_reddedilir(istemci):
    assert istemci.post("/bildirimler", json={"metin": "konum yok"}).status_code == 422
    assert istemci.post("/bildirimler", json={"metin": "x", "konum": {"lat": 200, "lng": 0}}).status_code == 422
    assert istemci.get("/birimler/OLMAYAN/kuyruk").status_code == 404
