"""Şehrin Nabzı web sunucusu (FastAPI).

Güvenlik katmanları:
- Oturum: rastgele token, HttpOnly + SameSite=Strict çerez, 30 dk hareketsizlikte biter
- CSRF: veri değiştiren her istekte X-CSRF-Token başlığı oturumdakiyle eşleşmeli
- Yetki: her uç nokta rolü kontrol eder; birim yalnızca kendi verisine erişir (db.py)
- Hız sınırı: IP başına giriş/kayıt denemesi sınırlı + hesap kilitleme (db.py)
- Güvenlik başlıkları: CSP, X-Frame-Options, nosniff, Referrer-Policy
- Tüm girdiler guvenlik.py ile doğrulanır
"""
import asyncio
import json
import re
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import ai
import bulut
import cevrimici
import db
import guvenlik as G
import mobil
import sabitler as S
import yonlendirme as Y
from app.modeller import BildirimGirdi  # arkadaşımızın veri sözleşmesi (yapay zekâ / mobil uygulama)

KOK = Path(__file__).parent
CEREZ = "sn_oturum"
SURUM = "8.5"  # arayüz ile sunucu sürümü eşleşmeli (app.js içindeki SURUM)

app = FastAPI(title="Şehrin Nabzı", docs_url=None, redoc_url=None, openapi_url=None)
db.tablo_olustur()


# ============================================================
# Güvenlik başlıkları
# ============================================================
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob: https://tile.openstreetmap.org https://*.tile.openstreetmap.org https://server.arcgisonline.com https://*.basemaps.cartocdn.com; "
       "connect-src 'self'; font-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


@app.middleware("http")
async def guvenlik_basliklari(request: Request, call_next):
    yanit = await call_next(request)
    yanit.headers["Content-Security-Policy"] = CSP
    yanit.headers["X-Frame-Options"] = "DENY"
    yanit.headers["X-Content-Type-Options"] = "nosniff"
    yanit.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"  # OSM harita sunucusu kaynak bilgisi istiyor
    yanit.headers["Permissions-Policy"] = "geolocation=(self), camera=(self), microphone=()"
    if request.url.path.startswith("/api/"):
        yanit.headers.setdefault("Cache-Control", "no-store")
    elif request.url.path.startswith("/static/") or request.url.path == "/":
        yanit.headers["Cache-Control"] = "no-cache"  # tarayıcı her seferinde güncel sürümü kontrol eder
    return yanit


# ============================================================
# Oturum yönetimi (bellekte)
# ============================================================
_oturumlar: dict[str, dict] = {}
_kilit = threading.Lock()


def _oturum_ac(kullanici: dict) -> tuple[str, str]:
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    with _kilit:
        _oturumlar[token] = {"kullanici": kullanici, "csrf": csrf, "son": time.time()}
    return token, csrf


def _oturum(request: Request) -> dict | None:
    token = request.cookies.get(CEREZ)
    if not token:
        return None
    with _kilit:
        o = _oturumlar.get(token)
        if o is None:
            return None
        if time.time() - o["son"] > S.OTURUM_SURESI_DK * 60:
            _oturumlar.pop(token, None)
            return None
        o["son"] = time.time()
        return o


def oturum_gerekli(request: Request) -> dict:
    o = _oturum(request)
    if o is None:
        raise HTTPException(401, "Oturumunuz sona erdi. Lütfen tekrar giriş yapın.")
    if request.method not in ("GET", "HEAD"):
        gelen = request.headers.get("X-CSRF-Token", "")
        if not secrets.compare_digest(gelen, o["csrf"]):
            raise HTTPException(403, "Güvenlik doğrulaması başarısız. Sayfayı yenileyin.", headers={"X-Hata-Kodu": "csrf"})
    return o["kullanici"]


def vatandas_gerekli(k: dict = Depends(oturum_gerekli)) -> dict:
    if k["rol"] != "vatandas":
        raise HTTPException(403, "Bu işlem yalnızca vatandaş hesapları içindir.")
    return k


def yonetici_gerekli(k: dict = Depends(oturum_gerekli)) -> dict:
    if k["rol"] != "yonetici":
        raise HTTPException(403, "Bu işlem yalnızca koordinasyon hesapları içindir.")
    return k


def birim_gerekli(k: dict = Depends(oturum_gerekli)) -> dict:
    if k["rol"] != "birim":
        raise HTTPException(403, "Bu işlem yalnızca birim hesapları içindir.")
    return k


# ============================================================
# IP bazlı hız sınırı (giriş ve kayıt için)
# ============================================================
_denemeler: dict[str, deque] = defaultdict(deque)


def istemci_ip(request: Request) -> str:
    """Gerçek istemci adresi. Cloudflare tüneli (bu bilgisayardaki cloudflared) üzerinden gelen isteklerde
    doğrudan bağlantı 127.0.0.1'den gelir; o zaman Cloudflare'in eklediği başlığa güvenilir. Başka bir
    adresten gelen isteğin bu başlığı yok sayılır (sahte başlıkla hız sınırı atlatılamaz)."""
    ip = request.client.host if request.client else "?"
    if ip in ("127.0.0.1", "::1"):
        ip = request.headers.get("cf-connecting-ip", ip)[:64]
    return ip


def _https_mi(request: Request) -> bool:
    if request.url.scheme == "https":
        return True
    yerel = request.client is not None and request.client.host in ("127.0.0.1", "::1")
    return yerel and request.headers.get("x-forwarded-proto", "") == "https"


def hiz_siniri(request: Request, limit: int = 10, pencere: int = 60):
    ip = istemci_ip(request)
    anahtar = f"{ip}:{request.url.path}"  # her uç noktanın sayacı ayrı
    simdi = time.time()
    with _kilit:
        q = _denemeler[anahtar]
        while q and simdi - q[0] > pencere:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(429, "Çok fazla deneme yaptınız. Lütfen bir dakika sonra tekrar deneyin.")
        q.append(simdi)


def _hata(e: ValueError):
    raise HTTPException(400, str(e))


@app.exception_handler(HTTPException)
async def http_hata(request: Request, exc: HTTPException):
    return JSONResponse({"hata": exc.detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))


HATA_KAYDI = KOK / "hata_kaydi.txt"


@app.exception_handler(Exception)
async def genel_hata(request: Request, exc: Exception):
    # İç hata ayrıntısı kullanıcıya sızdırılmaz; geliştirici için siyah pencereye ve hata_kaydi.txt'ye yazılır
    import traceback
    ayrinti = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    print(f"\n[HATA] {request.method} {request.url.path}: {type(exc).__name__}: {exc}  (ayrıntı: hata_kaydi.txt)")
    try:
        with open(HATA_KAYDI, "a", encoding="utf-8") as f:
            f.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} {request.method} {request.url.path} (sürüm {SURUM})\n{ayrinti}")
    except OSError:
        pass
    return JSONResponse({"hata": "Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin."}, status_code=500)


# ============================================================
# Genel uç noktalar
# ============================================================
@app.get("/api/sabitler")
def sabitler():
    return {
        "surum": SURUM,
        "veritabani": "Firestore" if bulut.aktif() else "Yerel",
        "genel_adres": cevrimici.adres, "online_istendi": cevrimici.istendi,
        "yuz_bulaniklastirma": G.yuz_bulaniklastirma_aktif(),
        "model_bagli": ai.model_bagli_mi(),
        "kategoriler": [{"ad": k, "birim": S.KATEGORI_BIRIM[k]} for k in S.KATEGORILER],
        "birimler": [{"ad": b, "aciklama": S.BIRIM_ACIKLAMA[b]} for b in S.BIRIMLER],
        "anadolu_ilceleri": S.ANADOLU_ILCELERI,
        "durumlar": S.DURUMLAR, "durum_etiket": S.DURUM_ETIKET, "acik_durumlar": list(S.ACIK_DURUMLAR),
        "birim_durumlari": S.BIRIM_DURUMLARI, "red_gerekce_min": S.RED_GEREKCE_MIN, "red_gerekce_max": S.RED_GEREKCE_MAX,
        "aciliyet": {str(k): {"renk": r, "etiket": e} for k, (r, e) in S.ACILIYET.items()},
        "ilceler": {ad: list(k) for ad, k in S.ILCELER.items()},
        "sinir": S.ISTANBUL_SINIR, "kara_verisi": S.KARA_VERISI, "deniz_mesaj": S.DENIZ_MESAJ,
        "merkez": list(S.ISTANBUL_MERKEZ),
        "metin_min": S.METIN_MIN, "metin_max": S.METIN_MAX,
        "min_kategori": S.MIN_KATEGORI, "max_kategori": S.MAX_KATEGORI,
        "foto_zorunlu": S.FOTO_ZORUNLU, "foto_zorunlu_mesaj": S.FOTO_ZORUNLU_MESAJ,
        "etiketler": list(S.ETIKETLER), "yakin_yaricap_m": S.YAKIN_YARICAP_M,
    }


@app.get("/api/saglik")
def saglik():
    """Bulut sunucusunun sağlık kontrolü ve uyanık tutma isteği için: veritabanına dokunmaz."""
    return {"durum": "ok", "surum": SURUM, "veritabani": "Firestore" if bulut.aktif() else "Yerel"}


@app.get("/api/istatistik")
def istatistik():
    return db.genel_istatistik()


class KayitIstegi(BaseModel):
    ad_soyad: str = Field(max_length=60)
    eposta: str = Field(max_length=254)
    kullanici_adi: str = Field(max_length=30)
    sifre: str = Field(max_length=128)
    sifre2: str = Field(max_length=128)
    kvkk: bool


@app.post("/api/kayit")
def kayit(veri: KayitIstegi, request: Request):
    hiz_siniri(request, limit=5)
    try:
        if not veri.kvkk:
            raise ValueError("Devam etmek için aydınlatma metnini onaylamalısınız.")
        kadi = G.kullanici_adi_kontrol(veri.kullanici_adi)
        db.kullanici_ekle(kadi, G.eposta_kontrol(veri.eposta), G.ad_soyad_kontrol(veri.ad_soyad),
                          G.sifre_kontrol(veri.sifre, veri.sifre2), rol="vatandas")
    except ValueError as e:
        _hata(e)
    return {"tamam": True, "kullanici_adi": kadi}


class GirisIstegi(BaseModel):
    kullanici_adi: str = Field(max_length=30)
    sifre: str = Field(max_length=128)


@app.post("/api/giris")
def giris(veri: GirisIstegi, request: Request, response: Response):
    hiz_siniri(request, limit=10)
    try:
        kadi = G.kullanici_adi_kontrol(veri.kullanici_adi)
    except ValueError:
        raise HTTPException(400, "Kullanıcı adı veya şifre hatalı.")
    try:
        k = db.giris_yap(kadi, veri.sifre)
    except ValueError as e:
        _hata(e)
    token, csrf = _oturum_ac(k)
    response.set_cookie(CEREZ, token, httponly=True, samesite="strict", secure=_https_mi(request),
                        max_age=S.OTURUM_SURESI_DK * 60 * 4, path="/")
    return {"kullanici": k, "csrf": csrf}


class SifreDegistirIstegi(BaseModel):
    mevcut: str = Field(max_length=128)
    yeni: str = Field(max_length=128)
    yeni2: str = Field(max_length=128)


@app.post("/api/sifre-degistir")
def sifre_degistir(veri: SifreDegistirIstegi, request: Request, k: dict = Depends(oturum_gerekli)):
    """Tüm roller: mevcut şifre doğrulanır, yeni şifre merkezi veritabanına yazılır.
    Güvenlik: bu kullanıcının diğer cihazlardaki oturumları kapatılır, bu oturum açık kalır."""
    hiz_siniri(request, limit=5)
    try:
        yeni = G.sifre_kontrol(veri.yeni, veri.yeni2)
        db.sifre_degistir(k["id"], veri.mevcut, yeni)
    except ValueError as e:
        _hata(e)
    bu = request.cookies.get(CEREZ, "")
    with _kilit:
        for token in [t for t, o in _oturumlar.items() if o["kullanici"]["id"] == k["id"] and t != bu]:
            _oturumlar.pop(token, None)
    return {"tamam": True}


@app.post("/api/cikis")
def cikis(request: Request, response: Response, k: dict = Depends(oturum_gerekli)):
    with _kilit:
        _oturumlar.pop(request.cookies.get(CEREZ, ""), None)
    response.delete_cookie(CEREZ, path="/")
    return {"tamam": True}


@app.get("/api/ben")
def ben(request: Request):
    o = _oturum(request)
    if o is None:
        return {"kullanici": None}
    return {"kullanici": o["kullanici"], "csrf": o["csrf"]}


@app.get("/api/foto/{ad}")
def foto(ad: str, k: dict = Depends(oturum_gerekli)):
    if not re.fullmatch(r"[0-9a-f]{32}\.jpg", ad) or not db.foto_gorebilir_mi(ad, k):
        raise HTTPException(404, "Fotoğraf bulunamadı.")
    yol = G.foto_yolu(ad)
    s = bulut.aktif()
    if yol is None and s is not None and s.foto_getir(ad, G.YUKLEME_KLASORU / ad):
        yol = G.foto_yolu(ad)  # fotoğraf başka bir bilgisayara yüklenmişti: Firestore'dan indirildi
    if yol is None:
        raise HTTPException(404, "Fotoğraf bulunamadı.")
    return FileResponse(yol, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


# ============================================================
# Vatandaş
# ============================================================
def _kaydet_ve_yayinla(veri: dict, yon: dict) -> dict:
    """Bildirimi kaydeder (tekrar birleştirme dahil) ve ilgili birimlerin paneline canlı iletir."""
    sonuc = db.bildirim_ekle({**veri, "kategoriler": yon["kategoriler"], "birimler": yon["birimler"],
                              "aciliyet": yon["aciliyet"], "notlar": yon["notlar"]})
    yayinla("guncellendi" if sonuc["ana_id"] else "yeni", sonuc["birimler"],
            {"id": sonuc["kayit_id"], "aciliyet": sonuc["aciliyet"], "birlesti": bool(sonuc["ana_id"])})
    return sonuc


@app.post("/api/bildirim")
async def bildirim_gonder(
    metin: str = Form(..., max_length=S.METIN_MAX + 50),
    ilce: str = Form(..., max_length=40),
    kategoriler: list[str] = Form(...),
    etiketler: list[str] = Form(default=[]),
    vatandas_derecesi: int | None = Form(None, ge=1, le=5),
    enlem: float | None = Form(None),
    boylam: float | None = Form(None),
    foto: UploadFile | None = File(None),
    k: dict = Depends(vatandas_gerekli),
):
    try:
        # Fotoğraf zorunlu: arayüz butonu kilitler, API de fotoğrafsız isteği 400 ile reddeder
        if S.FOTO_ZORUNLU and (foto is None or not foto.filename):
            raise ValueError(S.FOTO_ZORUNLU_MESAJ)
        if len(kategoriler) > 10 or len(etiketler) > 10:
            raise ValueError("Geçersiz istek.")
        if db.bugunku_bildirim_sayisi(k["id"]) >= S.GUNLUK_BILDIRIM_LIMITI:
            raise ValueError("Bugün için bildirim limitine ulaştınız. Lütfen yarın tekrar deneyin.")
        metin_t = G.metin_temizle(metin)
        ilce_t = G.ilce_kontrol(ilce)
        kategoriler_t = db.kategorileri_dogrula(kategoriler)
        etiketler_t = db.etiketleri_dogrula(etiketler)
        if enlem is None or boylam is None:
            enlem, boylam = S.ILCELER[ilce_t]
        enlem, boylam = G.konum_kontrol(enlem, boylam)
        foto_adi, yuz = None, 0
        if foto is not None and foto.filename:
            kayit = G.foto_kaydet(await foto.read(S.FOTO_MAX_BAYT + 1))
            foto_adi, yuz = kayit["ad"], kayit["yuz"]
            if bulut.aktif():  # diğer bilgisayarlardaki birimler de görebilsin (arka planda Firestore'a)
                bulut.aktif().foto_yukle(foto_adi, G.YUKLEME_KLASORU / foto_adi)
        yol = G.foto_yolu(foto_adi)

        # 1) Yapay zekâ: kategori + aciliyet
        # Gemini birkaç saniye sürebilir: ayrı iş parçacığında çalışır, sunucu (paneller, canlı akış) donmaz
        sonuc = await run_in_threadpool(ai.analiz_et, metin_t, str(yol) if yol else None, kategoriler_t)
        gerekce = [sonuc["gerekce"]] if sonuc["gerekce"] else []
        elenen = []  # vatandaşın seçip yapay zekânın görmediği kategoriler: o birimlere gönderilmez
        if sonuc["kaynak"] == "yapay zekâ modülü":
            # Kararı yapay zekâ verir: bildirim yalnızca fotoğraf ve açıklamada görülen sorunların birimlerine
            # gider. Vatandaşın seçtiği kategoriler ipucudur; yanlış seçim başka birimleri meşgul etmez.
            sirali = ([sonuc["model_kategori"]] if sonuc["model_kategori"] else []) + sonuc["ek_kategoriler"]
            elenen = [x for x in kategoriler_t if x not in sirali]
        else:
            # Yapay zekâ yok (internet, kota): kural tabanlı yedek, vatandaşın seçtiği kategorilerle çalışır
            birincil = sonuc["kategori"] if sonuc["kategori"] in kategoriler_t else kategoriler_t[0]
            sirali = [birincil] + [x for x in kategoriler_t if x != birincil]
            if sonuc.get("model_kategori") and sonuc["model_kategori"] not in sirali:
                sirali.append(sonuc["model_kategori"])
                gerekce.append(f"Yapay zekâ ayrıca '{sonuc['model_kategori']}' sorunu tespit etti.")
        birincil = sirali[0] if sirali else "Kapsam dışı / diğer"  # yapay zekâ "Diğer" dediyse Beyaz Masa
        aciliyet = sonuc["aciliyet"]
        gecerlilik, uyari = sonuc.get("gecerlilik", "gecerli"), sonuc.get("uyari") or ""
        # 1a) Yapay zekâ bildirimi alakasız bulduysa (maç, reklam, şaka, ilgisiz fotoğraf) kaydedilmez:
        #     vatandaş nedenini formda hemen görür, düzeltip tekrar gönderebilir.
        if gecerlilik == "alakasiz":
            if yol:
                yol.unlink(missing_ok=True)
            raise ValueError(uyari or "Bildiriminiz bir şehir sorunu içermiyor gibi görünüyor. "
                                      "Lütfen sorunu açıklayın ve varsa sorunun fotoğrafını ekleyin.")
        supheli = gecerlilik == "supheli"
        if not supheli:
            if not sirali:
                gerekce.append("Sorun dört ana kategoriden birine uymadığı için Beyaz Masa uygun birime yönlendirecek.")
            elif elenen:
                cok = len(elenen) > 1
                gerekce.append(f"Seçtiğiniz '{', '.join(elenen)}' {'kategorileri' if cok else 'kategorisi'} fotoğrafta "
                               f"ve açıklamada görülmediği için {'o birimlere' if cok else 'o birime'} gönderilmedi.")
            # 2) Vatandaşın hızlı etiketleri aciliyet için alt sınırdır
            etiket_alt = max([S.ETIKETLER[e] for e in etiketler_t], default=0)
            if etiket_alt > aciliyet:
                aciliyet = etiket_alt
                gerekce.append(f"Vatandaş etiketi dikkate alındı: {', '.join(etiketler_t)}.")
            # 3) Vatandaşın kendi verdiği derece aciliyeti en fazla 1 seviye yükseltebilir (kötüye kullanıma karşı)
            if vatandas_derecesi and vatandas_derecesi > aciliyet:
                aciliyet = min(vatandas_derecesi, aciliyet + 1)
                gerekce.append(f"Vatandaşın değerlendirmesi ({vatandas_derecesi}/5) dikkate alındı.")
            # 4) Arkadaşımızın yönlendirme motoru: birimler + güvenlik kuralları (su + elektrik vb.)
            yon = Y.yonlendir_bildirim(sirali, aciliyet, metin_t, enlem, boylam, ilce_t)
            if elenen:  # birim personeli ve Beyaz Masa vatandaşın ilk seçimini yine de görebilsin
                yon["notlar"] = [f"Vatandaş ayrıca {', '.join(elenen)} seçmişti; yapay zekâ fotoğraf ve açıklamada "
                                 f"bu sorunları görmediği için o birimlere gönderilmedi."] + yon["notlar"]
        else:
            # 1b) Şüpheli bildirim (ör. metinle uyuşmayan fotoğraf): Beyaz Masa (canlı destek) inceler.
            #     Etiketler ve vatandaş derecesi aciliyeti yükseltemez; "kapsam dışı" kategorisiyle kaydedildiği
            #     için yakındaki gerçek kayıtlarla birleşip onların önceliğini de yükseltemez.
            yon = Y.yonlendir_bildirim([], aciliyet, metin_t, enlem, boylam, ilce_t)
            yon["notlar"] = [f"Yapay zekâ şüpheli buldu: {uyari or 'açıklama ve fotoğraf uyuşmuyor.'}",
                             f"Vatandaşın seçtiği kategori: {', '.join(kategoriler_t)}. Beyaz Masa kontrol edecek."] + yon["notlar"]
            gerekce.append("Şüpheli bulundu; Beyaz Masa (canlı destek) kontrol edecek.")
        kayit = _kaydet_ve_yayinla({
            "kullanici_id": k["id"], "metin": metin_t, "foto": foto_adi, "ilce": ilce_t, "enlem": enlem, "boylam": boylam,
            "kategori": birincil, "etiketler": etiketler_t, "gerekce": " ".join(gerekce), "yuz_bulanik": yuz,
            "vatandas_derecesi": vatandas_derecesi}, yon)
        sira, acik = db.kuyruk_sirasi(kayit["kayit_id"], kayit["birimler"][0])
    except ValueError as e:
        _hata(e)
    return {
        "id": kayit["id"], "kayit_id": kayit["kayit_id"], "birlesti": bool(kayit["ana_id"]), "bildirim_sayisi": kayit["toplam"],
        "kategoriler": yon["kategoriler"], "birimler": kayit["birimler"], "aciliyet": kayit["aciliyet"],
        "sira": sira, "acik_kayit": acik, "gerekce": " ".join(gerekce), "kurallar": kayit["notlar"],
        "vatandasa_mesaj": (f"Bildiriminiz alındı. {uyari or 'Açıklama ve fotoğraf tam uyuşmuyor.'} Kontrol için Beyaz Masa "
                            f"(canlı destek) ekibimize iletildi. Takip no: {kayit['kayit_id']}") if supheli else
                           Y.vatandas_mesaji(kayit["aciliyet"], kayit["birimler"], bool(kayit["ana_id"]), kayit["toplam"], kayit["kayit_id"]),
        "kaynak": sonuc["kaynak"], "foto": bool(foto_adi), "yuz": yuz, "gecerlilik": gecerlilik,
    }


@app.get("/api/yakindaki")
def yakindaki(enlem: float, boylam: float, k: dict = Depends(vatandas_gerekli)):
    try:
        enlem, boylam = G.konum_kontrol(enlem, boylam)
    except ValueError as e:
        _hata(e)
    return db.yakindaki_bildirimler(enlem, boylam, k["id"])


@app.post("/api/bildirim/{bid}/destek")
def destekle(bid: int, request: Request, k: dict = Depends(vatandas_gerekli)):
    hiz_siniri(request, limit=30)
    try:
        sayi = db.destek_ver(bid, k["id"])
    except ValueError as e:
        _hata(e)
    return {"destek_sayisi": sayi}


@app.post("/api/bildirim/{bid}/iptal")
def bildirim_iptal(bid: int, request: Request, k: dict = Depends(vatandas_gerekli)):
    """Vatandaş, birim işleme almadan önce (Beklemede) başvurusunu iptal eder; birim kuyruğundan düşer."""
    hiz_siniri(request, limit=20)
    try:
        sonuc = db.vatandas_iptal(bid, k["id"])
    except LookupError:
        raise HTTPException(404, "Bildirim bulunamadı.")
    except ValueError as e:
        _hata(e)
    hedef = sonuc["ana_id"] or bid
    yayinla("iptal", sonuc["birimler"], {"id": hedef, "iptal_edilen": bid, "yeni_ana": sonuc["yeni_ana"]})
    return {"tamam": True, "durum": "İptal Edildi"}


@app.get("/api/bildirimlerim")
def bildirimlerim(k: dict = Depends(vatandas_gerekli)):
    return db.vatandas_bildirimleri(k["id"])


# ============================================================
# Birim
# ============================================================
@app.get("/api/birim/bildirimler")
def birim_bildirimler(k: dict = Depends(birim_gerekli)):
    return {"birim": k["birim"], "kategori": S.BIRIM_ACIKLAMA[k["birim"]],
            "bildirimler": db.birim_bildirimleri(k["birim"])}


@app.get("/api/yonetici/bildirimler")
def yonetici_bildirimler(k: dict = Depends(yonetici_gerekli)):
    return {"birim": "Koordinasyon Merkezi", "kategori": "Tüm birimler", "bildirimler": db.tum_bildirimler()}


class GuncellemeIstegi(BaseModel):
    durum: str = Field(max_length=20)
    aciliyet: int = Field(ge=1, le=5)
    not_: str | None = Field(default=None, max_length=500, alias="not")
    red_gerekcesi: str | None = Field(default=None, max_length=S.RED_GEREKCE_MAX + 20)


@app.patch("/api/birim/bildirim/{bid}")
def birim_guncelle(bid: int, veri: GuncellemeIstegi, k: dict = Depends(birim_gerekli)):
    try:
        db.durum_guncelle(bid, k["birim"], veri.durum, veri.aciliyet, veri.not_ or "", veri.red_gerekcesi)
    except ValueError as e:
        _hata(e)
    # İlgili birimlere, koordinasyona ve bildirimi yapan vatandaş(lar)a canlı iletilir
    yayinla("guncellendi", db.kayit_birimleri(bid), {"id": bid, "durum": veri.durum, "birim": k["birim"]},
            kullanicilar=db.bildirim_sahipleri(bid))
    return {"tamam": True}


# ============================================================
# Canlı akış (Server-Sent Events): yeni bildirim panele anında düşer
# ============================================================
_aboneler: list[tuple[asyncio.Queue, dict]] = []
_dongu: asyncio.AbstractEventLoop | None = None


@app.on_event("startup")
async def _baslangic():
    global _dongu
    _dongu = asyncio.get_running_loop()
    api_anahtari()  # yoksa oluşturur
    if bulut.aktif():  # diğer bilgisayarlardan gelen canlı olaylar bu sunucunun panellerine
        bulut.aktif().olay_dinleyici = _yerel_yayinla


def yayinla(olay: str, birimler: list[str], veri: dict, kullanicilar=()) -> None:
    """Olayı bu sunucuya bağlı panellere ve (Firestore etkinse) diğer bilgisayarlardaki panellere iletir."""
    _yerel_yayinla(olay, birimler, veri, kullanicilar)
    s = bulut.aktif()
    if s is not None:
        try:
            s.olay_gonder(olay, birimler, veri, kullanicilar)
        except Exception as e:  # noqa: BLE001  (canlı bildirim gitmese de kayıt yapılmıştır)
            print(f"[Firestore] canlı olay gönderilemedi: {e}")


def _yerel_yayinla(olay: str, birimler: list[str], veri: dict, kullanicilar=()) -> None:
    """Olayı yalnızca ilgili birimlere, koordinasyona ve (varsa) ilgili vatandaşlara iletir.
    Her iş parçacığından güvenle çağrılabilir. Vatandaş yalnızca kendi bildirimlerinin olaylarını alır."""
    if _dongu is None:
        return
    mesaj = f"event: {olay}\ndata: {json.dumps(veri, ensure_ascii=False)}\n\n"
    hedef_vatandas = set(kullanicilar or ())
    for q, k in list(_aboneler):
        if (k["rol"] == "yonetici" or (k["rol"] == "birim" and k["birim"] in birimler)
                or (k["rol"] == "vatandas" and k["id"] in hedef_vatandas)):
            _dongu.call_soon_threadsafe(lambda q=q: q.full() or q.put_nowait(mesaj))


@app.get("/api/akis")
async def akis(request: Request):
    o = _oturum(request)
    if o is None:
        raise HTTPException(401, "Oturum gerekli.")
    q: asyncio.Queue = asyncio.Queue(maxsize=100)
    kayit = (q, o["kullanici"])
    _aboneler.append(kayit)

    async def uret():
        try:
            yield "event: bagli\ndata: {}\n\n"
            while not await request.is_disconnected():
                try:
                    yield await asyncio.wait_for(q.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": canli\n\n"
        finally:
            if kayit in _aboneler:
                _aboneler.remove(kayit)

    return StreamingResponse(uret(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ============================================================
# API v1: yapay zekâ modülü ve mobil uygulama için (arkadaşımızın veri sözleşmesi)
# Erişim: X-API-Key başlığı. Anahtar ilk çalıştırmada api_anahtari.txt dosyasına yazılır.
# ============================================================
ANAHTAR_DOSYASI = KOK / "api_anahtari.txt"


def api_anahtari() -> str:
    if os.environ.get("SEHIR_NABZI_API_ANAHTARI"):
        return os.environ["SEHIR_NABZI_API_ANAHTARI"]
    if not ANAHTAR_DOSYASI.exists():
        ANAHTAR_DOSYASI.write_text(secrets.token_urlsafe(24), encoding="utf-8")
    return ANAHTAR_DOSYASI.read_text(encoding="utf-8").strip()


def api_anahtari_gerekli(request: Request):
    hiz_siniri(request, limit=120)
    gelen = request.headers.get("X-API-Key", "")
    if not gelen or not secrets.compare_digest(gelen, api_anahtari()):
        raise HTTPException(401, "Geçersiz veya eksik API anahtarı (X-API-Key).")


def _v1_olay(d: dict) -> dict:
    """Uygulama kaydını arkadaşımızın servisindeki 'olay' biçimine çevirir."""
    return {"id": d["id"], "kategori": S.KATEGORI_KOD.get(d["kategori"], "diger"),
            "kategoriler": [S.KATEGORI_KOD.get(x, "diger") for x in d["kategoriler"]],
            "aciliyet": S.ACIL_KOD[d["aciliyet"]], "aciliyet_1_5": d["aciliyet"],
            "birimler": [S.BIRIM_AD_KOD.get(b, b) for b in d["birimler"]], "durum": d["durum"],
            "lat": d["enlem"], "lng": d["boylam"], "ilce": d["ilce"], "gerekce": d.get("gerekce"),
            "notlar": d["notlar"], "bildirim_sayisi": d["bildirim_sayisi"], "destek_sayisi": d["destek_sayisi"],
            "ilk_zaman": d["tarih"], "oncelik": d["oncelik_puani"]}


@app.post("/api/v1/bildirimler", status_code=201, dependencies=[Depends(api_anahtari_gerekli)])
def v1_bildirim(girdi: BildirimGirdi):
    """Yapay zekâ / mobil uygulama bildirimi (AI sonucu ile). AI hata verdiyse ai=null → Beyaz Masa."""
    try:
        if girdi.kaynak_id:
            eski = db.kaynak_id_ile_bul(girdi.kaynak_id)
            if eski:  # aynı bildirim tekrar gönderildi (internet kopması vb.)
                kayit_id = eski["ana_id"] or eski["id"]
                d = next((x for x in db.tum_bildirimler() if x["id"] == kayit_id), None)
                return {"olay_id": kayit_id, "yeni_olay": False, "tekrar_gonderim": True,
                        "aciliyet": S.ACIL_KOD[d["aciliyet"]] if d else None,
                        "birimler": d["birimler"] if d else [], "bildirim_sayisi": d["bildirim_sayisi"] if d else 1,
                        "vatandasa_mesaj": "Bu bildirim daha önce alındı."}
        metin = G.metin_temizle(girdi.metin) if len(girdi.metin.strip()) >= S.METIN_MIN else (girdi.metin.strip()[:S.METIN_MAX] or "(metin yok)")
        enlem, boylam = G.konum_kontrol(girdi.konum.lat, girdi.konum.lng)
        ilce = girdi.konum.ilce if girdi.konum.ilce in S.ILCELER else min(
            S.ILCELER, key=lambda i: (S.ILCELER[i][0] - enlem) ** 2 + ((S.ILCELER[i][1] - boylam) * 0.75) ** 2)
        notlar = []
        if girdi.ai:
            ad = Y.kategori_cevir(girdi.ai.kategori)
            ekler = [x for x in (Y.kategori_cevir(e) for e in girdi.ai.ek_kategoriler) if x]
            kategoriler = ([ad] if ad else []) + [e for e in ekler if e != ad]
            aciliyet = Y.aciliyet_cevir(girdi.ai.aciliyet, 3)
            gerekce = girdi.ai.gerekce
            if girdi.ai.guven is not None and girdi.ai.guven < 0.5:
                notlar.append(f"AI güveni düşük ({girdi.ai.guven:.2f}), kontrol önerilir")
        else:
            kategoriler, aciliyet, gerekce = [], 3, ""
            notlar.append("AI sonucu yok (hata/kota), Beyaz Masa manuel inceleyecek")
        yon = Y.yonlendir_bildirim(kategoriler, aciliyet, metin, enlem, boylam, ilce)
        yon["notlar"] = notlar + yon["notlar"]
        kayit = _kaydet_ve_yayinla({
            "metin": metin, "ilce": ilce, "enlem": enlem, "boylam": boylam,
            "kategori": yon["kategoriler"][0] if yon["kategoriler"] else "Kapsam dışı / diğer",
            "gerekce": gerekce, "kaynak": "api", "kaynak_id": girdi.kaynak_id, "tarih": None}, yon)
    except ValueError as e:
        _hata(e)
    return {"olay_id": kayit["kayit_id"], "yeni_olay": not kayit["ana_id"], "tekrar_gonderim": False,
            "aciliyet": S.ACIL_KOD[kayit["aciliyet"]], "birimler": kayit["birimler"], "bildirim_sayisi": kayit["toplam"],
            "vatandasa_mesaj": Y.vatandas_mesaji(kayit["aciliyet"], kayit["birimler"], bool(kayit["ana_id"]),
                                                 kayit["toplam"], kayit["kayit_id"])}


@app.get("/api/v1/olaylar", dependencies=[Depends(api_anahtari_gerekli)])
def v1_olaylar(birim: str | None = Query(None, description="YOL_BAKIM, ISTAC, ISKI, BEDAS, AYEDAS, BEYAZ_MASA"),
               acik: bool = False, limit: int = Query(500, ge=1, le=2000)):
    if birim and birim not in S.BIRIM_KOD_AD:
        raise HTTPException(404, f"Bilinmeyen birim. Geçerli: {', '.join(S.BIRIM_KOD_AD)}")
    liste = db.birim_bildirimleri(S.BIRIM_KOD_AD[birim]) if birim else db.tum_bildirimler()
    if acik:
        liste = [d for d in liste if d["durum"] in S.ACIK_DURUMLAR]
    return [_v1_olay(d) for d in liste[:limit]]


@app.get("/api/v1/sozluk", dependencies=[Depends(api_anahtari_gerekli)])
def v1_sozluk():
    from app.birimler import ACILIYET_ETIKET
    return {"birimler": S.BIRIM_KOD_AD, "aciliyet": ACILIYET_ETIKET,
            "kategoriler": {v: k for k, v in S.KATEGORI_KOD.items()}}


@app.get("/api/v1/istatistik", dependencies=[Depends(api_anahtari_gerekli)])
def v1_istatistik():
    return db.genel_istatistik()


# ============================================================
# Arayüz
# ============================================================
app.include_router(mobil.router)  # telefon uygulaması: /m (static/mobil, ayrıntı MOBIL_REHBER.md)
app.mount("/static", StaticFiles(directory=KOK / "static"), name="static")


@app.get("/")
def anasayfa():
    return FileResponse(KOK / "static" / "index.html")
