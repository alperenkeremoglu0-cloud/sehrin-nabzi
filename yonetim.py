"""Yönetim komutları (terminalden çalıştırılır, uygulama arayüzünde yoktur).

Birim hesapları güvenlik nedeniyle arayüzden açılamaz; yalnızca buradan oluşturulur.

Kullanım:
  python yonetim.py demo-kur          # 6 birim + koordinasyon + demo vatandaş (sabit şifreler) + örnek bildirimler
  python yonetim.py birim-ekle        # tek bir birim hesabı (şifre gizli sorulur)
  python yonetim.py ornek-veri        # sadece 2 örnek bildirimi ekler
  python yonetim.py csv-yukle dosya.csv   # Drive'dan gelen veriyi içe aktarır
  python yonetim.py sifreleri-sifirla # demo hesaplarının şifrelerini varsayılana döndürür
  python yonetim.py hesaplar          # demo hesaplarını ve varsayılan şifreleri gösterir
"""
import csv
import getpass
import random
import secrets
import string
import sys
from datetime import datetime, timedelta

import ai
import db
import yonlendirme as Y
import guvenlik as G
import sabitler as S

BIRIM_HESAPLARI = {
    "yolbakim": "İBB Yol Bakım",
    "istac": "İSTAÇ",
    "iski": "İSKİ",
    "bedas": "BEDAŞ",
    "ayedas": "AYEDAŞ",
    "beyazmasa": "Beyaz Masa",
}


def _ekle(kategoriler, metin, aciliyet, ilce, enlem, boylam, etiketler=(), tarih=None, kaynak="ornek", gerekce="Örnek demo verisi"):
    """Örnek bildirimi yönlendirme motorundan geçirip kaydeder (birimler, güvenlik kuralları, birleştirme)."""
    yon = Y.yonlendir_bildirim(list(kategoriler), aciliyet, metin, enlem, boylam, ilce)
    return db.bildirim_ekle({"metin": metin, "ilce": ilce, "enlem": enlem, "boylam": boylam,
                             "kategori": yon["kategoriler"][0] if yon["kategoriler"] else "Kapsam dışı / diğer",
                             "kategoriler": yon["kategoriler"], "birimler": yon["birimler"], "aciliyet": yon["aciliyet"],
                             "notlar": yon["notlar"], "etiketler": list(etiketler), "gerekce": gerekce,
                             "kaynak": kaynak, "tarih": tarih})

ORNEKLER = [
    ("Yol ve kaldırım", "Rögar kapağı açık, gece hiç görünmüyor, biri düşecek.", 5),
    ("Yol ve kaldırım", "Ana caddede büyük bir çukur var, araçların lastiği patlıyor, kaza riski yüksek.", 4),
    ("Yol ve kaldırım", "Kaldırım taşları sökülmüş, yaşlılar yürürken zorlanıyor.", 3),
    ("Yol ve kaldırım", "Okul önündeki trafik lambası iki gündür çalışmıyor, çocuklar karşıya geçerken tehlike var.", 4),
    ("Yol ve kaldırım", "Sokak tabelası yamulmuş, okunmuyor.", 2),
    ("Yol ve kaldırım", "Bisiklet yolundaki çizgiler silinmiş.", 1),
    ("Çöp ve temizlik", "Çöp konteyneri üç gündür boşaltılmadı, taşıyor ve çok kötü koku var.", 3),
    ("Çöp ve temizlik", "Boş arsaya moloz dökülmüş, her gün artıyor.", 3),
    ("Çöp ve temizlik", "Parkın çevresi çok kirli, çöp kutusu yok.", 2),
    ("Çöp ve temizlik", "Pazar yerinden sonra sokak temizlenmedi.", 2),
    ("Çöp ve temizlik", "Konteynerin yanında tıbbi atık torbaları var, çocuklar oynuyor.", 4),
    ("Su ve kanalizasyon", "Yağmurdan sonra alt geçidi su bastı, araçlar mahsur kaldı.", 5),
    ("Su ve kanalizasyon", "Ana su borusu patlak, sokağa sürekli su akıyor.", 4),
    ("Su ve kanalizasyon", "Kanalizasyon taşıyor, sokağa lağım suyu akıyor.", 4),
    ("Su ve kanalizasyon", "Mazgal tıkalı, her yağmurda su birikiyor.", 3),
    ("Su ve kanalizasyon", "Sayaç yanında küçük bir su kaçağı var.", 2),
    ("Elektrik ve aydınlatma", "Direkten kopan elektrik kablosu yere sarkmış, kıvılcım çıkıyor.", 5),
    ("Elektrik ve aydınlatma", "Sokak lambaları bir haftadır yanmıyor, akşamları zifiri karanlık.", 3),
    ("Elektrik ve aydınlatma", "Parktaki aydınlatma direği eğilmiş, devrilebilir.", 4),
    ("Elektrik ve aydınlatma", "Lamba gün boyu yanık kalıyor, enerji israfı.", 1),
    ("Elektrik ve aydınlatma", "Otobüs durağının ışığı yanmıyor.", 2),
]


def _rastgele_sifre(n=12) -> str:
    havuz = string.ascii_letters + string.digits
    while True:
        s = "".join(secrets.choice(havuz) for _ in range(n))
        if any(c.isdigit() for c in s) and any(c.isalpha() for c in s):
            return s


def _ilce_yakininda(ilce: str) -> tuple[float, float]:
    enlem, boylam = S.ILCELER[ilce]
    for _ in range(30):   # kıyı ilçelerinde rastgele nokta denize düşebilir: karada olana kadar yeniden dene
        try:
            return G.konum_kontrol(enlem + random.uniform(-0.012, 0.012), boylam + random.uniform(-0.015, 0.015))
        except ValueError:
            continue
    return G.konum_kontrol(enlem, boylam)   # ilçe merkezi her zaman karada


def ornek_veri():
    """Demo için yalnızca iki örnek bildirim (kalabalık yapmasın; metinler db.ORNEK_KALACAK ile aynı):
    - Beşiktaş: patlak boru + çöken asfalt (İSKİ + İBB Yol Bakım, aciliyet 5): iki birime yönlendirmeyi gösterir.
    - Kadıköy: taşan çöp konteynerleri (İSTAÇ): Kadıköy'de "yakındaki bildirim / destekle" özelliğini gösterir."""
    random.seed(42)
    ozel = [
        (["Su ve kanalizasyon", "Yol ve kaldırım"], db.ORNEK_KALACAK[0], 5, (41.0429, 29.0071), ["Trafiği engelliyor", "Acil müdahale gerekli"]),
        (["Çöp ve temizlik"], db.ORNEK_KALACAK[1], 3, (40.9912, 29.0302), []),
    ]
    for kategoriler, metin, aciliyet, (enlem, boylam), etiketler in ozel:
        ilce = min(S.ILCELER, key=lambda i: (S.ILCELER[i][0] - enlem) ** 2 + (S.ILCELER[i][1] - boylam) ** 2)
        _ekle(kategoriler, metin, aciliyet, ilce, enlem, boylam, etiketler,
              tarih=(datetime.now() - timedelta(hours=random.randint(2, 30))).isoformat(timespec="seconds"))
    db.ayar("ornek_azaltildi_v1", datetime.now().isoformat(timespec="seconds"))  # yeni kurulumda temizlik gerekmez
    print(f"{len(ozel)} örnek bildirim eklendi.")


def csv_yukle(dosya: str):
    """Beklenen sütunlar: metin, ilce  (isteğe bağlı: kategori, aciliyet, enlem, boylam, tarih)
    Kategori/aciliyet yoksa yapay zekâ (ai.analiz_et) belirler. Hatalı satırlar atlanır ve raporlanır."""
    tamam, atlanan = 0, []
    with open(dosya, encoding="utf-8-sig", newline="") as f:
        for no, satir in enumerate(csv.DictReader(f), start=2):
            try:
                metin = G.metin_temizle(satir.get("metin", ""))
                ilce = G.ilce_kontrol((satir.get("ilce") or "").strip())
                if satir.get("enlem") and satir.get("boylam"):
                    enlem, boylam = G.konum_kontrol(satir["enlem"], satir["boylam"])
                else:
                    enlem, boylam = _ilce_yakininda(ilce)
                ipucu = Y.kategori_cevir((satir.get("kategori") or "").strip())  # ad, kod ya da veri seti sınıfı
                sonuc = ai.analiz_et(metin, None, ipucu)
                if satir.get("aciliyet"):
                    sonuc["aciliyet"] = Y.aciliyet_cevir(satir["aciliyet"], sonuc["aciliyet"])
                _ekle([sonuc["kategori"]] if sonuc["kategori"] else [], metin, sonuc["aciliyet"], ilce, enlem, boylam,
                      tarih=(satir.get("tarih") or "").strip() or None, kaynak="veri_seti", gerekce=sonuc["gerekce"])
                tamam += 1
            except (ValueError, KeyError) as e:
                atlanan.append(f"satır {no}: {e}")
    print(f"{tamam} kayıt içe aktarıldı, {len(atlanan)} satır atlandı.")
    for a in atlanan[:20]:
        print("  -", a)


def hesaplari_yazdir():
    """Demo hesaplarını ve varsayılan şifrelerini gösterir (tüm bilgisayarlarda aynı)."""
    print(" Demo hesapları (varsayılan şifreler; 'Şifre değiştir' ile değiştirildiyse yenisi geçerlidir):")
    for kadi, rol, birim, ad, sifre in S.DEMO_HESAPLARI:
        etiket = birim or {"yonetici": "Koordinasyon (tüm birimler)", "vatandas": "Demo vatandaş"}[rol]
        print(f"   {etiket:<28} kullanıcı: {kadi:<14} şifre: {sifre}")


def demo_kur():
    """Boş veritabanı: sabit şifreli demo hesapları + örnek bildirimler."""
    db.demo_hesaplarini_hazirla()
    hesaplari_yazdir()
    print()
    ornek_veri()


def sifreleri_sifirla():
    """Demo hesaplarının şifrelerini varsayılana döndürür ve kilitlerini açar (vatandaş hesaplarına dokunmaz)."""
    yazilan = db.demo_hesaplarini_hazirla(sifirla=True)
    print(f" {len(yazilan)} demo hesabının şifresi varsayılana döndü.\n")
    hesaplari_yazdir()


def birim_ekle():
    print("Birimler:")
    for i, b in enumerate(S.BIRIMLER, 1):
        print(f"  {i}. {b}")
    birim = S.BIRIMLER[int(input("Birim numarası: ")) - 1]
    kullanici = G.kullanici_adi_kontrol(input("Kullanıcı adı: "))
    eposta = G.eposta_kontrol(input("E-posta: "))
    ad = G.ad_soyad_kontrol(input("Sorumlu ad soyad: "))
    sifre = G.sifre_kontrol(getpass.getpass("Şifre: "), getpass.getpass("Şifre (tekrar): "))
    db.kullanici_ekle(kullanici, eposta, ad, sifre, rol="birim", birim=birim)
    print(f"{birim} için '{kullanici}' hesabı oluşturuldu.")


if __name__ == "__main__":
    db.tablo_olustur()
    import bulut
    # Firestore etkinse değişiklikler merkeze de yazılır (bu kopya daha önce uygulamayla merkeze bağlandıysa)
    _bulut = bulut.baslat(db, dinle=False, es_zamanli=True, ilk_kez_izin=False)
    if _bulut["aktif"]:
        print(f"(Veritabanı: Firestore, proje {_bulut['proje']})")
    komut = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if komut == "demo-kur":
            demo_kur()
        elif komut == "birim-ekle":
            birim_ekle()
        elif komut == "ornek-veri":
            ornek_veri()
        elif komut == "sifreleri-sifirla":
            sifreleri_sifirla()
        elif komut == "hesaplar":
            hesaplari_yazdir()
        elif komut == "csv-yukle" and len(sys.argv) > 2:
            csv_yukle(sys.argv[2])
        else:
            print(__doc__)
    except ValueError as e:
        print("Hata:", e)
