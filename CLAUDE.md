# Şehir Nabzı · Claude için proje notları

Bu dosya, projede çalışan Claude'a (veya başka bir yapay zekâ asistanına) bağlam verir.
Kod tabanı Türkçe: değişken, fonksiyon, yorum ve arayüz metinleri Türkçe yazılır.

## Ne yapıyor
İBB "Şehrin Geleceğini Kodla" Yapay Zekâ Hackathonu projesi. Tema: Vatandaş Bildirimi ve Önceliklendirme.
Vatandaş fotoğraflı sorun bildirir, yapay zekâ (Gemini) kategori ve aciliyeti belirler, bildirim ilgili belediye
birimine (İBB Yol Bakım, İSTAÇ, İSKİ, BEDAŞ, AYEDAŞ, Beyaz Masa) yönlendirilir ve birim panelinde öncelik puanına göre sıralanır.

## Yapı
- `server.py`: FastAPI uygulaması, tüm `/api/...` uçları, oturum, CSRF, hız sınırı. `SURUM` sabiti burada.
- `db.py`: SQLite (yerel kopya), tablolar, öncelik puanı, tekrar birleştirme, şifre işlemleri.
- `bulut.py`: Firestore eşitleme (merkezi veritabanı). SQLite tetikleyicileri değişiklikleri kuyruğa yazar, arka planda Firestore'a gider.
- `sabitler.py`: kategoriler, birimler, ilçeler, sınırlar (fotoğraf zorunlu, kategori sınırı, durumlar, demo hesaplar).
- `guvenlik.py`: girdi temizleme, fotoğraf yeniden kodlama, EXIF silme, yüz bulanıklaştırma (OpenCV 4.x, `<5` sabit).
- `ai.py`: yapay zekâ köprüsü. **Değiştirme.** Asıl model kodu `yapay_zeka/` içinde (Alperen'in modülü, değiştirmeden önce ona sor).
- `app/`, `yonlendirme.py`: yönlendirme motoru (kategori → birim kuralları).
- `static/index.html`, `static/app.js`, `static/app.css`: tek sayfalık arayüz (framework yok, vanilla JS, harita için Leaflet).
- `static/mobil/` + `mobil.py`: telefon uygulaması (vatandaş, PWA, `/m`). Ortak kod `static/mobil/temel.js` (Alperen); her ekran `static/mobil/ekranlar/` içinde kendi `.js` + `.css` dosyasında ve **yalnızca sahibi değiştirir**. Sahipler, kurallar ve `SN` yardımcıları: `MOBIL_REHBER.md`.
- `calistir.py`: başlatıcı. `--bulut-sunucu` modu Render'da kullanılır. `render.yaml`: Render ayarı.
- `testler/`: pytest testleri (`python -m pytest -q testler`).

## Kurallar
- Arayüzde `innerHTML` kullanma. DOM, `app.js` içindeki `h(etiket, özellikler, ...çocuklar)` yardımcısıyla kurulur.
- CSP `script-src 'self'`: satır içi `onclick="..."`, satır içi `<script>` çalışmaz. Olayları JS'te bağla.
- Arayüz metinleri Türkçe ve kibar. Hata mesajları kullanıcıya ne yapacağını söylemeli.
- Sürüm değiştiğinde üç yer birlikte güncellenir: `server.py` içindeki `SURUM`, `static/app.js` içindeki `SURUM`,
  `static/index.html` içindeki `?v=` (tarayıcı önbelleği için).
- Veri değiştiren her API isteği `X-CSRF-Token` başlığı ister (arayüzdeki `api()` yardımcısı bunu otomatik ekler).
- Gizli bilgi asla koda veya depoya girmez: `GEMINI_API_KEY` ve `FIREBASE_ANAHTARI_JSON` yalnızca ortam değişkeni,
  `firebase_anahtari.json` dosyası `.gitignore`'da. Kodda anahtar görürsen sil ve haber ver.
- Yalnızca ücretsiz servis ve kütüphane kullan (hackathon kuralı). Yeni bir kütüphane eklersen lisansını README'ye yaz.
- Her değişiklikten sonra testleri çalıştır. Yeni özellik için `testler/` altına test ekle.

## Çalıştırma
- Yerel: `python calistir.py` (Windows'ta `BASLAT_YEREL.bat`) → http://127.0.0.1:8000. Firebase anahtarı yoksa yerel SQLite
  ile çalışır. Gemini anahtarı yoksa kural tabanlı yedek sınıflandırıcı devreye girer. Geliştirme için ikisi de gerekmez.
- Canlı: GitHub `main` dalına gönderilen her değişiklik Render'da otomatik yayınlanır (https://sehir-nabzi.onrender.com).
  Bu yüzden `main`'e göndermeden önce testlerin geçtiğinden emin ol.
