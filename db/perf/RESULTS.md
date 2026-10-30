# WorkDesk — İndeksli / indekssiz sorgu performansı

- Üretim: `db/perf/run_explain.sh` (2026-10-30 18:22)
- Ortam: PostgreSQL 16.14 (Debian 16.14-1.pgdg12+1) on aarch64-unknown-linux-gnu; Docker Desktop (macOS), varsayılan `shared_buffers`, tek bağlantı
- Veri: `db/perf/gen_perf_data.sql` (scale=1). Büyük tablolar: audit_log 971,931, notification 800,000, approval_step 615,073, meal_rating 308,374, chat_message 300,000, request 300,000, expense_item 266,229, receipt_file 259,378, expense_request 137,723, reimbursement_payment 105,568
- Yöntem: her sorgu önce indeks yokken, sonra indeks varken `EXPLAIN (ANALYZE, BUFFERS)` ile 5 kez çalıştırıldı; ilk çalıştırma önbelleği ısıttığı için atıldı, **kalan 4'ün medyanı** (ms) alındı. Her ölçümden önce `ANALYZE`.
- Şemadaki indeks sayısı ölçüm öncesi/sonrası: 79 / 79 (şema indeksleri yerine konur, aday indeksler kaldırılır).

### A. Şema indeksleri
| İndeks / sorgu | İndekssiz (ms) | İndeksli (ms) | Hızlanma | İndeks boyutu | Plan (indekssiz) | Plan (indeksli) |
|---|---:|---:|---:|---:|---|---|
| idx_request_requester: "Taleplerim" (son 50 talep) | 6.178 | 0.011 | 561.6x | 9256 kB | Seq Scan on request | Index Scan (idx_request_requester) on request |
| idx_request_status_type: durum + tür filtresi | 7.009 | 0.082 | 85.5x | 2104 kB | Seq Scan on request | Index Only Scan (idx_request_status_type) on request |
| idx_step_pending_person (kısmi): "Onayımı bekleyenler" (kişiye atanan) | 0.435 | 0.025 | 17.4x | 48 kB | Index Scan (request_request_id_request_type_key) on request; Index Scan (uq_step_one_pending) on approval_step | Bitmap Heap Scan on approval_step; Bitmap Index Scan (idx_step_pending_person); Index Scan (request_request_id_request_type_key) on request |
| idx_step_pending_role (kısmi): "Onayımı bekleyenler" (role atanan) | 0.964 | 0.960 | 1.0x | 40 kB | Index Scan (request_pkey) on request; Index Scan (uq_step_one_pending) on approval_step | Index Scan (request_pkey) on request; Index Scan (uq_step_one_pending) on approval_step |
| idx_expense_item_cat: kategori bazlı harcama (Konaklama) | 5.243 | 3.737 | 1.4x | 1832 kB | Seq Scan on expense_item | Bitmap Heap Scan on expense_item; Bitmap Index Scan (idx_expense_item_cat) |
| idx_expense_item_cat: nadir kategori (Eğitim) | 4.432 | 1.710 | 2.6x | 1832 kB | Seq Scan on expense_item | Bitmap Heap Scan on expense_item; Bitmap Index Scan (idx_expense_item_cat) |
| idx_audit_created_brin (BRIN): son 7 günün denetim kayıtları | 24.131 | 1.031 | 23.4x | 24 kB | Seq Scan on audit_log | Bitmap Heap Scan on audit_log; Bitmap Index Scan (idx_audit_created_brin) |
| idx_daily_menu_date: bugünün menüsü | 0.126 | 0.002 | 63.0x | 88 kB | Seq Scan on daily_menu | Index Scan (idx_daily_menu_date) on daily_menu |
| idx_notification_recipient: okunmamış son 20 bildirim | 9.086 | 0.007 | 1298.0x | 24 MB | Seq Scan on notification | Bitmap Heap Scan on notification; Bitmap Index Scan (idx_notification_recipient) |
| idx_chat_msg_session: konuşma geçmişi | 5.252 | 0.002 | 2626.0x | 9264 kB | Seq Scan on chat_message | Index Scan (idx_chat_msg_session) on chat_message |
| idx_license_employee: "Lisanslarım" | 1.706 | 0.012 | 142.2x | 680 kB | Seq Scan on software_license | Bitmap Heap Scan on software_license; Bitmap Index Scan (idx_license_employee) |
| idx_employee_dept: departman çalışanları (1.500 satır, küçük tablo) | 0.050 | 0.022 | 2.3x | 32 kB | Seq Scan on employee | Bitmap Heap Scan on employee; Bitmap Index Scan (idx_employee_dept) |
| GiST exclusion (vehicle_request): araç çakışma kontrolü | 1.041 | 0.007 | 148.7x | 1992 kB | Seq Scan on vehicle_request | Bitmap Heap Scan on vehicle_request; Bitmap Index Scan (vehicle_request_vehicle_id_tstzrange_excl) |
| idx_chunk_embedding (HNSW): mevzuat arama, 20.000 parça, ilk 5 komşu | 35.437 | 0.362 | 97.9x | 78 MB | Index Scan (policy_chunk_pkey) on policy_chunk; Seq Scan on policy_chunk; Seq Scan on policy_document | Index Scan (idx_chunk_embedding) on policy_chunk; Index Scan (policy_chunk_pkey) on policy_chunk; Seq Scan on policy_document |

### B. Analitik sorgular için aday indeksler (ölçüm sonrası kaldırılır)
| Sorgu / aday indeks | İndekssiz (ms) | İndeksli (ms) | Hızlanma | İndeks boyutu | Plan (indekssiz) | Plan (indeksli) |
|---|---:|---:|---:|---:|---|---|
| Q1 — expense_item(spent_on) | 109.508 | 93.216 | 1.2x | 1840 kB | Index Scan (exchange_rate_pkey) on exchange_rate; Seq Scan on department; Seq Scan on employee; Seq Scan on expense_category; Seq Scan on expense_item; Seq Scan on expense_request; Seq Scan on request | Bitmap Heap Scan on expense_item; Bitmap Index Scan (idx_expense_item_spent_on); Index Scan (exchange_rate_pkey) on exchange_rate; Seq Scan on department; Seq Scan on employee; Seq Scan on expense_category; Seq Scan on expense_request; Seq Scan on request |
| Q2 — approval_step(decided_at) WHERE decided_at IS NOT NULL | 60.046 | 52.462 | 1.1x | 12 MB | Index Only Scan (request_pkey) on request; Seq Scan on approval_step; Seq Scan on department; Seq Scan on employee | Bitmap Heap Scan on approval_step; Bitmap Index Scan (idx_step_decided_at); Index Only Scan (request_pkey) on request; Seq Scan on department; Seq Scan on employee |
| Q3 — software_license(request_id) + request(project_id) | 48.842 | 49.192 | 1.0x | 1728 kB | Index Scan (department_name_key) on department; Seq Scan on project; Seq Scan on request; Seq Scan on software_license; Seq Scan on software_request | Index Scan (department_name_key) on department; Seq Scan on project; Seq Scan on request; Seq Scan on software_license; Seq Scan on software_request |
| Q4 — leave_request(start_date) WHERE balance_applied | 18.295 | 18.015 | 1.0x | 336 kB | Index Scan (leave_balance_pkey) on leave_balance; Index Scan (request_pkey) on request; Seq Scan on department; Seq Scan on employee; Seq Scan on leave_request | Index Scan (leave_balance_pkey) on leave_balance; Index Scan (request_pkey) on request; Seq Scan on department; Seq Scan on employee; Seq Scan on leave_request |
| Q5 — meal_rating(rated_at) | 21.056 | 2.910 | 7.2x | 6784 kB | Seq Scan on daily_menu; Seq Scan on dish; Seq Scan on meal_rating | Bitmap Heap Scan on meal_rating; Bitmap Index Scan (idx_meal_rating_rated_at); Seq Scan on daily_menu; Seq Scan on dish |
| Q6 — vehicle_request(start_at) WHERE is_active AND vehicle_id IS NOT NULL | 74.304 | 73.267 | 1.0x | 320 kB | Seq Scan on vehicle; Seq Scan on vehicle_request | Seq Scan on vehicle; Seq Scan on vehicle_request |
| Q7 — request(project_id, request_type, status) | 587.521 | 630.183 | 0.9x | 2192 kB | Bitmap Heap Scan on request; Bitmap Index Scan (idx_request_status_type); Index Scan (department_name_key) on department; Seq Scan on project; Seq Scan on request | Index Only Scan (idx_request_project_type_status) on request; Index Scan (department_name_key) on department; Seq Scan on project; Seq Scan on request |
| Q8 — expense_item(currency_code, spent_on) WHERE currency_code <> 'TRY' | 79.879 | 112.022 | 0.7x | 560 kB | Index Scan (exchange_rate_pkey) on exchange_rate; Seq Scan on currency; Seq Scan on expense_item; Seq Scan on expense_request; Seq Scan on request | Bitmap Heap Scan on expense_item; Bitmap Index Scan (idx_expense_item_fx); Index Scan (exchange_rate_pkey) on exchange_rate; Seq Scan on currency; Seq Scan on expense_request; Seq Scan on request |
