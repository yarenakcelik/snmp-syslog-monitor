"""Ortak FastAPI uygulamasi -- projenin web sunucusu.

Ne yapar: SNMP (/api/devices, /api/metrics) ve Syslog (/api/logs) uclarini tek
uygulamada birlestirir, ortak hata formatini kurar ve frontend/ klasorundeki
sayfalari sunar ("/" -> Dashboard). Arayuz ile API ayni adreste oldugu icin
tarayicida CORS sorunu yok. Otomatik API belgesi: http://127.0.0.1:8000/docs
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from common.api_utils import register_error_handlers
from snmp.api import devices_router, metrics_router
from syslog.api import router as logs_router

# Ortak API uygulaması. SNMP ve Syslog modüllerinin uçları burada birleşir.
# Çalıştırma (proje kökünden): uvicorn main:app --reload
app = FastAPI(
    title="SNMP + Syslog Ag Izleme API",
    description="Cihazlar (/api/devices), SNMP olcumleri (/api/metrics), Syslog kayitlari (/api/logs)",
)

# Tüm hatalar ORTAK.md formatında dönsün: { "error": ..., "detail": ... }
register_error_handlers(app)

# Her modül kendi uçlarını kendi dosyasında tanımlar, burada sadece takılır.
# /api/devices SNMP tarafında: online/offline kararını SNMP verdiği için
# cihaz listesi en son ölçümle (status/cpu/ram) birlikte dönüyor.
app.include_router(devices_router)
app.include_router(metrics_router)
app.include_router(logs_router)


# GET /api/health -> API ayakta mı? En basit uç: veritabanına bile dokunmuyor.
@app.get("/api/health")
def health():
    return {"status": "ok"}


# API rotaları yukarıda tanımlandı; statik dosya sunumu en sonda çünkü
# "/" altındaki eşleşmeyen her şey buraya düşüyor, /api/* yollarına değil.
app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent / "frontend", html=True), name="frontend")
