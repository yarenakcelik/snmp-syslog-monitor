# Toplanmış bir metriği (collector.collect() çıktısı) metrics tablosuna yazar.

INSERT_METRIC = """
    INSERT INTO metrics (device_id, timestamp, status, cpu, ram, uptime, traffic_in, traffic_out)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING id
"""


def save_metric(conn, device_id, metric):
    """metric: collector.collect() çıktısı dict. Yeni kaydın id'sini döndürür."""
    with conn.transaction():
        with conn.cursor() as cur:
            # %s yer tutucuları: değerleri psycopg güvenli şekilde yerleştirir
            # (SQL injection'a karşı). Metni asla f-string ile SQL'e gömmüyoruz.
            cur.execute(
                INSERT_METRIC,
                (
                    device_id,
                    metric["timestamp"],
                    metric["status"],
                    metric["cpu"],
                    metric["ram"],
                    metric["uptime"],
                    metric["traffic_in"],
                    metric["traffic_out"],
                ),
            )
            return cur.fetchone()[0]
