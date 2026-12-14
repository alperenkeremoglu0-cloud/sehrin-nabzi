"""İnternet linki (Cloudflare tüneli): gerçek istemci adresi, hız sınırı, link ayrıştırma."""
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from test_entegrasyon import ortam  # noqa: F401  (fixture)


def test_tunelden_gelen_istekte_gercek_ip_kullanilir(ortam):
    # Cloudflare tüneli bu bilgisayardan (127.0.0.1) bağlanır; her kullanıcı kendi hız sınırına sahip olmalı
    c = TestClient(ortam.app, client=("127.0.0.1", 50000))
    for _ in range(10):
        assert c.post("/api/giris", json={"kullanici_adi": "iski", "sifre": "Yanlis1234"},
                      headers={"CF-Connecting-IP": "203.0.113.5"}).status_code in (400,)
    assert c.post("/api/giris", json={"kullanici_adi": "iski", "sifre": "Yanlis1234"},
                  headers={"CF-Connecting-IP": "203.0.113.5"}).status_code == 429
    # başka bir kullanıcı (farklı gerçek IP) etkilenmez
    r = c.post("/api/giris", json={"kullanici_adi": "yol", "sifre": "Guclu1234"}, headers={"CF-Connecting-IP": "198.51.100.7"})
    assert r.status_code == 200


def test_disaridan_sahte_baslik_hiz_sinirini_atlatamaz(ortam):
    c = TestClient(ortam.app, client=("192.0.2.50", 50000))
    for i in range(10):
        c.post("/api/giris", json={"kullanici_adi": "iski", "sifre": "Yanlis1234"}, headers={"CF-Connecting-IP": f"10.0.0.{i}"})
    r = c.post("/api/giris", json={"kullanici_adi": "iski", "sifre": "Yanlis1234"}, headers={"CF-Connecting-IP": "10.0.0.99"})
    assert r.status_code == 429


def test_link_ayristirma_api_adresini_almaz(tmp_path):
    import cevrimici
    sahte = tmp_path / "cloudflared"
    sahte.write_text("#!" + sys.executable + "\nimport sys, time\n"
                     "print('ERR Post https://api.trycloudflare.com/tunnel', file=sys.stderr, flush=True)\n"
                     "print('INF |  https://deneme-link-abc.trycloudflare.com   |', file=sys.stderr, flush=True)\n"
                     "time.sleep(5)\n", encoding="utf-8")
    sahte.chmod(0o755)
    assert cevrimici.ac(8000, bekle=10, program=Path(sahte)) == "https://deneme-link-abc.trycloudflare.com"
    assert TestClient(__import__("server").app).get("/api/sabitler").json()["genel_adres"] == cevrimici.adres
