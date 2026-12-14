"""Mobil (telefon) uygulamasının adresleri: /m (Alperen).

Uygulamanın kendisi static/mobil/ içindedir (ayrıntı: MOBIL_REHBER.md). Burası yalnızca telefonda
"ana ekrana ekle" ile kurulabilmesi için gereken üç adresi sunar:
    /m/                       uygulama sayfası
    /m/manifest.webmanifest   uygulama tanımı (ad, simgeler, renk)
    /m/sw.js                  service worker (çevrimdışı açılış); /m/ altındaki sayfaları yönetebilmesi
                              için kendisi de /m/ altından sunulmalıdır
Sunucuya başka bir şey eklenmez: mobil uygulama, masaüstüyle aynı /api/ uçlarını kullanır.
"""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, RedirectResponse

KLASOR = Path(__file__).parent / "static" / "mobil"
_TAZE = {"Cache-Control": "no-cache"}  # tarayıcı her açılışta güncel sürümü kontrol eder

router = APIRouter()


@router.get("/m", include_in_schema=False)
def mobil_yonlendir():
    return RedirectResponse("/m/", status_code=307)


@router.get("/m/", include_in_schema=False)
def mobil_sayfa():
    return FileResponse(KLASOR / "index.html", media_type="text/html; charset=utf-8", headers=_TAZE)


@router.get("/m/manifest.webmanifest", include_in_schema=False)
def mobil_manifest():
    return FileResponse(KLASOR / "manifest.webmanifest", media_type="application/manifest+json", headers=_TAZE)


@router.get("/m/sw.js", include_in_schema=False)
def mobil_service_worker():
    return FileResponse(KLASOR / "sw.js", media_type="text/javascript; charset=utf-8",
                        headers={**_TAZE, "Service-Worker-Allowed": "/m/"})


# Android uygulaması (APK) bu siteye ait olduğunu kanıtlar; uygulamada adres çubuğu görünmez.
@router.get("/.well-known/assetlinks.json", include_in_schema=False)
def android_dogrulama():
    return FileResponse(KLASOR / "assetlinks.json", media_type="application/json")
