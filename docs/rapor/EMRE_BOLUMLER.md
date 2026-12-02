# Emre'nin bölümleri: veritabanı tasarımı, kısıtlar, indeksler, güvenlik, sorgular ve performans

> Son rapora aktarılmak üzere hazırlandı (Emre İnci, 2 Aralık 2026). Başlık numaraları birleştirmede ortak rapora göre verilir.
> Normalizasyon ayrı belgedir: [EMRE_NORMALIZASYON.md](EMRE_NORMALIZASYON.md). Görseller: [`docs/eer.png`](../eer.png), [`docs/sema.png`](../sema.png).
> Bu belgedeki sayılar 2 Aralık'ta PostgreSQL 16 üzerinde `db/tests/run.sh` ve `db/perf/` betikleriyle yeniden üretilmiştir.

## 1. Veritabanı tasarımı

PostgreSQL 16 ve pgvector (mevzuat parçalarının anlamsal araması) kullanılır. Şema **41 tablo**dan oluşur. EER diyagramı
([docs/eer.png](../eer.png)) ilişkisel şemaya şu yöntemlerle çevrilmiştir:

| EER yapısı | İlişkisel karşılığı |
|---|---|
| `Request` → 4 alt tür (disjoint, total) | "Her sınıf için ayrı tablo": alt tablonun PK'si aynı zamanda `request`'e FK. Tür bütünlüğü `UNIQUE (request_id, request_type)` + alt tablodaki sabit `request_type` + bileşik FK ile, "her talebin bir alt kaydı vardır" kuralı ertelenebilir tetikleyiciyle sağlanır |
| Zayıf varlıklar (`expense_item`, `approval_step`, `policy_chunk`) | Sahibinin PK'si + kısmi anahtar (`item_no`, `step_no`, `chunk_no`), `ON DELETE CASCADE` |
| Özyinelemeli ilişkiler | `employee.manager_id`, `department.parent_dept_id`, `approval_delegation` (vekâlet veren ↔ vekil) |
| M:N ve nitelikli M:N | `employee_role`, `project_member` (katılma/ayrılma tarihleri), `dish_allergen`, `menu_item`, `chat_message_source` |
| Üçlü ilişki | `meal_rating (employee_id, menu_id, dish_id)`; `(menu_id, dish_id) → menu_item` bileşik FK'si menüde olmayan yemeğin puanlanmasını engeller |
| Türetilmiş nitelikler | Masraf toplamı, TL karşılığı, kalan izin günü saklanmaz, view ile hesaplanır |

Tasarım kararlarının ayrıntısı ve tablo kataloğu: [TABLOLAR.md](../../TABLOLAR.md). Normalizasyon: [EMRE_NORMALIZASYON.md](EMRE_NORMALIZASYON.md).

## 2. Kısıtlar

Şemada toplam **41 PRIMARY KEY, 56 FOREIGN KEY, 19 UNIQUE, 50 CHECK, 3 EXCLUDE** kısıtı ve 1 ertelenebilir kısıt tetikleyicisi bulunur.

**Gelişmiş kısıtlar (demoda gösterilenler işaretlidir):**

| Kısıt | Ne sağlar |
|---|---|
| ★ `vehicle_request`: `EXCLUDE USING gist (vehicle_id WITH =, tstzrange(start_at, end_at) WITH &&) WHERE (is_active AND vehicle_id IS NOT NULL)` | Aynı araç çakışan saatlerde iki aktif talebe atanamaz; reddedilen/iptal edilen talep `is_active = FALSE` olur ve aracı serbest bırakır, geçmiş atama korunur |
| `approval_delegation`: `EXCLUDE (delegator_id WITH =, daterange(start_date, end_date, '[]') WITH &&)` | Aynı kişinin tarihleri çakışan iki vekâleti olamaz |
| `project_member`: `EXCLUDE (project_id, employee_id, daterange(joined_at, left_at))` | Üyelik dönemleri çakışamaz; ayrılıp yeniden katılma desteklenir |
| ★ `leave_balance`: `CHECK (used_days >= 0 AND used_days <= entitled_days + 5)` | Kalan bakiye en az −5 gün (avans izin) |
| `approval_step`: `CHECK ((approver_id IS NULL) <> (approver_role_id IS NULL))` | Adım ya kişiye ya role atanır, ikisi birden olmaz |
| `approval_step`: durum–zaman `CHECK`'leri | `WAITING` adımda zaman damgası yok, `PENDING/APPROVED/REJECTED` adımda `activated_at` var, karar zamanı ≥ aktivasyon |
| `uq_step_one_pending (request_id) WHERE status = 'PENDING'` | Bir talebin aynı anda en çok bir bekleyen adımı vardır (zincir sıralı) |
| ★ `uq_receipt_sha256_active (sha256) WHERE is_active` | Aynı fiş, reddedilmemiş/iptal edilmemiş iki talepte kullanılamaz |
| `department.head_employee_id UNIQUE` | Bir çalışan en çok bir departmanın başkanıdır |
| `reimbursement_payment.request_id UNIQUE` | Bir masrafa en çok bir ödeme |
| `receipt_file.size_bytes ≤ 10 MB`, `mime_type ∈ {jpeg, png, pdf}` | Fiş dosyası sınırları |

### 2.1 ON DELETE / ON UPDATE kuralları

Silme davranışı iş anlamına göre seçilmiştir. 56 yabancı anahtarın dökümü: **CASCADE 20, SET NULL 9, RESTRICT 5, NO ACTION 22**
(NO ACTION: referanslı kayıt silinirse işlem reddedilir; katalog satırlarında bilinçli varsayılandır). **ON UPDATE CASCADE** yalnızca para birimi koduna bağlı iki FK'dedir.

| Kural | Uygulandığı yer | Gerekçe |
|---|---|---|
| `CASCADE` | alt tür talepler, `expense_item`, `approval_step`, `receipt_file` → üst kayıt; `notification`, `chat_session`/`chat_message` → çalışan/oturum; `policy_chunk` → doküman; `approval_delegation`, `user_account`, `employee_role` → çalışan; `menu_item`, `dish_allergen` → menü/yemek | Alt kayıt üst kayıt olmadan anlamsız (zayıf varlık) ya da kişiye özel veri |
| `RESTRICT` | `request.requester_id` → `employee`, `employee.dept_id` → `department`, `reimbursement_payment.request_id` → `expense_request`, `expense_item`/`exchange_rate` → `currency` | Çalışan silinmez (`is_active = FALSE` yapılır); ödenmiş masraf silinemez; kullanımdaki para birimi silinemez |
| `SET NULL` | `employee.manager_id`, `department.head_employee_id`/`parent_dept_id`, `vehicle_request.vehicle_id`, `request.project_id`, `software_license.request_id`, `approval_step.decided_by_id`/`delegation_id`, `audit_log.actor_id` | Geçmiş kayıt korunur; yönetici/başkan/araç/proje ilişkisi boşa düşer. Denetim kaydı hiçbir zaman silinmemelidir |
| `ON UPDATE CASCADE` | `expense_item.currency_code`, `exchange_rate.currency_code` | Para birimi kodu düzeltilirse bağlı kalemler ve kurlar birlikte güncellenir |

### 2.2 Tablolar arası bütünlük kuralları (tetikleyiciler)

Tek tabloyla ifade edilemeyen kurallar `db/integrity.sql` içindedir ve uygulama atlansa bile geçerlidir. Backend ayrıca aynı kuralları
kendi katmanında denetler (ikinci güvence).

| Tetikleyici | Kural |
|---|---|
| `ctrg_request_has_subtype` (COMMIT'te) | Her talebin türüne uygun tam bir alt kaydı vardır |
| `trg_request_status_flow` | Durum makinesi: `DRAFT → PENDING/CANCELLED`, `PENDING → APPROVED/REJECTED/CANCELLED/FULFILLED (yalnız yazılım)`, `APPROVED → FULFILLED (yalnız ödenmiş masraf)/CANCELLED`; son durumlardan çıkış yok; türü ve sahibi değişmez |
| `trg_approval_step_rules` | Talep sahibi kendi talebini onaylayamaz/karara bağlayamaz; role atanan adımda karar veren role sahip olmalı; vekâletle karar için geçerli (kişi, tarih, tür) vekâlet gerekir; verilmiş karar değiştirilemez |
| `trg_payment_rules` | Ödeme yalnızca `APPROVED` masrafa ve `FINANCE` rolündeki ödeyene |
| `trg_audit_immutable`, `trg_audit_no_truncate` | Denetim kaydı değiştirilemez, silinemez, boşaltılamaz (tek istisna: çalışan silinince `actor_id → NULL` referans eylemi) |
| `trg_employee_manager_cycle`, `trg_department_cycle` | Yönetici zinciri ve departman ağacında döngü oluşamaz |
| `trg_request_release_receipts` | Reddedilen/iptal edilen masrafın fişleri `is_active = FALSE` olur |

Kaynak etkisi (izin bakiyesi, araç ataması, lisans açma) tek bir dar kapsamlı fonksiyondadır:
`workdesk_apply_request_effect` (`SECURITY DEFINER`, sabit `search_path`, yalnızca `workdesk_app`'e `EXECUTE`). Bakiye satırını `FOR UPDATE`
ile kilitler, çalışan başına danışma kilidi (`pg_advisory_xact_lock`) ile aynı çalışanın eşzamanlı onaylarını sıraya sokar,
−5 sınırını ve aynı tarihlerde ikinci onaylı izni reddeder, aynı onayın iki kez işlenmesini engeller.

## 3. İndeksler

Şemada PK/UNIQUE/EXCLUDE'un otomatik indeksleri dışında **18 indeks** tanımlıdır. Hepsi `db/perf/RESULTS.md`'de indeksli/indekssiz ölçülmüştür.

| İndeks | Tür | Hizmet ettiği sorgu |
|---|---|---|
| `idx_request_requester (requester_id, created_at DESC)` | B-tree | "Taleplerim" (son 50 talep; sıralamayı da indeksten verir) |
| `idx_request_status_type (status, request_type)` | B-tree | Durum/tür filtresi ve sayımlar (Index Only Scan) |
| `idx_step_pending_person (approver_id) WHERE status='PENDING'`, `idx_step_pending_role (approver_role_id) WHERE status='PENDING'` | kısmi B-tree | "Onayımı bekleyenler" |
| `uq_step_one_pending (request_id) WHERE status='PENDING'` | kısmi UNIQUE | Bir talepte tek bekleyen adım; aynı zamanda adım aramalarını da karşılar |
| `idx_expense_item_cat (category_id)` | B-tree | Kategori bazlı harcama |
| `idx_audit_created_brin (created_at)` | **BRIN** | Büyük denetim tablosunda tarih aralığı (indeks yalnızca 24 kB) |
| `idx_daily_menu_date (menu_date)` | B-tree | "Bugünün menüsü" |
| `idx_employee_dept`, `idx_project_member_emp` | B-tree | Organizasyon sorguları |
| `idx_delegation_period (delegator_id, start_date, end_date)` | B-tree | "Bu kişinin bugün vekili var mı?" |
| `idx_chunk_embedding (embedding vector_cosine_ops)` | **HNSW** (pgvector) | Asistanın mevzuat araması (en yakın komşu) |
| `idx_chat_msg_session (session_id, created_at)` | B-tree | Konuşma geçmişi |
| `idx_notification_recipient (recipient_id, is_read, created_at DESC)` | B-tree | Okunmamış son bildirimler |
| `idx_license_employee (employee_id)` | B-tree | "Lisanslarım" |
| `uq_receipt_sha256_active (sha256) WHERE is_active` | kısmi UNIQUE | Aynı fişin ikinci kez kullanılmaması |
| `idx_meal_rating_rated_at (rated_at)` | B-tree | Q5 (son 4 haftanın puanları) |
| `idx_meal_rating_menu_dish (menu_id, dish_id) INCLUDE (rating)` | B-tree (kapsayan) | Yemek takvimindeki ortalama puan hesabı (Index Only Scan) |

Ayrıca üç `EXCLUDE` kısıtı GiST indeksi kullanır; araç çakışma kısıtı aynı zamanda araç müsaitliği sorgusunu hızlandırır (148×).

## 4. Güvenlik: roller ve yetkiler (GRANT / REVOKE)

Backend süper kullanıcıyla değil, işleme göre ayrılmış **8 sınırlı servis rolüyle** bağlanır; dokuzuncu rol (`workdesk_admin`) yalnızca kurulum ve migration içindir
ve nesnelerin sahibidir. Hiçbir rol süper kullanıcı değildir, `BYPASSRLS` yoktur, roller birbirinin yetkisini miras almaz (`NOINHERIT`). Backend her bağlantıda
`current_user`, `rolsuper` ve `rolbypassrls` değerlerini doğrular. Kullanıcıların kendi veritabanı hesabı yoktur; kimlik, rol ve kayıt kapsamı backend'de denetlenir
([Yetkilendirme Modeli](../../YETKILENDIRME_MODELI.md)).

`db/roles.sql` önce `PUBLIC`'ten ve tüm rollerden her şeyi alır (`REVOKE ALL`), sonra hedefli verir. Yeni nesneler otomatik yetki kazanmaz (`ALTER DEFAULT PRIVILEGES`).

| Rol | Yapabildikleri | Yapamadıkları |
|---|---|---|
| `workdesk_app` | Kimlik, talep/alt tür/kalem/fiş/onay adımı/vekâlet yazma, bildirim, yemek puanı, sohbet geçmişi okuma; `workdesk_apply_request_effect` | Rol atama, ödeme, katalog yönetimi, bakiye/lisans yazma, `audit_log` UPDATE/DELETE, `request_type` güncelleme |
| `workdesk_hr` | Çalışan ve izin türü yönetimi, izin hakkı (`entitled_days`), hesap açma, mevzuat yükleme | Uygulama rolü atama, parola özetini okuma, `used_days` değiştirme |
| `workdesk_finance` | Onaylı masrafı okuma, ödeme ekleme, ilgili talep durumunu kapatma | Ödemeyi değiştirme/silme |
| `workdesk_assets` | Araç ve yazılım kataloğu, lisans atama | Finans ve çalışan verisi |
| `workdesk_cafeteria` | Yemek, alerjen, menü yönetimi | Diğer tüm tablolar |
| `workdesk_management` | Organizasyon, proje, rol atama, onay kuralı, kategori, kur, mevzuat | İzin bakiyesi, parola özeti, çalışanın e-posta/telefon gibi alanları (sütun düzeyinde izin) |
| `workdesk_reporting` | Yalnızca 3 rapor view'ı | Ham tablo |
| `workdesk_chatbot` | 2 asistan view'ı, sohbet kaydı ekleme | Masraf, çalışan ve diğer ham veri |

Yetkilerin bir kısmı **sütun düzeyindedir** (örneğin `workdesk_hr` parola özetini okuyamaz, `workdesk_management` yalnızca çalışanın ad, departman ve unvan numarasını okur).
`db/tests/03_role_grants.sql` (136 kontrol), backend'in her havuzda çalıştırdığı gerçek SQL'lerin çalıştığını ve yetkisiz işlemlerin `permission denied` verdiğini sınar.

## 5. View'lar (12)

| View | Amaç |
|---|---|
| `v_request_overview` | Talep + talep eden + departman + proje + mevcut adım |
| `v_my_pending_approvals` | Onaylayıcıya göre bekleyen adımlar (atanan kişi, role üye, aktif vekil) |
| `v_expense_item_try`, `v_expense_request_total` | Kalemin TL karşılığı (`LATERAL` ile harcama tarihindeki ya da öncesindeki en yakın kur), talep başına toplam |
| `v_leave_balance_remaining` | Kalan izin günü (negatif olabilir, en az −5) |
| `v_active_delegations` | Bugün geçerli vekâletler |
| `v_today_menu` | Bugünün menüsü, alerjenler, ortalama puan |
| `v_department_monthly_spend` | Raporlama: departman × ay masraf (yalnız `APPROVED` ve `FULFILLED`) |
| `v_department_approval_duration` | Raporlama: departman × talep türü onay süreleri (son 12 ay) |
| `v_project_license_cost` | Raporlama: projeye göre lisans maliyeti |
| `v_chatbot_menu`, `v_chatbot_policy` | Asistanın okuyabildiği tek veri kaynakları (aktif ve yürürlükteki mevzuat) |

## 6. Analitik sorgular (Q1–Q8)

Sekiz sorgu da `db/queries/` altındadır; her biri en az üç tablo birleştirir ve alt sorgu, `GROUP BY/HAVING` ya da pencere fonksiyonu kullanır.
Aşağıdaki örnek sonuçlar `db/perf/gen_perf_data.sql` ile üretilen yaklaşık 300 bin talepli veride alınmıştır.

| # | Soru | Teknikler | Örnek bulgu (sentetik veri) |
|---|---|---|---|
| Q1 | Son 12 ayda departman başına aylık masraf; şirket ortalamasının üstündekiler | 5 tablo `JOIN` (view içinde `LATERAL` kur), `GROUP BY/HAVING`, alt sorgu, CTE | Şirket ortalaması aylık ≈ 387 bin TL; Backend Platform ≈ 1,38 milyon TL ile en üstte |
| Q2 | Onay darboğazları: karar veren başına ortalama süre ve departman içi sıra | 4 tablo `JOIN`, `AVG(interval)`, `HAVING`, `RANK() OVER (PARTITION BY departman)` | Karar süresi adımın sıra ona geldiği andan ölçülür (`decided_at − activated_at`); en yavaş onaylayıcılar ortalama ≈ 15 saat |
| Q3 | Her departmanda en çok lisans maliyeti üreten ilk 3 proje | 5 tablo `JOIN`, CTE, `ROW_NUMBER() OVER (PARTITION BY departman ORDER BY maliyet DESC)` | Maliyet = atama anındaki birim fiyat × süre; ürün fiyatı sonradan değişse de tarihsel maliyet bozulmaz |
| Q4 | Yıllık iznin %80'inden fazlasını kullananlar ve aylara göre kümülatif dağılım | 5 tablo `JOIN`, `HAVING`, `SUM() OVER (PARTITION BY çalışan ORDER BY ay)` | Örn. hakkı 23 günün 22'sini kullanan çalışanın aylık birikimi |
| Q5 | Yemekhanede puanı son 4 haftada en çok düşen yemekler | 4 tablo `JOIN`, haftalık `AVG`, `LAG()`, `HAVING` | Son 4 haftalık pencere veriyi üretildiği güne göre okur (bkz. §7.4) |
| Q6 | Araç filosu aylık doluluk oranı | `generate_series` takvimi, `CROSS JOIN` + `LEFT JOIN`, aralık kesişimi (`LEAST/GREATEST`) | Araç başına ≈ %14–17 doluluk; ay sınırını aşan rezervasyon aylara bölünür |
| Q7 | Hiç reddedilmemiş ama ortalamadan uzun bekleyen proje ve talep türleri | korelasyonlu `NOT EXISTS`, `HAVING` içinde korelasyonlu skaler alt sorgu | Örn. bir projenin izin talepleri ortalama 12,35 gün beklerken tür ortalaması 5,77 gün |
| Q8 | Döviz masraflarının TL karşılığı: para birimi × çeyrek, ara ve genel toplam | 4 tablo `JOIN`, `LATERAL` (en yakın önceki kur), `GROUP BY ROLLUP`, `GROUPING()` | EUR/USD/GBP için çeyrek bazında toplamlar ve genel toplam satırı |

## 7. Performans

### 7.1 Yöntem ve ölçüm ortamı

- **Veri:** `db/perf/gen_perf_data.sql` (yalnızca SQL, `generate_series`), ölçek 1: 300.000 talep, 266.229 masraf kalemi, 259.378 fiş, 615.073 onay adımı, 800.000 bildirim, 971.931 denetim kaydı, 308.374 yemek puanı, 300.000 sohbet mesajı. Dağılımlar [`db/perf/DISTRIBUTIONS.md`](../../db/perf/DISTRIBUTIONS.md)'dedir.
- **Ölçüm:** her sorgu önce indeks yokken, sonra indeks varken `EXPLAIN (ANALYZE, BUFFERS)` ile 5 kez çalıştırılır; ilk çalıştırma önbelleği ısıttığı için atılır, **kalan 4'ün medyanı** alınır. Her ölçümden önce `ANALYZE`. Betik: `db/perf/run_explain.sh`; ham sonuç: [`db/perf/RESULTS.md`](../../db/perf/RESULTS.md); yorum: [`db/perf/ANALYSIS.md`](../../db/perf/ANALYSIS.md).
- **Ortam:** PostgreSQL 16.14 (Debian, aarch64), Docker Desktop (macOS), varsayılan `shared_buffers`, tek bağlantı. Süreler üretim donanımını temsil etmez; **oranlar ve plan değişimleri** anlamlıdır.
- **Ortam farkı notu:** Ölçüm 30 Ekim'de yapılmıştır. Demo ortamı farklı bir PostgreSQL yan sürümü ve farklı bir veri kümesi (`data-gen`, toplam ≈ 4,76 milyon satır) kullanabilir; iki ortamın sayıları karıştırılmamalıdır.

### 7.2 Şema indeksleri: indeksli / indekssiz

| Sorgu / indeks | İndekssiz | İndeksli | Hızlanma | Plan değişimi |
|---|---:|---:|---:|---|
| "Taleplerim" (`idx_request_requester`) | 6,178 ms | 0,011 ms | 562× | Seq Scan → Index Scan |
| Durum + tür sayımı (`idx_request_status_type`) | 7,009 ms | 0,082 ms | 86× | Seq Scan → Index Only Scan |
| Onayımı bekleyenler, kişi (kısmi indeks) | 0,435 ms | 0,025 ms | 17× | Index Scan → Bitmap Heap Scan |
| Okunmamış son 20 bildirim | 9,086 ms | 0,007 ms | 1298× | Seq Scan → Bitmap Heap Scan |
| Konuşma geçmişi | 5,252 ms | 0,002 ms | 2626× | Seq Scan → Index Scan |
| Son 7 günün denetim kaydı (BRIN) | 24,131 ms | 1,031 ms | 23× | Seq Scan → Bitmap Heap Scan; indeks **24 kB** |
| "Lisanslarım" | 1,706 ms | 0,012 ms | 142× | Seq Scan → Bitmap Heap Scan |
| Araç çakışma sorgusu (GiST) | 1,041 ms | 0,007 ms | 149× | Seq Scan → Bitmap Heap Scan |
| Mevzuat araması, 20.000 parça (HNSW) | 35,437 ms | 0,362 ms | 98× | tam tarama → yaklaşık en yakın komşu |
| Kategori toplamı, sık kategori (%12) | 5,243 ms | 3,737 ms | 1,4× | seçiciliğe bağlı: indeksin kazancı küçük |
| Departman çalışanları (1.500 satırlık küçük tablo) | 0,050 ms | 0,022 ms | 2,3× | mutlak fark ihmal edilebilir |
| Onayımı bekleyenler, rol (kısmi indeks) | 0,964 ms | 0,960 ms | 1,0× | **kazanç yok**: `uq_step_one_pending` ve PK zaten aynı sorguyu karşılıyor |

Yemek takvimi ve ana sayfa her menü satırı için ortalama puanı okur. 26 Kasım yük testinde 297 bin puanlı tabloda bu sorgu 761 ms sürdü; `idx_meal_rating_menu_dish` ile **1,3 ms**'ye indi (Index Only Scan, indeks 9 MB).

### 7.3 Örnek yürütme planı

Demo betiği ([`db/demo_db.sql`](../../db/demo_db.sql), adım 11) "Taleplerim" sorgusunu aynı transaction içinde indeksi kaldırarak ve geri alarak ölçer. 300.000 talepli veride bir çalışanın (245 talebi var) son 50 talebi:

```text
-- İndeksli
Limit (actual time=0.021..0.048 rows=50 loops=1)
  ->  Index Scan using idx_request_requester on request (actual time=0.020..0.045 rows=50 loops=1)
        Index Cond: (requester_id = 612)
        Buffers: shared hit=50 read=3
Execution Time: 0.053 ms

-- İndekssiz
Limit (actual time=5.599..6.944 rows=50 loops=1)
  ->  Gather Merge
        ->  Sort (Sort Key: created_at DESC, top-N heapsort)
              ->  Parallel Seq Scan on request (actual time=0.163..4.488 rows=82 loops=3)
                    Filter: (requester_id = 612)
                    Rows Removed by Filter: 99918
                    Buffers: shared hit=7958 read=574
Execution Time: 6.950 ms
```

İndeks, okunan sayfa sayısını yaklaşık 8.500'den 53'e, süreyi 6,95 ms'den 0,053 ms'ye (≈ 130×) düşürür. Sıralama da indeksten geldiği için `Sort` düğümü ortadan kalkar.

### 7.4 Analitik sorgular: indeks her zaman hızlandırmaz

Q1–Q8'in indekssiz süreleri bu hacimde **0,02–0,6 sn** aralığındadır. Aday indekslerin çoğu fayda sağlamadığı için eklenmemiştir: bu sorgular tablonun büyük bölümünü
birleştirip topladığından (12 aylık pencere ≈ verinin %25'i) PostgreSQL sıralı taramayı doğru olarak seçer.

| Sorgu | İndekssiz | Aday indeks | Sonuç |
|---|---:|---|---|
| Q1 | 110 ms | `expense_item(spent_on)` | 1,2×; eklenmedi |
| Q2 | 60 ms | `approval_step(decided_at)` kısmi | 1,1×; eklenmedi |
| Q3 | 49 ms | `software_license(request_id)`, `request(project_id)` | 1,0×; eklenmedi |
| Q4 | 18 ms | `leave_request(start_date)` kısmi | 1,0×; eklenmedi |
| **Q5** | 21,1 ms | `meal_rating(rated_at)` | **7,2× → 2,9 ms; eklendi** (dar zaman penceresi seçici) |
| Q6 | 74 ms | `vehicle_request(start_at)` kısmi | 1,0×; eklenmedi |
| Q7 | 588 ms | `request(project_id, request_type, status)` | 0,9×; eklenmedi (korelasyonlu alt sorgular baskın) |
| Q8 | 80 ms | `expense_item(currency_code, spent_on)` kısmi | **0,7× (daha yavaş)**; eklenmedi |

Sonuç: indeks **seçici erişim desenlerinde** (kullanıcıya ait liste, bildirim, konuşma, zaman penceresi, vektör arama) büyük kazanç sağlar; **toplu analitik** sorgularda ek indeks
kazandırmaz, hatta Q8'de yavaşlatır ve yazma maliyeti ekler. Aday indekslerin INSERT/UPDATE maliyeti ölçülmemiştir.

**Not (zaman pencereli sorgular):** Q5 ("son 4 hafta") ve 12 aylık pencereli sorgular, verinin üretildiği güne göre sonuç verir. Veri haftalar önce üretildiyse son 4 haftada puan kalmaz ve Q5 boş döner.
Demodan önce `data-gen` verisi demo gününde yeniden üretilmelidir (≈ 1,5 dk). Performans ölçüm verisinin (`gen_perf_data.sql`) tarih aralığı 30 Ekim'de sabitlenmiştir.

## 8. Doğrulama

| Kontrol | Sonuç (2 Aralık 2026) |
|---|---|
| `db/tests/run.sh` (sıfırdan kurulum + 5 SQL test dosyası) | **279 kontrol geçti**: bütünlük 58, iş akışı fonksiyonu 47, rol yetkileri 136, backend akışları 26, izin iptali 12 |
| `db/tests/concurrency.sh` | 14 eşzamanlılık kontrolü geçti: iki oturumda aynı çalışanın izin onayı kilitte sıralanır, ikinci onay −5 sınırından reddedilir; aynı onay iki kez uygulanamaz; çakışan tarihli ikinci izin reddedilir |
| `db/checks.sql` (toplu yükleme sonrası) | 19 tutarlılık kuralı; 300 bin talepli veride **0 ihlal** |

## 9. Ara rapordan farklar

| Konu | Ara rapor | Son durum |
|---|---|---|
| Fiş tekilliği | `sha256` UNIQUE | `receipt_file.is_active` sütunu, `sha256` **kısmi UNIQUE** indeks (yalnız aktif fişlerde) ve `trg_request_release_receipts`: reddedilen/iptal edilen talebin fişi yeniden kullanılabilir; onaylı, ödenmiş ya da bekleyen talebin fişi kullanılamaz |
| View'lar | 10 | **12**: `v_department_approval_duration`, `v_project_license_cost` eklendi; raporlama rolü 3 view'a erişir |
| İndeksler | ≈ 15 | **18**: `idx_meal_rating_rated_at`, `idx_meal_rating_menu_dish`, `uq_step_one_pending`, `uq_receipt_sha256_active` eklendi |
| Tablolar arası kurallar | "onay transaction'ında doğrulanır" | `integrity.sql`: durum makinesi, öz-onay yasağı, vekâlet geçerliliği, ödeme koşulları, denetim kaydı değişmezliği, hiyerarşi döngüleri veritabanında da zorlanır |
| Kaynak etkileri | planlanıyordu | `workdesk_apply_request_effect` fonksiyonu: izin bakiyesi (−5, iade), araç ataması, lisans; çalışan başına danışma kilidiyle çakışan izin onayları sıralanır |
| DB rolleri | "6 rol" (şema afişinde) | **9 rol**; yetkiler sütun düzeyinde |
| Normalizasyon | "tüm tablolar BCNF" | Tablo bazında gösterildi; 34 tablo BCNF, 7 tabloda gerekçeli sapma ([EMRE_NORMALIZASYON.md](EMRE_NORMALIZASYON.md)) |
| Onaylı iznin iptali | tanımsızdı | Başlangıç gününden itibaren yalnızca İK düzeltebilir (gerekçe zorunlu, gerçek aktör denetim kaydında) |

Veri bütünlüğü ve kısıt tasarımı, 17 Ekim tasarım incelemesinde ([REVIEW.md](../../REVIEW.md)) bulunan yedi bulgunun tamamını kapatır (alt tür tamlığı, onaylayıcı seçimi, vekâlet kaydı, iptal edilen araç rezervasyonu, Q2/Q3 için eksik veri, kardinalite, izin bakiyesi yaşam döngüsü).

## 10. Veritabanı demosu

Demo adım 9–11 komutları tek dosyadadır: [`db/demo_db.sql`](../../db/demo_db.sql). Hiçbir bölüm kalıcı veri bırakmaz (her şey `ROLLBACK` ile biter).

| Adım | Gösterilen | Beklenen sonuç |
|---:|---|---|
| 9 | Aynı araca çakışan saatlerde iki talep | `ERROR: conflicting key value violates exclusion constraint "vehicle_request_vehicle_id_tstzrange_excl"` |
| 10 | `workdesk_reporting`, `workdesk_chatbot`, `workdesk_app`, `workdesk_hr` ile ham tabloya erişim; `audit_log` değiştirme | `permission denied for table …`; izinli view'lar çalışır; `audit_log kayıtları değiştirilemez` |
| 11 | "Taleplerim" ve sohbet geçmişi sorgusu, indeksli ve indekssiz `EXPLAIN ANALYZE` | `Index Scan` ≈ 0,05 ms; indekssiz `Parallel Seq Scan` ≈ 7 ms. Toplu veri gerektirir |

## 11. Yapay zekâ kullanım beyanı (Emre)

<!-- TODO(Emre): kendi kullanımına göre düzelt -->
Veritabanı çalışmasında Anthropic'in **Claude** aracı (Claude Code) kullanıldı: tasarım belgelerinin ve DDL taslağının hazırlanması, EER ve şema diyagramlarını üreten betikler, bütünlük
tetikleyicileri ve testleri, performans ölçüm betikleri, analitik sorguların gözden geçirilmesi, hata ayıklama ve bu bölümler ile normalizasyon analizinin taslağı. Projenin konusu,
kapsamı, kısıt ve yetki kararları ile ölçümlerin yorumu Emre'ye aittir. Üretilen SQL ve metin Emre tarafından incelenmiş, gerçek bir PostgreSQL 16 örneğinde çalıştırılarak
(`db/tests/run.sh`) denenmiş ve gerektiğinde düzeltilmiştir.
