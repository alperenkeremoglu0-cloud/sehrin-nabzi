/* ============================================================
   Şehir Nabzı mobil · service worker (Alperen)
   Telefonun uygulamayı "ana ekrana ekle" ile kurabilmesi ve internet kısa süre gidince de açılabilmesi için.
   Strateji: ÖNCE AĞ (her zaman en güncel sürüm), ağ yoksa son kaydedilen kopya.
   /api/ istekleri (bildirimler, oturum) hiçbir zaman saklanmaz.
   Bu dosya /m/sw.js adresinden sunulur (mobil.py): /m/ altındaki sayfaları yönetebilmesi için.
   ============================================================ */
const SURUM = "sn-mobil-m2";  // temel.js içindeki SURUM ile birlikte artırın
const KABUK = [
  "/m/",
  "/static/mobil/temel.css",
  "/static/mobil/temel.js",
  "/static/mobil/ekranlar/bildir.js",
  "/static/mobil/ekranlar/bildir.css",
  "/static/mobil/ekranlar/yakinimda.js",
  "/static/mobil/ekranlar/yakinimda.css",
  "/static/mobil/ekranlar/bildirimlerim.js",
  "/static/mobil/ekranlar/bildirimlerim.css",
  "/static/vendor/leaflet.js",
  "/static/vendor/leaflet.css",
  "/static/mobil/simge/simge-192.png",
  "/static/img/kurum-logo.png",
  "/static/veri/istanbul-kara.json",
];

self.addEventListener("install", (olay) => {
  olay.waitUntil(caches.open(SURUM).then((c) => c.addAll(KABUK)).catch(() => { /* kopya alınamazsa uygulama yine çalışır */ }));
  self.skipWaiting();
});

self.addEventListener("activate", (olay) => {
  olay.waitUntil(caches.keys()
    .then((adlar) => Promise.all(adlar.filter((a) => a.startsWith("sn-mobil-") && a !== SURUM).map((a) => caches.delete(a))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (olay) => {
  const istek = olay.request;
  if (istek.method !== "GET") return;
  const adres = new URL(istek.url);
  if (adres.origin !== self.location.origin) return;     // harita karoları vb.: tarayıcı kendisi yönetir
  if (adres.pathname.startsWith("/api/")) return;        // veriler hiçbir zaman saklanmaz
  const uygulamanin = adres.pathname.startsWith("/m/") || adres.pathname.startsWith("/static/mobil/")
    || adres.pathname.startsWith("/static/vendor/") || adres.pathname.startsWith("/static/img/") || adres.pathname === "/static/favicon.svg";
  if (!uygulamanin) return;
  olay.respondWith(
    fetch(istek)
      .then((yanit) => {
        if (yanit.ok) {
          const kopya = yanit.clone();
          caches.open(SURUM).then((c) => c.put(istek, kopya)).catch(() => {});
        }
        return yanit;
      })
      .catch(() => caches.match(istek, { ignoreSearch: true })
        .then((kayitli) => kayitli || (istek.mode === "navigate" ? caches.match("/m/") : Response.error())))
  );
});
