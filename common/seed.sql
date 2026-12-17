-- Baslangic cihazlari (seed verisi).
-- Calistirma: psql -U postgres -d netmon -f common\seed.sql
-- ON CONFLICT DO NOTHING: ayni IP zaten varsa atla, ikinci calistirmada hata verme.
-- NOT: GNS3/gercek Cisco kapsam disi (2026-12-15); demo test gondericisi ve SNMP
--      simulatoru ile yapiliyor. Router/Switch satirlari ornek cihazdir.

INSERT INTO devices (name, ip_address, type, location) VALUES
    ('Test-PC',   '127.0.0.1',       'server', 'Gelistirme bilgisayari'),
    ('Router-01', '192.168.100.1',   'router', 'GNS3 lab'),
    ('Switch-01', '192.168.100.2',   'switch', 'GNS3 lab')
ON CONFLICT (ip_address) DO NOTHING;
