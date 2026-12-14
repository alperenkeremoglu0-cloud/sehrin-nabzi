# Şehir Nabzı · Mobil uygulama rehberi

Vatandaşın telefonundan sorun bildirdiği uygulama. Telefona kurulabilen bir web uygulamasıdır (PWA): mağazadan
indirilmez, adres açılıp **ana ekrana eklenir** ve uygulama gibi tam ekran açılır. Aynı sunucuyu ve aynı `/api/`
uçlarını kullanır; sunucuya yalnızca `/m` adresleri eklendi (`mobil.py`). Birim ve koordinasyon panelleri
bilgisayar sürümünde kalır (`/`).

- **Adres:** https://sehir-nabzi.onrender.com/m
- **Telefona ekleme:** Android Chrome'da uygulamadaki "Telefonuna ekle" bandı ya da menü → *Uygulamayı yükle*.
  iPhone'da Safari → Paylaş → *Ana Ekrana Ekle*.
- **Demo hesabı:** `demo.vatandas`

## Ekranlar ve sahipleri

Çakışma olmasın diye **herkes yalnızca kendi ekranının iki dosyasını** değiştirir.

| Dosya | Ne yapar | Kim |
|---|---|---|
| `static/mobil/ekranlar/bildir.js` + `bildir.css` | Sorun bildir: fotoğraf (telefonda küçültülür), konum, açıklama, tür, yapay zekâ sonucu | Alperen |
| `static/mobil/ekranlar/yakinimda.js` + `yakinimda.css` | Yakınımda: çevredeki açık bildirimler, "Ben de gördüm, destekle" | Barış |
| `static/mobil/ekranlar/bildirimlerim.js` + `bildirimlerim.css` | Bildirimlerim: gönderilenler, süreç, iptal | 3. arkadaşımız |
| `static/mobil/temel.js` + `temel.css` | Ortak kod: giriş/üye olma, alt sekmeler, `SN` yardımcıları | Alperen |
| `static/mobil/index.html`, `manifest.webmanifest`, `sw.js`, `simge/` | Sayfa iskeleti, telefona ekleme, çevrimdışı açılış | Alperen |
| `mobil.py` | `/m`, `/m/manifest.webmanifest`, `/m/sw.js` adresleri | Alperen |
| `testler/test_mobil.py` | Mobil testleri | Alperen |

Yakınımda ve Bildirimlerim şu an **çalışan başlangıç sürümleridir**; sahipleri üzerine ekler. Dosyaların en
üstünde neler eklenebileceği yazıyor (ör. Yakınımda'ya harita görünümü, Bildirimlerim'e canlı güncelleme).

## Kurallar

1. Yalnızca kendi ekranının `.js` ve `.css` dosyasını değiştir. Ortak bir şeye (yeni yardımcı, ikon, sunucu ucu,
   yeni ekran) ihtiyacın olursa Alperen'e söyle.
2. `innerHTML` yok. Ekranı `SN.h(...)` ile kur; kullanıcıdan gelen yazılar böylece hep düz metin olur (XSS'e karşı).
3. Satır içi kod yok (`onclick="..."`, `<script>...</script>`): sunucunun güvenlik kuralı (CSP) izin vermez.
   Olayları `SN.h("button", { onclick: fn }, ...)` ile bağla.
4. Sunucu isteklerini `SN.api(...)` ile yap: güvenlik anahtarını (CSRF) ve oturum bitişini kendisi yönetir.
5. Değişiklikten sonra `python -m pytest -q testler` → hepsi geçmeli.
6. GitHub: önce `git pull`, sonra test, sonra gönder. `main`'e giden her değişiklik birkaç dakikada canlıya çıkar.

## Nasıl denenir

- **Bilgisayarda (en kolayı):** `BASLAT_YEREL.bat` → Chrome'da http://127.0.0.1:8000/m → F12 → telefon simgesi
  (Ctrl+Shift+M) ile telefon görünümü. Konumu denemek için F12 → ⋮ → More tools → *Sensors* → *Location*.
- **Telefonda (canlı):** GitHub'a gönderdikten birkaç dakika sonra https://sehir-nabzi.onrender.com/m
- **Aynı Wi-Fi'daki telefonla:** `SUNUCU_PAYLAS.bat` → telefonda `http://<bilgisayarın IP adresi>:8000/m`.
  Bu adres https olmadığı için telefon konum vermez; konum haritadan seçilir.

## Ekran şablonu

```js
"use strict";
(function () {
  const { h, ic } = SN;

  SN.ekranEkle({
    ad: "ornek",              // adres: /m/#ornek (benzersiz, küçük harf)
    baslik: "Örnek ekran",    // ekranın başlığı
    sekme: "Örnek",           // alt sekmedeki kısa ad (yoksa baslik kullanılır)
    aciklama: "Bir cümle.",   // başlığın altındaki açıklama (isteğe bağlı)
    ikon: "info",             // sekme ikonu: temel.js içindeki IKON listesinden
    sira: 4,                  // sekme sırası
    ciz(kutu) {               // ekran ilk açıldığında BİR KEZ çalışır
      kutu.append(h("div", { class: "kart" }, h("p", {}, "Merhaba")));
    },
    gosterildi(kutu) {},      // sekmeye HER gelindiğinde (ör. listeyi yenilemek için) — isteğe bağlı
    gizlendi(kutu) {},        // sekmeden çıkınca (ör. zamanlayıcıyı durdurmak için) — isteğe bağlı
  });
})();
```

Sekme değişince ekran silinmez, yazılanlar kaybolmaz. Hata fırlatırsan temel kod ekranda "Tekrar dene" düğmesiyle
gösterir.

## `SN` yardımcıları

| Yardımcı | Ne işe yarar |
|---|---|
| `SN.h(etiket, özellikler, ...çocuklar)` | Öğe oluşturur. `{ class, style, onclick: fn, ... }`; çocuklar yazı ya da öğe |
| `SN.ic(ad, boyut)` | İkon (`camera`, `pin`, `inbox`, `check`, `alert`, `info`, `refresh`, `thumbs`, …) |
| `await SN.api(yol, { method, body, form })` | Sunucu isteği; hata olursa `err.message` kullanıcıya gösterilebilir |
| `SN.toast(mesaj, "ok" / "hata")` | Kısa bildirim |
| `SN.uyari("hata"/"bilgi"/"basari"/"dikkat", ...içerik)` | Renkli uyarı kutusu |
| `SN.yukleniyor(metin)`, `SN.bos({ ikon, baslik, metin, dugme })` | Yükleniyor / boş liste görünümü |
| `SN.hataGoster(kutu, err, tekrarDeneFn)` | Kutuyu hata mesajı + "Tekrar dene" ile değiştirir |
| `SN.pencere([...öğeler])`, `await SN.onay(baslik, metin, { evet, tehlike })` | Alttan açılan pencere, onay sorusu |
| `SN.git("bildirimlerim")` | Başka ekrana geç |
| `SN.ben()`, `SN.sab()` | Giriş yapan kişi; sunucu sabitleri (`/api/sabitler`: ilçeler, aciliyet renkleri, …) |
| `SN.durumEtiketi(d)`, `SN.durumAdi(d)`, `SN.acikMi(d)` | Durum etiketi ("Yeni" ekranda "Beklemede") |
| `SN.aciliyetRozeti(n)`, `SN.aciliyetBilgi(n)` | Aciliyet rozeti; `{ renk, etiket, kisa }` |
| `SN.kategoriIkonu(kategori)`, `SN.fotoUrl(ad)` | Sorun türü ikonu; bildirim fotoğrafının adresi |
| `SN.zaman(iso)`, `SN.mesafeYaz(m)` | "5 dk önce"; "350 m" / "1,2 km" |
| `await SN.konumAl()` | Telefonun konumu `{ lat, lng, dogruluk }`; izin yoksa anlaşılır mesajla hata |
| `SN.istanbuldaMi(lat, lng)`, `SN.karadaMi(lat, lng)`, `SN.enYakinIlce(lat, lng)` | Konum kontrolleri (`karadaMi`: denizde mi? Denizdeki nokta seçilemez, sunucu da reddeder) |
| `SN.harita(kutu, { merkez, zoom })`, `SN.pinIkonu()` | Leaflet haritası (OpenStreetMap), mavi iğne |

## Vatandaşın kullanabildiği sunucu uçları

| Uç | Ne döner |
|---|---|
| `POST /api/bildirim` (form: metin, ilce, kategoriler, etiketler, enlem, boylam, foto) | Yapay zekâ sonucu: aciliyet, birimler, gerekçe, takip no |
| `GET /api/bildirimlerim` | Kendi bildirimlerim |
| `POST /api/bildirim/<id>/iptal` | "Beklemede" bildirimi iptal |
| `GET /api/yakindaki?enlem=&boylam=` | Yakındaki en fazla 5 açık bildirim |
| `POST /api/bildirim/<id>/destek` | Desteklenen bildirimin yeni destek sayısı |
| `GET /api/akis` | Canlı olaylar (EventSource): kendi bildiriminin durumu değişince |
| `GET /api/foto/<ad>` | Bildirim fotoğrafı (yalnızca görmeye yetkili olana) |

## Arkadaşının Claude'una verebileceği mesaj

```
Şehir Nabzı projesinde mobil uygulamanın "<EKRANIN ADI>" ekranı bende. Önce MOBIL_REHBER.md'yi ve
static/mobil/temel.js'i oku. Yalnızca static/mobil/ekranlar/<dosya>.js ve <dosya>.css dosyalarını değiştir,
başka dosyaya dokunma. innerHTML kullanma; arayüzü SN.h ile kur, sunucu isteklerini SN.api ile yap.
Yapmak istediğim: <buraya yaz>.
Bitirince python -m pytest -q testler çalıştır; hepsi geçmeli.
```
