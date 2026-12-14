"""Kalıcı bulut sunucusu (Render): anahtarın ortam değişkeninden okunması, sağlık kontrolü."""
import json

from fastapi.testclient import TestClient

from test_entegrasyon import ortam  # noqa: F401  (fixture)


def test_firebase_anahtari_ortam_degiskeninden_okunur(monkeypatch, tmp_path):
    import bulut
    monkeypatch.setattr(bulut, "ANAHTAR_DOSYASI", tmp_path / "yok.json")
    monkeypatch.delenv("FIREBASE_ANAHTARI", raising=False)
    monkeypatch.delenv("FIREBASE_ANAHTARI_JSON", raising=False)
    assert bulut.anahtar_kaynagi() is None and not bulut.anahtar_var_mi()
    anahtar = {"type": "service_account", "project_id": "deneme", "private_key": "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----\n"}
    monkeypatch.setenv("FIREBASE_ANAHTARI_JSON", json.dumps(anahtar, indent=2))   # dosyanın tamamı yapıştırılır
    assert bulut.anahtar_kaynagi() == anahtar and bulut.anahtar_var_mi()


def test_bozuk_json_uygulamayi_durdurmaz(monkeypatch, tmp_path):
    import bulut
    import db
    monkeypatch.setattr(db, "DB_YOLU", tmp_path / "x.db")
    db.tablo_olustur()
    monkeypatch.setenv("FIREBASE_ANAHTARI_JSON", "{bu json değil")
    d = bulut.baslat(db)
    assert d["aktif"] is False and "JSON" in d["neden"]


def test_saglik_kontrolu(ortam):
    r = TestClient(ortam.app).get("/api/saglik")
    assert r.status_code == 200 and r.json()["durum"] == "ok"
