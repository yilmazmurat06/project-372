-- EXPLAIN (ANALYZE, BUFFERS) karşılaştırma senaryoları. db/perf/run_explain.sh tarafından çalıştırılır.
-- Bölüm A: schema.sql'deki KALICI indeksler (kaldır -> ölç -> yeniden kur -> ölç; indeks sonunda yerinde kalır).
-- Bölüm B: Q1-Q8 için ADAY indeksler (ölç -> kur -> ölç -> kaldır). Faydalı çıkanlar db/indexes_analytics.sql'e alınır.
\pset tuples_only on
\pset format unaligned

\echo '### A. Şema indeksleri'
\echo '| İndeks / sorgu | İndekssiz (ms) | İndeksli (ms) | Hızlanma | İndeks boyutu | Plan (indekssiz) | Plan (indeksli) |'
\echo '|---|---:|---:|---:|---:|---|---|'
SELECT pg_temp.run_case('idx_request_requester: "Taleplerim" (son 50 talep)',
  $$SELECT request_id, title, status, created_at FROM request WHERE requester_id = 777 ORDER BY created_at DESC LIMIT 50$$,
  'DROP INDEX idx_request_requester', 'CREATE INDEX idx_request_requester ON request (requester_id, created_at DESC)', 'ANALYZE request', 'idx_request_requester', '');
SELECT pg_temp.run_case('idx_request_status_type: durum + tür filtresi',
  $$SELECT count(*) FROM request WHERE status = 'PENDING' AND request_type = 'EXPENSE'$$,
  'DROP INDEX idx_request_status_type', 'CREATE INDEX idx_request_status_type ON request (status, request_type)', 'ANALYZE request', 'idx_request_status_type', '');
SELECT pg_temp.run_case('idx_step_pending_person (kısmi): "Onayımı bekleyenler" (kişiye atanan)',
  $$SELECT r.request_id, r.title, s.step_no FROM approval_step s JOIN request r ON r.request_id = s.request_id WHERE s.approver_id = 21 AND s.status = 'PENDING'$$,
  'DROP INDEX idx_step_pending_person', 'CREATE INDEX idx_step_pending_person ON approval_step (approver_id) WHERE status = ''PENDING''', 'ANALYZE approval_step', 'idx_step_pending_person', '');
SELECT pg_temp.run_case('idx_step_pending_role (kısmi): "Onayımı bekleyenler" (role atanan)',
  $$SELECT r.request_id, r.title, s.step_no FROM approval_step s JOIN request r ON r.request_id = s.request_id WHERE s.approver_role_id = 5 AND s.status = 'PENDING'$$,
  'DROP INDEX idx_step_pending_role', 'CREATE INDEX idx_step_pending_role ON approval_step (approver_role_id) WHERE status = ''PENDING''', 'ANALYZE approval_step', 'idx_step_pending_role', '');
SELECT pg_temp.run_case('idx_expense_item_cat: kategori bazlı harcama (Konaklama)',
  $$SELECT category_id, count(*), sum(amount) FROM expense_item WHERE category_id = 3 GROUP BY category_id$$,
  'DROP INDEX idx_expense_item_cat', 'CREATE INDEX idx_expense_item_cat ON expense_item (category_id)', 'ANALYZE expense_item', 'idx_expense_item_cat', '');
SELECT pg_temp.run_case('idx_expense_item_cat: nadir kategori (Eğitim)',
  $$SELECT category_id, count(*), sum(amount) FROM expense_item WHERE category_id = 4 GROUP BY category_id$$,
  'DROP INDEX idx_expense_item_cat', 'CREATE INDEX idx_expense_item_cat ON expense_item (category_id)', 'ANALYZE expense_item', 'idx_expense_item_cat', '');
SELECT pg_temp.run_case('idx_audit_created_brin (BRIN): son 7 günün denetim kayıtları',
  $$SELECT count(*) FROM audit_log WHERE created_at >= now() - interval '7 days'$$,
  'DROP INDEX idx_audit_created_brin', 'CREATE INDEX idx_audit_created_brin ON audit_log USING BRIN (created_at)', 'ANALYZE audit_log', 'idx_audit_created_brin', '');
SELECT pg_temp.run_case('idx_daily_menu_date: bugünün menüsü',
  $$SELECT m.menu_id, m.cafeteria_id, m.meal_period FROM daily_menu m WHERE m.menu_date = CURRENT_DATE$$,
  'DROP INDEX idx_daily_menu_date', 'CREATE INDEX idx_daily_menu_date ON daily_menu (menu_date)', 'ANALYZE daily_menu', 'idx_daily_menu_date', '');
SELECT pg_temp.run_case('idx_notification_recipient: okunmamış son 20 bildirim',
  $$SELECT notification_id, message, created_at FROM notification WHERE recipient_id = 500 AND is_read = FALSE ORDER BY created_at DESC LIMIT 20$$,
  'DROP INDEX idx_notification_recipient', 'CREATE INDEX idx_notification_recipient ON notification (recipient_id, is_read, created_at DESC)', 'ANALYZE notification', 'idx_notification_recipient', '');
SELECT pg_temp.run_case('idx_chat_msg_session: konuşma geçmişi',
  $$SELECT message_id, sender, content FROM chat_message WHERE session_id = 12345 ORDER BY created_at$$,
  'DROP INDEX idx_chat_msg_session', 'CREATE INDEX idx_chat_msg_session ON chat_message (session_id, created_at)', 'ANALYZE chat_message', 'idx_chat_msg_session', '');
SELECT pg_temp.run_case('idx_license_employee: "Lisanslarım"',
  $$SELECT license_id, product_id, start_date, end_date FROM software_license WHERE employee_id = 900$$,
  'DROP INDEX idx_license_employee', 'CREATE INDEX idx_license_employee ON software_license (employee_id)', 'ANALYZE software_license', 'idx_license_employee', '');
SELECT pg_temp.run_case('idx_employee_dept: departman çalışanları (1.500 satır, küçük tablo)',
  $$SELECT employee_id FROM employee WHERE dept_id = 13$$,
  'DROP INDEX idx_employee_dept', 'CREATE INDEX idx_employee_dept ON employee (dept_id)', 'ANALYZE employee', 'idx_employee_dept', '');
SELECT pg_temp.run_case('GiST exclusion (vehicle_request): araç çakışma kontrolü',
  $$SELECT 1 FROM vehicle_request WHERE vehicle_id = 5 AND is_active AND tstzrange(start_at, end_at) && tstzrange(timestamptz '2026-03-10 09:00+03', timestamptz '2026-03-10 12:00+03')$$,
  'ALTER TABLE vehicle_request DROP CONSTRAINT vehicle_request_vehicle_id_tstzrange_excl',
  'ALTER TABLE vehicle_request ADD CONSTRAINT vehicle_request_vehicle_id_tstzrange_excl EXCLUDE USING gist (vehicle_id WITH =, tstzrange(start_at, end_at) WITH &&) WHERE (is_active AND vehicle_id IS NOT NULL)',
  'ANALYZE vehicle_request', 'vehicle_request_vehicle_id_tstzrange_excl', '');

-- HNSW (pgvector): 20.000 rastgele 768 boyutlu parça, en yakın 5 komşu
INSERT INTO policy_document (title, category, version, effective_date, is_active)
SELECT 'bench-' || d, 'bench', '1', CURRENT_DATE, TRUE FROM generate_series(1, 200) d;
INSERT INTO policy_chunk (doc_id, chunk_no, content, embedding)
SELECT d.doc_id, c, 'bench', (SELECT array_agg(random()::real) FROM generate_series(1, 768) WHERE c > 0 AND d.doc_id > 0)::vector
FROM policy_document d CROSS JOIN generate_series(1, 100) c WHERE d.title LIKE 'bench-%';
ANALYZE policy_chunk;
SELECT pg_temp.run_case('idx_chunk_embedding (HNSW): mevzuat arama, 20.000 parça, ilk 5 komşu',
  $$SELECT doc_id, chunk_no FROM policy_chunk ORDER BY embedding <=> (SELECT embedding FROM policy_chunk WHERE doc_id = (SELECT min(doc_id) FROM policy_document WHERE title LIKE 'bench-%') AND chunk_no = 1) LIMIT 5$$,
  'DROP INDEX idx_chunk_embedding', 'CREATE INDEX idx_chunk_embedding ON policy_chunk USING hnsw (embedding vector_cosine_ops)', 'ANALYZE policy_chunk', 'idx_chunk_embedding', '');
DELETE FROM policy_document WHERE title LIKE 'bench-%';

\echo ''
\echo '### B. Analitik sorgular için aday indeksler (ölçüm sonrası kaldırılır)'
\echo '| Sorgu / aday indeks | İndekssiz (ms) | İndeksli (ms) | Hızlanma | İndeks boyutu | Plan (indekssiz) | Plan (indeksli) |'
\echo '|---|---:|---:|---:|---:|---|---|'
\set q1 `cat @ROOT@/queries/q1_department_spend_above_average.sql`
\set q2 `cat @ROOT@/queries/q2_approval_bottlenecks.sql`
\set q3 `cat @ROOT@/queries/q3_top_license_cost_projects.sql`
\set q4 `cat @ROOT@/queries/q4_leave_heavy_users_cumulative.sql`
\set q5 `cat @ROOT@/queries/q5_dishes_rating_drop.sql`
\set q6 `cat @ROOT@/queries/q6_vehicle_utilization.sql`
\set q7 `cat @ROOT@/queries/q7_never_rejected_slow_requests.sql`
\set q8 `cat @ROOT@/queries/q8_fx_expense_by_quarter.sql`
SELECT pg_temp.run_case('Q1 — expense_item(spent_on)', :'q1', '', 'CREATE INDEX idx_expense_item_spent_on ON expense_item (spent_on)', 'ANALYZE expense_item', 'idx_expense_item_spent_on', 'DROP INDEX idx_expense_item_spent_on');
SELECT pg_temp.run_case('Q2 — approval_step(decided_at) WHERE decided_at IS NOT NULL', :'q2', '', 'CREATE INDEX idx_step_decided_at ON approval_step (decided_at) WHERE decided_at IS NOT NULL', 'ANALYZE approval_step', 'idx_step_decided_at', 'DROP INDEX idx_step_decided_at');
SELECT pg_temp.run_case('Q3 — software_license(request_id) + request(project_id)', :'q3', '', 'CREATE INDEX idx_license_request ON software_license (request_id); CREATE INDEX idx_request_project ON request (project_id)', 'ANALYZE software_license; ANALYZE request', 'idx_license_request', 'DROP INDEX idx_license_request; DROP INDEX idx_request_project');
SELECT pg_temp.run_case('Q4 — leave_request(start_date) WHERE balance_applied', :'q4', '', 'CREATE INDEX idx_leave_request_start ON leave_request (start_date) WHERE balance_applied', 'ANALYZE leave_request', 'idx_leave_request_start', 'DROP INDEX idx_leave_request_start');
SELECT pg_temp.run_case('Q5 — meal_rating(rated_at)', :'q5', '', 'CREATE INDEX idx_meal_rating_rated_at ON meal_rating (rated_at)', 'ANALYZE meal_rating', 'idx_meal_rating_rated_at', 'DROP INDEX idx_meal_rating_rated_at');
SELECT pg_temp.run_case('Q6 — vehicle_request(start_at) WHERE is_active AND vehicle_id IS NOT NULL', :'q6', '', 'CREATE INDEX idx_vehicle_request_start ON vehicle_request (start_at) WHERE is_active AND vehicle_id IS NOT NULL', 'ANALYZE vehicle_request', 'idx_vehicle_request_start', 'DROP INDEX idx_vehicle_request_start');
SELECT pg_temp.run_case('Q7 — request(project_id, request_type, status)', :'q7', '', 'CREATE INDEX idx_request_project_type_status ON request (project_id, request_type, status)', 'ANALYZE request', 'idx_request_project_type_status', 'DROP INDEX idx_request_project_type_status');
SELECT pg_temp.run_case('Q8 — expense_item(currency_code, spent_on) WHERE currency_code <> ''TRY''', :'q8', '', 'CREATE INDEX idx_expense_item_fx ON expense_item (currency_code, spent_on) WHERE currency_code <> ''TRY''', 'ANALYZE expense_item', 'idx_expense_item_fx', 'DROP INDEX idx_expense_item_fx');
