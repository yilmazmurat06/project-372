# Normalizasyon analizi (tablo bazında)

> Emre İnci, 2 Aralık 2026. Kaynak: [`db/schema.sql`](../../db/schema.sql), [`db/integrity.sql`](../../db/integrity.sql),
> [`db/functions.sql`](../../db/functions.sql). Ara rapordaki genel "tüm tablolar BCNF'dedir" cümlesi bu analizle
> **tablo bazında gösterilmiş ve istisnalarıyla birlikte düzeltilmiştir** (§6'daki metin ara rapor §4.7'nin yerine geçer).

## 1. Yöntem

- **Aday anahtar:** `PRIMARY KEY`, `UNIQUE` ve `EXCLUDE` kısıtlarından türetilir. Yalnızca koşullu (kısmi) tekil indeksler
  tam aday anahtar sayılmaz.
- **Fonksiyonel bağımlılık (FD):** iş kurallarından ve DDL'den çıkarılır. `A → B`, "aynı A değerine sahip iki satırın B
  değeri her zaman aynıdır" demektir. Yalnızca *gerçekten sağlanan* bağımlılıklar yazılmıştır; "gibi görünen" ama iş kuralıyla
  çürüyenler (ör. `leave_type_id → entitled_days`: hak kıdeme göre değişir) listelenmemiştir.
- **BCNF sınaması:** her önemsiz FD'nin sol tarafı süper anahtar olmalıdır. 2NF için bileşik anahtarlı tablolarda hiçbir
  anahtar dışı öznitelik anahtarın bir parçasına bağlı olmamalı, 3NF için anahtar dışı öznitelikler arasında geçişli
  bağımlılık bulunmamalıdır.
- **Türetilmiş değer ≠ FD:** "başka tablodaki satırların toplamı" gibi tablolar arası değerler (ör. `leave_balance.used_days`)
  bir tablo içi FD değildir. Bunlar §4'te *bilinçli denormalizasyon* olarak ayrıca tartışılır.

## 2. Birinci normal form

Bütün tablolarda öznitelikler tek değerlidir; tekrar eden grup yoktur. Tekrar eden veriler ayrı tablolara alınmıştır:
masraf kalemleri `expense_item`'a, alerjenler `dish_allergen`'a, kullanıcı rolleri `employee_role`'e.

Atomik sayılan alanlar ve gerekçesi:

| Alan | Neden atomik sayıldı |
|---|---|
| `policy_chunk.embedding VECTOR(768)` | Uygulama bileşenlerini ayrı ayrı sorgulamaz; yalnızca iki vektör arasındaki uzaklık (`<=>`) hesaplanır. Veritabanı için tek bir opak değerdir. |
| `audit_log.old_value`, `new_value` | Serbest biçimli metindir (çoğunlukla JSON); hiçbir sorgu içindeki alanlara göre filtrelemez. |
| `description`, `justification`, `content` (TEXT) | Kullanıcı metni; bölünmez. |

## 3. Tablo bazında analiz (41 tablo)

Gösterim: **K** aday anahtarlar; **FD** önemsiz fonksiyonel bağımlılıklar ("K → *" tüm öznitelikleri belirtir);
**NF** ulaşılan normal form. "BCNF" yazan her satırda her FD'nin sol tarafı bir aday anahtardır.

### 3.1 Organizasyon (8)

| Tablo | K | FD | NF |
|---|---|---|---|
| `department` | `dept_id`; `name`; `head_employee_id` (UNIQUE, NULL olabilir) | her aday anahtar → * | BCNF |
| `job_title` | `job_title_id`; `name` | her aday anahtar → `level` ve diğer anahtar. `level → name` **yok** (aynı seviyede birçok unvan var) | BCNF |
| `employee` | `employee_id`; `email` | her aday anahtar → *. `manager_id → dept_id` **yok**: yönetici başka departmandan olabilir, departman adı `department`'ta tutulur | BCNF |
| `user_account` | `employee_id`; `username` | her aday anahtar → * | BCNF |
| `app_role` | `role_id`; `code` | her aday anahtar → diğeri | BCNF |
| `employee_role` | (`employee_id`, `role_id`) | yalnızca önemsiz (tüm öznitelikler anahtarın parçası) | BCNF |
| `project` | `project_id`; `code` | her aday anahtar → *. `dept_id → lead_employee_id` **yok** (bir departmanın birden çok projesi, farklı liderleri olur) | BCNF |
| `project_member` | (`project_id`, `employee_id`, `joined_at`) | K → `left_at`, `role_in_project`. Bileşik anahtarın hiçbir parçası tek başına bir şey belirlemez (2NF). `EXCLUDE` dönemlerin çakışmasını engeller, yeni anahtar üretmez | BCNF |

### 3.2 Talepler ve onay akışı (9)

| Tablo | K | FD | NF |
|---|---|---|---|
| `request` | `request_id`; (`request_id`, `request_type`) (süper anahtar) | `request_id → *`. `status` ile `closed_at` arasındaki ilişki değer bağımlılığı değil, durum kuralıdır (`closed_at` her talepte farklı zaman damgasıdır) | BCNF |
| `leave_request` | `request_id` | `request_id → *`; **`∅ → request_type`** (sabit `'LEAVE'`, bkz. §5.1). `(start_date, end_date) → day_count` **yok**: gün sayısı formdan girilir, tatil takvimi tutulmaz | BCNF, §5.1 istisnası |
| `expense_request` | `request_id` | `request_id → *`; `∅ → request_type` (`'EXPENSE'`) | BCNF, §5.1 istisnası |
| `expense_item` | (`request_id`, `item_no`) | K → `category_id`, `spent_on`, `merchant`, `amount`, `currency_code`, `description` (2NF). TL karşılığı saklanmaz; (`currency_code`, `spent_on`) → kur bilgisi `exchange_rate`'tedir | BCNF |
| `vehicle_request` | `request_id` | `request_id → *`; `∅ → request_type` (`'VEHICLE'`). Kısmi `EXCLUDE` (aktif satırlarda `vehicle_id` + zaman aralığı) tam aday anahtar değildir | BCNF, §5.1 istisnası |
| `software_request` | `request_id` | `request_id → *`; `∅ → request_type` (`'SOFTWARE'`) | BCNF, §5.1 istisnası |
| `approval_rule` | `rule_id`; (`request_type`, `step_no`) | her aday anahtar → `approver_kind`, `min_amount` | BCNF |
| `approval_step` | (`request_id`, `step_no`) | K → `approver_id`, `approver_role_id`, `decided_by_id`, `delegation_id`, `status`, `activated_at`, `decided_at`, `comment` (2NF). **`delegation_id → approver_id, decided_by_id`** (vekâletle karar verilen satırlarda; bkz. §5.2) | 2NF; 3NF/BCNF'den bilinçli sapma |
| `approval_delegation` | `delegation_id`; (`delegator_id`, `start_date`) | her aday anahtar → `delegate_id`, `end_date`, `request_type`, `reason`. İkinci anahtar `EXCLUDE (delegator_id, daterange(start, end, '[]'))` kısıtından *türer*: aynı vekâlet verenin aynı başlangıç günü olan iki vekâleti çakışacağı için reddedilir | BCNF |

### 3.3 Kaynaklar (9)

| Tablo | K | FD | NF |
|---|---|---|---|
| `leave_type` | `leave_type_id`; `name` | her aday anahtar → `annual_quota`, `is_paid` | BCNF |
| `leave_balance` | (`employee_id`, `leave_type_id`, `year`) | K → `entitled_days`, `used_days`. `leave_type_id → entitled_days` **yok** (hak kıdeme göre kişiye özel). `used_days` türetilmiş bir toplamdır, bkz. §4 | BCNF |
| `expense_category` | `category_id`; `name` | her aday anahtar → `max_per_item` | BCNF |
| `reimbursement_payment` | `payment_id`; `request_id` (UNIQUE) | her aday anahtar → * (`amount_try` ödeme anındaki TL toplamıdır, bkz. §4) | BCNF |
| `currency` | `currency_code` | `currency_code → name, symbol` | BCNF |
| `exchange_rate` | (`currency_code`, `rate_date`) | K → `rate_to_try` | BCNF |
| `vehicle` | `vehicle_id`; `plate` | her aday anahtar → * | BCNF |
| `software_product` | `product_id`; (`vendor`, `name`) | iki aday anahtar da → `license_model`, `monthly_cost` ve birbirini. `vendor → license_model` **yok** (aynı üreticinin farklı lisans modelleri olur) | BCNF |
| `software_license` | `license_id` | `license_id → *`. `product_id → unit_monthly_cost` **yok**: bu, atama anındaki fiyattır, katalog fiyatı zamanla değişir. Koltuk satırları hakkında bkz. §5.4 | BCNF |

### 3.4 Yemekhane (7)

| Tablo | K | FD | NF |
|---|---|---|---|
| `cafeteria` | `cafeteria_id` | `cafeteria_id → name, location` (ad tekil değildir) | BCNF |
| `dish` | `dish_id`; `name` | her aday anahtar → `category`, `calories`, `is_vegetarian` | BCNF |
| `allergen` | `allergen_id`; `name` | her aday anahtar → diğeri | BCNF |
| `dish_allergen` | (`dish_id`, `allergen_id`) | önemsiz | BCNF |
| `daily_menu` | `menu_id`; (`cafeteria_id`, `menu_date`, `meal_period`) | her aday anahtar → diğerleri | BCNF |
| `menu_item` | (`menu_id`, `dish_id`) | önemsiz | BCNF |
| `meal_rating` | (`employee_id`, `menu_id`, `dish_id`) | K → `rating`, `comment`, `rated_at` (2NF) | BCNF |

### 3.5 Fiş dosyaları ve BEM Asistan (6)

| Tablo | K | FD | NF |
|---|---|---|---|
| `receipt_file` | `file_id`; (`request_id`, `item_no`). `sha256` yalnızca `is_active` satırlarda tekildir (kısmi UNIQUE indeks), aday anahtar değildir | her aday anahtar → *. Fiziksel olarak **`sha256 → size_bytes, mime_type`** de geçerlidir (aynı bayt dizisi aynı boyuttadır), bkz. §5.3 | BCNF (bildirimli kısıtlara göre); §5.3 notu |
| `policy_document` | `doc_id`; (`title`, `version`) | her aday anahtar → `category`, `effective_date`, `storage_path`, `uploaded_by`, `is_active` | BCNF |
| `policy_chunk` | (`doc_id`, `chunk_no`) | K → `content`, `embedding` (2NF). Fiziksel olarak `content → embedding` (aynı metin aynı modelde aynı vektörü verir), bkz. §4 | BCNF (bildirimli kısıtlara göre); §4 notu |
| `chat_session` | `session_id` | `session_id → employee_id, started_at, last_message_at` (`last_message_at` türetilmiştir, bkz. §4) | BCNF |
| `chat_message` | `message_id` | `message_id → *`. `intent` içerikten türetilen bir etikettir, FD değildir | BCNF |
| `chat_message_source` | (`message_id`, `doc_id`, `chunk_no`) | önemsiz | BCNF |

### 3.6 İzlenebilirlik (2)

| Tablo | K | FD | NF |
|---|---|---|---|
| `notification` | `notification_id` | `notification_id → *` | BCNF |
| `audit_log` | `log_id` | `log_id → *`. `entity_name`, `entity_id` bilerek yabancı anahtar değildir: kayıt, varlık silinse de yaşamalıdır | BCNF |

**Özet.** 41 tablonun hepsi 2NF'dedir. 34 tablo her açıdan BCNF'dir. 7 tabloda belgelenmiş istisna vardır:
4 alt tür tablosu (§5.1), `approval_step` (§5.2), `receipt_file` (§5.3) ve `policy_chunk` (§4). `software_license` için
uygulama düzeyinde bir tekrar notu vardır (§5.4). Bunların hiçbiri bir ekleme/güncelleme/silme anomalisine yol açmaz;
gerekçeleri aşağıdadır.

## 4. Bilinçli denormalizasyon ve türetilmiş değerler

Hiçbiri tablo içi FD ihlali değildir; hepsi başka tablolardaki verinin kopyası ya da özetidir. Tutarlılığı nasıl sağlandığı yanındadır.

| Alan | Ne türetiliyor | Neden saklanıyor | Tutarlılık güvencesi |
|---|---|---|---|
| `leave_balance.used_days` | onaylı izinlerin gün toplamı | Her izin gönderiminde bakiyeyi toplamak yerine tek satır okunur. Ayrıca −5 sınırı `CHECK` ile korunabilir | `workdesk_apply_request_effect` bakiye satırını `FOR UPDATE` ile kilitler; `balance_applied` aynı onayın iki kez işlenmesini engeller; `db/tests/concurrency.sh` eşzamanlı onayı sınar |
| `leave_request.balance_applied` | "bu izin bakiyeye işlendi mi" (≈ `status = 'APPROVED'`) | Aynı onayın bakiyeyi ikinci kez düşmesini tek bir koşulla engeller (idempotency) | Yalnızca fonksiyon değiştirir; `db/checks.sql`: `balance_applied` yalnız APPROVED izinde TRUE |
| `vehicle_request.is_active`, `receipt_file.is_active` | talebin durumu (`REJECTED`/`CANCELLED` değil) | PostgreSQL'de `EXCLUDE` ve kısmi UNIQUE koşulu başka tabloya bakamaz; "aktif rezervasyon çakışmasın", "aktif fiş tekil olsun" kuralları ancak aynı satırdaki bir bayrakla ifade edilebilir | Fiş: `trg_request_release_receipts` tetikleyicisi; araç: backend iptal/ret anında; `db/checks.sql` ikisini de denetler |
| `reimbursement_payment.amount_try` | kalemlerin TL toplamı | Ödeme anındaki tutar bir *belgedir*: sonradan kur düzeltilse de ödenen tutar değişmemelidir | `db/checks.sql`: tutar, kalemlerin TL toplamına eşit (kuruş) |
| `software_license.unit_monthly_cost` | ürünün atama anındaki aylık fiyatı | Tarihsel maliyet (Q3, `v_project_license_cost`) ürün fiyatı değişse de bozulmamalı | Yalnızca `workdesk_apply_request_effect` yazar |
| `chat_session.last_message_at` | son mesajın zamanı | Konuşma listesini sıralamak için mesaj tablosunu taramak gerekmez | Her mesajla aynı transaction'da güncellenir |
| `policy_chunk.embedding` | `content`'ten modelle üretilir | Sorgu anında yeniden hesaplamak dakikalar sürer; HNSW indeksi bu değerlere dayanır | Yükleme transaction'ı: tüm parçalar ve vektörler birlikte yazılır, biri başarısızsa hiçbiri yazılmaz |
| `leave_request.day_count` | (`start_date`, `end_date`) aralığının gün sayısı | Resmî tatil/iş günü takvimi tutulmaz; çalışan hafta sonlarını düşebilsin | `CHECK day_count > 0`; backend `day_count ≤ takvim günü` denetler |

**Hiç saklanmayanlar (view ile hesaplanır):** masraf talebinin toplamı (`v_expense_request_total`), kalemin TL karşılığı
(`v_expense_item_try`, LATERAL ile en yakın önceki kur), kalan izin günü (`v_leave_balance_remaining`). Bunlar saklansaydı
her kur ya da kalem değişikliğinde güncelleme anomalisi doğardı.

## 5. Belgelenmiş istisnalar

### 5.1 Dört alt tür tablosundaki sabit `request_type`

`leave_request`, `expense_request`, `vehicle_request` ve `software_request` tablolarında `request_type` her satırda aynı
değeri taşır (`CHECK (request_type = 'LEAVE')` vb.). Bu, `∅ → request_type` bağımlılığıdır; sol taraf (boş küme) süper anahtar
olmadığından katı BCNF tanımına aykırıdır.

**Neden böyle?** Sütun, `FOREIGN KEY (request_id, request_type) REFERENCES request (request_id, request_type)` bileşik
yabancı anahtarının parçasıdır. Bu sayede **veritabanı bildirimsel olarak** şunu garanti eder: bir izin talebi başka türde bir
`request` satırına bağlanamaz ve bir talep iki ayrı alt tablonda bulunamaz (*disjoint* özelleştirme). Sütunu çıkarıp aynı
garantiyi vermek için her alt tabloya bir tetikleyici yazmak gerekirdi; bu, kuralı bildirimsel kısıttan yordamsal koda taşırdı.
Maliyet satır başına birkaç baytlık tekrar, kazanç tür bütünlüğünün kısıtla korunmasıdır. *Her talebin en az bir alt kaydı vardır*
(total) kuralı ise ertelenebilir `ctrg_request_has_subtype` tetikleyicisiyle COMMIT anında denetlenir.

### 5.2 `approval_step`: `delegation_id → approver_id, decided_by_id`

Bir adım vekâletle karara bağlandığında `delegation_id`, `approval_delegation` satırını gösterir. O satırda vekâlet eden
(`delegator_id`) atanan onaylayıcıdır (`approver_id`), vekil (`delegate_id`) kararı fiilen verendir (`decided_by_id`).
Dolayısıyla vekâletli satırlarda `delegation_id`, iki sütunu belirler; `delegation_id` ise `approval_step`'in anahtarı değildir
(bir vekâletle çok adım karara bağlanabilir). Bu yüzden tablo 2NF'dedir ama 3NF/BCNF değildir (yalnız vekâletli satırlarda).

**Neden saklanıyor?** `approver_id` ve `decided_by_id`, vekâlet satırı silinse bile (ON DELETE SET NULL) karar geçmişinin
korunmasını sağlayan bir **anlık görüntüdür**. Q2 (onay darboğazları) ve karar geçmişi doğrudan bu sütunlardan okur,
vekâlet tablosuna birleştirme gerekmez. Tutarlılığı `trg_approval_step_rules` tetikleyicisi zorlar: karar veren talep sahibi
olamaz; kişiye atanan adımı başkası karara bağlıyorsa `delegation_id` geçerli, tarih ve talep türü uyumlu bir vekâlete işaret
etmeli, `delegator_id = approver_id` ve `delegate_id = decided_by_id` olmalıdır. Verilmiş karar değiştirilemez.

### 5.3 `receipt_file`: `sha256 → size_bytes, mime_type`

Aynı bayt dizisinin özeti de boyutu da aynıdır. `sha256` bu tabloda aday anahtar değildir, çünkü tekillik yalnızca aktif
fişler içindir (`CREATE UNIQUE INDEX uq_receipt_sha256_active ... WHERE is_active`); reddedilen/iptal edilen talebin fişi
yeniden kullanılabilsin diye aynı özet birden çok satırda bulunabilir. Bu satırlar yalnızca eski (pasif) kayıtlardır ve aynı
boyutu/türü tekrarlar. Alternatif, ayrı bir `file_content(sha256, size_bytes, mime_type)` tablosu olurdu; bir tablo ve bir
birleştirme eklerken kazancı yalnızca iki küçük sütunun tekrarını önlemek olduğundan tercih edilmedi. Tekrarlanan değerler
dosya yükleme anında backend tarafından tek bir kaynaktan (bayt dizisinin kendisinden) hesaplandığı için çelişme riski yoktur.

### 5.4 `software_license`: koltuk satırları

Onaylanan bir yazılım talebi için `seat_count` kadar lisans satırı açılır (`generate_series`). Aynı talebin satırları
`license_id` dışında aynıdır. Şema bu özdeşliği zorunlu kılmaz (varlık yönetimi tek bir koltuğun `end_date`'ini
kısaltabilir ya da elle lisans ekleyebilir), bu yüzden `request_id → ...` bir FD değildir ve tablo formal olarak BCNF'dedir.
Her koltuğun ayrı iptal edilebilmesi ve ayrı bir çalışana devredilebilmesi için satır başına bir lisans tutulur.
Arayüz aynı talebin özdeş satırlarını "N koltuk" olarak gruplar.

## 6. Ara rapor §4.7'nin yerine geçecek metin

> **Normalizasyon.** Bütün tablolar birinci normal formdadır: çok değerli öznitelikler (masraf kalemleri, alerjenler, kullanıcı
> rolleri) ayrı tablolara alınmıştır. Bileşik anahtarlı tablolarda (örneğin `project_member`, `expense_item`, `approval_step`,
> `leave_balance`, `exchange_rate`, `meal_rating`, `policy_chunk`) hiçbir anahtar dışı öznitelik anahtarın bir parçasına
> bağlı değildir (2NF). Her tablo için aday anahtarlar ve fonksiyonel bağımlılıklar çıkarılmış, 41 tablodan 34'ünün Boyce-Codd
> normal formunda olduğu gösterilmiştir. Kalan yedi tabloda bilinçli ve gerekçeli sapma vardır: dört alt tür tablosundaki
> sabit `request_type` sütunu bileşik yabancı anahtarla *disjoint* özelleştirmeyi bildirimsel olarak korumak içindir;
> `approval_step`'te vekâletli kararlarda `delegation_id` iki sütunu belirler ve bu sütunlar karar geçmişinin anlık görüntüsüdür;
> `receipt_file` ve `policy_chunk`'ta içerikten türeyen değerler (boyut, tür, vektör) saklanır. Ayrıca `leave_balance.used_days`
> gibi türetilmiş değerler performans ve tutarlılık için bilinçli olarak tutulur ve satır kilitleri ile transaction'lar
> tutarlılığı korur. Masraf toplamı ve kalemlerin TL karşılığı ise saklanmaz, view ile hesaplanır.

## 7. Örnek: normalleştirme adımları (masraf formu)

Kâğıt masraf formundan başlayalım:

`MasrafFormu(form_no, çalışan_adı, departman_adı, departman_başkanı, proje_kodu, {kalem_no, kategori_adı, tarih, işyeri, tutar, döviz, kur, fiş_dosyası}, toplam_TL, durum)`

| Adım | Sorun | Çözüm |
|---|---|---|
| **1NF** | `{...}` tekrar eden kalem grubu | Kalemler ayrı tabloya: `expense_item(request_id, item_no, ...)` |
| **2NF** | Kalem tablosunda `kategori_adı` yalnızca `kategori` bilgisine, `kur` yalnızca (`döviz`, `tarih`) çiftine bağlıdır | `kategori_adı` → `expense_category`, `kur` → `exchange_rate(currency_code, rate_date)` |
| **3NF** | Formda `çalışan_adı → departman_adı → departman_başkanı` geçişli bağımlılığı | `employee.dept_id` ve `department(name, head_employee_id)` |
| **BCNF** | `toplam_TL` kalemlerden ve kurdan hesaplanabilir | Saklanmaz; `v_expense_request_total` view'ı |
| **Bilinçli** | Fiş dosyasının özeti (SHA-256) tekrarın önlenmesi için gerekli | `receipt_file`; tekillik yalnız aktif fişler için |
