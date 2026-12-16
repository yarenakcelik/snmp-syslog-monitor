"""Bir cihazdan tüm metrikleri toplayıp metrics tablosunun sütunlarıyla
birebir eşleşen tek bir dict döndürür.

Online/offline kararı burada verilir: cihaz SNMP'ye cevap vermiyorsa
(timeout) offline sayılır, diğer tüm alanlar None kalır. Cevap veriyor ama
bir bilgiyi desteklemiyorsa online kalır, sadece o alan None olur (ör. çoğu
Cisco cihaz HOST-RESOURCES-MIB'deki CPU/RAM tablolarını sunmaz).
"""

from datetime import datetime, timezone

from snmp.snmp_client import OID_SYS_UPTIME, SnmpNoResponse, snmp_get, snmp_walk

# HOST-RESOURCES-MIB
OID_CPU = "1.3.6.1.2.1.25.3.3.1.2"  # hrProcessorLoad (%), her çekirdek bir satır
OID_STORAGE_TYPE = "1.3.6.1.2.1.25.2.3.1.2"  # hrStorageType: RAM mi, disk mi?
OID_STORAGE_SIZE = "1.3.6.1.2.1.25.2.3.1.5"  # hrStorageSize
OID_STORAGE_USED = "1.3.6.1.2.1.25.2.3.1.6"  # hrStorageUsed
STORAGE_RAM = "1.3.6.1.2.1.25.2.1.2"  # hrStorageRam (fiziksel bellek türü)

# IF-MIB
OID_IF_TYPE = "1.3.6.1.2.1.2.2.1.3"  # ifType
OID_IF_IN = "1.3.6.1.2.1.2.2.1.10"  # ifInOctets (açılıştan beri gelen bayt)
OID_IF_OUT = "1.3.6.1.2.1.2.2.1.16"  # ifOutOctets
IF_LOOPBACK = 24  # ifType: softwareLoopback


def _offline_metric(now):
    return {
        "timestamp": now,
        "status": "offline",
        "cpu": None,
        "ram": None,
        "uptime": None,
        "traffic_in": None,
        "traffic_out": None,
    }


def cpu_percent(loads):
    """Tüm çekirdeklerin ortalama yükü."""
    if not loads:
        return None
    return round(sum(int(v) for v in loads.values()) / len(loads))


def ram_percent(types, sizes, used):
    """Fiziksel belleğin doluluk yüzdesi.

    hrStorage tablosunda diskler de var (Windows'ta ilk satır genelde C:),
    o yüzden satırı sırasına göre değil türüne göre seçiyoruz.
    """
    for index, storage_type in types.items():
        if str(storage_type) == STORAGE_RAM and index in used and int(sizes.get(index, 0)) > 0:
            return round(int(used[index]) * 100 / int(sizes[index]))
    return None


def total_traffic(octets, if_types):
    """Loopback dışındaki tüm arayüzlerin toplam baytı."""
    values = [int(v) for index, v in octets.items()
              if int(if_types.get(index, 0)) != IF_LOOPBACK]
    return sum(values) if values else None


def collect(ip: str, community: str = "public") -> dict:
    """Bir cihazı sorgular. Cevap gelmezse offline metrik döner."""
    now = datetime.now(timezone.utc)
    try:
        uptime = snmp_get(ip, OID_SYS_UPTIME, community)
    except SnmpNoResponse:
        return _offline_metric(now)

    if_types = snmp_walk(ip, OID_IF_TYPE, community)

    return {
        "timestamp": now,
        "status": "online",
        "cpu": cpu_percent(snmp_walk(ip, OID_CPU, community)),
        "ram": ram_percent(
            snmp_walk(ip, OID_STORAGE_TYPE, community),
            snmp_walk(ip, OID_STORAGE_SIZE, community),
            snmp_walk(ip, OID_STORAGE_USED, community),
        ),
        "uptime": int(uptime) // 100 if uptime is not None else None,  # 1/100 sn -> sn
        "traffic_in": total_traffic(snmp_walk(ip, OID_IF_IN, community), if_types),
        "traffic_out": total_traffic(snmp_walk(ip, OID_IF_OUT, community), if_types),
    }
