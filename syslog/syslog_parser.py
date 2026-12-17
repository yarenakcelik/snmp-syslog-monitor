"""Syslog ayristirici (yol haritasi 2. adim).

Ne yapar: Ham syslog satirini ("<187>23: R1: ... %LINK-3-UPDOWN: ...") anlamli
alanlara boler ve bir sozluk dondurur: timestamp, severity, facility,
hostname, source_ip, message, format.

Tanidigi formatlar: RFC 5424 (yeni standart), Cisco IOS, RFC 3164 (BSD/Linux).
Taninmayan satir kaybolmaz; tamami mesaj olarak saklanir.

Onemli kararlar:
- Severity, satirin basindaki <PRI> sayisindan gelir: PRI = facility*8 + severity.
- Zaman: sadece RFC 5424'te saat dilimli gercek tarih varsa cihazin saati;
  diger formatlarda yil/saat dilimi yok, logun sunucuya ulastigi an (UTC).
- Saf fonksiyon: soket/veritabani yok, metin girer sozluk cikar -> agsiz test edilir.
- Asla hata firlatmaz: bozuk paket dinleyiciyi durdurmamali.
- Hostname beyaz listeden gecer (XSS'e karsi), gecersizse None olur.
"""

import re
from datetime import datetime, timezone

# Severity kodu (0-7) -> isim. Liste RFC 5424'te sabittir.
# Veritabanına ve API filtresine (?severity=warning) bu isimler gidecek.
SEVERITY_NAMES = {
    0: "emergency",
    1: "alert",
    2: "critical",
    3: "error",
    4: "warning",
    5: "notice",
    6: "info",
    7: "debug",
}

# PRI olmayan satırda RFC 3164'ün önerdiği varsayılan: <13> = user.notice
DEFAULT_PRI = 13

# Satırın başındaki <PRI> kısmı: "<" + 1-3 rakam + ">"
PRI_RE = re.compile(r"^<(\d{1,3})>")

# RFC 5424: <PRI>1 ZAMAN HOST UYGULAMA PROCID MSGID [YAPISAL-VERI] MESAJ
# Yoksayılan alanlar "-" ile gelir.
RFC5424_RE = re.compile(
    r"^1\s+(?P<ts>\S+)\s+(?P<host>\S+)\s+\S+\s+\S+\s+\S+\s+"
    r"(?:-|(?:\[.*?\])+)\s?(?P<msg>.*)$",
    re.DOTALL,
)

# Cisco IOS: [SIRA:] [HOST:] [*ZAMAN:] %TESIS-SEVERITY-KOD: metin
# Ornek: 23: R1: *Mar  1 00:05:12.345: %LINK-3-UPDOWN: Interface Fa0/0 ...
# Kosullu kisimlar ayara gore (service sequence-numbers, logging origin-id,
# service timestamps) gelir ya da gelmez; o yuzden hepsi opsiyonel.
CISCO_RE = re.compile(
    r"^(?:\d+:\s*)?"                                   # sira numarasi
    r"(?:(?P<host>[A-Za-z][\w.\-]*):\s+)?"             # hostname
    r"(?:[*.]?[A-Z][a-z]{2}\s+\d{1,2}[^%]*?:\s+)?"     # cihaz saati
    r"(?P<msg>%\w[\w\-]*-\d-\w+:.*)$",                 # %LINK-3-UPDOWN: ...
    re.DOTALL,
)

# RFC 3164 (BSD): Mmm dd hh:mm:ss HOST MESAJ
RFC3164_RE = re.compile(
    r"^[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\s+(?P<host>\S+)\s+(?P<msg>.*)$",
    re.DOTALL,
)

# Gecerli hostname: sadece harf, rakam, nokta, alt cizgi, tire; en fazla 255 karakter.
# Beyaz liste: listede olmayan her karakter (<, >, ", ', bosluk...) reddedilir.
# Hostname disaridan, dogrulanmamis bir UDP paketinden geliyor ve devices.name'e
# yaziliyor; "<img onerror=...>" gibi bir ad ekranda XSS'e yol acabilir.
HOSTNAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,255}$")


def parse(raw, source_ip, received_at=None):
    """Ham syslog satirini sozluge cevirir. Hicbir girdide hata firlatmaz.

    raw         : soketten gelen metin
    source_ip   : UDP paketinin kaynak IP'si (cihazi bununla taniyoruz)
    received_at : sunucuya ulasma ani (UTC); verilmezse simdiki an
    """
    if received_at is None:
        received_at = datetime.now(timezone.utc)

    # Sondaki satir sonu / NUL karakterlerini at (bazi cihazlar ekler)
    text = raw.strip().rstrip("\x00")

    # 1) <PRI> -> facility + severity
    pri = DEFAULT_PRI
    m = PRI_RE.match(text)
    if m and int(m.group(1)) <= 191:   # 23 facility * 8 + 7 = 191 en buyuk deger
        pri = int(m.group(1))
        text = text[m.end():]
    # divmod(189, 8) = (23, 5): facility 23 (local7), severity 5 (notice)
    facility, severity_code = divmod(pri, 8)

    # 2) Formati tani; hostname ve asil mesaji ayir
    timestamp = received_at
    hostname = None
    fmt = "unknown"
    message = text

    m = RFC5424_RE.match(text)
    if m:
        fmt = "rfc5424"
        hostname = _nil(m.group("host"))
        message = m.group("msg").lstrip("﻿")   # UTF-8 BOM gelebilir
        device_ts = _parse_iso(m.group("ts"))
        if device_ts is not None:
            timestamp = device_ts
    else:
        m = CISCO_RE.match(text) or RFC3164_RE.match(text)
        if m:
            fmt = "cisco" if m.re is CISCO_RE else "rfc3164"
            hostname = m.group("host")
            message = m.group("msg")
        # Bu iki formatta yil ve saat dilimi yok -> sunucuya ulasma anini kullan

    # Cikti sozlugu: log_writer bunu veritabanina, listener ekrana yazar.
    return {
        "timestamp": timestamp,
        "severity": SEVERITY_NAMES[severity_code],
        "severity_code": severity_code,
        "facility": facility,
        "hostname": _clean_hostname(hostname),
        "source_ip": source_ip,
        "message": message.strip(),
        "format": fmt,
    }


def _clean_hostname(value):
    """Gecerli hostname'i oldugu gibi, gecersizini None dondurur.

    Gecersiz karakterleri silip "temizlemiyoruz": "R1<script>" -> "R1script"
    yaniltici bir cihaz adi olurdu. Hostname atilinca bir sey kaybolmaz;
    cihaz zaten kaynak IP'den taniniyor, log mesaji da oldugu gibi kaliyor.
    """
    if value is not None and HOSTNAME_RE.match(value):
        return value
    return None


def _nil(value):
    """RFC 5424'te '-' 'deger yok' demektir."""
    return None if value == "-" else value


def _parse_iso(value):
    """ISO 8601 zamani UTC datetime'a cevirir; olmazsa None."""
    if value == "-":
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    if dt.tzinfo is None:          # saat dilimi yoksa guvenilmez sayiyoruz
        return None
    return dt.astimezone(timezone.utc)
