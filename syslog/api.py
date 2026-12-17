"""Syslog REST API uclari (yol haritasi 4. adim).

Ne yapar: Veritabanindaki loglari JSON olarak sunar.
  GET /api/logs        -> loglar, en yeni en ustte, sayfali.
                          Filtreler: ?device_id=&severity=&start=&end=&page=&page_size=
  GET /api/logs/{id}   -> tek log; yoksa 404
Hatalar ortak formatta doner: {"error": ..., "detail": ...} (common/api_utils.py).
Bu router main.py'de uygulamaya takilir; ayri calistirilmaz.
"""

from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from psycopg.rows import dict_row

from common.api_utils import fetch_page, iso_utc
from common.db import get_connection

# Syslog uçları: /api/logs
router = APIRouter(prefix="/api/logs", tags=["logs"])

# Log + cihaz adı/IP'si tek sorguda (JOIN). Arayüz cihaz adını ayrıca sormasın.
# SELECT ve FROM ayrı: sayfalamada aynı FROM ile count(*) de çalıştırılıyor.
LOG_SELECT = """
    SELECT l.id, l.device_id, d.name AS device_name, d.ip_address AS device_ip,
           l.timestamp, l.severity, l.message
"""
LOG_FROM = " FROM logs l JOIN devices d ON d.id = l.device_id"
LOG_ORDER = " ORDER BY l.timestamp DESC, l.id DESC"   # en yeni en üstte, sıra sabit

# İzin verilen severity değerleri (syslog_parser.SEVERITY_NAMES ile aynı).
# Başka bir değer gelirse FastAPI 422 döner; /docs'ta açılır liste olarak görünür.
Severity = Literal["emergency", "alert", "critical", "error",
                   "warning", "notice", "info", "debug"]


def _to_json(row):
    """Veritabanı satırını API cevabına çevirir (zamanı ORTAK formatına sokar)."""
    return {**row, "timestamp": iso_utc(row["timestamp"])}


def _as_utc(dt):
    """Saat dilimi yazılmamış tarihi UTC kabul et (ORTAK.md: her yerde UTC)."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


@router.get("")
def list_logs(
    device_id: int | None = None,
    severity: Severity | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
):
    """Loglar, en yeni en üstte, sayfalı. Filtreler isteğe bağlı; zaman aralığı start <= t < end."""
    start, end = _as_utc(start), _as_utc(end)
    if start and end and start >= end:
        raise HTTPException(status_code=422, detail="start, end'den once olmali")

    # Sadece verilen filtreleri ekle. SQL metnine yalnızca bizim sabit
    # parçalarımız girer; kullanıcının değerleri params listesinde ayrı gider.
    conditions, params = [], []
    if device_id is not None:
        conditions.append("l.device_id = %s")
        params.append(device_id)
    if severity is not None:
        conditions.append("l.severity = %s")
        params.append(severity)
    if start is not None:
        conditions.append("l.timestamp >= %s")
        params.append(start)
    if end is not None:
        conditions.append("l.timestamp < %s")
        params.append(end)

    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    # Her istek kendi baglantisini acar; `with` bitince baglanti kapanir.
    # dict_row: satirlar {sutun_adi: deger} sozlugu olarak gelir -> dogrudan JSON.
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            result = fetch_page(cur, LOG_SELECT, LOG_FROM + where, params, LOG_ORDER,
                                page, page_size)

    result["items"] = [_to_json(r) for r in result["items"]]
    return result


@router.get("/{log_id}")
def get_log(log_id: int):
    """Tek bir log kaydı. Yoksa 404."""
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(LOG_SELECT + LOG_FROM + " WHERE l.id = %s", (log_id,))
            row = cur.fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail=f"{log_id} numarali log bulunamadi")
    return _to_json(row)
