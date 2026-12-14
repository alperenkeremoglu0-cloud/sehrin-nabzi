"""Güvenlik: şifre saklama ve kullanıcı girdilerinin doğrulanması.

Kural: Kullanıcıdan gelen hiçbir veriye güvenilmez. Her girdi burada kontrol edilir,
geçersizse anlaşılır bir hata mesajıyla ValueError fırlatılır.
"""
import hashlib
import hmac
import io
import json
import re
import secrets
import unicodedata
import uuid
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

_MODEL = Path(__file__).parent / "modeller" / "haarcascade_frontalface_default.xml"  # OpenCV (Intel lisansı, dosya başlığında)
try:  # İsteğe bağlı: yüz bulanıklaştırma için OpenCV (kurulu değilse atlanır)
    import cv2
    import numpy as np
    cv2.setLogLevel(0) if hasattr(cv2, "setLogLevel") else None
    _YUZ = cv2.CascadeClassifier(str(_MODEL)) if _MODEL.is_file() else None
    if _YUZ is None or _YUZ.empty():
        _YUZ = None
except Exception:  # noqa: BLE001
    _YUZ = None

import sabitler as S

YUKLEME_KLASORU = Path(__file__).parent / "uploads"

# ---------- Şifre ----------
_ITERASYON = 310_000  # PBKDF2-SHA256 (OWASP önerisi)


def sifre_hashle(sifre: str) -> str:
    """Şifreyi tuzlu PBKDF2 ile hashler. Düz şifre asla saklanmaz."""
    tuz = secrets.token_bytes(16)
    ozet = hashlib.pbkdf2_hmac("sha256", sifre.encode("utf-8"), tuz, _ITERASYON)
    return f"pbkdf2_sha256${_ITERASYON}${tuz.hex()}${ozet.hex()}"


def sifre_dogrula(sifre: str, kayitli: str) -> bool:
    try:
        _, iterasyon, tuz_hex, ozet_hex = kayitli.split("$")
        ozet = hashlib.pbkdf2_hmac("sha256", sifre.encode("utf-8"), bytes.fromhex(tuz_hex), int(iterasyon))
        return hmac.compare_digest(ozet.hex(), ozet_hex)  # zamanlama saldırısına karşı
    except (ValueError, AttributeError):
        return False


# Kullanıcı yoksa da aynı sürede cevap vermek için sahte hash (kullanıcı adı tahminini zorlaştırır)
SAHTE_HASH = sifre_hashle(secrets.token_hex(16))


# ---------- Hesap bilgileri ----------
_KULLANICI_ADI = re.compile(r"^[a-z0-9_.]{3,30}$")
_EPOSTA = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_AD = re.compile(r"^[A-Za-zÇĞİÖŞÜçğıöşü' -]{2,60}$")


_TR_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def kullanici_adi_kontrol(deger: str) -> str:
    """Türkçe karakterleri ve büyük harfleri otomatik düzeltir: 'BarışEREN' -> 'bariseren'."""
    deger = (deger or "").strip().translate(_TR_ASCII).lower()
    if not _KULLANICI_ADI.match(deger):
        raise ValueError("Kullanıcı adı 3-30 karakter olmalı; yalnızca küçük harf, rakam, nokta ve alt çizgi içerebilir.")
    return deger


def eposta_kontrol(deger: str) -> str:
    deger = (deger or "").strip().lower()
    if len(deger) > 254 or not _EPOSTA.match(deger):
        raise ValueError("Geçerli bir e-posta adresi girin.")
    return deger


def ad_soyad_kontrol(deger: str) -> str:
    deger = " ".join((deger or "").split())
    if not _AD.match(deger):
        raise ValueError("Ad soyad 2-60 karakter olmalı ve yalnızca harf içermeli.")
    return deger


def sifre_kontrol(sifre: str, tekrar: str) -> str:
    if sifre != tekrar:
        raise ValueError("Şifreler eşleşmiyor.")
    if len(sifre) < 8 or len(sifre) > 128:
        raise ValueError("Şifre 8-128 karakter olmalı.")
    if not (re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]", sifre) and re.search(r"\d", sifre)):
        raise ValueError("Şifre en az bir harf ve bir rakam içermeli.")
    return sifre


# ---------- Bildirim metni ----------
def metin_temizle(metin: str) -> str:
    """Kontrol karakterlerini atar, boşlukları sadeleştirir, uzunluğu kontrol eder."""
    metin = unicodedata.normalize("NFC", metin or "")
    metin = "".join(c for c in metin if c in "\n\t" or unicodedata.category(c)[0] != "C")
    metin = re.sub(r"[ \t]+", " ", metin).strip()
    if len(metin) < S.METIN_MIN:
        raise ValueError(f"Lütfen sorunu en az {S.METIN_MIN} karakterle açıklayın.")
    if len(metin) > S.METIN_MAX:
        raise ValueError(f"Açıklama en fazla {S.METIN_MAX} karakter olabilir.")
    return metin


def not_temizle(metin: str, en_fazla: int = 500) -> str | None:
    """Birim notu gibi isteğe bağlı kısa metinler için."""
    metin = unicodedata.normalize("NFC", metin or "")
    metin = "".join(c for c in metin if c in "\n" or unicodedata.category(c)[0] != "C").strip()
    if len(metin) > en_fazla:
        raise ValueError(f"Not en fazla {en_fazla} karakter olabilir.")
    return metin or None


# ---------- Konum ----------
def konum_kontrol(enlem, boylam) -> tuple[float, float]:
    """Konumun sayı olduğunu ve İstanbul sınırları içinde kaldığını doğrular."""
    try:
        enlem, boylam = float(enlem), float(boylam)
    except (TypeError, ValueError):
        raise ValueError("Konum bilgisi geçersiz.")
    s = S.ISTANBUL_SINIR
    if not (s["enlem_min"] <= enlem <= s["enlem_max"] and s["boylam_min"] <= boylam <= s["boylam_max"]):
        raise ValueError("Seçilen konum İstanbul sınırları dışında. Lütfen İstanbul içinden bir nokta seçin.")
    if not karada_mi(enlem, boylam):
        raise ValueError(S.DENIZ_MESAJ)
    return round(enlem, 6), round(boylam, 6)


# ---------- Kara / deniz kontrolü (denizin üstüne konum seçilemez)
# Veri: static/veri/istanbul-kara.json — OpenStreetMap ilçe sınırlarının birleşimi (ODbL), kıyıda ~40 m tolerans.
# Aynı dosyayı tarayıcı da kullanır; sunucu ayrıca kontrol eder (arayüz atlatılsa bile denizdeki nokta kaydedilmez).
_KARA_DOSYA = Path(__file__).resolve().parent / "static" / "veri" / "istanbul-kara.json"
_kara_poligonlar: list | None = None


def _kara_yukle() -> list:
    global _kara_poligonlar
    if _kara_poligonlar is None:
        try:
            veri = json.loads(_KARA_DOSYA.read_text(encoding="utf-8"))
            liste = []
            for duz in veri["poligonlar"]:
                xs, ys = duz[0::2], duz[1::2]
                liste.append((min(xs), min(ys), max(xs), max(ys), xs, ys))
            _kara_poligonlar = liste
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"[UYARI] Kara/deniz verisi okunamadı, yalnızca İstanbul kutu sınırı kontrol edilecek: {e}")
            _kara_poligonlar = []
    return _kara_poligonlar


def karada_mi(enlem: float, boylam: float) -> bool:
    """Nokta İstanbul'un kara alanında mı? (deniz → False). Veri yoksa True (kontrol devre dışı)."""
    poligonlar = _kara_yukle()
    if not poligonlar:
        return True
    x, y = float(boylam), float(enlem)
    for minx, miny, maxx, maxy, xs, ys in poligonlar:
        if not (minx <= x <= maxx and miny <= y <= maxy):
            continue
        icinde, j = False, len(xs) - 1
        for i in range(len(xs)):                       # ışın atma (ray casting) yöntemi
            if (ys[i] > y) != (ys[j] > y) and x < (xs[j] - xs[i]) * (y - ys[i]) / (ys[j] - ys[i]) + xs[i]:
                icinde = not icinde
            j = i
        if icinde:
            return True
    return False


def ilce_kontrol(ilce: str) -> str:
    if ilce not in S.ILCELER:
        raise ValueError("Geçerli bir İstanbul ilçesi seçin.")
    return ilce


# ---------- Fotoğraf ----------
def yuzleri_bulaniklastir(resim: Image.Image) -> int:
    """KVKK: fotoğraftaki yüzleri tespit edip bulanıklaştırır. Bulanıklaştırılan yüz sayısını döndürür.
    OpenCV kurulu değilse hiçbir şey yapmaz ve 0 döndürür."""
    if _YUZ is None:
        return 0
    gri = cv2.cvtColor(np.asarray(resim), cv2.COLOR_RGB2GRAY)
    kenar = min(resim.size)
    yuzler = _YUZ.detectMultiScale(gri, scaleFactor=1.1, minNeighbors=6, minSize=(max(24, kenar // 30),) * 2)
    for (x, y, w, h) in yuzler:
        x, y, w, h = int(x), int(y), int(w), int(h)  # numpy -> Python int
        pay_w, pay_h = int(w * 0.15), int(h * 0.2)
        kutu = (max(0, x - pay_w), max(0, y - pay_h), min(resim.width, x + w + pay_w), min(resim.height, y + h + pay_h))
        bolge = resim.crop(kutu)
        r = int(max(12, (kutu[2] - kutu[0]) // 6))
        resim.paste(bolge.filter(ImageFilter.GaussianBlur(r)), kutu[:2])
    return len(yuzler)


def foto_kaydet(dosya_bayt: bytes) -> dict:
    """Yüklenen dosyanın gerçekten resim olduğunu doğrular, temizleyip kaydeder.

    - Uzantıya değil dosyanın içeriğine bakılır (Pillow ile açılır ve doğrulanır).
    - Resim JPEG olarak yeniden kodlanır: EXIF (GPS dahil kişisel veriler) ve
      gizlenmiş zararlı içerik bu sırada atılır.
    - KVKK: yüzler otomatik bulanıklaştırılır (OpenCV kuruluysa).
    - Dosya adı rastgele üretilir; kullanıcının verdiği ad hiç kullanılmaz.
    Döndürür: {"ad": dosya adı, "yuz": bulanıklaştırılan yüz sayısı}
    """
    if not dosya_bayt:
        raise ValueError("Fotoğraf boş.")
    if len(dosya_bayt) > S.FOTO_MAX_BAYT:
        raise ValueError("Fotoğraf en fazla 5 MB olabilir.")
    Image.MAX_IMAGE_PIXELS = 40_000_000  # "decompression bomb" koruması
    try:
        with Image.open(io.BytesIO(dosya_bayt)) as kontrol:
            if kontrol.format not in S.FOTO_IZINLI_FORMATLAR:
                raise ValueError("Yalnızca JPG, PNG veya WEBP yükleyebilirsiniz.")
            kontrol.verify()
        with Image.open(io.BytesIO(dosya_bayt)) as resim:
            resim = ImageOps.exif_transpose(resim).convert("RGB")
            resim.thumbnail((S.FOTO_MAX_KENAR, S.FOTO_MAX_KENAR))
            try:
                yuz = yuzleri_bulaniklastir(resim)
            except Exception:  # noqa: BLE001  (bulanıklaştırma hatası yüklemeyi engellemesin)
                yuz = 0
            YUKLEME_KLASORU.mkdir(exist_ok=True)
            ad = f"{uuid.uuid4().hex}.jpg"
            resim.save(YUKLEME_KLASORU / ad, "JPEG", quality=88)
    except ValueError:
        raise
    except Exception:
        raise ValueError("Dosya okunamadı. Geçerli bir fotoğraf yükleyin.")
    return {"ad": ad, "yuz": yuz}


def yuz_bulaniklastirma_aktif() -> bool:
    return _YUZ is not None


def foto_yolu(ad: str | None) -> Path | None:
    """Veritabanındaki dosya adını güvenli bir yola çevirir (klasör dışına çıkmayı engeller)."""
    if not ad or not re.fullmatch(r"[0-9a-f]{32}\.jpg", ad):
        return None
    yol = YUKLEME_KLASORU / ad
    return yol if yol.is_file() else None
