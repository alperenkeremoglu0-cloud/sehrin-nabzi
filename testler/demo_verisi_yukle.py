"""Haritayı demo için örnek olaylarla doldurur (ŞehirNabzı API v1 üzerinden).

Çalışan sunucuya test setindeki bildirimleri, beklenen AI sonucuyla gönderir.
API anahtarı proje kökündeki api_anahtari.txt dosyasından otomatik okunur.
  python testler/demo_verisi_yukle.py                      # http://127.0.0.1:8000
  python testler/demo_verisi_yukle.py --canli X01          # sunumda tek bir bildirimi canlı gönder
"""

import argparse
import json
import random
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

SET = Path(__file__).resolve().parent / "test_verisi" / "ornek_bildirimler.json"
# Sunumda canlı gönderilecekler başta haritada olmasın
CANLI_ICIN_AYRILAN = {"X01", "Y04"}


ANAHTAR_DOSYASI = Path(__file__).resolve().parent.parent / "api_anahtari.txt"


def gonder(sunucu: str, veri: dict) -> dict:
    anahtar = ANAHTAR_DOSYASI.read_text(encoding="utf-8").strip() if ANAHTAR_DOSYASI.exists() else ""
    istek = urllib.request.Request(sunucu + "/api/v1/bildirimler", data=json.dumps(veri).encode(),
                                   headers={"Content-Type": "application/json", "X-API-Key": anahtar}, method="POST")
    with urllib.request.urlopen(istek, timeout=10) as r:
        return json.loads(r.read())


def bildirim(o: dict, zaman: datetime | None = None) -> dict:
    b = o["beklenen"]
    return {"metin": o["metin"], "konum": o["konum"],
            "zaman": zaman.isoformat() if zaman else None,
            "ai": {"kategori": b["kategori"], "aciliyet": b["aciliyet"],
                   "gerekce": "demo verisi", "guven": 0.9}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sunucu", default="http://127.0.0.1:8000")
    p.add_argument("--canli", help="Tek bir örneği şimdi gönder (ör. X01)")
    a = p.parse_args()
    veri = json.loads(SET.read_text(encoding="utf-8"))
    ornekler = {o["id"]: o for o in veri["ornekler"]}

    if a.canli:
        r = gonder(a.sunucu, bildirim(ornekler[a.canli]))
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return

    simdi = datetime.now(timezone.utc)
    rnd = random.Random(42)
    n = 0
    for i, o in ornekler.items():
        if i in CANLI_ICIN_AYRILAN or o["beklenen"]["kategori"] == "diger":
            continue
        gonder(a.sunucu, bildirim(o, simdi - timedelta(minutes=rnd.randint(5, 600))))
        n += 1
    for t in veri["tekrar_testi"]:
        gonder(a.sunucu, {**t, "zaman": (simdi - timedelta(minutes=rnd.randint(5, 120))).isoformat()})
        n += 1
    print(f"{n} bildirim gönderildi. Uygulama: {a.sunucu}  (koordinasyon hesabıyla tüm birimleri görün)")
    print(f"Sunumda canlı göndermek için: python testler/demo_verisi_yukle.py --canli X01")


if __name__ == "__main__":
    main()
