"""SQLite kayıt katmanı: bildirimleri saklar, tekrarları tek olayda birleştirir.

Kavramlar:
  bildirim = bir vatandaşın gönderdiği tek kayıt
  olay     = sahadaki tek bir sorun (aynı çukur için gelen 5 bildirim = 1 olay)
Panel ve birimler OLAYLARI görür.
"""

from __future__ import annotations

import json
import math
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .birimler import (ACILIYET_SIRASI, aciliyet_yukselt, bir_seviye_artir,
                       yonlendir)

VARSAYILAN_DB = Path(__file__).resolve().parent.parent / "sehir_nabzi.db"

# Aynı olay sayılacak en büyük mesafe (metre). Su baskını/kaçağı daha geniş alana yayılır.
BIRLESTIRME_YARICAPI = {"su_kanalizasyon": 100}
VARSAYILAN_YARICAP = 50
BIRLESTIRME_SURESI = timedelta(hours=72)
YUKSELTME_ESIGI = 3  # bu kadar kişi bildirince düşük/orta olay bir seviye yükselir

SEMA = """
CREATE TABLE IF NOT EXISTS olaylar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kategori TEXT NOT NULL,
    kategoriler TEXT NOT NULL,
    aciliyet TEXT NOT NULL,
    birimler TEXT NOT NULL,
    durum TEXT NOT NULL DEFAULT 'birime_iletildi',
    lat REAL NOT NULL, lng REAL NOT NULL,
    ilce TEXT, adres TEXT,
    gerekce TEXT, guven REAL,
    notlar TEXT NOT NULL DEFAULT '[]',
    bildirim_sayisi INTEGER NOT NULL DEFAULT 1,
    ilk_zaman TEXT NOT NULL, son_zaman TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bildirimler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    olay_id INTEGER NOT NULL REFERENCES olaylar(id),
    kaynak_id TEXT UNIQUE,
    metin TEXT, medya TEXT,
    lat REAL, lng REAL, zaman TEXT NOT NULL,
    ai TEXT, ai_basarili INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS durum_gecmisi (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    olay_id INTEGER NOT NULL REFERENCES olaylar(id),
    durum TEXT NOT NULL, aciklama TEXT, zaman TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_olay_kategori ON olaylar(kategori, durum);
"""

ACILIYET_PUANI = {"kritik": 100, "yuksek": 60, "orta": 30, "dusuk": 10}


def mesafe_m(lat1, lng1, lat2, lng2) -> float:
    """İki nokta arası mesafe (metre), haversine."""
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def oncelik_puani(olay: dict, simdi: datetime | None = None) -> float:
    """Panel sıralaması için puan: aciliyet + kaç kişi bildirdi + ne kadar bekledi."""
    simdi = simdi or datetime.now(timezone.utc)
    bekleme_saat = max(0.0, (simdi - datetime.fromisoformat(olay["ilk_zaman"])).total_seconds() / 3600)
    return round(ACILIYET_PUANI[olay["aciliyet"]]
                 + min(olay["bildirim_sayisi"] - 1, 10) * 3
                 + min(bekleme_saat, 48) * 0.5, 1)


def _simdi() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _zaman(z: str | None) -> str:
    if not z:
        return _simdi()
    d = datetime.fromisoformat(z.replace("Z", "+00:00"))
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone(timedelta(hours=3)))  # saat dilimi yoksa İstanbul
    return d.astimezone(timezone.utc).isoformat(timespec="seconds")


class Veritabani:
    def __init__(self, yol: str | Path = VARSAYILAN_DB):
        self.yol = str(yol)
        self._kilit = threading.Lock()
        self._baglanti = sqlite3.connect(self.yol, check_same_thread=False)
        self._baglanti.row_factory = sqlite3.Row
        self._baglanti.execute("PRAGMA foreign_keys = ON")
        self._baglanti.executescript(SEMA)

    # ---------- yardımcılar ----------
    @staticmethod
    def _olay_dict(satir: sqlite3.Row) -> dict:
        d = dict(satir)
        for alan in ("kategoriler", "birimler", "notlar"):
            d[alan] = json.loads(d[alan])
        d["oncelik"] = oncelik_puani(d)
        return d

    def _benzer_olay_bul(self, kategori: str, lat: float, lng: float, zaman: str):
        yaricap = BIRLESTIRME_YARICAPI.get(kategori, VARSAYILAN_YARICAP)
        sinir = (datetime.fromisoformat(zaman) - BIRLESTIRME_SURESI).isoformat(timespec="seconds")
        # Önce kaba bir kutu ile daralt (1 derece enlem ~ 111 km), sonra tam mesafe hesapla
        kutu = yaricap / 111000 * 1.5
        adaylar = self._baglanti.execute(
            """SELECT * FROM olaylar WHERE kategori = ? AND durum NOT IN ('cozuldu','reddedildi')
               AND son_zaman >= ? AND lat BETWEEN ? AND ? AND lng BETWEEN ? AND ?""",
            (kategori, sinir, lat - kutu, lat + kutu, lng - kutu * 1.4, lng + kutu * 1.4),
        ).fetchall()
        en_yakin, en_kisa = None, float("inf")
        for a in adaylar:
            m = mesafe_m(lat, lng, a["lat"], a["lng"])
            if m <= yaricap and m < en_kisa:
                en_yakin, en_kisa = a, m
        return en_yakin, en_kisa

    # ---------- ana işlem ----------
    def bildirim_kaydet(self, girdi: dict) -> dict:
        """Bildirimi yönlendir, gerekirse mevcut olayla birleştir, kaydet.

        Döner: {"olay": {...}, "yeni_olay": bool, "tekrar_gonderim": bool}
        """
        with self._kilit:
            kaynak_id = girdi.get("kaynak_id")
            if kaynak_id:
                eski = self._baglanti.execute(
                    "SELECT olay_id FROM bildirimler WHERE kaynak_id = ?", (kaynak_id,)).fetchone()
                if eski:  # mobil uygulama aynı bildirimi tekrar yolladı (internet kopması vb.)
                    return {"olay": self._olay_getir(eski["olay_id"]), "yeni_olay": False,
                            "tekrar_gonderim": True}

            konum = girdi["konum"]
            zaman = _zaman(girdi.get("zaman"))
            ai = girdi.get("ai")
            notlar: list[str] = []

            if ai:
                kategori, aciliyet = ai["kategori"], ai["aciliyet"]
                gerekce, guven = ai.get("gerekce", ""), ai.get("guven")
                ek = ai.get("ek_kategoriler") or []
                if guven is not None and guven < 0.5:
                    notlar.append(f"AI güveni düşük ({guven:.2f}), kontrol önerilir")
            else:
                kategori, aciliyet, gerekce, guven, ek = "diger", "orta", "", None, []
                notlar.append("AI sonucu yok (hata/kota), Beyaz Masa manuel inceleyecek")

            y = yonlendir(kategori, aciliyet, girdi.get("metin", ""), ek,
                          konum["lat"], konum["lng"], konum.get("ilce"))
            notlar += y["notlar"]
            kategori = y["kategoriler"][0] if y["kategoriler"] else "diger"

            benzer, mesafe = self._benzer_olay_bul(kategori, konum["lat"], konum["lng"], zaman)
            if benzer:
                olay_id = benzer["id"]
                sayi = benzer["bildirim_sayisi"] + 1
                yeni_aciliyet = aciliyet_yukselt(benzer["aciliyet"], y["aciliyet"])
                eski_notlar = json.loads(benzer["notlar"])
                if (sayi >= YUKSELTME_ESIGI and benzer["bildirim_sayisi"] < YUKSELTME_ESIGI
                        and yeni_aciliyet in ("dusuk", "orta")):
                    yeni_aciliyet = bir_seviye_artir(yeni_aciliyet)
                    notlar.append(f"{sayi} ayrı bildirim geldi: aciliyet {yeni_aciliyet}'e yükseltildi")
                birimler = list(dict.fromkeys(json.loads(benzer["birimler"]) + y["birimler"]))
                kategoriler = list(dict.fromkeys(json.loads(benzer["kategoriler"]) + y["kategoriler"]))
                notlar.append(f"Tekrar bildirim ({mesafe:.0f} m uzaklıkta), olay #{olay_id} ile birleştirildi")
                self._baglanti.execute(
                    """UPDATE olaylar SET bildirim_sayisi = ?, aciliyet = ?, birimler = ?, kategoriler = ?,
                       notlar = ?, son_zaman = MAX(son_zaman, ?) WHERE id = ?""",
                    (sayi, yeni_aciliyet, json.dumps(birimler, ensure_ascii=False),
                     json.dumps(kategoriler, ensure_ascii=False),
                     json.dumps(eski_notlar + notlar, ensure_ascii=False), zaman, olay_id))
                yeni_olay = False
            else:
                cur = self._baglanti.execute(
                    """INSERT INTO olaylar (kategori, kategoriler, aciliyet, birimler, lat, lng, ilce, adres,
                       gerekce, guven, notlar, ilk_zaman, son_zaman) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (kategori, json.dumps(y["kategoriler"], ensure_ascii=False), y["aciliyet"],
                     json.dumps(y["birimler"], ensure_ascii=False), konum["lat"], konum["lng"],
                     konum.get("ilce"), konum.get("adres"), gerekce, guven,
                     json.dumps(notlar, ensure_ascii=False), zaman, zaman))
                olay_id = cur.lastrowid
                self._baglanti.execute(
                    "INSERT INTO durum_gecmisi (olay_id, durum, aciklama, zaman) VALUES (?,?,?,?)",
                    (olay_id, "birime_iletildi", ", ".join(y["birimler"]), _simdi()))
                yeni_olay = True

            self._baglanti.execute(
                """INSERT INTO bildirimler (olay_id, kaynak_id, metin, medya, lat, lng, zaman, ai, ai_basarili)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (olay_id, kaynak_id, girdi.get("metin", ""),
                 json.dumps(girdi.get("medya", []), ensure_ascii=False), konum["lat"], konum["lng"], zaman,
                 json.dumps(ai, ensure_ascii=False) if ai else None, 1 if ai else 0))
            self._baglanti.commit()
            return {"olay": self._olay_getir(olay_id), "yeni_olay": yeni_olay, "tekrar_gonderim": False}

    # ---------- sorgular ----------
    def _olay_getir(self, olay_id: int) -> dict | None:
        s = self._baglanti.execute("SELECT * FROM olaylar WHERE id = ?", (olay_id,)).fetchone()
        return self._olay_dict(s) if s else None

    def olay_getir(self, olay_id: int, detayli: bool = False) -> dict | None:
        with self._kilit:
            o = self._olay_getir(olay_id)
            if o and detayli:
                o["bildirimler"] = [dict(r) for r in self._baglanti.execute(
                    "SELECT id, metin, medya, zaman, ai_basarili FROM bildirimler WHERE olay_id = ? ORDER BY zaman",
                    (olay_id,))]
                for b in o["bildirimler"]:
                    b["medya"] = json.loads(b["medya"] or "[]")
                o["durum_gecmisi"] = [dict(r) for r in self._baglanti.execute(
                    "SELECT durum, aciklama, zaman FROM durum_gecmisi WHERE olay_id = ? ORDER BY id", (olay_id,))]
            return o

    def olaylari_listele(self, birim: str | None = None, aciliyet: str | None = None,
                         durum: str | None = None, acik: bool = False, limit: int = 500) -> list[dict]:
        sql, p = "SELECT * FROM olaylar WHERE 1=1", []
        if birim:
            sql += " AND birimler LIKE ?"
            p.append(f'%"{birim}"%')
        if aciliyet:
            sql += " AND aciliyet = ?"
            p.append(aciliyet)
        if durum:
            sql += " AND durum = ?"
            p.append(durum)
        if acik:
            sql += " AND durum NOT IN ('cozuldu','reddedildi')"
        with self._kilit:
            olaylar = [self._olay_dict(r) for r in self._baglanti.execute(sql, p)]
        olaylar.sort(key=lambda o: o["oncelik"], reverse=True)
        return olaylar[:limit]

    def durum_guncelle(self, olay_id: int, durum: str, aciklama: str | None = None) -> dict | None:
        with self._kilit:
            if not self._baglanti.execute("SELECT 1 FROM olaylar WHERE id = ?", (olay_id,)).fetchone():
                return None
            self._baglanti.execute("UPDATE olaylar SET durum = ? WHERE id = ?", (durum, olay_id))
            self._baglanti.execute(
                "INSERT INTO durum_gecmisi (olay_id, durum, aciklama, zaman) VALUES (?,?,?,?)",
                (olay_id, durum, aciklama, _simdi()))
            self._baglanti.commit()
            return self._olay_getir(olay_id)

    def istatistik(self) -> dict:
        with self._kilit:
            q = self._baglanti.execute
            return {
                "toplam_olay": q("SELECT COUNT(*) FROM olaylar").fetchone()[0],
                "toplam_bildirim": q("SELECT COUNT(*) FROM bildirimler").fetchone()[0],
                "acik_olay": q("SELECT COUNT(*) FROM olaylar WHERE durum NOT IN ('cozuldu','reddedildi')").fetchone()[0],
                "aciliyete_gore": {a: q("SELECT COUNT(*) FROM olaylar WHERE aciliyet = ? AND durum NOT IN ('cozuldu','reddedildi')",
                                        (a,)).fetchone()[0] for a in reversed(ACILIYET_SIRASI)},
                "kategoriye_gore": dict(q("SELECT kategori, COUNT(*) FROM olaylar GROUP BY kategori ORDER BY 2 DESC").fetchall()),
                "ai_hatali_bildirim": q("SELECT COUNT(*) FROM bildirimler WHERE ai_basarili = 0").fetchone()[0],
            }
