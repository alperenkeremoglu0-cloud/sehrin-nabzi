"""Mobil (telefon) uygulaması testleri:  pytest -q testler/

Sunucunun /m adreslerini, sayfanın kullandığı her dosyanın gerçekten var olduğunu, telefona ekleme için
gereken uygulama tanımını (manifest) ve simgeleri, ekip kurallarını (satır içi kod yok, innerHTML yok,
her ekran SN.ekranEkle ile ve benzersiz adla kaydolur) denetler.
"""
import io
import json
import re
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from test_entegrasyon import ortam  # noqa: F401  (fixture: geçici veritabanı)

MOBIL = Path(__file__).resolve().parent.parent / "static" / "mobil"


def istemci(server):
    return TestClient(server.app)


def test_m_adresi_uygulamaya_yonlendirir(ortam):
    r = istemci(ortam).get("/m", follow_redirects=False)
    assert r.status_code in (307, 308) and r.headers["location"] == "/m/"


def test_m_sayfasi_guvenlik_basliklariyla_gelir(ortam):
    r = istemci(ortam).get("/m/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-cache"
    assert '<link rel="manifest" href="/m/manifest.webmanifest">' in r.text


def test_sayfanin_kullandigi_her_dosya_var(ortam):
    c = istemci(ortam)
    html = c.get("/m/").text
    adresler = re.findall(r'(?:src|href)="(/(?:static|m)/[^"]+)"', html)
    assert len(adresler) >= 10
    for adres in adresler:
        assert c.get(adres).status_code == 200, adres


def test_satir_ici_kod_yok(ortam):
    """CSP script-src 'self': satır içi <script> ve onclick="..." tarayıcıda çalışmaz."""
    html = istemci(ortam).get("/m/").text
    for etiket in re.findall(r"<script\b[^>]*>", html):
        assert "src=" in etiket, etiket
    assert not re.search(r"\son[a-z]+\s*=", html)


def test_manifest_telefona_eklemeye_uygun(ortam):
    c = istemci(ortam)
    r = c.get("/m/manifest.webmanifest")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/manifest+json")
    m = json.loads(r.text)
    assert m["start_url"] == "/m/" and m["scope"] == "/m/" and m["display"] == "standalone"
    assert m["name"] and m["short_name"]
    boyutlar = set()
    for simge in m["icons"]:
        g = c.get(simge["src"])
        assert g.status_code == 200 and g.headers["content-type"] == "image/png", simge["src"]
        genislik, yukseklik = Image.open(io.BytesIO(g.content)).size
        assert simge["sizes"] == f"{genislik}x{yukseklik}", simge["src"]
        boyutlar.add(simge["sizes"])
    assert {"192x192", "512x512"} <= boyutlar
    assert any(s.get("purpose") == "maskable" for s in m["icons"])


def test_service_worker_m_altindan_sunulur_ve_kabuk_dosyalari_var(ortam):
    c = istemci(ortam)
    r = c.get("/m/sw.js")
    assert r.status_code == 200 and "javascript" in r.headers["content-type"]
    assert r.headers["service-worker-allowed"] == "/m/"
    kabuk = re.search(r"const KABUK = \[(.*?)\];", r.text, re.S).group(1)
    for adres in re.findall(r'"([^"]+)"', kabuk):
        assert c.get(adres).status_code == 200, adres
    assert "/api/" in r.text  # api istekleri saklanmaz kuralı yerinde


def test_mobil_kodunda_innerhtml_yok():
    """Ekip kuralı: kullanıcı yazıları her zaman SN.h ile düz metin basılır (XSS'e karşı)."""
    yasak = re.compile(r"\.(?:inner|outer)HTML\s*\+?=|insertAdjacentHTML|document\.write")
    for dosya in MOBIL.rglob("*.js"):
        assert not yasak.search(dosya.read_text(encoding="utf-8")), dosya.name


def test_her_ekran_bir_kez_ve_benzersiz_adla_kaydolur():
    adlar = []
    for dosya in sorted((MOBIL / "ekranlar").glob("*.js")):
        metin = dosya.read_text(encoding="utf-8")
        assert metin.count("SN.ekranEkle(") == 1, dosya.name
        adlar += re.findall(r'SN\.ekranEkle\(\{\s*ad:\s*"([a-z0-9_-]+)"', metin)
    assert len(adlar) == len(set(adlar)) >= 3
    # index.html her ekranın betiğini ve stilini yükler
    html = (MOBIL / "index.html").read_text(encoding="utf-8")
    for dosya in (MOBIL / "ekranlar").glob("*.js"):
        assert f"/static/mobil/ekranlar/{dosya.name}" in html, dosya.name


def test_surumler_eslesir():
    """temel.js ve sw.js aynı sürümü taşır (önbellek tazelenmesi için birlikte artırılır)."""
    temel = re.search(r'const SURUM = "([^"]+)"', (MOBIL / "temel.js").read_text(encoding="utf-8")).group(1)
    sw = re.search(r'const SURUM = "sn-mobil-([^"]+)"', (MOBIL / "sw.js").read_text(encoding="utf-8")).group(1)
    assert temel == sw


def test_mobil_masaustu_uclarini_kullanir(ortam):
    """Telefon uygulaması ayrı bir sunucu ucu istemez: giriş ve bildirim akışı masaüstüyle aynı."""
    import db
    db.kullanici_ekle("vat", "v@x.com", "Ali Veli", "Guclu1234")
    c = istemci(ortam)
    j = c.post("/api/giris", json={"kullanici_adi": "vat", "sifre": "Guclu1234"}).json()
    assert j["kullanici"]["rol"] == "vatandas" and j["csrf"]
    b = io.BytesIO()
    Image.new("RGB", (64, 48), "gray").save(b, "JPEG")
    r = c.post("/api/bildirim", headers={"X-CSRF-Token": j["csrf"]},
               data={"metin": "Rögar kapağı açık, biri düşebilir", "ilce": "Kadıköy", "enlem": "40.990000", "boylam": "29.029000",
                     "kategoriler": ["Su ve kanalizasyon"], "etiketler": ["Güvenlik riski"]},
               files={"foto": ("bildirim.jpg", b.getvalue(), "image/jpeg")})
    assert r.status_code == 200, r.text
    assert r.json()["kayit_id"] and c.get("/api/bildirimlerim").json()[0]["id"] == r.json()["kayit_id"]
