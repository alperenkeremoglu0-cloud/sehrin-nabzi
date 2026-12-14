"""Yapay zekâ modülünün doğruluk testi.

AI modülünü (arkadaşının kısmı) etiketli test setine karşı çalıştırır ve
doğruluk yüzdelerini çıkarır. Üç kullanım şekli var:

  1) AI fonksiyonunu doğrudan çağır (önerilen):
       python dogruluk_testi.py --modul ../ai/siniflandirici.py:siniflandir
     Fonksiyon imzası:  siniflandir(metin: str, foto_yolu: str | None) -> dict
     Dönen dict en az {"kategori": ..., "aciliyet": ...} içermeli.
     "kategori" bizim kodumuz (yol_kaldirim) ya da veri setinin ham sınıf adı
     (Pothole Issues, D40, manhole) olabilir; otomatik eşlenir.

  2) AI çıktılarını önceden kaydettiyseniz:
       python dogruluk_testi.py --tahminler tahminler.json
     tahminler.json:  {"S01": {"kategori": "...", "aciliyet": "..."}, ...}

  3) Raporun nasıl göründüğünü görmek için (basit kelime tahmincisi ile):
       python dogruluk_testi.py --ornek

Çıktılar: ekrana özet, test_raporu.md ve test_sonuclari.csv
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))  # proje kökü (app paketi için)

import argparse
import csv
import importlib.util
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

from app.birimler import ACILIYET_SIRASI, BIRIMLER, KATEGORILER, kategori_cozumle, yonlendir

KOK = Path(__file__).resolve().parent
VARSAYILAN_SET = KOK / "test_verisi" / "ornek_bildirimler.json"
FOTO_KLASORU = KOK / "test_verisi" / "fotograflar"


# ---------------------------------------------------------------- tahminciler
def ornek_tahminci(metin: str, foto_yolu: str | None) -> dict:
    """SADECE rapor formatını göstermek için çok basit kelime eşleştirici.
    Gerçek test arkadaşının AI modülüyle yapılmalı."""
    m = metin.lower()
    kurallar = [
        ("kablo", "elektrik_aydinlatma", "kritik"), ("trafo", "elektrik_aydinlatma", "yuksek"),
        ("elektrik", "elektrik_aydinlatma", "yuksek"), ("lamba", "elektrik_aydinlatma", "orta"),
        ("ışık", "elektrik_aydinlatma", "orta"), ("rögar", "su_kanalizasyon", "yuksek"),
        ("boru", "su_kanalizasyon", "kritik"), ("su bas", "su_kanalizasyon", "yuksek"),
        ("sızıntı", "su_kanalizasyon", "orta"), ("su", "su_kanalizasyon", "orta"),
        ("çöp", "cop_temizlik", "orta"), ("moloz", "cop_temizlik", "orta"),
        ("konteyner", "cop_temizlik", "orta"), ("çukur", "yol_kaldirim", "yuksek"),
        ("asfalt", "yol_kaldirim", "orta"), ("kaldırım", "yol_kaldirim", "orta"),
        ("yol", "yol_kaldirim", "orta"),
    ]
    for kelime, kategori, aciliyet in kurallar:
        if kelime in m:
            return {"kategori": kategori, "aciliyet": aciliyet, "gerekce": f"'{kelime}' kelimesi"}
    return {"kategori": "diger", "aciliyet": "dusuk", "gerekce": "eşleşme yok"}


def modul_yukle(tanim: str):
    yol, _, fonk = tanim.partition(":")
    if not fonk:
        sys.exit("--modul formatı: dosya.py:fonksiyon_adi")
    spec = importlib.util.spec_from_file_location("ai_modulu", yol)
    if spec is None or spec.loader is None:
        sys.exit(f"Modül bulunamadı: {yol}")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(yol).resolve().parent))
    spec.loader.exec_module(mod)
    return getattr(mod, fonk)


# ---------------------------------------------------------------- ölçüm
def seviye_farki(a: str, b: str) -> int:
    return abs(ACILIYET_SIRASI.index(a) - ACILIYET_SIRASI.index(b))


def degerlendir(ornekler: list[dict], tahmin_al, bekle: float = 0.0) -> list[dict]:
    satirlar = []
    for i, o in enumerate(ornekler, 1):
        foto = str(FOTO_KLASORU / o["foto"]) if o.get("foto") else None
        if foto and not Path(foto).exists():
            print(f"  ! {o['id']}: fotoğraf bulunamadı ({o['foto']}), sadece metinle test ediliyor")
            foto = None
        bas = time.perf_counter()
        hata = None
        try:
            t = tahmin_al(o)
            if not isinstance(t, dict) or "kategori" not in t or "aciliyet" not in t:
                raise ValueError(f"Geçersiz çıktı: {t!r}")
            if t["aciliyet"] not in ACILIYET_SIRASI:
                raise ValueError(f"Geçersiz aciliyet: {t['aciliyet']!r}")
        except Exception as e:  # AI hatası testi durdurmaz, kaydedilir
            t, hata = None, f"{type(e).__name__}: {e}"
        sure = time.perf_counter() - bas

        b = o["beklenen"]
        kabul = b.get("kabul_edilen_kategoriler") or [b["kategori"]]
        ai_kat = kategori_cozumle(t["kategori"])[0] if t else None
        k = o["konum"]
        if t:
            y = yonlendir(t["kategori"], t["aciliyet"], o["metin"], t.get("ek_kategoriler"),
                          k["lat"], k["lng"], k.get("ilce"))
        else:  # AI hata verdiyse sistem Beyaz Masa'ya düşürür
            y = yonlendir("diger", "orta", o["metin"], None, k["lat"], k["lng"], k.get("ilce"))

        satirlar.append({
            "id": o["id"], "zorluk": o.get("zorluk", ""), "metin": o["metin"], "foto": o.get("foto") or "",
            "beklenen_kategori": b["kategori"], "beklenen_aciliyet": b["aciliyet"],
            "beklenen_birimler": b["birimler"],
            "ai_kategori": ai_kat, "ai_ham_cikti": t["kategori"] if t else None,
            "ai_aciliyet": t["aciliyet"] if t else None,
            "aciliyet_olculur": not b.get("aciliyet_degerlendirilmez", False),
            "ai_gerekce": (t or {}).get("gerekce", ""),
            "sistem_aciliyet": y["aciliyet"], "sistem_birimler": y["birimler"],
            "kategori_dogru": bool(t) and ai_kat in kabul,
            "aciliyet_dogru": bool(t) and t["aciliyet"] == b["aciliyet"],
            "aciliyet_yakin": bool(t) and seviye_farki(t["aciliyet"], b["aciliyet"]) <= 1,
            "sistem_aciliyet_dogru": y["aciliyet"] == b["aciliyet"],
            "birim_tam_dogru": set(y["birimler"]) == set(b["birimler"]),
            "ana_birim_dogru": b["birimler"][0] in y["birimler"],
            "hata": hata, "sure_sn": round(sure, 2),
        })
        r = satirlar[-1]
        durum = "HATA" if hata else ("✓" if r["kategori_dogru"] and (r["sistem_aciliyet_dogru"] or not r["aciliyet_olculur"]) else "✗")
        print(f"  [{i:>2}/{len(ornekler)}] {o['id']:<4} {durum}")
        if bekle:
            time.sleep(bekle)
    return satirlar


def yuzde(pay: int, payda: int) -> str:
    return f"%{100 * pay / payda:.1f} ({pay}/{payda})" if payda else "-"


def ozet_cikar(s: list[dict]) -> dict:
    n = len(s)
    ac = [r for r in s if r["aciliyet_olculur"]]  # veri setinden gelen fotoğraflarda aciliyet etiketi yok
    kritikler = [r for r in ac if r["beklenen_aciliyet"] == "kritik"]
    kritik_degil = [r for r in ac if r["beklenen_aciliyet"] != "kritik"]
    sureler = [r["sure_sn"] for r in s if not r["hata"]]
    return {
        "Örnek sayısı": f"{n} (aciliyeti ölçülen: {len(ac)})",
        "AI hata / yanıt vermedi": yuzde(sum(bool(r["hata"]) for r in s), n),
        "Kategori doğruluğu": yuzde(sum(r["kategori_dogru"] for r in s), n),
        "Aciliyet doğruluğu (AI, tam)": yuzde(sum(r["aciliyet_dogru"] for r in ac), len(ac)),
        "Aciliyet doğruluğu (AI, ±1 seviye)": yuzde(sum(r["aciliyet_yakin"] for r in ac), len(ac)),
        "Aciliyet doğruluğu (sistem, güvenlik kuralı sonrası)": yuzde(sum(r["sistem_aciliyet_dogru"] for r in ac), len(ac)),
        "Kritik yakalama (AI)": yuzde(sum(r["ai_aciliyet"] == "kritik" for r in kritikler), len(kritikler)),
        "Kritik yakalama (sistem)": yuzde(sum(r["sistem_aciliyet"] == "kritik" for r in kritikler), len(kritikler)),
        "Yanlış kritik alarm (sistem)": yuzde(sum(r["sistem_aciliyet"] == "kritik" for r in kritik_degil), len(kritik_degil)),
        "Doğru birime gitti (ana birim)": yuzde(sum(r["ana_birim_dogru"] for r in s), n),
        "Birim listesi tam doğru": yuzde(sum(r["birim_tam_dogru"] for r in s), n),
        "Ortalama yanıt süresi": f"{sum(sureler) / len(sureler):.2f} sn" if sureler else "-",
    }


def rapor_yaz(s: list[dict], ozet: dict, kaynak: str, yol: Path) -> None:
    satir = [f"# Şehir Nabzı · Yapay Zekâ Doğruluk Raporu\n", f"Test edilen: `{kaynak}`  \n",
             f"Tarih: {time.strftime('%d.%m.%Y %H:%M')}\n", "## Özet\n", "| Ölçüt | Sonuç |", "|---|---|"]
    satir += [f"| {k} | {v} |" for k, v in ozet.items()]

    satir += ["\n## Zorluğa göre\n", "| Zorluk | Kategori | Aciliyet (sistem) | Ana birim |", "|---|---|---|---|"]
    gruplar = defaultdict(list)
    for r in s:
        gruplar[r["zorluk"] or "-"].append(r)
    for z in ("kolay", "orta", "zor"):
        g = gruplar.get(z)
        ga = [r for r in g or [] if r["aciliyet_olculur"]]
        if g:
            satir.append(f"| {z} | {yuzde(sum(r['kategori_dogru'] for r in g), len(g))} | "
                         f"{yuzde(sum(r['sistem_aciliyet_dogru'] for r in ga), len(ga))} | "
                         f"{yuzde(sum(r['ana_birim_dogru'] for r in g), len(g))} |")

    satir += ["\n## Kategori bazında\n", "| Kategori | Doğru | En sık karıştırılan |", "|---|---|---|"]
    kat = defaultdict(list)
    for r in s:
        kat[r["beklenen_kategori"]].append(r)
    for k, g in sorted(kat.items()):
        yanlislar = Counter(r["ai_kategori"] or "HATA" for r in g if not r["kategori_dogru"])
        en = ", ".join(f"{x} ({c})" for x, c in yanlislar.most_common(2)) or "-"
        satir.append(f"| {KATEGORILER[k]['ad']} | {yuzde(sum(r['kategori_dogru'] for r in g), len(g))} | {en} |")

    kodlar = list(KATEGORILER)
    kisa = {"yol_kaldirim": "Yol", "cop_temizlik": "Çöp", "su_kanalizasyon": "Su",
            "elektrik_aydinlatma": "Elektrik", "diger": "Diğer"}
    satir += ["\n## Karışıklık matrisi (satır: doğru kategori, sütun: AI'ın dediği)\n",
              "| | " + " | ".join(kisa.get(k, k) for k in kodlar) + " | Hata/diğer |",
              "|---" * (len(kodlar) + 2) + "|"]
    for k in kodlar:
        g = [r for r in s if r["beklenen_kategori"] == k]
        if not g:
            continue
        say = Counter(r["ai_kategori"] if r["ai_kategori"] in kodlar else "?" for r in g)
        hucre = [f"**{say[x]}**" if x == k else str(say[x] or "") for x in kodlar]
        satir.append(f"| {kisa.get(k, k)} | " + " | ".join(hucre) + f" | {say['?'] or ''} |")

    hatalar = [r for r in s if not (r["kategori_dogru"] and r["ana_birim_dogru"]
                                    and (r["sistem_aciliyet_dogru"] or not r["aciliyet_olculur"]))]
    satir += [f"\n## Yanlış sonuçlar ({len(hatalar)})\n",
              "| ID | Metin | Beklenen | AI | Sistem birimleri |", "|---|---|---|---|---|"]
    for r in hatalar:
        ai = r["hata"] if r["hata"] else f"{r['ai_ham_cikti']} / {r['ai_aciliyet']}"
        satir.append(f"| {r['id']} | {(r['metin'] or '(fotoğraf) ' + r['foto'])[:60]} | {r['beklenen_kategori']} / {r['beklenen_aciliyet']} | "
                     f"{ai} | {', '.join(BIRIMLER[b] for b in r['sistem_birimler'])} |")
    yol.write_text("\n".join(satir) + "\n", encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description="Şehir Nabzı AI doğruluk testi")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--modul", help="dosya.py:fonksiyon  (AI modülünü doğrudan çağırır)")
    g.add_argument("--tahminler", help="Önceden kaydedilmiş AI çıktıları (JSON)")
    g.add_argument("--ornek", action="store_true", help="Basit kelime tahmincisiyle örnek rapor")
    p.add_argument("--set", default=str(VARSAYILAN_SET), help="Test seti JSON dosyası")
    p.add_argument("--bekle", type=float, default=0.0,
                   help="Her istek arası bekleme (sn). Ücretsiz API dakika limitine takılmamak için ör. 4")
    p.add_argument("--rapor", default=str(KOK / "test_raporu.md"))
    a = p.parse_args()

    ornekler = json.loads(Path(a.set).read_text(encoding="utf-8"))["ornekler"]

    if a.ornek:
        kaynak = "ornek_tahminci (basit kelime eşleştirme)"
        tahmin_al = lambda o: ornek_tahminci(o["metin"], None)
    elif a.tahminler:
        kaynak = a.tahminler
        kayitli = json.loads(Path(a.tahminler).read_text(encoding="utf-8"))

        def tahmin_al(o):
            if o["id"] not in kayitli:
                raise KeyError("bu örnek için tahmin yok")
            return kayitli[o["id"]]
    else:
        kaynak = a.modul
        fonk = modul_yukle(a.modul)

        def tahmin_al(o):
            foto = str(FOTO_KLASORU / o["foto"]) if o.get("foto") and (FOTO_KLASORU / o["foto"]).exists() else None
            return fonk(o["metin"], foto)

    print(f"{len(ornekler)} örnek test ediliyor ({kaynak})\n")
    s = degerlendir(ornekler, tahmin_al, a.bekle)
    ozet = ozet_cikar(s)

    print("\n" + "=" * 62)
    for k, v in ozet.items():
        print(f"  {k:<52} {v}")
    print("=" * 62)

    rapor = Path(a.rapor)
    rapor_yaz(s, ozet, kaynak, rapor)
    with open(rapor.with_name("test_sonuclari.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(s[0].keys()))
        w.writeheader()
        for r in s:
            w.writerow({**r, "beklenen_birimler": ",".join(r["beklenen_birimler"]),
                        "sistem_birimler": ",".join(r["sistem_birimler"])})
    print(f"\nRapor: {rapor}\nCSV:   {rapor.with_name('test_sonuclari.csv')}")


if __name__ == "__main__":
    main()
