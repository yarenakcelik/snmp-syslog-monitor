from typing import Annotated

from fastapi import APIRouter, Query
from psycopg.rows import dict_row

from common.api_utils import fetch_page
from common.db import get_connection

# Ortak uç: /api/devices. SNMP ve Syslog cihazları aynı tabloda.
# prefix: bu dosyadaki tüm yollar "/api/devices" ile başlar.
# tags: /docs sayfasında uçları başlık altında gruplar.
router = APIRouter(prefix="/api/devices", tags=["devices"])


@router.get("")
def list_devices(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """Kayıtlı tüm cihazlar (syslog'un otomatik eklediği 'unknown' cihazlar dahil), sayfalı."""
    # with bloğu bitince bağlantı otomatik kapanır: her istek kendi bağlantısını
    # açar, işi bitince bırakır.
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            return fetch_page(cur, "SELECT id, name, ip_address, type, location",
                              " FROM devices", [], " ORDER BY id", page, page_size)
