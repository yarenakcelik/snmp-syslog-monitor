"""Bir cihazdan tüm metrikleri toplayıp metrics tablosunun sütunlarıyla
birebir eşleşen tek bir dict döndürür.

Online/offline kararı burada verilir: sysUpTime okunamıyorsa (timeout)
cihaz offline sayılır, diğer tüm alanlar None kalır.
"""

from datetime import datetime, timezone

from snmp.snmp_client import OID_SYS_UPTIME, snmp_get, snmp_walk_first

# HOST-RESOURCES-MIB / IF-MIB OID'leri (tablo OID'leri -> ilk satır okunuyor).
OID_CPU = "1.3.6.1.2.1.25.3.3.1.2"  # hrProcessorLoad (%), ilk çekirdek
OID_RAM_USED = "1.3.6.1.2.1.25.2.3.1.6"  # hrStorageUsed, ilk bellek alanı
OID_RAM_SIZE = "1.3.6.1.2.1.25.2.3.1.5"  # hrStorageSize, aynı alan
OID_IF_IN = "1.3.6.1.2.1.2.2.1.10"  # ifInOctets, ilk arayüz
OID_IF_OUT = "1.3.6.1.2.1.2.2.1.16"  # ifOutOctets, aynı arayüz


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


def collect(ip: str, community: str = "public") -> dict:
    """Bir cihazı sorgular. Cevap gelmezse offline metrik döner."""
    now = datetime.now(timezone.utc)
    uptime = snmp_get(ip, OID_SYS_UPTIME, community)

    if uptime is None:
        return _offline_metric(now)

    cpu = snmp_walk_first(ip, OID_CPU, community)
    ram_used = snmp_walk_first(ip, OID_RAM_USED, community)
    ram_size = snmp_walk_first(ip, OID_RAM_SIZE, community)
    traffic_in = snmp_walk_first(ip, OID_IF_IN, community)
    traffic_out = snmp_walk_first(ip, OID_IF_OUT, community)

    ram_percent = None
    if ram_used is not None and ram_size:
        ram_percent = int(int(ram_used) * 100 / int(ram_size))

    return {
        "timestamp": now,
        "status": "online",
        "cpu": int(cpu) if cpu is not None else None,
        "ram": ram_percent,
        "uptime": int(uptime) // 100,  # sysUpTime 1/100 saniye -> saniye
        "traffic_in": int(traffic_in) if traffic_in is not None else None,
        "traffic_out": int(traffic_out) if traffic_out is not None else None,
    }
