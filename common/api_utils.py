"""Ortak API yardimcilari (ORTAK.md API kurallari tek yerde).

Ne yapar:
- iso_utc(): tarihleri "2026-10-17T18:04:21Z" bicimine cevirir (UTC + ISO 8601).
- fetch_page(): sayfali sorgu; {items, total, page, page_size, pages} zarfini dondurur.
- register_error_handlers(): tum hatalari {"error": ..., "detail": ...} formatina sokar
  (404 bulunamadi, 422 gecersiz parametre, 500 beklenmeyen hata).
SNMP ve Syslog uclari ayni kurallari bu dosyadan kullanir.
"""

from datetime import timezone
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

# ORTAK.md kuralları: tarih UTC + ISO 8601, hata { "error": ..., "detail": ... }


def iso_utc(dt):
    """datetime -> '2026-10-17T18:04:21Z' (ORTAK.md tarih formatı)."""
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_page(cur, select_sql, from_sql, params, order_sql, page, page_size):
    """Sayfalı sorgu: aynı filtrelerle önce toplamı sayar, sonra tek sayfayı getirir.

    select_sql : "SELECT a, b, c"            (istenen sütunlar)
    from_sql   : " FROM ... WHERE ..."       (tablo + filtreler; %s yer tutucularıyla)
    params     : from_sql içindeki %s'lerin değerleri
    order_sql  : " ORDER BY ..."             (sayfalamada sıra sabit olmalı)
    Dönen: ORTAK.md liste zarfı {items, total, page, page_size, pages}
    """
    cur.execute("SELECT count(*) AS total" + from_sql, params)
    total = cur.fetchone()["total"]

    # OFFSET: atlanacak satir sayisi. 3. sayfa, 50'lik -> ilk 100 satiri atla.
    offset = (page - 1) * page_size
    cur.execute(select_sql + from_sql + order_sql + " LIMIT %s OFFSET %s",
                [*params, page_size, offset])
    rows = cur.fetchall()

    return {
        "items": rows,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,   # yukarı yuvarlanmış bölme
    }


def _error(status_code, detail):
    # "error": durum kodunun standart adı (ör. 404 -> "Not Found")
    return JSONResponse(
        status_code=status_code,
        content={"error": HTTPStatus(status_code).phrase, "detail": detail},
    )


def register_error_handlers(app: FastAPI):
    """Tüm hataları ortak formata çeviren yakalayıcıları uygulamaya ekler."""

    # raise HTTPException(...) ve olmayan yollar (404) buraya düşer
    @app.exception_handler(StarletteHTTPException)
    def http_error(request: Request, exc: StarletteHTTPException):
        return _error(exc.status_code, exc.detail)

    # Tip doğrulaması başarısız (ör. /api/logs/abc) -> 422
    @app.exception_handler(RequestValidationError)
    def validation_error(request: Request, exc: RequestValidationError):
        # Her hata için "parametre: sebep" (ör. "log_id: Input should be a valid integer")
        problems = [f"{err['loc'][-1]}: {err['msg']}" for err in exc.errors()]
        return _error(422, "; ".join(problems))

    # Beklenmeyen her şey (ör. veritabanı kapalı) -> 500.
    # İç ayrıntıyı istemciye göstermiyoruz; uvicorn terminaline yazılıyor.
    @app.exception_handler(Exception)
    def unexpected_error(request: Request, exc: Exception):
        return _error(500, "Beklenmeyen sunucu hatasi")
