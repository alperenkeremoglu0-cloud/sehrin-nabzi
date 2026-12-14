"""Firestore merkezi veritabanı: iki ayrı bilgisayar (iki yerel kopya) aynı "Firestore"u paylaşır.

Gerçek Firestore yerine aynı arayüze sahip bellek içi sahte bir depo kullanılır (internet ve kota gerekmez).
"""
import threading
import time
from collections import defaultdict

import pytest
from fastapi.testclient import TestClient


class SahteBulut:
    """Paylaşılan 'Firestore': koleksiyon -> {belge_id: veri}"""
    def __init__(self):
        self.veri = {}
        self.dinleyiciler = []
        self.kilit = threading.Lock()
        self.cevrimdisi = False


class SahteDepo:
    proje_id = "sehirnabzi-test"

    def __init__(self, bulut):
        self.b = bulut

    def _kontrol(self):
        if self.b.cevrimdisi:
            raise ConnectionError("internet yok")

    def sunucu_zamani(self):
        return time.time()

    def yaz_toplu(self, islemler):
        self._kontrol()
        degisen = defaultdict(list)
        for kol, bid, veri in islemler:
            k = self.b.veri.setdefault(kol, {})
            if veri is None:
                if bid in k:
                    degisen[kol].append(("REMOVED", bid, k.pop(bid)))
            else:
                degisen[kol].append(("MODIFIED" if bid in k else "ADDED", bid, dict(veri)))
                k[bid] = dict(veri)
        for kol, d in degisen.items():
            for dk, cb in list(self.b.dinleyiciler):
                if dk == kol:
                    cb(d, False)

    def oku(self, kol, bid):
        self._kontrol()
        v = self.b.veri.get(kol, {}).get(bid)
        return dict(v) if v else None

    def dinle(self, kol, cb, son_dakika=None):
        self.b.dinleyiciler.append((kol, cb))
        cb([("ADDED", bid, dict(v)) for bid, v in self.b.veri.get(kol, {}).items()], True)
        return (kol, cb)

    def sayac(self, alan, adet):
        self._kontrol()
        with self.b.kilit:
            d = self.b.veri.setdefault("sayaclar", {}).setdefault("kimlik", {})
            d[alan] = d.get(alan, 0) + adet
            return d[alan]

    def sayac_ayarla(self, degerler):
        self.b.veri.setdefault("sayaclar", {}).setdefault("kimlik", {}).update(degerler)


@pytest.fixture()
def iki_bilgisayar(tmp_path, monkeypatch):
    import bulut
    import db
    import guvenlik
    import server
    ortak = SahteBulut()
    monkeypatch.setattr(server, "ANAHTAR_DOSYASI", tmp_path / "anahtar.txt")
    server._denemeler.clear()
    sunucu = {}

    def hazirla(ad, onceden=None):
        yol = tmp_path / f"{ad}.db"
        monkeypatch.setattr(db, "DB_YOLU", yol)
        monkeypatch.setattr(guvenlik, "YUKLEME_KLASORU", tmp_path / f"uploads_{ad}")
        db._kanca_degisti = db._kanca_yeni_id = None
        db.tablo_olustur()
        if onceden:
            onceden()
        durum = bulut.baslat(db, depo=SahteDepo(ortak), es_zamanli=True)
        sunucu[ad] = (yol, bulut.aktif(), durum)
        return durum

    def gec(ad):
        yol, s, _ = sunucu[ad]
        monkeypatch.setattr(db, "DB_YOLU", yol)
        monkeypatch.setattr(guvenlik, "YUKLEME_KLASORU", tmp_path / f"uploads_{ad}")
        db._kanca_degisti, db._kanca_yeni_id = s.tetikle, s.yeni_id
        monkeypatch.setattr(bulut, "_aktif", s)
        return s

    yield hazirla, gec, ortak, sunucu
    db._kanca_degisti = db._kanca_yeni_id = None
    bulut._aktif = None


def _rapor(db, kullanici_id, metin="Sokakta büyük çukur var, tehlikeli", enlem=41.0100, boylam=28.9500):
    return db.bildirim_ekle({"kullanici_id": kullanici_id, "metin": metin, "ilce": "Fatih", "enlem": enlem, "boylam": boylam,
                             "kategori": "Yol ve kaldırım", "kategoriler": ["Yol ve kaldırım"], "birimler": ["İBB Yol Bakım"],
                             "aciliyet": 3, "gerekce": "test"})


def test_ilk_bilgisayar_verisini_yukler_ikinci_merkezden_indirir(iki_bilgisayar):
    import db
    hazirla, gec, ortak, _ = iki_bilgisayar

    def eski_veri():
        db.kullanici_ekle("ali", "ali@x.com", "Ali Veli", "AliSifre123")
        db.kullanici_ekle("yolbakim", "y@x.com", "Birim", "YolBakim2026", rol="birim", birim="İBB Yol Bakım")
        _rapor(db, 1)
    a = hazirla("A", eski_veri)
    assert a["aktif"] and "yüklendi" in a["aciklama"]
    assert ortak.veri["sayaclar"]["kimlik"] == {"kullanicilar": 2, "bildirimler": 1}
    b = hazirla("B")
    assert b["aktif"] and "indiriliyor" in b["aciklama"]
    gec("B")
    assert db.giris_yap("ali", "AliSifre123")["kullanici_adi"] == "ali"          # aynı şifre her bilgisayarda
    assert [d["id"] for d in db.birim_bildirimleri("İBB Yol Bakım")] == [1]


def test_bildirim_ve_durum_iki_bilgisayar_arasinda_canli(iki_bilgisayar):
    import db
    hazirla, gec, _, _ = iki_bilgisayar
    hazirla("A", lambda: db.kullanici_ekle("yolbakim", "y@x.com", "Birim", "YolBakim2026", rol="birim", birim="İBB Yol Bakım"))
    hazirla("B")
    gec("B")
    vid = db.kullanici_ekle("ayse", "ayse@x.com", "Ayşe Kaya", "AyseSifre123")
    r = _rapor(db, vid)                                            # vatandaş B bilgisayarından bildirir
    gec("A")
    liste = db.birim_bildirimleri("İBB Yol Bakım")                 # birim A bilgisayarında görür
    assert [d["id"] for d in liste] == [r["id"]]
    db.durum_guncelle(r["id"], "İBB Yol Bakım", "İşlemde", 4, "Ekip yolda")
    gec("B")
    b = db.vatandas_bildirimleri(vid)[0]                           # vatandaş B'de güncel durumu görür
    assert b["durum"] == "İşlemde" and b["birim_notu"] == "Ekip yolda" and b["aciliyet"] == 4


def test_kimlik_numaralari_cakismaz_ve_tekrar_bildirim_birlesir(iki_bilgisayar):
    import db
    hazirla, gec, _, _ = iki_bilgisayar
    hazirla("A")
    hazirla("B")
    gec("A")
    u1 = db.kullanici_ekle("vat1", "v1@x.com", "Vat Bir", "Sifre12345")
    r1 = _rapor(db, u1)
    gec("B")
    u2 = db.kullanici_ekle("vat2", "v2@x.com", "Vat İki", "Sifre12345")
    r2 = _rapor(db, u2, enlem=41.0101, boylam=28.9501)            # aynı çukur, diğer bilgisayardan
    assert u1 != u2 and r1["id"] != r2["id"]
    assert r2["ana_id"] == r1["id"] and r2["toplam"] == 2
    gec("A")
    d = db.birim_bildirimleri("İBB Yol Bakım")
    assert len(d) == 1 and d[0]["bildirim_sayisi"] == 2


def test_sifre_degisikligi_ve_iptal_tum_bilgisayarlarda(iki_bilgisayar):
    import db
    hazirla, gec, _, _ = iki_bilgisayar
    hazirla("A")
    hazirla("B")
    gec("A")
    db.demo_hesaplarini_hazirla()
    k = db.giris_yap("iski", "Iski2026")
    db.sifre_degistir(k["id"], "Iski2026", "YeniIski2026x")
    vid = db.kullanici_ekle("can", "can@x.com", "Can Er", "Sifre12345")
    r = _rapor(db, vid)
    db.vatandas_iptal(r["id"], vid)
    gec("B")
    assert db.giris_yap("iski", "YeniIski2026x")["birim"] == "İSKİ"
    assert db.demo_hesaplarini_hazirla() == []                     # B açılışında şifreler sıfırlanmaz
    assert db.birim_bildirimleri("İBB Yol Bakım") == []
    assert db.vatandas_bildirimleri(vid)[0]["durum"] == "İptal Edildi"


def test_canli_olay_diger_bilgisayara_gider(iki_bilgisayar):
    hazirla, gec, _, sunucu = iki_bilgisayar
    hazirla("A")
    hazirla("B")
    gelen_a, gelen_b = [], []
    sunucu["A"][1].olay_dinleyici = lambda *a: gelen_a.append(a)
    sunucu["B"][1].olay_dinleyici = lambda *a: gelen_b.append(a)
    sunucu["A"][1].olay_gonder("yeni", ["İSKİ"], {"id": 7, "aciliyet": 5})
    assert gelen_b == [("yeni", ["İSKİ"], {"id": 7, "aciliyet": 5}, [])] and gelen_a == []


def test_fotograf_baska_bilgisayardan_gorulur(iki_bilgisayar, tmp_path):
    import io

    import db
    import server
    from PIL import Image
    hazirla, gec, _, sunucu = iki_bilgisayar
    hazirla("A")
    hazirla("B")
    gec("A")
    db.kullanici_ekle("yolbakim", "y@x.com", "Birim", "YolBakim2026", rol="birim", birim="İBB Yol Bakım")
    vid = db.kullanici_ekle("deniz", "d@x.com", "Deniz Ak", "Sifre12345")
    tampon = io.BytesIO(); Image.new("RGB", (900, 700), (90, 90, 90)).save(tampon, "JPEG")
    import guvenlik
    kayit = guvenlik.foto_kaydet(tampon.getvalue())
    sunucu["A"][1].foto_yukle(kayit["ad"], guvenlik.YUKLEME_KLASORU / kayit["ad"])
    r = db.bildirim_ekle({"kullanici_id": vid, "metin": "Fotoğraflı çukur bildirimi burada", "foto": kayit["ad"], "ilce": "Fatih",
                          "enlem": 41.02, "boylam": 28.96, "kategori": "Yol ve kaldırım", "birimler": ["İBB Yol Bakım"], "aciliyet": 3})
    gec("B")
    assert not (guvenlik.YUKLEME_KLASORU / kayit["ad"]).exists()
    c = TestClient(server.app)
    g = c.post("/api/giris", json={"kullanici_adi": "yolbakim", "sifre": "YolBakim2026"})
    assert g.status_code == 200
    f = c.get(f"/api/foto/{kayit['ad']}")
    assert f.status_code == 200 and f.content[:2] == b"\xff\xd8"
    assert r["id"] in [d["id"] for d in c.get("/api/birim/bildirimler").json()["bildirimler"]]


def test_internet_kesilince_degisiklik_sirada_bekler(iki_bilgisayar):
    import db
    hazirla, gec, ortak, sunucu = iki_bilgisayar
    hazirla("A")
    hazirla("B")
    gec("A")
    db.kullanici_ekle("ece", "e@x.com", "Ece Su", "Sifre12345")
    k = db.giris_yap("ece", "Sifre12345")
    ortak.cevrimdisi = True
    db.sifre_degistir(k["id"], "Sifre12345", "YeniSifre999")        # yerelde yapılır, sıraya girer
    assert sunucu["A"][1].durum()["bekleyen"] > 0
    ortak.cevrimdisi = False
    sunucu["A"][1].gonder()
    gec("B")
    assert db.giris_yap("ece", "YeniSifre999")


def test_anahtar_yoksa_yerel_calisir(tmp_path, monkeypatch):
    import bulut
    import db
    monkeypatch.setattr(db, "DB_YOLU", tmp_path / "yerel.db")
    monkeypatch.setattr(bulut, "ANAHTAR_DOSYASI", tmp_path / "yok.json")
    monkeypatch.delenv("FIREBASE_ANAHTARI", raising=False)
    db.tablo_olustur()
    d = bulut.baslat(db)
    assert d["aktif"] is False and db._kanca_degisti is None
    db.kullanici_ekle("yerel", "yerel@x.com", "Yerel Kişi", "Sifre12345")
    with db.baglan() as con:
        assert con.execute("SELECT COUNT(*) FROM degisiklikler").fetchone()[0] == 0  # kuyruk birikmez
