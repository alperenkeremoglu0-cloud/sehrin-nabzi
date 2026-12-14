"""Uygulama + yönlendirme motoru entegrasyon testleri:  pytest -q testler/"""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    import db
    import guvenlik
    import server
    monkeypatch.setattr(db, "DB_YOLU", tmp_path / "test.db")
    monkeypatch.setattr(guvenlik, "YUKLEME_KLASORU", tmp_path / "uploads")
    monkeypatch.setattr(server, "ANAHTAR_DOSYASI", tmp_path / "anahtar.txt")
    server._denemeler.clear()
    db.tablo_olustur()
    db.kullanici_ekle("iski", "i@x.com", "Birim Sorumlusu", "Guclu1234", rol="birim", birim="İSKİ")
    db.kullanici_ekle("ayedas", "a@x.com", "Birim Sorumlusu", "Guclu1234", rol="birim", birim="AYEDAŞ")
    db.kullanici_ekle("yol", "y@x.com", "Birim Sorumlusu", "Guclu1234", rol="birim", birim="İBB Yol Bakım")
    db.kullanici_ekle("koord", "k@x.com", "Koordinasyon", "Guclu1234", rol="yonetici")
    return server


def giris(server, kadi, sifre="Guclu1234"):
    c = TestClient(server.app)
    r = c.post("/api/giris", json={"kullanici_adi": kadi, "sifre": sifre})
    assert r.status_code == 200, r.text
    return c, {"X-CSRF-Token": r.json()["csrf"]}


def vatandas(server, kadi="vat"):
    import db
    db.kullanici_ekle(kadi, f"{kadi}@x.com", "Ali Veli", "Guclu1234")
    return giris(server, kadi)


def ornek_foto():
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (120, 120, 120)).save(buf, "JPEG")
    return {"foto": ("a.jpg", buf.getvalue(), "image/jpeg")}


def bildir(c, h, fotolu=True, **ek):
    """Fotoğraf zorunlu olduğu için varsayılan olarak küçük bir test fotoğrafı eklenir."""
    veri = {"metin": "Sokakta büyük çukur var, tehlikeli", "ilce": "Fatih", "enlem": "41.0100", "boylam": "28.9500",
            "kategoriler": ["Yol ve kaldırım"], **ek}
    return c.post("/api/bildirim", headers=h, data=veri, files=ornek_foto() if fotolu else None)


def test_su_ve_elektrik_kritik_ve_iki_birime(ortam):
    c, h = vatandas(ortam)
    r = bildir(c, h, metin="Parktaki su birikintisine elektrik kablosu sarkmış", ilce="Üsküdar",
               enlem="41.0230", boylam="29.0150", kategoriler=["Su ve kanalizasyon"]).json()
    assert r["aciliyet"] == 5 and r["birimler"] == ["İSKİ", "AYEDAŞ"]
    assert "112" in r["vatandasa_mesaj"]


def test_elektrik_yakaya_gore(ortam):
    c, h = vatandas(ortam)
    avrupa = bildir(c, h, metin="Sokak lambası yanmıyor, karanlık", kategoriler=["Elektrik ve aydınlatma"]).json()
    anadolu = bildir(c, h, metin="Sokak lambası yanmıyor, karanlık", ilce="Kadıköy", enlem="40.99", boylam="29.03",
                     kategoriler=["Elektrik ve aydınlatma"]).json()
    assert avrupa["birimler"] == ["BEDAŞ"] and anadolu["birimler"] == ["AYEDAŞ"]


def test_tekrar_bildirim_birlesir_ve_birim_tek_kayit_gorur(ortam):
    c1, h1 = vatandas(ortam, "vat1")
    c2, h2 = vatandas(ortam, "vat2")
    r1 = bildir(c1, h1).json()
    r2 = bildir(c2, h2, enlem="41.0101", boylam="28.9501").json()
    assert r2["birlesti"] and r2["kayit_id"] == r1["kayit_id"] and r2["bildirim_sayisi"] == 2
    u, _ = giris(ortam, "yol")
    liste = u.get("/api/birim/bildirimler").json()["bildirimler"]
    assert [d["id"] for d in liste] == [r1["kayit_id"]] and liste[0]["bildirim_sayisi"] == 2


def test_uc_bildirimde_aciliyet_artar(ortam):
    istemciler = [vatandas(ortam, f"vat{i}") for i in range(3)]
    sonuc = [bildir(c, h, metin="Kaldırımda küçük kırık var", enlem=f"41.010{i}").json() for i, (c, h) in enumerate(istemciler)]
    assert sonuc[2]["aciliyet"] == sonuc[0]["aciliyet"] + 1


def test_birim_durumu_tekrar_bildirimlere_yansir(ortam):
    c1, h1 = vatandas(ortam, "vat1")
    c2, h2 = vatandas(ortam, "vat2")
    r1 = bildir(c1, h1).json()
    bildir(c2, h2, enlem="41.0101")
    u, uh = giris(ortam, "yol")
    assert u.patch(f"/api/birim/bildirim/{r1['kayit_id']}", headers=uh, json={"durum": "İşlemde", "aciliyet": 4, "not": "Ekip yolda"}).status_code == 200
    assert c2.get("/api/bildirimlerim").json()[0]["durum"] == "İşlemde"


def test_birim_baska_birimin_kaydini_guncelleyemez(ortam):
    c, h = vatandas(ortam)
    r = bildir(c, h).json()
    u, uh = giris(ortam, "iski")
    assert u.patch(f"/api/birim/bildirim/{r['kayit_id']}", headers=uh, json={"durum": "Çözüldü", "aciliyet": 2}).status_code == 400


def test_vatandas_derecesi_en_fazla_bir_seviye_yukseltir(ortam):
    c, h = vatandas(ortam)
    r = bildir(c, h, metin="Parkta bank boyası dökülmüş", kategoriler=["Çöp ve temizlik"], vatandas_derecesi="5").json()
    assert r["aciliyet"] == 3  # yapay zekâ 2 dedi, vatandaş 5 dedi: en fazla +1


def test_kuyruk_sirasi_doner(ortam):
    c, h = vatandas(ortam)
    r = bildir(c, h).json()
    assert r["sira"] == 1 and r["acik_kayit"] == 1


def test_api_v1_anahtar_ister_ve_sozlesmeye_uyar(ortam):
    c = TestClient(ortam.app)
    govde = {"kaynak_id": "m-1", "metin": "Yolda kapağı açık rögar var", "konum": {"lat": 41.0119, "lng": 28.9402, "ilce": "Fatih"},
             "ai": {"kategori": "manhole", "aciliyet": "kritik", "gerekce": "Açık rögar", "guven": 0.9}}
    assert c.post("/api/v1/bildirimler", json=govde).status_code == 401
    k = {"X-API-Key": ortam.api_anahtari()}
    r = c.post("/api/v1/bildirimler", json=govde, headers=k)
    assert r.status_code == 201 and r.json()["birimler"] == ["İSKİ"] and r.json()["aciliyet"] == "kritik"
    assert c.post("/api/v1/bildirimler", json=govde, headers=k).json()["tekrar_gonderim"] is True
    bos = c.post("/api/v1/bildirimler", json={"metin": "anlamsız", "konum": {"lat": 41.03, "lng": 28.98}, "ai": None}, headers=k)
    assert bos.json()["birimler"] == ["Beyaz Masa"]


def test_koordinasyon_salt_okunur(ortam):
    c, h = vatandas(ortam)
    r = bildir(c, h).json()
    y, yh = giris(ortam, "koord")
    assert len(y.get("/api/yonetici/bildirimler").json()["bildirimler"]) == 1
    assert y.patch(f"/api/birim/bildirim/{r['kayit_id']}", headers=yh, json={"durum": "Çözüldü", "aciliyet": 2}).status_code == 403


def test_fotograf_yetkisi(ortam):
    c, h = vatandas(ortam)
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), "gray").save(buf, "JPEG")
    r = c.post("/api/bildirim", headers=h, data={"metin": "Su borusu patlak, sokağa su akıyor", "ilce": "Fatih",
               "kategoriler": ["Su ve kanalizasyon"]}, files={"foto": ("a.jpg", buf.getvalue(), "image/jpeg")}).json()
    foto = c.get("/api/bildirimlerim").json()[0]["foto"]
    iski, _ = giris(ortam, "iski")
    yol, _ = giris(ortam, "yol")
    assert r["foto"] and iski.get(f"/api/foto/{foto}").status_code == 200 and yol.get(f"/api/foto/{foto}").status_code == 404


def test_csrf_olmadan_bildirim_reddedilir(ortam):
    c, _ = vatandas(ortam)
    assert bildir(c, {}).status_code == 403


def test_fotografsiz_bildirim_400_ile_reddedilir(ortam):
    import sabitler as S
    c, h = vatandas(ortam)
    r = bildir(c, h, fotolu=False)
    assert r.status_code == 400 and r.json()["hata"] == S.FOTO_ZORUNLU_MESAJ
    assert c.get("/api/bildirimlerim").json() == []          # hiçbir kayıt oluşmadı
    # boş dosya adıyla gönderilen "fotoğraf" da fotoğrafsız sayılır
    r = c.post("/api/bildirim", headers=h, data={"metin": "Sokakta büyük çukur var, tehlikeli", "ilce": "Fatih",
               "kategoriler": ["Yol ve kaldırım"]}, files={"foto": ("", b"", "application/octet-stream")})
    assert r.status_code in (400, 422) and c.get("/api/bildirimlerim").json() == []


def test_kategori_siniri_yok_hepsi_secilebilir(ortam):
    import sabitler as S
    c, h = vatandas(ortam)
    r = bildir(c, h, metin="Sokakta çukur, çöp yığını, patlak boru ve yanmayan lamba var",
               kategoriler=list(S.KATEGORILER))
    assert r.status_code == 200, r.text
    assert set(S.KATEGORILER) <= set(r.json()["kategoriler"])
    assert bildir(c, h, kategoriler=[]).status_code in (400, 422)   # en az bir kategori şart
