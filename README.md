# Şehrin Nabzı

İBB için yapay zekâ destekli vatandaş bildirim ve önceliklendirme platformu.
"Şehrin Geleceğini Kodla: Yapay Zekâ Hackathonu" · Tema: Vatandaş Bildirimi ve Önceliklendirme

> 🇬🇧 **English summary:** Şehrin Nabzı ("The City's Pulse") is an AI-powered citizen reporting platform built in 2 days at the
> Tech Istanbul "Code the City's Future" AI Hackathon (December 2026). Citizens report city problems with a photo; Google Gemini
> analyses the photo and text, assigns an urgency level (1–5) and routes the report to the responsible municipal unit, whose
> panel lists work by priority. Irrelevant or manipulative reports are filtered, duplicates are merged, and citizens track
> status from their phone. Measured results: 91% category accuracy on Turkish reports, 40/40 on real Calgary 311 records,
> and 12/12 resistance to prompt injection attacks. This is a hackathon prototype, not an official İBB application.

> **Hackathon prototipi.** Bu proje, İBB / Tech Istanbul "Şehrin Geleceğini Kodla: Yapay Zekâ Hackathonu"
> (12–13 Aralık 2026) için iki günde geliştirildi. Resmi bir İBB uygulaması değildir; İBB adı, birimleri ve logosu
> yalnızca yarışma temasına uygun bir prototip olarak kullanılmıştır.
>
> **Takım:** Mustafa Efe Hasırcı · Barış Eren · Neşat Alperen Keremoğlu
>
> Bu depo, yarışmaya teslim edilen sürümün kopyasıdır (orijinal depo: Barış Eren).
>
> **Alperen'in katkısı:** yapay zekâ modülü (fotoğraf + metin analizi), ölçüm ve güvenlik testleri
> (kandırma denemelerinde 12/12), yanlış kategori yönlendirmesi düzeltmesi ve mobil uygulamanın ortak temeli.

## Ekip ve modüller

| Modül | Kim | Yer |
|---|---|---|
| Arayüz, kullanıcı/oturum, güvenlik, harita, birim ve koordinasyon panelleri | Barış | `server.py`, `static/`, `db.py`, `guvenlik.py` |
| **Yönlendirme motoru:** kategori → birim (BEDAŞ/AYEDAŞ yaka ayrımı, Beyaz Masa), su + elektrik güvenlik kuralı, veri seti sınıf eşlemesi, tekrar birleştirme kuralları, doğruluk testi | Arkadaşımız | `app/`, `testler/` · ayrıntı: `docs/yonlendirme-servisi.md` |
| Yapay zekâ (fotoğraf + metin sınıflandırma, Gemini) | Arkadaşımız | `yapay_zeka/siniflandirici.py` (bkz. `yapay_zeka/BENIOKU.txt`) |
| Mobil uygulama (telefon, vatandaş): ortak temel ve Sorun bildir · Yakınımda · Bildirimlerim | Alperen · Barış · arkadaşımız | `static/mobil/`, `mobil.py` (bkz. `MOBIL_REHBER.md`) |

`yonlendirme.py` iki tarafı bağlar: uygulamadaki adları (ör. "İSKİ", aciliyet 1–5) motorun kodlarına
(`ISKI`, `kritik`) çevirir. Kurallar tek yerde, `app/birimler.py` içinde durur.

## Bir bildirimin yolculuğu

1. Vatandaş konumu işaretler, istediği kadar kategori seçer, **fotoğraf ekler (zorunlu)**, isterse hızlı etiket ve kendi aciliyet derecesini (1–5) ekler.
2. Fotoğraf temizlenir (EXIF silinir, yüzler bulanıklaştırılır).
3. Yapay zekâ (Gemini, metin + fotoğraf) kategoriyi ve aciliyeti belirler (`yapay_zeka/` bağlı değilse kural tabanlı yedek).
   Vatandaşın seçtiği kategori yalnızca ipucudur: bildirim, yapay zekânın fotoğrafta ve açıklamada gördüğü sorunların
   birimlerine gider (ör. boru patlayıp yol çöktüyse İSKİ + Yol Bakım). Yanlış seçilen kategoriler başka birimleri
   meşgul etmez; vatandaş bunu sonuç ekranında, birim personeli kayıt notlarında görür. Yapay zekâ "Diğer" derse
   Beyaz Masa yönlendirir; yapay zekâ cevap veremezse vatandaşın seçtiği kategoriler kullanılır.
   Bildirimin geçerliliğini de değerlendirir: **alakasız** bildirim (maç, reklam, ilgisiz fotoğraf) kaydedilmez ve vatandaşa
   nedeni hemen gösterilir; **şüpheli** bildirim (ör. açıklamayla uyuşmayan fotoğraf) Beyaz Masa'ya (canlı destek) gider,
   hızlı etiketler ve vatandaş derecesi aciliyeti yükseltemez, yakındaki gerçek kayıtlarla birleşmez.
4. Hızlı etiketler aciliyete alt sınır koyar; vatandaşın derecesi aciliyeti en fazla 1 seviye yükseltebilir.
5. Yönlendirme motoru birimleri seçer ve güvenlik kurallarını uygular (su + elektrik → kritik, iki birime birden).
6. 50 m içinde (su ve kanalizasyonda 100 m), 72 saat içinde aynı kategoride açık kayıt varsa bildirim ona eklenir;
   3. bildirimde aciliyet bir seviye artar.
7. Öncelik puanı = aciliyet + tekrar bildirim + vatandaş desteği + bekleme süresi. Birim kuyruğu bu puana göre
   **numaralı** sıralanır; vatandaş sonuç ekranında öncelik derecesini ve kuyruktaki sırasını görür.
8. İlgili birimlerin ve koordinasyonun paneline **canlı** düşer (sayfa yenilemeden); birimin durum güncellemesi de
   vatandaşın ekranına canlı yansır — başka bir bilgisayardan yapılsa bile (ortak sunucu modu).
9. Vatandaş, birim işleme almadan (**Beklemede**) başvurusunu iptal edebilir; birim de **gerekçe yazarak reddedebilir**,
   vatandaş gerekçeyi kendi ekranında görür.

## Çalıştırma

### Kalıcı yayın (önerilen): Render + Firestore

Uygulama ücretsiz **Render** sunucusunda 7/24 çalışır, sabit bir `https://....onrender.com` adresi olur; veriler
**Firestore**'da kalıcıdır, kimsenin bilgisayarının açık kalması gerekmez. Adım adım: **`CANLIYA_ALMA.md`**
(`render.yaml` hazır: Render → New + → Blueprint → depo seçilir, iki gizli değer girilir).

### Kendi bilgisayarından

| Dosya | Ne zaman |
|---|---|
| **`ONLINE_BASLAT.bat`** (`python calistir.py --online`) | **İnternetten erişim:** Cloudflare'in ücretsiz tüneliyle herkese açık bir `https://....trycloudflare.com` linki üretilir (panoya kopyalanır, panelde de görünür). Farklı ağlardaki arkadaşlar, telefonlar ve jüri bu linkten **aynı uygulamaya ve aynı veritabanına** girer. Hesap gerekmez. Link her açılışta değişir; pencere açık ve bilgisayar uyanık kaldıkça çalışır. Bu tüneller canlı akışı (SSE) taşımadığı için link üzerinden girenlerde paneller birkaç saniyede bir kendiliğinden yenilenir. |
| `BASLAT.bat` | `ONLINE_BASLAT.bat` ile aynı: uygulama internet linkiyle açılır. Sunucu bilgisayarın ekranının sol altında link (ya da "yalnızca bu bilgisayarda açık" uyarısı) görünür |
| `BASLAT_YEREL.bat` (`python calistir.py`) | Yalnızca bu bilgisayarda, internet linki olmadan |
| `SUNUCU_PAYLAS.bat` (`python calistir.py --ag`) | **Ortak sunucu:** bir bilgisayar sunucu olur, aynı Wi-Fi / telefon hotspot'undaki diğer bilgisayar ve telefonlar ekranda yazan adresten (ör. `http://192.168.1.23:8000`) bağlanır. Herkes aynı veritabanını kullanır. |
| `SIFRELERI_SIFIRLA.bat` | Demo hesaplarının şifrelerini varsayılana döndürür (vatandaş hesaplarına dokunmaz) |

### Merkezi veritabanı: Firestore

Proje klasörüne `firebase_anahtari.json` (Firebase hizmet hesabı anahtarı) konduğunda **Firestore merkezi
veritabanı** olur: farklı ağlardaki bilgisayarlar bile aynı kullanıcıları, bildirimleri ve fotoğrafları görür,
canlı bildirimler bilgisayarlar arasında iletilir. Her bilgisayardaki `sehir_nabzi.db` hızlı yerel kopyadır.
Kurulum: **`FIRESTORE_KURULUM.md`**. Anahtar yoksa uygulama yerel veritabanıyla çalışır.

Ortak sunucu modunda Windows "erişime izin ver" sorarsa **Özel ağlar**'ı işaretleyip izin verin. Etkinlik Wi-Fi'ı
cihazların birbirini görmesini engelliyorsa sunucu bilgisayarı ve diğer cihazları aynı telefon hotspot'una bağlayın.

### Demo hesapları (tüm bilgisayarlarda aynı)

| Hesap | Kullanıcı adı | Varsayılan şifre |
|---|---|---|
| İBB Yol Bakım | `yolbakim` | `YolBakim2026` |
| İSTAÇ | `istac` | `Istac2026` |
| İSKİ | `iski` | `Iski2026` |
| BEDAŞ | `bedas` | `Bedas2026` |
| AYEDAŞ | `ayedas` | `Ayedas2026` |
| Beyaz Masa | `beyazmasa` | `BeyazMasa2026` |
| Koordinasyon (tüm birimler, salt okunur) | `koordinasyon` | `Koordinasyon2026` |
| Demo vatandaş | `demo.vatandas` | `Vatandas2026` |

Hesaplar veritabanı boşken bir kez oluşturulur; eski veritabanlarında bir kez bu şifrelere geçilir. Sonra her
kullanıcı üst menüdeki **Şifre** düğmesiyle şifresini değiştirebilir (yeni şifre tüm cihazlarda geçerlidir, diğer
cihazlardaki oturumlar güvenlik için kapanır). Bu şifreler demo içindir; gerçek kullanımda değiştirin.

Tarayıcı otomatik açılır: http://127.0.0.1:8000

Sıfırdan başlamak için `sehir_nabzi.db` dosyasını silip tekrar `python calistir.py` çalıştırın.

## Mobil uygulama (telefon)

Vatandaş için telefona kurulabilen web uygulaması (PWA): **https://sehir-nabzi.onrender.com/m** adresi açılıp
ana ekrana eklenir, uygulama gibi tam ekran açılır. Masaüstüyle aynı sunucuyu ve `/api/` uçlarını kullanır.

- **Sorun bildir:** fotoğraf çek ya da galeriden seç (telefonda 1600 px'e küçültülür, yönü düzeltilir, içindeki
  konum bilgisi silinir; 5 MB sınırına takılmaz), GPS ya da haritadan konum, açıklama, sorun türü, hızlı etiketler →
  yapay zekânın öncelik, birim ve gerekçesi.
- **Yakınımda:** çevredeki açık bildirimler; aynı sorunu tekrar bildirmek yerine "Ben de gördüm, destekle".
- **Bildirimlerim:** gönderilenler, süreç (Beklemede → İşlemde → Çözüldü), birim notu, ret gerekçesi, iptal.
- Ana ekrana ekleme için uygulama tanımı (`manifest`), simgeler ve çevrimdışı açılış için service worker (`/m/sw.js`).
- **Android uygulaması (APK):** aynı adresi adres çubuğu olmadan, uygulama gibi açar (Trusted Web Activity).
  Site sahipliği `/.well-known/assetlinks.json` ile doğrulanır; sitedeki her güncelleme uygulamaya kendiliğinden gelir.
  İmza anahtarı gizlidir ve GitHub'a konmaz.

Dosyalar, ekran sahipleri, kurallar ve yeni ekran şablonu: **`MOBIL_REHBER.md`**.

## Ekranlar

**Giriş** · tek ekran, ortalanmış kurumsal tasarım (sade İstanbul silueti).
Kurum logosu ve kendi arka plan fotoğrafınız için `static/img/NASIL-KULLANILIR.txt` dosyasına bakın.

**Vatandaş**
- Üye olma / giriş
- Sorun bildir: haritadan konum seçme (sürüklenebilir işaret, "Konumumu kullan", ilçe otomatik algılama),
  açıklama + hızlı durum etiketleri (Trafiği engelliyor, Güvenlik riski, Acil müdahale gerekli),
  sınırsız kategori seçimi (çoklu seçim), zorunlu fotoğraf (sürükle-bırak, önizleme; fotoğraf yokken gönder butonu kilitli, API de 400 döner), yönlendirme önizleme şeridi
- Yakındaki açık bildirimler haritada numaralı işaretlerle gösterilir; vatandaş tekrar bildirmek yerine "Destekle" der
- Sonuç kartı: kategoriler, iletilen birimler, aciliyet, yapay zekâ gerekçesi
- Bildirimlerim: harita + durum takibi (Beklemede → İşlemde → Çözüldü) + birimin notu + destek sayısı;
  birimin güncellemesi canlı gelir. Beklemedeki başvuru için **"Başvuruyu iptal et"** (onay penceresiyle);
  reddedilen başvuruda **"Reddedildi"** durumu ve birimin yazdığı gerekçe görünür
- Üst menüde **Şifre değiştir** (tüm rollerde)

**Birim (İBB Yol Bakım, İSTAÇ, İSKİ, BEDAŞ, AYEDAŞ, Beyaz Masa)**
- Yalnızca kendi kategorisindeki bildirimler
- Göstergeler: açık, acil, işlemde, çözüldü
- İstanbul haritası: aciliyet renkli noktalar + yoğunluk (ısı) haritası
- Öncelik kuyruğu: aciliyete göre sıralı, tıklayınca haritada odaklanır
- Filtreler: durum, en düşük aciliyet, ilçe, metin arama
- Detay paneli: vatandaş fotoğrafı (tıklayınca tam ekran), etiketler, destek sayısı, yönlendirilen birimler,
  yapay zekâ gerekçesi, durum ve aciliyet güncelleme, vatandaşa not, **Reddet** (gerekçe zorunlu, vatandaş görür)
- Vatandaşın iptal ettiği başvuru kuyruktan anında düşer (canlı bildirimle)
- Çoklu kategorili bildirim, ilgili tüm birimlerin panelinde görünür
- İlçe ve aciliyet dağılım grafikleri

**Birimler:** İBB Yol Bakım, İSTAÇ, İSKİ, BEDAŞ (Avrupa), AYEDAŞ (Anadolu), Beyaz Masa (kapsam dışı / AI hatası).

**Koordinasyon merkezi (yönetici)**
- Tüm birimlerin bildirimleri tek haritada; birim kartları (açık / acil / işlemde), birime göre filtre
- Salt okunur: durum güncellemesini ilgili birim yapar

Harita: Standart / Uydu altlıkları, tam ekran, yoğunluk katmanı.

Kurumsal kimlik: `static/img/kurum-logo.png` olarak İBB logosu konduğunda üst menüde, giriş ekranında ve
panellerin arka planında soluk filigran olarak görünür (bkz. `static/img/NASIL-KULLANILIR.txt`).

Aciliyet: 5 kırmızı (hemen) · 4 turuncu (aynı gün) · 3 sarı · 2 mavi · 1 yeşil

## Mimari

| Dosya | Görev |
|---|---|
| `calistir.py` | Tek komutla başlatma, ilk kurulum |
| `server.py` | FastAPI: API, oturum, CSRF, yetki, güvenlik başlıkları |
| `ai.py` | Yapay zekâ analizi · **fotoğraf yorumlama buraya** (`_model_ile_analiz`) |
| `db.py` | SQLite + sorgu düzeyinde yetki kontrolü |
| `guvenlik.py` | Şifre hashleme, tüm girdi doğrulamaları, fotoğraf temizleme |
| `sabitler.py` | Kategoriler, birimler, 39 ilçe, renkler, limitler |
| `mobil.py`, `static/mobil/` | Telefon uygulaması: `/m` adresleri, ortak temel (`temel.js`) ve ekranlar (`ekranlar/`) |
| `render.yaml`, `requirements-sunucu.txt` | Render bulut sunucusu tanımı (`python calistir.py --bulut-sunucu`) |
| `cevrimici.py` | İnternet linki: cloudflared'ı (Cloudflare resmi GitHub) indirir, tüneli açar, linki yakalar |
| `bulut.py` | Firestore merkezi veritabanı: yerel kopya ↔ Firestore canlı senkronu, ortak numara sayacı, canlı olaylar, fotoğraflar |
| `yonetim.py` | Birim hesabı açma, örnek veri, CSV içe aktarma |
| `static/` | Arayüz (HTML, CSS, JS) + Leaflet (yerel kopya) |

## Yapay zekâ entegrasyonu

`ai.py` → `_model_ile_analiz(metin, foto_yolu, kategori_ipucu)` fonksiyonunu doldurun.
Dönüş: `{"kategori": <4 kategoriden biri>, "aciliyet": 1-5, "gerekce": "...", "kaynak": "model adı"}`.
Model hata verirse uygulama otomatik olarak kural tabanlı yedeğe düşer; demo çökmez.
API anahtarını ortam değişkeninden okuyun, koda yazmayın.

## Testler ve yapay zekâ doğruluk testi

```bash
python -m pytest -q testler/        # 156 test: yönlendirme motoru + uygulama + yapay zekâ geçerlilik ve yönlendirme + v8 + Firestore + internet linki + bulut sunucusu + mobil
python testler/dogruluk_testi.py --ornek                                                   # rapor biçimini görmek için
python testler/dogruluk_testi.py --modul yapay_zeka/siniflandirici.py:siniflandir --bekle 4   # gerçek model
python testler/goruntu_test_seti_olustur.py --klasor road-issues-klasoru --adet 15           # fotoğraflı test seti
```
Ölçülenler: kategori doğruluğu, aciliyet doğruluğu, **kritik yakalama oranı**, doğru birime gitme oranı.
Çıktı `test_raporu.md` sunuma konabilir. Ayrıntılar: `docs/yonlendirme-servisi.md`.

## API v1 (yapay zekâ modülü ve mobil uygulama için)

Arkadaşımızın veri sözleşmesiyle aynı. Her istekte `X-API-Key` başlığı gerekir; anahtar ilk çalıştırmada
`api_anahtari.txt` dosyasına yazılır (git'e gönderilmez).

| Uç nokta | Ne yapar |
|---|---|
| `POST /api/v1/bildirimler` | AI sonucuyla bildirim (`kaynak_id` ile tekrar gönderim güvenli; `ai: null` → Beyaz Masa) |
| `GET /api/v1/olaylar?birim=ISKI&acik=true` | Kayıtlar, öncelik puanına göre sıralı |
| `GET /api/v1/sozluk` · `GET /api/v1/istatistik` | Kodlar ve sayılar |

Sunum günü haritayı doldurmak / canlı göndermek için: `python testler/demo_verisi_yukle.py` ve
`python testler/demo_verisi_yukle.py --canli X01` (su birikintisi + kablo → kritik, İSKİ + BEDAŞ).

## Veri içe aktarma

```bash
python yonetim.py csv-yukle veri.csv
```
Zorunlu sütunlar: `metin`, `ilce`. İsteğe bağlı: `kategori`, `aciliyet`, `enlem`, `boylam`, `tarih`.

Yeni birim hesabı: `python yonetim.py birim-ekle`

## Güvenlik

- Şifreler PBKDF2-SHA256 (310.000 tur, tuzlu) ile saklanır
- Oturum: rastgele token, HttpOnly + SameSite=Strict çerez, 30 dk hareketsizlikte biter
- CSRF koruması: veri değiştiren her istekte token doğrulaması
- Giriş: IP başına dakikada 10 deneme, 5 hatalı denemede hesap 5 dk kilitlenir
- Birim yalnızca kendisine yönlendirilen bildirimleri ve fotoğrafları görür/günceller; vatandaş kimliği birime gösterilmez
- Yakındaki bildirimler listesinde metin ve kişisel bilgi yer almaz (yalnızca kategori, durum, mesafe)
- Parametreli SQL; arayüzde kullanıcı metni hiçbir zaman HTML olarak basılmaz (XSS yok)
- Content-Security-Policy, X-Frame-Options, nosniff başlıkları
- Fotoğraf: içerik doğrulama, 5 MB sınırı, JPEG'e yeniden kodlama (EXIF/GPS silinir), rastgele ad
- KVKK: fotoğraflardaki yüzler otomatik bulanıklaştırılır (OpenCV, `modeller/` içindeki yüz modeli)
- Koordinasyon hesabı salt okunurdur; vatandaş kimliği hiçbir birim ekranında gösterilmez
- Konum yalnızca İstanbul sınırları içinde; vatandaş başına günlük 20 bildirim
- Sunucu varsayılan olarak yalnızca 127.0.0.1'de dinler; ağda paylaşım yalnızca `SUNUCU_PAYLAS.bat` ile açılır
- İç hata ayrıntıları kullanıcıya gösterilmez; geliştirici için `hata_kaydi.txt` dosyasına yazılır
- Şifre değiştirme mevcut şifre doğrulanmadan yapılamaz; değişince diğer cihazlardaki oturumlar kapanır
- Vatandaş yalnızca kendi başvurusunu, yalnızca Beklemede iken iptal edebilir; "İptal Edildi" durumunu birim veremez

## Kaynaklar ve lisanslar

- Cloudflare Tunnel / Quick Tunnels (trycloudflare.com, ücretsiz, hesapsız) ve cloudflared (Apache 2.0): internetten erişim
- Google Firebase / Cloud Firestore ücretsiz Spark planı, firebase-admin (Apache 2.0): merkezi veritabanı
- FastAPI (MIT), Uvicorn (BSD), python-multipart (Apache 2.0), Pillow (MIT-CMU)
- Yapay zekâ: Google Gemini API ücretsiz katmanı (gemini-3.5-flash-lite, yedek gemini-3.1-flash-lite), google-genai (Apache 2.0), pydantic (MIT).
  Ayrıntı ve doğruluk ölçümleri: `yapay_zeka/OKU_BENI_ALPEREN.txt`, `yapay_zeka/olcum/`
- road-issues-detection veri seti (Hugging Face, CC0-1.0): fotoğraf doğruluk testi ve demo fotoğrafı
- Demo fotoğrafları (`static/demo/`): `cukur.jpg` road-issues-detection veri setinden (CC0-1.0); `kahve.jpg` fotoğrafçı Rachel Michetti (CC0, scikit-image örnek verisi)
- OpenCV (Apache 2.0) ve haarcascade_frontalface_default.xml (Intel License Agreement, dosya başlığında)
- Giriş ekranı İstanbul silueti (`static/img/sehir-sade.svg`) bu proje için özgün olarak çizilmiştir
- Calgary 311 sokak lambası verisi (Open Calgary) ve hackathon veri setleri: ayrıntı `docs/yonlendirme-servisi.md`
- Leaflet (BSD-2), Leaflet.heat (BSD-2)
- Harita altlıkları: © OpenStreetMap katkıda bulunanlar (ODbL), Esri World Imagery / World Street Map, CARTO basemaps
- Kara/deniz sınırı (denize konum seçilemez): `static/veri/istanbul-kara.json`, OpenStreetMap ilçe sınırlarının birleştirilip sadeleştirilmiş hâli (kaynak: github.com/sahircansurmeli/istanbul-geojson), © OpenStreetMap katkıda bulunanlar, ODbL 1.0
- Android uygulaması (APK): PWABuilder (Microsoft, ücretsiz, açık kaynak, MIT) ve Google Bubblewrap / Trusted Web Activity (Apache 2.0)
- İlçe merkez koordinatları yaklaşıktır
- Geliştirmede yapay zekâ asistanı (Claude) yardımcı araç olarak kullanılmıştır
