"""Şehir Nabzı - bildirim kayıt ve yönlendirme servisi.

Çalıştırma:  uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
Dokümantasyon (otomatik): http://localhost:8000/docs
Demo panel:               http://localhost:8000/panel
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

from .birimler import ACILIYET_ETIKET, BIRIMLER, KATEGORILER
from .modeller import BildirimGirdi, DurumGuncelle
from .veritabani import Veritabani

app = FastAPI(title="Şehir Nabzı - Bildirim Servisi", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

db = Veritabani(os.environ.get("SEHIR_NABZI_DB", Path(__file__).resolve().parent.parent / "sehir_nabzi.db"))
PANEL_DOSYASI = Path(__file__).resolve().parent.parent / "panel" / "index.html"

# ---- Canlı akış (Server-Sent Events): panel açıkken yeni olaylar anında düşer ----
_aboneler: set[asyncio.Queue] = set()


async def yayinla(olay_tipi: str, veri: dict) -> None:
    mesaj = f"event: {olay_tipi}\ndata: {json.dumps(veri, ensure_ascii=False)}\n\n"
    for q in list(_aboneler):
        try:
            q.put_nowait(mesaj)
        except asyncio.QueueFull:
            _aboneler.discard(q)


@app.get("/akis", summary="Panel için canlı olay akışı (SSE)")
async def akis(request: Request):
    q: asyncio.Queue = asyncio.Queue(maxsize=100)
    _aboneler.add(q)

    async def uret():
        try:
            yield "event: bagli\ndata: {}\n\n"
            while not await request.is_disconnected():
                try:
                    yield await asyncio.wait_for(q.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": canli\n\n"  # bağlantı kopmasın diye
        finally:
            _aboneler.discard(q)

    return StreamingResponse(uret(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---- Bildirim alma ----
@app.post("/bildirimler", status_code=201, summary="Yeni bildirim (AI sonucu ile birlikte)")
async def bildirim_al(girdi: BildirimGirdi):
    try:
        sonuc = db.bildirim_kaydet(girdi.model_dump())
    except Exception as e:  # veritabanı hatasında mobil uygulama tekrar deneyebilsin
        raise HTTPException(503, f"Bildirim kaydedilemedi, tekrar deneyin: {e}") from e
    if not sonuc["tekrar_gonderim"]:
        await yayinla("yeni_olay" if sonuc["yeni_olay"] else "olay_guncellendi", sonuc["olay"])
    o = sonuc["olay"]
    return {
        "olay_id": o["id"],
        "yeni_olay": sonuc["yeni_olay"],
        "tekrar_gonderim": sonuc["tekrar_gonderim"],
        "aciliyet": o["aciliyet"],
        "birimler": [BIRIMLER[b] for b in o["birimler"]],
        "bildirim_sayisi": o["bildirim_sayisi"],
        "vatandasa_mesaj": vatandas_mesaji(o, sonuc["yeni_olay"]),
    }


def vatandas_mesaji(o: dict, yeni: bool) -> str:
    birim = BIRIMLER[o["birimler"][0]]
    if o["aciliyet"] == "kritik":
        return (f"Bildiriminiz KRİTİK olarak işaretlendi ve {birim} birimine iletildi. "
                "Can güvenliği riski varsa lütfen 112'yi de arayın.")
    if not yeni:
        return f"Bu sorun daha önce bildirilmiş; bildiriminiz kayda eklendi ({o['bildirim_sayisi']}. bildirim)."
    return f"Bildiriminiz alındı ve {birim} birimine iletildi. Takip no: {o['id']}"


# ---- Panel / birim uç noktaları ----
@app.get("/olaylar", summary="Olay listesi (öncelik puanına göre sıralı)")
def olaylar(birim: str | None = Query(None, description="YOL_BAKIM, ISTAC, ISKI, BEDAS, AYEDAS, BEYAZ_MASA"),
            aciliyet: str | None = None, durum: str | None = None,
            acik: bool = Query(False, description="Sadece çözülmemiş olaylar"), limit: int = 500):
    return db.olaylari_listele(birim, aciliyet, durum, acik, limit)


@app.get("/olaylar/{olay_id}", summary="Olay detayı (tüm bildirimler + durum geçmişi)")
def olay_detay(olay_id: int):
    o = db.olay_getir(olay_id, detayli=True)
    if not o:
        raise HTTPException(404, "Olay bulunamadı")
    return o


@app.patch("/olaylar/{olay_id}/durum", summary="Birim olayın durumunu günceller")
async def durum(olay_id: int, g: DurumGuncelle):
    o = db.durum_guncelle(olay_id, g.durum, g.not_)
    if not o:
        raise HTTPException(404, "Olay bulunamadı")
    await yayinla("olay_guncellendi", o)
    return o


@app.get("/birimler/{birim}/kuyruk", summary="Bir birimin açık iş kuyruğu")
def birim_kuyrugu(birim: str):
    if birim not in BIRIMLER:
        raise HTTPException(404, f"Bilinmeyen birim. Geçerli: {', '.join(BIRIMLER)}")
    return db.olaylari_listele(birim=birim, acik=True)


@app.get("/sozluk", summary="Kategori, birim ve aciliyet adları (panel/mobil için)")
def sozluk():
    return {"birimler": BIRIMLER, "aciliyet": ACILIYET_ETIKET,
            "kategoriler": {k: v["ad"] for k, v in KATEGORILER.items()}}


@app.get("/istatistik")
def istatistik():
    return db.istatistik()


@app.get("/panel", include_in_schema=False)
def panel():
    return FileResponse(PANEL_DOSYASI)


@app.get("/", include_in_schema=False)
def kok():
    return {"servis": "Şehir Nabzı", "dokumantasyon": "/docs", "panel": "/panel"}
