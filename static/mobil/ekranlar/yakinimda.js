/* ============================================================
   Ekran: Yakınımda (Barış) — BAŞLANGIÇ SÜRÜMÜ
   Şu an: konumun çevresindeki açık bildirimlerin listesi ve "Destekle" (aynı sorunu tekrar bildirmek yerine).
   Kullandığı sunucu uçları:
     GET  /api/yakindaki?enlem=..&boylam=..   -> en yakın 5 açık kayıt (yarıçap: SN.sab().yakin_yaricap_m)
     POST /api/bildirim/<id>/destek           -> { destek_sayisi }
   Eklenebilecekler (öneri): harita görünümü (SN.harita + SN.pinIkonu), liste-harita eşleştirmesi,
   sorun türüne göre süzme, kayda dokununca ayrıntı.
   Bu dosyayı ve yakinimda.css'i yalnızca Barış değiştirir. Yardımcıların listesi: MOBIL_REHBER.md
   ============================================================ */
"use strict";

(function () {
  const { h, ic } = SN;
  let govde = null;          // ekranın kutusu
  let sonKonum = null;       // { lat, lng, etiket }
  let sonYukleme = 0;

  function ustCubuk() {
    const sab = SN.sab();
    const ilceSec = h("select", { class: "girdi yk-ilce", "aria-label": "İlçe seçerek bak" },
      h("option", { value: "" }, "İlçe seçerek bak"), ...Object.keys(sab.ilceler).map((i) => h("option", { value: i }, i)));
    ilceSec.addEventListener("change", () => {
      if (!ilceSec.value) return;
      const [lat, lng] = sab.ilceler[ilceSec.value];
      listele({ lat, lng, etiket: `${ilceSec.value} merkezi` });
    });
    return h("div", { class: "yk-ust" },
      h("button", { class: "btn btn-ana btn-kucuk", type: "button", onclick: konumdanYukle }, ic("target", 17), "Konumumu kullan"),
      ilceSec);
  }

  async function konumdanYukle() {
    const liste = govde.querySelector(".yk-liste");
    liste.replaceChildren(SN.yukleniyor("Konumunuz alınıyor…"));
    try {
      const k = await SN.konumAl();
      await listele({ lat: k.lat, lng: k.lng, etiket: "Bulunduğunuz yer" });
    } catch (err) {
      liste.replaceChildren(SN.uyari("dikkat", err.message, " Yukarıdan ilçe seçerek de bakabilirsiniz."));
    }
  }

  async function listele(konum) {
    sonKonum = konum;
    const liste = govde.querySelector(".yk-liste");
    liste.replaceChildren(SN.yukleniyor("Yakındaki bildirimler getiriliyor…"));
    try {
      const veriler = await SN.api(`/api/yakindaki?enlem=${konum.lat}&boylam=${konum.lng}`);
      sonYukleme = Date.now();
      const yaricap = SN.mesafeYaz(SN.sab().yakin_yaricap_m);
      if (!veriler.length) {
        liste.replaceChildren(SN.bos({ ikon: "checkCircle", baslik: "Yakında açık bildirim yok",
          metin: `${konum.etiket}: ${yaricap} çevresinde bekleyen ya da işlemdeki bir sorun görünmüyor.`,
          dugme: { yazi: "Sorun bildir", tikla: () => SN.git("bildir") } }));
        return;
      }
      liste.replaceChildren(
        h("p", { class: "yk-ozet" }, ic("pin", 15), `${konum.etiket} · ${yaricap} çevresindeki en yakın ${veriler.length} açık bildirim`),
        ...veriler.map(kart));
    } catch (err) {
      SN.hataGoster(liste, err, () => listele(konum));
    }
  }

  function kart(y) {
    const sayi = h("b", {}, String(y.destek_sayisi));
    const btn = h("button", { class: "btn btn-ikincil btn-kucuk btn-blok", type: "button" }, ic("thumbs", 16), "Ben de gördüm, destekle");
    if (y.kendi) { btn.disabled = true; btn.replaceChildren("Bu sizin bildiriminiz"); }
    else if (y.destekledi) { btn.disabled = true; btn.replaceChildren(ic("check", 16), "Desteklediniz"); }
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      try {
        const r = await SN.api(`/api/bildirim/${y.id}/destek`, { method: "POST" });
        y.destekledi = true;
        sayi.textContent = String(r.destek_sayisi);
        btn.replaceChildren(ic("check", 16), "Desteklediniz");
        SN.toast("Desteğiniz ilgili birime iletildi. Teşekkürler!", "ok");
      } catch (err) {
        SN.toast(err.message, "hata");
        btn.disabled = false;
      }
    });
    return h("div", { class: "kart yk-kart" },
      h("div", { class: "yk-bas" }, SN.aciliyetRozeti(y.aciliyet), SN.durumEtiketi(y.durum), h("span", { class: "yk-mesafe" }, SN.mesafeYaz(y.mesafe_m))),
      h("div", { class: "yk-tur" }, h("span", { class: "yk-ikon" }, ic(SN.kategoriIkonu(y.kategoriler[0]), 18)), y.kategoriler.join(", ")),
      h("div", { class: "yk-alt" }, `#${y.id} · ${SN.zaman(y.tarih)} · `, sayi, " destek",
        y.bildirim_sayisi > 1 ? ` · ${y.bildirim_sayisi} kişi bildirdi` : ""),
      btn);
  }

  SN.ekranEkle({
    ad: "yakinimda",
    baslik: "Yakınımda",
    aciklama: "Çevrenizdeki açık bildirimler. Aynı sorunu yeniden bildirmek yerine destekleyerek önceliğini artırın.",
    ikon: "pin",
    sira: 2,
    ciz(kutu) {
      govde = kutu;
      kutu.replaceChildren(ustCubuk(), h("div", { class: "yk-liste" }));
      konumdanYukle();
    },
    // Sekmeye geri dönüldüğünde liste bir dakikadan eskiyse tazelenir
    gosterildi() {
      if (sonKonum && Date.now() - sonYukleme > 60000) listele(sonKonum);
    },
  });
})();
