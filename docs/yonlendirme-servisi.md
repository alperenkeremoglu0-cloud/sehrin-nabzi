# Şehir Nabzı · Bildirim Kayıt, Yönlendirme ve Test Servisi

Bu modül, yapay zekânın sonucunu alır ve şunları yapar:
1. Bildirimi **4 ana kategoriden** birine göre doğru birime yönlendirir:

   | Kategori (kod) | Birim |
   |---|---|
   | Yol ve kaldırım (`yol_kaldirim`) | İBB Yol Bakım |
   | Çöp ve temizlik (`cop_temizlik`) | İSTAÇ |
   | Su ve kanalizasyon (`su_kanalizasyon`) | İSKİ |
   | Elektrik ve aydınlatma (`elektrik_aydinlatma`) | BEDAŞ (Avrupa) / AYEDAŞ (Anadolu) |
   | Kapsam dışı (`diger`) | Beyaz Masa |

2. **Veritabanına kaydeder.** Aynı sorun için gelen tekrar bildirimleri **tek olayda birleştirir.**
3. Olayları **belediye paneline canlı iletir**: harita, öncelik listesi ve birim kuyrukları.
4. Yapay zekânın **doğruluk testini** yapar ve doğruluk yüzdelerini çıkarır.

```
Mobil uygulama ──► AI modülü (kategori + aciliyet) ──► POST /bildirimler ──► [bu modül]
                                                                               │
                                       yönlendirme + birleştirme + SQLite ◄────┘
                                                                               │
                                     Panel (harita, canlı)  ◄── /olaylar, /akis
```

## Kurulum (5 dakika)

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API dokümantasyonu: http://localhost:8000/docs (tüm uç noktalar buradan denenebilir)
- Belediye paneli: http://localhost:8000/panel
- Haritayı demo verisiyle doldurmak için: `python demo_verisi_yukle.py`

Hepsi ücretsiz ve açık kaynak: FastAPI, SQLite, Leaflet + OpenStreetMap. Hiçbir ücretli servis kullanılmıyor.

---

## Arkadaşlarına: veri formatı

### AI modülü / mobil uygulama → `POST /bildirimler`

```json
{
  "kaynak_id": "mobil-8f3a",
  "metin": "Yolda kapağı açık rögar var, gece hiç görünmüyor",
  "medya": [{"tur": "foto", "url": "https://.../bulanik_123.jpg"}],
  "konum": {"lat": 41.0119, "lng": 28.9402, "ilce": "Fatih", "adres": "Kızılelma Cd."},
  "zaman": "2026-12-12T14:05:00+03:00",
  "ai": {
    "kategori": "su_kanalizasyon",
    "aciliyet": "kritik",
    "gerekce": "Açık rögar, gece görünmüyor: düşme riski",
    "guven": 0.93,
    "ek_kategoriler": []
  }
}
```

| Alan | Zorunlu | Açıklama |
|---|---|---|
| `konum.lat/lng` | ✔ | Haritada gösterim ve tekrar birleştirme için |
| `konum.ilce` | önerilir | BEDAŞ/AYEDAŞ seçimi için. Yoksa boylamdan tahmin edilir |
| `ai` | — | **AI hata verdiyse `null` gönderin.** Bildirim kaybolmaz, Beyaz Masa'ya gider |
| `ai.kategori` | ✔ (ai varsa) | Aşağıdaki listeden biri |
| `ai.aciliyet` | ✔ (ai varsa) | `kritik` / `yuksek` / `orta` / `dusuk` |
| `kaynak_id` | önerilir | İnternet koparsa mobil uygulama aynı bildirimi tekrar gönderebilir. Aynı id ikinci kez kaydedilmez |

**Kategori kodları (sadece bu 5 tanesi):** `yol_kaldirim`, `cop_temizlik`, `su_kanalizasyon`, `elektrik_aydinlatma`, `diger`. Güncel liste `GET /sozluk` adresinde.

**Görüntü modeli ham sınıf adı da gönderebilir.** Model hackathon veri setleriyle eğitildiyse `"kategori": "Pothole Issues"`, `"D40"` ya da `"manhole"` gibi bir çıktıyı doğrudan gönderebilir. Servis bunu otomatik olarak bizim kategorimize çevirir (aşağıdaki eşleme tablosuna bakın). Tanınmayan bir ad gelirse bildirim kaybolmaz, Beyaz Masa'ya düşer.

**Yanıt (mobil uygulamada vatandaşa gösterilebilir):**
```json
{"olay_id": 43, "yeni_olay": true, "aciliyet": "kritik", "birimler": ["İSKİ"],
 "bildirim_sayisi": 1,
 "vatandasa_mesaj": "Bildiriminiz KRİTİK olarak işaretlendi ve İSKİ birimine iletildi. Can güvenliği riski varsa lütfen 112'yi de arayın."}
```

### Panel ve birimler için uç noktalar

| Uç nokta | Ne yapar |
|---|---|
| `GET /olaylar?acik=true&birim=ISKI&aciliyet=kritik` | Olaylar, öncelik puanına göre sıralı |
| `GET /olaylar/{id}` | Olay detayı, içindeki tüm bildirimler ve durum geçmişi |
| `GET /birimler/{BIRIM}/kuyruk` | Bir birimin açık iş listesi: `YOL_BAKIM`, `ISTAC`, `ISKI`, `BEDAS`, `AYEDAS`, `BEYAZ_MASA` |
| `PATCH /olaylar/{id}/durum` | `{"durum": "ekip_yolda", "not": "..."}`: `birime_iletildi`, `ekip_yolda`, `cozuldu`, `reddedildi` |
| `GET /akis` | Canlı akış (Server-Sent Events): `yeni_olay`, `olay_guncellendi` |
| `GET /istatistik` | Sayılar: aciliyete ve kategoriye göre, AI hata sayısı |

---

## Yönlendirme kuralları

Birim eşlemesi `app/birimler.py` içindeki `KATEGORILER` tablosunda. Yeni kategori eklemek için oraya bir satır eklemek yeterli.

Yapay zekânın üstünde bir **güvenlik kuralı** çalışıyor. AI yanılsa bile bu kural devreye giriyor:

| Kural | Neden |
|---|---|
| Metinde **su birikintisi ve elektrik/kablo** birlikte geçiyorsa olay **kritik** olur ve İSKİ ile BEDAŞ/AYEDAŞ'a **aynı anda** gider | Balat, Çukurbostan Parkı (14 Ekim 2026) |

Ek kurallar:
- **Yaka seçimi:** Avrupa yakası BEDAŞ'a, Anadolu yakası AYEDAŞ'a gider. Konum bilinmiyorsa ikisine birden gönderilir.
- **Tekrar birleştirme:** Aynı kategoride, 50 m içinde ve 72 saat içinde gelen bildirimler aynı olay sayılır. Bu mesafe su ve kanalizasyon için 100 m. Bir olaya 3 ayrı kişi bildirim gönderirse düşük ve orta olaylar bir seviye yükselir.
- **Öncelik puanı** = aciliyet + bildirim sayısı + bekleme süresi. Panel listesi bu puana göre sıralanır.

---

## Veri setleri ve sınıf eşlemesi

Hackathon kaynak PDF'inden ("Şehrin Geleceğini Kodla: Açık Veri Setleri & Kaynaklar") bizim 4 kategorimize uyan veri setleri şunlar. Eşleme `app/veri_seti_eslemesi.py` dosyasında.

| Veri seti (PDF bölümü) | Sınıf | Bizim kategori |
|---|---|---|
| **road-issues-detection-dataset** (HF, 6. bölüm), 9.660 görüntü | Pothole, Damaged Road | Yol ve kaldırım |
| | Littering Garbage on Public Places, Vandalism | Çöp ve temizlik |
| | Broken Road Sign, Illegal Parking, Mixed | Kapsam dışı (Beyaz Masa) |
| **Road Damage Dataset: Potholes, Cracks and Manholes** (Kaggle, 7. bölüm), YOLO | pothole, crack | Yol ve kaldırım |
| | manhole | Su ve kanalizasyon (İSKİ) |
| **RDD2022 / Unified_Road_Defect_Dataset** (7. bölüm), YOLO | D00, D10, D20 (çatlaklar), D40 (çukur) | Yol ve kaldırım |
| **FloodIMG, Flood Area Segmentation** (Kaggle, 5. bölüm) | flood / water | Su ve kanalizasyon |
| **Calgary 311 Service Requests** (Open Calgary, PDF dışı) | 17 sokak lambası türü ("Roads - Streetlight Maintenance" vb.) | Elektrik ve aydınlatma |
| **İBB Çözüm Merkezi İstatistikleri** (İBB Açık Veri, 6. bölüm) | Beyaz Masa başvuru sayıları | Demo verisinin kategori dağılımını gerçekçi kurmak için |

### Elektrik ve aydınlatma: Calgary 311 verisi

PDF'te bu kategori için veri seti olmadığından ve İstanbul'da sokak aydınlatması arızaları açık veri olarak yayımlanmadığından, Kanada'nın Calgary şehrinin 311 açık verisi kullanıldı.

- Kaynak: https://data.calgary.ca/Services-and-Amenities/311-Service-Requests/iahh-g8bj
- Sadece sokak lambası kayıtları (CSV, ~44 MB): https://data.calgary.ca/resource/iahh-g8bj.csv?$where=service_name%20like%20%27%25Streetlight%25%27&$limit=200000
- Özet rakamlar: `test_verisi/calgary_aydinlatma_ozet.json`

Calgary'deki 17 sokak lambası başvuru türünün hepsi `elektrik_aydinlatma` kategorisine eşlendi. Örneğin ana yolda birden çok lambanın yanmaması "yüksek", tek lambanın gündüz yanık kalması "düşük" aciliyet aldı. Bu türlere dayanarak metin test setine 6 Türkçe örnek eklendi (E13–E18).

**Sunumda kullanılabilecek rakamlar (Calgary, 2012–2026):**
- 7,6 milyon 311 başvurusunun **151.380'i sokak lambasıyla ilgili.**
- Başvuruların **%13'ü aynı arızanın tekrar bildirimi.** Bu, tekrarları birleştirme özelliğimizin neden gerekli olduğunu gösteriyor.
- Kışın şikâyetler artıyor: **Ocak ayında Haziran'a göre 2,9 kat daha fazla başvuru** geliyor (geceler uzun).
- Başvuruların **%19'u mobil uygulamadan,** %61'i hâlâ telefonla geliyor.

**Sınırları:** Bu veri tablo hâlinde. İçinde fotoğraf ya da vatandaşın yazdığı metin yok, bu yüzden model eğitimi için kullanılamaz. Ayrıca kapanma tarihi tamir tarihini göstermiyor (başvurular iş emrine aktarıldığında kapatılıyor), bu yüzden tamir süresi olarak sunmayın.

**Dikkat edilecekler:**
- **Elektrik ve aydınlatma için görüntü veri seti hâlâ yok.** Fotoğraflı test için Roboflow'daki "Poles Dataset" (yanmayan lamba sınıfı) ve "Electric Pole Damages" setleri ile kendi çektiğiniz fotoğraflar (yanmayan lamba, açık direk kapağı, sarkan kablo) kullanılmalı.
- **Rögar kapağı (manhole) sınıfı** sadece kapağın görüldüğünü söyler, sorun olduğunu söylemez. Gerçek bir sorun olup olmadığını (açık, kırık, taşıyor) metinden anlamak gerekir.
- **Lisanslar:** road-issues CC0 olarak işaretlenmiş ama 8 ayrı kaynaktan derlenmiş. RDD2022 tabanlı setler araştırma amaçlı. Hackathon için uygun, ama sunumda kaynakları belirtin.

## AI modülü (Gemini) için öneri

AI modülü Gemini kullanıyor. Gemini önceden eğitilmiş bir model olduğu için ayrıca eğitim gerekmiyor. Bu yüzden PDF'teki veri setlerinin **hepsi test için** kullanılabilir.

Gemini'nin bizim kategori kodlarımızı döndürmesi için isteme (prompt) şu bölüm eklenebilir:

```
Sen İstanbul Büyükşehir Belediyesi için vatandaş bildirimlerini sınıflandıran bir asistansın.
Bildirimi (metin ve/veya fotoğraf) şu kategorilerden BİRİNE ata:
- yol_kaldirim: çukur, asfalt/kaldırım hasarı, yol çökmesi, açık kazı
- cop_temizlik: çöp, taşan konteyner, moloz, grafiti, kirlilik
- su_kanalizasyon: su kaçağı, boru patlağı, rögar, su baskını, tıkalı ızgara
- elektrik_aydinlatma: yanmayan/yanıp sönen lamba, açık direk kapağı, sarkan kablo, elektrik kesintisi
- diger: bu dördüne girmeyen her şey
Aciliyet: kritik (can güvenliği riski hemen var), yuksek (aynı gün), orta (birkaç gün), dusuk (planlı iş).
Su ile elektrik aynı yerdeyse (ör. su birikintisinde kablo) aciliyet her zaman kritik.
SADECE şu JSON'u döndür: {"kategori": "...", "aciliyet": "...", "gerekce": "tek cümle"}
```

Doğruluk testi için fonksiyon şu imzada olmalı: `siniflandir(metin: str, foto_yolu: str | None) -> dict`

## Doğruluk testi

```bash
# AI modülünü doğrudan çağırarak test et (en kolay yol)
python dogruluk_testi.py --modul ../ai/siniflandirici.py:siniflandir --bekle 4

# AI çıktılarını önceden JSON'a kaydettiyseniz
python dogruluk_testi.py --tahminler tahminler.json

# Raporun formatını görmek için (basit kelime tahmincisiyle)
python dogruluk_testi.py --ornek
```

AI fonksiyonunun imzası şu olmalı: `siniflandir(metin: str, foto_yolu: str | None) -> dict`. Dönen sözlükte en az `kategori` ve `aciliyet` bulunmalı.

`--bekle 4` her istekten sonra 4 saniye bekler. Ücretsiz API'lerin dakika başına istek limitine takılmamak için kullanılır.

**Ölçülenler:** kategori doğruluğu, aciliyet doğruluğu (tam ve ±1 seviye), **kritik yakalama oranı**, yanlış kritik alarm oranı, doğru birime gitme oranı ve ortalama yanıt süresi. Sonuçlar zorluğa ve kategoriye göre ayrıca gösterilir. Aciliyet hem AI'ın ham çıktısı hem de güvenlik kuralları sonrası için ayrı ölçülür.

**Jüriye en önemli rakam: kritik yakalama oranı.** Bir çöp bildirimini yanlış sınıflandırmak kötüdür. Suya değen bir kabloyu ya da açık bir rögarı kaçırmak ise can kaybına yol açabilir.

Çıktılar: ekranda özet, `test_raporu.md` (sunuma konabilir) ve `test_sonuclari.csv` (her örnek tek tek).

İki test seti var:

| Set | Ne ölçer |
|---|---|
| `test_verisi/ornek_bildirimler.json` (elle yazılmış metinler) | Kategori, aciliyet, kritik yakalama, birim |
| `test_verisi/goruntu_test_seti.json` (veri setinden fotoğraflar, aşağıdaki scriptle oluşturulur) | Kategori ve birim. Veri setlerinde aciliyet etiketi olmadığı için aciliyet ölçülmez |

```bash
python dogruluk_testi.py --modul ../ai/siniflandirici.py:siniflandir                                      # metin seti
python dogruluk_testi.py --modul ../ai/siniflandirici.py:siniflandir --set test_verisi/goruntu_test_seti.json  # fotoğraf seti
```

Rapora bir **karışıklık matrisi** de ekleniyor. Bu tablo AI'ın hangi kategoriyi hangisiyle karıştırdığını gösteriyor, örneğin çöp fotoğraflarını yol diye işaretlemesi gibi.

### Fotoğraflı test seti oluşturma

Veri setini kendi bilgisayarına indir, sonra:

```bash
# road-issues (sınıf klasörleri): her sınıftan 15 fotoğraf
python goruntu_test_seti_olustur.py --klasor ~/Downloads/road-issues-detection-dataset --adet 15

# Road Damage Dataset (YOLO formatı: images/ + labels/ + data.yaml)
python goruntu_test_seti_olustur.py --klasor ~/Downloads/road-damage --yolo --adet 15 --cikti test_verisi/goruntu_yolo.json

# Doğrudan Hugging Face'ten (pip install datasets)
python goruntu_test_seti_olustur.py --hf Programmer-RD-AI/road-issues-detection-dataset --adet 15
```

Script fotoğrafları `test_verisi/fotograflar/` klasörüne kopyalıyor, her birine İstanbul'dan bir konum veriyor ve beklenen kategori ile birimi yazıyor. `--hf` seçeneği için önce `pip install datasets Pillow` gerekir; script diske sadece seçilen fotoğrafları yazar.

### Metin test seti: `test_verisi/ornek_bildirimler.json`

62 etiketli örnek var: yol, çöp ve su kategorilerinden 12'şer, elektrikten 18 örnek (6'sı Calgary arıza türlerinden uyarlandı), su ve elektriğin birlikte geçtiği 4 örnek (Balat senaryosu) ve 4 kapsam dışı örnek. Ağırlıklı olarak Fatih'te geçiyorlar ve her iki yakayı da kapsıyorlar.

İçlerinde zor durumlar da var: "yağmur" kelimesinin yanlış alarma yol açması, içi su dolu yol çukuru (bu İSKİ'nin değil Yol Bakım'ın işi), yanan konteyner, belirsiz koku, anlamsız metin.

Yeni örnek eklemek için listeye aynı formatta bir kayıt eklemek yeterli:
```json
{"id": "Y13", "metin": "...", "foto": "yol_kaldirim_01.jpg",
 "konum": {"lat": 41.03, "lng": 28.94, "ilce": "Fatih"},
 "beklenen": {"kategori": "yol_kaldirim", "aciliyet": "yuksek", "birimler": ["YOL_BAKIM"]},
 "zorluk": "kolay", "not": ""}
```

### Test fotoğrafları nasıl toplanır

1. Fotoğrafları `test_verisi/fotograflar/` klasörüne koyun. Dosya adı kategoriyle başlasın: `yol_kaldirim_01.jpg`, `su_kanalizasyon_03.jpg`.
2. İlgili örneğin `foto` alanına dosya adını yazın. Fotoğrafı olmayan örnekler sadece metinle test edilir.
3. **Kaynaklar:** Kendi çektiğiniz fotoğraflar en iyisi. Okul ya da yurt çevresindeki çukurlar, çöp konteynerleri ve sokak lambaları için yarım saatlik bir yürüyüş yeterli. Ayrıca lisansı açık görseller kullanılabilir (Wikimedia Commons, Unsplash, Pexels).
4. **Her kategori için en az 3 fotoğraf** toplayın: biri net, biri karanlık/bulanık, biri yanıltıcı. Yanıltıcı fotoğrafa örnek: içi su dolu bir yol çukuru (Yol Bakım) ile taşan bir rögar (İSKİ).
5. **KVKK:** İçinde yüz ya da plaka görünen fotoğrafları test setine koymadan önce bulanıklaştırın veya kırpın.

---

## Dosyalar

```
app/birimler.py       kategori → birim tablosu, güvenlik kuralları
app/veritabani.py     SQLite, tekrar birleştirme, öncelik puanı
app/main.py           API uç noktaları + canlı akış
app/modeller.py       veri formatı (doğrulama)
app/veri_seti_eslemesi.py  veri seti sınıf adları → 4 kategori
panel/index.html      belediye paneli (harita, yoğunluk, canlı liste)
dogruluk_testi.py     AI doğruluk testi (+ karışıklık matrisi)
goruntu_test_seti_olustur.py  veri setinden fotoğraflı test seti
demo_verisi_yukle.py  demo için haritayı doldurur / tek bildirimi canlı gönderir
test_verisi/          etiketli örnekler + fotoğraf klasörü
tests/test_sistem.py  97 birim testi  →  pytest -q
```

## Sunum günü

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000     # 1. sunucuyu başlat
python demo_verisi_yukle.py                         # 2. haritayı doldur
# 3. paneli aç: http://localhost:8000/panel
python demo_verisi_yukle.py --canli X01             # 4. canlı: su birikintisi + kablo → kritik, İSKİ + BEDAŞ'a birden, harita oraya uçar
python demo_verisi_yukle.py --canli Y04             # 5. canlı: yol çökmesi → kritik, İBB Yol Bakım'a
```

Mobil uygulama başka bir cihazdaysa, aynı Wi-Fi'da `http://<bilgisayarın-IP'si>:8000` adresini kullanın.
