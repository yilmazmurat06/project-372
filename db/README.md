# WorkDesk veritabanı (Emre İnci)

PostgreSQL 16 + `pgvector` + `btree_gist`. Bu dizin Faz 2 (şema, kısıtlar, roller, view'lar) ve Faz 5'in (analitik sorgular,
`EXPLAIN ANALYZE`) çıktılarını içerir. Hepsi gerçek bir PostgreSQL 16 / pgvector örneğinde çalıştırılıp doğrulanmıştır
(`tests/run.sh`).

## Kurulum sırası

| # | Dosya | İçerik |
|---|-------|--------|
| 1 | [`schema.sql`](schema.sql) | 41 tablo, PK/FK/UNIQUE/CHECK, ON DELETE kuralları, EXCLUDE kısıtları, 15 indeks |
| 2 | [`integrity.sql`](integrity.sql) | Tek tabloyla ifade edilemeyen kurallar: alt tür tamlığı, durum makinesi, onay adımı/vekâlet, ödeme, denetim kaydı değişmezliği, hiyerarşi döngüleri |
| 3 | [`functions.sql`](functions.sql) | `workdesk_apply_request_effect(...)`: izin bakiyesi (−5 sınırı, iade), araç ataması, lisans açma |
| 4 | [`views.sql`](views.sql) | 12 view (rapor ve asistan view'ları dahil) |
| 5 | [`indexes_analytics.sql`](indexes_analytics.sql) | Ölçümde fayda gösteren ek indeksler (Q5 ve yemek takvimi ortalama puanı) |
| 6 | [`roles.sql`](roles.sql) | 9 PostgreSQL rolü, hedefli GRANT/REVOKE, nesne sahipliği |
| – | [`seed_minimal.sql`](seed_minimal.sql) | İsteğe bağlı: küçük demo/test organizasyonu (11 çalışan, kurallar, kataloglar, bugünden itibaren yedi günlük menü) |

```bash
# boş bir veritabanı hazırken (pgvector ve btree_gist kullanılabilir olmalı)
PGHOST=localhost PGUSER=postgres PGDATABASE=workdesk SEED=1 db/install.sh
db/set-role-passwords.sh        # parolalar ortam değişkenlerinden (WORKDESK_PW_*) ya da GENERATE=1
```

Parolalar hiçbir dosyada tutulmaz. Backend `.env` içinde sekiz runtime rolü için ayrı bağlantı metni kullanır; `workdesk_admin`
yalnızca migration içindir. Rol kimliği `workdesk_<havuz>` biçimindedir; backend bağlantıda rolü, `rolsuper` ve `rolbypassrls`
değerlerini doğrular.

**Demo hesapları** (`seed_minimal.sql`): kullanıcı adları `mert.kaya`, `kerem.aydin` (proje lideri), `ayse.demir` (departman başkanı),
`selin.ozturk` (FINANCE), `can.ozkan` (ADMIN), `zeynep.koc` (HR), `hakan.polat` (CAFETERIA), `deniz.arslan`, `aylin.celik`.
Ortak **yalnızca yerel geliştirme** parolası `workdesk-demo-2026`. Üretimde seed yüklenmez.

## Mevcut veritabanını güncelleme

26 Kasım 2026 öncesi kurulan bir veritabanında (veri silinmez, yeniden çalıştırmak zararsızdır), `backend/` içinden:

```sh
cat ../db/upgrade_20261126.sql ../db/integrity.sql ../db/functions.sql ../db/views.sql ../db/indexes_analytics.sql ../db/roles.sql \
  | docker compose --profile local-db exec -T db psql -U postgres -d workdesk -X -q -v ON_ERROR_STOP=1
```

## Demo gününden önce

Menüler ve döviz kurları verinin yüklendiği güne göre üretilir; birkaç hafta sonra "bugünün menüsü" boş kalır.
`backend/` içinden (veri silmez):

```sh
docker compose --profile local-db exec -T db psql -U postgres -d workdesk -X -q -v ON_ERROR_STOP=1 < ../db/demo_refresh.sql
```

## Testler

```bash
db/tests/run.sh        # sıfırdan kurulum + tüm testler (tek kullanımlık Docker container, yaklaşık 10 sn)
KEEP=1 db/tests/run.sh # container'ı silmeden bırak
```

Önkoşul: `pgvector/pgvector:pg16` imajı yerelde (backend/compose.yaml aynı imajı kullanır; test sırasında indirme yapılmaz).

| Dosya | Kapsam | Kontrol |
|---|---|---|
| `tests/01_integrity.sql` | Kısıtlar ve tetikleyiciler: alt tür tamlığı, durum makinesi, öz-onay, vekâlet, ödeme, SHA-256 çift fiş, araç/vekâlet/üyelik çakışması, denetim kaydı değişmezliği | 58 |
| `tests/02_workflow_function.sql` | `workdesk_apply_request_effect`: bakiye −5 sınırı, tekrar çağrı, iade, araç çakışması (ROLLBACK), lisans, ön koşullar, EXECUTE yetkisi | 47 |
| `tests/03_role_grants.sql` | Backend'in her havuzda çalıştırdığı gerçek SQL'ler çalışır; yetkisiz işlemler `permission denied` | 136 |
| `tests/04_backend_flows.sql` | Backend'in `submit`/`decide`/`cancel`/`pay` SQL dizileri (masraf, izin+vekâlet+iade, yazılım+lisans, red, iptal, yeniden atama) tetikleyiciler açıkken baştan sona | 26 |
| `tests/05_leave_cancellation.sql` | Başlangıç günü/geçmiş izin iptali, güncel İK yetkisi, rol iptali/pasif hesap, kendi iznini düzeltme yasağı, tekrar iade ve gerçek aktör | 12 |
| `tests/concurrency.sh` | İki oturumda eşzamanlı izin onayı: ikinci işlem kilitte bekler ve −5 sınırından reddedilir; aynı onay iki kez uygulanamaz; farklı izin türlerinde çakışan tarihler tek onayla sınırlanır | 14 |

11 Kasım 2026: PostgreSQL 16.15 / pgvector 0.8.7 üzerinde **254 SQL + 10 eşzamanlılık kontrolü geçti**.

19 Kasım 2026: vekâlet/yönetim okuma uçlarının sütun izinleri için 17 yeni kontrolle **271 SQL + 10 eşzamanlılık kontrolü geçti** (`03_role_grants.sql`).

2 Aralık 2026: **279 SQL + 14 eşzamanlılık kontrolü geçti**; `checks.sql` 300 bin talepli veride 0 ihlal verdi.

Demo senaryosu (PROJE_PLANI §11) eşlemesi: adım 5 (aynı fiş) → `01` "Fiş dosyası"; adım 8 (−5) → `02` ve `concurrency.sh`;
adım 9 (araç çakışması) → `01` "Araç çakışması" ve `02` "Araç ataması"; adım 10 (`permission denied`) → `03` reporting/chatbot bölümleri;
adım 11 (indeks etkisi) → `perf/RESULTS.md`.

## Veritabanı demosu (demo adım 9–11)

[`demo_db.sql`](demo_db.sql): araç çakışması (EXCLUDE), sınırlı rollerle `permission denied`, indeksli/indekssiz `EXPLAIN ANALYZE`. Hiçbir bölüm kalıcı veri bırakmaz. Adım 11 toplu veri ister.

```sh
docker compose --profile local-db exec -T db psql -U postgres -d workdesk -X < ../db/demo_db.sql
```

## Analitik sorgular ve performans (Faz 5)

- [`queries/`](queries) — Q1–Q8 (3+ tablo JOIN, alt sorgu, GROUP BY/HAVING, pencere fonksiyonu, LATERAL, ROLLUP).
- [`perf/gen_perf_data.sql`](perf/gen_perf_data.sql) — ölçüm için veritabanı içi veri üretici (≈300k talep, 266k masraf kalemi, 631k onay adımı,
  800k bildirim, 967k denetim kaydı). Dağılımlar: [`perf/DISTRIBUTIONS.md`](perf/DISTRIBUTIONS.md). Ata'nın `data-gen/` çalışması için referanstır.
- [`perf/run_explain.sh`](perf/run_explain.sh) → [`perf/RESULTS.md`](perf/RESULTS.md) — her indeks ve her sorgu için indeksli/indekssiz `EXPLAIN (ANALYZE, BUFFERS)`.
- [`indexes_analytics.sql`](indexes_analytics.sql) — ölçümde fayda sağlayan ek indeks; yorum: [`perf/ANALYSIS.md`](perf/ANALYSIS.md).
- [`checks.sql`](checks.sql) — toplu yükleme sonrası 19 tutarlılık kuralı (salt okunur). Fiş etkinliği dahil tüm kurallarda 0 ihlal beklenir.

## Toplu yükleme (data-gen) notları

- `integrity.sql` satır tetikleyicileri COPY sırasında da çalışır. 250k+ satırlık yüklemede
  `ALTER TABLE request, approval_step, reimbursement_payment, audit_log, employee, department DISABLE TRIGGER USER;`
  ile kapatın, yükleme sonrası `ENABLE TRIGGER USER` yapıp `psql -f db/checks.sql` çalıştırın. FK/CHECK/UNIQUE/EXCLUDE kısıtları açık kalır.
- Alt tür tamlığı tetikleyicisi COMMIT anında çalışır; `request` ve alt tür satırlarını aynı transaction'da yükleyin.
- `seed_minimal.sql` ile `data-gen/` aynı veritabanına yüklenmez (sabit kimlikler çakışır).

## Bilinen sınırlar

- Satır düzeyi güvenlik (RLS) uygulanmadı; kayıt kapsamı backend'dedir (YETKILENDIRME_MODELI §1).
- Kurumsal tatil/iş günü takvimi yok: `leave_request.day_count` formdan gelir.
- `approval_delegation` çakışma kısıtı talep türünden bağımsızdır (aynı kişinin tarihleri çakışan iki vekâleti olamaz).
- View sayısı 12'dir (26 Kasım'da onay süresi ve lisans maliyeti rapor view'ları eklendi).
