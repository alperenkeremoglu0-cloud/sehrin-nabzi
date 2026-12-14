"""Hackathon veri setlerindeki sınıf adlarını bizim 4 kategorimize eşler.

Görüntü modeli (arkadaşının kısmı) bu veri setleriyle eğitilirse çıktısı
"Pothole Issues" ya da "D40" gibi ham bir sınıf adı olabilir. Bu dosya sayesinde
servis, bizim kodumuzu ("yol_kaldirim") da ham sınıf adını da kabul eder.

Kaynak: "Şehrin Geleceğini Kodla: Açık Veri Setleri & Kaynaklar" PDF'i.

  6. bölüm  Programmer-RD-AI/road-issues-detection-dataset (HF), 9.660 görüntü, 7 sınıf
  7. bölüm  Road Damage Dataset: Potholes, Cracks and Manholes (Kaggle), YOLO
  7. bölüm  RDD2022 / TamAko783/Unified_Road_Defect_Dataset (HF), YOLO
  5. bölüm  FloodIMG ve Flood Area Segmentation (Kaggle)

Elektrik ve aydınlatma için PDF'te veri seti yok. Bu yüzden Calgary (Kanada)
311 açık verisindeki sokak lambası başvuru türleri eklendi:
  https://data.calgary.ca/Services-and-Amenities/311-Service-Requests/iahh-g8bj
Bu veri tablo hâlindedir (fotoğraf ve vatandaş metni yok).
"""

from __future__ import annotations

import re

# ham sınıf adı (normalize edilmiş) -> (bizim kategori, varsayılan aciliyet, açıklama)
# Varsayılan aciliyet sadece test setinde beklenen değer olarak kullanılır;
# canlı sistemde aciliyeti AI modülü belirler.
SINIF_ESLEME: dict[str, tuple[str, str, str]] = {
    # --- road-issues-detection-dataset (6. bölüm) ---
    "pothole":                         ("yol_kaldirim", "yuksek", "Çukur"),
    "damaged road":                    ("yol_kaldirim", "orta",   "Hasarlı yol"),
    "littering garbage on public places": ("cop_temizlik", "orta", "Kamusal alanda çöp"),
    "vandalism":                       ("cop_temizlik", "dusuk",  "Vandalizm / grafiti (veri setinde temizlik grubunda)"),
    "broken road sign":                ("diger",        "orta",   "Kırık levha: trafik birimi, 4 kategori dışında"),
    "illegal parking":                 ("diger",        "dusuk",  "Hatalı park: Zabıta/emniyet, 4 kategori dışında"),
    "mixed":                           ("diger",        "orta",   "Karışık sınıf: tek birime atanamaz, metne bakılmalı"),
    # --- Road Damage Dataset: Potholes, Cracks and Manholes (7. bölüm) ---
    "crack":                           ("yol_kaldirim", "dusuk",  "Çatlak"),
    "cracks":                          ("yol_kaldirim", "dusuk",  "Çatlak"),
    "potholes":                        ("yol_kaldirim", "yuksek", "Çukur"),
    "manhole":                         ("su_kanalizasyon", "orta", "Rögar kapağı (İSKİ). Dikkat: kapağın görünmesi tek başına sorun değildir"),
    "manholes":                        ("su_kanalizasyon", "orta", "Rögar kapağı (İSKİ)"),
    "maintenance hole":                ("su_kanalizasyon", "orta", "Rögar kapağı (İSKİ)"),
    # --- RDD2022 / Unified Road Defect (7. bölüm) ---
    "d00":                             ("yol_kaldirim", "dusuk",  "Boyuna çatlak"),
    "d10":                             ("yol_kaldirim", "dusuk",  "Enine çatlak"),
    "d20":                             ("yol_kaldirim", "orta",   "Timsah sırtı çatlak"),
    "d40":                             ("yol_kaldirim", "yuksek", "Çukur"),
    "longitudinal crack":              ("yol_kaldirim", "dusuk",  "Boyuna çatlak"),
    "transverse crack":                ("yol_kaldirim", "dusuk",  "Enine çatlak"),
    "alligator crack":                 ("yol_kaldirim", "orta",   "Timsah sırtı çatlak"),
    # --- Calgary 311 sokak lambası başvuru türleri (Open Calgary) ---
    "roads streetlight maintenance":                 ("elektrik_aydinlatma", "orta",   "Lamba bakımı / yanmıyor"),
    "z roads streetlight many out residential road": ("elektrik_aydinlatma", "orta",   "Mahalle sokağında birden çok lamba yanmıyor"),
    "z roads streetlight one out residential road":  ("elektrik_aydinlatma", "dusuk",  "Mahalle sokağında tek lamba yanmıyor"),
    "z roads streetlight many out major road":       ("elektrik_aydinlatma", "yuksek", "Ana yolda birden çok lamba yanmıyor"),
    "z roads streetlight one out major road":        ("elektrik_aydinlatma", "orta",   "Ana yolda tek lamba yanmıyor"),
    "roads streetlight damage":                      ("elektrik_aydinlatma", "yuksek", "Hasarlı direk / armatür"),
    "z roads streetlight damage":                    ("elektrik_aydinlatma", "yuksek", "Hasarlı direk / armatür"),
    "z roads streetlight lens cover open":           ("elektrik_aydinlatma", "yuksek", "Armatür kapağı açık"),
    "z roads streetlight on daytime":                ("elektrik_aydinlatma", "dusuk",  "Gündüz yanık kalıyor"),
    "z roads streetlight flickering or cycling on/off": ("elektrik_aydinlatma", "dusuk", "Yanıp sönüyor"),
    "z roads streetlight pedestrian bridge or underpass": ("elektrik_aydinlatma", "orta", "Üst/alt geçit aydınlatması"),
    "z roads streetlight deerfoot or stoney trail":  ("elektrik_aydinlatma", "yuksek", "Otoyol aydınlatması"),
    "roads streetlight general inquiry":             ("elektrik_aydinlatma", "dusuk",  "Genel aydınlatma talebi"),
    "z roads streetlight general inquiry":           ("elektrik_aydinlatma", "dusuk",  "Genel aydınlatma talebi"),
    "roads streetlight specialty and bridge light maintenance": ("elektrik_aydinlatma", "orta", "Köprü / özel aydınlatma"),
    # --- Sel veri setleri (5. bölüm) ---
    "flood":                           ("su_kanalizasyon", "yuksek", "Su baskını"),
    "flooding":                        ("su_kanalizasyon", "yuksek", "Su baskını"),
    "water":                           ("su_kanalizasyon", "orta",   "Su birikintisi"),
}


def _normal(sinif: str) -> str:
    s = sinif.strip().lower().replace("_", " ").replace("-", " ")
    s = re.sub(r"\bissues?\b", "", s)          # "Pothole Issues" -> "pothole"
    s = re.sub(r"^\d+\s*[:.)-]?\s*", "", s)    # "3 - Littering..." -> "littering..."
    return re.sub(r"\s+", " ", s).strip()


def sinif_bul(sinif: str) -> tuple[str, str, str] | None:
    """Ham sınıf adını eşle. Bulamazsa None."""
    return SINIF_ESLEME.get(_normal(sinif))
