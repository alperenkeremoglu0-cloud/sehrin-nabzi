"""Uygulama genelinde kullanılan sabitler: kategoriler, birimler, ilçeler, renkler."""

# Kategoriler ve birimler arkadaşımızın yönlendirme motoruyla (app/birimler.py) ortaktır.
# Kategori kodu <-> ekranda görünen ad
KATEGORI_KOD = {
    "Yol ve kaldırım": "yol_kaldirim",
    "Çöp ve temizlik": "cop_temizlik",
    "Su ve kanalizasyon": "su_kanalizasyon",
    "Elektrik ve aydınlatma": "elektrik_aydinlatma",
    "Kapsam dışı / diğer": "diger",
}
KOD_KATEGORI = {v: k for k, v in KATEGORI_KOD.items()}
KATEGORILER = list(KATEGORI_KOD)[:4]          # vatandaşın seçebildiği 4 ana kategori
TUM_KATEGORILER = list(KATEGORI_KOD)          # + kapsam dışı (yalnızca sistem / API atar)

# Birim kodu (yönlendirme motoru) -> ekranda görünen ad
BIRIM_KOD_AD = {
    "YOL_BAKIM": "İBB Yol Bakım",
    "ISTAC": "İSTAÇ",
    "ISKI": "İSKİ",
    "BEDAS": "BEDAŞ",
    "AYEDAS": "AYEDAŞ",
    "BEYAZ_MASA": "Beyaz Masa",
}
BIRIM_AD_KOD = {v: k for k, v in BIRIM_KOD_AD.items()}
BIRIMLER = list(BIRIM_KOD_AD.values())
BIRIM_ACIKLAMA = {
    "İBB Yol Bakım": "Yol ve kaldırım",
    "İSTAÇ": "Çöp ve temizlik",
    "İSKİ": "Su ve kanalizasyon",
    "BEDAŞ": "Elektrik ve aydınlatma · Avrupa Yakası",
    "AYEDAŞ": "Elektrik ve aydınlatma · Anadolu Yakası",
    "Beyaz Masa": "Kapsam dışı ve manuel inceleme",
}
# Önizleme için kategori -> birim (elektrikte yaka konuma göre belirlenir)
KATEGORI_BIRIM = {
    "Yol ve kaldırım": "İBB Yol Bakım",
    "Çöp ve temizlik": "İSTAÇ",
    "Su ve kanalizasyon": "İSKİ",
    "Elektrik ve aydınlatma": "BEDAŞ / AYEDAŞ",
    "Kapsam dışı / diğer": "Beyaz Masa",
}
ANADOLU_ILCELERI = ["Adalar", "Ataşehir", "Beykoz", "Çekmeköy", "Kadıköy", "Kartal", "Maltepe", "Pendik",
                    "Sancaktepe", "Sultanbeyli", "Şile", "Tuzla", "Ümraniye", "Üsküdar"]

# Aciliyet: uygulamada 1-5 sayı, yönlendirme motorunda kritik/yuksek/orta/dusuk
ACIL_KOD = {5: "kritik", 4: "yuksek", 3: "orta", 2: "dusuk", 1: "dusuk"}
KOD_ACIL = {"kritik": 5, "yuksek": 4, "orta": 3, "dusuk": 2}
# Öncelik puanı = aciliyet puanı + birleşen bildirim + destek + bekleme süresi
ACIL_PUAN = {5: 100, 4: 60, 3: 30, 2: 10, 1: 5}

# Durumlar. "Yeni" ekranda "Beklemede" diye gösterilir (iç değer, arkadaşlarımızın API'si ve demo verisiyle uyum için "Yeni").
DURUMLAR = ["Yeni", "İşlemde", "Çözüldü", "Reddedildi", "İptal Edildi"]
DURUM_ETIKET = {"Yeni": "Beklemede"}
ACIK_DURUMLAR = ("Yeni", "İşlemde")                     # kuyrukta bekleyen işler
BIRIM_DURUMLARI = ["Yeni", "İşlemde", "Çözüldü", "Reddedildi"]  # "İptal Edildi"yi yalnızca vatandaş verir
RED_GEREKCE_MIN, RED_GEREKCE_MAX = 10, 300

# Demo hesapları: tüm bilgisayarlarda AYNI. Veritabanı boşken bir kez yazılır; eski veritabanlarında
# bir kez bu şifrelere geçilir. Sonra "Şifre değiştir" ile değiştirilebilir. (Gerçek kullanımda değiştirin.)
DEMO_HESAPLARI = [
    # kullanıcı adı, rol, birim, ad soyad, varsayılan şifre
    ("yolbakim", "birim", "İBB Yol Bakım", "Birim Sorumlusu", "YolBakim2026"),
    ("istac", "birim", "İSTAÇ", "Birim Sorumlusu", "Istac2026"),
    ("iski", "birim", "İSKİ", "Birim Sorumlusu", "Iski2026"),
    ("bedas", "birim", "BEDAŞ", "Birim Sorumlusu", "Bedas2026"),
    ("ayedas", "birim", "AYEDAŞ", "Birim Sorumlusu", "Ayedas2026"),
    ("beyazmasa", "birim", "Beyaz Masa", "Birim Sorumlusu", "BeyazMasa2026"),
    ("koordinasyon", "yonetici", None, "Koordinasyon Merkezi", "Koordinasyon2026"),
    ("demo.vatandas", "vatandas", None, "Demo Vatandaş", "Vatandas2026"),
]

# Aciliyet -> (renk, etiket). 5 en acil.
ACILIYET = {
    5: ("#B71C1C", "5 - Hemen müdahale"),
    4: ("#F57C00", "4 - Aynı gün"),
    3: ("#FBC02D", "3 - Birkaç gün içinde"),
    2: ("#1E88E5", "2 - Planlı"),
    1: ("#43A047", "1 - Düşük"),
}

# İstanbul il sınırını kabaca kapsayan dikdörtgen. Bunun dışındaki konumlar reddedilir.
ISTANBUL_SINIR = {"enlem_min": 40.80, "enlem_max": 41.60, "boylam_min": 27.95, "boylam_max": 29.95}
DENIZ_MESAJ = ("Seçtiğiniz nokta denizde (ya da İstanbul il sınırı dışında). "
               "Lütfen sorunun olduğu yeri haritada karada seçin.")
KARA_VERISI = "/static/veri/istanbul-kara.json"   # tarayıcıdaki deniz kontrolü için
ISTANBUL_MERKEZ = (41.015, 28.979)

# 39 ilçe ve yaklaşık merkez koordinatları (konum seçilmezse bu kullanılır)
ILCELER = {
    "Adalar": (40.876, 29.091), "Arnavutköy": (41.184, 28.740), "Ataşehir": (40.983, 29.127),
    "Avcılar": (40.979, 28.721), "Bağcılar": (41.039, 28.856), "Bahçelievler": (41.000, 28.861),
    "Bakırköy": (40.980, 28.873), "Başakşehir": (41.093, 28.802), "Bayrampaşa": (41.046, 28.912),
    "Beşiktaş": (41.043, 29.008), "Beykoz": (41.134, 29.093), "Beylikdüzü": (40.982, 28.640),
    "Beyoğlu": (41.037, 28.977), "Büyükçekmece": (41.021, 28.585), "Çatalca": (41.143, 28.461),
    "Çekmeköy": (41.035, 29.177), "Esenler": (41.043, 28.876), "Esenyurt": (41.034, 28.680),
    "Eyüpsultan": (41.048, 28.934), "Fatih": (41.019, 28.940), "Gaziosmanpaşa": (41.064, 28.912),
    "Güngören": (41.020, 28.873), "Kadıköy": (40.990, 29.029), "Kağıthane": (41.081, 28.973),
    "Kartal": (40.889, 29.190), "Küçükçekmece": (41.000, 28.780), "Maltepe": (40.935, 29.155),
    "Pendik": (40.877, 29.235), "Sancaktepe": (41.002, 29.230), "Sarıyer": (41.167, 29.050),
    "Silivri": (41.074, 28.247), "Sultanbeyli": (40.965, 29.262), "Sultangazi": (41.106, 28.866),
    "Şile": (41.176, 29.613), "Şişli": (41.060, 28.987), "Tuzla": (40.816, 29.300),
    "Ümraniye": (41.016, 29.124), "Üsküdar": (41.023, 29.015), "Zeytinburnu": (40.994, 28.904),
}

# Güvenlik sınırları
METIN_MIN, METIN_MAX = 10, 1000
FOTO_MAX_BAYT = 5 * 1024 * 1024        # 5 MB
FOTO_MAX_KENAR = 1600                  # kaydederken uzun kenar en fazla 1600 px
FOTO_IZINLI_FORMATLAR = {"JPEG", "PNG", "WEBP"}
OTURUM_SURESI_DK = 30                  # hareketsizlikte oturum kapanır
GIRIS_HATA_LIMITI = 5                  # bu kadar hatalı denemeden sonra
GIRIS_KILIT_DK = 5                     # hesap bu kadar dakika kilitlenir
GUNLUK_BILDIRIM_LIMITI = 20            # bir vatandaş günde en fazla bu kadar bildirim

# Çoklu kategori: vatandaş istediği kadar kategori seçebilir (en az 1, en fazla listedeki tüm kategoriler)
MIN_KATEGORI, MAX_KATEGORI = 1, len(KATEGORILER)   # güvenlik kuralları sistemde ek kategori ekleyebilir

# Fotoğraf zorunlu: fotoğrafsız bildirim kabul edilmez (arayüz + API)
FOTO_ZORUNLU = True
FOTO_ZORUNLU_MESAJ = "Fotoğraf yüklemeden bildirim gönderemezsiniz. Lütfen soruna ait bir fotoğraf ekleyin."

# Hızlı durum etiketleri -> bu etiket seçilirse aciliyet en az bu değer olur
ETIKETLER = {
    "Trafiği engelliyor": 3,
    "Güvenlik riski": 4,
    "Acil müdahale gerekli": 4,
}

# Yakındaki açık bildirimleri gösterme yarıçapı (tekrar bildirimi önlemek için)
YAKIN_YARICAP_M = 600
