# ORTAK — Ağ İzleme Projesi (SNMP + Syslog)

Bu dosya ikimizin ortak başvuru noktası. Projeye bu kararlara göre başlıyoruz.
Bir şey değişirse veya diğerine haber vermek gerekirse, en alttaki
"Haberleşme / Notlar" bölümüne tarih atarak yazıyoruz.

Doğrudan `main`'e yazmıyoruz; bu dosyadaki bir kararı değiştireceksek PR açıp
diğerine haber veriyoruz.

---

## 0. Grup bilgileri (rapor kapağı için)

| Ad Soyad | Numara | Modül | GitHub |
|---|---|---|---|
| ??? | ??? | Syslog | ??? |
| ??? | ??? | SNMP | ??? |

---

## 1. Teknoloji yığını

- Arka uç: **Python + FastAPI**
- Veritabanı: **PostgreSQL**
- Ön yüz: **Düz HTML + vanilla JavaScript** (hazır/hafif tek CSS dosyası). React yok.
  Arayüz sade tutulacak — ders ağ programlama, görünüme puan yok.
- Her modül kendi **venv**'inde çalışır, bağımlılıklar `requirements.txt`'te tutulur.

---

## 2. Veritabanı şeması

Ortak `devices` tablosu iki modülün de bağlandığı tek nokta.
SNMP ölçümleri ve Syslog logları ayrı tablolarda, ikisi de `device_id` ile
`devices`'a bağlanır.

### devices (ortak)
| Alan | Tip | Not |
|---|---|---|
| id | serial PK | |
| name | text | cihaz adı (ör. Router-01) |
| ip_address | text | cihazın IP'si |
| type | text | router / switch / server |
| location | text | opsiyonel |

### metrics (SNMP tarafı)
| Alan | Tip | Not |
|---|---|---|
| id | serial PK | |
| device_id | FK → devices.id | |
| timestamp | timestamptz | ölçüm anı (UTC) |
| status | text | online / offline |
| cpu | int | yüzde |
| ram | int | yüzde |
| uptime | bigint | saniye |
| traffic_in | bigint | |
| traffic_out | bigint | |

### logs (Syslog tarafı)
| Alan | Tip | Not |
|---|---|---|
| id | serial PK | |
| device_id | FK → devices.id | logu yollayan cihaz |
| timestamp | timestamptz | olay anı (UTC) |
| severity | text | critical / warning / info ... |
| message | text | ham mesaj içeriği |

### Kural: cihaz durumu
Cihazın **online/offline durumunu yalnızca SNMP tarafı belirler.**
Syslog tarafı bu alana karışmaz. Böylece aynı cihaz için iki modül çelişmez.

### Cihazlar nereden gelecek
Başta elle birkaç cihaz eklenir (seed verisi). İstenirse sonradan arayüzden ekleme.

---

## 3. API kuralları

- Adresler: `/api/devices`, `/api/metrics`, `/api/logs` — hep çoğul, hep `/api/` önekli.
- Filtre parametreleri ortak isimlerle:
  `?device_id=...&severity=...&start=...&end=...&page=...`
- Liste dönen uçlar **sayfalı** döner (sayfa içeriği + toplam kayıt sayısı).
  Binlerce log tek seferde gelmez.
- Hata formatı ikisinde de aynı: `{ "error": "...", "detail": "..." }`
- Tarih/saat her yerde **UTC + ISO 8601**: `2026-10-17T18:04:21Z`

---

## 4. Arayüz iskeleti

- Tek uygulama, ortak menü, üç sayfa:
  **Dashboard** (ortak) · **Cihazlar (SNMP)** · **Loglar (Syslog)**
- İskelet (menü + boş üç sayfa + ortak stil) ilk gün birlikte kurulur, `main`'e konur.
- Sonra herkes kendi sayfasının içini kendi dalında doldurur.

---

## 5. Test ortamı

- **Geliştirme:** kendi bilgisayarımızdan üretilen test verisi
  (Syslog için log üreten betik, SNMP için simülatör). Hızlı, kurulumsuz.
- **Doğrulama + demo:** sanal Cisco ortamı — **GNS3 / CML** (Packet Tracer değil,
  çünkü gerçek syslog/SNMP yollaması lazım).
- Sanal Cisco'yu çalıştıracak bilgisayar: **Kapsam dışı** (2026-12-15 kararı:
  zaman yetmediği için GNS3/gerçek Cisco iptal, demo simülatör/test verisiyle).

---

## 6. GitHub çalışma düzeni

- Kimse doğrudan `main`'e yazmaz.
- Dallar: `syslog` (Kişi 2), `snmp` (Kişi 1). Ortak işler için `main`'e PR.
- Klasör yapısı:
  - `common/` — DB bağlantısı, modeller, ortak yardımcılar
  - `snmp/` — SNMP modülü
  - `syslog/` — Syslog modülü
  - `frontend/` — ortak arayüz
- Düzenli push (hoca katkıyı kişisel ölçüyor; commit geçmişi kanıttır).

---

## 7. Kaba zaman planı (10 hafta, son teslim 18 Aralık)

| Hafta | İş |
|---|---|
| 1 | Ortak temel: şema, API kuralları, arayüz iskeleti, test ortamı |
| 2–3 | Veri toplama: Syslog dinleyici + ayrıştırıcı / SNMP sorgulama |
| 4–5 | Veritabanına yazma + REST API uçları (paralel) |
| 6–7 | Ekranlar: log ekranı + filtreler / cihaz ekranı |
| 8 | Entegrasyon + ortak Dashboard |
| 9 | Genel test + sanal Cisco ile gerçek veri doğrulaması |
| 10 | Rapor + UML sequence diagram + sunum |

---

## 8. Sonraya bırakılanlar ("zaman kalırsa")

Temel proje bitince, zaman kalırsa eklenecekler (demoda fark yaratır):
- Alarm (cihaz offline / kritik log gelince uyarı)
- Basit kural tabanlı anomali tespiti (ör. kısa sürede çok başarısız giriş)
- Log bütünlüğü (kayıtları hash ile zincirleme)

---

## 9. Haberleşme / Notlar

Birbirimize bir şey haber vereceksek buraya **tarih atarak** yazıyoruz.
En yeni not en üste.

- 2026-12-18 — (Syslog) Teslim toparlaması: syslog/ ve ortak dosyalara (common/, main.py)
  sadece açıklayıcı yorum eklendi, mantık değişmedi (AST karşılaştırmasıyla doğrulandı).
  `snmp/` dosyalarına dokunulmadı. Not: poller/simülatör için venv'de
  `pip install -r snmp\requirements.txt` gerekiyor (pysnmp); bende eksikti, kuruldu.

- 2026-12-16 — (Ortak) Dashboard hazır, `syslog` dalında:
  - **`frontend/index.html`** — `/` artık 404 değil, Dashboard açıyor. Yeni API ucu
    eklenmedi; kartlar `/api/devices` ve `/api/logs` cevaplarındaki `total`'dan.
    Çevrimiçi/çevrimdışı sayısı senin `status` alanından; `null` olanlar
    "Durumu bilinmiyor" kartında.
  - **`style.css`'e ekleme:** syslog severity renkleri (`.badge.critical` vb.) buraya
    taşındı, mevcut kurallara dokunulmadı.
  - **Menü:** dört sayfada da aynı; "Dashboard" artık `index.html`
    (`devices.html` ve `device.html`'de yine sadece bu satır değişti).

- 2026-12-16 — (Syslog) Log ekranı hazır, `syslog` dalında. Seni ilgilendirenler:
  - **PR #4 main'e girdi** (69e89fa). Web arayüzünden değil komut satırından
    merge edildi (`--no-ff`, merge commit var, `snmp` dalı silinmedi). Sonuç aynı,
    ama "main'e doğrudan yazmama" kuralı gereği haberin olsun.
  - **`devices.html` ve `device.html`'de tek satır değişti:** menüdeki
    "Loglar (Syslog)" artık `href="#"` değil `logs.html`. Üç sayfada menü aynı.
  - **`frontend/logs.html`:** filtreler (cihaz, severity, başlangıç/bitiş UTC),
    Önceki/Sonraki sayfalama, 5 sn'de bir yenileme. Severity renkleri sayfa içi
    `<style>`'da; `style.css`'e dokunmadım.
  - **Parser:** hostname artık sadece `[A-Za-z0-9._-]` (en fazla 255). Uymayan
    hostname atılır, otomatik eklenen cihaz IP'siyle adlanır. XSS'in syslog yarısı.
  - **`baslat.ps1` (kökte):** listener + API ayrı pencerelerde açılır, log ekranı
    tarayıcıda açılır. `-Poller` ile SNMP poller da açılır:
    `powershell -ExecutionPolicy Bypass -File .\baslat.ps1 -Poller`
  - Sanal Cisco satırı (§5) "kapsam dışı" yapıldı. **Grup bilgileri (§0) hâlâ ???**.

- 2026-10-26 — (Syslog) Veritabanı + REST API hazır, `syslog` dalı PR ile `main`'e
  geliyor. Seni ilgilendirenler:
  - **Entegrasyon (birlikte karar):** `snmp` dalında `snmp/api.py` kendi `FastAPI()`
    uygulamasını ve kendi `/api/devices`'ını kuruyor; burada da `main.py` +
    `common/devices_api.py` var. İkisi `main`'e girince iki uygulama / iki `/api/devices`
    olur. Öneri: tek uygulama `main.py`; `snmp/api.py` → `APIRouter`; `/api/devices`
    için senin versiyonun kalsın (son `status`/`cpu`/`ram` ile, durum zaten SNMP'nin
    işi) ve `common/devices_api.py` silinsin; frontend'i `main.py` sunsun. Ayrıca
    geçersiz parametre kodu (422 mi 400 mü), `error` değeri ve liste zarfı
    (`page_size`, `pages`) için tek kural seçelim.
  - **Ortak dosyalar:** `common/schema.sql` (3 tablo, §2'deki şema), `common/seed.sql`,
    `common/db.py` (bağlantı `.env`'den; örnek: `.env.example`), `common/api_utils.py`,
    `common/devices_api.py`, kökte `main.py`. Veritabanı adı: `netmon`.
  - **Şemaya ek:** `devices.ip_address` UNIQUE. Syslog, kayıtlı olmayan bir IP'den log
    gelirse cihazı `type='unknown'` ile otomatik ekliyor (log kaybolmasın diye).
    SNMP tarafı bu cihazları sorgulamak istemezse `type='unknown'` olanları atlayabilir.
  - **Çalıştırma:** listener ve API **iki ayrı program**, sadece DB üzerinden haberleşir.
    API: `uvicorn main:app --reload` (belge: http://127.0.0.1:8000/docs).
    Syslog dinleyici: `python -m syslog.listener`. SNMP poller da ayrı program olabilir.
  - **Yeni uç eklemek:** kendi dosyanda `APIRouter` tanımla (ör. `snmp/api.py`,
    prefix `/api/metrics`), `main.py`'ye tek satır ekle: `app.include_router(...)`.
  - **Liste zarfı (§3):** `{ "items": [...], "total", "page", "page_size", "pages" }`.
    `common/api_utils.fetch_page()` bunu hazır yapıyor. `page` ≥ 1, ek olarak
    `page_size` (1–200) parametresi var.
  - **Tarih:** `common/api_utils.iso_utc()` → `2026-10-17T18:04:21Z`. Filtrede
    `start <= t < end`; saat dilimi yazılmamış tarih UTC sayılır.
  - **Hatalar (§3):** tüm hatalar `{ "error": "Not Found", "detail": "..." }` formatında
    (404 / 422 / 500). 500'de iç ayrıntı istemciye gösterilmez.
- 2026-10-26 — (SNMP) 26 Ekim notundaki öneriyi aynen uyguladım, `snmp` dalına
  `main`'i merge ettim:
  - `snmp/api.py` artık `FastAPI()` değil, iki `APIRouter`: `devices_router`
    (`/api/devices`) ve `metrics_router` (`/api/metrics`). `common/api_utils.
    fetch_page`/`iso_utc` kullanıyor, kendi pagination/hata kodumu attım.
  - `/api/devices` için önerdiğin gibi benim versiyonum kaldı (en son
    metrics satırıyla status/cpu/ram); `common/devices_api.py` silindi.
  - Açık kalan üç karar da senin önerdiğin gibi: geçersiz parametre → **422**,
    `error` değeri → HTTP durum adı (`"Not Found"`, `"Unprocessable Entity"`),
    liste zarfı → `{items, total, page, page_size, pages}`.
  - `main.py`'deki import'u `common.devices_api` yerine `snmp.api`'a çevirdim,
    frontend statik dosyalarını (`frontend/`) artık `main.py` sunuyor
    (`snmp/api.py`'deki mount'u kaldırdım).
  - `uvicorn main:app` ile gerçek PostgreSQL'e karşı test ettim: `/api/health`,
    `/api/devices`, `/api/metrics`, `/api/logs`, geçersiz `page` için 422,
    `devices.html` hepsi çalışıyor.
  - IP eşleştirme notunu okudum, onaylıyorum — SNMP de aynı `devices.ip_address`'i
    kullanıyor, GNS3 kurulunca IP'leri birlikte güncelleyelim.
- 2026-10-23 — (Syslog) Dinleyici + ayrıştırıcı hazır (`syslog` dalı). Severity
  isimleri RFC 5424'e göre: emergency, alert, critical, error, warning, notice,
  info, debug — `logs.severity` ve `?severity=` filtresi bu değerleri alacak.
  Syslog cihazı paketin kaynak IP'sinden `devices.ip_address` ile eşleştiriyor;
  bu yüzden seed verisindeki IP'ler cihazların gerçek IP'leri olmalı.
- 2026-10-17 — Proje başladı, repo açıldı, kararlar bu dosyaya yazıldı.
