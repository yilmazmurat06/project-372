# WorkDesk: Tablo Kataloğu (Örnek Verilerle)

> **Not:** Örnek satırlar kısmi bir kesittir. Satırların atıf yaptığı bazı kayıtlar (ör. 412, 233, 150 numaralı çalışanlar, 497120 ve 498870 numaralı talepler) bu belgede listelenmemiştir. Seed veri üretilirken tamamlanacaktır.

Bu belge, [PROJE_PLANI.md](PROJE_PLANI.md) ve [ARA_RAPOR.md](ARA_RAPOR.md) içindeki tasarıma göre veritabanındaki **tüm tabloları**, kolon başlıklarıyla ve birbiriyle tutarlı örnek satırlarla gösterir. Örnek şirket: **BEM Software Technology**.

![WorkDesk veritabanı şeması](docs/sema.png)

> Görsel [docs/diagram/build_schema.py](docs/diagram/build_schema.py) ile üretilir. Şema değişince betik güncellenip yeniden çalıştırılır, ardından HTML çıktısı headless Chrome ile PNG'ye çevrilir.

## Özet

| Grup | Tablo sayısı |
|------|--------------|
| 1. Organizasyon | 8 |
| 2. Talepler ve onay akışı | 9 |
| 3. Kaynaklar (izin, masraf, döviz, araç, yazılım) | 9 |
| 4. Yemekhane | 7 |
| 5. Fiş dosyaları ve BEM Asistan | 6 |
| 6. İzlenebilirlik | 2 |
| **Toplam** | **41 tablo** |

Ek olarak: **12 view**, **9 veritabanı rolü**, **18 indeks** (15'i `schema.sql`, 1'i `integrity.sql`, 2'si `indexes_analytics.sql`; PK ve tablo düzeyindeki UNIQUE/EXCLUDE indeksleri hariç).

### Tablo türlerine göre dağılım

| Tür | Adet | Tablolar |
|-----|------|----------|
| Güçlü varlık (strong entity) | 25 | department, job_title, employee, app_role, project, request, approval_rule, approval_delegation, leave_type, expense_category, reimbursement_payment, currency, vehicle, software_product, software_license, cafeteria, dish, allergen, daily_menu, receipt_file, policy_document, chat_session, chat_message, notification, audit_log |
| Alt sınıf (subclass, PK = FK) | 5 | user_account*, leave_request, expense_request, vehicle_request, software_request |
| Zayıf varlık (weak entity) | 3 | expense_item, approval_step, policy_chunk |
| İlişki tablosu (M:N / ternary) | 6 | employee_role, project_member, dish_allergen, menu_item, meal_rating, chat_message_source |
| Zamana bağlı nitelik tablosu | 2 | leave_balance, exchange_rate |

\* `user_account` aslında `employee` ile 1:1 bir uzantıdır, alt sınıf gibi eşlenmiştir.

### Büyük tablolar (250.000+ satır şartı)

| Tablo | Hedef satır |
|-------|-------------|
| audit_log | ~1.000.000 |
| notification | ~800.000 |
| approval_step | ~650.000 |
| request (+ alt türler) | ~300.000 |
| meal_rating | ~300.000 |
| chat_message | ~300.000 |
| expense_item / receipt_file | ~250.000 |

---

## 1. Organizasyon (8 tablo)

### 1.1 `department`
| dept_id (PK) | name | parent_dept_id (FK) | head_employee_id (FK) |
|---|---|---|---|
| 1 | Engineering | NULL | 101 |
| 2 | Backend Platform | 1 | 205 |
| 3 | Finance | NULL | 310 |
| 4 | Information Technology | NULL | 412 |

### 1.2 `job_title`
| job_title_id (PK) | name | level |
|---|---|---|
| 1 | Software Engineer | 3 |
| 2 | Team Lead | 5 |
| 3 | Head of Engineering | 8 |
| 4 | Finance Specialist | 4 |

### 1.3 `employee`
| employee_id (PK) | first_name | last_name | email (UQ) | phone | hire_date | dept_id (FK) | manager_id (FK) | job_title_id (FK) | employment_type | is_active |
|---|---|---|---|---|---|---|---|---|---|---|
| 101 | Ayşe | Demir | ayse.demir@bem.com.tr | 0532… | 2015-03-01 | 1 | NULL | 3 | FULL_TIME | true |
| 205 | Kerem | Aydın | kerem.aydin@bem.com.tr | 0533… | 2018-09-10 | 2 | 101 | 2 | FULL_TIME | true |
| 1042 | Mert | Kaya | mert.kaya@bem.com.tr | 0544… | 2023-02-06 | 2 | 205 | 1 | FULL_TIME | true |
| 310 | Selin | Öztürk | selin.ozturk@bem.com.tr | 0555… | 2019-05-20 | 3 | NULL | 4 | FULL_TIME | true |

### 1.4 `user_account`
| employee_id (PK, FK) | username (UQ) | password_hash | last_login_at |
|---|---|---|---|
| 1042 | mert.kaya | $2b$12$… | 2026-10-14 09:12 |
| 205 | kerem.aydin | $2b$12$… | 2026-10-14 08:47 |

### 1.5 `app_role`
| role_id (PK) | code (UQ) |
|---|---|
| 1 | EMPLOYEE |
| 2 | PROJECT_LEAD |
| 3 | DEPT_HEAD |
| 4 | HR |
| 5 | FINANCE |
| 6 | CAFETERIA |
| 7 | ADMIN |

### 1.6 `employee_role` (M:N)
| employee_id (PK, FK) | role_id (PK, FK) |
|---|---|
| 1042 | 1 |
| 205 | 1 |
| 205 | 2 |
| 101 | 3 |
| 310 | 5 |

### 1.7 `project`
| project_id (PK) | code (UQ) | name | dept_id (FK) | lead_employee_id (FK) | start_date | end_date | status |
|---|---|---|---|---|---|---|---|
| 11 | PAY-API | Payment Gateway API | 2 | 205 | 2025-01-15 | NULL | ACTIVE |
| 12 | MOB-APP | BEM Mobile App | 1 | 101 | 2024-06-01 | NULL | ACTIVE |

### 1.8 `project_member` (M:N, nitelikli)
| project_id (PK, FK) | employee_id (PK, FK) | joined_at (PK) | left_at | role_in_project |
|---|---|---|---|---|
| 11 | 1042 | 2025-01-15 | NULL | Backend Developer |
| 11 | 205 | 2025-01-15 | NULL | Tech Lead |

---

## 2. Talepler ve Onay Akışı (9 tablo)

### 2.1 `request` (superclass)
> UQ (request_id, request_type). Her talep türü tek bir alt tablo ile eşleşir; alt tablolar `request_type` değerini sabit tutar ve (request_id, request_type) ile bu tabloya bağlanır.

| request_id (PK) | requester_id (FK) | project_id (FK) | request_type | title | description | priority | status | created_at | updated_at | closed_at |
|---|---|---|---|---|---|---|---|---|---|---|
| 500001 | 1042 | 11 | SOFTWARE | IntelliJ IDEA Ultimate | Spring profili için | NORMAL | PENDING | 2026-10-13 10:02 | 2026-10-13 10:02 | NULL |
| 500002 | 1042 | 11 | EXPENSE | Müşteri ziyareti yemek | Berlin, 2 kişi | NORMAL | PENDING | 2026-10-14 09:30 | 2026-10-14 09:30 | NULL |
| 500003 | 1042 | 11 | LEAVE | Yıllık izin | | NORMAL | APPROVED | 2026-10-01 14:00 | 2026-10-03 11:20 | 2026-10-03 11:20 |
| 500004 | 205 | 11 | VEHICLE | Müşteri ziyareti (Ankara OSB) | | HIGH | PENDING | 2026-10-14 08:55 | 2026-10-14 08:55 | NULL |

### 2.2 `leave_request` (subclass)
| request_id (PK, FK) | request_type (FK, = LEAVE) | leave_type_id (FK) | start_date | end_date | day_count | balance_applied |
|---|---|---|---|---|---|---|
| 500003 | LEAVE | 1 | 2026-10-20 | 2026-10-24 | 5 | true |

### 2.3 `expense_request` (subclass)
| request_id (PK, FK) | request_type (FK, = EXPENSE) | business_purpose | trip_start | trip_end |
|---|---|---|---|---|
| 500002 | EXPENSE | Berlin müşteri toplantısı | 2026-10-08 | 2026-10-10 |

### 2.4 `expense_item` (weak)
| request_id (PK, FK) | item_no (PK) | category_id (FK) | spent_on | merchant | amount | currency_code (FK) | description |
|---|---|---|---|---|---|---|---|
| 500002 | 1 | 1 | 2026-10-08 | Café Einstein | 64.50 | EUR | Akşam yemeği |
| 500002 | 2 | 2 | 2026-10-09 | Uber | 23.00 | EUR | Otel → ofis |
| 500002 | 3 | 2 | 2026-10-10 | İstanbul Havalimanı Otopark | 850.00 | TRY | Otopark |

### 2.5 `vehicle_request` (subclass)
| request_id (PK, FK) | request_type (FK, = VEHICLE) | vehicle_id (FK) | start_at | end_at | destination | purpose | is_active |
|---|---|---|---|---|---|---|---|
| 500004 | VEHICLE | NULL | 2026-10-16 09:00 | 2026-10-16 18:00 | Ankara OSB | Müşteri demosu | true |

### 2.6 `software_request` (subclass)
| request_id (PK, FK) | request_type (FK, = SOFTWARE) | product_id (FK) | seat_count | duration_months | justification |
|---|---|---|---|---|---|
| 500001 | SOFTWARE | 1 | 1 | 12 | Spring ve veritabanı araçları gerekiyor |

### 2.7 `approval_rule`
| rule_id (PK) | request_type | step_no | approver_kind | min_amount |
|---|---|---|---|---|
| 1 | LEAVE | 1 | PROJECT_LEAD | NULL |
| 2 | LEAVE | 2 | DEPT_HEAD | NULL |
| 3 | EXPENSE | 1 | PROJECT_LEAD | NULL |
| 4 | EXPENSE | 2 | FINANCE | NULL |
| 5 | EXPENSE | 3 | DEPT_HEAD | 5000.00 *(örnek eşik)* |
| 6 | SOFTWARE | 1 | PROJECT_LEAD | NULL |
| 7 | SOFTWARE | 2 | ADMIN | NULL |
| 8 | SOFTWARE | 3 | DEPT_HEAD | 1000.00 *(örnek eşik, aylık maliyet)* |
| 9 | VEHICLE | 1 | PROJECT_LEAD | NULL |
| 10 | VEHICLE | 2 | ADMIN | NULL |

> PROJECT_LEAD ve DEPT_HEAD adımları kişiye (`approver_id`), HR / FINANCE / ADMIN adımları role (`approver_role_id`) atanır.

### 2.8 `approval_step` (weak)
| request_id (PK, FK) | step_no (PK) | approver_id (FK) | approver_role_id (FK) | decided_by_id (FK) | delegation_id (FK) | status | activated_at | decided_at | comment |
|---|---|---|---|---|---|---|---|---|---|
| 500003 | 1 | 205 | NULL | 205 | NULL | APPROVED | 2026-10-01 14:00 | 2026-10-02 09:10 | Uygun |
| 500003 | 2 | 101 | NULL | 233 | 7 | APPROVED | 2026-10-02 09:10 | 2026-10-03 11:20 | Vekâleten onaylandı |
| 500001 | 1 | 205 | NULL | NULL | NULL | PENDING | 2026-10-13 10:02 | NULL | NULL |
| 500001 | 2 | NULL | 7 (ADMIN) | NULL | NULL | WAITING | NULL | NULL | NULL |
| 500004 | 1 | 101 | NULL | NULL | NULL | PENDING | 2026-10-14 08:55 | NULL | NULL |
| 500004 | 2 | NULL | 7 (ADMIN) | NULL | NULL | WAITING | NULL | NULL | NULL |

> Her satırda `approver_id` ile `approver_role_id` değerlerinden tam biri doludur.
> 500004'ü açan 205, aynı zamanda 11 numaralı projenin lideridir. Kendi talebini onaylayamayacağı için 1. adım onun yöneticisi 101'e atanmıştır.

> 500003'ün 2. adımında atanan kişi 101 (Ayşe Demir) olarak kalır; o gün 7 numaralı vekâlet geçerli olduğu için kararı 233 vermiş ve kullanılan vekâlet `delegation_id` ile kaydedilmiştir.

### 2.9 `approval_delegation`
| delegation_id (PK) | delegator_id (FK) | delegate_id (FK) | start_date | end_date | request_type | reason |
|---|---|---|---|---|---|---|
| 7 | 101 | 233 | 2026-10-01 | 2026-10-05 | NULL | Yurt dışı konferans |

---

## 3. Kaynaklar (9 tablo)

### 3.1 `leave_type`
| leave_type_id (PK) | name (UQ) | annual_quota | is_paid |
|---|---|---|---|
| 1 | Yıllık İzin | 14 | true |
| 2 | Mazeret İzni | 3 | true |
| 3 | Ücretsiz İzin | 0 | false |

### 3.2 `leave_balance`
| employee_id (PK, FK) | leave_type_id (PK, FK) | year (PK) | entitled_days | used_days |
|---|---|---|---|---|
| 1042 | 1 | 2026 | 14 | 9 |
| 1042 | 2 | 2026 | 3 | 0 |

> Kalan bakiye (`entitled_days − used_days`) en az −5 olabilir (avans izin; CHECK `used_days ≤ entitled_days + 5`). Onay bu sınırı aşacaksa reddedilir.

### 3.3 `expense_category`
| category_id (PK) | name (UQ) | max_per_item |
|---|---|---|
| 1 | Yemek | 2500.00 |
| 2 | Ulaşım | 5000.00 |
| 3 | Konaklama | 10000.00 |

### 3.4 `reimbursement_payment`
| payment_id (PK) | request_id (FK, UQ) | amount_try | paid_at | paid_by (FK) | bank_ref |
|---|---|---|---|---|---|
| 9001 | 498870 | 3240.75 | 2026-10-11 15:00 | 310 | TR-EFT-88412 |

### 3.5 `currency`
| currency_code (PK) | name | symbol |
|---|---|---|
| TRY | Türk Lirası | ₺ |
| EUR | Euro | € |
| USD | ABD Doları | $ |
| GBP | İngiliz Sterlini | £ |

### 3.6 `exchange_rate`
| currency_code (PK, FK) | rate_date (PK) | rate_to_try |
|---|---|---|
| EUR | 2026-10-08 | 39.412300 |
| EUR | 2026-10-09 | 39.455100 |
| USD | 2026-10-08 | 35.980000 |

### 3.7 `vehicle`
| vehicle_id (PK) | plate (UQ) | brand | model | seats | status |
|---|---|---|---|---|---|
| 1 | 06 BEM 101 | Renault | Megane | 5 | AVAILABLE |
| 2 | 06 BEM 102 | Ford | Tourneo | 8 | MAINTENANCE |

### 3.8 `software_product`
| product_id (PK) | vendor | name | license_model | monthly_cost |
|---|---|---|---|---|
| 1 | JetBrains | IntelliJ IDEA Ultimate | PER_SEAT | 950.00 |
| 2 | GitHub | Copilot Business | PER_SEAT | 720.00 |
| 3 | Figma | Figma Professional | PER_SEAT | 560.00 |

### 3.9 `software_license`
| license_id (PK) | product_id (FK) | employee_id (FK) | request_id (FK) | start_date | end_date | unit_monthly_cost |
|---|---|---|---|---|---|---|
| 3301 | 2 | 1042 | 497120 | 2026-03-01 | 2027-02-28 | 560.00 |

---

## 4. Yemekhane (7 tablo)

### 4.1 `cafeteria`
| cafeteria_id (PK) | name | location |
|---|---|---|
| 1 | Merkez Yemekhane | Ankara, Kat -1 |
| 2 | Teknopark Yemekhane | ODTÜ Teknokent |

### 4.2 `dish`
| dish_id (PK) | name (UQ) | category | calories | is_vegetarian |
|---|---|---|---|---|
| 1 | Mercimek Çorbası | Çorba | 180 | true |
| 2 | Izgara Köfte | Ana Yemek | 520 | false |
| 3 | Sebzeli Bulgur Pilavı | Yardımcı | 310 | true |
| 4 | Sütlaç | Tatlı | 260 | true |

### 4.3 `allergen`
| allergen_id (PK) | name (UQ) |
|---|---|
| 1 | Gluten |
| 2 | Süt |
| 3 | Yumurta |

### 4.4 `dish_allergen` (M:N)
| dish_id (PK, FK) | allergen_id (PK, FK) |
|---|---|
| 2 | 1 |
| 2 | 3 |
| 4 | 2 |

### 4.5 `daily_menu`
| menu_id (PK) | cafeteria_id (FK) | menu_date | meal_period |
|---|---|---|---|
| 7001 | 1 | 2026-10-14 | LUNCH |
| 7002 | 1 | 2026-10-14 | DINNER |

### 4.6 `menu_item` (M:N)
| menu_id (PK, FK) | dish_id (PK, FK) |
|---|---|
| 7001 | 1 |
| 7001 | 2 |
| 7001 | 3 |
| 7001 | 4 |

### 4.7 `meal_rating` (ternary)
| employee_id (PK, FK) | menu_id (PK, FK) | dish_id (PK, FK) | rating | comment | rated_at |
|---|---|---|---|---|---|
| 1042 | 7001 | 2 | 4 | Köfte iyiydi | 2026-10-14 12:45 |
| 205 | 7001 | 4 | 5 | | 2026-10-14 12:50 |

---

## 5. Fiş Dosyaları ve BEM Asistan (6 tablo)

### 5.1 `receipt_file`
| file_id (PK) | request_id, item_no (FK, UQ) | storage_path | mime_type | size_bytes | sha256 (aktifte UQ) | is_active | uploaded_at |
|---|---|---|---|---|---|---|---|
| 80001 | 500002, 1 | receipts/2026/10/80001.jpg | image/jpeg | 412330 | 9f2c…e1 | TRUE | 2026-10-14 09:29 |
| 80002 | 500002, 2 | receipts/2026/10/80002.png | image/png | 198004 | 47ab…0c | TRUE | 2026-10-14 09:29 |
| 80003 | 500002, 3 | receipts/2026/10/80003.jpg | image/jpeg | 356120 | c1d9…7f | TRUE | 2026-10-14 09:30 |

`sha256` yalnız `is_active` kayıtlarda tekildir (kısmi UNIQUE indeks). Talep reddedilince veya iptal edilince tetikleyici `is_active = FALSE` yapar; çalışan aynı fişle yeniden başvurabilir, onaylı/ödenmiş/bekleyen fiş ikinci kez kullanılamaz.

### 5.2 `policy_document`
| doc_id (PK) | title | category | version | effective_date | storage_path | uploaded_by (FK) | is_active |
|---|---|---|---|---|---|---|---|
| 1 | Masraf ve Seyahat Yönetmeliği | Finans | 2.1 | 2026-01-01 | policies/masraf_v2.1.pdf | 310 | true |
| 2 | İzin Yönetmeliği | İK | 1.4 | 2025-07-01 | policies/izin_v1.4.pdf | 150 | true |

### 5.3 `policy_chunk` (weak)
| doc_id (PK, FK) | chunk_no (PK) | content | embedding |
|---|---|---|---|
| 1 | 7 | "Yurt dışı görevlerde kişi başı yemek gideri günlük 60 EUR'yu aşamaz…" | [0.021, -0.113, …] |
| 2 | 3 | "Yıllık izin hakkı, kıdemi 1–5 yıl arası çalışanlar için 14 iş günüdür…" | [0.087, 0.004, …] |

### 5.4 `chat_session`
| session_id (PK) | employee_id (FK) | started_at | last_message_at |
|---|---|---|---|
| 42001 | 1042 | 2026-10-14 11:58 | 2026-10-14 12:01 |

### 5.5 `chat_message`
| message_id (PK) | session_id (FK) | sender | content | intent | latency_ms | created_at |
|---|---|---|---|---|---|---|
| 1 | 42001 | USER | Bugün öğlen yemekte ne var? | NULL | NULL | 11:58:10 |
| 2 | 42001 | ASSISTANT | Merkez Yemekhane'de mercimek çorbası, ızgara köfte, bulgur pilavı ve sütlaç var. | MENU | 640 | 11:58:11 |
| 3 | 42001 | USER | Yurt dışında yemek limiti ne kadar? | NULL | NULL | 12:00:40 |
| 4 | 42001 | ASSISTANT | Kişi başı günlük 60 EUR. (Masraf ve Seyahat Yönetmeliği v2.1) | POLICY | 1820 | 12:00:42 |

### 5.6 `chat_message_source` (M:N)
| message_id (PK, FK) | doc_id (PK) | chunk_no (PK) |
|---|---|---|
| 4 | 1 | 7 |

---

## 6. İzlenebilirlik (2 tablo)

### 6.1 `notification`
| notification_id (PK) | recipient_id (FK) | request_id (FK) | message | is_read | created_at |
|---|---|---|---|---|---|
| 900001 | 205 | 500001 | Mert Kaya yeni bir yazılım talebi oluşturdu | false | 2026-10-13 10:02 |
| 900002 | 1042 | 500003 | İzin talebiniz onaylandı | true | 2026-10-03 11:20 |

### 6.2 `audit_log`
| log_id (PK) | actor_id (FK) | entity_name | entity_id | action | old_value | new_value | created_at |
|---|---|---|---|---|---|---|---|
| 1200001 | 233 | approval_step | 500003/2 | UPDATE | status=PENDING | status=APPROVED | 2026-10-03 11:20 |
| 1200002 | 233 | leave_balance | 1042/1/2026 | UPDATE | used_days=4 | used_days=9 | 2026-10-03 11:20 |

---

## 7. View'lar (12)

| View | Ne gösterir |
|------|-------------|
| v_request_overview | Talep + talep eden + departman + proje + mevcut adım |
| v_my_pending_approvals | Onaylayıcıya göre bekleyen adımlar (kişi, rol ve vekâlet) |
| v_expense_request_total | Masraf talebi başına TL toplam |
| v_expense_item_try | Her kalemin TL karşılığı (kur ile) |
| v_active_delegations | Bugün geçerli vekâletler |
| v_leave_balance_remaining | Kalan izin günleri |
| v_today_menu | Bugünün menüsü, alerjenler, ortalama puan |
| v_department_monthly_spend | Departman bazlı aylık harcama |
| v_chatbot_menu | Asistanın okuyabildiği menü verisi |
| v_chatbot_policy | Asistanın okuyabildiği aktif mevzuat parçaları |
| v_department_approval_duration | Departman × talep türü bazında onay süreleri (son 12 ay; adım sırası geldiği andan karara) |
| v_project_license_cost | Projeye göre lisans maliyeti (atama anındaki birim fiyat × talep edilen süre) |

## 8. Veritabanı Rolleri (9)

`workdesk_admin`, `workdesk_app`, `workdesk_hr`, `workdesk_finance`, `workdesk_assets`, `workdesk_cafeteria`, `workdesk_management`, `workdesk_reporting`, `workdesk_chatbot`

7 uygulama rolü `app_role` içinde, çalışan atamaları `employee_role` içinde tutulur. PostgreSQL rolleri bu tablonun satırları değildir; servis işlemlerinin erişimini sınırlar. Kullanıcı rolüyle bire bir eşleşmezler. `workdesk_admin` yalnızca kurulum/migration içindir; uygulama ADMIN rolü yönetim işlemlerinde `workdesk_management` kullanır.

Havuzlar, izin matrisi ve kayıt bazlı kontroller: [Yetkilendirme Modeli](YETKILENDIRME_MODELI.md). Bu değişiklik iş tablosu eklemez; toplam 41 tablo korunur.
