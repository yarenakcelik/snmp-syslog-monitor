"""Ham SNMP çağrıları: tek OID okuma (get) ve tablo satırı okuma (walk).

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
    nextCmd,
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


def snmp_walk_first(ip: str, base_oid: str, community: str = "public", port: int = 161, timeout: int = 2):
    """base_oid altındaki tablonun ilk satırını okur.

    CPU/RAM/trafik gibi değerler MIB-2'de tek değer değil, tablo (örn. ilk
    çekirdek, ilk disk, ilk ağ arayüzü). Şimdilik ilk satırla yetiniyoruz;
    birden fazla çekirdek/arayüzü ayırt etmek ileride gerekirse genişletilir.
    """
    iterator = nextCmd(
        SnmpEngine(),
        CommunityData(community, mpModel=1),
        UdpTransportTarget((ip, port), timeout=timeout, retries=1),
        ContextData(),
        ObjectType(ObjectIdentity(base_oid)),
        lexicographicMode=False,  # base_oid'in alt ağacından çıkınca dur
    )
    error_indication, error_status, _error_index, var_binds = next(iterator)

    if error_indication or error_status or not var_binds:
        return None

    _oid, value = var_binds[0]
    return value


if __name__ == "__main__":
    test_ip = "127.0.0.1"
    sonuc = snmp_get(test_ip, OID_SYS_DESCR)
    if sonuc is None:
        print(f"{test_ip} cevap vermedi (offline ya da SNMP ajanı kapalı)")
    else:
        print(f"{test_ip} online, sysDescr: {sonuc}")
