/* ============================================================
   Ekran: Sorun bildir (Alperen)
   Fotoğraf (telefonda küçültülür) + konum (GPS ya da harita) + açıklama + sorun türü ipucu + hızlı etiketler
   → POST /api/bildirim → yapay zekânın sonucu (öncelik, birim, gerekçe).
   Bu dosyayı ve bildir.css'i yalnızca Alperen değiştirir.
   ============================================================ */
"use strict";

(function () {
  const { h, ic } = SN;

  /* ---------------- Görüntü işleme: fotoğrafı gönderime hazırla ----------------
     Telefon fotoğrafları 3-8 MB olabilir; sunucu sınırı 5 MB ve sunucu zaten en fazla 1600 px saklar.
     Bu yüzden fotoğraf telefonda küçültülür: yan çekilmiş fotoğrafın yönü düzeltilir, JPEG'e çevrilir.
     Yeniden kodlarken fotoğrafın içindeki konum bilgisi (EXIF) de silinir; yüzleri sunucu bulanıklaştırır. */
  const MAKS_KENAR = 1600;               // sabitler.FOTO_MAX_KENAR ile aynı
  const KALITE = 0.85;
  const MAKS_BAYT = 5 * 1024 * 1024;     // sabitler.FOTO_MAX_BAYT ile aynı

  function resimAc(dosya) {
    return new Promise((coz, reddet) => {
      const url = URL.createObjectURL(dosya);
      const img = new Image();
      img.onload = () => { URL.revokeObjectURL(url); coz(img); };
      img.onerror = () => { URL.revokeObjectURL(url); reddet(new Error("açılamadı")); };
      img.src = url;
    });
  }

  async function fotoHazirla(dosya) {
    let kaynak = null, g = 0, y = 0;
    try {
      kaynak = await createImageBitmap(dosya, { imageOrientation: "from-image" });
      g = kaynak.width; y = kaynak.height;
    } catch {
      try { kaynak = await resimAc(dosya); g = kaynak.naturalWidth; y = kaynak.naturalHeight; } catch { kaynak = null; }
    }
    if (!kaynak || !g || !y) {
      // Tarayıcı bu biçimi açamadı: dosya zaten uygunsa olduğu gibi gönder (sunucu yine de kontrol eder)
      if (dosya.size <= MAKS_BAYT && /^image\/(jpeg|png|webp)$/.test(dosya.type)) return { blob: dosya, kuculdu: false };
      throw new Error("Bu fotoğraf açılamadı. Lütfen kameradan yeni bir fotoğraf çekin ya da JPG/PNG bir fotoğraf seçin.");
    }
    const oran = Math.min(1, MAKS_KENAR / Math.max(g, y));
    const tg = Math.max(1, Math.round(g * oran)), ty = Math.max(1, Math.round(y * oran));
    const tuval = document.createElement("canvas");
    tuval.width = tg; tuval.height = ty;
    const c = tuval.getContext("2d");
    c.fillStyle = "#fff"; c.fillRect(0, 0, tg, ty);   // saydam PNG'ler siyaha dönmesin
    c.drawImage(kaynak, 0, 0, tg, ty);
    if (kaynak.close) kaynak.close();
    const blob = await new Promise((coz) => tuval.toBlob(coz, "image/jpeg", KALITE));
    if (!blob) throw new Error("Fotoğraf hazırlanamadı. Lütfen başka bir fotoğraf deneyin.");
    return { blob, kuculdu: true };
  }

  const boyutYaz = (b) => (b >= 1024 * 1024 ? `${(b / 1024 / 1024).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);

  /* ---------------- Form ---------------- */
  let harita = null;       // Leaflet haritası (yeni bildirimde yeniden kurulur)
  let fotoAdresi = null;   // önizleme için geçici adres (bellek sızmasın diye sonra bırakılır)

  function fotoAdresiniBirak() {
    if (fotoAdresi) { URL.revokeObjectURL(fotoAdresi); fotoAdresi = null; }
  }

  function formuKur(kutu) {
    if (harita) { harita.remove(); harita = null; }
    fotoAdresiniBirak();
    const sab = SN.sab();
    const d = { foto: null, fotoNot: "", nokta: null, kaynak: null, dogruluk: null, secili: new Set(), etiketler: new Set() };

    /* ---- 1. Fotoğraf ---- */
    const kameraGirdi = h("input", { type: "file", accept: "image/*", capture: "environment", class: "gizli", "aria-hidden": "true", tabindex: "-1" });
    const galeriGirdi = h("input", { type: "file", accept: "image/*", class: "gizli", "aria-hidden": "true", tabindex: "-1" });
    const fotoNo = h("span", { class: "adim-no" }, "1");
    const fotoAlan = h("div");
    const fotoHata = h("div");
    const fotoKart = h("div", { class: "kart" },
      h("div", { class: "kart-baslik" }, fotoNo, "Fotoğraf", h("span", { class: "sag" }, "zorunlu")),
      fotoAlan, fotoHata, kameraGirdi, galeriGirdi);

    function fotoCiz() {
      if (!d.foto) {
        fotoAlan.replaceChildren(
          h("div", { class: "foto-sec" },
            h("button", { class: "foto-btn ana", type: "button", onclick: () => kameraGirdi.click() }, ic("camera", 30), h("b", {}, "Fotoğraf çek")),
            h("button", { class: "foto-btn", type: "button", onclick: () => galeriGirdi.click() }, ic("image", 28), h("b", {}, "Galeriden seç"))),
          h("p", { class: "ipucu" }, "Sorunu net gösteren bir fotoğraf, yapay zekânın doğru birimi ve aciliyeti bulmasını sağlar."));
      } else {
        fotoAlan.replaceChildren(
          h("div", { class: "foto-onizleme" }, h("img", { src: fotoAdresi, alt: "Seçilen fotoğraf" })),
          h("div", { class: "btn-satir foto-eylem" },
            h("button", { class: "btn btn-ikincil btn-kucuk", type: "button", onclick: () => kameraGirdi.click() }, ic("camera", 17), "Yeniden çek"),
            h("button", { class: "btn btn-ikincil btn-kucuk", type: "button", onclick: () => galeriGirdi.click() }, ic("image", 17), "Değiştir")),
          h("p", { class: "ipucu" }, ic("shield", 14), d.fotoNot));
      }
      fotoNo.classList.toggle("tamam", !!d.foto);
    }

    async function fotoSec(dosya) {
      if (!dosya) return;
      fotoHata.replaceChildren();
      fotoAlan.replaceChildren(SN.yukleniyor("Fotoğraf hazırlanıyor…"));
      try {
        const sonuc = await fotoHazirla(dosya);
        if (sonuc.blob.size > MAKS_BAYT) throw new Error("Fotoğraf 5 MB'tan büyük. Lütfen başka bir fotoğraf seçin.");
        fotoAdresiniBirak();
        d.foto = sonuc.blob;
        fotoAdresi = URL.createObjectURL(sonuc.blob);
        d.fotoNot = sonuc.kuculdu
          ? `Telefonunuzda küçültüldü (${boyutYaz(dosya.size)} → ${boyutYaz(sonuc.blob.size)}) ve içindeki konum bilgisi silindi. Yüzler sunucuda bulanıklaştırılır.`
          : "Fotoğraftaki konum bilgisi ve yüzler sunucuda temizlenir.";
        fotoKart.classList.remove("hatali");
        if (!d.nokta) konumBul(false);  // fotoğraf çekildiyse büyük ihtimalle sorunun yanındasınız
      } catch (err) {
        fotoHata.replaceChildren(SN.uyari("hata", err.message));
      }
      fotoCiz();
    }
    kameraGirdi.addEventListener("change", () => { const f = kameraGirdi.files[0]; kameraGirdi.value = ""; fotoSec(f); });
    galeriGirdi.addEventListener("change", () => { const f = galeriGirdi.files[0]; galeriGirdi.value = ""; fotoSec(f); });

    /* ---- 2. Konum ---- */
    const konumNo = h("span", { class: "adim-no" }, "2");
    const haritaKutu = h("div", { class: "harita-kutu" });
    const konumYazi = h("div", { class: "konum-yazi" });
    const konumBtn = h("button", { class: "btn btn-ikincil btn-kucuk", type: "button", onclick: () => konumBul(true) }, ic("target", 17), "Konumumu bul");
    const ilceSec = h("select", { class: "girdi ilce-sec", "aria-label": "İlçe" },
      h("option", { value: "" }, "İlçe seçin"), ...Object.keys(sab.ilceler).map((i) => h("option", { value: i }, i)));
    const konumHata = h("div");
    const yakinNot = h("div");
    const konumKart = h("div", { class: "kart" },
      h("div", { class: "kart-baslik" }, konumNo, "Konum", h("span", { class: "sag" }, "haritaya dokunarak düzeltin")),
      haritaKutu, konumYazi, h("div", { class: "konum-satir" }, konumBtn, ilceSec), konumHata, yakinNot);
    let isaret = null;

    function konumYaziCiz() {
      if (!d.nokta) {
        konumYazi.replaceChildren(ic("pin", 16), h("span", {}, "Haritada sorunun olduğu yere dokunun ya da konumunuzu bulun."));
        return;
      }
      const kaynak = d.kaynak === "gps" ? (d.dogruluk ? ` · GPS ±${d.dogruluk} m` : " · GPS") : " · haritadan seçildi";
      konumYazi.replaceChildren(ic("pin", 16), h("span", {}, h("b", {}, ilceSec.value || SN.enYakinIlce(...d.nokta)), " (yaklaşık)", kaynak));
    }

    function noktaKoy(lat, lng, { uc = false, kaynak = "harita", dogruluk = null } = {}) {
      const istanbulda = SN.istanbuldaMi(lat, lng);
      if (!istanbulda || (SN.karadaMi && !SN.karadaMi(lat, lng))) {   // denizin üstüne konum seçilemez
        konumHata.replaceChildren(SN.uyari("hata", !istanbulda ? "Seçilen nokta İstanbul sınırları dışında."
          : (SN.sab().deniz_mesaj || "Denizin üstüne konum seçilemez. Lütfen karada bir nokta seçin.")));
        if (isaret && d.nokta) isaret.setLatLng(d.nokta);   // sürüklenen iğne denize bırakıldıysa eski yerine döner
        return;
      }
      konumHata.replaceChildren();
      d.nokta = [lat, lng]; d.kaynak = kaynak; d.dogruluk = dogruluk;
      if (harita) {
        if (!isaret) {
          isaret = L.marker(d.nokta, { icon: SN.pinIkonu(), draggable: true, autoPan: true }).addTo(harita)
            .on("dragend", (e) => { const p = e.target.getLatLng(); noktaKoy(p.lat, p.lng); });
        } else isaret.setLatLng(d.nokta);
        if (uc) harita.setView(d.nokta, 17);
      }
      ilceSec.value = SN.enYakinIlce(lat, lng);
      konumNo.classList.add("tamam");
      konumKart.classList.remove("hatali");
      konumYaziCiz();
      yakinlariKontrolEt(lat, lng);
    }

    async function konumBul(elle) {
      konumBtn.disabled = true;
      konumYazi.replaceChildren(h("span", { class: "donen" }), "Konumunuz alınıyor…");
      try {
        const k = await SN.konumAl();
        noktaKoy(k.lat, k.lng, { uc: true, kaynak: "gps", dogruluk: k.dogruluk });
      } catch (err) {
        konumYaziCiz();
        if (elle || !d.nokta) konumHata.replaceChildren(SN.uyari("dikkat", err.message));
      } finally {
        konumBtn.disabled = false;
      }
    }

    // Aynı yerde açık bildirim varsa söyle: tekrar bildirmek yerine "Yakınımda" ekranından desteklenebilir
    let yakinSorgu = 0;
    async function yakinlariKontrolEt(lat, lng) {
      const no = ++yakinSorgu;
      try {
        const liste = await SN.api(`/api/yakindaki?enlem=${lat}&boylam=${lng}`);
        if (no !== yakinSorgu) return;
        yakinNot.replaceChildren(liste.length ? SN.uyari("bilgi",
          h("b", {}, `Bu noktanın yakınında ${liste.length} açık bildirim var. `),
          "Aynı sorunsa yeniden bildirmek yerine destekleyerek önceliğini artırabilirsiniz.",
          h("div", {}, h("button", { class: "btn btn-ikincil btn-kucuk", type: "button", onclick: () => SN.git("yakinimda") }, ic("pin", 16), "Yakınımdakilere bak"))) : null);
      } catch { /* bu bilgi isteğe bağlı */ }
    }

    ilceSec.addEventListener("change", () => {
      if (ilceSec.value && !d.nokta && harita) harita.setView(sab.ilceler[ilceSec.value], 14);
      if (ilceSec.value) { konumKart.classList.remove("hatali"); konumHata.replaceChildren(); }
      konumYaziCiz();
    });

    /* ---- 3. Açıklama ---- */
    const metinNo = h("span", { class: "adim-no" }, "3");
    const sayac = h("span", {}, `0/${sab.metin_max}`);
    const metin = h("textarea", { class: "girdi", maxlength: String(sab.metin_max), rows: "4",
      placeholder: "Örn. Kaldırımdaki rögar kapağı açık, gece çok tehlikeli." });
    const metinHata = h("div");
    const metinKart = h("div", { class: "kart" },
      h("div", { class: "kart-baslik" }, metinNo, "Sorunu anlatın", h("span", { class: "sag" }, sayac)), metin, metinHata);
    metin.addEventListener("input", () => {
      const tamam = metin.value.trim().length >= sab.metin_min;
      sayac.textContent = `${metin.value.length}/${sab.metin_max}`;
      metinNo.classList.toggle("tamam", tamam);
      if (tamam) { metinKart.classList.remove("hatali"); metinHata.replaceChildren(); }
    });

    /* ---- 4. Sorun türü (ipucu) ve hızlı etiketler ---- */
    const turNo = h("span", { class: "adim-no" }, "4");
    const turler = h("div", { class: "tur-izgara" });
    const turHata = h("div");
    const etiketCipler = h("div", { class: "cipler" });
    const turKart = h("div", { class: "kart" },
      h("div", { class: "kart-baslik" }, turNo, "Ne tür bir sorun?"),
      turler, turHata,
      h("p", { class: "ipucu" }, ic("ai", 14), "Emin değilseniz en yakın olanı seçin; son kararı yapay zekâ fotoğrafa bakarak verir."),
      h("div", { class: "alt-baslik" }, "Durumu belirtin", h("small", {}, "isteğe bağlı")),
      etiketCipler);

    function turCiz() {
      turler.replaceChildren(...sab.kategoriler.map(({ ad }) => {
        const secili = d.secili.has(ad);
        return h("button", { class: `tur ${secili ? "secili" : ""}`, type: "button", "aria-pressed": secili ? "true" : "false",
          onclick: () => { if (secili) d.secili.delete(ad); else d.secili.add(ad); turCiz(); } },
          h("span", { class: "tur-ikon" }, ic(SN.kategoriIkonu(ad), 24)),
          h("span", { class: "tur-ad" }, ad),
          secili ? h("span", { class: "tur-tik" }, ic("check", 13, 3)) : null);
      }));
      turNo.classList.toggle("tamam", d.secili.size > 0);
      if (d.secili.size) { turKart.classList.remove("hatali"); turHata.replaceChildren(); }
    }
    function etiketCiz() {
      etiketCipler.replaceChildren(...sab.etiketler.map((e) => {
        const secili = d.etiketler.has(e);
        return h("button", { class: `cip ${secili ? "secili" : ""}`, type: "button", "aria-pressed": secili ? "true" : "false",
          onclick: () => { if (secili) d.etiketler.delete(e); else d.etiketler.add(e); etiketCiz(); } },
          ic(secili ? "check" : "tag", 15, secili ? 2.6 : 1.9), e);
      }));
    }

    /* ---- Gönder ---- */
    const genelHata = h("div");
    const gonder = h("button", { class: "btn btn-ana btn-blok btn-gonder", type: "button" });
    const gonderNormal = () => gonder.replaceChildren(ic("send", 18), "Bildirimi gönder");
    gonderNormal();

    gonder.addEventListener("click", async () => {
      genelHata.replaceChildren();
      const hatalilar = [];
      const t = metin.value.trim();
      if (!d.foto) {
        fotoKart.classList.add("hatali");
        fotoHata.replaceChildren(SN.uyari("hata", sab.foto_zorunlu_mesaj || "Lütfen soruna ait bir fotoğraf ekleyin."));
        hatalilar.push(fotoKart);
      }
      if (!d.nokta && !ilceSec.value) {
        konumKart.classList.add("hatali");
        konumHata.replaceChildren(SN.uyari("hata", "Haritada sorunun yerine dokunun, konumunuzu bulun ya da ilçe seçin."));
        hatalilar.push(konumKart);
      }
      if (t.length < sab.metin_min) {
        metinKart.classList.add("hatali");
        metinHata.replaceChildren(SN.uyari("hata", `Lütfen sorunu en az ${sab.metin_min} karakterle anlatın.`));
        hatalilar.push(metinKart);
      }
      if (d.secili.size < sab.min_kategori) {
        turKart.classList.add("hatali");
        turHata.replaceChildren(SN.uyari("hata", "En az bir sorun türü seçin."));
        hatalilar.push(turKart);
      }
      if (hatalilar.length) { hatalilar[0].scrollIntoView({ behavior: "smooth", block: "start" }); return; }

      const fd = new FormData();
      fd.append("metin", t);
      fd.append("ilce", ilceSec.value || SN.enYakinIlce(...d.nokta));
      d.secili.forEach((k) => fd.append("kategoriler", k));
      d.etiketler.forEach((e) => fd.append("etiketler", e));
      if (d.nokta) { fd.append("enlem", d.nokta[0].toFixed(6)); fd.append("boylam", d.nokta[1].toFixed(6)); }
      const uzanti = { "image/png": "png", "image/webp": "webp" }[d.foto.type] || "jpg";
      fd.append("foto", d.foto, `bildirim.${uzanti}`);

      // Yapay zekâ birkaç saniye sürebilir: ne olduğunu adım adım göster
      const asamalar = ["Gönderiliyor…", "Yapay zekâ fotoğrafı inceliyor…", "Aciliyet ve birim belirleniyor…"];
      let i = 0;
      const yaz = () => gonder.replaceChildren(h("span", { class: "donen" }), asamalar[i]);
      gonder.disabled = true; yaz();
      const zm = setInterval(() => { i = Math.min(i + 1, asamalar.length - 1); yaz(); }, 2200);
      try {
        const r = await SN.api("/api/bildirim", { method: "POST", form: fd });
        clearInterval(zm);
        sonucGoster(kutu, r);
      } catch (err) {
        clearInterval(zm);
        gonder.disabled = false; gonderNormal();
        genelHata.replaceChildren(SN.uyari("hata", err.message));
        genelHata.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    });

    kutu.replaceChildren(fotoKart, konumKart, metinKart, turKart, genelHata, gonder,
      h("p", { class: "gonder-not" }, "Gönderdiğinizde fotoğraf ve açıklama yapay zekâ ile değerlendirilir ve ilgili belediye birimine iletilir."));
    harita = SN.harita(haritaKutu, { zoom: 10 });
    if (harita) harita.on("click", (e) => noktaKoy(e.latlng.lat, e.latlng.lng));
    fotoCiz(); turCiz(); etiketCiz(); konumYaziCiz();
  }

  /* ---------------- Yapay zekânın sonucu ---------------- */
  function sonucGoster(kutu, r) {
    if (harita) { harita.remove(); harita = null; }
    const a = SN.aciliyetBilgi(r.aciliyet);
    const supheli = r.gecerlilik === "supheli";
    kutu.replaceChildren(h("div", { class: "kart sonuc" },
      fotoAdresi ? h("img", { class: "sonuc-foto", src: fotoAdresi, alt: "Gönderilen fotoğraf" }) : null,
      h("div", { class: `sonuc-ikon ${supheli ? "dikkat" : ""}` }, ic(supheli ? "alert" : "check", 30, 2.6)),
      h("h2", {}, r.birlesti ? "Mevcut kayda eklendi" : "Bildiriminiz alındı"),
      h("p", { class: "soluk sonuc-no" }, r.birlesti
        ? `Aynı sorun için açık kayıt #${r.kayit_id} bulundu (${r.bildirim_sayisi}. bildirim).`
        : `Takip numaranız #${r.kayit_id}`),
      h("div", { class: "oncelik", style: `--oc:${a.renk}` },
        h("div", { class: "oncelik-sayi" }, h("b", {}, String(r.aciliyet)), h("small", {}, "/ 5")),
        h("div", {},
          h("div", { class: "oncelik-ust" }, "Öncelik derecesi"),
          h("div", { class: "oncelik-ad" }, a.kisa),
          r.sira ? h("div", { class: "oncelik-alt" }, `${r.birimler[0]} kuyruğunda `, h("b", {}, `${r.sira}. sırada`)) : null)),
      h("div", { class: `mesaj ${r.aciliyet >= 5 ? "kritik" : ""} ${supheli ? "supheli" : ""}` }, r.vatandasa_mesaj),
      h("div", { class: "sonuc-satir" }, h("span", {}, r.birimler.length > 1 ? "İletilen birimler" : "İletilen birim"),
        h("div", { class: "birimler" }, ...r.birimler.map((b) => h("span", { class: "birim-cip" }, b)))),
      h("div", { class: "sonuc-satir" }, h("span", {}, "Sorun türü"), h("b", {}, r.kategoriler.join(", "))),
      h("div", { class: "yz-kutu" }, h("div", { class: "yz-bas" }, ic("ai", 16), "Yapay zekâ değerlendirmesi"), r.gerekce || "—"),
      r.yuz ? h("div", { class: "kvkk" }, ic("shield", 14), `Gizliliğiniz için fotoğraftaki ${r.yuz} yüz bulanıklaştırıldı`) : null,
      h("div", { class: "btn-satir" },
        h("button", { class: "btn btn-ikincil", type: "button", onclick: () => { formuKur(kutu); window.scrollTo(0, 0); } }, ic("plus", 18), "Yeni bildirim"),
        h("button", { class: "btn btn-ana", type: "button", onclick: () => SN.git("bildirimlerim") }, "Bildirimlerim", ic("chevronRight", 18)))));
    window.scrollTo(0, 0);
  }

  SN.ekranEkle({
    ad: "bildir",
    baslik: "Sorun bildir",
    sekme: "Bildir",
    aciklama: "Fotoğraf çekin, konumu ekleyin; yapay zekâ önceliklendirip ilgili birime iletsin.",
    ikon: "camera",
    sira: 1,
    ciz(kutu) { formuKur(kutu); },
    // Gizliyken boyutu ölçülemeyen harita, sekmeye dönünce yeniden ölçülür
    gosterildi() { if (harita) setTimeout(() => harita.invalidateSize(), 60); },
  });
})();
