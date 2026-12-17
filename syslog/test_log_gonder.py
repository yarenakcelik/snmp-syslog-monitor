"""Test log gondericisi: gercek cihaz yerine gecer.

Ne yapar: Dinleyiciye (UDP 5140) dort ornek syslog mesaji yollar:
RFC 3164, RFC 5424, Cisco IOS ve taninmayan bir format. Demo ve gelistirme
sirasinda gercek router olmadan sistemi uctan uca denemek icin kullanilir.

Calistirma (proje kokunden): python -m syslog.test_log_gonder [hedef_ip]
"""

import socket
import sys

# Dinleyicinin çalıştığı adres. 127.0.0.1 = "kendi bilgisayarım".
# İstersen başka bir hedef IP ver: python -m syslog.test_log_gonder 192.168.1.35
# (Kendi ağ IP'ne yollarsan paketin kaynak IP'si de o olur -> bilinmeyen cihaz testi.)
HEDEF = (sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1", 5140)

# Gerçek cihazların yolladığı üç formattan örnekler (ASCII).
# <PRI> = facility * 8 + severity; parser bunu çözüp severity'yi çıkarır.
ORNEKLER = [
    # RFC 3164 (Linux sunucu): <34> = auth(4)*8 + critical(2)
    "<34>Oct 23 18:04:21 server-01 sshd[811]: Failed password for root from 10.0.0.9",
    # RFC 5424 (yeni standart): <165> = local4(20)*8 + notice(5)
    "<165>1 2026-10-23T18:04:21Z Router-01 monitor - - - Disk usage 91%",
    # Cisco IOS: <187> = local7(23)*8 + error(3)
    "<187>23: R1: *Mar  1 00:05:12.345: %LINK-3-UPDOWN: Interface FastEthernet0/0, changed state to down",
    # Tanınmayan format: yine de kaybolmamalı
    "<14>Router-01 Interface eth0 down",
]


# Bu blok sadece dosya doğrudan çalıştırılınca çalışır; başka bir dosya
# (ör. test aracı) bunu import ederse paket yollanmaz.
if __name__ == "__main__":
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for mesaj in ORNEKLER:
        sock.sendto(mesaj.encode("utf-8"), HEDEF)
        print("Test log gonderildi:", mesaj)
