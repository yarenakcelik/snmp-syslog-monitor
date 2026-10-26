-- Ortak veritabani semasi (ORTAK.md bolum 2).
-- Calistirma: psql -U postgres -d netmon -f common\schema.sql
-- IF NOT EXISTS: dosya ikinci kez calistirilirsa hata vermez, var olani bozmaz.

-- Ortak cihaz tablosu: SNMP ve Syslog ikisi de buraya baglanir.
CREATE TABLE IF NOT EXISTS devices (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL,
    ip_address  TEXT NOT NULL UNIQUE,   -- syslog cihazi kaynak IP ile bulur; ayni IP iki kez olamaz
    type        TEXT NOT NULL,          -- router / switch / server / unknown
    location    TEXT
);

-- SNMP olcumleri
CREATE TABLE IF NOT EXISTS metrics (
    id           SERIAL PRIMARY KEY,
    device_id    INTEGER NOT NULL REFERENCES devices(id),
    timestamp    TIMESTAMPTZ NOT NULL,
    status       TEXT NOT NULL,         -- online / offline
    cpu          INTEGER,
    ram          INTEGER,
    uptime       BIGINT,
    traffic_in   BIGINT,
    traffic_out  BIGINT
);

-- Syslog kayitlari
CREATE TABLE IF NOT EXISTS logs (
    id          SERIAL PRIMARY KEY,
    device_id   INTEGER NOT NULL REFERENCES devices(id),
    timestamp   TIMESTAMPTZ NOT NULL,
    severity    TEXT NOT NULL,          -- emergency ... debug (RFC 5424)
    message     TEXT NOT NULL
);

-- Indeksler: API filtreleri (?device_id=&severity=&start=&end=) hizli calissin diye.
CREATE INDEX IF NOT EXISTS idx_logs_device_time ON logs (device_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_logs_time        ON logs (timestamp);
CREATE INDEX IF NOT EXISTS idx_metrics_device_time ON metrics (device_id, timestamp);
