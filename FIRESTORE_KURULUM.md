# Firestore kurulumu (merkezi veritabanı)

Firestore açıkken **tüm bilgisayarlar aynı veritabanını kullanır**: farklı ağlarda olsalar bile bir
bilgisayardan yapılan bildirim diğerindeki birim paneline canlı düşer, şifre değişikliği her yerde geçerli olur.
Firebase'in ücretsiz **Spark** planı yeterlidir (kart gerekmez).

Anahtar dosyası yoksa uygulama eskisi gibi yerel veritabanıyla çalışır; demo hiçbir durumda çökmez.

## 1. Firebase projesi (bir kez, tek kişi yapar)

1. https://console.firebase.google.com adresine Google hesabınızla girin, **Proje oluştur / Add project**.
   Proje adı ör. `sehir-nabzi`. Google Analytics'i kapatabilirsiniz.
2. Sol menü **Build → Firestore Database → Create database**.
   - Konum: Avrupa (ör. `europe-west`) seçin.
   - **Production mode (üretim modu)** seçin. Bu mod dışarıdan erişimi kapatır; uygulama sunucusu
     anahtarla eriştiği için kural yazmanız gerekmez.
3. Sol üstte dişli → **Proje ayarları → Hizmet hesapları (Service accounts)** →
   **Yeni özel anahtar oluştur (Generate new private key)**. Bir `.json` dosyası iner.

## 2. Anahtarı yerleştirin

İnen dosyayı proje klasörüne (`BASLAT.bat` ile aynı yere) **`firebase_anahtari.json`** adıyla koyun.

- Bu dosya projenize tam erişim verir: **GitHub'a koymayın, sohbete yapıştırmayın.**
  (`.gitignore` içinde, otomatik olarak dışarıda tutulur.)
- Sunucu olarak çalışacak her bilgisayara aynı dosyayı USB ile ya da elden kopyalayın.
- Sadece tarayıcıdan bağlanan bilgisayar ve telefonlara bu dosya gerekmez.

## 3. Başlatın

`BASLAT.bat` (ya da `SUNUCU_PAYLAS.bat`). Siyah pencerede şunu görmelisiniz:

```
VERİTABANI: Firestore (proje: sehir-nabzi-xxxx) — tüm bilgisayarlar aynı verileri görür.
```

- **İlk açan bilgisayar:** kendi veritabanındaki tüm kayıtlar Firestore'a yüklenir (merkez olur).
- **Sonra açan bilgisayarlar:** yerel veriler `sehir_nabzi_yedek_TARİH.db` dosyasına yedeklenir, merkezdeki
  veriler indirilir.
- Panel başlığında turuncu **Firestore** rozeti görünür.
- Firebase konsolunda **Firestore Database** sayfasında `bildirimler`, `kullanicilar` gibi koleksiyonları
  canlı izleyebilirsiniz (jüriye göstermek için iyi bir ekran).

## Nasıl çalışır?

| Konu | Açıklama |
|---|---|
| Merkezi veri | Kullanıcılar (şifreler PBKDF2 özetiyle), bildirimler, birim atamaları, destekler, ayarlar, fotoğraflar Firestore'da |
| Yerel kopya | Her bilgisayardaki `sehir_nabzi.db` hızlı önbellektir; sorgular burada çalışır, Firestore okuma kotası harcanmaz |
| Senkron | Yerel her değişiklik anında Firestore'a gider; Firestore'daki her değişiklik canlı dinleyiciyle yerele işlenir |
| Numaralar | Bildirim/kullanıcı numaraları Firestore sayacından alınır; iki bilgisayar aynı numarayı veremez |
| Canlı bildirim | "Yeni bildirim", "durum güncellendi", "iptal" olayları diğer bilgisayarlardaki panellere de iletilir |
| Fotoğraflar | Firestore'a da yazılır (en fazla ~900 KB, gerekirse küçültülür); başka bilgisayar ilk açtığında indirir |
| İnternet kesilirse | Değişiklikler sırada bekler, bağlantı gelince gönderilir. Açılışta 20 sn içinde Firestore'a ulaşılamazsa uygulama yerel modda açılır |
| Giriş | Hesaplar ve şifre özetleri merkezde; giriş kontrolünü ve oturumları uygulama sunucusu yapar |

## Sorun giderme

| Mesaj | Çözüm |
|---|---|
| `firebase_anahtari.json bulunamadı` | Dosya adını ve yerini kontrol edin (uzantı `.json.json` olmasın) |
| `firebase-admin kurulu değil` | `python -m pip install firebase-admin` |
| `Firestore'a ulaşılamadı` | İnternet bağlantısını kontrol edin; Firestore veritabanını 1. adımda oluşturduğunuzdan emin olun |
| `PERMISSION_DENIED` | Anahtar başka bir projeye ait olabilir; 1.3 adımını bu proje için tekrarlayın |

Sıfırdan başlamak isterseniz: Firebase konsolunda koleksiyonları silin, `sehir_nabzi.db`'yi silip uygulamayı açın.
