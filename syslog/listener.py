import socket
from datetime import datetime, timezone

import psycopg

from common.db import get_connection
from syslog.log_writer import save_log
from syslog.syslog_parser import parse

# Dinleyicinin bekleyeceği adres ve port.
# "0.0.0.0" = bu bilgisayardaki tüm ağ arayüzlerini dinle.
# 5140 = standart syslog portu 514 yerine, Windows'ta yönetici izni
#        gerektirmeyen yüksek bir port seçtik.
HOST = "0.0.0.0"
PORT = 5140

# Veritabanı bağlantısını bir kez açıp her logda tekrar kullanıyoruz;
# her paket için yeni bağlantı açmak yavaş olurdu.
conn = get_connection()

# UDP soketi oluştur. Syslog UDP ile çalışır: cihaz paketi yollar,
# karşı tarafın açık olup olmadığını umursamaz ("ateşle ve unut").
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((HOST, PORT))

print(f"Syslog dinleyici {PORT} portunda bekliyor... (durdurmak icin Ctrl+C)")

# Sonsuz döngü: her gelen paketi yakala, ayrıştır, kaydet, ekrana yaz.
while True:
    data, addr = sock.recvfrom(4096)          # en fazla 4096 bayt al
    received_at = datetime.now(timezone.utc)  # ulaşma anı, paket gelir gelmez
    mesaj = data.decode("utf-8", errors="replace")  # baytları metne çevir

    log = parse(mesaj, source_ip=addr[0], received_at=received_at)

    zaman = log["timestamp"].strftime("%Y-%m-%dT%H:%M:%SZ")  # UTC + ISO 8601
    print(f"{zaman} [{log['source_ip']}] {log['severity']:<9} "
          f"host={log['hostname']} fmt={log['format']} | {log['message']}")

    # Veritabanı hatası dinleyiciyi durdurmamalı: hatayı yaz, devam et.
    try:
        log_id = save_log(conn, log)
        print(f"    -> logs tablosuna yazildi (id={log_id})")
    except psycopg.Error as e:
        print(f"    !! veritabanina yazilamadi: {e}")
        if conn.closed:                       # bağlantı koptuysa yeniden aç
            try:
                conn = get_connection()
            except psycopg.Error:
                pass                          # bir sonraki pakette tekrar denenir
