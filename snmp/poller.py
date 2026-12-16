"""devices tablosundaki tüm cihazları periyodik olarak SNMP ile sorgulayıp
metrics tablosuna yazan döngü.

Syslog tarafı dışarıdan gelen paketi dinler (push); burada ise biz belirli
aralıklarla cihazlara gidip soruyoruz (pull).
"""

import time

import psycopg

from common.db import get_connection
from snmp.collector import collect
from snmp.metrics_writer import save_metric

POLL_INTERVAL_SECONDS = 30

SELECT_DEVICES = "SELECT id, ip_address, name FROM devices"


def poll_once(conn):
    """Bir tur: tüm cihazları sorgular. Bağlantı koptuysa yeniden açılmış
    halini döndürür, böylece çağıran taraf elindeki conn'u güncelleyebilir."""
    with conn.cursor() as cur:
        cur.execute(SELECT_DEVICES)
        devices = cur.fetchall()

    for device_id, ip, name in devices:
        # collect() tek bir cihazda garip/bozuk bir SNMP cevabıyla patlarsa
        # (pysnmp içi bir hata), bu cihazı atlayıp diğerlerine geçmeliyiz --
        # tek bozuk cihaz yüzünden tüm izleme durmasın.
        try:
            metric = collect(ip)
        except Exception as e:
            print(f"{name} ({ip}) -> SNMP hatasi, atlaniyor: {e}")
            continue

        zaman = metric["timestamp"].strftime("%Y-%m-%dT%H:%M:%SZ")  # UTC + ISO 8601
        print(
            f"{zaman} {name} ({ip}) -> {metric['status']} "
            f"cpu={metric['cpu']} ram={metric['ram']} uptime={metric['uptime']}"
        )
        # Bir cihaz yazılamasa da döngü diğer cihazlarla devam etmeli.
        try:
            metric_id = save_metric(conn, device_id, metric)
            print(f"    -> metrics tablosuna yazildi (id={metric_id})")
        except psycopg.Error as e:
            print(f"    !! veritabanina yazilamadi: {e}")
            if conn.closed:  # bağlantı koptuysa yeniden aç
                try:
                    conn = get_connection()
                except psycopg.Error:
                    pass

    return conn


if __name__ == "__main__":
    conn = get_connection()
    print(f"SNMP poller {POLL_INTERVAL_SECONDS}s aralıkla çalışıyor... (durdurmak için Ctrl+C)")
    while True:
        # Veritabanı bir süre kapalı kalsa bile poller kapanmaz, sonraki turda
        # yeniden bağlanmayı dener.
        try:
            if conn.closed:
                conn = get_connection()
            conn = poll_once(conn)
        except psycopg.Error as e:
            print(f"!! veritabani hatasi, {POLL_INTERVAL_SECONDS}s sonra tekrar denenecek: {e}")
        time.sleep(POLL_INTERVAL_SECONDS)
