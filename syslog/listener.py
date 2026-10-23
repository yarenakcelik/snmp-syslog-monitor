import socket
from datetime import datetime, timezone

from syslog_parser import parse

# Dinleyicinin bekleyeceği adres ve port.
# "0.0.0.0" = bu bilgisayardaki tüm ağ arayüzlerini dinle.
# 5140 = standart syslog portu 514 yerine, Windows'ta yönetici izni
#        gerektirmeyen yüksek bir port seçtik.
HOST = "0.0.0.0"
PORT = 5140

# UDP soketi oluştur. Syslog UDP ile çalışır: cihaz paketi yollar,
# karşı tarafın açık olup olmadığını umursamaz ("ateşle ve unut").
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((HOST, PORT))

print(f"Syslog dinleyici {PORT} portunda bekliyor... (durdurmak icin Ctrl+C)")

# Sonsuz döngü: her gelen paketi yakala, ayrıştır, ekrana yaz.
while True:
    data, addr = sock.recvfrom(4096)          # en fazla 4096 bayt al
    received_at = datetime.now(timezone.utc)  # ulaşma anı, paket gelir gelmez
    mesaj = data.decode("utf-8", errors="replace")  # baytları metne çevir

    log = parse(mesaj, source_ip=addr[0], received_at=received_at)

    zaman = log["timestamp"].strftime("%Y-%m-%dT%H:%M:%SZ")  # UTC + ISO 8601
    print(f"{zaman} [{log['source_ip']}] {log['severity']:<9} "
          f"host={log['hostname']} fmt={log['format']} | {log['message']}")
