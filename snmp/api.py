from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Query
from psycopg.rows import dict_row

from common.api_utils import fetch_page, iso_utc
from common.db import get_connection

# Cihazlar: /api/devices. Syslog'un common/devices_api.py'si bunun yerine
# silindi -- devices burada, en son metrics satırıyla (status/cpu/ram) birlikte
# dönüyor çünkü online/offline kararını ORTAK.md gereği sadece SNMP tarafı verir.
devices_router = APIRouter(prefix="/api/devices", tags=["devices"])

# SNMP ölçümleri: /api/metrics
metrics_router = APIRouter(prefix="/api/metrics", tags=["metrics"])

# Cihaz + en son ölçümü tek sorguda (LEFT JOIN LATERAL). Metrics hiç yoksa
# (henüz hiç sorgulanmamış cihaz) status/cpu/... None döner.
DEVICE_SELECT = """
    SELECT d.id, d.name, d.ip_address, d.type, d.location,
           m.status, m.cpu, m.ram, m.uptime, m.traffic_in, m.traffic_out,
           m.timestamp AS last_seen
"""
DEVICE_FROM = """
    FROM devices d
    LEFT JOIN LATERAL (
        SELECT status, cpu, ram, uptime, traffic_in, traffic_out, timestamp
        FROM metrics
        WHERE metrics.device_id = d.id
        ORDER BY timestamp DESC
        LIMIT 1
    ) m ON true
"""
DEVICE_ORDER = " ORDER BY d.id"


def _device_to_json(row):
    return {**row, "last_seen": iso_utc(row["last_seen"])}


@devices_router.get("")
def list_devices(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """Kayıtlı tüm cihazlar, en son SNMP ölçümüyle (durum/cpu/ram) birlikte, sayfalı."""
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            result = fetch_page(cur, DEVICE_SELECT, DEVICE_FROM, [], DEVICE_ORDER, page, page_size)

    result["items"] = [_device_to_json(r) for r in result["items"]]
    return result


METRIC_SELECT = "SELECT id, device_id, timestamp, status, cpu, ram, uptime, traffic_in, traffic_out"
METRIC_FROM = " FROM metrics"
METRIC_ORDER = " ORDER BY timestamp DESC, id DESC"


def _metric_to_json(row):
    return {**row, "timestamp": iso_utc(row["timestamp"])}


def _as_utc(dt):
    """Saat dilimi yazılmamış tarihi UTC kabul et (ORTAK.md: her yerde UTC)."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


@metrics_router.get("")
def list_metrics(
    device_id: int | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """SNMP ölçümleri, en yeni en üstte, sayfalı. Zaman aralığı start <= t < end."""
    start, end = _as_utc(start), _as_utc(end)

    conditions, params = [], []
    if device_id is not None:
        conditions.append("device_id = %s")
        params.append(device_id)
    if start is not None:
        conditions.append("timestamp >= %s")
        params.append(start)
    if end is not None:
        conditions.append("timestamp < %s")
        params.append(end)

    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            result = fetch_page(cur, METRIC_SELECT, METRIC_FROM + where, params, METRIC_ORDER,
                                page, page_size)

    result["items"] = [_metric_to_json(r) for r in result["items"]]
    return result
