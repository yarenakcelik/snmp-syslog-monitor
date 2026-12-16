"""Demo için SNMP cihaz simülatörü: gerçek cihaz olmadan SNMPv2c'ye cevap verir.

127.x.x.x adreslerinin hepsi bu bilgisayardır; her sahte cihaz bunlardan
birinde standart SNMP portunu (UDP 161) dinler. Poller onları ağdaki gerçek
cihazlar gibi sorgular, kodunda simülatöre özel hiçbir şey yoktur.

Önce sahte cihazları devices tablosuna ekle (bir kez):
    python -m snmp.simulator --kaydet
Simülatörü başlat (durdurmak için Ctrl+C; durunca cihazlar offline olur):
    python -m snmp.simulator
Bir cihazı kapalı göstermek için (ör. Sim-Switch):
    python -m snmp.simulator --kapali Sim-Switch
"""

import argparse
import random
import socket
import threading
import time

from pyasn1.codec.ber import decoder, encoder
from pyasn1.error import PyAsn1Error
from pysnmp.proto import api

from snmp.collector import (
    IF_LOOPBACK,
    OID_CPU,
    OID_IF_IN,
    OID_IF_OUT,
    OID_IF_TYPE,
    OID_STORAGE_SIZE,
    OID_STORAGE_TYPE,
    OID_STORAGE_USED,
    STORAGE_RAM,
)
from snmp.snmp_client import OID_SYS_DESCR, OID_SYS_UPTIME

PORT = 161
COMMUNITY = b"public"
STORAGE_DISK = "1.3.6.1.2.1.25.2.1.4"  # hrStorageFixedDisk
IF_ETHERNET = 6

v2c = api.PROTOCOL_MODULES[api.SNMP_VERSION_2C]

# ad, ip, tür, açıklama, çekirdek sayısı, arayüz sayısı.
# Çekirdek 0: cihaz CPU/RAM tablolarını sunmuyor (gerçek Cisco'lar gibi).
DEVICES = [
    ("Sim-Router", "127.0.0.11", "router", "Simule router", 1, 2),
    ("Sim-Switch", "127.0.0.12", "switch", "Simule switch (CPU/RAM tablosu yok)", 0, 4),
    ("Sim-Server", "127.0.0.13", "server", "Simule sunucu", 4, 1),
]


def _key(oid):
    """'1.3.6' -> (1, 3, 6). OID sırası metin değil sayı sırasıdır."""
    return tuple(int(part) for part in oid.split("."))


class SimDevice:
    def __init__(self, name, ip, type_, descr, cores, interfaces):
        self.name, self.ip, self.type, self.descr = name, ip, type_, descr
        self.cores, self.interfaces = cores, interfaces
        self.started = time.monotonic()
        self.rate = random.randint(20_000, 200_000)  # bayt/saniye

    def mib(self):
        """Cihazın o anki tüm değerleri: {oid: değer}."""
        seconds = time.monotonic() - self.started
        values = {
            OID_SYS_DESCR: v2c.OctetString(self.descr),
            OID_SYS_UPTIME: v2c.TimeTicks(int(seconds * 100)),
            # 1. arayüz loopback; collector bunu toplama katmamalı.
            f"{OID_IF_TYPE}.1": v2c.Integer32(IF_LOOPBACK),
            f"{OID_IF_IN}.1": v2c.Counter32(123_456),
            f"{OID_IF_OUT}.1": v2c.Counter32(123_456),
        }
        for i in range(2, self.interfaces + 2):
            values[f"{OID_IF_TYPE}.{i}"] = v2c.Integer32(IF_ETHERNET)
            # Counter32 gerçek cihazlarda da 2^32'de başa döner.
            values[f"{OID_IF_IN}.{i}"] = v2c.Counter32(int(seconds * self.rate) % 2**32)
            values[f"{OID_IF_OUT}.{i}"] = v2c.Counter32(int(seconds * self.rate * 0.6) % 2**32)
        if self.cores:
            for i in range(1, self.cores + 1):
                values[f"{OID_CPU}.{i}"] = v2c.Integer32(random.randint(10, 60))
            # 1. satır disk, 2. satır RAM (Windows'taki sıra gibi).
            for i, kind, used in ((1, STORAGE_DISK, 80_000), (2, STORAGE_RAM, random.randint(40_000, 60_000))):
                values[f"{OID_STORAGE_TYPE}.{i}"] = v2c.ObjectIdentifier(_key(kind))
                values[f"{OID_STORAGE_SIZE}.{i}"] = v2c.Integer32(100_000)
                values[f"{OID_STORAGE_USED}.{i}"] = v2c.Integer32(used)
        return {_key(oid): value for oid, value in values.items()}


def answer(device, data):
    """Bir SNMP isteğine cevap paketini üretir; cevaplanmayacaksa None."""
    request, _rest = decoder.decode(data, asn1Spec=v2c.Message())
    if v2c.apiMessage.get_community(request).asOctets() != COMMUNITY:
        return None  # yanlış community: gerçek cihazlar da sessiz kalır

    request_pdu = v2c.apiMessage.get_pdu(request)
    is_get = request_pdu.isSameTypeWith(v2c.GetRequestPDU())
    is_next = request_pdu.isSameTypeWith(v2c.GetNextRequestPDU())
    if not (is_get or is_next):
        return None

    mib = device.mib()
    result = []
    for oid, _value in v2c.apiPDU.get_varbinds(request_pdu):
        key = tuple(oid)
        if is_get:
            result.append((oid, mib.get(key, v2c.NoSuchObject())))
        else:  # GetNext: istenen OID'den sonraki ilk OID
            following = min((k for k in mib if k > key), default=None)
            if following is None:
                result.append((oid, v2c.EndOfMibView()))
            else:
                result.append((following, mib[following]))

    response = v2c.apiMessage.get_response(request)
    v2c.apiPDU.set_varbinds(v2c.apiMessage.get_pdu(response), result)
    return encoder.encode(response)


def serve(device, sock):
    while True:
        try:
            data, addr = sock.recvfrom(4096)
            reply = answer(device, data)
            if reply is not None:
                sock.sendto(reply, addr)
        except (ConnectionResetError, PyAsn1Error):
            continue  # soran taraf gitmiş ya da paket SNMP değil
        except OSError:
            return  # soket kapatıldı


def start(device, port=PORT):
    """Cihazı arka planda dinlemeye başlatır, soketini döndürür."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((device.ip, port))
    threading.Thread(target=serve, args=(device, sock), daemon=True).start()
    return sock


def register():
    """Sahte cihazları devices tablosuna ekler (zaten varsa dokunmaz)."""
    from common.db import get_connection

    with get_connection() as conn:
        for name, ip, type_, *_rest in DEVICES:
            conn.execute(
                "INSERT INTO devices (name, ip_address, type, location) "
                "VALUES (%s, %s, %s, 'Simulator') ON CONFLICT (ip_address) DO NOTHING",
                (name, ip, type_),
            )
    print("Simulator cihazlari devices tablosunda.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="SNMP cihaz simulatoru")
    ap.add_argument("--kaydet", action="store_true", help="cihazlari veritabanina ekle ve cik")
    ap.add_argument("--kapali", action="append", default=[], metavar="AD",
                    choices=[d[0] for d in DEVICES], help="bu cihazi baslatma (offline gorunsun)")
    args = ap.parse_args()

    if args.kaydet:
        register()
    else:
        for spec in DEVICES:
            if spec[0] in args.kapali:
                print(f"{spec[0]} ({spec[1]}) kapali")
                continue
            start(SimDevice(*spec))
            print(f"{spec[0]} ({spec[1]}) UDP {PORT} portunda cevap veriyor")
        print("Durdurmak icin Ctrl+C")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
