/* ============================================================
   Şehir Nabzı · Mobil temel (Alperen)
   Ortak kod: DOM yardımcısı, sunucu istekleri, oturum, ekran kaydı, alt sekmeler, giriş/kayıt,
   telefona ekleme. Ekranlar ekranlar/*.js dosyalarında SN.ekranEkle({...}) ile kaydolur.
   Bu dosyayı yalnızca Alperen değiştirir; ortak bir şeye ihtiyacın olursa ona söyle (MOBIL_REHBER.md).

   Güvenlik kuralları (masaüstüyle aynı):
   - innerHTML yok: kullanıcıdan gelen yazılar her zaman SN.h ile düz metin olarak basılır.
   - Satır içi olay (onclick="...") ve satır içi <script> yok: CSP izin vermez. Olaylar JS'te bağlanır.
   - Veri değiştiren her istek X-CSRF-Token başlığı taşır: SN.api bunu kendisi ekler.
   ============================================================ */
"use strict";

(function () {
  const SURUM = "m2"; // sw.js içindeki SURUM ile birlikte artırın

  // kutu.replaceChildren(a, kosul ? b : null) yazınca ekrana "null" yazısı çıkmasın (masaüstündeki gibi):
  // null / undefined / false olan öğeler atlanır. append için de aynısı.
  for (const ad of ["replaceChildren", "append"]) {
    const asil = Element.prototype[ad];
    Element.prototype[ad] = function (...ogeler) {
      return asil.apply(this, ogeler.flat().filter((x) => x !== null && x !== undefined && x !== false));
    };
  }

  const durum = {
    ben: null, csrf: null, sab: null,
    ekranlar: [],        // SN.ekranEkle ile kaydolan ekranlar (sıraya göre)
    kutular: {},         // ekran adı -> kutusu. Sekme değişince ekran silinmez: yazılanlar kaybolmaz
    aktif: null,
    kurulumOlayi: null,  // tarayıcının "ana ekrana ekle" olayı (Android Chrome)
    kok: null, icerik: null, sekmeler: null, kurBandi: null, toastlar: null,
  };

  /* ================================================================
     DOM yardımcısı: SN.h("button", { class: "btn", onclick: fn }, "Yazı", başkaÖğe)
     Yazılar her zaman metin düğümü olur (HTML olarak yorumlanmaz).
     ================================================================ */
  function h(etiket, ozellikler, ...cocuklar) {
    const el = document.createElement(etiket);
    for (const [ad, deger] of Object.entries(ozellikler || {})) {
      if (deger === null || deger === undefined || deger === false) continue;
      if (ad === "class") el.className = deger;
      else if (ad === "style") el.style.cssText = deger;
      else if (ad.startsWith("on") && typeof deger === "function") el.addEventListener(ad.slice(2), deger);
      else el.setAttribute(ad, deger === true ? "" : deger);
    }
    for (const cocuk of cocuklar.flat()) {
      if (cocuk === null || cocuk === undefined || cocuk === false) continue;
      el.append(cocuk instanceof Node ? cocuk : document.createTextNode(String(cocuk)));
    }
    return el;
  }

  // İnce çizgili ikonlar (Lucide tarzı, masaüstüyle aynı görünüm). Yeni ikon gerekirse Alperen'e söyle.
  const IKON = {
    camera: "M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3zM12 16a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    image: "M3 5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM21 15l-5-5L5 21M9 11a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
    pin: "M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0zM12 13a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    target: "M12 2v3M12 19v3M2 12h3M19 12h3M12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10z",
    send: "M22 2 11 13M22 2l-7 20-4-9-9-4z",
    check: "M20 6 9 17l-5-5",
    checkCircle: "M22 11.08V12a10 10 0 1 1-5.93-9.14M22 4 12 14.01l-3-3",
    x: "M18 6 6 18M6 6l12 12",
    alert: "m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3zM12 9v4M12 17h.01",
    info: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 16v-4M12 8h.01",
    ai: "M12 3v2M12 19v2M5 12H3M21 12h-2M7 7 5.5 5.5M18.5 18.5 17 17M7 17l-1.5 1.5M18.5 5.5 17 7M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
    route: "M6 19a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM9 16h6a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h2",
    inbox: "M22 12h-6l-2 3h-4l-2-3H2M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z",
    thumbs: "M7 10v12M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88z",
    refresh: "M21 12a9 9 0 1 1-2.64-6.36L21 8M21 3v5h-5",
    clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 6v6l4 2",
    shield: "M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z",
    ban: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM4.93 4.93l14.14 14.14",
    xCircle: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM15 9l-6 6M9 9l6 6",
    out: "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9",
    monitor: "M20 3H4a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2zM8 21h8M12 17v4",
    download: "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3",
    share: "M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M16 6l-4-4-4 4M12 2v13",
    user: "M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
    users: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75",
    chevronRight: "m9 18 6-6-6-6",
    chevronDown: "m6 9 6 6 6-6",
    plus: "M12 5v14M5 12h14",
    road: "M5 21 9 3M19 21 15 3M12 4v2M12 10v3M12 17v3",
    trash: "M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2",
    droplet: "M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z",
    zap: "M13 2 3 14h9l-1 8 10-12h-9l1-8z",
    tag: "M12.59 2.59A2 2 0 0 0 11.17 2H4a2 2 0 0 0-2 2v7.17a2 2 0 0 0 .59 1.42l8.7 8.7a2.43 2.43 0 0 0 3.42 0l6.58-6.58a2.43 2.43 0 0 0 0-3.42zM7.5 8a.5.5 0 1 0 0-1 .5.5 0 0 0 0 1z",
    siren: "M7 18v-6a5 5 0 1 1 10 0v6M5 21a1 1 0 0 1-1-1v-1a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v1a1 1 0 0 1-1 1zM21 12h1M18.5 4.5 18 5M2 12h1M12 2v1M4.93 4.93l.71.71",
    building: "M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18zM6 12H4a2 2 0 0 0-2 2v8h4M18 9h2a2 2 0 0 1 2 2v11h-4M10 6h4M10 10h4M10 14h4M10 18h4",
  };
  function ic(ad, boyut = 20, kalinlik = 1.9) {
    const ns = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(ns, "svg");
    for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", width: boyut, height: boyut, fill: "none", stroke: "currentColor",
      "stroke-width": kalinlik, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" })) s.setAttribute(k, v);
    const p = document.createElementNS(ns, "path");
    p.setAttribute("d", IKON[ad] || IKON.info);
    s.append(p);
    return s;
  }

  /* ================================================================
     Sunucu istekleri: const veri = await SN.api("/api/bildirimlerim")
     Hata olursa anlaşılır bir mesajla Error fırlatır (err.message ekranda gösterilebilir).
     ================================================================ */
  function hataYap(mesaj, kod) { const e = new Error(mesaj); e.durumKodu = kod; return e; }

  async function api(yol, { method = "GET", body, form } = {}, tekrar = false) {
    const secenek = { method, headers: {}, credentials: "same-origin" };
    if (method !== "GET") secenek.headers["X-CSRF-Token"] = durum.csrf || "";
    if (form) secenek.body = form;
    else if (body !== undefined) { secenek.headers["Content-Type"] = "application/json"; secenek.body = JSON.stringify(body); }
    let yanit;
    try { yanit = await fetch(yol, secenek); }
    catch { throw hataYap("Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.", 0); }
    let veri = null;
    try { veri = await yanit.json(); } catch { /* boş yanıt */ }
    // Güvenlik anahtarı eskidiyse (ör. başka sekmede yeniden giriş yapıldı) tazele ve isteği bir kez tekrarla
    if (yanit.status === 403 && !tekrar && method !== "GET" && yanit.headers.get("X-Hata-Kodu") === "csrf") {
      const ben = await fetch("/api/ben", { credentials: "same-origin" }).then((x) => x.json()).catch(() => null);
      if (ben && ben.kullanici && durum.ben && ben.kullanici.kullanici_adi === durum.ben.kullanici_adi) {
        durum.csrf = ben.csrf;
        return api(yol, { method, body, form }, true);
      }
      oturumBitti();
      throw hataYap("Oturumunuz sona erdi. Lütfen tekrar giriş yapın.", 401);
    }
    if (yanit.status === 401 && durum.ben) {
      oturumBitti();
      throw hataYap("Oturumunuz sona erdi. Lütfen tekrar giriş yapın.", 401);
    }
    if (!yanit.ok) {
      let mesaj = (veri && veri.hata) || (yanit.status >= 500 ? "Sunucuda bir sorun oluştu. Lütfen biraz sonra tekrar deneyin." : "Bir hata oluştu.");
      if (veri && Array.isArray(veri.detail)) mesaj = "Girdiğiniz bilgilerden biri eksik, çok uzun veya geçersiz.";
      throw hataYap(typeof mesaj === "string" ? mesaj : "Bir hata oluştu.", yanit.status);
    }
    return veri;
  }

  /* ================================================================
     Küçük arayüz parçaları
     ================================================================ */
  function toast(mesaj, tur = "") {
    if (!durum.toastlar) return;
    const t = h("div", { class: `toast ${tur}`, role: "status" }, mesaj);
    durum.toastlar.append(t);
    setTimeout(() => t.remove(), 4200);
  }

  // tur: "hata" | "bilgi" | "basari" | "dikkat"
  function uyari(tur, ...icerik) {
    const ikon = { hata: "alert", bilgi: "info", basari: "checkCircle", dikkat: "alert" }[tur] || "info";
    return h("div", { class: `uyari ${tur}`, role: tur === "hata" ? "alert" : null }, ic(ikon, 18), h("div", {}, ...icerik));
  }

  function yukleniyor(metin = "Yükleniyor…") {
    return h("div", { class: "yukleniyor" }, h("span", { class: "donen" }), metin);
  }

  // SN.bos({ ikon: "inbox", baslik: "...", metin: "...", dugme: { yazi: "...", tikla: fn } })
  function bos({ ikon = "info", baslik, metin, dugme } = {}) {
    return h("div", { class: "bos" },
      h("div", { class: "bos-ikon" }, ic(ikon, 28)),
      baslik ? h("h3", {}, baslik) : null,
      metin ? h("p", {}, metin) : null,
      dugme ? h("button", { class: "btn btn-ana", type: "button", onclick: dugme.tikla }, dugme.yazi) : null);
  }

  // Bir kutunun içeriğini hata mesajı + "Tekrar dene" ile değiştirir
  function hataGoster(kutu, err, tekrarDene) {
    kutu.replaceChildren(uyari("hata", h("div", {}, (err && err.message) || "Bir hata oluştu."),
      tekrarDene ? h("button", { class: "btn btn-ikincil btn-kucuk", type: "button", onclick: tekrarDene }, ic("refresh", 16), "Tekrar dene") : null));
  }

  // Alttan açılan pencere. Döner: { kapat, kutu }
  function pencere(icerik, { kapaninca } = {}) {
    const kutu = h("div", { class: "pencere", role: "dialog", "aria-modal": "true" }, h("div", { class: "pencere-tutamak" }), icerik);
    const perde = h("div", { class: "perde" }, kutu);
    let acik = true;
    const esc = (e) => { if (e.key === "Escape") kapat(); };
    function kapat() {
      if (!acik) return;
      acik = false;
      perde.remove();
      document.removeEventListener("keydown", esc);
      if (kapaninca) kapaninca();
    }
    perde.addEventListener("click", (e) => { if (e.target === perde) kapat(); });
    document.addEventListener("keydown", esc);
    document.body.append(perde);
    return { kapat, kutu };
  }

  // const evet = await SN.onay("Başlık", "Açıklama", { evet: "Sil", tehlike: true })
  function onay(baslik, metin, { evet = "Evet", hayir = "Vazgeç", tehlike = false } = {}) {
    return new Promise((coz) => {
      let sonuc = false;
      const p = pencere([
        h("h3", {}, baslik),
        h("p", {}, metin),
        h("button", { class: `btn btn-blok ${tehlike ? "btn-tehlike-dolu" : "btn-ana"}`, type: "button", onclick: () => { sonuc = true; p.kapat(); } }, evet),
        h("button", { class: "btn btn-blok btn-ikincil", type: "button", onclick: () => p.kapat() }, hayir),
      ], { kapaninca: () => coz(sonuc) });
    });
  }

  /* ================================================================
     Veri biçimleri (masaüstüyle aynı adlar ve renkler)
     ================================================================ */
  const DURUM_SINIF = { "Yeni": "yeni", "İşlemde": "islemde", "Çözüldü": "cozuldu", "Reddedildi": "reddedildi", "İptal Edildi": "iptal" };
  const durumAdi = (d) => ((durum.sab && durum.sab.durum_etiket) || {})[d] || d; // "Yeni" ekranda "Beklemede"
  const durumEtiketi = (d) => h("span", { class: `durum ${DURUM_SINIF[d] || ""}` }, durumAdi(d));
  const acikMi = (d) => ((durum.sab && durum.sab.acik_durumlar) || ["Yeni", "İşlemde"]).includes(d);
  function aciliyetBilgi(n) {
    const a = (durum.sab && durum.sab.aciliyet[String(n)]) || { renk: "#64748B", etiket: String(n) };
    return { renk: a.renk, etiket: a.etiket, kisa: a.etiket.split(" - ")[1] || a.etiket };
  }
  const aciliyetRozeti = (n) => h("span", { class: `rozet u${n}` }, aciliyetBilgi(n).etiket);
  const KATEGORI_IKON = { "Yol ve kaldırım": "road", "Çöp ve temizlik": "trash", "Su ve kanalizasyon": "droplet", "Elektrik ve aydınlatma": "zap" };
  const kategoriIkonu = (k) => KATEGORI_IKON[k] || "info";
  const fotoUrl = (ad) => `/api/foto/${encodeURIComponent(ad)}`;

  function zaman(iso) {
    const d = new Date(iso), fark = (Date.now() - d) / 60000;
    if (Number.isNaN(fark)) return "";
    if (fark < 1) return "az önce";
    if (fark < 60) return `${Math.floor(fark)} dk önce`;
    if (fark < 1440) return `${Math.floor(fark / 60)} sa önce`;
    return d.toLocaleDateString("tr-TR", { day: "numeric", month: "short" }) + " " +
      d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  }
  const mesafeYaz = (m) => (m < 1000 ? `${Math.round(m)} m` : `${(m / 1000).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} km`);

  /* ================================================================
     Konum ve harita
     ================================================================ */
  function istanbuldaMi(lat, lng) {
    const s = durum.sab.sinir;
    return lat >= s.enlem_min && lat <= s.enlem_max && lng >= s.boylam_min && lng <= s.boylam_max;
  }
  // Kara / deniz: denizin üstüne konum seçilemez. Veri: /static/veri/istanbul-kara.json (OpenStreetMap ilçe
  // sınırları, ODbL; kıyıda ~40 m tolerans). Sunucu da kontrol eder; veri inmediyse tarayıcı engellemez.
  let kara = null, karaSozu = null;
  function karaVerisiYukle() {
    if (!karaSozu) {
      karaSozu = fetch((durum.sab && durum.sab.kara_verisi) || "/static/veri/istanbul-kara.json", { credentials: "same-origin" })
        .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
        .then((v) => {
          kara = v.poligonlar.map((duz) => {
            const xs = [], ys = [];
            for (let i = 0; i < duz.length; i += 2) { xs.push(duz[i]); ys.push(duz[i + 1]); }
            return { minx: Math.min(...xs), maxx: Math.max(...xs), miny: Math.min(...ys), maxy: Math.max(...ys), xs, ys };
          });
        })
        .catch(() => { kara = []; karaSozu = null; });
    }
    return karaSozu;
  }
  function karadaMi(lat, lng) {
    if (!kara || !kara.length) return true;
    for (const p of kara) {
      if (lng < p.minx || lng > p.maxx || lat < p.miny || lat > p.maxy) continue;
      let icinde = false;
      for (let i = 0, j = p.xs.length - 1; i < p.xs.length; j = i++) {
        if ((p.ys[i] > lat) !== (p.ys[j] > lat) && lng < (p.xs[j] - p.xs[i]) * (lat - p.ys[i]) / (p.ys[j] - p.ys[i]) + p.xs[i]) icinde = !icinde;
      }
      if (icinde) return true;
    }
    return false;
  }
  function enYakinIlce(lat, lng) {
    let en = null, d = Infinity;
    for (const [ad, [a, b]] of Object.entries(durum.sab.ilceler)) {
      const x = (a - lat) ** 2 + ((b - lng) * 0.75) ** 2;
      if (x < d) { d = x; en = ad; }
    }
    return en;
  }

  // const { lat, lng, dogruluk } = await SN.konumAl()  — izin yoksa / alınamazsa anlaşılır mesajla hata
  function konumAl({ zamanAsimi = 12000 } = {}) {
    return new Promise((coz, reddet) => {
      if (!window.isSecureContext) return reddet(hataYap("Konum yalnızca güvenli (https) bağlantıda alınabilir. Haritaya dokunarak seçebilirsiniz.", 0));
      if (!navigator.geolocation) return reddet(hataYap("Telefonunuz konum özelliğini desteklemiyor. Haritaya dokunarak seçebilirsiniz.", 0));
      navigator.geolocation.getCurrentPosition(
        (p) => {
          const k = { lat: p.coords.latitude, lng: p.coords.longitude, dogruluk: Math.round(p.coords.accuracy || 0) };
          if (!istanbuldaMi(k.lat, k.lng)) return reddet(hataYap("Bulunduğunuz konum İstanbul sınırları dışında görünüyor. Haritadan seçebilirsiniz.", 0));
          if (!karadaMi(k.lat, k.lng)) return reddet(hataYap("Konumunuz denizde görünüyor (vapurda olabilirsiniz). Haritaya dokunarak sorunun olduğu yeri seçin.", 0));
          coz(k);
        },
        (e) => reddet(hataYap(e && e.code === 1
          ? "Konum izni verilmedi. Haritaya dokunarak konumu seçebilirsiniz."
          : "Konumunuz alınamadı. Haritaya dokunarak seçebilirsiniz.", 0)),
        { enableHighAccuracy: true, timeout: zamanAsimi, maximumAge: 30000 });
    });
  }

  const OSM = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
  const ESRI_SOKAK = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}";

  // const harita = SN.harita(kutu, { merkez: [41.01, 28.97], zoom: 15 })  — Leaflet haritası döner
  function harita(el, { merkez, zoom = 11 } = {}) {
    if (!window.L) { el.replaceChildren(uyari("hata", "Harita yüklenemedi.")); return null; }
    const s = durum.sab.sinir;
    const sinir = L.latLngBounds([s.enlem_min, s.boylam_min], [s.enlem_max, s.boylam_max]);
    const m = L.map(el, { maxBounds: sinir.pad(0.05), maxBoundsViscosity: 1, minZoom: 9 }).setView(merkez || durum.sab.merkez, zoom);
    m.attributionControl.setPrefix(false);
    let katman = L.tileLayer(OSM, { maxZoom: 19, attribution: "© OpenStreetMap katkıda bulunanlar", referrerPolicy: "strict-origin-when-cross-origin" }).addTo(m);
    let hata = 0;
    katman.on("tileerror", () => {
      if (++hata !== 4) return;  // OpenStreetMap'e ulaşılamıyorsa yedek sokak haritası
      m.removeLayer(katman);
      katman = L.tileLayer(ESRI_SOKAK, { maxZoom: 19, attribution: "Harita © Esri" }).addTo(m);
    });
    return m;
  }
  // Haritadaki mavi iğne (masaüstündeki gibi)
  const pinIkonu = () => L.divIcon({ className: "", html: h("div", { class: "sn-pin" }), iconSize: [26, 26], iconAnchor: [13, 31] });

  /* ================================================================
     Ekranlar: SN.ekranEkle({ ad, baslik, sekme, aciklama, ikon, sira, ciz(kutu), gosterildi(kutu), gizlendi(kutu) })
     ciz: ekran ilk açıldığında bir kez; gosterildi: sekmeye her gelindiğinde (ör. listeyi yenilemek için)
     ================================================================ */
  function ekranEkle(tanim) {
    if (!tanim || !tanim.ad || typeof tanim.ciz !== "function") {
      console.error("SN.ekranEkle: 'ad' ve 'ciz(kutu)' gerekli", tanim);
      return;
    }
    if (durum.ekranlar.some((e) => e.ad === tanim.ad)) {
      console.error(`SN.ekranEkle: "${tanim.ad}" adlı bir ekran zaten var`);
      return;
    }
    durum.ekranlar.push({ sira: 50, ikon: "info", baslik: tanim.ad, ...tanim });
    durum.ekranlar.sort((a, b) => a.sira - b.sira);
  }

  function git(ad) {
    if (location.hash !== `#${ad}`) location.hash = ad;
    else goster(ad);
  }
  function adrestekiEkran() {
    const ad = decodeURIComponent(location.hash.slice(1));
    return durum.ekranlar.some((e) => e.ad === ad) ? ad : (durum.ekranlar[0] && durum.ekranlar[0].ad);
  }

  async function goster(ad) {
    if (!durum.ben || !durum.icerik) return;
    const ekran = durum.ekranlar.find((e) => e.ad === ad) || durum.ekranlar[0];
    if (!ekran) return;
    const onceki = durum.ekranlar.find((e) => e.ad === durum.aktif);
    if (onceki && onceki.ad !== ekran.ad && durum.kutular[onceki.ad]) {
      const k = durum.kutular[onceki.ad];
      k.dataset.kaydirma = String(window.scrollY);
      k.hidden = true;
      if (onceki.gizlendi) { try { onceki.gizlendi(k.querySelector(".ekran-govde")); } catch (e) { console.error(e); } }
    }
    durum.aktif = ekran.ad;
    for (const s of durum.sekmeler.querySelectorAll(".sekme")) {
      const aktif = s.dataset.ekran === ekran.ad;
      s.classList.toggle("aktif", aktif);
      if (aktif) s.setAttribute("aria-current", "page"); else s.removeAttribute("aria-current");
    }
    document.title = `${ekran.baslik} · Şehrin Nabzı`;

    let kutu = durum.kutular[ekran.ad];
    const ilk = !kutu;
    if (ilk) {
      kutu = h("section", { class: `ekran ekran-${ekran.ad}`, "data-ekran": ekran.ad },
        h("div", { class: "ekran-bas" }, h("h1", {}, ekran.baslik), ekran.aciklama ? h("p", {}, ekran.aciklama) : null),
        h("div", { class: "ekran-govde" }));
      durum.kutular[ekran.ad] = kutu;
      durum.icerik.append(kutu);
    }
    kutu.hidden = false;
    window.scrollTo(0, Number(kutu.dataset.kaydirma || 0));
    const govde = kutu.querySelector(".ekran-govde");
    try {
      if (ilk) await ekran.ciz(govde);
      if (ekran.gosterildi) await ekran.gosterildi(govde);
    } catch (err) {
      console.error(`"${ekran.ad}" ekranında hata:`, err);
      hataGoster(govde, err, () => { kutu.remove(); delete durum.kutular[ekran.ad]; goster(ekran.ad); });
    }
  }

  /* ================================================================
     Uygulama kabuğu: üst çubuk, içerik, alt sekmeler
     ================================================================ */
  const basHarfler = (ad) => (ad || "?").split(" ").filter(Boolean).map((p) => p[0]).slice(0, 2).join("").toLocaleUpperCase("tr-TR");

  function kabukKur() {
    const ust = h("header", { class: "ust" },
      h("div", { class: "ust-marka" }, h("span", { class: "marka-isaret", "aria-hidden": "true" }), h("span", {}, "Şehrin ", h("b", {}, "Nabzı"))),
      h("button", { class: "hesap-btn", type: "button", "aria-label": "Hesabım", onclick: hesapMenusu }, basHarfler(durum.ben.ad_soyad)));
    durum.kurBandi = h("div");
    durum.icerik = h("main", { class: "icerik", id: "icerik" }, durum.kurBandi);
    durum.sekmeler = h("nav", { class: "sekmeler", "aria-label": "Bölümler", style: `grid-template-columns: repeat(${durum.ekranlar.length}, 1fr)` },
      ...durum.ekranlar.map((e) => h("button", { class: "sekme", type: "button", "data-ekran": e.ad, onclick: () => git(e.ad) },
        ic(e.ikon, 23), e.sekme || e.baslik)));
    durum.kutular = {};
    durum.aktif = null;
    durum.kok.replaceChildren(ust, durum.icerik, durum.sekmeler);
    kurBandiGuncelle();
  }

  function hesapMenusu() {
    const satirlar = [];
    if (durum.kurulumOlayi || (iosMu() && !uygulamaGibiAcik())) {
      satirlar.push(h("button", { class: "menu-satir", type: "button", onclick: () => { p.kapat(); telefonaEkle(); } }, ic("download"), "Uygulamayı telefona ekle"));
    }
    satirlar.push(
      h("a", { class: "menu-satir", href: "/" }, ic("monitor"), "Bilgisayar sürümünü aç"),
      h("button", { class: "menu-satir tehlike", type: "button", onclick: () => { p.kapat(); cikisYap(); } }, ic("out"), "Çıkış yap"));
    const p = pencere([
      h("h3", {}, durum.ben.ad_soyad),
      h("p", {}, `@${durum.ben.kullanici_adi} · Vatandaş hesabı`),
      h("div", {}, ...satirlar),
    ]);
  }

  async function cikisYap() {
    try { await api("/api/cikis", { method: "POST" }); } catch { /* oturum zaten bitmiş olabilir */ }
    durum.ben = null; durum.csrf = null;
    girisEkrani();
    toast("Çıkış yaptınız.");
  }

  function oturumBitti() {
    if (!durum.ben) return;
    durum.ben = null; durum.csrf = null;
    girisEkrani();
    toast("Oturumunuz sona erdi. Lütfen tekrar giriş yapın.", "hata");
  }

  function oturumAcildi(kullanici, csrf) {
    durum.ben = kullanici; durum.csrf = csrf;
    if (kullanici.rol !== "vatandas") return rolUyarisi();
    kabukKur();
    goster(adrestekiEkran());
  }

  function rolUyarisi() {
    durum.kok.replaceChildren(h("div", { class: "giris" }, h("div", { class: "giris-ic" },
      h("div", { class: "giris-marka" }, h("span", { class: "marka-isaret" }), h("span", {}, "Şehrin ", h("b", {}, "Nabzı"))),
      h("div", { class: "giris-kart", style: "margin-top:24px" },
        uyari("bilgi", h("b", {}, "Bu uygulama vatandaşlar içindir. "),
          "Birim ve koordinasyon panelleri bilgisayar sürümündedir."),
        h("a", { class: "btn btn-ana btn-blok", href: "/" }, ic("monitor"), "Bilgisayar sürümünü aç"),
        h("button", { class: "btn btn-ikincil btn-blok", type: "button", style: "margin-top:10px", onclick: cikisYap }, ic("out"), "Çıkış yap")))));
  }

  /* ================================================================
     Giriş ve üye olma
     ================================================================ */
  function alan(ad, etiket, tur = "text", ek = {}) {
    const { yardim, ...ozellik } = ek;
    const girdi = h("input", { class: "girdi", name: ad, id: `g-${ad}`, type: tur, ...ozellik });
    return h("label", { class: "alan", for: `g-${ad}` }, h("span", { class: "alan-etiket" }, etiket, yardim ? h("small", {}, yardim) : null), girdi);
  }

  function girisEkrani() {
    durum.aktif = null; durum.kutular = {};
    let mod = "giris";
    const kart = h("div", { class: "giris-kart" });

    function ciz() {
      const hataKutu = h("div");
      const bolum = h("div", { class: "bolumlu", role: "tablist" },
        h("button", { type: "button", class: mod === "giris" ? "aktif" : "", onclick: () => { mod = "giris"; ciz(); } }, "Giriş yap"),
        h("button", { type: "button", class: mod === "kayit" ? "aktif" : "", onclick: () => { mod = "kayit"; ciz(); } }, "Üye ol"));
      const gonder = h("button", { class: "btn btn-ana btn-blok", type: "submit" }, mod === "giris" ? "Giriş yap" : "Üye ol ve giriş yap");
      const ortak = { autocapitalize: "none", autocorrect: "off", spellcheck: "false" };
      const form = mod === "giris"
        ? h("form", { novalidate: true },
          alan("kullanici_adi", "Kullanıcı adı", "text", { autocomplete: "username", maxlength: "30", ...ortak }),
          alan("sifre", "Şifre", "password", { autocomplete: "current-password", maxlength: "128" }),
          hataKutu, gonder)
        : h("form", { novalidate: true },
          alan("ad_soyad", "Ad soyad", "text", { autocomplete: "name", maxlength: "60" }),
          alan("eposta", "E-posta", "email", { autocomplete: "email", inputmode: "email", maxlength: "254", ...ortak }),
          alan("kullanici_adi", "Kullanıcı adı", "text", { autocomplete: "username", maxlength: "30", yardim: "küçük harf, rakam, nokta", ...ortak }),
          alan("sifre", "Şifre", "password", { autocomplete: "new-password", maxlength: "128", yardim: "en az 8 karakter, harf ve rakam" }),
          alan("sifre2", "Şifre (tekrar)", "password", { autocomplete: "new-password", maxlength: "128" }),
          h("label", { class: "onay-kutu" }, h("input", { type: "checkbox", name: "kvkk" }),
            h("span", {}, "Kişisel verilerimin bildirimlerimin değerlendirilmesi amacıyla işleneceğini belirten aydınlatma metnini okudum.")),
          hataKutu, gonder);

      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        hataKutu.replaceChildren();
        const f = new FormData(form);
        gonder.disabled = true;
        const eskiYazi = gonder.textContent;
        gonder.replaceChildren(h("span", { class: "donen" }), "Bekleyin…");
        try {
          if (mod === "kayit") {
            const r = await api("/api/kayit", { method: "POST", body: {
              ad_soyad: f.get("ad_soyad") || "", eposta: f.get("eposta") || "", kullanici_adi: f.get("kullanici_adi") || "",
              sifre: f.get("sifre") || "", sifre2: f.get("sifre2") || "", kvkk: f.get("kvkk") === "on" } });
            f.set("kullanici_adi", r.kullanici_adi);
            toast(`Hoş geldiniz! Kullanıcı adınız: ${r.kullanici_adi}`, "ok");
          }
          if (!f.get("kullanici_adi") || !f.get("sifre")) throw new Error("Kullanıcı adı ve şifre gerekli.");
          const g = await api("/api/giris", { method: "POST", body: { kullanici_adi: f.get("kullanici_adi"), sifre: f.get("sifre") } });
          oturumAcildi(g.kullanici, g.csrf);
        } catch (err) {
          hataKutu.replaceChildren(uyari("hata", err.message));
          gonder.disabled = false;
          gonder.replaceChildren(eskiYazi);
        }
      });
      kart.replaceChildren(
        h("div", { class: "giris-kurum" }, h("img", { src: "/static/img/kurum-logo.png", alt: "İstanbul Büyükşehir Belediyesi" })),
        bolum, form);
    }

    durum.kok.replaceChildren(h("div", { class: "giris" }, h("div", { class: "giris-ic" },
      h("div", { class: "giris-marka" }, h("span", { class: "marka-isaret", "aria-hidden": "true" }), h("span", {}, "Şehrin ", h("b", {}, "Nabzı"))),
      h("p", { class: "giris-alt" }, "Şehrindeki sorunu fotoğrafla bildir; yapay zekâ önceliklendirsin, doğru birime iletsin."),
      h("div", { class: "giris-maddeler" },
        h("span", {}, ic("camera", 17), "Fotoğraf çek, konumu ekle"),
        h("span", {}, ic("ai", 17), "Yapay zekâ aciliyeti belirler"),
        h("span", {}, ic("route", 17), "İlgili birime anında iletilir")),
      kart,
      h("p", { class: "giris-dip" }, "Belediye personeli misiniz? ", h("a", { href: "/" }, "Bilgisayar sürümüne geçin")))));
    ciz();
  }

  /* ================================================================
     Telefona ekleme (ana ekran simgesi)
     ================================================================ */
  const iosMu = () => /iphone|ipad|ipod/i.test(navigator.userAgent);
  const uygulamaGibiAcik = () => window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  const KUR_ANAHTARI = "sn_kur_bandi_kapali";
  function kurBandiKapali() { try { return localStorage.getItem(KUR_ANAHTARI) === "1"; } catch { return false; } }
  function kurBandiniKapat() { try { localStorage.setItem(KUR_ANAHTARI, "1"); } catch { /* yok say */ } kurBandiGuncelle(); }

  function kurBandiGuncelle() {
    if (!durum.kurBandi) return;
    const goster = !uygulamaGibiAcik() && !kurBandiKapali() && (durum.kurulumOlayi || iosMu());
    if (!goster) return durum.kurBandi.replaceChildren();
    durum.kurBandi.replaceChildren(h("div", { class: "kur-bandi" },
      ic(durum.kurulumOlayi ? "download" : "share", 22),
      h("div", { class: "metin" }, h("b", {}, "Telefonuna ekle"),
        durum.kurulumOlayi ? "Ana ekrandan tek dokunuşla bildir." : "Paylaş simgesine, sonra “Ana Ekrana Ekle”ye dokunun."),
      durum.kurulumOlayi ? h("button", { class: "btn btn-ana btn-kucuk", type: "button", onclick: telefonaEkle }, "Ekle") : null,
      h("button", { class: "kapat", type: "button", "aria-label": "Kapat", onclick: kurBandiniKapat }, ic("x", 18))));
  }

  async function telefonaEkle() {
    if (durum.kurulumOlayi) {
      const olay = durum.kurulumOlayi;
      durum.kurulumOlayi = null;
      olay.prompt();
      try { await olay.userChoice; } catch { /* yok say */ }
      kurBandiGuncelle();
    } else if (iosMu()) {
      pencere([h("h3", {}, "Ana ekrana ekleme"),
        h("p", {}, "Safari'de alttaki Paylaş simgesine dokunun, ardından “Ana Ekrana Ekle”yi seçin."),
        h("div", { style: "display:flex;justify-content:center;color:var(--blue)" }, ic("share", 40))]);
    }
  }

  /* ================================================================
     Açılış
     ================================================================ */
  function acilisYazisi(metin) {
    const y = document.querySelector(".acilis-yazi");
    if (y) y.textContent = metin;
  }

  async function basla() {
    durum.kok = document.getElementById("uygulama");
    durum.toastlar = h("div", { class: "toast-yigin", "aria-live": "polite" });
    document.body.append(durum.toastlar);

    if ("serviceWorker" in navigator && location.pathname.startsWith("/m/")) {
      navigator.serviceWorker.register("/m/sw.js", { scope: "/m/" }).catch((e) => console.warn("Service worker kaydedilemedi:", e));
    }
    window.addEventListener("hashchange", () => { if (durum.ben && durum.icerik) goster(adrestekiEkran()); });
    window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); durum.kurulumOlayi = e; kurBandiGuncelle(); });
    window.addEventListener("appinstalled", () => { durum.kurulumOlayi = null; kurBandiGuncelle(); toast("Şehrin Nabzı telefonunuza eklendi.", "ok"); });
    window.addEventListener("offline", () => toast("İnternet bağlantınız kesildi.", "hata"));
    window.addEventListener("online", () => toast("İnternet bağlantınız geri geldi.", "ok"));

    // Ücretsiz bulut sunucusu bir süre kullanılmayınca uyur; ilk açılış uzun sürebilir
    const uyandirma = setTimeout(() => acilisYazisi("Sunucu uyanıyor; ilk açılışta bu 30 saniye kadar sürebilir…"), 4000);
    try {
      const [sab, ben] = await Promise.all([api("/api/sabitler"), api("/api/ben")]);
      durum.sab = sab;
      karaVerisiYukle();   // deniz kontrolü için (arka planda bir kez)
      clearTimeout(uyandirma);
      if (ben && ben.kullanici) oturumAcildi(ben.kullanici, ben.csrf);
      else girisEkrani();
    } catch (err) {
      clearTimeout(uyandirma);
      const kutu = document.querySelector(".acilis") || durum.kok;
      kutu.replaceChildren(
        h("div", { class: "acilis-marka" }, h("span", { class: "marka-isaret" }), h("span", {}, "Şehrin ", h("b", {}, "Nabzı"))),
        h("p", { class: "acilis-yazi" }, err.message),
        h("button", { class: "btn btn-ana", type: "button", onclick: () => location.reload() }, ic("refresh", 18), "Tekrar dene"));
    }
  }
  document.addEventListener("DOMContentLoaded", basla);

  /* ================================================================
     Ekranların kullanabileceği her şey: SN.<ad>
     ================================================================ */
  window.SN = Object.freeze({
    surum: SURUM,
    h, ic, api, toast, uyari, yukleniyor, bos, hataGoster, pencere, onay,
    ekranEkle, git,
    ben: () => durum.ben,
    sab: () => durum.sab,
    durumAdi, durumEtiketi, acikMi, aciliyetBilgi, aciliyetRozeti, kategoriIkonu, fotoUrl, zaman, mesafeYaz,
    istanbuldaMi, karadaMi, enYakinIlce, konumAl, harita, pinIkonu,
  });
})();
