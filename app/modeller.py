"""Veri sözleşmesi: mobil uygulama / AI modülü bu formatta veri gönderir."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Aciliyet = Literal["kritik", "yuksek", "orta", "dusuk"]


class Konum(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    ilce: Optional[str] = None
    adres: Optional[str] = None


class Medya(BaseModel):
    tur: Literal["foto", "video", "ses"]
    url: str  # dosyanın kaydedildiği yer (bulanıklaştırılmış hâli)


class AISonucu(BaseModel):
    """Arkadaşının AI modülünün çıktısı."""
    kategori: str
    aciliyet: str
    gerekce: str = ""
    guven: Optional[float] = Field(None, ge=0, le=1)
    ek_kategoriler: list[str] = []


class BildirimGirdi(BaseModel):
    kaynak_id: Optional[str] = None  # mobil uygulamadaki id (aynı bildirim iki kez gelirse tanımak için)
    metin: str = ""
    medya: list[Medya] = []
    konum: Konum
    zaman: Optional[str] = None  # ISO 8601; boşsa sunucu saati
    ai: Optional[AISonucu] = None  # AI hata verdiyse None gönderilir -> Beyaz Masa


class DurumGuncelle(BaseModel):
    durum: Literal["yeni", "birime_iletildi", "ekip_yolda", "cozuldu", "reddedildi"]
    not_: Optional[str] = Field(None, alias="not")
