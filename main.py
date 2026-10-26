from fastapi import FastAPI

from common.api_utils import register_error_handlers
from common.devices_api import router as devices_router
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
app.include_router(devices_router)
app.include_router(logs_router)


# GET /api/health -> API ayakta mı? En basit uç: veritabanına bile dokunmuyor.
@app.get("/api/health")
def health():
    return {"status": "ok"}
