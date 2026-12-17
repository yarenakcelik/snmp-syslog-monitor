"""Veritabanina yazma (yol haritasi 3. adim).

Ne yapar: parse() sonucunu PostgreSQL'e kaydeder. Once logu gonderen cihazi
`devices` tablosunda kaynak IP ile bulur; kayitli degilse type='unknown' ile
otomatik ekler (log kaybolmasin diye). Sonra logu `logs` tablosuna yazar.

Guvenlik: tum degerler %s yer tutuculariyla gider (SQL injection'a karsi).
"""

SELECT_DEVICE = "SELECT id FROM devices WHERE ip_address = %s"

# Kayıtlı olmayan IP'den log gelirse cihazı otomatik ekle.
# ON CONFLICT DO NOTHING: aynı anda başka biri eklediyse hata verme.
INSERT_DEVICE = """
    INSERT INTO devices (name, ip_address, type)
    VALUES (%s, %s, 'unknown')
    ON CONFLICT (ip_address) DO NOTHING
"""

INSERT_LOG = """
    INSERT INTO logs (device_id, timestamp, severity, message)
    VALUES (%s, %s, %s, %s)
    RETURNING id
"""


def find_or_create_device(cur, ip, hostname):
    """Kaynak IP'ye ait cihazın id'sini döndürür; yoksa önce ekler."""
    cur.execute(SELECT_DEVICE, (ip,))
    row = cur.fetchone()
    if row:
        return row[0]

    # Ad olarak mesajdaki hostname'i kullan; o da yoksa IP'yi.
    cur.execute(INSERT_DEVICE, (hostname or ip, ip))
    cur.execute(SELECT_DEVICE, (ip,))
    return cur.fetchone()[0]


def save_log(conn, log):
    """Logu `logs` tablosuna yazar, yeni kaydın id'sini döndürür.

    Cihaz ekleme + log ekleme tek bir transaction içinde: biri başarısız
    olursa ikisi de geri alınır, yarım kayıt kalmaz.
    """
    with conn.transaction():
        with conn.cursor() as cur:
            device_id = find_or_create_device(cur, log["source_ip"], log["hostname"])
            # %s yer tutucuları: değerleri psycopg güvenli şekilde yerleştirir
            # (SQL injection'a karşı). Metni asla f-string ile SQL'e gömmüyoruz.
            cur.execute(INSERT_LOG, (device_id, log["timestamp"], log["severity"], log["message"]))
            return cur.fetchone()[0]
