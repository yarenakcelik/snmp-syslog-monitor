"""Aşama 1: tek bir cihaza SNMP ile bağlanıp OID okuma.

Henüz veritabanına yazmıyor, sadece bağlantının çalıştığını doğruluyor.
Test etmek için localhost'ta bir SNMP ajanı/simülatörü çalışıyor olmalı
(örn. snmpsim, ya da Windows "SNMP Service" özelliği açık + community "public").
"""

from pysnmp.hlapi import (
    CommunityData,
    ContextData,
    ObjectIdentity,
    ObjectType,
    SnmpEngine,
    UdpTransportTarget,
    getCmd,
)

# Standart OID'ler (MIB-2 / ucd-snmp-mib), tüm cihazlarda aynı:
OID_SYS_DESCR = "1.3.6.1.2.1.1.1.0"  # cihaz tanımı (online/offline testi için yeterli)
OID_SYS_UPTIME = "1.3.6.1.2.1.1.3.0"  # saniye cinsinden uptime (sysUpTime, 1/100s)


def snmp_get(ip: str, oid: str, community: str = "public", port: int = 161, timeout: int = 2):
    """Tek bir OID'i okur. Cihaz cevap vermezse (timeout) None döner -> offline demektir."""
    iterator = getCmd(
        SnmpEngine(),
        CommunityData(community, mpModel=1),  # mpModel=1 -> SNMPv2c
        UdpTransportTarget((ip, port), timeout=timeout, retries=1),
        ContextData(),
        ObjectType(ObjectIdentity(oid)),
    )
    error_indication, error_status, _error_index, var_binds = next(iterator)

    if error_indication:
        # Ağ seviyesinde hata (cevap yok, timeout) -> cihaz offline
        return None
    if error_status:
        # Cihaz cevap verdi ama OID'i tanımıyor -> cihaz online, OID hatalı
        raise ValueError(f"SNMP hatası: {error_status.prettyPrint()}")

    return var_binds[0][1]


if __name__ == "__main__":
    test_ip = "127.0.0.1"
    sonuc = snmp_get(test_ip, OID_SYS_DESCR)
    if sonuc is None:
        print(f"{test_ip} cevap vermedi (offline ya da SNMP ajanı kapalı)")
    else:
        print(f"{test_ip} online, sysDescr: {sonuc}")
