"""Şehrin Nabzı'nı başlatır.

  python calistir.py        -> yalnızca bu bilgisayar (127.0.0.1)
  python calistir.py --bulut-sunucu -> KALICI BULUT SUNUCUSU (Render vb.): 0.0.0.0 ve $PORT'ta dinler, tarayıcı açmaz,
                               kendini uyanık tutar; veriler Firestore'da kalıcıdır. Bkz. CANLIYA_ALMA.md
  python calistir.py --online -> İNTERNETTEN ERİŞİM: Cloudflare'in ücretsiz tüneliyle herkese açık https linki
                               (farklı ağlardaki arkadaşlar, telefonlar, jüri aynı uygulamaya girer). Bkz. cevrimici.py
  python calistir.py --ag   -> ORTAK SUNUCU: aynı Wi-Fi / hotspot'taki diğer bilgisayar ve telefonlar da bağlanır.
                               Herkes aynı veritabanını kullanır: bir bilgisayardan yapılan bildirim diğerindeki
                               birim paneline anında düşer, birimin güncellemesi vatandaş ekranına canlı yansır.

Demo hesaplarının kullanıcı adı ve şifreleri her bilgisayarda aynıdır (sabitler.DEMO_HESAPLARI).
"""
import os
import socket
import sys
import threading
import webbrowser

import uvicorn

import bulut
import cevrimici
import db
import yonetim

BULUT_SUNUCU = "--bulut-sunucu" in sys.argv or os.environ.get("RENDER", "").lower() == "true"
PORT = int(os.environ.get("PORT", "10000")) if BULUT_SUNUCU else 8000
AG_MODU = "--ag" in sys.argv
ONLINE_MODU = "--online" in sys.argv and not BULUT_SUNUCU
ADRES = "0.0.0.0" if (AG_MODU or BULUT_SUNUCU) else "127.0.0.1"


def uyanik_tut(adres: str):
    """Render ücretsiz servisi 15 dk istek gelmezse uyur; 10 dakikada bir kendi adresine istek gönderir."""
    import time
    import urllib.request
    while True:
        time.sleep(600)
        try:
            urllib.request.urlopen(adres.rstrip("/") + "/api/saglik", timeout=30).read()
        except Exception as e:  # noqa: BLE001
            print(f"[uyanık tutma] istek başarısız: {e}", flush=True)


def bulut_sunucusu():
    """Kalıcı bulut sunucusu (Render): Firestore zorunlu değil ama olmazsa veriler her yeniden başlatmada silinir."""
    db.tablo_olustur()
    durum = bulut.baslat(db)
    if durum["aktif"]:
        print(f"VERİTABANI: Firestore (proje: {durum['proje']}) — {durum['aciklama']}", flush=True)
    else:
        print("UYARI: Firestore etkin değil -> veriler sunucu her yeniden başladığında SİLİNİR. "
              f"FIREBASE_ANAHTARI_JSON değişkenini ekleyin. ({durum['neden']})", flush=True)
    if db.kullanici_sayisi() == 0:
        yonetim.demo_kur()
    else:
        db.demo_hesaplarini_hazirla()
    silinen = db.ornek_bildirimleri_azalt()   # bir kez: örnek bildirimlerden yalnızca 2'si kalır
    if silinen:
        print(f"{silinen} örnek bildirim kaldırıldı (2 örnek kaldı; vatandaş bildirimlerine dokunulmadı).", flush=True)
    import server
    server.api_anahtari()
    genel = os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("GENEL_ADRES")
    if genel:
        cevrimici.adres = genel  # panel başlığında paylaşım linki olarak görünür
        threading.Thread(target=uyanik_tut, args=(genel,), daemon=True).start()
        print(f"Genel adres: {genel}  (10 dakikada bir uyanık tutma isteği gönderilir)", flush=True)
    # proxy_headers: Render'ın önündeki vekil sunucunun bildirdiği gerçek istemci adresi ve https kullanılır
    uvicorn.run("server:app", host=ADRES, port=PORT, log_level="warning", proxy_headers=True, forwarded_allow_ips="*")


def port_bos_mu() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", PORT)) != 0


def yerel_ipler() -> list[str]:
    """Bu bilgisayarın yerel ağdaki adresleri (diğer cihazların bağlanacağı adres)."""
    ipler = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # paket gönderilmez; yalnızca çıkış arayüzünü öğrenir
            ipler.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip not in ipler:
                ipler.append(ip)
    except OSError:
        pass
    return [ip for ip in ipler if not ip.startswith("127.")]


if __name__ == "__main__":
    if BULUT_SUNUCU:
        bulut_sunucusu()
        sys.exit(0)
    if not port_bos_mu():
        print("=" * 64)
        print(" UYARI: Şehrin Nabzı zaten başka bir pencerede çalışıyor (port 8000 dolu).")
        print(" Açık olan diğer siyah pencereleri kapatın ve bu dosyayı tekrar çalıştırın.")
        print("=" * 64)
        sys.exit(1)
    db.tablo_olustur()
    print("=" * 64)
    if bulut.anahtar_var_mi():
        print(" Firestore'a bağlanılıyor...")
    bulut_durumu = bulut.baslat(db)
    if bulut_durumu["aktif"]:
        print(f" VERİTABANI: Firestore (proje: {bulut_durumu['proje']}) — tüm bilgisayarlar aynı verileri görür.")
        print(f"            {bulut_durumu['aciklama']}.")
        if not bulut_durumu.get("ilk_yukleme_tamam"):
            print("            (Merkezden indirme sürüyor; internet yavaşsa birkaç saniye içinde tamamlanır.)")
    else:
        print(f" VERİTABANI: yerel (bu bilgisayar) — {bulut_durumu['neden']}.")
        print("            Firestore için: FIRESTORE_KURULUM.md")
    print("-" * 64)
    bos = db.kullanici_sayisi() == 0
    if bos:
        print(" İlk kurulum yapılıyor")
        yonetim.demo_kur()
    else:
        yazilan = db.demo_hesaplarini_hazirla()  # eski veritabanı: bir kez sabit şifrelere geçer
        if yazilan:
            print(f" {len(yazilan)} demo hesabı sabit (her bilgisayarda aynı) şifrelere geçirildi.")
        yonetim.hesaplari_yazdir()
        silinen = db.ornek_bildirimleri_azalt()   # bir kez: örnek bildirimlerden yalnızca 2'si kalır
        if silinen:
            print(f" {silinen} örnek bildirim kaldırıldı (2 örnek kaldı; vatandaş bildirimlerine dokunulmadı).")
    print("=" * 64)
    import server  # noqa: F401  (API anahtarını hazırlamak için)
    server.api_anahtari()
    print(f"\n Şehrin Nabzı çalışıyor:  http://127.0.0.1:{PORT}")
    if AG_MODU:
        ipler = yerel_ipler()
        print("\n ORTAK SUNUCU MODU: diğer bilgisayar ve telefonlar tarayıcıya şunu yazsın:")
        for ip in ipler or ["(adres bulunamadı: ipconfig ile IPv4 adresine bakın)"]:
            print(f"     http://{ip}:{PORT}")
        print(" - Hepsi aynı Wi-Fi'da (ya da aynı telefon hotspot'unda) olmalı.")
        print(" - Windows 'erişime izin ver' sorarsa 'Özel ağlar'ı işaretleyip İzin ver'e basın.")
        print(" - Etkinlik Wi-Fi'ı cihazların birbirini görmesini engelliyorsa telefon hotspot'u kullanın.")
    print(" Yapay zekâ / mobil API anahtarı: api_anahtari.txt  (X-API-Key başlığıyla, uç nokta /api/v1/bildirimler)")
    print(" Beklenmeyen hatalar hata_kaydi.txt dosyasına yazılır.")
    print(" Durdurmak için bu pencerede Ctrl + C tuşlarına basın.\n")
    if ONLINE_MODU:
        cevrimici.istendi = True

        def online_ac():
            print(" İnternet linki hazırlanıyor (Cloudflare)...", flush=True)
            try:
                link = cevrimici.ac(PORT)
            except Exception as e:  # noqa: BLE001
                print("\n" + "!" * 64)
                print(" İnternet linki açılamadı; uygulama bu bilgisayarda çalışmaya devam ediyor.")
                print(f" Neden: {str(e)[:300]}")
                print(" İnternet bağlantısını kontrol edip ONLINE_BASLAT.bat'ı yeniden çalıştırın.")
                print("!" * 64 + "\n", flush=True)
                return
            kopyalandi = cevrimici.panoya_kopyala(link)
            print("\n" + "=" * 64)
            print(" UYGULAMA İNTERNETTE AÇIK. Herkes bu linkten girsin:")
            print(f"\n     {link}\n")
            if kopyalandi:
                print(" (Link panoya kopyalandı: WhatsApp'a Ctrl+V ile yapıştırabilirsiniz.)")
            print(" - Link her açılışta değişir. Bu pencere açık ve bilgisayar uyanık kaldıkça çalışır.")
            print(" - Linki herkese açık yerlerde paylaşmayın; demo hesap şifrelerini 'Şifre' düğmesiyle değiştirin.")
            print("=" * 64 + "\n", flush=True)
        threading.Thread(target=online_ac, daemon=True).start()
    threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    uvicorn.run("server:app", host=ADRES, port=PORT, log_level="warning")
