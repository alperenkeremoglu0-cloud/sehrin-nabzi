"""Hackathon veri setlerinden FOTOĞRAFLI test seti oluşturur.

Veri setini kendi bilgisayarına indirdikten sonra çalıştır. Her sınıftan rastgele
N görüntü seçer, test_verisi/fotograflar/ klasörüne kopyalar ve doğruluk testinin
okuyabileceği bir JSON yazar.

Desteklenen yapılar:
  A) Sınıf klasörleri (road-issues-detection-dataset böyle):
       veri/Pothole Issues/001.jpg
       veri/Littering Garbage on Public Places Issues/002.jpg
       (iç içe gruplar da olur: "Road Issues/Pothole Issues/...")
  B) YOLO formatı (Road Damage Dataset, Unified Road Defect):
       veri/images/*.jpg + veri/labels/*.txt + data.yaml (sınıf adları)
       Görüntüdeki en büyük kutunun sınıfı esas alınır.

Kullanım:
  python goruntu_test_seti_olustur.py --klasor ~/indirilenler/road-issues --adet 15
  python goruntu_test_seti_olustur.py --klasor ~/indirilenler/road-damage --yolo --adet 15
  python goruntu_test_seti_olustur.py --hf Programmer-RD-AI/road-issues-detection-dataset --adet 15

Sonra doğruluk testini çalıştır:
  python dogruluk_testi.py --modul ../ai/siniflandirici.py:siniflandir --set test_verisi/goruntu_test_seti.json
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))  # proje kökü (app paketi için)

import argparse
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path

from app.birimler import yonlendir
from app.veri_seti_eslemesi import sinif_bul

KOK = Path(__file__).resolve().parent
FOTO = KOK / "test_verisi" / "fotograflar"
UZANTILAR = {".jpg", ".jpeg", ".png", ".webp"}

# Fotoğraflara gerçekçi konum vermek için İstanbul'dan birkaç nokta (ilçe ile)
KONUMLAR = [
    (41.0298, 28.9479, "Fatih"), (41.0119, 28.9402, "Fatih"), (41.0365, 28.9410, "Fatih"),
    (41.0402, 28.8561, "Bağcılar"), (41.0420, 28.8740, "Esenler"), (40.9903, 29.0291, "Kadıköy"),
    (41.0250, 29.0151, "Üsküdar"), (41.0430, 29.0062, "Beşiktaş"), (40.9930, 28.9080, "Zeytinburnu"),
]


def sinif_klasorlerinden(klasor: Path) -> dict[str, list[Path]]:
    """Görüntünün içinde bulunduğu klasör adını sınıf kabul eder."""
    gruplar: dict[str, list[Path]] = defaultdict(list)
    for f in klasor.rglob("*"):
        if f.suffix.lower() in UZANTILAR:
            gruplar[f.parent.name].append(f)
    return gruplar


def yolo_dan(klasor: Path) -> dict[str, list[Path]]:
    yaml_dosya = next(iter(klasor.rglob("data.yaml")), None)
    if not yaml_dosya:
        raise SystemExit("data.yaml bulunamadı (sınıf adları orada olmalı)")
    adlar = _yaml_sinif_adlari(yaml_dosya.read_text(encoding="utf-8"))
    gruplar: dict[str, list[Path]] = defaultdict(list)
    for etiket in klasor.rglob("labels/*.txt"):
        kutular = [s.split() for s in etiket.read_text().splitlines() if s.strip()]
        if not kutular:
            continue
        en_buyuk = max(kutular, key=lambda k: float(k[3]) * float(k[4]))  # sınıf x y w h
        resim_klasoru = Path(str(etiket.parent).replace("labels", "images"))
        resim = next((resim_klasoru / (etiket.stem + u) for u in UZANTILAR
                      if (resim_klasoru / (etiket.stem + u)).exists()), None)
        if resim:
            gruplar[adlar[int(en_buyuk[0])]].append(resim)
    return gruplar


def _yaml_sinif_adlari(metin: str) -> list[str]:
    """data.yaml içinden 'names' listesini okur (PyYAML gerektirmeden)."""
    try:
        import yaml  # varsa kullan
        names = yaml.safe_load(metin)["names"]
        return list(names.values()) if isinstance(names, dict) else list(names)
    except ImportError:
        satir = next(s for s in metin.splitlines() if s.strip().startswith("names"))
        return [x.strip().strip("'\"") for x in satir.split("[", 1)[1].rsplit("]", 1)[0].split(",")]


def hf_den(ad: str, gecici: Path, adet: int, tohum: int) -> dict[str, list[Path]]:
    """Hugging Face'ten indirir, ama diske sadece her sınıftan seçilen `adet` görüntüyü yazar."""
    from datasets import load_dataset  # pip install datasets
    ds = load_dataset(ad, split="train")
    etiket_adlari = ds.features["label"].names
    sinif_indeksleri: dict[int, list[int]] = defaultdict(list)
    for i, etiket in enumerate(ds["label"]):  # sadece etiket sütunu okunur, görüntüler değil
        sinif_indeksleri[etiket].append(i)
    rnd = random.Random(tohum)
    gruplar: dict[str, list[Path]] = defaultdict(list)
    gecici.mkdir(parents=True, exist_ok=True)
    for etiket, indeksler in sinif_indeksleri.items():
        for i in rnd.sample(indeksler, min(adet, len(indeksler))):
            yol = gecici / f"{i}.jpg"
            ds[i]["image"].convert("RGB").save(yol)
            gruplar[etiket_adlari[etiket]].append(yol)
    return gruplar


def main():
    p = argparse.ArgumentParser(description="Veri setinden fotoğraflı test seti oluştur")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--klasor", help="İndirilen veri setinin klasörü")
    g.add_argument("--hf", help="Hugging Face veri seti adı (pip install datasets gerekir)")
    p.add_argument("--yolo", action="store_true", help="Klasör YOLO formatında")
    p.add_argument("--adet", type=int, default=15, help="Her sınıftan kaç görüntü")
    p.add_argument("--cikti", default=str(KOK / "test_verisi" / "goruntu_test_seti.json"))
    p.add_argument("--tohum", type=int, default=42)
    a = p.parse_args()

    if a.hf:
        gruplar = hf_den(a.hf, KOK / ".hf_gecici", a.adet, a.tohum)
    elif a.yolo:
        gruplar = yolo_dan(Path(a.klasor).expanduser())
    else:
        gruplar = sinif_klasorlerinden(Path(a.klasor).expanduser())

    rnd = random.Random(a.tohum)
    FOTO.mkdir(parents=True, exist_ok=True)
    ornekler, atlanan = [], []
    for sinif, dosyalar in sorted(gruplar.items()):
        e = sinif_bul(sinif)
        if not e:
            atlanan.append(sinif)
            continue
        kategori, aciliyet, aciklama = e
        for j, f in enumerate(rnd.sample(dosyalar, min(a.adet, len(dosyalar))), 1):
            hedef_ad = f"{kategori}__{sinif.replace(' ', '_')[:30]}_{j:02d}{f.suffix.lower()}"
            shutil.copy2(f, FOTO / hedef_ad)
            lat, lng, ilce = rnd.choice(KONUMLAR)
            birimler = yonlendir(kategori, aciliyet, "", None, lat, lng, ilce)["birimler"]
            ornekler.append({
                "id": f"G{len(ornekler) + 1:03d}", "metin": "", "foto": hedef_ad,
                "konum": {"lat": lat, "lng": lng, "ilce": ilce},
                "beklenen": {"kategori": kategori, "aciliyet": aciliyet, "birimler": birimler,
                             "aciliyet_degerlendirilmez": True},
                "zorluk": "orta", "not": aciklama, "kaynak": f"veri seti sınıfı: {sinif}",
            })

    Path(a.cikti).write_text(json.dumps(
        {"aciklama": "Veri setinden otomatik oluşturulan fotoğraflı test seti. Veri setinde aciliyet etiketi "
                     "olmadığı için sadece kategori ve birim doğruluğu ölçülür.",
         "ornekler": ornekler, "tekrar_testi": []}, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"{len(ornekler)} fotoğraf seçildi → {FOTO}")
    for sinif, dosyalar in sorted(gruplar.items()):
        e = sinif_bul(sinif)
        print(f"  {sinif:<45} {len(dosyalar):>5} görüntü → {e[0] if e else 'EŞLENEMEDİ, atlandı'}")
    if atlanan:
        print("\nEşlenemeyen sınıflar app/veri_seti_eslemesi.py dosyasına eklenebilir.")
    print(f"\nTest seti: {a.cikti}")


if __name__ == "__main__":
    main()
