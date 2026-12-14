"""v8: ortak sunucu, sabit demo hesapları, şifre değiştirme, başvuru iptali, reddetme:  pytest -q testler/"""
import asyncio

import pytest
from fastapi.testclient import TestClient

from test_entegrasyon import bildir, giris, ortam, vatandas  # noqa: F401  (fixture)


# ---------- Sabit demo hesapları ----------
def test_bos_veritabaninda_sabit_demo_hesaplari(tmp_path, monkeypatch):
    import db
    import sabitler as S
    monkeypatch.setattr(db, "DB_YOLU", tmp_path / "bos.db")
    db.tablo_olustur()
    yazilan = db.demo_hesaplarini_hazirla()
    assert len(yazilan) == len(S.DEMO_HESAPLARI)
    for kadi, rol, birim, _, sifre in S.DEMO_HESAPLARI:
        k = db.giris_yap(kadi, sifre)
        assert k["rol"] == rol and k["birim"] == birim
    assert db.demo_hesaplarini_hazirla() == []  # ikinci çalıştırma hiçbir şeyi değiştirmez


def test_eski_veritabani_bir_kez_sabit_sifreye_gecer_sonra_degisiklik_korunur(tmp_path, monkeypatch):
    import db
    monkeypatch.setattr(db, "DB_YOLU", tmp_path / "eski.db")
    db.tablo_olustur()
    db.kullanici_ekle("iski", "iski@demo.sehirnabzi.local", "Birim Sorumlusu", "RastgeleEski9", rol="birim", birim="İSKİ")
    db.kullanici_ekle("ali", "ali@x.com", "Ali Veli", "AliSifre123")             # vatandaş hesabına dokunulmaz
    db.demo_hesaplarini_hazirla()
    assert db.giris_yap("iski", "Iski2026")["birim"] == "İSKİ"
    assert db.giris_yap("ali", "AliSifre123")
    db.sifre_degistir(db.giris_yap("iski", "Iski2026")["id"], "Iski2026", "YeniIski2026x")
    db.demo_hesaplarini_hazirla()                                                 # yeniden başlatma
    assert db.giris_yap("iski", "YeniIski2026x")
    db.demo_hesaplarini_hazirla(sifirla=True)                                     # SIFRELERI_SIFIRLA.bat
    assert db.giris_yap("iski", "Iski2026")


# ---------- Şifre değiştirme ----------
def test_sifre_degistir_tum_roller_ve_diger_oturumlar_kapanir(ortam):
    c1, h1 = giris(ortam, "iski")
    c2, _ = giris(ortam, "iski")                       # aynı hesap başka bilgisayarda
    yanlis = c1.post("/api/sifre-degistir", headers=h1, json={"mevcut": "YanlisSifre1", "yeni": "YeniSifre123", "yeni2": "YeniSifre123"})
    assert yanlis.status_code == 400 and "Mevcut şifre" in yanlis.json()["hata"]
    zayif = c1.post("/api/sifre-degistir", headers=h1, json={"mevcut": "Guclu1234", "yeni": "kisa", "yeni2": "kisa"})
    assert zayif.status_code == 400
    ok = c1.post("/api/sifre-degistir", headers=h1, json={"mevcut": "Guclu1234", "yeni": "YeniSifre123", "yeni2": "YeniSifre123"})
    assert ok.status_code == 200
    assert c1.get("/api/birim/bildirimler").status_code == 200      # bu oturum açık kalır
    assert c2.get("/api/birim/bildirimler").status_code == 401      # diğer cihaz çıkış yapar
    giris(ortam, "iski", "YeniSifre123")
    c3, h3 = vatandas(ortam, "vatsifre")
    assert c3.post("/api/sifre-degistir", headers=h3, json={"mevcut": "Guclu1234", "yeni": "Vatandas999", "yeni2": "Vatandas999"}).status_code == 200


# ---------- Başvuru iptali ----------
def test_vatandas_beklemedeki_basvurusunu_iptal_eder_birim_listesinden_duser(ortam):
    c, h = vatandas(ortam)
    r = bildir(c, h).json()
    u, uh = giris(ortam, "yol")
    assert [d["id"] for d in u.get("/api/birim/bildirimler").json()["bildirimler"]] == [r["id"]]
    assert c.post(f"/api/bildirim/{r['id']}/iptal", headers=h).status_code == 200
    assert u.get("/api/birim/bildirimler").json()["bildirimler"] == []
    assert c.get("/api/bildirimlerim").json()[0]["durum"] == "İptal Edildi"
    assert c.post(f"/api/bildirim/{r['id']}/iptal", headers=h).status_code == 400          # ikinci kez olmaz
    p = u.patch(f"/api/birim/bildirim/{r['id']}", headers=uh, json={"durum": "İşlemde", "aciliyet": 3})
    assert p.status_code == 400


def test_islemdeki_veya_baskasinin_basvurusu_iptal_edilemez(ortam):
    c, h = vatandas(ortam, "vat1")
    d, dh = vatandas(ortam, "vat2")
    r = bildir(c, h).json()
    assert d.post(f"/api/bildirim/{r['id']}/iptal", headers=dh).status_code == 404
    u, uh = giris(ortam, "yol")
    u.patch(f"/api/birim/bildirim/{r['id']}", headers=uh, json={"durum": "İşlemde", "aciliyet": 4})
    assert c.post(f"/api/bildirim/{r['id']}/iptal", headers=h).status_code == 400


def test_ana_kayit_iptalinde_diger_vatandasin_bildirimi_kaybolmaz(ortam):
    c1, h1 = vatandas(ortam, "vat1")
    c2, h2 = vatandas(ortam, "vat2")
    r1 = bildir(c1, h1).json()
    r2 = bildir(c2, h2, enlem="41.0101", boylam="28.9501").json()
    assert r2["birlesti"]
    c1.post(f"/api/bildirim/{r1['id']}/iptal", headers=h1)
    u, _ = giris(ortam, "yol")
    liste = u.get("/api/birim/bildirimler").json()["bildirimler"]
    assert [d["id"] for d in liste] == [r2["id"]] and liste[0]["bildirim_sayisi"] == 1
    assert c2.get("/api/bildirimlerim").json()[0]["ana_id"] is None


def test_tekrar_bildirim_iptalinde_sayi_duser(ortam):
    c1, h1 = vatandas(ortam, "vat1")
    c2, h2 = vatandas(ortam, "vat2")
    r1 = bildir(c1, h1).json()
    r2 = bildir(c2, h2, enlem="41.0101", boylam="28.9501").json()
    c2.post(f"/api/bildirim/{r2['id']}/iptal", headers=h2)
    u, _ = giris(ortam, "yol")
    d = u.get("/api/birim/bildirimler").json()["bildirimler"][0]
    assert d["id"] == r1["id"] and d["bildirim_sayisi"] == 1 and d["ekler"] == []


# ---------- Reddetme ----------
def test_birim_reddeder_gerekce_zorunlu_vatandas_gorur(ortam):
    c1, h1 = vatandas(ortam, "vat1")
    c2, h2 = vatandas(ortam, "vat2")
    r1 = bildir(c1, h1).json()
    bildir(c2, h2, enlem="41.0101", boylam="28.9501")
    u, uh = giris(ortam, "yol")
    kisa = u.patch(f"/api/birim/bildirim/{r1['id']}", headers=uh, json={"durum": "Reddedildi", "aciliyet": 3, "red_gerekcesi": "hayır"})
    assert kisa.status_code == 400
    gerekce = "Bu alan özel mülk; ilçe belediyesine başvurunuz gerekiyor."
    ok = u.patch(f"/api/birim/bildirim/{r1['id']}", headers=uh, json={"durum": "Reddedildi", "aciliyet": 3, "red_gerekcesi": gerekce})
    assert ok.status_code == 200
    for c in (c1, c2):  # tekrar bildirim yapan vatandaş da görür
        b = c.get("/api/bildirimlerim").json()[0]
        assert b["durum"] == "Reddedildi" and b["red_gerekcesi"] == gerekce and b["red_eden"] == "İBB Yol Bakım"
    assert c1.post(f"/api/bildirim/{r1['id']}/iptal", headers=h1).status_code == 400
    # yeniden açılınca gerekçe temizlenir; yeni bildirim reddedilmiş kayda eklenmez
    c3, h3 = vatandas(ortam, "vat3")
    assert not bildir(c3, h3, enlem="41.0102", boylam="28.9502").json()["birlesti"]
    u.patch(f"/api/birim/bildirim/{r1['id']}", headers=uh, json={"durum": "İşlemde", "aciliyet": 3})
    assert c1.get("/api/bildirimlerim").json()[0]["red_gerekcesi"] is None


def test_birim_iptal_durumu_veremez(ortam):
    c, h = vatandas(ortam)
    r = bildir(c, h).json()
    u, uh = giris(ortam, "yol")
    assert u.patch(f"/api/birim/bildirim/{r['id']}", headers=uh, json={"durum": "İptal Edildi", "aciliyet": 3}).status_code == 400


# ---------- Canlı akış: vatandaş yalnızca kendi bildiriminin güncellemesini alır ----------
def test_canli_guncelleme_ilgili_vatandasa_gider(ortam):
    import server
    dongu = asyncio.new_event_loop()
    try:
        server._dongu = dongu
        q_sahip, q_diger, q_birim, q_baska_birim = (asyncio.Queue() for _ in range(4))
        server._aboneler[:] = [(q_sahip, {"rol": "vatandas", "id": 7}), (q_diger, {"rol": "vatandas", "id": 8}),
                               (q_birim, {"rol": "birim", "birim": "İSKİ"}), (q_baska_birim, {"rol": "birim", "birim": "İSTAÇ"})]
        server.yayinla("guncellendi", ["İSKİ"], {"id": 1, "durum": "İşlemde"}, kullanicilar=[7])
        dongu.run_until_complete(asyncio.sleep(0))
        assert [q.qsize() for q in (q_sahip, q_diger, q_birim, q_baska_birim)] == [1, 0, 1, 0]
    finally:
        server._aboneler.clear()
        server._dongu = None
        dongu.close()


def test_sabitler_yeni_durumlar_ve_afet_yok(ortam):
    s = TestClient(ortam.app).get("/api/sabitler").json()
    assert s["durum_etiket"]["Yeni"] == "Beklemede" and "İptal Edildi" not in s["birim_durumlari"]
    assert "afet_etiketleri" not in s


def test_eski_guvenlik_anahtari_kodlu_403(ortam):
    c, _ = vatandas(ortam)
    r = bildir(c, {"X-CSRF-Token": "eski"})
    assert r.status_code == 403 and r.headers.get("X-Hata-Kodu") == "csrf"


def test_cok_eski_veritabani_guncellenince_bildirim_eklenebilir(tmp_path, monkeypatch):
    """Rol listesinde 'yonetici' olmayan eski veritabanı: güncelleme diğer tabloların bağlarını bozmamalı."""
    import sqlite3

    import db
    yol = tmp_path / "eski.db"
    con = sqlite3.connect(yol)
    con.executescript("""
        CREATE TABLE kullanicilar (id INTEGER PRIMARY KEY AUTOINCREMENT, kullanici_adi TEXT UNIQUE NOT NULL,
            eposta TEXT UNIQUE NOT NULL, ad_soyad TEXT NOT NULL, sifre_hash TEXT NOT NULL,
            rol TEXT NOT NULL CHECK (rol IN ('vatandas', 'birim')), birim TEXT,
            hatali_giris INTEGER NOT NULL DEFAULT 0, kilit_bitis TEXT, olusturma TEXT NOT NULL);
        CREATE TABLE bildirimler (id INTEGER PRIMARY KEY AUTOINCREMENT, kullanici_id INTEGER REFERENCES kullanicilar(id),
            metin TEXT NOT NULL, foto TEXT, ilce TEXT NOT NULL, enlem REAL NOT NULL, boylam REAL NOT NULL,
            kategori TEXT NOT NULL, birim TEXT NOT NULL, aciliyet INTEGER NOT NULL, gerekce TEXT,
            durum TEXT NOT NULL DEFAULT 'Yeni', birim_notu TEXT, kaynak TEXT NOT NULL DEFAULT 'uygulama',
            tarih TEXT NOT NULL, guncelleme TEXT);
        INSERT INTO kullanicilar (kullanici_adi, eposta, ad_soyad, sifre_hash, rol, olusturma)
            VALUES ('eski', 'e@x.com', 'Eski Kişi', 'x', 'vatandas', '2026-12-01T10:00:00');
        INSERT INTO bildirimler (kullanici_id, metin, ilce, enlem, boylam, kategori, birim, aciliyet, tarih)
            VALUES (1, 'Eski bir çukur bildirimi', 'Fatih', 41.0, 28.95, 'Yol ve kaldırım', 'İBB Yol Bakım', 3, '2026-12-01T10:00:00');
    """)
    con.close()
    monkeypatch.setattr(db, "DB_YOLU", yol)
    db.tablo_olustur()
    r = db.bildirim_ekle({"kullanici_id": 1, "metin": "Yeni çukur bildirimi burada", "ilce": "Fatih", "enlem": 41.02,
                          "boylam": 28.95, "kategori": "Yol ve kaldırım", "birimler": ["İBB Yol Bakım"], "aciliyet": 3})
    assert r["id"] == 2
    with db.baglan() as c:
        assert c.execute("SELECT COUNT(*) FROM sqlite_master WHERE sql LIKE '%kullanicilar_eski%'").fetchone()[0] == 0
    db.kullanici_ekle("koord2", "k2@x.com", "Koordinasyon", "Sifre12345", rol="yonetici")  # yeni rol çalışır
