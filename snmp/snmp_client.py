"""Ham SNMP çağrıları: tek OID okuma (get) ve tablo sütunu okuma (walk).

Test etmek için bir SNMP ajanı çalışıyor olmalı. Kurulumsuz yol, projedeki
simülatör: python -m snmp.simulator
"""

import asyncio

from pysnmp.hlapi.v3arch.asyncio import (
    CommunityData,
    ContextData,
    ObjectIdentity,
    ObjectType,
    SnmpEngine,
    UdpTransportTarget,
    get_cmd,
    walk_cmd,
)
from pysnmp.proto.rfc1905 import EndOfMibView, NoSuchInstance, NoSuchObject

# Standart OID'ler (MIB-2), tüm cihazlarda aynı:
OID_SYS_DESCR = "1.3.6.1.2.1.1.1.0"  # cihaz tanımı
OID_SYS_UPTIME = "1.3.6.1.2.1.1.3.0"  # sysUpTime, saniyenin 1/100'ü cinsinden

# Bozuk bir ajan sonsuz tablo döndürürse walk burada durur.
MAX_ROWS = 1000


class SnmpNoResponse(Exception):
    """Cihaz cevap vermedi (timeout) -> offline demektir."""


# pysnmp 7 sadece asyncio destekliyor. Poller sıralı çalıştığı için async
# kısmı burada saklıyoruz: snmp_get / snmp_walk dışarıdan normal fonksiyon.


async def _target(ip, port, timeout):
    return await UdpTransportTarget.create((ip, port), timeout=timeout, retries=1)


async def _get(ip, oid, community, port, timeout):
    engine = SnmpEngine()
    try:
        error_indication, error_status, _index, var_binds = await get_cmd(
            engine,
            CommunityData(community, mpModel=1),  # mpModel=1 -> SNMPv2c
            await _target(ip, port, timeout),
            ContextData(),
            ObjectType(ObjectIdentity(oid)),
            lookupMib=False,
        )
    finally:
        engine.close_dispatcher()  # UDP soketini kapat

    if error_indication:
        raise SnmpNoResponse(f"{ip}: {error_indication}")
    if error_status:
        return None
    value = var_binds[0][1]
    # SNMPv2c'de "bu OID bende yok" cevabı hata değil, özel bir değer olarak gelir.
    if isinstance(value, (NoSuchObject, NoSuchInstance, EndOfMibView)):
        return None
    return value


async def _walk(ip, base_oid, community, port, timeout):
    rows = {}
    engine = SnmpEngine()
    try:
        async for error_indication, error_status, _index, var_binds in walk_cmd(
            engine,
            CommunityData(community, mpModel=1),
            await _target(ip, port, timeout),
            ContextData(),
            ObjectType(ObjectIdentity(base_oid)),
            lexicographicMode=False,  # base_oid'in alt ağacından çıkınca dur
            lookupMib=False,
            maxRows=MAX_ROWS,
        ):
            if error_indication or error_status:
                break
            oid, value = var_binds[0]
            rows[str(oid)[len(base_oid) + 1:]] = value
    finally:
        engine.close_dispatcher()
    return rows


def snmp_get(ip: str, oid: str, community: str = "public", port: int = 161, timeout: int = 2):
    """Tek bir OID'i okur.

    Cihaz cevap vermezse SnmpNoResponse fırlatır (offline). Cevap verir ama
    OID'i tanımazsa None döner (cihaz online, sadece bu bilgi yok).
    """
    return asyncio.run(_get(ip, oid, community, port, timeout))


def snmp_walk(ip: str, base_oid: str, community: str = "public", port: int = 161, timeout: int = 2) -> dict:
    """Bir tablo sütununun tüm satırlarını {satır indeksi: değer} olarak okur.

    CPU/RAM/trafik MIB'lerde tek değer değil tablodur (çekirdekler, bellek
    alanları, arayüzler). Cihaz tabloyu desteklemiyorsa boş dict döner.
    """
    return asyncio.run(_walk(ip, base_oid, community, port, timeout))


if __name__ == "__main__":
    import sys

    test_ip = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    try:
        print(f"{test_ip} online, sysDescr: {snmp_get(test_ip, OID_SYS_DESCR)}")
    except SnmpNoResponse:
        print(f"{test_ip} cevap vermedi (offline ya da SNMP ajanı kapalı)")
