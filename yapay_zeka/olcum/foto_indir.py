"""road-issues-detection veri setinden (Hugging Face, CC0-1.0) test fotoğrafı indirir.

Her sınıftan birkaç fotoğrafı bizim kategorilere göre klasörlere koyar:
    fotolar/yol/     <- Pothole, Damaged Road, Broken Road Sign
    fotolar/cop/     <- Littering Garbage
    fotolar/diger/   <- Illegal Parking, Vandalism
("Mixed Issues" sınıfı birden fazla sorun içerdiği için atlanır.)

Kalite filtresi: Veri setinde model eğitimi için üretilmiş, döndürülüp köşeleri siyah
kalmış yapay kopyalar var; bunlar gerçek vatandaş fotoğrafına benzemediği için atlanır.
(Çukur ve hasarlı yol sınıflarındaki fotoğrafların tamamı veri setinde zaten siyah-beyaz
olduğu için siyah-beyazlık bir eleme ölçütü değildir.) Filtreyi kapatmak için KALITE_FILTRESI = False.
Her çalıştırmada bu dosyanın daha önce indirdiği fotoğraflar silinip yeniden indirilir.

Gereken: pip install datasets
Çalıştırma: bu klasördeki .bat dosyasına çift tıklayın ya da  python foto_indir.py
"""

import os

from datasets import load_dataset

VERI_SETI = "Programmer-RD-AI/road-issues-detection-dataset"
SINIF_BASINA = 10  # her sınıftan kaç fotoğraf
KALITE_FILTRESI = True

OLCUM = os.path.dirname(os.path.abspath(__file__))  # bu klasör: yapay_zeka/olcum
YZ_KLASORU = os.path.dirname(OLCUM)  # gemini_analiz.py burada: yapay_zeka/
FOTO_KLASORU = os.path.join(OLCUM, "fotolar")


def bizim_klasor(sinif_adi: str) -> str | None:
    """Veri setinin sınıf adını bizim kategori klasörümüze çevirir."""
    ad = sinif_adi.lower()
    if "mixed" in ad:
        return None
    if "pothole" in ad or "damaged road" in ad or "road sign" in ad:
        return "yol"
    if "garbage" in ad or "litter" in ad:
        return "cop"
    if "parking" in ad or "vandalism" in ad:
        return "diger"
    return None


def dondurulmus_mu(resim) -> bool:
    """Döndürülmüş kopyalarda köşeler simsiyah kalır."""
    gri = resim.convert("L")
    w, h = gri.size
    koseler = [gri.getpixel((1, 1)), gri.getpixel((w - 2, 1)),
               gri.getpixel((1, h - 2)), gri.getpixel((w - 2, h - 2))]
    return sum(k < 8 for k in koseler) >= 2


def eski_dosyalari_sil():
    """Bu dosyanın önceki çalıştırmada indirdiği fotoğrafları temizler (elle eklenenlere dokunmaz)."""
    onekler = ("broken_", "damaged_", "pothole_", "littering_", "illegal_", "vandalism_")
    for klasor in ("yol", "cop", "diger"):
        yol = os.path.join(FOTO_KLASORU, klasor)
        if os.path.isdir(yol):
            for ad in os.listdir(yol):
                if ad.startswith(onekler):
                    os.remove(os.path.join(yol, ad))


def main():
    print("Veri setine bağlanılıyor (ilk seferde biraz sürebilir)...")
    # streaming=True: 500 MB'ın tamamını indirmeden, ihtiyaç kadarını okur
    veri = load_dataset(VERI_SETI, split="train", streaming=True)
    veri = veri.shuffle(seed=42, buffer_size=500)  # sınıflar karışık gelsin
    sinif_adlari = veri.features["label"].names
    print("Veri setindeki sınıflar:", sinif_adlari)

    eski_dosyalari_sil()
    sayac = {ad: 0 for ad in sinif_adlari if bizim_klasor(ad)}
    atlanan = 0
    for ornek in veri:
        sinif = sinif_adlari[ornek["label"]]
        klasor = bizim_klasor(sinif)
        if klasor is None or sayac[sinif] >= SINIF_BASINA:
            continue
        if KALITE_FILTRESI and dondurulmus_mu(ornek["image"]):
            atlanan += 1
            continue
        hedef = os.path.join(FOTO_KLASORU, klasor)
        os.makedirs(hedef, exist_ok=True)
        dosya_adi = f"{sinif.split()[0].lower()}_{sayac[sinif] + 1}.jpg"
        ornek["image"].convert("RGB").save(os.path.join(hedef, dosya_adi))
        sayac[sinif] += 1
        print(f"  {klasor}/{dosya_adi}")
        if all(s >= SINIF_BASINA for s in sayac.values()):
            break

    print("\nBitti. İndirilen:", sayac)
    print(f"Kalite filtresiyle atlanan döndürülmüş kopya: {atlanan}")
    print("Su ve elektrik fotoğraflarını elle fotolar/su ve fotolar/elektrik içine koyun.")


if __name__ == "__main__":
    main()
