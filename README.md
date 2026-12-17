# SNMP + Syslog Ağ İzleme Uygulaması

Ağ Programlama dersi dönem projesi. Ağdaki cihazlardan **SNMP** ile sağlık
verisi (CPU, RAM, uptime, trafik, çevrimiçi/çevrimdışı) ve **Syslog** ile olay
logları toplayan, bunları PostgreSQL'e kaydeden, REST API ile sunan ve web
arayüzünde gösteren bir izleme sistemi.

| Modül | Sorumlu (GitHub) |
|---|---|
| Syslog (dinleyici, ayrıştırıcı, `/api/logs`, log ekranı) | `yarenakcelik` |
| SNMP (poller, simülatör, `/api/devices`, `/api/metrics`, cihaz ekranları) | `yagizberkesu` |
| Ortak (veritabanı şeması, ortak API kuralları, Dashboard) | ikimiz |

Ortak kararların tamamı [ORTAK.md](ORTAK.md) dosyasındadır.

## Mimari

```
 Cihaz ──UDP 5140 (syslog)──▶ syslog/listener.py ─▶ syslog_parser ─▶ log_writer ─┐
                                                                                 ▼
 Cihaz ◀──UDP 161 (SNMP)──── snmp/poller.py ─▶ collector ─▶ metrics_writer ─▶ PostgreSQL (netmon)
                                                                                 ▲
 Tarayıcı ◀──HTTP 8000──── main.py (FastAPI: /api/* + frontend/) ───────────────┘
```

Üç ayrı program çalışır (listener, poller, API); birbirleriyle yalnızca
veritabanı üzerinden haberleşirler. Biri durursa diğerleri çalışmaya devam eder.

- **Syslog:** RFC 3164, RFC 5424 ve Cisco IOS formatlarını ayrıştırır. Severity,
  `<PRI>` değerinden çıkarılır (`PRI = facility*8 + severity`). Cihaz, paketin
  kaynak IP'siyle tanınır; kayıtlı olmayan bir IP'den log gelirse cihaz
  `type='unknown'` ile otomatik eklenir.
- **SNMP:** cihazları 30 saniyede bir SNMPv2c ile sorgular; online/offline
  durumunu yalnızca SNMP tarafı belirler.
- **Güvenlik:** SQL sorguları parametrelidir (`%s`, SQL injection'a karşı);
  ekranlar dışarıdan gelen veriyi `textContent` ile basar ve hostname beyaz
  listeden geçer (XSS'e karşı); veritabanı şifresi `.env` dosyasında durur ve
  repoya girmez.

## Klasörler

| Klasör / dosya | İçerik |
|---|---|
| `main.py` | Ortak FastAPI uygulaması (API + arayüz sunumu) |
| `common/` | Veritabanı bağlantısı, `schema.sql`, `seed.sql`, ortak API yardımcıları |
| `syslog/` | Dinleyici, ayrıştırıcı, veritabanı yazıcı, `/api/logs`, test göndericisi, birim testleri |
| `snmp/` | SNMP istemcisi, poller, simülatör, `/api/devices` ve `/api/metrics`, birim testleri |
| `frontend/` | Dashboard (`index.html`), Cihazlar, Cihaz detayı, Loglar (HTML + vanilla JS) |
| `baslat.ps1` | Demo için her şeyi tek komutla başlatır |

## Kurulum (Windows + PowerShell)

Gerekenler: **Python 3.11+** ve **PostgreSQL 17** (veya 14+).

1. Sanal ortamı kur ve paketleri yükle (proje kökünde):
   ```powershell
   python -m venv venv
   ```
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
   ```powershell
   pip install -r syslog\requirements.txt
   ```
   ```powershell
   pip install -r snmp\requirements.txt
   ```

2. Veritabanını oluştur, tabloları ve başlangıç cihazlarını ekle:
   ```powershell
   psql -U postgres -c "CREATE DATABASE netmon;"
   ```
   ```powershell
   psql -U postgres -d netmon -f common\schema.sql
   ```
   ```powershell
   psql -U postgres -d netmon -f common\seed.sql
   ```

3. Bağlantı ayarları: `.env.example` dosyasını `.env` adıyla kopyala ve
   `DB_PASSWORD` satırına PostgreSQL şifreni yaz.
   ```powershell
   Copy-Item .env.example .env
   ```

4. SNMP simülatörünün sahte cihazlarını veritabanına ekle (bir kez):
   ```powershell
   python -m snmp.simulator --kaydet
   ```

## Çalıştırma

**Tek komutla (demo):** listener, API ve SNMP poller ayrı pencerelerde açılır,
tarayıcıda Dashboard açılır.
```powershell
powershell -ExecutionPolicy Bypass -File .\baslat.ps1 -Poller
```
SNMP cihazlarının çevrimiçi görünmesi için ayrı bir pencerede simülatörü de başlat:
```powershell
python -m snmp.simulator
```

**Elle (her biri ayrı terminalde, proje kökünden):**
```powershell
python -m syslog.listener
```
```powershell
python -m snmp.poller
```
```powershell
uvicorn main:app --reload
```

**Adresler:**
- Dashboard: http://127.0.0.1:8000/
- Loglar: http://127.0.0.1:8000/logs.html
- Cihazlar: http://127.0.0.1:8000/devices.html
- Otomatik API belgesi: http://127.0.0.1:8000/docs

## Deneme

Test logu gönder (gerçek cihaz yerine; RFC 3164, RFC 5424, Cisco ve tanınmayan format):
```powershell
python -m syslog.test_log_gonder
```
Birkaç saniye içinde loglar Dashboard'a ve log ekranına düşer.

Bir cihazı kapalı göstermek için simülatörü şöyle başlat:
```powershell
python -m snmp.simulator --kapali Sim-Switch
```

Birim testleri:
```powershell
python -m unittest syslog.test_parser snmp.test_snmp -v
```

## API

| Uç | Açıklama |
|---|---|
| `GET /api/devices` | Cihazlar + son SNMP ölçümü (status, cpu, ram, uptime) |
| `GET /api/metrics` | SNMP ölçümleri; `?device_id=&start=&end=&page=` |
| `GET /api/logs` | Syslog kayıtları, en yeni en üstte; `?device_id=&severity=&start=&end=&page=&page_size=` |
| `GET /api/logs/{id}` | Tek log; yoksa 404 |
| `GET /api/health` | API ayakta mı |

- Liste cevapları: `{items, total, page, page_size, pages}`
- Tarihler: UTC, ISO 8601 (`2026-12-18T12:00:00Z`)
- Hatalar: `{"error": ..., "detail": ...}` (404 bulunamadı, 422 geçersiz parametre, 500 sunucu hatası)
- Severity değerleri (RFC 5424): `emergency, alert, critical, error, warning, notice, info, debug`
