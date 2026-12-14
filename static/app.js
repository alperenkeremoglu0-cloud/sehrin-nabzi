/* Şehrin Nabzı · arayüz
 * Güvenlik: Kullanıcıdan gelen hiçbir metin innerHTML ile basılmaz. Tüm DOM, h() yardımcısıyla
 * textContent kullanılarak üretilir. Veri değiştiren her istek X-CSRF-Token başlığı taşır.
 */
"use strict";

const SURUM = "8.5";

// replaceChildren'a koşullu (null/false) öğe verildiğinde "null" yazısı çıkmasın
const _yerlestir = Element.prototype.replaceChildren;
Element.prototype.replaceChildren = function (...k) {
  return _yerlestir.apply(this, k.flat().filter((x) => x !== null && x !== undefined && x !== false));
};
const S = { me: null, csrf: null, sab: null };
const $app = document.getElementById("app");

/* ================================================================
   Yardımcılar
   ================================================================ */
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "style") el.style.cssText = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

// Lucide standardında ince çizgili vektör ikonlar
const ICON = {
  key: "M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4",
  ban: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM4.93 4.93l14.14 14.14",
  xCircle: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM15 9l-6 6M9 9l6 6",
  eye: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  inbox: "M22 12h-6l-2 3h-4l-2-3H2M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z",
  alert: "m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3zM12 9v4M12 17h.01",
  clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 6v6l4 2",
  checkCircle: "M22 11.08V12a10 10 0 1 1-5.93-9.14M22 4 12 14.01l-3-3",
  check: "M20 6 9 17l-5-5",
  pin: "M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0zM12 13a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  target: "M12 2v3M12 19v3M2 12h3M19 12h3M12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10z",
  camera: "M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3zM12 16a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  image: "M3 5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM21 15l-5-5L5 21M9 11a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
  imageOff: "M2 2l20 20M10.41 10.41a2 2 0 1 1-2.83-2.82M13.5 13.5 6 21M18 12l3 3M3.59 3.59A1.99 1.99 0 0 0 3 5v14a2 2 0 0 0 2 2h14c.55 0 1.05-.22 1.41-.59M21 15V5a2 2 0 0 0-2-2H9",
  send: "M22 2 11 13M22 2l-7 20-4-9-9-4z",
  arrow: "M5 12h14M12 5l7 7-7 7",
  out: "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9",
  layers: "m12 2 10 5-10 5L2 7zM2 17l10 5 10-5M2 12l10 5 10-5",
  maximize: "M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3",
  minimize: "M8 3v3a2 2 0 0 1-2 2H3M21 8h-3a2 2 0 0 1-2-2V3M3 16h3a2 2 0 0 1 2 2v3M16 21v-3a2 2 0 0 1 2-2h3",
  x: "M18 6 6 18M6 6l12 12",
  ai: "M12 3v2M12 19v2M5 12H3M21 12h-2M7 7 5.5 5.5M18.5 18.5 17 17M7 17l-1.5 1.5M18.5 5.5 17 7M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  building: "M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18zM6 12H4a2 2 0 0 0-2 2v8h4M18 9h2a2 2 0 0 1 2 2v11h-4M10 6h4M10 10h4M10 14h4M10 18h4",
  route: "M6 19a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM9 16h6a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h2",
  thumbs: "M7 10v12M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88z",
  refresh: "M21 12a9 9 0 1 1-2.64-6.36L21 8M21 3v5h-5",
  info: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 16v-4M12 8h.01",
  zoom: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.35-4.35M11 8v6M8 11h6",
  tag: "M12.59 2.59A2 2 0 0 0 11.17 2H4a2 2 0 0 0-2 2v7.17a2 2 0 0 0 .59 1.42l8.7 8.7a2.43 2.43 0 0 0 3.42 0l6.58-6.58a2.43 2.43 0 0 0 0-3.42zM7.5 8a.5.5 0 1 0 0-1 .5.5 0 0 0 0 1z",
  users: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75",
  pulse: "M2 13h4l2.5-6 4 12 3-8.5 1.5 3h5",
  siren: "M7 18v-6a5 5 0 1 1 10 0v6M5 21a1 1 0 0 1-1-1v-1a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v1a1 1 0 0 1-1 1zM21 12h1M18.5 4.5 18 5M2 12h1M12 2v1M4.93 4.93l.71.71",
  shield: "M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z",
  copy: "M8 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2h-2M9 3h6v4H9z",
  lock: "M5 11h14a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2zM7 11V7a5 5 0 0 1 10 0v4",
  sort: "m21 16-4 4-4-4M17 20V4M3 8l4-4 4 4M7 4v16",
};
function ic(ad, size = 18, sw = 1.9) {
  const ns = "http://www.w3.org/2000/svg";
  const s = document.createElementNS(ns, "svg");
  for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", width: size, height: size, fill: "none", stroke: "currentColor",
    "stroke-width": sw, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" })) s.setAttribute(k, v);
  const p = document.createElementNS(ns, "path"); p.setAttribute("d", ICON[ad]); s.append(p);
  return s;
}

async function api(yol, { method = "GET", body, form } = {}, tekrar = false) {
  const opt = { method, headers: {}, credentials: "same-origin" };
  if (method !== "GET") opt.headers["X-CSRF-Token"] = S.csrf || "";
  if (form) opt.body = form;
  else if (body !== undefined) { opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  const r = await fetch(yol, opt);
  let veri = null;
  try { veri = await r.json(); } catch { /* boş yanıt */ }
  // Başka sekmede yeniden giriş yapıldıysa bu sekmenin güvenlik anahtarı eskir: tazele, isteği bir kez tekrarla
  if (r.status === 403 && !tekrar && method !== "GET" && r.headers.get("X-Hata-Kodu") === "csrf") {
    const ben = await fetch("/api/ben", { credentials: "same-origin" }).then((x) => x.json()).catch(() => null);
    if (ben && ben.kullanici && S.me && ben.kullanici.kullanici_adi === S.me.kullanici_adi) {
      S.csrf = ben.csrf;
      return api(yol, { method, body, form }, true);
    }
    S.me = ben && ben.kullanici ? ben.kullanici : null;
    S.csrf = ben && ben.csrf;
    toast(S.me ? "Bu tarayıcıda başka bir hesapla giriş yapılmış; sayfa o hesapla açıldı." : "Oturumunuz sona erdi. Lütfen tekrar giriş yapın.", "err");
    route();
    throw new Error("Oturum değişti. Lütfen işlemi tekrar yapın.");
  }
  if (r.status === 401 && S.me) { S.me = null; toast("Oturumunuz sona erdi. Lütfen tekrar giriş yapın.", "err"); route(); }
  if (!r.ok) {
    let mesaj = (veri && veri.hata) || "Bir hata oluştu.";
    if (veri && Array.isArray(veri.detail)) mesaj = "Girdiğiniz bilgilerden biri eksik, çok uzun veya geçersiz.";
    throw new Error(typeof mesaj === "string" ? mesaj : "Bir hata oluştu.");
  }
  return veri;
}

function toast(mesaj, tur = "") {
  const t = h("div", { class: `toast ${tur}` }, mesaj);
  document.getElementById("toasts").append(t);
  setTimeout(() => t.remove(), 4200);
}

const urg = (n) => S.sab.aciliyet[String(n)];
const badge = (n) => h("span", { class: `badge u${n}` }, urg(n).etiket);
const statusCls = { "Yeni": "yeni", "İşlemde": "islemde", "Çözüldü": "cozuldu", "Reddedildi": "reddedildi", "İptal Edildi": "iptal" };
const durumAd = (d) => (S.sab.durum_etiket || {})[d] || d;   // "Yeni" ekranda "Beklemede"
const acikMi = (b) => S.sab.acik_durumlar.includes(b.durum);
// İnternet linki (Cloudflare ücretsiz tüneli) canlı akışı (SSE) taşımaz: orada paneller düzenli aralıkla yenilenir
const TUNEL = location.hostname.endsWith(".trycloudflare.com");
const YOKLAMA_MS = 8000;
const statusTag = (d) => h("span", { class: `status ${statusCls[d] || ""}` }, durumAd(d));

/* Modal pencere (onay, şifre değiştirme). Esc veya arka plana tıklama kapatır. */
function modal(baslik, icerik, { genislik = 440 } = {}) {
  const kutu = h("div", { class: "modal", role: "dialog", "aria-modal": "true", style: `width:min(${genislik}px, 100%)` });
  const arka = h("div", { class: "modal-bg" }, kutu);
  const kapat = () => { arka.remove(); document.removeEventListener("keydown", esc); };
  const esc = (e) => { if (e.key === "Escape") kapat(); };
  kutu.append(h("div", { class: "modal-head" }, h("h3", {}, baslik),
    h("button", { class: "icon-btn", type: "button", onclick: kapat, "aria-label": "Kapat" }, ic("x", 18))), icerik);
  arka.addEventListener("mousedown", (e) => { if (e.target === arka) kapat(); });
  document.addEventListener("keydown", esc);
  document.body.append(arka);
  setTimeout(() => { const ilk = kutu.querySelector("input, textarea, .btn-primary, .btn-danger"); if (ilk) ilk.focus(); }, 30);
  return kapat;
}

function onayIste(baslik, mesaj, { evet = "Evet", tehlike = false } = {}) {
  return new Promise((sonuc) => {
    let cevap = false;
    const evetBtn = h("button", { class: `btn ${tehlike ? "btn-danger" : "btn-primary"}`, type: "button" }, evet);
    const hayir = h("button", { class: "btn btn-ghost", type: "button" }, "Vazgeç");
    const kapat = modal(baslik, h("div", {}, h("p", { class: "modal-text" }, mesaj), h("div", { class: "modal-foot" }, hayir, evetBtn)));
    const bitir = (v) => { cevap = v; kapat(); };
    evetBtn.addEventListener("click", () => bitir(true));
    hayir.addEventListener("click", () => bitir(false));
    const gozle = new MutationObserver(() => { if (!document.body.contains(evetBtn)) { gozle.disconnect(); sonuc(cevap); } });
    gozle.observe(document.body, { childList: true });
  });
}

function sifreDegistir() {
  const hataKutu = h("div");
  const alan = (ad, etiket, ac) => h("label", { class: "field" }, h("span", {}, etiket),
    h("input", { class: "input", name: ad, type: "password", autocomplete: ac, maxlength: 128 }));
  const btn = h("button", { class: "btn btn-primary", type: "submit" }, "Şifreyi güncelle");
  const form = h("form", { novalidate: true },
    alan("mevcut", "Mevcut şifre", "current-password"), alan("yeni", "Yeni şifre", "new-password"), alan("yeni2", "Yeni şifre (tekrar)", "new-password"),
    h("small", { class: "muted", style: "display:block;margin:-4px 0 10px;font-size:12px" },
      "En az 8 karakter, en az bir harf ve bir rakam. Diğer cihazlardaki oturumlarınız güvenlik için kapatılır."),
    hataKutu, h("div", { class: "modal-foot" }, btn));
  const kapat = modal("Şifre değiştir", form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault(); hataKutu.replaceChildren();
    const f = new FormData(form);
    const hata = (m) => hataKutu.replaceChildren(h("div", { class: "alert alert-error" }, ic("alert", 16), h("span", {}, m)));
    if (!f.get("mevcut") || !f.get("yeni")) return hata("Tüm alanları doldurun.");
    if (f.get("yeni") !== f.get("yeni2")) return hata("Yeni şifreler eşleşmiyor.");
    btn.disabled = true;
    try {
      await api("/api/sifre-degistir", { method: "POST", body: { mevcut: f.get("mevcut"), yeni: f.get("yeni"), yeni2: f.get("yeni2") } });
      kapat(); toast("Şifreniz güncellendi. Tüm cihazlarda yeni şifrenizle giriş yapabilirsiniz.", "ok");
    } catch (err) { hata(err.message); btn.disabled = false; }
  });
}
const birimOf = (kat) => (S.sab.kategoriler.find((k) => k.ad === kat) || {}).birim;
// Önizleme: elektrikte yaka ilçeye göre (BEDAŞ / AYEDAŞ), arkadaşımızın yönlendirme kuralıyla aynı
const birimOnizle = (kat, ilce) => kat === "Elektrik ve aydınlatma"
  ? (S.sab.anadolu_ilceleri.includes(ilce) ? "AYEDAŞ" : "BEDAŞ") : birimOf(kat);
const tagEl = (t) => h("span", { class: "tag warn" }, ic("tag", 12), t);
function zaman(iso) {
  const d = new Date(iso), fark = (Date.now() - d) / 60000;
  if (fark < 1) return "az önce";
  if (fark < 60) return `${Math.floor(fark)} dk önce`;
  if (fark < 1440) return `${Math.floor(fark / 60)} sa önce`;
  return d.toLocaleDateString("tr-TR", { day: "numeric", month: "short" }) + " " +
    d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
}
const fotoUrl = (ad) => `/api/foto/${encodeURIComponent(ad)}`;

/* Lightbox: fotoğrafı tam ekran inceleme */
function lightbox(src, baslik) {
  const kapat = () => { kutu.remove(); document.removeEventListener("keydown", tus); };
  const tus = (e) => { if (e.key === "Escape") { e.stopPropagation(); kapat(); } };
  const img = h("img", { src, alt: baslik || "Bildirim fotoğrafı", onclick: (e) => e.stopPropagation() });
  const kutu = h("div", { class: "lightbox", role: "dialog", "aria-label": "Fotoğraf", onclick: kapat },
    img, h("button", { class: "icon-btn", "aria-label": "Kapat", onclick: kapat }, ic("x", 20)),
    baslik ? h("div", { class: "cap" }, baslik) : null);
  document.addEventListener("keydown", tus, true);
  document.body.append(kutu);
}

/* ================================================================
   Harita: altlık katmanları, katman seçici, tam ekran
   ================================================================ */
const ESRI_SOKAK = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}";
const ALTLIK = {
  std: { ad: "Standart", sw: "sw-std", url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    opt: { maxZoom: 19, attribution: "&copy; OpenStreetMap katkıda bulunanlar", referrerPolicy: "strict-origin-when-cross-origin" } },
  sat: { ad: "Uydu", sw: "sw-sat", url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    opt: { maxZoom: 19, attribution: "Görüntü &copy; Esri, Maxar, Earthstar Geographics" } },
};

// ---------- Kara / deniz kontrolü: denizin üstüne konum seçilemez
// Veri: /static/veri/istanbul-kara.json (OpenStreetMap ilçe sınırlarının birleşimi, ODbL; kıyıda ~40 m tolerans).
// Sunucu da aynı kontrolü yapar; veri henüz inmediyse ya da inemezse tarayıcı engellemez, sunucu reddeder.
let KARA = null, karaSozu = null;
function karaVerisiYukle() {
  if (!karaSozu) {
    karaSozu = fetch(S.sab.kara_verisi || "/static/veri/istanbul-kara.json", { credentials: "same-origin" })
      .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then((v) => {
        KARA = v.poligonlar.map((duz) => {
          const xs = [], ys = [];
          for (let i = 0; i < duz.length; i += 2) { xs.push(duz[i]); ys.push(duz[i + 1]); }
          return { minx: Math.min(...xs), maxx: Math.max(...xs), miny: Math.min(...ys), maxy: Math.max(...ys), xs, ys };
        });
      })
      .catch(() => { KARA = []; karaSozu = null; });
  }
  return karaSozu;
}
function karadaMi(lat, lng) {
  if (!KARA || !KARA.length) return true;
  for (const p of KARA) {
    if (lng < p.minx || lng > p.maxx || lat < p.miny || lat > p.maxy) continue;
    let icinde = false;
    for (let i = 0, j = p.xs.length - 1; i < p.xs.length; j = i++) {
      if ((p.ys[i] > lat) !== (p.ys[j] > lat) && lng < (p.xs[j] - p.xs[i]) * (lat - p.ys[i]) / (p.ys[j] - p.ys[i]) + p.xs[i]) icinde = !icinde;
    }
    if (icinde) return true;
  }
  return false;
}

function yeniHarita(el, { merkez, zoom = 10, katmanlar = [] } = {}) {
  const s = S.sab.sinir;
  const sinir = L.latLngBounds([s.enlem_min, s.boylam_min], [s.enlem_max, s.boylam_max]);
  const m = L.map(el, { maxBounds: sinir.pad(0.05), maxBoundsViscosity: 1, minZoom: 9 }).setView(merkez || S.sab.merkez, zoom);

  // Altlıklar (tercih hatırlanır)
  const tl = {};
  let aktif;
  try { aktif = localStorage.getItem("sn_altlik"); } catch { /* yok say */ }
  if (!ALTLIK[aktif]) aktif = "std";
  for (const [k, a] of Object.entries(ALTLIK)) {
    const layer = L.tileLayer(a.url, a.opt);
    let hata = 0;
    layer.on("tileerror", () => {
      hata++;
      if (k === "std" && hata === 4) { layer.setUrl(ESRI_SOKAK); } // OSM ulaşılamazsa yedek sokak haritası
      else if (k !== "std" && hata === 6 && aktif === k) { toast(`${a.ad} katmanı şu an yüklenemiyor, Standart haritaya dönüldü.`); altlikSec("std"); }
    });
    tl[k] = layer;
  }
  tl[aktif].addTo(m);
  const secenekler = {};
  function altlikSec(k) {
    if (k === aktif) return;
    m.removeLayer(tl[aktif]); tl[k].addTo(m); aktif = k;
    try { localStorage.setItem("sn_altlik", k); } catch { /* yok say */ }
    for (const [kk, b] of Object.entries(secenekler)) b.classList.toggle("on", kk === k);
  }

  // Katman seçici (sağ üst)
  const KatmanKontrol = L.Control.extend({
    options: { position: "topright" },
    onAdd() {
      const kutu = h("div", { class: "layer-ctl", style: "position:relative" });
      const btn = h("button", { class: "map-ctl map-ctl-btn", type: "button", title: "Harita görünümü", "aria-label": "Harita görünümü" }, ic("layers", 18));
      const opts = h("div", { class: "layer-opts" }, ...Object.entries(ALTLIK).map(([k, a]) => {
        const b = h("button", { type: "button", class: `layer-opt ${k === aktif ? "on" : ""}`, onclick: () => altlikSec(k) }, h("div", { class: `sw ${a.sw}` }), a.ad);
        secenekler[k] = b; return b;
      }));
      const panel = h("div", { class: "layer-panel" }, h("h5", {}, "Harita görünümü"), opts,
        katmanlar.length ? h("div", { class: "layer-sep" }) : null,
        katmanlar.length ? h("h5", {}, "Katmanlar") : null,
        ...katmanlar.map((kt) => {
          const cb = h("input", { type: "checkbox" }); cb.checked = !!kt.acik;
          cb.addEventListener("change", () => kt.degis(cb.checked));
          return h("label", { class: "layer-toggle" }, h("span", {}, kt.ad), cb);
        }));
      btn.addEventListener("click", () => kutu.classList.toggle("open"));
      m.on("click", () => kutu.classList.remove("open"));
      kutu.append(btn, panel);
      L.DomEvent.disableClickPropagation(kutu); L.DomEvent.disableScrollPropagation(kutu);
      return kutu;
    },
  });
  // Tam ekran (sağ üst)
  const TamEkran = L.Control.extend({
    options: { position: "topright" },
    onAdd() {
      const btn = h("button", { class: "map-ctl map-ctl-btn", type: "button", title: "Tam ekran", "aria-label": "Tam ekran" }, ic("maximize", 18));
      const hedef = () => el.closest(".map-wrap, .map-card, .my-map") || el;
      btn.addEventListener("click", () => {
        if (document.fullscreenElement) document.exitFullscreen();
        else if (hedef().requestFullscreen) hedef().requestFullscreen();
      });
      document.addEventListener("fullscreenchange", () => {
        btn.replaceChildren(ic(document.fullscreenElement ? "minimize" : "maximize", 18));
        setTimeout(() => m.invalidateSize(), 120);
      });
      L.DomEvent.disableClickPropagation(btn);
      return btn;
    },
  });
  new KatmanKontrol().addTo(m);
  new TamEkran().addTo(m);
  setTimeout(() => m.invalidateSize(), 60);
  return m;
}

function isaretle(harita, liste, { tikla, popup = true } = {}) {
  const katman = L.layerGroup().addTo(harita);
  const isaretler = {};
  for (const b of [...liste].sort((a, c) => a.aciliyet - c.aciliyet)) {
    const cozuldu = !acikMi(b);
    const mk = L.circleMarker([b.enlem, b.boylam], {
      radius: 6 + b.aciliyet * 1.8, color: "#fff", weight: 2, fillColor: urg(b.aciliyet).renk, fillOpacity: cozuldu ? 0.35 : 0.92,
    }).addTo(katman);
    if (popup) mk.bindPopup(() => h("div", { class: "pop" },
      h("div", { class: "pop-title" }, `#${b.id} · ${b.kategoriler.join(", ")}`),
      h("div", { class: "row" }, badge(b.aciliyet), statusTag(b.durum)),
      h("p", {}, b.metin.length > 140 ? b.metin.slice(0, 140) + "…" : b.metin),
      b.foto ? h("img", { src: fotoUrl(b.foto), alt: "Bildirim fotoğrafı" }) : null,
      h("p", { class: "meta-line" }, `${b.ilce} · ${zaman(b.tarih)}`)));
    mk.bindTooltip(h("span", {}, `#${b.id} · ${urg(b.aciliyet).etiket}`), { direction: "top", offset: [0, -6] });
    if (tikla) mk.on("click", () => tikla(b));
    isaretler[b.id] = mk;
  }
  return { katman, isaretler };
}

/* ================================================================
   Üst bar
   ================================================================ */
function ustBar(sekmeler = [], aktif) {
  const nav = document.getElementById("topnav"); nav.replaceChildren();
  for (const [id, ad] of sekmeler) nav.append(h("button", { class: id === aktif ? "active" : "", onclick: () => route(id) }, ad));
  const u = document.getElementById("user-area"); u.replaceChildren();
  if (!S.me) return;
  const bas = S.me.ad_soyad.split(" ").filter(Boolean).map((p) => p[0]).slice(0, 2).join("").toLocaleUpperCase("tr-TR");
  u.append(
    // Vatandaşta rol etiketi gösterilmez; birimde hangi birim olduğu gösterilir
    h("div", { class: "who" }, h("b", {}, S.me.ad_soyad),
      S.me.rol === "birim" ? h("span", {}, S.me.birim) : S.me.rol === "yonetici" ? h("span", {}, "Tüm birimler") : null),
    h("div", { class: "avatar" }, bas),
    h("button", { class: "btn btn-dark btn-sm", onclick: sifreDegistir, title: "Hesap ayarları: şifre değiştir" }, ic("key", 15), h("span", { class: "hide-sm" }, "Şifre")),
    h("button", { class: "btn btn-dark btn-sm", onclick: cikis, title: "Çıkış yap" }, ic("out", 16), "Çıkış"));
}

async function cikis() {
  try { await api("/api/cikis", { method: "POST" }); } catch { /* yine de çık */ }
  S.me = null; S.csrf = null; route();
}

/* ================================================================
   GİRİŞ / KAYIT
   ================================================================ */
/* İsteğe bağlı görseller: klasöre konursa otomatik kullanılır
   static/img/kurum-logo.png  → kurum (ör. belediye) logosu
   static/img/giris-arka.jpg  → giriş ekranı arka plan fotoğrafı */
const KURUM_LOGO = "/static/img/kurum-logo.png";      // tam logo (giriş kartı, filigran)
const KURUM_AMBLEM = "/static/img/kurum-amblem.png";  // yalnızca amblem (küçük alanlar)
const _gorsel = {};
function gorselVarMi(yol) {
  if (!(yol in _gorsel)) _gorsel[yol] = new Promise((ok) => { const i = new Image(); i.onload = () => ok(true); i.onerror = () => ok(false); i.src = yol; });
  return _gorsel[yol];
}

async function girisEkrani() {
  ustBar();
  const [st, logoVar, arkaVar] = await Promise.all([
    api("/api/istatistik").catch(() => ({ toplam: 0, cozulen: 0, acil_acik: 0, ilce: 0 })),
    gorselVarMi(KURUM_LOGO), gorselVarMi("/static/img/giris-arka.jpg")]);
  const kart = h("div", { class: "auth2-card" });
  let mod = "giris";

  function ciz() {
    const hataKutu = h("div");
    const tabs = h("div", { class: "tabs" },
      h("button", { class: mod === "giris" ? "on" : "", onclick: () => { mod = "giris"; ciz(); } }, "Giriş yap"),
      h("button", { class: mod === "kayit" ? "on" : "", onclick: () => { mod = "kayit"; ciz(); } }, "Üye ol"));
    const alan = (ad, etiket, tip = "text", ek = {}) => h("label", { class: "field" }, h("span", {}, etiket),
      h("input", { class: "input", name: ad, type: tip, autocomplete: ek.ac || "off", maxlength: ek.max || 128, placeholder: ek.ph || null }),
      ek.yardim ? h("small", {}, ek.yardim) : null);
    const hataGoster = (m) => hataKutu.replaceChildren(h("div", { class: "alert alert-error" }, ic("alert", 16), h("span", {}, m)));

    let form;
    if (mod === "giris") {
      form = h("form", { novalidate: true },
        alan("kullanici_adi", "Kullanıcı adı", "text", { ac: "username", max: 30, ph: "kullanici.adi" }),
        alan("sifre", "Şifre", "password", { ac: "current-password", ph: "••••••••" }),
        hataKutu, h("button", { class: "btn btn-primary btn-block", type: "submit" }, "Giriş yap", ic("arrow", 16)));
      form.addEventListener("submit", async (e) => {
        e.preventDefault(); hataKutu.replaceChildren();
        const f = new FormData(form), btn = form.querySelector("button[type=submit]");
        if (!f.get("kullanici_adi") || !f.get("sifre")) return hataGoster("Kullanıcı adı ve şifre gerekli.");
        btn.disabled = true;
        try {
          const r = await api("/api/giris", { method: "POST", body: { kullanici_adi: f.get("kullanici_adi"), sifre: f.get("sifre") } });
          S.me = r.kullanici; S.csrf = r.csrf; route();
        } catch (err) { hataGoster(err.message); btn.disabled = false; }
      });
    } else {
      form = h("form", { novalidate: true },
        alan("ad_soyad", "Ad Soyad", "text", { ac: "name", max: 60 }),
        alan("eposta", "E-posta", "email", { ac: "email", max: 254 }),
        alan("kullanici_adi", "Kullanıcı adı", "text", { ac: "username", max: 30, yardim: "Türkçe karakter ve büyük harf otomatik düzeltilir." }),
        h("div", { style: "display:grid;grid-template-columns:1fr 1fr;gap:10px" },
          alan("sifre", "Şifre", "password", { ac: "new-password" }), alan("sifre2", "Şifre (tekrar)", "password", { ac: "new-password" })),
        h("small", { class: "muted", style: "display:block;margin:-4px 0 8px;font-size:12px" }, "En az 8 karakter, en az bir harf ve bir rakam."),
        h("label", { class: "check" }, h("input", { type: "checkbox", name: "kvkk" }),
          h("span", {}, "Kişisel verilerimin bildirimlerimin değerlendirilmesi amacıyla işleneceğini belirten aydınlatma metnini okudum.")),
        hataKutu, h("button", { class: "btn btn-primary btn-block", type: "submit" }, "Üye ol", ic("arrow", 16)));
      form.addEventListener("submit", async (e) => {
        e.preventDefault(); hataKutu.replaceChildren();
        const f = new FormData(form), btn = form.querySelector("button[type=submit]");
        if (f.get("sifre") !== f.get("sifre2")) return hataGoster("Şifreler eşleşmiyor.");
        btn.disabled = true;
        try {
          const r = await api("/api/kayit", { method: "POST", body: {
            ad_soyad: f.get("ad_soyad"), eposta: f.get("eposta"), kullanici_adi: f.get("kullanici_adi"),
            sifre: f.get("sifre"), sifre2: f.get("sifre2"), kvkk: f.get("kvkk") === "on" } });
          const g = await api("/api/giris", { method: "POST", body: { kullanici_adi: r.kullanici_adi, sifre: f.get("sifre") } });
          S.me = g.kullanici; S.csrf = g.csrf;
          toast(`Hoş geldiniz! Kullanıcı adınız: ${r.kullanici_adi}`, "ok"); route();
        } catch (err) { hataGoster(err.message); btn.disabled = false; }
      });
    }
    kart.replaceChildren(
      logoVar ? h("div", { class: "partner-in" }, h("img", { src: KURUM_LOGO, alt: "İstanbul Büyükşehir Belediyesi logosu" })) : null,
      tabs, form, h("div", { class: "demo-note" }, mod === "giris"
        ? "Vatandaş, belediye birimi veya koordinasyon hesabınızla giriş yapın."
        : "Belediye birimi hesapları yalnızca yönetici tarafından oluşturulur."));
  }
  ciz();

  const sayi = (n, ad) => h("span", {}, h("b", {}, n.toLocaleString("tr-TR")), " ", ad);
  const guven = (ikon, metin) => h("span", {}, ic(ikon, 15), metin);
  const ekran = h("section", { class: `auth2 ${arkaVar ? "foto" : ""}` },
    h("div", { class: "auth2-top" },
      h("span", { class: "brand-mark", "aria-hidden": "true" }, ic("pulse", 22, 2.4)),
      h("span", { class: "brand-text" }, "Şehrin ", h("b", {}, "Nabzı")),
      logoVar ? h("div", { class: "partner" }, h("img", { src: KURUM_AMBLEM, alt: "İstanbul Büyükşehir Belediyesi amblemi" }),
        h("span", { class: "partner-ad" }, "İstanbul", h("br"), "Büyükşehir Belediyesi")) : null),
    h("div", { class: "auth2-col" },
      h("div", { class: "auth2-head" },
        h("span", { class: "kicker" }, ic("building", 14), "İstanbul Büyükşehir Belediyesi · Akıllı Şehir Platformu"),
        h("h1", {}, "Şehrin sorunlarını doğru birime, doğru sırayla ulaştırın"),
        h("p", {}, "Bildirin; yapay zekâ önceliklendirsin, ilgili birim haritada görsün.")),
      kart,
      h("div", { class: "auth2-trust" },
        guven("ai", "Yapay zekâ önceliklendirme"), guven("route", "6 birime yönlendirme"), guven("shield", "KVKK uyumlu")),
      h("div", { class: "auth2-stats" }, sayi(st.kayit ?? st.toplam, "kayıt"), sayi(st.acil_acik, "açık acil"), sayi(st.ilce, "ilçe"))),
    h("div", { class: "auth2-foot" }, h("b", {}, "Şehrin Nabzı"), " — Akıllı Şehir Vatandaş Etkileşim Platformu · İBB \"Şehrin Geleceğini Kodla\" Yapay Zekâ Hackathonu prototipi"));
  if (arkaVar) ekran.style.setProperty("--arka", 'url("/static/img/giris-arka.jpg")');
  $app.replaceChildren(ekran);
}

/* ================================================================
   VATANDAŞ · YENİ BİLDİRİM
   ================================================================ */
function bildirEkrani() {
  ustBar([["bildir", "Sorun bildir"], ["bildirimlerim", "Bildirimlerim"]], "bildir");
  const ilceler = Object.keys(S.sab.ilceler);
  let nokta = null, foto = null;
  const secili = [];          // seçilen kategoriler (sıralı)
  const etiketler = new Set();

  // ---------- 1. Konum kartı
  const ilceSec = h("select", { class: "input", "aria-label": "İlçe" }, ...ilceler.map((i) => h("option", { value: i, selected: i === "Kadıköy" }, i)));
  const konumBtn = h("button", { class: "btn btn-ghost", type: "button" }, ic("target", 16), "Konumumu kullan");
  const haritaIc = h("div");
  const konumYazi = h("div", { class: "loc-chip" });
  const yakinNot = h("div");
  const konumKart = h("div", { class: "card card-pad" },
    h("div", { class: "card-head" }, h("h3", {}, h("span", { class: "step-no" }, "1"), "Sorunun yeri")),
    h("div", { class: "loc-bar" }, ilceSec, konumBtn),
    h("div", { class: "map-wrap" }, haritaIc), konumYazi, yakinNot);

  // ---------- 2. Form kartı
  const metin = h("textarea", { class: "input", maxlength: S.sab.metin_max, placeholder: "Örn: Sokağımızdaki rögar kapağı açık, gece hiç görünmüyor, biri düşebilir." });
  const sayac = h("span", { class: "counter" }, `0/${S.sab.metin_max}`);
  const metinHata = h("div");
  const metinAlan = h("div", { class: "field" }, h("span", { class: "field-label" }, "Sorunu açıklayın", sayac), metin);
  const hizli = h("div", { class: "quick" });
  function hizliCiz() {
    hizli.replaceChildren(...S.sab.etiketler.map((t) => h("button", { type: "button", class: `qtag ${etiketler.has(t) ? "on" : ""}`,
      "aria-pressed": etiketler.has(t) ? "true" : "false",
      onclick: () => { etiketler.has(t) ? etiketler.delete(t) : etiketler.add(t); hizliCiz(); } }, etiketler.has(t) ? ic("check", 13, 2.4) : h("span", { "aria-hidden": "true" }, "+"), h("span", {}, t))));
  }
  metinAlan.append(hizli, metinHata);
  metin.addEventListener("input", () => {
    sayac.textContent = `${metin.value.length}/${S.sab.metin_max}`;
    if (metin.value.trim().length >= S.sab.metin_min) { metinAlan.classList.remove("invalid"); metinHata.replaceChildren(); }
  });

  const pills = h("div", { class: "pills", role: "group", "aria-label": "Kategoriler" });
  const katBilgi = h("div");
  // Kategori sınırı yok: vatandaş istediği kadar (gerekirse hepsini) seçebilir
  const katAlan = h("div", { class: "field" }, h("span", { class: "field-label" }, "Kategori", h("span", { class: "counter" }, "Birden fazla seçebilirsiniz")), pills, katBilgi);
  function pillCiz() {
    pills.replaceChildren(...S.sab.kategoriler.map((k) => {
      const on = secili.includes(k.ad);
      return h("button", { type: "button", class: `pill ${on ? "on" : ""}`, "aria-pressed": on ? "true" : "false",
        onclick: () => {
          if (on) secili.splice(secili.indexOf(k.ad), 1); else secili.push(k.ad);
          katAlan.classList.remove("invalid"); katBilgi.replaceChildren(); pillCiz(); rotaCiz();
        } }, h("span", { class: "tick" }, ic("check", 12, 3)), k.ad);
    }));
  }

  let derece = 0;
  const dereceKutu = h("div", { class: "derece", role: "group", "aria-label": "Aciliyet derecesi" });
  const DERECE_AD = { 1: "Düşük", 2: "Planlı", 3: "Birkaç gün", 4: "Aynı gün", 5: "Hemen" };
  function dereceCiz() {
    dereceKutu.replaceChildren(...[1, 2, 3, 4, 5].map((n) => h("button", { type: "button", class: derece === n ? "on" : "",
      style: `--dc:${urg(n).renk}`, "aria-pressed": derece === n ? "true" : "false",
      onclick: () => { derece = derece === n ? 0 : n; dereceCiz(); } }, h("b", {}, n), h("span", {}, DERECE_AD[n]))));
  }
  const dereceAlan = h("div", { class: "field" }, h("span", { class: "field-label" }, "Sizce ne kadar acil?", h("span", { class: "counter" }, "İsteğe bağlı")),
    dereceKutu, h("small", {}, "1 en düşük, 5 en acil. Son önceliği yapay zekâ ve ilgili birim belirler."));

  const dosya = h("input", { type: "file", accept: "image/jpeg,image/png,image/webp", class: "hidden" });
  const fotoAlan = h("div");
  const fotoHata = h("div");
  const FOTO_ZORUNLU = S.sab.foto_zorunlu !== false;
  const FOTO_MESAJ = S.sab.foto_zorunlu_mesaj || "Fotoğraf yüklemeden bildirim gönderemezsiniz. Lütfen soruna ait bir fotoğraf ekleyin.";
  function fotoCiz() {
    if (!foto) {
      const drop = h("div", { class: "drop", onclick: () => dosya.click(), role: "button", tabindex: "0" },
        ic("camera", 24), h("div", {}, h("b", {}, "Fotoğraf ekleyin"), " veya sürükleyip bırakın"), h("div", {}, "JPG, PNG, WEBP · en fazla 5 MB"));
      drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); dosya.click(); } });
      drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
      drop.addEventListener("dragleave", () => drop.classList.remove("over"));
      drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); fotoSec(e.dataTransfer.files[0]); });
      fotoAlan.replaceChildren(drop);
    } else {
      const url = URL.createObjectURL(foto);
      fotoAlan.replaceChildren(h("div", { class: "preview" }, h("img", { src: url, alt: "Seçilen fotoğraf", style: "cursor:zoom-in", onclick: () => lightbox(url, foto.name) }),
        h("button", { type: "button", class: "btn btn-ghost btn-sm", onclick: () => { foto = null; dosya.value = ""; fotoCiz(); } }, ic("x", 14), "Kaldır")));
    }
    gonderDurum();
  }
  function fotoSec(f) {
    if (!f) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(f.type)) return toast("Yalnızca JPG, PNG veya WEBP yükleyebilirsiniz.", "err");
    if (f.size > 5 * 1024 * 1024) return toast("Fotoğraf en fazla 5 MB olabilir.", "err");
    foto = f; fotoUyariTemizle(); fotoCiz();
  }
  dosya.addEventListener("change", () => fotoSec(dosya.files[0]));

  const rota = h("div", { class: "route-strip" });
  function rotaCiz() {
    const birimler = [...new Set(secili.map((k) => birimOnizle(k, ilceSec.value)))];
    const suElektrik = secili.includes("Su ve kanalizasyon") && secili.includes("Elektrik ve aydınlatma");
    rota.replaceChildren(h("div", { class: "ri" }, ic("route", 16)),
      birimler.length
        ? h("div", { class: "units" }, h("span", {}, h("b", {}, ilceSec.value), " · Yönlendirilecek birim:"), ...birimler.map((b) => h("span", { class: "unit-chip" }, b)),
            suElektrik ? h("span", { class: "tag warn" }, ic("alert", 12), "Su + elektrik: kritik öncelik") : null)
        : h("span", {}, "Kategori seçtiğinizde bildiriminizin yönlendirileceği birim burada görünür."));
  }
  const hataKutu = h("div");
  const gonder = h("button", { class: "btn-cta", type: "submit" });
  const gonderNormal = () => gonder.replaceChildren(ic("send", 17), h("span", {}, "Bildirimi gönder"), h("span", { class: "arrow" }, ic("arrow", 16)));
  gonderNormal();
  // Fotoğraf yokken buton gerçekten kilitli (disabled). Kilitli butona tıklanınca olay tetiklenmediği için
  // üstüne şeffaf bir katman konur: tıklanırsa uyarı gösterilir.
  const kilitKatman = h("span", { class: "kilit-katman", role: "button", tabindex: "-1", title: FOTO_MESAJ, onclick: () => fotoUyari(true) });
  const gonderSarmal = h("span", { class: "gonder-sarmal" }, gonder, kilitKatman);
  const ipucu = h("span", { class: "hint" });
  const fotoAlanAlan = h("div", { class: "field foto-field" },
    h("span", { class: "field-label" }, "Fotoğraf", h("span", { class: `counter ${FOTO_ZORUNLU ? "zorunlu" : ""}` }, FOTO_ZORUNLU ? "Zorunlu" : "İsteğe bağlı")), fotoAlan, fotoHata, dosya);
  let gonderiliyor = false;
  function gonderDurum() {
    const kilitli = FOTO_ZORUNLU && !foto;
    gonder.disabled = kilitli || gonderiliyor;
    gonder.classList.toggle("kilitli", kilitli);
    gonder.setAttribute("aria-disabled", gonder.disabled ? "true" : "false");
    kilitKatman.classList.toggle("hidden", !kilitli || gonderiliyor);
    ipucu.classList.toggle("uyari", kilitli);
    ipucu.replaceChildren(...(kilitli
      ? [ic("lock", 14), "Göndermek için önce fotoğraf ekleyin."]
      : [ic("info", 14), "Bildiriminiz yapay zekâ ile önceliklendirilir."]));
  }
  function fotoUyari(kaydir = false) {
    fotoAlanAlan.classList.add("invalid");
    fotoHata.replaceChildren(h("div", { class: "err-msg" }, ic("alert", 14), FOTO_MESAJ));
    hataKutu.replaceChildren(h("div", { class: "alert alert-error", style: "margin-top:12px" }, ic("camera", 16), h("span", {}, FOTO_MESAJ)));
    if (kaydir) fotoAlanAlan.scrollIntoView({ behavior: "smooth", block: "center" });
  }
  function fotoUyariTemizle() {
    fotoAlanAlan.classList.remove("invalid"); fotoHata.replaceChildren();
    if (hataKutu.textContent.includes(FOTO_MESAJ)) hataKutu.replaceChildren();
  }
  const form = h("form", { novalidate: true, style: "display:flex;flex-direction:column;flex:1" },
    metinAlan, katAlan, dereceAlan, fotoAlanAlan,
    h("div", { style: "margin-top:auto" }, rota, hataKutu,
      h("div", { class: "form-actions" }, ipucu, gonderSarmal)));
  const formKart = h("div", { class: "card card-pad form-card" },
    h("div", { class: "card-head" }, h("h3", {}, h("span", { class: "step-no" }, "2"), "Sorunun ayrıntıları")), form);

  hizliCiz(); pillCiz(); dereceCiz(); fotoCiz(); rotaCiz();
  $app.replaceChildren(h("div", { class: "page" },
    h("div", { class: "page-head" }, h("div", {}, h("h2", {}, "Sorun bildir"),
      h("p", {}, "Bildiriminiz yapay zekâ ile değerlendirilip ilgili belediye birimine otomatik iletilir."))),
    h("div", { class: "report-grid" }, konumKart, formKart)));

  // ---------- Harita ve konum
  const harita = yeniHarita(haritaIc, { merkez: S.sab.ilceler["Kadıköy"], zoom: 14 });
  const s = S.sab.sinir;
  const iceride = (lat, lng) => lat >= s.enlem_min && lat <= s.enlem_max && lng >= s.boylam_min && lng <= s.boylam_max;
  karaVerisiYukle();   // deniz kontrolü için İstanbul kara alanı (bir kez indirilir)
  const pinIkon = L.divIcon({ className: "", html: '<div class="pin"></div>', iconSize: [30, 30], iconAnchor: [15, 30] });
  const yakinKatman = L.layerGroup().addTo(harita);
  let isaret = null;

  function enYakinIlce(lat, lng) {
    let en = null, d = Infinity;
    for (const [ad, [a, b]] of Object.entries(S.sab.ilceler)) { const x = (a - lat) ** 2 + ((b - lng) * 0.75) ** 2; if (x < d) { d = x; en = ad; } }
    return en;
  }
  function yakinPopup(y) {
    const btn = h("button", { class: "btn btn-primary", type: "button" }, ic("thumbs", 15), "Destekle");
    const sayi = h("b", {}, String(y.destek_sayisi));
    if (y.kendi) { btn.disabled = true; btn.replaceChildren("Bu sizin bildiriminiz"); }
    else if (y.destekledi) { btn.disabled = true; btn.replaceChildren(ic("check", 15), "Desteklediniz"); }
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      try {
        const r = await api(`/api/bildirim/${y.id}/destek`, { method: "POST" });
        y.destekledi = true; y.destek_sayisi = r.destek_sayisi; sayi.textContent = String(r.destek_sayisi);
        btn.replaceChildren(ic("check", 15), "Desteklediniz"); toast("Desteğiniz ilgili birime iletildi. Teşekkürler!", "ok");
      } catch (err) { toast(err.message, "err"); btn.disabled = false; }
    });
    return h("div", { class: "pop" },
      h("div", { class: "pop-title" }, ic("copy", 15), "Bu noktada benzer bir bildirim zaten var"),
      h("div", { class: "row" }, badge(y.aciliyet), statusTag(y.durum)),
      h("p", {}, h("b", {}, y.kategoriler.join(", "))),
      h("p", { class: "meta-line" }, `${y.mesafe_m} m uzaklıkta · ${zaman(y.tarih)} · `, sayi, " destek"),
      h("p", { class: "muted", style: "font-size:12px" }, "Aynı sorunu tekrar bildirmek yerine destekleyerek önceliğini artırabilirsiniz."),
      btn);
  }
  async function yakinlariGetir(lat, lng) {
    yakinKatman.clearLayers(); yakinNot.replaceChildren();
    try {
      const liste = await api(`/api/yakindaki?enlem=${lat}&boylam=${lng}`);
      liste.forEach((y, i) => {
        const ikon = L.divIcon({ className: "", html: `<div class="mini-pin">${i + 1}</div>`, iconSize: [22, 22], iconAnchor: [11, 11] });
        L.marker([y.enlem, y.boylam], { icon: ikon, zIndexOffset: -100 }).addTo(yakinKatman).bindPopup(() => yakinPopup(y));
      });
      if (liste.length) yakinNot.replaceChildren(h("div", { class: "nearby-note" }, ic("info", 16),
        h("span", {}, h("b", {}, `Yakında ${liste.length} açık bildirim var. `), "Haritadaki numaralı işaretlere tıklayarak aynı sorunu destekleyebilirsiniz.")));
    } catch { /* yakındaki bildirimler isteğe bağlı */ }
  }
  function noktaKoy(lat, lng, uc = false) {
    const gecersiz = !iceride(lat, lng) ? "Seçilen konum İstanbul sınırları dışında."
      : !karadaMi(lat, lng) ? (S.sab.deniz_mesaj || "Denizin üstüne konum seçilemez. Lütfen karada bir nokta seçin.") : null;
    if (gecersiz) {
      if (isaret && nokta) isaret.setLatLng(nokta);   // sürüklenen işaret denize bırakıldıysa eski yerine döner
      return toast(gecersiz, "err");
    }
    nokta = [lat, lng];
    if (!isaret) isaret = L.marker(nokta, { icon: pinIkon, draggable: true, zIndexOffset: 500 }).addTo(harita)
      .on("dragend", (e) => { const p = e.target.getLatLng(); noktaKoy(p.lat, p.lng); });
    else isaret.setLatLng(nokta);
    if (uc) harita.flyTo(nokta, 16, { duration: 0.8 });
    const ilce = enYakinIlce(lat, lng);
    if (ilce && ilceSec.value !== ilce) { ilceSec.value = ilce; rotaCiz(); }
    konumYazi.replaceChildren(ic("pin", 16), h("span", {}, "Seçilen konum:"), h("b", {}, `${lat.toFixed(5)}, ${lng.toFixed(5)}`),
      h("span", {}, `· ${ilce} (yaklaşık) · işareti sürükleyerek düzeltebilirsiniz`));
    yakinlariGetir(lat, lng);
  }
  konumYazi.replaceChildren(ic("pin", 16), h("span", {}, "Haritada sorunun olduğu yere tıklayın. Seçmezseniz ilçe merkezi kullanılır."));
  harita.on("click", (e) => noktaKoy(e.latlng.lat, e.latlng.lng));
  ilceSec.addEventListener("change", () => { harita.flyTo(S.sab.ilceler[ilceSec.value], 14, { duration: 0.8 }); rotaCiz(); });
  konumBtn.addEventListener("click", () => {
    if (!navigator.geolocation) return toast("Tarayıcınız konum özelliğini desteklemiyor.", "err");
    konumBtn.disabled = true;
    navigator.geolocation.getCurrentPosition(
      (p) => { konumBtn.disabled = false; noktaKoy(p.coords.latitude, p.coords.longitude, true); },
      () => { konumBtn.disabled = false; toast("Konum alınamadı. Haritadan seçebilirsiniz.", "err"); }, { timeout: 8000 });
  });

  // ---------- Gönderim ve doğrulama
  form.addEventListener("submit", async (e) => {
    e.preventDefault(); hataKutu.replaceChildren();
    let ilkHata = null;
    const t = metin.value.trim();
    if (t.length < S.sab.metin_min) {
      metinAlan.classList.add("invalid");
      metinHata.replaceChildren(h("div", { class: "err-msg" }, ic("alert", 14), `Lütfen sorunu en az ${S.sab.metin_min} karakterle açıklayın.`));
      ilkHata = ilkHata || metinAlan;
    }
    if (secili.length < S.sab.min_kategori) {
      katAlan.classList.add("invalid");
      katBilgi.replaceChildren(h("div", { class: "err-msg" }, ic("alert", 14), "En az bir kategori seçin."));
      ilkHata = ilkHata || katAlan;
    }
    if (FOTO_ZORUNLU && !foto) {          // buton kilitli olsa da (ör. Enter tuşu) ikinci savunma
      fotoUyari();
      ilkHata = ilkHata || fotoAlanAlan;
    }
    if (ilkHata) { ilkHata.scrollIntoView({ behavior: "smooth", block: "center" }); return; }

    const fd = new FormData();
    fd.append("metin", t); fd.append("ilce", ilceSec.value);
    secili.forEach((k) => fd.append("kategoriler", k));
    etiketler.forEach((x) => fd.append("etiketler", x));
    if (derece) fd.append("vatandas_derecesi", derece);
    if (nokta) { fd.append("enlem", nokta[0]); fd.append("boylam", nokta[1]); }
    if (foto) fd.append("foto", foto);
    gonderiliyor = true; gonderDurum(); gonder.replaceChildren(h("span", { class: "spinner" }), "Gönderiliyor…");
    try {
      const r = await api("/api/bildirim", { method: "POST", form: fd });
      sonucGoster(formKart, r);
    } catch (err) {
      hataKutu.replaceChildren(h("div", { class: "alert alert-error", style: "margin-top:12px" }, ic("alert", 16), h("span", {}, err.message)));
      gonderiliyor = false; gonderDurum(); gonderNormal();
    }
  });
}

function sonucGoster(kart, r) {
  const u = urg(r.aciliyet);
  const etiket = u.etiket.split(" - ")[1] || u.etiket;
  kart.replaceChildren(h("div", { class: "result" },
    h("div", { class: "ok-icon" }, ic("check", 32, 2.6)),
    h("h3", {}, r.birlesti ? "Bildiriminiz mevcut kayda eklendi" : "Bildiriminiz alındı"),
    h("p", { class: "muted" }, r.birlesti ? `Aynı sorun için açık kayıt #${r.kayit_id} bulundu (${r.bildirim_sayisi}. bildirim).` : `Takip numaranız #${r.kayit_id}.`),
    h("div", { class: "oncelik-hero", style: `--oc:${u.renk}` },
      h("div", { class: "oncelik-num" }, h("div", {}, h("b", {}, r.aciliyet), h("small", {}, "/ 5"))),
      h("div", {}, h("div", { class: "ot" }, "Öncelik derecesi"), h("div", { class: "ol" }, etiket),
        h("div", { class: "os" }, `${r.birimler[0]} kuyruğunda `, h("b", {}, `${r.sira}. sırada`), ` · ${r.acik_kayit} açık kayıt`))),
    h("div", { class: `mesaj-kutu ${r.aciliyet >= 5 ? "kritik" : ""}` }, r.vatandasa_mesaj),
    h("div", { class: "result-meta" },
      h("div", {}, h("span", {}, "Kategori"), h("b", {}, r.kategoriler.join(", "))),
      h("div", {}, h("span", {}, r.birimler.length > 1 ? "İletilen birimler" : "İletilen birim"), h("b", {}, r.birimler.join(", ")))),
    r.kurallar && r.kurallar.length ? h("ul", { class: "kurallar" }, ...r.kurallar.map((k) => h("li", {}, ic("info", 13), k))) : null,
    h("div", { class: "ai-box" }, h("b", {}, ic("ai", 15), "Yapay zekâ değerlendirmesi"), r.gerekce || "—"),
    r.yuz ? h("div", { style: "margin:-6px 0 16px" }, h("span", { class: "kvkk-tag" }, ic("shield", 13), `Gizliliğiniz için fotoğraftaki ${r.yuz} yüz bulanıklaştırıldı`)) : null,
    h("div", { style: "display:flex;gap:10px;justify-content:center;flex-wrap:wrap" },
      h("button", { class: "btn btn-ghost", onclick: () => route("bildir") }, "Yeni bildirim"),
      h("button", { class: "btn btn-primary", onclick: () => route("bildirimlerim") }, "Bildirimlerime git", ic("arrow", 16)))));
}

/* ================================================================
   VATANDAŞ · BİLDİRİMLERİM
   ================================================================ */
function stepper(durum) {
  if (durum === "Reddedildi" || durum === "İptal Edildi") {
    return h("div", { class: `kapali-serit ${durum === "Reddedildi" ? "red" : "iptal"}` },
      ic(durum === "Reddedildi" ? "xCircle" : "ban", 15), durum === "Reddedildi" ? "Başvuru reddedildi" : "Başvuruyu iptal ettiniz");
  }
  const sira = ["Yeni", "İşlemde", "Çözüldü"], i = sira.indexOf(durum);
  const el = h("div", { class: "stepper" });
  sira.forEach((d, k) => {
    if (k > 0) el.append(h("div", { class: `bar ${k <= i ? "done" : ""}` }));
    el.append(h("div", { class: `s ${k <= i ? "done" : ""}` }, h("span", { class: "dot" }, k <= i ? ic("check", 11, 3) : ""), durumAd(d)));
  });
  return el;
}

async function iptalEt(b) {
  const tamam = await onayIste("Başvuruyu iptal et",
    `#${b.id} numaralı başvurunuz iptal edilecek ve ilgili birimin iş listesinden çıkarılacak. Bu işlem geri alınamaz.`,
    { evet: "Başvuruyu iptal et", tehlike: true });
  if (!tamam) return;
  try {
    await api(`/api/bildirim/${b.id}/iptal`, { method: "POST" });
    toast(`#${b.id} numaralı başvurunuz iptal edildi.`, "ok");
    await bildirimlerimEkrani();
  } catch (err) { toast(err.message, "err"); }
}

async function bildirimlerimEkrani() {
  ustBar([["bildir", "Sorun bildir"], ["bildirimlerim", "Bildirimlerim"]], "bildirimlerim");
  S.sayfa = "bildirimlerim";
  const liste = await api("/api/bildirimlerim");
  S.sonDurumlar = new Map(liste.map((b) => [b.id, b.durum]));
  const haritaIc = h("div");
  const haritaKart = h("div", { class: "card my-map" }, haritaIc);
  const kartlar = liste.length ? liste.map((b) => {
    const k = h("div", { class: "card ticket" },
      h("div", { class: "ticket-top" }, h("span", { class: "id" }, `#${b.id}`), badge(b.aciliyet), statusTag(b.durum),
        h("span", { class: "unit" }, ic("building", 14), b.birimler.join(", "))),
      stepper(b.durum),
      h("div", { class: "ticket-body" },
        b.foto ? h("img", { src: fotoUrl(b.foto), alt: "Bildirim fotoğrafı", loading: "lazy",
          onclick: (e) => { e.stopPropagation(); lightbox(fotoUrl(b.foto), `Bildirim #${b.id}`); } }) : null,
        h("div", {}, h("p", {}, b.metin),
          b.etiketler.length ? h("div", { class: "tags-line" }, ...b.etiketler.map(tagEl)) : null,
          h("div", { class: "meta-line" }, `${b.kategoriler.join(", ")} · ${b.ilce} · ${zaman(b.tarih)}`,
            b.destek_sayisi ? h("span", {}, "·", ic("users", 13), `${b.destek_sayisi} destek`) : null))),
      b.ana_id ? h("div", { class: "note" }, ic("copy", 13), ` Bu sorun daha önce bildirilmiş; bildiriminiz #${b.ana_id} kaydına eklendi. Durum güncellemeleri buraya da yansır.`) : null,
      b.durum === "Reddedildi" && b.red_gerekcesi ? h("div", { class: "red-kutu" }, ic("xCircle", 15),
        h("div", {}, h("b", {}, `Reddetme gerekçesi${b.red_eden ? ` (${b.red_eden})` : ""}`), h("span", {}, b.red_gerekcesi))) : null,
      b.birim_notu ? h("div", { class: "note" }, h("b", {}, "Birimin notu: "), b.birim_notu) : null,
      b.durum === "Yeni" ? h("div", { class: "ticket-actions" },
        h("span", { class: "muted" }, "Birim henüz işleme almadı."),
        h("button", { class: "btn btn-danger-ghost btn-sm", type: "button", onclick: (e) => { e.stopPropagation(); iptalEt(b); } },
          ic("ban", 14), "Başvuruyu iptal et")) : null);
    k.dataset.id = b.id;
    return k;
  }) : [h("div", { class: "card empty" }, h("b", {}, "Henüz bildiriminiz yok"), "İlk bildiriminizi 'Sorun bildir' sayfasından yapabilirsiniz.",
    h("div", { style: "margin-top:14px" }, h("button", { class: "btn btn-primary", onclick: () => route("bildir") }, "Sorun bildir")))];

  $app.replaceChildren(h("div", { class: "page" },
    h("div", { class: "page-head" }, h("div", {}, h("h2", {}, "Bildirimlerim"),
      h("p", {}, `${liste.length} bildirim · ${liste.filter(acikMi).length} açık · ${liste.filter((b) => b.durum === "Çözüldü").length} çözüldü`))),
    h("div", { class: "my-grid" }, haritaKart, h("div", {}, ...kartlar))));

  const harita = yeniHarita(haritaIc);
  const { isaretler } = isaretle(harita, liste);
  if (liste.length) harita.fitBounds(L.latLngBounds(liste.map((b) => [b.enlem, b.boylam])).pad(0.3), { maxZoom: 14 });
  for (const k of kartlar) if (k.dataset.id) k.addEventListener("click", () => {
    const mk = isaretler[k.dataset.id]; if (!mk) return;
    harita.flyTo(mk.getLatLng(), 15, { duration: 0.7 }); mk.openPopup();
  });
}

/* ================================================================
   BİRİM · OPERASYON PANELİ
   ================================================================ */
async function birimEkrani() {
  const yon = S.me.rol === "yonetici";   // koordinasyon merkezi: tüm birimler, salt okunur
  document.body.classList.add("panel-modu");
  ustBar([["panel", yon ? "Koordinasyon merkezi" : "Operasyon paneli"]], "panel");
  const veri = await api(yon ? "/api/yonetici/bildirimler" : "/api/birim/bildirimler");
  const tum = veri.bildirimler;
  // Sıralama seçenekleri (seçim bu sekmede hatırlanır; "Yenile" sonrası da korunur)
  const SIRALAMA = [
    ["oncelik", "Öncelik puanına göre (yüksekten düşüğe)", "Aciliyet + tekrar + destek + bekleme"],
    ["yeni", "Tarihe göre (en yeni)", "En yeni bildirim en üstte"],
    ["eski", "Tarihe göre (en eski)", "En eski bildirim en üstte"],
    ["aciliyet", "Aciliyet seviyesine göre (5 → 1)", "Aciliyet 5'ten 1'e, eşitlikte öncelik puanı"],
  ];
  let kayitliSira = "oncelik";
  try { kayitliSira = sessionStorage.getItem("sn_siralama") || "oncelik"; } catch { /* depolama kapalı olabilir */ }
  const f = { durum: new Set(["Yeni", "İşlemde"]), min: 1, ilce: "", ara: "", birim: "",
    sirala: SIRALAMA.some(([k]) => k === kayitliSira) ? kayitliSira : "oncelik" };
  let secili = null, isiAcik = false, noktaAcik = true, katman = null, isiKatman = null, isaretler = {};

  // Özet kartları
  const kpiKutu = h("div", { class: "kpis" });
  const kpi = (ikon, renk, n, ad) => h("div", { class: "card kpi", style: `--kc:${renk}` },
    h("div", { class: "ic" }, ic(ikon, 22, 1.8)), h("div", {}, h("b", {}, n), h("span", {}, ad)));
  function kpiCiz() {
    const kapsam = f.birim ? tum.filter((b) => b.birimler.includes(f.birim)) : tum;
    const acik = kapsam.filter(acikMi);
    kpiKutu.replaceChildren(
      kpi("inbox", "#2563EB", acik.length, "Açık bildirim"),
      kpi("alert", "#B91C1C", acik.filter((b) => b.aciliyet >= 4).length, "Acil (4–5) bekleyen"),
      kpi("clock", "#C2410C", kapsam.filter((b) => b.durum === "İşlemde").length, "İşlemde"),
      kpi("checkCircle", "#15803D", kapsam.filter((b) => b.durum === "Çözüldü").length, "Çözüldü"));
  }

  // Koordinasyon: birim kartları
  const birimKutu = h("div", { class: "units-row six" });
  function birimCiz() {
    birimKutu.replaceChildren(...S.sab.birimler.map((bm) => {
      const k = { birim: bm.ad, ad: bm.aciklama };
      const ait = tum.filter((b) => b.birimler.includes(k.birim) && acikMi(b));
      return h("div", { class: `card unit-card ${f.birim === k.birim ? "on" : ""}`, role: "button", tabindex: "0",
        onclick: () => { f.birim = f.birim === k.birim ? "" : k.birim; birimSec.value = f.birim; birimCiz(); kpiCiz(); yenile(); } },
        h("div", { class: "uc-top" }, h("div", { class: "uc-ic" }, ic("building", 17)), h("div", {}, h("b", {}, k.birim), h("div", { class: "uc-kat" }, k.ad))),
        h("div", { class: "uc-nums" }, h("span", {}, h("strong", {}, ait.length), "açık"),
          h("span", { class: "acil" }, h("strong", {}, ait.filter((b) => b.aciliyet >= 4).length), "acil"),
          h("span", {}, h("strong", {}, ait.filter((b) => b.durum === "İşlemde").length), "işlemde")));
    }));
  }

  // Araç çubuğu
  const durumChip = h("div", { class: "chip-row" });
  const minSeg = h("div", { class: "seg" });
  const ilceSec = h("select", { class: "input", style: "width:auto" }, h("option", { value: "" }, "Tüm ilçeler"),
    ...[...new Set(tum.map((b) => b.ilce))].sort((a, b) => a.localeCompare(b, "tr")).map((i) => h("option", { value: i }, i)));
  const birimSec = h("select", { class: "input", style: "width:auto" }, h("option", { value: "" }, "Tüm birimler"),
    ...S.sab.birimler.map((b) => h("option", { value: b.ad }, b.ad)));
  const ara = h("input", { class: "input grow", type: "search", placeholder: "Bildirimlerde ara veya #numara…", maxlength: 60 });
  const siralaSec = h("select", { class: "input sirala-sec", "aria-label": "Sıralama", title: "Gelen bildirimlerin sıralaması" },
    ...SIRALAMA.map(([k, ad]) => h("option", { value: k, selected: f.sirala === k }, ad)));
  siralaSec.addEventListener("change", () => {
    f.sirala = siralaSec.value;
    try { sessionStorage.setItem("sn_siralama", f.sirala); } catch { /* yoksay */ }
    yenile();
  });
  function aracCiz() {
    durumChip.replaceChildren(...S.sab.birim_durumlari.map((d) => h("button", { class: `chip ${f.durum.has(d) ? "on" : ""}`, onclick: () => {
      f.durum.has(d) ? f.durum.delete(d) : f.durum.add(d); aracCiz(); yenile(); } }, durumAd(d))));
    minSeg.replaceChildren(...[1, 2, 3, 4, 5].map((n) => h("button", { class: f.min === n ? "on" : "", onclick: () => { f.min = n; aracCiz(); yenile(); } }, n === 1 ? "Tümü" : `${n}+`)));
  }
  ilceSec.addEventListener("change", () => { f.ilce = ilceSec.value; yenile(); });
  birimSec.addEventListener("change", () => { f.birim = birimSec.value; birimCiz(); kpiCiz(); yenile(); });
  ara.addEventListener("input", () => { f.ara = ara.value.toLocaleLowerCase("tr-TR").trim(); yenile(); });
  aracCiz();
  const toolbar = h("div", { class: "card toolbar" },
    h("span", { class: "lbl" }, "Durum"), durumChip, h("span", { class: "lbl" }, "Aciliyet"), minSeg,
    h("span", { class: "lbl" }, ic("sort", 13), "Sıralama"), siralaSec, yon ? birimSec : null, ilceSec, ara);

  // Harita + kuyruk
  const haritaIc = h("div");
  const lejant = h("div", { class: "legend" }, ...[5, 4, 3, 2, 1].map((n) => h("div", {}, h("i", { style: `background:${urg(n).renk}` }), urg(n).etiket)));
  const mapCard = h("div", { class: "card map-card" }, haritaIc, h("div", { class: "map-overlay" }, lejant));
  const kuyrukBaslik = h("h3");
  const kuyrukAlt = h("span", { class: "muted", style: "font-size:12px" });
  const kuyruk = h("div", { class: "queue-list" });
  const queueCard = h("div", { class: "card queue" },
    h("div", { class: "queue-head" }, kuyrukBaslik, kuyrukAlt), kuyruk);
  const birimGrafik = h("div"), ilceGrafik = h("div"), aciliyetGrafik = h("div");
  const grafikKart = (baslik, ic_) => h("div", { class: "card card-pad" }, h("div", { class: "card-head" }, h("h3", {}, baslik)), ic_);
  const charts = h("div", { class: `charts ${yon ? "three" : ""}` },
    yon ? grafikKart("Birimlere göre açık bildirim", birimGrafik) : null,
    grafikKart("İlçelere göre açık bildirim", ilceGrafik), grafikKart("Aciliyet dağılımı (açık)", aciliyetGrafik));

  const canli = h("span", { class: "canli hidden", title: "Yeni bildirimler anında düşer" }, h("i"), "Canlı");
  const linkRozet = S.sab.genel_adres ? h("button", { class: "link-rozet", type: "button", title: "İnternet linki: tıklayınca kopyalanır",
    onclick: async () => { try { await navigator.clipboard.writeText(S.sab.genel_adres); toast("Link kopyalandı: arkadaşlarınızla paylaşabilirsiniz.", "ok"); }
      catch { toast(S.sab.genel_adres); } } }, ic("route", 13), S.sab.genel_adres.replace("https://", "")) : null;
  const dbRozet = S.sab.veritabani === "Firestore"
    ? h("span", { class: "db-rozet", title: "Merkezi veritabanı: tüm bilgisayarlar aynı verileri görür" }, ic("layers", 13), "Firestore") : null;

  // Detay çekmecesi
  const drawerBg = h("div", { class: "drawer-bg", onclick: () => cekmeceKapat() });
  const drawer = h("aside", { class: "drawer", "aria-label": "Bildirim detayı" });
  document.body.append(drawerBg, drawer);

  kpiCiz(); if (yon) birimCiz();
  $app.replaceChildren(h("div", { class: "page" },
    h("div", { class: "page-head" }, h("div", {}, h("h2", {}, veri.birim), h("p", {}, yon ? "Tüm birimlerin bildirimleri · İstanbul geneli" : `${veri.kategori} bildirimleri · İstanbul geneli`)),
      h("div", { style: "display:flex;gap:12px;align-items:center" }, canli, linkRozet, dbRozet, h("button", { class: "btn btn-ghost", onclick: () => route("panel") }, ic("refresh", 16), "Yenile"))),
    kpiKutu, yon ? birimKutu : null, toolbar, h("div", { class: "dash" }, mapCard, queueCard), charts));

  const harita = yeniHarita(haritaIc, { katmanlar: [
    { ad: "Bildirim noktaları", acik: true, degis: (v) => { noktaAcik = v; yenile(); } },
    { ad: "Yoğunluk haritası", acik: false, degis: (v) => { isiAcik = v; yenile(); } },
  ] });

  function suzulmus() {
    return tum.filter((b) => f.durum.has(b.durum) && b.aciliyet >= f.min && (!f.ilce || b.ilce === f.ilce) &&
      (!f.birim || b.birimler.includes(f.birim)) &&
      (!f.ara || b.metin.toLocaleLowerCase("tr-TR").includes(f.ara) || String(b.id) === f.ara.replace("#", "")));
  }

  // Öncelik: açık kayıtlar önce, sonra öncelik puanı (sunucunun sıralamasıyla aynı)
  const oncelikKarsilastir = (a, b) => (Number(acikMi(b)) - Number(acikMi(a))) || (b.oncelik_puani - a.oncelik_puani) || (a.id - b.id);
  const tarihKarsilastir = (a, b) => String(a.tarih).localeCompare(String(b.tarih)) || (a.id - b.id);
  function siralaUygula(liste) {
    const l = [...liste];
    if (f.sirala === "yeni") return l.sort((a, b) => tarihKarsilastir(b, a));
    if (f.sirala === "eski") return l.sort(tarihKarsilastir);
    if (f.sirala === "aciliyet") return l.sort((a, b) => (b.aciliyet - a.aciliyet) || oncelikKarsilastir(a, b));
    return l.sort(oncelikKarsilastir);
  }

  function yenile() {
    const filtreli = suzulmus();
    // Soldaki numara her sıralamada "öncelik sırası"nı gösterir (tarihe göre dizilse de)
    const oncelikNo = new Map([...filtreli].sort(oncelikKarsilastir).map((b, i) => [b.id, i + 1]));
    const liste = siralaUygula(filtreli);
    const siraBilgi = SIRALAMA.find(([k]) => k === f.sirala);
    if (siralaSec.value !== f.sirala) siralaSec.value = f.sirala;
    if (katman) { harita.removeLayer(katman); katman = null; isaretler = {}; }
    if (isiKatman) { harita.removeLayer(isiKatman); isiKatman = null; }
    if (noktaAcik) ({ katman, isaretler } = isaretle(harita, liste, { popup: false, tikla: (b) => cekmeceAc(b) }));
    if (isiAcik && liste.length) isiKatman = L.heatLayer(liste.map((b) => [b.enlem, b.boylam, b.aciliyet / 5]), { radius: 30, blur: 22, maxZoom: 13 }).addTo(harita);
    kuyrukBaslik.textContent = f.sirala === "oncelik" ? `Öncelik sırası (${liste.length})` : `Gelen bildirimler (${liste.length})`;
    kuyrukAlt.replaceChildren(...(f.sirala === "oncelik" ? [siraBilgi[2]] : [ic("sort", 12), " ", siraBilgi[2]]));
    kuyruk.replaceChildren(...(liste.length ? liste.map((b) => h("div", { class: `q-item ${secili === b.id ? "sel" : ""}`, "data-id": b.id, onclick: () => {
        const mk = isaretler[b.id]; if (mk) harita.flyTo(mk.getLatLng(), 15, { duration: 0.7 }); cekmeceAc(b); } },
      h("div", { class: "q-rank", title: "Öncelik sırası" }, h("b", {}, oncelikNo.get(b.id)), h("small", {}, "sıra")),
      h("div", { class: "q-bar", style: `background:${urg(b.aciliyet).renk}` }),
      h("div", { class: "q-main" },
        h("div", { class: "q-top" }, h("span", { class: "id" }, `#${b.id}`), badge(b.aciliyet),
          b.bildirim_sayisi > 1 ? h("span", { class: "merge-chip", title: "Birleşen tekrar bildirimler" }, ic("copy", 11), `${b.bildirim_sayisi} bildirim`) : null,
          h("span", { class: "time", title: "Öncelik puanı" }, `${b.oncelik_puani} puan · ${zaman(b.tarih)}`)),
        h("div", { class: "q-text" }, b.metin),
        h("div", { class: "q-sub" }, statusTag(b.durum), h("span", {}, ic("pin", 13), b.ilce),
          yon ? b.birimler.map((x) => h("span", { class: "unit-mini" }, x)) : null,
          b.foto ? h("span", { title: "Fotoğraf var" }, ic("image", 13), "Fotoğraf") : null,
          b.destek_sayisi ? h("span", { title: "Destekleyen vatandaş" }, ic("users", 13), b.destek_sayisi) : null,
          !yon && b.birimler.length > 1 ? h("span", { title: b.birimler.join(", ") }, ic("building", 13), `${b.birimler.length} birim`) : null))))
      : [h("div", { class: "empty" }, h("b", {}, "Bildirim yok"), "Filtrelere uyan bildirim bulunamadı.")]));
    grafikCiz();
  }

  function cubuk(liste, renk) {
    const max = Math.max(1, ...liste.map((x) => x[1]));
    return liste.length ? liste.map(([ad, n, r]) => h("div", { class: "hbar" }, h("span", {}, ad),
      h("div", { class: "track" }, h("div", { class: "fill", style: `width:${(n / max) * 100}%;${r || renk ? `background:${r || renk}` : ""}` })), h("b", {}, n)))
      : [h("p", { class: "muted" }, "Açık bildirim yok.")];
  }
  function grafikCiz() {
    const ac = tum.filter((b) => acikMi(b) && (!f.birim || b.birimler.includes(f.birim)));
    const say = {}; ac.forEach((b) => { say[b.ilce] = (say[b.ilce] || 0) + 1; });
    ilceGrafik.replaceChildren(...cubuk(Object.entries(say).sort((a, b) => b[1] - a[1]).slice(0, 7)));
    aciliyetGrafik.replaceChildren(...cubuk([5, 4, 3, 2, 1].map((n) => [urg(n).etiket.split(" - ")[1] || n, ac.filter((b) => b.aciliyet === n).length, urg(n).renk])));
    if (yon) birimGrafik.replaceChildren(...cubuk(S.sab.birimler.map((k) => [k.ad, tum.filter((b) => acikMi(b) && b.birimler.includes(k.ad)).length]), "#1E3A8A"));
  }

  function cekmeceKapat() {
    drawer.classList.remove("open"); drawerBg.classList.remove("open"); secili = null;
    kuyruk.querySelectorAll(".sel").forEach((e) => e.classList.remove("sel"));
  }
  S.cekmeceKapat = cekmeceKapat;

  function cekmeceAc(b) {
    secili = b.id;
    let durum = b.durum;
    const durumSeg = h("div", { class: "seg" });
    const segCiz = () => durumSeg.replaceChildren(...["Yeni", "İşlemde", "Çözüldü"].map((d) =>
      h("button", { type: "button", class: durum === d ? "on" : "", onclick: () => { durum = d; segCiz(); } }, durumAd(d))));
    segCiz();
    // Reddet: gerekçe zorunlu, vatandaş kendi ekranında görür
    const redAlan = h("textarea", { class: "input", maxlength: S.sab.red_gerekce_max, style: "min-height:84px",
      placeholder: "Örn: Bildirilen alan İBB sorumluluğunda değil; ilçe belediyesine başvurunuz gerekiyor." });
    const redSayac = h("small", { class: "muted" }, `0 / ${S.sab.red_gerekce_max}`);
    redAlan.addEventListener("input", () => { redSayac.textContent = `${redAlan.value.length} / ${S.sab.red_gerekce_max}`; });
    const redOnay = h("button", { class: "btn btn-danger", type: "button" }, ic("xCircle", 15), "Reddi onayla");
    const redPanel = h("div", { class: "red-panel hidden" },
      h("label", { class: "field" }, h("span", {}, "Reddetme gerekçesi (vatandaş görecek)"), redAlan, redSayac),
      h("div", { class: "modal-foot" }, h("button", { class: "btn btn-ghost", type: "button", onclick: () => redPanel.classList.add("hidden") }, "Vazgeç"), redOnay));
    redOnay.addEventListener("click", async () => {
      const g = redAlan.value.trim();
      if (g.length < S.sab.red_gerekce_min) { toast(`Gerekçe en az ${S.sab.red_gerekce_min} karakter olmalı.`, "err"); redAlan.focus(); return; }
      redOnay.disabled = true;
      try {
        await api(`/api/birim/bildirim/${b.id}`, { method: "PATCH", body: { durum: "Reddedildi", aciliyet: Number(aciliyetSec.value), not: notAlan.value, red_gerekcesi: g } });
        toast(`#${b.id} reddedildi. Vatandaş gerekçeyi görecek.`, "ok"); cekmeceKapat(); await veriYenile();
      } catch (err) { toast(err.message, "err"); redOnay.disabled = false; }
    });
    const reddetBtn = h("button", { class: "btn btn-danger-ghost", type: "button",
      onclick: () => { redPanel.classList.remove("hidden"); redPanel.scrollIntoView({ block: "nearest", behavior: "smooth" }); redAlan.focus(); } },
      ic("xCircle", 15), "Reddet");
    const aciliyetSec = h("select", { class: "input" }, ...[5, 4, 3, 2, 1].map((n) => h("option", { value: n, selected: n === b.aciliyet }, urg(n).etiket)));
    const notAlan = h("textarea", { class: "input", maxlength: 500, style: "min-height:80px", placeholder: "Örn: Ekip yönlendirildi, yarın sabah müdahale edilecek." });
    notAlan.value = b.birim_notu || "";
    const kaydet = h("button", { class: "btn btn-primary btn-block" }, "Değişiklikleri kaydet");
    kaydet.addEventListener("click", async () => {
      kaydet.disabled = true;
      try {
        await api(`/api/birim/bildirim/${b.id}`, { method: "PATCH", body: { durum, aciliyet: Number(aciliyetSec.value), not: notAlan.value } });
        toast(`#${b.id} güncellendi.`, "ok"); cekmeceKapat(); await veriYenile();
      } catch (err) { toast(err.message, "err"); kaydet.disabled = false; }
    });
    // Vatandaş fotoğrafı: yüksek kaliteli önizleme + tam ekran inceleme
    const fotoBlok = b.foto
      ? h("div", { class: "photo-box", onclick: () => lightbox(fotoUrl(b.foto), `Bildirim #${b.id} · vatandaş fotoğrafı`), title: "Büyütmek için tıklayın" },
          h("img", { src: fotoUrl(b.foto), alt: `Bildirim #${b.id} fotoğrafı` }), h("span", { class: "zoom" }, ic("zoom", 14), "Büyüt"))
      : h("div", { class: "no-photo" }, ic("imageOff", 20), "Vatandaş görsel eklemedi.");
    const mudahale = yon
      ? h("div", { class: "form-sec" }, h("h4", {}, "Durum"),
          h("div", { class: "readonly-note" }, ic("info", 16), h("span", {}, "Koordinasyon görünümü salt okunurdur. Durum güncellemesini ilgili birim yapar: ", h("b", {}, b.birimler.join(", ")))),
          b.birim_notu ? h("div", { class: "note" }, h("b", {}, "Birimin notu: "), b.birim_notu) : null)
      : h("div", { class: "form-sec" }, h("h4", {}, "Müdahale"),
          b.durum === "Reddedildi" ? h("div", { class: "readonly-note" }, ic("info", 16),
            h("span", {}, "Bu başvuru reddedildi. Yeniden açmak için aşağıdan bir durum seçip kaydedin.")) : null,
          h("div", { class: "field" }, h("span", {}, "Durum"), durumSeg),
          h("label", { class: "field" }, h("span", {}, "Aciliyet (personel düzeltebilir)"), aciliyetSec),
          h("label", { class: "field" }, h("span", {}, "Vatandaşa not"), notAlan),
          redPanel);
    drawer.replaceChildren(
      h("div", { class: "drawer-head" }, h("div", {}, h("div", { class: "meta-line" }, `${b.kategoriler.join(", ")} · ${zaman(b.tarih)}`),
        h("h3", {}, `Bildirim #${b.id}`), h("div", { style: "margin-top:8px;display:flex;gap:6px;flex-wrap:wrap" }, badge(b.aciliyet), statusTag(b.durum))),
        h("button", { class: "icon-btn", onclick: cekmeceKapat, "aria-label": "Kapat" }, ic("x", 18))),
      h("div", { class: "drawer-body" },
        fotoBlok,
        b.yuz_bulanik ? h("div", { style: "margin:-6px 0 12px" }, h("span", { class: "kvkk-tag" }, ic("shield", 13), `KVKK: ${b.yuz_bulanik} yüz otomatik bulanıklaştırıldı`)) : null,
        h("p", { class: "txt" }, b.metin),
        b.etiketler.length ? h("div", { class: "tags-line" }, ...b.etiketler.map(tagEl)) : null,
        h("div", { class: "kv" },
          h("div", {}, h("span", {}, "Öncelik puanı"), h("b", {}, `${b.oncelik_puani}`)),
          h("div", {}, h("span", {}, "Vatandaşın derecesi"), h("b", {}, b.vatandas_derecesi ? `${b.vatandas_derecesi} / 5` : "Belirtilmedi")),
          h("div", {}, h("span", {}, "İlçe"), h("b", {}, b.ilce)),
          h("div", {}, h("span", {}, "Konum"), h("b", {}, `${b.enlem.toFixed(4)}, ${b.boylam.toFixed(4)}`)),
          h("div", {}, h("span", {}, "Destekleyen"), h("b", {}, `${b.destek_sayisi} vatandaş`)),
          h("div", {}, h("span", {}, "Kaynak"), h("b", {}, b.kaynak === "uygulama" ? "Vatandaş" : b.kaynak === "api" ? "API (mobil / yapay zekâ)" : "Veri seti")),
          h("div", { style: "grid-column:1/-1" }, h("span", {}, "Yönlendirilen birimler"), h("b", {}, b.birimler.join(", ")))),
        b.durum === "Reddedildi" && b.red_gerekcesi ? h("div", { class: "red-kutu" }, ic("xCircle", 15),
          h("div", {}, h("b", {}, `Reddetme gerekçesi${b.red_eden ? ` (${b.red_eden})` : ""}`), h("span", {}, b.red_gerekcesi))) : null,
        b.gerekce ? h("div", { class: "ai-box" }, h("b", {}, ic("ai", 15), "Yapay zekâ gerekçesi"), b.gerekce) : null,
        puanTablo(b),
        b.notlar && b.notlar.length ? h("ul", { class: "kurallar" }, ...b.notlar.map((n) => h("li", {}, ic("info", 13), n))) : null,
        b.ekler && b.ekler.length ? h("div", {}, h("h4", { style: "font-size:14px;margin:4px 0 8px" }, `Birleşen tekrar bildirimler (${b.ekler.length})`),
          h("div", { class: "ekler" }, ...b.ekler.map((e) => h("div", { class: "ek" },
            e.foto ? h("img", { src: fotoUrl(e.foto), alt: "Tekrar bildirim fotoğrafı", onclick: () => lightbox(fotoUrl(e.foto), `Bildirim #${e.id}`) }) : null,
            h("div", {}, h("div", { class: "meta-line" }, `#${e.id} · ${zaman(e.tarih)}`), h("div", {}, e.metin)))))) : null,
        mudahale),
      yon ? null : h("div", { class: "drawer-foot two" }, reddetBtn, kaydet));
    drawer.classList.add("open"); drawerBg.classList.add("open");
    kuyruk.querySelectorAll(".q-item").forEach((e) => e.classList.toggle("sel", e.dataset.id === String(b.id)));
  }

  function puanTablo(b) {
    const AP = { 5: 100, 4: 60, 3: 30, 2: 10, 1: 5 };
    const tekrar = Math.min(b.bildirim_sayisi - 1, 10) * 3, destek = Math.min(b.destek_sayisi, 10) * 2;
    const bekleme = Math.max(0, b.oncelik_puani - AP[b.aciliyet] - tekrar - destek);
    const satir = (ad, v) => h("div", {}, h("span", {}, ad), h("span", {}, `+${(+v).toFixed(1).replace(".0", "")}`));
    return h("div", { class: "puan-tablo" }, satir(`Aciliyet (${b.aciliyet}/5)`, AP[b.aciliyet]),
      satir(`Tekrar bildirim (${b.bildirim_sayisi - 1})`, tekrar), satir(`Vatandaş desteği (${b.destek_sayisi})`, destek),
      satir("Bekleme süresi", bekleme), h("div", { class: "top" }, h("span", {}, "Öncelik puanı"), h("span", {}, String(b.oncelik_puani))));
  }

  async function veriYenile(vurgu, yoklama = false) {
    try {
      const v = await api(yon ? "/api/yonetici/bildirimler" : "/api/birim/bildirimler");
      if (yoklama) {  // canlı akış yoksa: yeni gelen kayıtları ve durum değişikliklerini kendimiz fark ederiz
        const eski = new Map(tum.map((b) => [b.id, b]));
        const yeniler = v.bildirimler.filter((b) => !eski.has(b.id));
        for (const b of yeniler.slice(0, 3)) toast(`Yeni bildirim #${b.id} · öncelik ${b.aciliyet}/5`, b.aciliyet >= 5 ? "err" : "");
        if (yeniler.length) vurgu = yeniler[0].id;
        const degisen = v.bildirimler.filter((b) => eski.has(b.id) && (eski.get(b.id).durum !== b.durum || eski.get(b.id).bildirim_sayisi !== b.bildirim_sayisi));
        if (!yeniler.length && !degisen.length && v.bildirimler.length === tum.length) return;
      }
      tum.splice(0, tum.length, ...v.bildirimler);
      kpiCiz(); if (yon) birimCiz(); yenile();
      if (vurgu) { const el = kuyruk.querySelector(`.q-item[data-id="${vurgu}"]`); if (el) { el.classList.add("flash"); el.scrollIntoView({ block: "nearest" }); } }
    } catch { /* bağlantı geçici olarak kesildi */ }
  }

  // Canlı akış: yeni bildirimler ve güncellemeler sayfa yenilenmeden düşer
  let akisBagli = false;
  S.yoklama = setInterval(() => {  // yedek: canlı akış bağlı değilse düzenli yenile (ör. internet linkinden girenler)
    if (!akisBagli && document.visibilityState === "visible") veriYenile(null, true);
  }, YOKLAMA_MS);
  if (TUNEL || !window.EventSource) {
    canli.replaceChildren(h("i"), "Otomatik yenileme"); canli.classList.remove("hidden");
  } else {
    const akis = new EventSource("/api/akis");
    S.akis = akis;
    akis.addEventListener("bagli", () => { akisBagli = true; canli.replaceChildren(h("i"), "Canlı"); canli.classList.remove("hidden"); });
    akis.addEventListener("yeni", (e) => { const v = JSON.parse(e.data);
      toast(`Yeni bildirim #${v.id} · öncelik ${v.aciliyet}/5`, v.aciliyet >= 5 ? "err" : ""); veriYenile(v.id); });
    akis.addEventListener("guncellendi", (e) => { const v = JSON.parse(e.data);
      if (v.birlesti) toast(`#${v.id} kaydına yeni bir tekrar bildirim eklendi`);
      else if (v.birim && v.birim !== S.me.birim) toast(`#${v.id}: ${v.birim} durumu "${durumAd(v.durum)}" yaptı`);
      veriYenile(v.birlesti ? v.id : null); });
    akis.addEventListener("iptal", (e) => { const v = JSON.parse(e.data);
      toast(v.yeni_ana ? `#${v.iptal_edilen} vatandaş tarafından iptal edildi; kayıt #${v.yeni_ana} üzerinden sürüyor`
        : `#${v.iptal_edilen} vatandaş tarafından iptal edildi ve listeden çıkarıldı`);
      if (secili === v.iptal_edilen) cekmeceKapat();
      veriYenile(v.yeni_ana); });
    akis.onerror = () => { akisBagli = false; canli.replaceChildren(h("i"), "Otomatik yenileme"); };
  }

  yenile();
  if (tum.length) harita.fitBounds(L.latLngBounds(tum.map((b) => [b.enlem, b.boylam])).pad(0.1));
}

/* ================================================================
   YÖNLENDİRME
   ================================================================ */
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && S.cekmeceKapat) S.cekmeceKapat(); });

/* Vatandaş: birimin yaptığı durum güncellemeleri canlı gelir (başka bilgisayardan yapılsa da) */
function vatandasAkis() {
  if (S.yoklama) return;
  // Yedek: canlı akış yoksa (internet linki) "Bildirimlerim" düzenli yenilenir, durum değişince haber verilir
  S.yoklama = setInterval(async () => {
    if (S.akisBagli || S.sayfa !== "bildirimlerim" || document.visibilityState !== "visible" || !S.sonDurumlar) return;
    try {
      const liste = await api("/api/bildirimlerim");
      const degisen = liste.filter((b) => S.sonDurumlar.has(b.id) && S.sonDurumlar.get(b.id) !== b.durum);
      for (const b of degisen.slice(0, 3)) toast(`Bildiriminizin durumu güncellendi: ${durumAd(b.durum)}`, b.durum === "Reddedildi" ? "err" : "ok");
      if (degisen.length && S.sayfa === "bildirimlerim") await bildirimlerimEkrani();
    } catch { /* geçici bağlantı sorunu */ }
  }, YOKLAMA_MS + 2000);
  if (TUNEL || !window.EventSource || S.akis) return;
  const akis = new EventSource("/api/akis");
  akis.addEventListener("bagli", () => { S.akisBagli = true; });
  akis.onerror = () => { S.akisBagli = false; };
  S.akis = akis;
  akis.addEventListener("guncellendi", (e) => {
    const v = JSON.parse(e.data);
    if (!v.durum) return;
    toast(`Bildiriminizin durumu güncellendi: ${durumAd(v.durum)}${v.birim ? ` (${v.birim})` : ""}`, v.durum === "Reddedildi" ? "err" : "ok");
    if (S.sayfa === "bildirimlerim") bildirimlerimEkrani().catch(() => {});
  });
}

/* Sunucu bilgisayarında (127.0.0.1) köşede durum kartı: internete açık mı, link ne?
   Başka bilgisayarlardan (link ya da ağ adresiyle) girenler bu kartı görmez. */
function paylasimKarti() {
  if (TUNEL || !["127.0.0.1", "localhost"].includes(location.hostname)) return;
  const kart = h("div", { class: "paylasim-karti" });
  document.body.append(kart);
  const kopyala = async (link) => {
    try { await navigator.clipboard.writeText(link); toast("Link kopyalandı. Arkadaşlarınıza gönderin.", "ok"); } catch { toast(link); }
  };
  const ciz = () => {
    if (S.sab.genel_adres) {
      kart.className = "paylasim-karti acik";
      kart.replaceChildren(ic("route", 16), h("div", {},
        h("b", {}, "İnternette açık: herkes bu linkten girsin"),
        h("a", { href: S.sab.genel_adres, target: "_blank", rel: "noopener" }, S.sab.genel_adres.replace("https://", ""))),
        h("button", { class: "btn btn-primary btn-sm", type: "button", onclick: () => kopyala(S.sab.genel_adres) }, "Kopyala"));
    } else if (S.sab.online_istendi) {
      kart.className = "paylasim-karti bekliyor";
      kart.replaceChildren(h("span", { class: "spinner" }), h("div", {}, h("b", {}, "İnternet linki hazırlanıyor…"),
        h("span", {}, "Birkaç saniye sürer. Olmazsa siyah pencereye bakın.")));
    } else {
      kart.className = "paylasim-karti yerel";
      kart.replaceChildren(ic("alert", 16), h("div", {}, h("b", {}, "Yalnızca bu bilgisayarda açık"),
        h("span", {}, "Başka bilgisayarlardan yapılan bildirimler burada görünmez. İnternete açmak için siyah pencereyi kapatıp ONLINE_BASLAT.bat ile açın.")),
        h("button", { class: "icon-btn", type: "button", "aria-label": "Kapat", onclick: () => kart.remove() }, ic("x", 14)));
    }
  };
  ciz();
  if (!S.sab.genel_adres && S.sab.online_istendi) {
    let deneme = 0;
    const bekle = setInterval(async () => {
      deneme++;
      try {
        const sab = await api("/api/sabitler");
        if (sab.genel_adres) { S.sab.genel_adres = sab.genel_adres; clearInterval(bekle); ciz(); }
      } catch { /* sunucu hazır değil */ }
      if (deneme > 40) {
        clearInterval(bekle);
        kart.className = "paylasim-karti yerel";
        kart.replaceChildren(ic("alert", 16), h("div", {}, h("b", {}, "İnternet linki açılamadı"),
          h("span", {}, "Uygulama bu bilgisayarda çalışıyor. Siyah penceredeki mesajın ekran görüntüsünü alın.")));
      }
    }, 3000);
  }
}

async function route(hedef) {
  if (S.akis) { S.akis.close(); S.akis = null; }
  if (S.yoklama) { clearInterval(S.yoklama); S.yoklama = null; }
  S.akisBagli = false; S.sonDurumlar = null;
  document.body.classList.remove("panel-modu");
  document.querySelectorAll(".drawer, .drawer-bg").forEach((e) => e.remove());
  document.body.classList.toggle("auth-mode", !S.me);
  S.cekmeceKapat = null; S.sayfa = null;
  document.querySelectorAll(".modal-bg").forEach((e) => e.remove());
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  window.scrollTo(0, 0);
  try {
    if (!S.me) return await girisEkrani();
    if (S.me.rol === "birim" || S.me.rol === "yonetici") return await birimEkrani();
    vatandasAkis();
    if (hedef === "bildirimlerim") return await bildirimlerimEkrani();
    return bildirEkrani();
  } catch (err) {
    toast(err.message, "err");
  }
}

(async function basla() {
  try {
    S.sab = await api("/api/sabitler");
    if (S.sab.surum !== SURUM) {
      $app.replaceChildren(h("div", { class: "card card-pad version-err" }, ic("alert", 32),
        h("b", {}, "Uygulamanın eski bir sürümü çalışıyor"),
        h("p", { class: "muted" }, "Açık olan tüm siyah (komut) pencerelerini kapatın, yeni klasördeki BASLAT.bat dosyasını çalıştırın ve bu sayfada Ctrl + F5'e basın.")));
      return;
    }
    const b = await api("/api/ben");
    if (b.kullanici) { S.me = b.kullanici; S.csrf = b.csrf; }
    gorselVarMi(KURUM_LOGO).then((var_) => document.body.classList.toggle("logo-var", var_));
    paylasimKarti();
  } catch {
    $app.replaceChildren(h("div", { class: "page" }, h("div", { class: "card empty" }, h("b", {}, "Sunucuya ulaşılamadı"), "Uygulamanın çalıştığından emin olun.")));
    return;
  }
  route();
})();
