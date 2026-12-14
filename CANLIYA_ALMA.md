# ŞehirNabzı'nı kalıcı olarak internete koymak (ücretsiz)

Sonuç: `https://sehir-nabzi-xxxx.onrender.com` gibi **sabit bir adres**. Kimsenin bilgisayarının açık
kalması gerekmez; herkes (arkadaşlar, jüri, telefonlar) aynı adrese girer. Veriler Firestore'da kalıcıdır.

| Parça | Görevi | Ücret |
|---|---|---|
| **Render** | Uygulamayı 7/24 çalıştırır | Ücretsiz, kart gerekmez |
| **Firebase Firestore** | Kullanıcılar, bildirimler, fotoğraflar kalıcı olarak burada | Ücretsiz Spark planı |
| **GitHub** | Kodun durduğu yer (Render buradan alır) | Ücretsiz |

Toplam süre: yaklaşık 20 dakika. Her adımı **kendi hesabınızla** siz yaparsınız.

---

## 1. Firebase anahtarı (5 dk)

`FIRESTORE_KURULUM.md` dosyasındaki 1. adımı yapın: proje oluşturun, Firestore'u **Production mode** ile açın,
**Proje ayarları → Hizmet hesapları → Yeni özel anahtar oluştur** ile `.json` dosyasını indirin.
Bu dosyayı kimseyle paylaşmayın ve GitHub'a koymayın.

## 2. Kodu GitHub'a koyun (5-10 dk)

En kolayı **GitHub Desktop** (https://desktop.github.com):

1. GitHub Desktop → **File → Add local repository** → proje klasörünü seçin
   (`BASLAT.bat`'ın olduğu klasör). "Create a repository" derse oluşturun.
2. Sol altta özet yazın (ör. "ilk sürüm") → **Commit to main** → üstte **Publish repository**.
   İsterseniz "Keep this code private" işaretli kalabilir; Render özel depolarla da çalışır.

`firebase_anahtari.json`, veritabanı, fotoğraflar ve `api_anahtari.txt` `.gitignore` sayesinde **otomatik olarak
dışarıda kalır**. Commit ekranındaki listede bu dosyaları görürseniz durun ve haber verin.

## 3. Render'da yayınlayın (5-10 dk)

1. https://render.com → **Get Started** → **GitHub ile giriş yapın** ve depoya erişim izni verin.
2. Panelde **New + → Blueprint** → GitHub deponuzu seçin. Render, depodaki `render.yaml` dosyasını okur.
3. İki gizli değer sorar:
   - **FIREBASE_ANAHTARI_JSON**: 1. adımda indirdiğiniz `.json` dosyasını Not Defteri ile açın,
     **tamamını** kopyalayıp yapıştırın.
   - **GEMINI_API_KEY**: Gemini anahtarınız (yapay zekâ için; boş bırakılırsa yedek tahmin çalışır).
4. **Apply / Deploy**. İlk kurulum 3-5 dakika sürer. Bitince sayfanın üstünde adres görünür:
   `https://sehir-nabzi-xxxx.onrender.com`

## 4. Açtıktan sonra (2 dk)

1. Adresi açın, `koordinasyon` / `Koordinasyon2026` ile girin, her şeyin geldiğini görün.
2. **Birim hesaplarının şifrelerini değiştirin** (üstteki "Şifre" düğmesi): varsayılan şifreler README'de yazılı
   ve depo herkese açık olabilir. Yeni şifreler Firestore'da kalıcıdır.
3. Adresi takıma ve jüriye verin. Bu adres **değişmez**.

---

## Bilmeniz gerekenler

- **Uyku:** Render'ın ücretsiz servisi 15 dakika istek almazsa uyur. Uygulama kendini 10 dakikada bir
  yokladığı için uyumaz; ayda 750 ücretsiz saat tek bir servisin bütün ayına yeter. Yine de uyuduysa
  ilk açılış yaklaşık 1 dakika sürer, sonra normal hızına döner. Sunumdan birkaç dakika önce adresi bir kez açın.
- **Kalıcılık:** Render'ın diski geçicidir (her yeniden başlatmada silinir). Bu yüzden veriler Firestore'dadır;
  sunucu yeniden başladığında her şey Firestore'dan geri yüklenir. **Firebase anahtarını girmezseniz** uygulama
  çalışır ama veriler her yeniden başlatmada sıfırlanır (Render kayıtlarında uyarı görünür).
- **Mevcut verileriniz:** Firestore'a ilk bağlanan kopya merkez olur. Bilgisayarınızdaki bildirimlerin buluta
  taşınmasını istiyorsanız, Render'dan **önce** `firebase_anahtari.json`'ı proje klasörüne koyup `BASLAT.bat`'ı
  bir kez çalıştırın ("bu bilgisayardaki veriler merkeze yüklendi" yazar). İstemezseniz Render örnek verilerle başlar.
- **Güncelleme:** Kodu değiştirip GitHub Desktop'ta Commit → Push yaptığınızda Render kendiliğinden yeniden yayınlar.
  Veriler Firestore'da olduğu için kaybolmaz.
- **Kayıtlar:** Render panelinde servis → **Logs**: hatalar ve "VERİTABANI: Firestore" satırı burada görünür.
- **Canlı güncelleme:** Render'da paneller anlık (canlı akış) güncellenir; bağlantı kopsa da birkaç saniyede bir
  kendiliğinden yenilenir.
