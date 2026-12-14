# Şehir Nabzı · Ekip arkadaşı için kurulum ve çalışma rehberi

Canlı site: **https://sehir-nabzi.onrender.com**
Kod: GitHub `erenbaris838/sehir-nabzi` (gizli depo)

## 1. Bilgisayarında çalıştırma (5 dakika)
1. **Python 3.12** kurulu olsun. Yoksa python.org'dan kur ve kurulumda "Add Python to PATH" kutusunu işaretle.
2. Bu zip'i bir klasöre çıkar.
3. `BASLAT_YEREL.bat` dosyasına çift tıkla. Gerekli paketler ilk açılışta kendiliğinden kurulur.
4. Tarayıcıda **http://127.0.0.1:8000** açılır.

Bilgisayarındaki bu kopya kendi küçük veritabanını (SQLite) kullanır, canlı siteye dokunmaz. Gönül rahatlığıyla dene.
Gemini anahtarı olmadan da çalışır: yapay zekâ yerine kural tabanlı yedek sınıflandırıcı devreye girer.

Demo hesaplar (yerelde ve canlıda aynı):

| Hesap | Kullanıcı adı | Şifre |
|---|---|---|
| Koordinasyon (tüm birimler) | `koordinasyon` | `Koordinasyon2026` |
| İBB Yol Bakım | `yolbakim` | `YolBakim2026` |
| İSTAÇ | `istac` | `Istac2026` |
| İSKİ | `iski` | `Iski2026` |
| BEDAŞ | `bedas` | `Bedas2026` |
| AYEDAŞ | `ayedas` | `Ayedas2026` |
| Beyaz Masa | `beyazmasa` | `BeyazMasa2026` |
| Demo vatandaş | `demo.vatandas` | `Vatandas2026` |

## 2. Kendi Claude'unla ekleme yapma
- **Claude Code** kullanıyorsan: klasörü aç. `CLAUDE.md` dosyası otomatik okunur, projenin kurallarını oradan öğrenir.
- **claude.ai sohbeti** kullanıyorsan: zip'i yükle ve ilk mesajında *"Önce CLAUDE.md dosyasını oku, kurallara uy"* yaz.
- Her değişiklikten sonra testleri çalıştır (Claude'a "testleri çalıştır" demen yeter):
  `python -m pytest -q testler`
- Değişikliği tarayıcıda da dene: `BASLAT_YEREL.bat` ile aç, ilgili ekranı kontrol et.

## 3. Değişikliği canlı siteye alma
Canlı site GitHub'daki koddan çalışır. GitHub'a giden her değişiklik birkaç dakika içinde siteye kendiliğinden yansır.

- **En kolay yol:** Barış seni depoya ekler: GitHub'da depo → *Settings* → *Collaborators* → *Add people*.
  Sonra değişikliğini GitHub'a gönderirsin (Claude Code bunu senin için yapabilir).
- **Alternatif:** Değiştirdiğin dosyaları Barış'a gönder, o yüklesin.
- Aynı anda iki kişi aynı dosyayı (özellikle `static/app.js`) değiştirmesin, yoksa değişiklikler çakışır. Başlamadan önce haberleşin.
- GitHub'a göndermeden önce testlerin geçtiğinden emin ol, çünkü hatalı kod da canlıya çıkar.

## 4. Yapılmaması gerekenler
- **Gizli anahtarları** (Firebase anahtar dosyası, Gemini API anahtarı) koda yazma, GitHub'a yükleme, kimseyle paylaşma.
  Canlı sitedeki anahtarlar Render panelinde saklanıyor, koda gerek yok.
- `ai.py` dosyasını ve `yapay_zeka/` klasörünü değiştirmeden önce Alperen'e sor (yapay zekâ modülü onun).
- Canlı sitede demo hesapların şifrelerini değiştirme. Jüri bu şifrelerle deneyecek.
- Sadece ücretsiz servis ve kütüphane kullan (hackathon kuralı).

## 5. Sürüm 8.4'te değişenler
- **Fotoğraf zorunlu:** Fotoğraf seçilmeden "Bildirimi gönder" butonu kilitli ve soluk görünür. Kilitli butona tıklanırsa
  uyarı çıkar. API de fotoğrafsız isteği `400` ile reddeder.
- **Kategori sınırı kaldırıldı:** Vatandaş istediği kadar kategori seçebilir, gerekirse hepsini.
- **Birim paneline sıralama eklendi:** Öncelik puanı (varsayılan), tarih (en yeni / en eski), aciliyet (5 → 1).
  Seçim, sayfa yenilense de korunur.
- **İBB logosu:** Başlığın solunda büyük, beyaz kurum bloğu. Geniş ekranlarda (1760 px ve üstü) sol boşlukta kurumsal İBB şeridi.
