/* ============================================================
   Ekran: Bildirimlerim (3. arkadaşımız) — BAŞLANGIÇ SÜRÜMÜ
   Şu an: gönderilen bildirimlerin listesi; dokununca ayrıntı (süreç, birim notu, ret gerekçesi) ve
   "Beklemede" olanı iptal etme.
   Kullandığı sunucu uçları:
     GET  /api/bildirimlerim            -> kendi bildirimlerim (yeniden eskiye)
     POST /api/bildirim/<id>/iptal      -> yalnızca "Yeni" (ekranda "Beklemede") durumundakiler
     GET  /api/foto/<ad>                -> fotoğraf (SN.fotoUrl(ad))
   Eklenebilecekler (öneri): açık / kapanan sekmesi, canlı güncelleme (EventSource("/api/akis") "durum"
   olayında listeyi yenilemek), çekerek yenileme, fotoğrafı tam ekran açma.
   Bu dosyayı ve bildirimlerim.css'i yalnızca bu ekranın sahibi değiştirir. Yardımcılar: MOBIL_REHBER.md
   ============================================================ */
"use strict";

(function () {
  const { h, ic } = SN;
  let govde = null;
  const acik = new Set();   // ayrıntısı açık kayıtlar (liste yenilenince açık kalsın)

  async function yukle() {
    if (!govde.querySelector(".bl-liste")) govde.replaceChildren(SN.yukleniyor());
    try {
      const liste = await SN.api("/api/bildirimlerim");
      ciz(liste);
    } catch (err) {
      SN.hataGoster(govde, err, yukle);
    }
  }

  function ciz(liste) {
    if (!liste.length) {
      govde.replaceChildren(SN.bos({ ikon: "inbox", baslik: "Henüz bildiriminiz yok",
        metin: "Şehirde gördüğünüz bir sorunu fotoğrafla bildirin; buradan takip edin.",
        dugme: { yazi: "Sorun bildir", tikla: () => SN.git("bildir") } }));
      return;
    }
    const acikSayi = liste.filter((b) => SN.acikMi(b.durum)).length;
    const cozulen = liste.filter((b) => b.durum === "Çözüldü").length;
    govde.replaceChildren(
      h("div", { class: "bl-ozet" },
        h("span", {}, h("b", {}, String(acikSayi)), " açık"),
        h("span", {}, h("b", {}, String(cozulen)), " çözüldü"),
        h("span", {}, h("b", {}, String(liste.length)), " toplam"),
        h("button", { class: "btn btn-ikincil btn-kucuk", type: "button", "aria-label": "Yenile", onclick: yukle }, ic("refresh", 16))),
      h("div", { class: "bl-liste" }, ...liste.map(kart)));
  }

  function surec(durum) {
    if (durum === "Reddedildi" || durum === "İptal Edildi") {
      return h("div", { class: `bl-kapali ${durum === "Reddedildi" ? "red" : ""}` },
        ic(durum === "Reddedildi" ? "xCircle" : "ban", 16), durum === "Reddedildi" ? "Başvuru reddedildi" : "Başvuruyu iptal ettiniz");
    }
    const adimlar = ["Yeni", "İşlemde", "Çözüldü"], i = adimlar.indexOf(durum);
    return h("div", { class: "bl-surec" }, ...adimlar.map((a, k) =>
      h("div", { class: `bl-adim ${k <= i ? "tamam" : ""}` }, h("span", { class: "nokta" }, k <= i ? ic("check", 11, 3) : null), SN.durumAdi(a))));
  }

  function kart(b) {
    const ayrinti = h("div", { class: "bl-ayrinti" });
    const k = h("div", { class: "kart bl-kart" });

    function ayrintiCiz() {
      if (!acik.has(b.id)) { ayrinti.replaceChildren(); k.classList.remove("acik"); return; }
      k.classList.add("acik");
      ayrinti.replaceChildren(
        surec(b.durum),
        b.foto ? h("img", { class: "bl-foto-buyuk", src: SN.fotoUrl(b.foto), alt: `Bildirim #${b.id} fotoğrafı`, loading: "lazy" }) : null,
        h("p", { class: "bl-metin" }, b.metin),
        b.ana_id ? SN.uyari("bilgi", `Aynı sorun için açılmış #${b.ana_id} numaralı kayda eklendi; birlikte takip ediliyor.`) : null,
        h("div", { class: "bl-satir" }, h("span", {}, "İletilen birim"), h("b", {}, (b.birimler || []).join(", "))),
        h("div", { class: "bl-satir" }, h("span", {}, "Konum"), h("b", {}, b.ilce)),
        b.gerekce ? h("div", { class: "bl-not" }, h("b", {}, ic("ai", 15), "Yapay zekâ"), b.gerekce) : null,
        b.birim_notu ? h("div", { class: "bl-not" }, h("b", {}, ic("building", 15), "Birimin notu"), b.birim_notu) : null,
        b.red_gerekcesi ? h("div", { class: "bl-not red" }, h("b", {}, ic("xCircle", 15), "Ret gerekçesi"), b.red_gerekcesi) : null,
        b.durum === "Yeni" ? h("button", { class: "btn btn-tehlike btn-blok", type: "button", onclick: () => iptalEt(b) }, ic("ban", 17), "Başvuruyu iptal et") : null);
    }

    const ozet = h("button", { class: "bl-ozet-satir", type: "button", "aria-expanded": "false",
      onclick: () => { if (acik.has(b.id)) acik.delete(b.id); else acik.add(b.id); ozet.setAttribute("aria-expanded", String(acik.has(b.id))); ayrintiCiz(); } },
      b.foto ? h("img", { class: "bl-kucuk", src: SN.fotoUrl(b.foto), alt: "", loading: "lazy" })
        : h("span", { class: "bl-kucuk bos" }, ic(SN.kategoriIkonu(b.kategoriler[0]), 22)),
      h("span", { class: "bl-bilgi" },
        h("span", { class: "bl-baslik" }, `#${b.id} · ${b.kategoriler.join(", ")}`),
        h("span", { class: "bl-etiketler" }, SN.durumEtiketi(b.durum), SN.aciliyetRozeti(b.aciliyet)),
        h("span", { class: "bl-zaman" }, ic("clock", 13), SN.zaman(b.tarih))),
      h("span", { class: "bl-ok" }, ic("chevronDown", 20)));
    k.replaceChildren(ozet, ayrinti);
    ayrintiCiz();
    return k;
  }

  async function iptalEt(b) {
    const evet = await SN.onay("Başvuruyu iptal et",
      `#${b.id} numaralı başvurunuz iptal edilecek ve ilgili birimin iş listesinden çıkarılacak. Bu işlem geri alınamaz.`,
      { evet: "Başvuruyu iptal et", tehlike: true });
    if (!evet) return;
    try {
      await SN.api(`/api/bildirim/${b.id}/iptal`, { method: "POST" });
      SN.toast(`#${b.id} numaralı başvurunuz iptal edildi.`, "ok");
      await yukle();
    } catch (err) {
      SN.toast(err.message, "hata");
    }
  }

  SN.ekranEkle({
    ad: "bildirimlerim",
    baslik: "Bildirimlerim",
    aciklama: "Gönderdiğiniz bildirimler ve son durumları. Ayrıntı için bir kayda dokunun.",
    ikon: "inbox",
    sira: 3,
    ciz(kutu) { govde = kutu; },
    gosterildi() { return yukle(); },   // sekmeye her gelindiğinde güncel durum
  });
})();
