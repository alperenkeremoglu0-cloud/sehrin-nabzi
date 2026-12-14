"""SQLite veritabanı işlemleri.

Tüm sorgular parametreli yazılır (SQL enjeksiyonuna karşı).
Yetki kontrolü de burada yapılır: bir birim yalnızca kendisine yönlendirilmiş bildirimleri görebilir
ve güncelleyebilir, bir vatandaş yalnızca kendi bildirimlerini görebilir.

Tekrar birleştirme (arkadaşımızın servisindeki kurallarla aynı, app/veritabani.py):
  aynı kategoride, 50 m (su ve kanalizasyonda 100 m) ve 72 saat içinde gelen bildirimler tek kayıtta
  toplanır. İlk bildirim "ana kayıt" olur, sonrakiler ona bağlanır (ana_id). Birimler ana kaydı görür.
  Bir kayda 3 ayrı bildirim gelirse aciliyeti 3 ve altındaysa bir seviye yükselir.
"""
import json
import math
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from app.birimler import yaka_bul
from app.veritabani import BIRLESTIRME_SURESI, BIRLESTIRME_YARICAPI, VARSAYILAN_YARICAP, YUKSELTME_ESIGI

import guvenlik as G
import sabitler as S

DB_YOLU = Path(__file__).parent / "sehir_nabzi.db"

# Firestore (bulut.py) etkinse bağlanır; değilse uygulama tamamen yerel çalışır.
_kanca_degisti = None   # yazmadan sonra: yerel değişiklikleri Firestore'a gönder
_kanca_yeni_id = None   # yeni kayıt: tüm bilgisayarlarda benzersiz kimlik numarası


@contextmanager
def baglan():
    con = sqlite3.connect(DB_YOLU, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
        yazildi = con.total_changes > 0
    finally:
        con.close()
    if yazildi and _kanca_degisti:
        _kanca_degisti()


def _yeni_id(tablo: str) -> int | None:
    return _kanca_yeni_id(tablo) if _kanca_yeni_id else None


def kullanici_sayisi() -> int:
    with baglan() as con:
        return con.execute("SELECT COUNT(*) FROM kullanicilar").fetchone()[0]


# Firestore senkronu: bu tablolardaki her değişiklik "degisiklikler" kuyruğuna yazılır (yalnızca kayit = 1 iken)
_SENKRON_TABLOLARI = {
    "kullanicilar": "CAST({r}.id AS TEXT)",
    "bildirimler": "CAST({r}.id AS TEXT)",
    "bildirim_birim": "CAST({r}.bildirim_id AS TEXT) || '|' || {r}.birim",
    "destekler": "CAST({r}.bildirim_id AS TEXT) || '|' || CAST({r}.kullanici_id AS TEXT)",
    "ayarlar": "{r}.anahtar",
}


def _bozuk_baglari_onar(con):
    """Eski bir güncellemeden kalan, artık var olmayan "kullanicilar_eski" tablosuna bağlı tabloları onarır.
    SQLite'ın önerdiği yöntem: tabloyu doğru tanımla yeniden oluştur, verileri aynen kopyala (kayıp olmaz)."""
    bozuklar = con.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' AND sql LIKE '%kullanicilar_eski%' "
                           "AND name != 'kullanicilar_eski'").fetchall()
    if not bozuklar:
        return
    con.commit()
    con.execute("PRAGMA foreign_keys = OFF")
    con.execute("PRAGMA legacy_alter_table = ON")
    for ad, sql in bozuklar:
        gecici = f"{ad}__onarim"
        con.execute(f'ALTER TABLE "{ad}" RENAME TO "{gecici}"')
        con.execute(sql.replace('"kullanicilar_eski"', "kullanicilar").replace("kullanicilar_eski", "kullanicilar"))
        sutunlar = ", ".join(f'"{r[1]}"' for r in con.execute(f'PRAGMA table_info("{gecici}")'))
        con.execute(f'INSERT INTO "{ad}" ({sutunlar}) SELECT {sutunlar} FROM "{gecici}"')
        con.execute(f'DROP TABLE "{gecici}"')
    con.commit()
    con.execute("PRAGMA legacy_alter_table = OFF")
    con.execute("PRAGMA foreign_keys = ON")
    # yeniden oluşturulan tabloların dizinleri
    con.execute("CREATE INDEX IF NOT EXISTS ix_bildirim_kullanici ON bildirimler(kullanici_id)")
    print(f"Veritabanı onarıldı: {', '.join(a for a, _ in bozuklar)} tablosunun kullanıcı bağlantısı düzeltildi.")


def _senkron_tetikleyicileri(con):
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS degisiklikler (id INTEGER PRIMARY KEY AUTOINCREMENT, tablo TEXT NOT NULL, anahtar TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS senkron_bayrak (kayit INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS yerel_ayar (anahtar TEXT PRIMARY KEY, deger TEXT);
        INSERT INTO senkron_bayrak (kayit) SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM senkron_bayrak);
        """
    )
    for tablo, ifade in _SENKRON_TABLOLARI.items():
        for olay, r in (("INSERT", "NEW"), ("UPDATE", "NEW"), ("DELETE", "OLD")):
            con.execute(
                f"CREATE TRIGGER IF NOT EXISTS sn_{tablo}_{olay.lower()} AFTER {olay} ON {tablo} "
                f"WHEN (SELECT kayit FROM senkron_bayrak LIMIT 1) = 1 "
                f"BEGIN INSERT INTO degisiklikler (tablo, anahtar) VALUES ('{tablo}', {ifade.format(r=r)}); END")


def _simdi() -> str:
    return datetime.now().isoformat(timespec="seconds")


def tablo_olustur():
    with baglan() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS kullanicilar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kullanici_adi TEXT UNIQUE NOT NULL,
                eposta TEXT UNIQUE NOT NULL,
                ad_soyad TEXT NOT NULL,
                sifre_hash TEXT NOT NULL,
                rol TEXT NOT NULL CHECK (rol IN ('vatandas', 'birim', 'yonetici')),
                birim TEXT,
                hatali_giris INTEGER NOT NULL DEFAULT 0,
                kilit_bitis TEXT,
                olusturma TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS bildirimler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kullanici_id INTEGER REFERENCES kullanicilar(id),
                metin TEXT NOT NULL,
                foto TEXT,
                ilce TEXT NOT NULL,
                enlem REAL NOT NULL,
                boylam REAL NOT NULL,
                kategori TEXT NOT NULL,
                birim TEXT NOT NULL,
                aciliyet INTEGER NOT NULL CHECK (aciliyet BETWEEN 1 AND 5),
                gerekce TEXT,
                durum TEXT NOT NULL DEFAULT 'Yeni',
                birim_notu TEXT,
                kaynak TEXT NOT NULL DEFAULT 'uygulama',
                tarih TEXT NOT NULL,
                guncelleme TEXT
            );
            CREATE TABLE IF NOT EXISTS bildirim_birim (
                bildirim_id INTEGER NOT NULL REFERENCES bildirimler(id) ON DELETE CASCADE,
                birim TEXT NOT NULL,
                PRIMARY KEY (bildirim_id, birim)
            );
            CREATE TABLE IF NOT EXISTS destekler (
                bildirim_id INTEGER NOT NULL REFERENCES bildirimler(id) ON DELETE CASCADE,
                kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id),
                tarih TEXT NOT NULL,
                PRIMARY KEY (bildirim_id, kullanici_id)
            );
            CREATE TABLE IF NOT EXISTS ayarlar (anahtar TEXT PRIMARY KEY, deger TEXT);
            CREATE INDEX IF NOT EXISTS ix_bildirim_kullanici ON bildirimler(kullanici_id);
            CREATE INDEX IF NOT EXISTS ix_bb_birim ON bildirim_birim(birim);
            """
        )
        # ---- Eski sürümlerden kalan veritabanlarını veri kaybı olmadan güncelle ----
        sql = con.execute("SELECT sql FROM sqlite_master WHERE name = 'kullanicilar'").fetchone()[0]
        if "yonetici" not in sql:
            con.execute("PRAGMA foreign_keys = OFF")
            # legacy_alter_table: yeniden adlandırma diğer tabloların "REFERENCES kullanicilar" bağlarını DEĞİŞTİRMESİN
            # (yeni SQLite sürümleri bunları "kullanicilar_eski"ye çeviriyor, tablo silinince kayıt eklenemiyordu)
            con.execute("PRAGMA legacy_alter_table = ON")
            con.executescript(
                """
                ALTER TABLE kullanicilar RENAME TO kullanicilar_eski;
                CREATE TABLE kullanicilar (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, kullanici_adi TEXT UNIQUE NOT NULL,
                    eposta TEXT UNIQUE NOT NULL, ad_soyad TEXT NOT NULL, sifre_hash TEXT NOT NULL,
                    rol TEXT NOT NULL CHECK (rol IN ('vatandas', 'birim', 'yonetici')), birim TEXT,
                    hatali_giris INTEGER NOT NULL DEFAULT 0, kilit_bitis TEXT, olusturma TEXT NOT NULL
                );
                INSERT INTO kullanicilar SELECT * FROM kullanicilar_eski;
                DROP TABLE kullanicilar_eski;
                """
            )
            con.execute("PRAGMA legacy_alter_table = OFF")
            con.execute("PRAGMA foreign_keys = ON")
        _bozuk_baglari_onar(con)
        sutunlar = {r["name"] for r in con.execute("PRAGMA table_info(bildirimler)")}
        for ad, tanim in [("kategoriler", "TEXT"), ("etiketler", "TEXT"), ("yuz_bulanik", "INTEGER NOT NULL DEFAULT 0"),
                          ("ana_id", "INTEGER REFERENCES bildirimler(id)"), ("kaynak_id", "TEXT"),
                          ("vatandas_derecesi", "INTEGER"), ("notlar", "TEXT"),
                          ("red_gerekcesi", "TEXT"), ("red_eden", "TEXT")]:
            if ad not in sutunlar:
                con.execute(f"ALTER TABLE bildirimler ADD COLUMN {ad} {tanim}")
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_kaynak_id ON bildirimler(kaynak_id) WHERE kaynak_id IS NOT NULL")
        con.execute("CREATE INDEX IF NOT EXISTS ix_ana ON bildirimler(ana_id)")
        con.execute("UPDATE bildirimler SET kategoriler = json_array(kategori) WHERE kategoriler IS NULL")
        con.execute("UPDATE bildirimler SET etiketler = '[]' WHERE etiketler IS NULL")
        con.execute("UPDATE bildirimler SET notlar = '[]' WHERE notlar IS NULL")
        con.execute("INSERT OR IGNORE INTO bildirim_birim (bildirim_id, birim) SELECT id, birim FROM bildirimler")
        # v5 ve öncesi: tek "Elektrik Dağıtım Şirketi" birimi -> yakaya göre BEDAŞ / AYEDAŞ
        eski = "Elektrik Dağıtım Şirketi"
        for r in con.execute("SELECT id, ilce, enlem, boylam FROM bildirimler WHERE id IN "
                             "(SELECT bildirim_id FROM bildirim_birim WHERE birim = ?)", (eski,)).fetchall():
            yeni = "AYEDAŞ" if yaka_bul(r["enlem"], r["boylam"], r["ilce"]) == "anadolu" else "BEDAŞ"
            con.execute("UPDATE OR IGNORE bildirim_birim SET birim = ? WHERE bildirim_id = ? AND birim = ?", (yeni, r["id"], eski))
            con.execute("UPDATE bildirimler SET birim = ? WHERE id = ? AND birim = ?", (yeni, r["id"], eski))
        con.execute("DELETE FROM bildirim_birim WHERE birim = ?", (eski,))
        con.execute("UPDATE kullanicilar SET birim = 'BEDAŞ' WHERE birim = ?", (eski,))
        _senkron_tetikleyicileri(con)


# ---------- Kullanıcılar ----------
def kullanici_ekle(kullanici_adi, eposta, ad_soyad, sifre, rol="vatandas", birim=None) -> int:
    if rol not in ("vatandas", "birim", "yonetici"):
        raise ValueError("Geçersiz rol.")
    if rol == "birim" and birim not in S.BIRIMLER:
        raise ValueError("Geçersiz birim.")
    if rol != "birim":
        birim = None
    with baglan() as con:  # önce yerelde kontrol: kimlik numarası boşuna harcanmasın
        if con.execute("SELECT 1 FROM kullanicilar WHERE kullanici_adi = ? OR eposta = ?", (kullanici_adi, eposta)).fetchone():
            raise ValueError("Bu kullanıcı adı veya e-posta kullanılamıyor.")
    kimlik = _yeni_id("kullanicilar")
    try:
        with baglan() as con:
            cur = con.execute(
                "INSERT INTO kullanicilar (id, kullanici_adi, eposta, ad_soyad, sifre_hash, rol, birim, olusturma) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (kimlik, kullanici_adi, eposta, ad_soyad, G.sifre_hashle(sifre), rol, birim, _simdi()),
            )
            return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("Bu kullanıcı adı veya e-posta kullanılamıyor.")


def giris_yap(kullanici_adi: str, sifre: str) -> dict:
    """Başarılıysa kullanıcıyı döndürür. Hatalı denemeleri sayar, limit aşılırsa hesabı kilitler."""
    hata_mesaji = None
    with baglan() as con:
        k = con.execute("SELECT * FROM kullanicilar WHERE kullanici_adi = ?", (kullanici_adi,)).fetchone()
        if k is None:
            G.sifre_dogrula(sifre, G.SAHTE_HASH)
            hata_mesaji = "Kullanıcı adı veya şifre hatalı."
        elif k["kilit_bitis"] and datetime.fromisoformat(k["kilit_bitis"]) > datetime.now():
            hata_mesaji = f"Çok fazla hatalı deneme. Lütfen {S.GIRIS_KILIT_DK} dakika sonra tekrar deneyin."
        elif not G.sifre_dogrula(sifre, k["sifre_hash"]):
            hata = k["hatali_giris"] + 1
            kilit = None
            if hata >= S.GIRIS_HATA_LIMITI:
                kilit = (datetime.now() + timedelta(minutes=S.GIRIS_KILIT_DK)).isoformat(timespec="seconds")
                hata = 0
            con.execute("UPDATE kullanicilar SET hatali_giris = ?, kilit_bitis = ? WHERE id = ?", (hata, kilit, k["id"]))
            hata_mesaji = "Kullanıcı adı veya şifre hatalı."
        else:
            con.execute("UPDATE kullanicilar SET hatali_giris = 0, kilit_bitis = NULL WHERE id = ?", (k["id"],))
    if hata_mesaji:
        raise ValueError(hata_mesaji)
    return {"id": k["id"], "kullanici_adi": k["kullanici_adi"], "ad_soyad": k["ad_soyad"],
            "rol": k["rol"], "birim": k["birim"]}


# ---------- Doğrulama yardımcıları ----------
def kategorileri_dogrula(kategoriler) -> list[str]:
    """Vatandaş seçimi: ana kategorilerden en az 1 (sınır yok, hepsi seçilebilir), tekrarsız."""
    temiz = []
    for k in kategoriler or []:
        if k not in S.KATEGORILER:
            raise ValueError("Geçersiz kategori.")
        if k not in temiz:
            temiz.append(k)
    if len(temiz) < S.MIN_KATEGORI:
        raise ValueError("En az bir kategori seçin.")
    return temiz


def etiketleri_dogrula(etiketler) -> list[str]:
    temiz = []
    for e in etiketler or []:
        if e not in S.ETIKETLER:
            raise ValueError("Geçersiz durum etiketi.")
        if e not in temiz:
            temiz.append(e)
    return temiz


def mesafe_m(e1, b1, e2, b2) -> float:
    r = 6_371_000
    p1, p2 = math.radians(e1), math.radians(e2)
    dp, dl = math.radians(e2 - e1), math.radians(b2 - b1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def oncelik_puani(d: dict) -> float:
    """Kuyruk sırası için puan: aciliyet + birleşen bildirim + destek + bekleme süresi."""
    try:
        bekleme = max(0.0, (datetime.now() - datetime.fromisoformat(d["tarih"][:19])).total_seconds() / 3600)
    except ValueError:
        bekleme = 0.0
    return round(S.ACIL_PUAN[int(d["aciliyet"])] + min(d.get("bildirim_sayisi", 1) - 1, 10) * 3
                 + min(d.get("destek_sayisi", 0), 10) * 2 + min(bekleme, 48) * 0.5, 1)


_SECIM = ("SELECT b.*, "
          "(SELECT COUNT(*) FROM destekler d WHERE d.bildirim_id = b.id) AS destek_sayisi, "
          "(SELECT COUNT(*) FROM bildirimler c WHERE c.ana_id = b.id AND c.durum != 'İptal Edildi') AS birlesen, "
          "(SELECT json_group_array(x.birim) FROM bildirim_birim x WHERE x.bildirim_id = b.id) AS birimler_json "
          "FROM bildirimler b ")


def _satir(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["kategoriler"] = json.loads(d.get("kategoriler") or "[]") or [d["kategori"]]
    d["etiketler"] = json.loads(d.get("etiketler") or "[]")
    d["notlar"] = json.loads(d.get("notlar") or "[]")
    birimler = json.loads(d.pop("birimler_json", None) or "[]")
    d["birimler"] = sorted(birimler, key=lambda b: S.BIRIMLER.index(b) if b in S.BIRIMLER else 99) or [d["birim"]]
    d["bildirim_sayisi"] = 1 + int(d.get("birlesen") or 0)
    d["oncelik_puani"] = oncelik_puani(d)
    d.pop("kullanici_id", None)  # birimler ve diğer vatandaşlar bildirimi yapan kişiyi görmez
    d.pop("kaynak_id", None)
    return d


def _sirala(liste: list[dict]) -> list[dict]:
    liste.sort(key=lambda d: (d["durum"] not in S.ACIK_DURUMLAR, -d["oncelik_puani"]))
    return liste


# ---------- Bildirimler ----------
def bugunku_bildirim_sayisi(kullanici_id: int) -> int:
    with baglan() as con:
        return con.execute(
            "SELECT COUNT(*) FROM bildirimler WHERE kullanici_id = ? AND tarih >= ?",
            (kullanici_id, datetime.now().strftime("%Y-%m-%d")),
        ).fetchone()[0]


def kaynak_id_ile_bul(kaynak_id: str) -> dict | None:
    with baglan() as con:
        r = con.execute("SELECT id, ana_id FROM bildirimler WHERE kaynak_id = ?", (kaynak_id,)).fetchone()
    return dict(r) if r else None


def _benzer_bul(con, kategori: str, enlem: float, boylam: float, tarih: str):
    kod = S.KATEGORI_KOD.get(kategori, "diger")
    yaricap = BIRLESTIRME_YARICAPI.get(kod, VARSAYILAN_YARICAP)
    sinir = (datetime.fromisoformat(tarih[:19]) - BIRLESTIRME_SURESI).isoformat(timespec="seconds")
    kutu = yaricap / 111_000 * 1.5
    adaylar = con.execute(
        "SELECT id, enlem, boylam FROM bildirimler WHERE ana_id IS NULL AND kategori = ? AND durum IN ('Yeni', 'İşlemde') "
        "AND tarih >= ? AND enlem BETWEEN ? AND ? AND boylam BETWEEN ? AND ?",
        (kategori, sinir, enlem - kutu, enlem + kutu, boylam - kutu * 1.4, boylam + kutu * 1.4)).fetchall()
    en, en_m = None, float("inf")
    for a in adaylar:
        m = mesafe_m(enlem, boylam, a["enlem"], a["boylam"])
        if m <= yaricap and m < en_m:
            en, en_m = a["id"], m
    return en, en_m


def bildirim_ekle(b: dict) -> dict:
    """Bildirimi kaydeder; aynı sorun yakında açık bir kayıt varsa ona bağlar (tekrar birleştirme).

    b: metin, foto, ilce, enlem, boylam, kategoriler (yönlendirilmiş), kategori (birincil), birimler,
       aciliyet (1-5), gerekce, etiketler, notlar, kullanici_id, kaynak, kaynak_id, tarih,
       vatandas_derecesi, yuz_bulanik
    Döner: {"id", "ana_id", "kayit_id" (birimin gördüğü kayıt), "toplam", "aciliyet", "birimler", "notlar"}
    """
    kategoriler = [k for k in dict.fromkeys(b.get("kategoriler") or [b.get("kategori")]) if k in S.TUM_KATEGORILER]
    if not kategoriler:
        raise ValueError("Geçersiz kategori.")
    birincil = b.get("kategori") if b.get("kategori") in kategoriler else kategoriler[0]
    birimler = [x for x in dict.fromkeys(b.get("birimler") or []) if x in S.BIRIMLER] or ["Beyaz Masa"]
    etiketler = etiketleri_dogrula(b.get("etiketler"))
    aciliyet = int(b["aciliyet"])
    if not 1 <= aciliyet <= 5:
        raise ValueError("Aciliyet 1-5 arasında olmalı.")
    derece = b.get("vatandas_derecesi")
    derece = int(derece) if derece not in (None, "") else None
    tarih = b.get("tarih") or _simdi()
    notlar = list(b.get("notlar") or [])
    j = lambda x: json.dumps(x, ensure_ascii=False)  # noqa: E731
    kimlik = _yeni_id("bildirimler")  # Firestore etkinse tüm bilgisayarlarda benzersiz numara

    with baglan() as con:
        ana_id, mesafe = _benzer_bul(con, birincil, b["enlem"], b["boylam"], tarih)
        if ana_id:
            notlar.append(f"Tekrar bildirim ({mesafe:.0f} m uzaklıkta), kayıt #{ana_id} ile birleştirildi")
        cur = con.execute(
            "INSERT INTO bildirimler (id, kullanici_id, metin, foto, ilce, enlem, boylam, kategori, birim, aciliyet, gerekce, "
            "kaynak, tarih, kategoriler, etiketler, yuz_bulanik, ana_id, kaynak_id, vatandas_derecesi, notlar, durum) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (kimlik, b.get("kullanici_id"), b["metin"], b.get("foto"), b["ilce"], b["enlem"], b["boylam"], birincil, birimler[0],
             aciliyet, (b.get("gerekce") or "")[:500], b.get("kaynak", "uygulama"), tarih, j(kategoriler), j(etiketler),
             int(b.get("yuz_bulanik") or 0), ana_id, b.get("kaynak_id"), derece, j(notlar),
             con.execute("SELECT durum FROM bildirimler WHERE id = ?", (ana_id,)).fetchone()[0] if ana_id else "Yeni"))
        bid = cur.lastrowid
        con.executemany("INSERT OR IGNORE INTO bildirim_birim (bildirim_id, birim) VALUES (?, ?)", [(bid, x) for x in birimler])

        if not ana_id:
            return {"id": bid, "ana_id": None, "kayit_id": bid, "toplam": 1, "aciliyet": aciliyet,
                    "birimler": birimler, "notlar": notlar}

        # Ana kaydı güncelle: birimler ve kategoriler birleşir, aciliyet yüksek olan alınır
        ana = con.execute("SELECT * FROM bildirimler WHERE id = ?", (ana_id,)).fetchone()
        toplam = 1 + con.execute("SELECT COUNT(*) FROM bildirimler WHERE ana_id = ? AND durum != 'İptal Edildi'",
                                 (ana_id,)).fetchone()[0]
        yeni_acil = max(ana["aciliyet"], aciliyet)
        ana_notlar = json.loads(ana["notlar"] or "[]")
        if toplam >= YUKSELTME_ESIGI and toplam - 1 < YUKSELTME_ESIGI and yeni_acil <= 3:
            yeni_acil += 1
            ana_notlar.append(f"{toplam} ayrı bildirim geldi: aciliyet {yeni_acil}'e yükseltildi")
        ana_notlar.append(f"#{bid} numaralı tekrar bildirim bu kayda eklendi")
        ana_kat = list(dict.fromkeys(json.loads(ana["kategoriler"] or "[]") + kategoriler))
        con.execute("UPDATE bildirimler SET aciliyet = ?, kategoriler = ?, notlar = ?, guncelleme = ? WHERE id = ?",
                    (yeni_acil, j(ana_kat), j(ana_notlar), _simdi(), ana_id))
        con.executemany("INSERT OR IGNORE INTO bildirim_birim (bildirim_id, birim) VALUES (?, ?)", [(ana_id, x) for x in birimler])
        ana_birimler = [r[0] for r in con.execute("SELECT birim FROM bildirim_birim WHERE bildirim_id = ?", (ana_id,))]
        return {"id": bid, "ana_id": ana_id, "kayit_id": ana_id, "toplam": toplam, "aciliyet": yeni_acil,
                "birimler": ana_birimler, "notlar": notlar}


def vatandas_bildirimleri(kullanici_id: int) -> list[dict]:
    with baglan() as con:
        rows = con.execute(_SECIM + "WHERE b.kullanici_id = ? ORDER BY b.tarih DESC", (kullanici_id,)).fetchall()
    return [_satir(r) for r in rows]


def _ekler(con, ana_idler: list[int]) -> dict[int, list[dict]]:
    if not ana_idler:
        return {}
    yer = ",".join("?" * len(ana_idler))
    sonuc: dict[int, list[dict]] = {}
    for r in con.execute(f"SELECT id, ana_id, metin, foto, tarih, yuz_bulanik FROM bildirimler WHERE ana_id IN ({yer}) "
                         "AND durum != 'İptal Edildi' ORDER BY tarih", ana_idler):
        sonuc.setdefault(r["ana_id"], []).append({k: r[k] for k in ("id", "metin", "foto", "tarih", "yuz_bulanik")})
    return sonuc


def birim_bildirimleri(birim: str) -> list[dict]:
    """Bir birim YALNIZCA kendisine yönlendirilmiş ana kayıtları görür. Bildiren kişinin kimliği gösterilmez."""
    if birim not in S.BIRIMLER:
        return []
    with baglan() as con:
        rows = con.execute(_SECIM + "JOIN bildirim_birim bb ON bb.bildirim_id = b.id "
                           "WHERE bb.birim = ? AND b.ana_id IS NULL AND b.durum != 'İptal Edildi'", (birim,)).fetchall()
        liste = [_satir(r) for r in rows]
        ekler = _ekler(con, [d["id"] for d in liste if d["bildirim_sayisi"] > 1])
    for d in liste:
        d["ekler"] = ekler.get(d["id"], [])
    return _sirala(liste)


def tum_bildirimler() -> list[dict]:
    """Koordinasyon görünümü: tüm birimlerin ana kayıtları."""
    with baglan() as con:
        liste = [_satir(r) for r in con.execute(_SECIM + "WHERE b.ana_id IS NULL AND b.durum != 'İptal Edildi'").fetchall()]
        ekler = _ekler(con, [d["id"] for d in liste if d["bildirim_sayisi"] > 1])
    for d in liste:
        d["ekler"] = ekler.get(d["id"], [])
    return _sirala(liste)


def kuyruk_sirasi(kayit_id: int, birim: str) -> tuple[int, int]:
    """Kaydın birimin açık kuyruğundaki sırası: (sıra, toplam açık)."""
    acik = [d for d in birim_bildirimleri(birim) if d["durum"] in S.ACIK_DURUMLAR]
    for i, d in enumerate(acik, 1):
        if d["id"] == kayit_id:
            return i, len(acik)
    return len(acik), len(acik)


def durum_guncelle(bildirim_id: int, birim: str, durum: str, aciliyet: int, not_: str = "",
                   red_gerekcesi: str | None = None) -> None:
    """Birim yalnızca kendisine yönlendirilmiş kaydı günceller; birleşen tekrar bildirimler de aynı durumu alır.
    Reddederken gerekçe zorunludur; vatandaş bu gerekçeyi kendi ekranında görür."""
    if durum not in S.BIRIM_DURUMLARI:
        raise ValueError("Geçersiz durum.")
    red = None
    if durum == "Reddedildi":
        red = G.not_temizle(red_gerekcesi or "", en_fazla=S.RED_GEREKCE_MAX) or ""
        if len(red) < S.RED_GEREKCE_MIN:
            raise ValueError(f"Reddetme gerekçesi en az {S.RED_GEREKCE_MIN} karakter olmalı. Vatandaş bu açıklamayı görecek.")
    aciliyet = int(aciliyet)
    if not 1 <= aciliyet <= 5:
        raise ValueError("Aciliyet 1-5 arasında olmalı.")
    not_ = G.not_temizle(not_)
    bid = int(bildirim_id)
    with baglan() as con:
        yetki = con.execute("SELECT 1 FROM bildirimler b JOIN bildirim_birim bb ON bb.bildirim_id = b.id "
                            "WHERE b.id = ? AND b.ana_id IS NULL AND bb.birim = ?", (bid, birim)).fetchone()
        if not yetki:
            raise ValueError("Bu bildirimi güncelleme yetkiniz yok.")
        if con.execute("SELECT durum FROM bildirimler WHERE id = ?", (bid,)).fetchone()[0] == "İptal Edildi":
            raise ValueError("Bu başvuru vatandaş tarafından iptal edildi.")
        red_eden = birim if red else None
        con.execute("UPDATE bildirimler SET durum = ?, aciliyet = ?, birim_notu = ?, red_gerekcesi = ?, red_eden = ?, "
                    "guncelleme = ? WHERE id = ?", (durum, aciliyet, not_, red, red_eden, _simdi(), bid))
        con.execute("UPDATE bildirimler SET durum = ?, birim_notu = ?, red_gerekcesi = ?, red_eden = ?, guncelleme = ? "
                    "WHERE ana_id = ? AND durum != 'İptal Edildi'", (durum, not_, red, red_eden, _simdi(), bid))


def kayit_birimleri(bildirim_id: int) -> list[str]:
    with baglan() as con:
        return [r[0] for r in con.execute("SELECT birim FROM bildirim_birim WHERE bildirim_id = ?", (int(bildirim_id),))]


def foto_gorebilir_mi(foto_adi: str, kullanici: dict) -> bool:
    """Fotoğrafı yalnızca bildirimi yapan vatandaş, bildirimin yönlendirildiği birimler ve koordinasyon görebilir."""
    with baglan() as con:
        r = con.execute("SELECT id, kullanici_id FROM bildirimler WHERE foto = ?", (foto_adi,)).fetchone()
        if r is None:
            return False
        if kullanici["rol"] == "yonetici":
            return True
        if kullanici["rol"] == "birim":
            return con.execute("SELECT 1 FROM bildirim_birim WHERE bildirim_id = ? AND birim = ?",
                               (r["id"], kullanici["birim"])).fetchone() is not None
    return r["kullanici_id"] == kullanici["id"]


# ---------- Yakındaki bildirimler ve destek ----------
def yakindaki_bildirimler(enlem: float, boylam: float, kullanici_id: int, limit: int = 5) -> list[dict]:
    """Seçilen noktanın yakınındaki AÇIK ana kayıtlar. Kişisel bilgi ve metin içermez."""
    pay = S.YAKIN_YARICAP_M / 111_000 * 1.5
    with baglan() as con:
        rows = con.execute(
            "SELECT b.id, b.kategoriler, b.kategori, b.aciliyet, b.durum, b.tarih, b.enlem, b.boylam, b.kullanici_id, "
            "(SELECT COUNT(*) FROM destekler d WHERE d.bildirim_id = b.id) AS destek_sayisi, "
            "(SELECT COUNT(*) FROM bildirimler c WHERE c.ana_id = b.id AND c.durum != 'İptal Edildi') AS birlesen, "
            "EXISTS (SELECT 1 FROM destekler d WHERE d.bildirim_id = b.id AND d.kullanici_id = ?) AS destekledi "
            "FROM bildirimler b WHERE b.ana_id IS NULL AND b.durum IN ('Yeni', 'İşlemde') "
            "AND b.enlem BETWEEN ? AND ? AND b.boylam BETWEEN ? AND ?",
            (kullanici_id, enlem - pay, enlem + pay, boylam - pay * 1.4, boylam + pay * 1.4)).fetchall()
    sonuc = []
    for r in rows:
        m = mesafe_m(enlem, boylam, r["enlem"], r["boylam"])
        if m <= S.YAKIN_YARICAP_M:
            sonuc.append({
                "id": r["id"], "kategoriler": json.loads(r["kategoriler"] or "[]") or [r["kategori"]],
                "aciliyet": r["aciliyet"], "durum": r["durum"], "tarih": r["tarih"], "enlem": r["enlem"], "boylam": r["boylam"],
                "mesafe_m": round(m), "destek_sayisi": r["destek_sayisi"], "bildirim_sayisi": 1 + r["birlesen"],
                "destekledi": bool(r["destekledi"]), "kendi": r["kullanici_id"] == kullanici_id,
            })
    return sorted(sonuc, key=lambda x: x["mesafe_m"])[:limit]


def destek_ver(bildirim_id: int, kullanici_id: int) -> int:
    with baglan() as con:
        r = con.execute("SELECT id, ana_id, kullanici_id, durum FROM bildirimler WHERE id = ?", (int(bildirim_id),)).fetchone()
        if r and r["ana_id"]:
            r = con.execute("SELECT id, ana_id, kullanici_id, durum FROM bildirimler WHERE id = ?", (r["ana_id"],)).fetchone()
        if r is None or r["durum"] not in S.ACIK_DURUMLAR:
            raise ValueError("Bu bildirim desteklenemez.")
        if r["kullanici_id"] == kullanici_id:
            raise ValueError("Kendi bildiriminizi destekleyemezsiniz.")
        con.execute("INSERT OR IGNORE INTO destekler (bildirim_id, kullanici_id, tarih) VALUES (?, ?, ?)",
                    (r["id"], kullanici_id, _simdi()))
        return con.execute("SELECT COUNT(*) FROM destekler WHERE bildirim_id = ?", (r["id"],)).fetchone()[0]


def genel_istatistik() -> dict:
    """Kişisel veri içermeyen toplu sayılar (giriş ekranı ve API)."""
    with baglan() as con:
        q = lambda s, p=(): con.execute(s, p).fetchone()[0]  # noqa: E731
        return {
            "toplam": q("SELECT COUNT(*) FROM bildirimler"),
            "kayit": q("SELECT COUNT(*) FROM bildirimler WHERE ana_id IS NULL"),
            "birlesen": q("SELECT COUNT(*) FROM bildirimler WHERE ana_id IS NOT NULL"),
            "cozulen": q("SELECT COUNT(*) FROM bildirimler WHERE ana_id IS NULL AND durum = 'Çözüldü'"),
            "acil_acik": q("SELECT COUNT(*) FROM bildirimler WHERE ana_id IS NULL AND durum IN ('Yeni', 'İşlemde') AND aciliyet >= 4"),
            "ilce": q("SELECT COUNT(DISTINCT ilce) FROM bildirimler"),
        }


# ---------- Vatandaş: başvuru iptali ----------
def vatandas_iptal(bildirim_id: int, kullanici_id: int) -> dict:
    """Vatandaş kendi başvurusunu, birim işleme almadan (durum "Yeni" = Beklemede) iptal edebilir.

    - Tekrar bildirimse (başka bir kayda eklenmişse) yalnızca kendisi iptal olur; ana kaydın sayısı düşer.
    - Ana kayıtsa ve ona eklenmiş başka vatandaşların bildirimleri varsa, en eski bildirim ana kayıt olur;
      diğer vatandaşların başvuruları kaybolmaz.
    Döner: {"birimler": [...], "yeni_ana": id | None, "ana_id": id | None}
    """
    bid = int(bildirim_id)
    with baglan() as con:
        b = con.execute("SELECT * FROM bildirimler WHERE id = ? AND kullanici_id = ?", (bid, int(kullanici_id))).fetchone()
        if b is None:
            raise LookupError("Bildirim bulunamadı.")
        if b["durum"] != "Yeni":
            raise ValueError("Yalnızca henüz işleme alınmamış (Beklemede) başvurular iptal edilebilir.")
        simdi = _simdi()
        birimler = [r[0] for r in con.execute("SELECT birim FROM bildirim_birim WHERE bildirim_id = ?", (bid,))]
        yeni_ana = None
        if b["ana_id"] is None:
            cocuklar = con.execute("SELECT id FROM bildirimler WHERE ana_id = ? AND durum != 'İptal Edildi' ORDER BY tarih, id",
                                   (bid,)).fetchall()
            if cocuklar:
                yeni_ana = cocuklar[0]["id"]
                diger = [c["id"] for c in cocuklar[1:]]
                notlar = json.loads(b["notlar"] or "[]")
                notlar.append(f"İlk bildirim (#{bid}) vatandaş tarafından iptal edildi; kayıt #{yeni_ana} üzerinden sürüyor")
                yeni_kat = con.execute("SELECT kategoriler FROM bildirimler WHERE id = ?", (yeni_ana,)).fetchone()[0]
                kat = list(dict.fromkeys(json.loads(yeni_kat or "[]") + json.loads(b["kategoriler"] or "[]")))
                con.execute("UPDATE bildirimler SET ana_id = NULL, aciliyet = MAX(aciliyet, ?), kategoriler = ?, notlar = ?, "
                            "guncelleme = ? WHERE id = ?", (b["aciliyet"], json.dumps(kat, ensure_ascii=False),
                                                           json.dumps(notlar, ensure_ascii=False), simdi, yeni_ana))
                if diger:
                    con.execute(f"UPDATE bildirimler SET ana_id = ? WHERE id IN ({','.join('?' * len(diger))})", [yeni_ana, *diger])
                con.executemany("INSERT OR IGNORE INTO bildirim_birim (bildirim_id, birim) VALUES (?, ?)",
                                [(yeni_ana, x) for x in birimler])
                con.execute("INSERT OR IGNORE INTO destekler (bildirim_id, kullanici_id, tarih) "
                            "SELECT ?, kullanici_id, tarih FROM destekler WHERE bildirim_id = ? AND kullanici_id != "
                            "(SELECT kullanici_id FROM bildirimler WHERE id = ?)", (yeni_ana, bid, yeni_ana))
                con.execute("DELETE FROM destekler WHERE bildirim_id = ?", (bid,))
        con.execute("UPDATE bildirimler SET durum = 'İptal Edildi', guncelleme = ? WHERE id = ?", (simdi, bid))
        if b["ana_id"] is not None:
            birimler = [r[0] for r in con.execute("SELECT birim FROM bildirim_birim WHERE bildirim_id = ?", (b["ana_id"],))]
    return {"birimler": birimler, "yeni_ana": yeni_ana, "ana_id": b["ana_id"]}


def bildirim_sahipleri(bildirim_id: int) -> list[int]:
    """Bir kaydın ve ona eklenmiş tekrar bildirimlerin sahibi vatandaşlar (canlı durum bildirimi için)."""
    with baglan() as con:
        return [r[0] for r in con.execute(
            "SELECT DISTINCT kullanici_id FROM bildirimler WHERE (id = ? OR ana_id = ?) AND kullanici_id IS NOT NULL "
            "AND durum != 'İptal Edildi'", (int(bildirim_id), int(bildirim_id)))]


# ---------- Şifre değiştirme ve demo hesapları ----------
def sifre_degistir(kullanici_id: int, mevcut: str, yeni: str) -> None:
    """Mevcut şifre doğrulanmadan şifre değişmez. Yeni şifre guvenlik.sifre_kontrol'den geçmiş olmalı."""
    with baglan() as con:
        k = con.execute("SELECT sifre_hash FROM kullanicilar WHERE id = ?", (int(kullanici_id),)).fetchone()
        if k is None or not G.sifre_dogrula(mevcut or "", k["sifre_hash"]):
            raise ValueError("Mevcut şifre hatalı.")
        if G.sifre_dogrula(yeni, k["sifre_hash"]):
            raise ValueError("Yeni şifre mevcut şifreyle aynı olamaz.")
        con.execute("UPDATE kullanicilar SET sifre_hash = ?, hatali_giris = 0, kilit_bitis = NULL WHERE id = ?",
                    (G.sifre_hashle(yeni), int(kullanici_id)))


def sifre_yenile(kullanici_adi: str, yeni_sifre: str) -> bool:
    """Yönetim komutu için: şifreyi değiştirir ve hesap kilidini kaldırır. Hesap yoksa False."""
    with baglan() as con:
        n = con.execute("UPDATE kullanicilar SET sifre_hash = ?, hatali_giris = 0, kilit_bitis = NULL WHERE kullanici_adi = ?",
                        (G.sifre_hashle(yeni_sifre), kullanici_adi)).rowcount
    return n > 0


def ayar(anahtar: str, deger: str | None = None) -> str | None:
    with baglan() as con:
        if deger is not None:
            con.execute("INSERT OR REPLACE INTO ayarlar (anahtar, deger) VALUES (?, ?)", (anahtar, deger))
            return deger
        r = con.execute("SELECT deger FROM ayarlar WHERE anahtar = ?", (anahtar,)).fetchone()
        return r[0] if r else None


# Demo verisi: yalnızca bu iki örnek bildirim kalır (önceki 47 örnek panelleri kalabalıklaştırıyordu)
ORNEK_KALACAK = (
    "Patlak su borusu nedeniyle asfalt çöktü, yolda büyük bir çukur oluştu.",
    "Pazar yerinin arkasındaki çöp konteynerleri iki gündür boşaltılmadı, taşıyor.",
)


def ornek_bildirimleri_azalt() -> int:
    """Bir kez çalışır (ayar: ornek_azaltildi_v1; Firestore'a da yazıldığı için tüm sunucularda bir kez).

    Örnek (kaynak = 'ornek') bildirimlerden yalnızca ORNEK_KALACAK kalır; vatandaşların gerçek bildirimlerine
    dokunulmaz. Gerçek bir bildirim silinen bir örneğe eklenmişse kendi başına ana kayıt olur ve birimlerini korur.
    Döner: silinen kayıt sayısı.
    """
    if ayar("ornek_azaltildi_v1"):
        return 0
    with baglan() as con:
        kalan = ",".join("?" * len(ORNEK_KALACAK))
        sil = [r[0] for r in con.execute(
            f"SELECT id FROM bildirimler WHERE (kaynak = 'ornek' AND metin NOT IN ({kalan})) "
            "OR metin LIKE 'CANLI TEST (Claude)%'", ORNEK_KALACAK)]
        if sil:
            yer = ",".join("?" * len(sil))
            yetimler = con.execute(f"SELECT id, ana_id FROM bildirimler WHERE ana_id IN ({yer}) AND id NOT IN ({yer})",
                                   sil + sil).fetchall()
            for cocuk in yetimler:   # silinen örneğe eklenmiş gerçek bildirim -> kendi başına ana kayıt
                birimler = [r[0] for r in con.execute("SELECT birim FROM bildirim_birim WHERE bildirim_id = ?",
                                                      (cocuk["ana_id"],))]
                con.execute("UPDATE bildirimler SET ana_id = NULL, guncelleme = ? WHERE id = ?", (_simdi(), cocuk["id"]))
                con.executemany("INSERT OR IGNORE INTO bildirim_birim (bildirim_id, birim) VALUES (?, ?)",
                                [(cocuk["id"], b) for b in birimler])
            con.execute(f"DELETE FROM destekler WHERE bildirim_id IN ({yer})", sil)
            con.execute(f"DELETE FROM bildirim_birim WHERE bildirim_id IN ({yer})", sil)
            con.execute(f"DELETE FROM bildirimler WHERE id IN ({yer}) AND ana_id IS NOT NULL", sil)  # önce eklenenler
            con.execute(f"DELETE FROM bildirimler WHERE id IN ({yer})", sil)
        con.execute("INSERT OR REPLACE INTO ayarlar (anahtar, deger) VALUES ('ornek_azaltildi_v1', ?)", (_simdi(),))
    return len(sil)


def demo_hesaplarini_hazirla(sifirla: bool = False) -> list[tuple[str, str]]:
    """Demo hesaplarını sabit şifrelerle hazırlar; her bilgisayarda aynı kullanıcı adı ve şifre.

    - Hesap yoksa oluşturur.
    - Eski (rastgele şifreli) bir veritabanıysa şifreleri BİR KEZ sabit şifreye çeker.
    - Sonradan "Şifre değiştir" ile değiştirilen şifrelere dokunmaz (sifirla=True hariç).
    Döner: şifresi bu çağrıda yazılan hesaplar [(kullanıcı adı, şifre)].
    """
    gecis_yapildi = ayar("sabit_demo_sifreleri") == "1"
    yazilan = []
    for kadi, rol, birim, ad, sifre in S.DEMO_HESAPLARI:
        try:
            kullanici_ekle(kadi, f"{kadi}@demo.sehirnabzi.local", ad, sifre, rol=rol, birim=birim)
            yazilan.append((kadi, sifre))
        except ValueError:
            if sifirla or not gecis_yapildi:
                sifre_yenile(kadi, sifre)
                yazilan.append((kadi, sifre))
    ayar("sabit_demo_sifreleri", "1")
    return yazilan
