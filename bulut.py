"""Firestore merkezi veritabanı (Firebase ücretsiz Spark planı).

Nasıl çalışır?
  - MERKEZİ veritabanı Firestore'dur: kullanıcılar (şifre özetleriyle), bildirimler, birim atamaları, destekler,
    ayarlar ve fotoğraflar orada durur. Farklı ağlardaki bilgisayarlar aynı verileri görür.
  - Her bilgisayardaki sehir_nabzi.db yalnızca HIZLI YEREL KOPYADIR (önbellek). Uygulamanın test edilmiş
    sorguları (birleştirme, öncelik, yetki) bu kopya üzerinde çalışır; Firestore okuma kotası harcanmaz.
  - Yerelde yapılan her değişiklik (SQLite tetikleyicileri "degisiklikler" tablosuna yazar) arka planda
    hemen Firestore'a gönderilir. Firestore'daki her değişiklik canlı dinleyiciyle yerel kopyaya işlenir.
  - İnternet kısa süre kesilirse değişiklikler sırada bekler, bağlantı gelince gönderilir.
  - Kimlik numaraları (#48 gibi) Firestore'daki sayaçtan bloklar hâlinde alınır: iki bilgisayar aynı
    numarayı veremez.
  - Canlı bildirimler ("yeni bildirim", "durum güncellendi") "olaylar" koleksiyonu üzerinden diğer
    bilgisayarlardaki panellere de iletilir.

Etkinleştirme: Firebase'den indirilen hizmet hesabı anahtarını proje klasörüne firebase_anahtari.json adıyla
koyun (ya da FIREBASE_ANAHTARI ortam değişkeniyle yolunu verin). Ayrıntı: FIRESTORE_KURULUM.md
Anahtar yoksa uygulama tamamen yerel çalışır (bu modül devre dışı kalır).
"""
import io
import os
import queue
import shutil
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

KOK = Path(__file__).parent
ANAHTAR_DOSYASI = KOK / "firebase_anahtari.json"
SUNUCU_ID = uuid.uuid4().hex[:12]          # bu çalıştırmanın kimliği: kendi yazdıklarımızı geri uygulamayız
ID_BLOK = 5                                 # kimlik numaraları Firestore sayacından 5'erli bloklarla alınır
FOTO_MAX_BAYT = 900_000                     # Firestore belge sınırı 1 MiB

# Yerel tablo -> birincil anahtar sütunları (Firestore'da koleksiyon adı tablo adıyla aynı)
TABLOLAR = {
    "kullanicilar": ("id",),
    "bildirimler": ("id",),
    "bildirim_birim": ("bildirim_id", "birim"),
    "destekler": ("bildirim_id", "kullanici_id"),
    "ayarlar": ("anahtar",),
}
TAMSAYI_ANAHTAR = {"id", "bildirim_id", "kullanici_id"}

_aktif: "Senkron | None" = None


def _sureli(fn, saniye: float, *args):
    """fn'i en fazla `saniye` bekler; internet yokken Firebase kütüphanesi dakikalarca deneyebilir."""
    sonuc, hata = [], []

    def calis():
        try:
            sonuc.append(fn(*args))
        except BaseException as e:  # noqa: BLE001
            hata.append(e)
    t = threading.Thread(target=calis, daemon=True)
    t.start()
    t.join(saniye)
    if t.is_alive():
        raise TimeoutError(f"Firestore {int(saniye)} saniye içinde yanıt vermedi (internet bağlantısı?)")
    if hata:
        raise hata[0]
    return sonuc[0] if sonuc else None


def aktif() -> "Senkron | None":
    return _aktif


def anahtar_yolu() -> Path | None:
    yol = Path(os.environ.get("FIREBASE_ANAHTARI") or ANAHTAR_DOSYASI)
    return yol if yol.is_file() else None


def anahtar_kaynagi():
    """Firebase hizmet hesabı anahtarı: bulut sunucusunda FIREBASE_ANAHTARI_JSON ortam değişkeninin İÇERİĞİ
    (Render'da gizli değişken olarak girilir, GitHub'a konmaz); bilgisayarda firebase_anahtari.json dosyası."""
    icerik = (os.environ.get("FIREBASE_ANAHTARI_JSON") or "").strip()
    if icerik.startswith("{"):
        import json
        return json.loads(icerik)
    yol = anahtar_yolu()
    return str(yol) if yol else None


def anahtar_var_mi() -> bool:
    return bool((os.environ.get("FIREBASE_ANAHTARI_JSON") or "").strip()) or anahtar_yolu() is not None


# ============================================================
# Firestore erişimi (gerçek). Testlerde aynı arayüze sahip sahte bir depo kullanılır.
# ============================================================
class FirestoreDepo:
    def __init__(self, kaynak):
        import firebase_admin
        from firebase_admin import credentials, firestore
        kimlik = credentials.Certificate(kaynak if isinstance(kaynak, dict) else str(kaynak))
        self.uygulama = firebase_admin.initialize_app(kimlik, name=f"sehirnabzi-{SUNUCU_ID}")
        self.fs = firestore.client(self.uygulama)
        self.firestore = firestore
        self.proje_id = kimlik.project_id

    def sunucu_zamani(self):
        return self.firestore.SERVER_TIMESTAMP

    def yaz_toplu(self, islemler: list) -> None:
        """islemler: [(koleksiyon, belge_id, veri | None)]  None = sil. Firestore toplu yazma sınırı 500."""
        for i in range(0, len(islemler), 400):
            toplu = self.fs.batch()
            for kol, bid, veri in islemler[i:i + 400]:
                ref = self.fs.collection(kol).document(bid)
                if veri is None:
                    toplu.delete(ref)
                else:
                    toplu.set(ref, veri)
            toplu.commit(timeout=30)

    def oku(self, kol: str, bid: str) -> dict | None:
        s = self.fs.collection(kol).document(bid).get(timeout=20)
        return s.to_dict() if s.exists else None

    def dinle(self, kol: str, geri_cagir, son_dakika: int | None = None):
        """geri_cagir([(tur, belge_id, veri)], ilk_mi). tur: ADDED / MODIFIED / REMOVED."""
        sorgu = self.fs.collection(kol)
        if son_dakika:
            from google.cloud.firestore_v1 import FieldFilter
            sinir = datetime.now(timezone.utc) - timedelta(minutes=son_dakika)
            sorgu = sorgu.where(filter=FieldFilter("zaman", ">=", sinir))
        ilk = [True]

        def sarmal(_anlik, degisiklikler, _zaman):
            liste = [(d.type.name, d.document.id, d.document.to_dict() or {}) for d in degisiklikler]
            try:
                geri_cagir(liste, ilk[0])
            finally:
                ilk[0] = False
        return sorgu.on_snapshot(sarmal)

    def sayac(self, alan: str, adet: int) -> int:
        """Sayacı atomik olarak artırır, yeni değeri döndürür (işlem/transaction)."""
        ref = self.fs.collection("sayaclar").document("kimlik")

        @self.firestore.transactional
        def artir(islem):
            s = ref.get(transaction=islem)
            yeni = int((s.to_dict() or {}).get(alan, 0) if s.exists else 0) + adet
            islem.set(ref, {alan: yeni}, merge=True)
            return yeni
        return artir(self.fs.transaction())

    def sayac_ayarla(self, degerler: dict) -> None:
        self.fs.collection("sayaclar").document("kimlik").set(degerler, merge=True)

    def eski_olaylari_sil(self, saat: int = 1) -> None:
        from google.cloud.firestore_v1 import FieldFilter
        sinir = datetime.now(timezone.utc) - timedelta(hours=saat)
        eski = list(self.fs.collection("olaylar").where(filter=FieldFilter("zaman", "<", sinir)).limit(300).stream(timeout=30))
        if eski:
            self.yaz_toplu([("olaylar", d.id, None) for d in eski])


# ============================================================
# Senkron motoru
# ============================================================
class Senkron:
    def __init__(self, db_yolu: Path, depo, es_zamanli: bool = False):
        self.yol = Path(db_yolu)
        self.depo = depo
        self.kimlik = uuid.uuid4().hex[:12]  # bu çalıştırmanın kimliği: kendi yazdıklarımızı geri uygulamayız
        self.es_zamanli = es_zamanli       # testler: her şey hemen ve aynı iş parçacığında
        self.kilit = threading.RLock()
        self.id_kilit = threading.Lock()
        self.bloklar: dict[str, list[int]] = {}
        self.tetik = threading.Event()
        self.olay_kuyrugu: queue.Queue = queue.Queue()
        self.foto_kuyrugu: queue.Queue = queue.Queue()
        self.olay_dinleyici = None         # server.py bağlar: diğer bilgisayarlardan gelen canlı olaylar
        self.son_hata = None
        self.dinleyiciler = []
        self.ilk_yuklendi = {t: threading.Event() for t in TABLOLAR}
        self.calisiyor = False
        self.sutunlar: dict[str, set] = {}

    # ---------- yardımcılar ----------
    def _baglan(self):
        con = sqlite3.connect(self.yol, timeout=15)
        con.row_factory = sqlite3.Row
        return con

    def _sutunlari_oku(self, con):
        for t in TABLOLAR:
            self.sutunlar[t] = {r["name"] for r in con.execute(f"PRAGMA table_info({t})")}

    @staticmethod
    def _anahtar_parcalari(tablo: str, anahtar: str) -> list:
        parcalar = anahtar.split("|", len(TABLOLAR[tablo]) - 1)
        return [int(p) if s in TAMSAYI_ANAHTAR else p for s, p in zip(TABLOLAR[tablo], parcalar)]

    @staticmethod
    def _anahtar_ifadesi(tablo: str) -> str:
        return " || '|' || ".join(f"CAST({s} AS TEXT)" for s in TABLOLAR[tablo])

    def _satir_oku(self, con, tablo: str, anahtar: str) -> dict | None:
        kosul = " AND ".join(f"{s} = ?" for s in TABLOLAR[tablo])
        r = con.execute(f"SELECT * FROM {tablo} WHERE {kosul}", self._anahtar_parcalari(tablo, anahtar)).fetchone()
        return dict(r) if r else None

    def _yerel_ayar(self, con, anahtar: str, deger: str | None = None):
        if deger is not None:
            con.execute("INSERT OR REPLACE INTO yerel_ayar (anahtar, deger) VALUES (?, ?)", (anahtar, deger))
            return deger
        r = con.execute("SELECT deger FROM yerel_ayar WHERE anahtar = ?", (anahtar,)).fetchone()
        return r[0] if r else None

    # ---------- başlangıç ----------
    def ilk_esitleme(self) -> str:
        """Yerel veritabanını bu Firebase projesiyle eşitler. Döner: yapılan işin açıklaması."""
        with self.kilit:
            con = self._baglan()
            try:
                self._sutunlari_oku(con)
                bagli = self._yerel_ayar(con, "bulut_proje") == self.depo.proje_id
                con.execute("UPDATE senkron_bayrak SET kayit = 1")
                con.commit()
                if bagli:
                    aciklama = "yerel kopya merkezle eşitleniyor"
                else:
                    uzak_bos = self.depo.oku("sayaclar", "kimlik") is None
                    if uzak_bos:
                        # İlk kez: bu bilgisayardaki veriler merkezi veritabanı olur
                        for t in TABLOLAR:
                            con.execute(f"INSERT INTO degisiklikler (tablo, anahtar) SELECT ?, {self._anahtar_ifadesi(t)} FROM {t}", (t,))
                        con.commit()
                        en_buyuk = {t: con.execute(f"SELECT COALESCE(MAX(id), 0) FROM {t}").fetchone()[0]
                                    for t in ("kullanicilar", "bildirimler")}
                        aciklama = "bu bilgisayardaki veriler merkeze (Firestore) yüklendi"
                    else:
                        # Merkezde veri var: yerel veriler yedeklenir, yerel kopya merkezden doldurulur
                        con.close()
                        yedek = self.yol.with_name(f"sehir_nabzi_yedek_{datetime.now():%Y%m%d_%H%M%S}.db")
                        shutil.copy2(self.yol, yedek)
                        con = self._baglan()
                        con.execute("PRAGMA foreign_keys = OFF")
                        con.execute("UPDATE senkron_bayrak SET kayit = 0")
                        for t in ("destekler", "bildirim_birim", "bildirimler", "kullanicilar", "ayarlar"):
                            con.execute(f"DELETE FROM {t}")
                        con.execute("DELETE FROM degisiklikler")
                        con.execute("UPDATE senkron_bayrak SET kayit = 1")
                        en_buyuk = None
                        aciklama = f"merkezdeki veriler indiriliyor (eski yerel veriler yedeklendi: {yedek.name})"
                    if uzak_bos:
                        # Önce sayaçlar: gönderim yarıda kesilse bile yeni numaralar mevcut kayıtlarla çakışmaz
                        self.depo.sayac_ayarla(en_buyuk)
                    self._yerel_ayar(con, "bulut_proje", self.depo.proje_id)
                    con.commit()
                    if uzak_bos:
                        while self.gonder():
                            pass
            finally:
                con.close()
        return aciklama

    def dinlemeye_basla(self, bekle: float = 30.0) -> bool:
        for t in TABLOLAR:
            self.dinleyiciler.append(self.depo.dinle(t, lambda d, ilk, t=t: self._uygula(t, d, ilk)))
        self.dinleyiciler.append(self.depo.dinle("olaylar", self._olay_geldi, son_dakika=2))
        son = time.time() + bekle
        return all(e.wait(max(0.0, son - time.time())) for e in self.ilk_yuklendi.values())

    def arka_plani_baslat(self):
        if self.es_zamanli or self.calisiyor:
            return
        self.calisiyor = True
        threading.Thread(target=self._dongu, name="firestore-gonderici", daemon=True).start()

    # ---------- yerel -> Firestore ----------
    def tetikle(self):
        """db.baglan() her yazmadan sonra çağırır."""
        if self.es_zamanli:
            try:
                _sureli(self.gonder, 30)
            except Exception as e:  # noqa: BLE001  (internet yoksa sırada bekler, sonraki açılışta gönderilir)
                self.son_hata = str(e)
                print(f"[Firestore] Şu an gönderilemedi, sırada bekliyor: {str(e)[:120]}")
        else:
            self.tetik.set()

    def gonder(self) -> int:
        """Bekleyen yerel değişiklikleri Firestore'a yazar. Döner: gönderilen kayıt sayısı (hata olursa istisna)."""
        with self.kilit:
            con = self._baglan()
            try:
                satirlar = con.execute("SELECT id, tablo, anahtar FROM degisiklikler ORDER BY id LIMIT 2000").fetchall()
                if not satirlar:
                    return 0
                son_id = satirlar[-1]["id"]
                islemler = []
                for tablo, anahtar in dict.fromkeys((r["tablo"], r["anahtar"]) for r in satirlar):
                    if tablo not in TABLOLAR:
                        continue
                    satir = self._satir_oku(con, tablo, anahtar)
                    islemler.append((tablo, anahtar, None if satir is None else {**satir, "_kaynak": self.kimlik}))
                self.depo.yaz_toplu(islemler)
                con.execute("DELETE FROM degisiklikler WHERE id <= ?", (son_id,))
                con.commit()
                self.son_hata = None
                return len(islemler)
            finally:
                con.close()

    def yeni_id(self, tablo: str) -> int:
        """Tüm bilgisayarlarda benzersiz kimlik numarası (Firestore sayacından blok hâlinde)."""
        with self.id_kilit:
            blok = self.bloklar.get(tablo) or []
            if not blok:
                try:
                    son = _sureli(self.depo.sayac, 12, tablo, ID_BLOK)
                except Exception as e:  # noqa: BLE001
                    self.son_hata = str(e)
                    raise ValueError("Merkezi veritabanına (Firestore) ulaşılamıyor. İnternet bağlantısını "
                                     "kontrol edip tekrar deneyin.") from e
                blok = list(range(son - ID_BLOK + 1, son + 1))
            kimlik = blok.pop(0)
            self.bloklar[tablo] = blok
            return kimlik

    # ---------- Firestore -> yerel ----------
    def _uygula(self, tablo: str, degisiklikler: list, ilk: bool):
        try:
            with self.kilit:
                con = self._baglan()
                try:
                    if not self.sutunlar:
                        self._sutunlari_oku(con)
                    con.execute("PRAGMA foreign_keys = OFF")
                    bekleyen = {r[0] for r in con.execute("SELECT anahtar FROM degisiklikler WHERE tablo = ?", (tablo,))}
                    con.execute("UPDATE senkron_bayrak SET kayit = 0")
                    try:
                        for tur, bid, veri in degisiklikler:
                            if veri.get("_kaynak") == self.kimlik or bid in bekleyen:
                                continue  # kendi yazdığımız ya da yerelde daha yeni hâli gönderilmeyi bekliyor
                            if tur == "REMOVED":
                                kosul = " AND ".join(f"{s} = ?" for s in TABLOLAR[tablo])
                                con.execute(f"DELETE FROM {tablo} WHERE {kosul}", self._anahtar_parcalari(tablo, bid))
                            else:
                                self._ust_yaz(con, tablo, veri)
                    finally:
                        con.execute("UPDATE senkron_bayrak SET kayit = 1")
                        con.commit()
                finally:
                    con.close()
        except Exception as e:  # noqa: BLE001  (dinleyici iş parçacığı çökmesin)
            print(f"[Firestore] {tablo} değişikliği yerele işlenemedi: {e}")
        finally:
            if ilk:
                self.ilk_yuklendi[tablo].set()

    def _ust_yaz(self, con, tablo: str, veri: dict):
        sutun = [c for c in veri if not c.startswith("_") and c in self.sutunlar.get(tablo, ())]
        anahtar = TABLOLAR[tablo]
        if not all(a in sutun for a in anahtar):
            return
        guncelle = [c for c in sutun if c not in anahtar]
        sql = (f"INSERT INTO {tablo} ({', '.join(sutun)}) VALUES ({', '.join('?' * len(sutun))}) "
               f"ON CONFLICT({', '.join(anahtar)}) DO " +
               ("UPDATE SET " + ", ".join(f"{c} = excluded.{c}" for c in guncelle) if guncelle else "NOTHING"))
        degerler = [veri[c] for c in sutun]
        try:
            con.execute(sql, degerler)
        except sqlite3.IntegrityError:
            if tablo != "kullanicilar":
                raise
            # Aynı kullanıcı adı/e-posta yerelde farklı numarayla varsa merkezdeki geçerlidir
            con.execute("DELETE FROM kullanicilar WHERE (kullanici_adi = ? OR eposta = ?) AND id != ?",
                        (veri.get("kullanici_adi"), veri.get("eposta"), veri.get("id")))
            con.execute(sql, degerler)

    # ---------- canlı olaylar ----------
    def olay_gonder(self, olay: str, birimler, veri: dict, kullanicilar=()):
        belge = {"olay": olay, "birimler": list(birimler or []), "veri": veri,
                 "kullanicilar": [int(k) for k in (kullanicilar or ())], "_kaynak": self.kimlik,
                 "zaman": self.depo.sunucu_zamani()}
        if self.es_zamanli:
            self.depo.yaz_toplu([("olaylar", uuid.uuid4().hex, belge)])
        else:
            self.olay_kuyrugu.put(belge)
            self.tetik.set()

    def _olay_geldi(self, degisiklikler: list, ilk: bool):
        if ilk or self.olay_dinleyici is None:
            return  # başlangıçta eski olaylar yeniden gösterilmez
        for tur, _bid, v in degisiklikler:
            if tur != "ADDED" or v.get("_kaynak") == self.kimlik:
                continue
            arg = (v.get("olay", ""), v.get("birimler") or [], v.get("veri") or {}, v.get("kullanicilar") or [])
            if self.es_zamanli:
                self.olay_dinleyici(*arg)
            else:  # verinin kendisi ayrı koleksiyondan gelir; panel yenilendiğinde hazır olsun diye kısa bekleme
                threading.Timer(0.8, self.olay_dinleyici, args=arg).start()

    # ---------- fotoğraflar ----------
    def foto_yukle(self, ad: str, yol: Path):
        if self.es_zamanli:
            self._foto_gonder(ad, yol)
        else:
            self.foto_kuyrugu.put((ad, yol))
            self.tetik.set()

    def _foto_gonder(self, ad: str, yol: Path):
        if not Path(yol).is_file():
            return  # ör. yapay zekâ "alakasız" bulduğu için silinen fotoğraf
        veri = Path(yol).read_bytes()
        if len(veri) > FOTO_MAX_BAYT:
            from PIL import Image
            with Image.open(io.BytesIO(veri)) as resim:
                resim = resim.convert("RGB")
                for kenar, kalite in ((1280, 80), (1024, 72), (800, 65)):
                    kopya = resim.copy()
                    kopya.thumbnail((kenar, kenar))
                    tampon = io.BytesIO()
                    kopya.save(tampon, "JPEG", quality=kalite)
                    veri = tampon.getvalue()
                    if len(veri) <= FOTO_MAX_BAYT:
                        break
        self.depo.yaz_toplu([("fotograflar", ad, {"veri": veri, "_kaynak": self.kimlik})])

    def foto_getir(self, ad: str, hedef: Path) -> bool:
        """Fotoğraf başka bir bilgisayara yüklendiyse Firestore'dan indirip yerele kaydeder."""
        try:
            d = _sureli(self.depo.oku, 12, "fotograflar", ad)
        except Exception as e:  # noqa: BLE001
            self.son_hata = str(e)
            return False
        if not d or not d.get("veri"):
            return False
        Path(hedef).parent.mkdir(parents=True, exist_ok=True)
        Path(hedef).write_bytes(bytes(d["veri"]))
        return True

    # ---------- arka plan ----------
    def _dongu(self):
        son_temizlik = 0.0
        son_uyari = 0.0
        while True:
            self.tetik.wait(timeout=5)
            self.tetik.clear()
            try:
                while self.gonder():
                    pass
                olaylar = []
                while not self.olay_kuyrugu.empty():
                    olaylar.append(("olaylar", uuid.uuid4().hex, self.olay_kuyrugu.get_nowait()))
                if olaylar:
                    self.depo.yaz_toplu(olaylar)
                while not self.foto_kuyrugu.empty():
                    ad, yol = self.foto_kuyrugu.get_nowait()
                    try:
                        self._foto_gonder(ad, yol)
                    except Exception:
                        self.foto_kuyrugu.put((ad, yol))
                        raise
                if time.time() - son_temizlik > 600 and hasattr(self.depo, "eski_olaylari_sil"):
                    son_temizlik = time.time()
                    self.depo.eski_olaylari_sil()
            except Exception as e:  # noqa: BLE001  (internet yoksa değişiklikler sırada bekler)
                self.son_hata = str(e)
                if time.time() - son_uyari > 60:
                    son_uyari = time.time()
                    print(f"[Firestore] Gönderilemedi, sonra tekrar denenecek: {str(e)[:160]}")

    def durum(self) -> dict:
        try:
            con = self._baglan()
            bekleyen = con.execute("SELECT COUNT(*) FROM degisiklikler").fetchone()[0]
            con.close()
        except sqlite3.Error:
            bekleyen = None
        return {"aktif": True, "proje": self.depo.proje_id, "bekleyen": bekleyen, "son_hata": self.son_hata}


# ============================================================
# Başlatma (calistir.py ve yonetim.py çağırır)
# ============================================================
def baslat(db_modulu, depo=None, dinle: bool = True, es_zamanli: bool = False, ilk_kez_izin: bool = True) -> dict:
    """Firestore'u etkinleştirir. Anahtar yoksa {"aktif": False, ...} döner ve uygulama yerel çalışır.
    ilk_kez_izin=False (yönetim komutları): bu kopya henüz merkeze bağlanmadıysa hiçbir şey yapılmaz."""
    global _aktif
    if depo is None:
        try:
            kaynak = anahtar_kaynagi()
        except ValueError as e:
            _yerel_moda_gec(db_modulu)
            return {"aktif": False, "neden": f"FIREBASE_ANAHTARI_JSON geçerli bir JSON değil: {str(e)[:100]}"}
        if kaynak is None:
            _yerel_moda_gec(db_modulu)
            return {"aktif": False, "neden": "firebase_anahtari.json bulunamadı"}
        try:
            depo = FirestoreDepo(kaynak)
        except ImportError:
            _yerel_moda_gec(db_modulu)
            return {"aktif": False, "neden": "firebase-admin kurulu değil (python -m pip install firebase-admin)"}
        except Exception as e:  # noqa: BLE001
            _yerel_moda_gec(db_modulu)
            return {"aktif": False, "neden": f"anahtar dosyası okunamadı: {str(e)[:120]}"}
    s = Senkron(db_modulu.DB_YOLU, depo, es_zamanli=es_zamanli)
    try:
        _sureli(depo.oku, 20, "sayaclar", "kimlik")  # bağlantı denemesi (yalnızca okur)
    except Exception as e:  # noqa: BLE001
        if not ilk_kez_izin:
            return {"aktif": False, "neden": f"Firestore'a ulaşılamadı: {str(e)[:120]}"}
        _yerel_moda_gec(db_modulu)
        return {"aktif": False, "neden": f"Firestore'a ulaşılamadı, yerel modda açıldı ({str(e)[:140]})"}
    if not ilk_kez_izin:
        con = s._baglan()
        try:
            bagli = s._yerel_ayar(con, "bulut_proje") == depo.proje_id
        finally:
            con.close()
        if not bagli:
            return {"aktif": False, "neden": "bu kopya henüz Firestore'a bağlanmadı; önce uygulamayı bir kez açın"}
    try:
        aciklama = s.ilk_esitleme()
    except Exception as e:  # noqa: BLE001
        _yerel_moda_gec(db_modulu)
        return {"aktif": False, "neden": f"Firestore'a bağlanılamadı: {str(e)[:160]}"}
    db_modulu._kanca_degisti = s.tetikle
    db_modulu._kanca_yeni_id = s.yeni_id
    _aktif = s
    tamam = s.dinlemeye_basla() if dinle else True
    s.arka_plani_baslat()
    return {"aktif": True, "proje": depo.proje_id, "aciklama": aciklama, "ilk_yukleme_tamam": tamam}


def _yerel_moda_gec(db_modulu):
    """Anahtar yoksa: değişiklik kaydı kapanır. Daha önce Firestore'a bağlı bir kopyaysa bağ koparılır
    (bir sonraki Firestore açılışında yedeklenip merkezden yeniden doldurulur; kimlik çakışması olmaz)."""
    global _aktif
    _aktif = None
    db_modulu._kanca_degisti = None
    db_modulu._kanca_yeni_id = None
    try:
        con = sqlite3.connect(db_modulu.DB_YOLU, timeout=15)
        con.execute("UPDATE senkron_bayrak SET kayit = 0")
        con.execute("DELETE FROM degisiklikler")
        con.execute("DELETE FROM yerel_ayar WHERE anahtar = 'bulut_proje'")
        con.commit()
        con.close()
    except sqlite3.Error:
        pass
