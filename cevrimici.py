"""Uygulamayı internete açar: Cloudflare'in ücretsiz "Quick Tunnel" hizmeti (hesap gerekmez).

  python calistir.py --online   (ya da ONLINE_BASLAT.bat)

Sunucu bu bilgisayarda çalışır; Cloudflare herkese açık bir https://....trycloudflare.com adresi verir.
O adresi açan herkes (farklı ağlarda, telefonda, jüride) AYNI uygulamaya ve AYNI veritabanına girer:
arkadaşınızın yaptığı bildirim birim hesabınızın paneline düşer.

cloudflared programı ilk seferde Cloudflare'in resmi GitHub sayfasından indirilir (araclar/ klasörüne).
Sınırlar (Cloudflare): bağlantı adresi her açılışta değişir, çalışma süresi garantisi yoktur, aynı anda
en fazla 200 istek, canlı akış (SSE) desteklenmez; bu yüzden link üzerinden girenlerde paneller birkaç
saniyede bir kendini yeniler. Bilgisayar uyku moduna geçerse veya pencere kapanırsa link çalışmaz.
"""
import atexit
import os
import platform
import re
import subprocess
import threading
import urllib.request
from pathlib import Path

KOK = Path(__file__).parent
ARACLAR = KOK / "araclar"
RESMI_ADRES = "https://github.com/cloudflare/cloudflared/releases/latest/download/"
LINK_DESENI = re.compile(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")

adres: str | None = None  # açıldıktan sonra genel adres (server.py okur)
istendi = False            # uygulama internet moduyla mı başlatıldı (link hazırlanıyor olabilir)


def _dosya_adi() -> str:
    sistem, makine = platform.system().lower(), platform.machine().lower()
    if sistem == "windows":
        return "cloudflared-windows-386.exe" if makine in ("x86", "i386", "i686") else "cloudflared-windows-amd64.exe"
    if sistem == "linux":
        return {"aarch64": "cloudflared-linux-arm64", "arm64": "cloudflared-linux-arm64"}.get(makine, "cloudflared-linux-amd64")
    raise RuntimeError("Bu işletim sistemi için otomatik kurulum yok: https://github.com/cloudflare/cloudflared/releases")


def program_yolu() -> Path:
    return ARACLAR / ("cloudflared.exe" if platform.system().lower() == "windows" else "cloudflared")


def indir() -> Path:
    """cloudflared'ı Cloudflare'in resmi GitHub yayınından indirir (yalnızca ilk seferde)."""
    hedef = program_yolu()
    if hedef.is_file() and hedef.stat().st_size > 1_000_000:
        return hedef
    ARACLAR.mkdir(exist_ok=True)
    gecici = hedef.with_suffix(".indiriliyor")
    print(" cloudflared indiriliyor (yalnızca ilk sefer, ~20-40 MB, Cloudflare resmi GitHub)...")
    with urllib.request.urlopen(RESMI_ADRES + _dosya_adi(), timeout=60) as yanit, open(gecici, "wb") as f:
        while True:
            parca = yanit.read(1 << 16)
            if not parca:
                break
            f.write(parca)
    os.replace(gecici, hedef)
    if platform.system().lower() != "windows":
        hedef.chmod(0o755)
    return hedef


def ac(port: int, bekle: float = 60.0, program: Path | None = None) -> str:
    """Tüneli başlatır, genel adresi döndürür. Program arka planda çalışmaya devam eder."""
    global adres
    program = program or indir()
    surec = subprocess.Popen(
        [str(program), "tunnel", "--no-autoupdate", "--protocol", "http2", "--url", f"http://127.0.0.1:{port}"],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    atexit.register(surec.terminate)
    bulundu = threading.Event()
    son_satirlar: list[str] = []

    def oku():
        # Çıktı sürekli okunmalı: okunmazsa boru dolar ve cloudflared takılır
        global adres
        for satir in surec.stderr:
            son_satirlar.append(satir.strip())
            del son_satirlar[:-8]
            if not bulundu.is_set():
                m = LINK_DESENI.search(satir)
                if m:
                    adres = m.group(0)
                    bulundu.set()
    threading.Thread(target=oku, name="cloudflared-cikti", daemon=True).start()
    if not bulundu.wait(bekle) or adres is None:
        surec.terminate()
        ayrinti = " | ".join(s for s in son_satirlar if s)[-300:]
        raise RuntimeError(f"Cloudflare bağlantısı kurulamadı. {ayrinti}")
    return adres


def panoya_kopyala(metin: str) -> bool:
    """Windows'ta linki panoya kopyalar (WhatsApp'a yapıştırmak için)."""
    if platform.system().lower() != "windows":
        return False
    try:
        subprocess.run("clip", input=metin.encode("ascii", "ignore"), check=True, shell=True, timeout=5)
        return True
    except Exception:  # noqa: BLE001
        return False
