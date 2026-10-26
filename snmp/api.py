"""SNMP tarafının REST API'si: /api/devices ve /api/metrics.

ORTAK.md kuralları:
- Adresler hep /api/ önekli, hep çoğul.
- Filtre parametreleri: ?device_id=&start=&end=&page=
- Liste uçları sayfalı döner (sayfa içeriği + toplam kayıt sayısı).
- Hata formatı: {"error": "...", "detail": "..."}
- Tarih/saat: UTC + ISO 8601.

Cihazın online/offline durumu, devices tablosunda değil, o cihazın en
son metrics satırında tutulur (ORTAK.md kuralı: bu kararı sadece SNMP
tarafı verir). /api/devices bu yüzden devices ile en son metrics
satırını LEFT JOIN LATERAL ile birleştirir.
"""

from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

from common.db import get_connection

app = FastAPI(title="SNMP API")

PAGE_SIZE = 50


def error_response(status_code: int, error: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": error, "detail": detail})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError):
    # exc.errors() ham pydantic hatalarini (dosya yolu, stack izi gibi
    # sizan bilgiler olmadan) sade bir listeye cevirir.
    details = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
    return error_response(400, "invalid_request", details)


@app.exception_handler(Exception)
async def unhandled_error_handler(_request: Request, exc: Exception):
    return error_response(500, "internal_error", str(exc))


def to_iso(value):
    """datetime -> 'YYYY-MM-DDTHH:MM:SSZ'. None olduğu gibi kalır."""
    if value is None:
        return None
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


SELECT_DEVICES = """
    SELECT d.id, d.name, d.ip_address, d.type, d.location,
           m.status, m.cpu, m.ram, m.uptime, m.traffic_in, m.traffic_out,
           m.timestamp AS last_seen
    FROM devices d
    LEFT JOIN LATERAL (
        SELECT status, cpu, ram, uptime, traffic_in, traffic_out, timestamp
        FROM metrics
        WHERE metrics.device_id = d.id
        ORDER BY timestamp DESC
        LIMIT 1
    ) m ON true
    ORDER BY d.id
    LIMIT %(limit)s OFFSET %(offset)s
"""

COUNT_DEVICES = "SELECT COUNT(*) AS total FROM devices"


@app.get("/api/devices")
def list_devices(page: int = Query(1, ge=1)):
    offset = (page - 1) * PAGE_SIZE
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(SELECT_DEVICES, {"limit": PAGE_SIZE, "offset": offset})
            rows = cur.fetchall()
            cur.execute(COUNT_DEVICES)
            total = cur.fetchone()["total"]

    items = [
        {
            "id": row["id"],
            "name": row["name"],
            "ip_address": row["ip_address"],
            "type": row["type"],
            "location": row["location"],
            "status": row["status"],  # metrics hiç yoksa None
            "cpu": row["cpu"],
            "ram": row["ram"],
            "uptime": row["uptime"],
            "traffic_in": row["traffic_in"],
            "traffic_out": row["traffic_out"],
            "last_seen": to_iso(row["last_seen"]),
        }
        for row in rows
    ]
    return {"items": items, "total": total, "page": page}


SELECT_METRICS = """
    SELECT id, device_id, timestamp, status, cpu, ram, uptime, traffic_in, traffic_out
    FROM metrics
    WHERE (%(device_id)s::integer IS NULL OR device_id = %(device_id)s::integer)
      AND (%(start)s::timestamptz IS NULL OR timestamp >= %(start)s::timestamptz)
      AND (%(end)s::timestamptz IS NULL OR timestamp <= %(end)s::timestamptz)
    ORDER BY timestamp DESC
    LIMIT %(limit)s OFFSET %(offset)s
"""

COUNT_METRICS = """
    SELECT COUNT(*) AS total
    FROM metrics
    WHERE (%(device_id)s::integer IS NULL OR device_id = %(device_id)s::integer)
      AND (%(start)s::timestamptz IS NULL OR timestamp >= %(start)s::timestamptz)
      AND (%(end)s::timestamptz IS NULL OR timestamp <= %(end)s::timestamptz)
"""


@app.get("/api/metrics")
def list_metrics(
    device_id: int | None = Query(None),
    start: str | None = Query(None, description="ISO 8601, ör. 2026-10-17T18:04:21Z"),
    end: str | None = Query(None, description="ISO 8601, ör. 2026-10-17T18:04:21Z"),
    page: int = Query(1, ge=1),
):
    offset = (page - 1) * PAGE_SIZE
    params = {"device_id": device_id, "start": start, "end": end, "limit": PAGE_SIZE, "offset": offset}

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(SELECT_METRICS, params)
            rows = cur.fetchall()
            cur.execute(COUNT_METRICS, params)
            total = cur.fetchone()["total"]

    items = [
        {
            "id": row["id"],
            "device_id": row["device_id"],
            "timestamp": to_iso(row["timestamp"]),
            "status": row["status"],
            "cpu": row["cpu"],
            "ram": row["ram"],
            "uptime": row["uptime"],
            "traffic_in": row["traffic_in"],
            "traffic_out": row["traffic_out"],
        }
        for row in rows
    ]
    return {"items": items, "total": total, "page": page}


# API rotaları yukarıda tanımlandı; statik dosya sunumu en sonda
# çünkü "/" altındaki eşleşmeyen her şey buraya düşüyor, /api/* değil.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
