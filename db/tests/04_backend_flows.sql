-- Backend iş akışlarının SQL dizileri (backend/workdesk/workflow.py: submit, decide, cancel, pay), ilgili havuz rolüyle ve
-- bütünlük tetikleyicileri AÇIKKEN baştan sona yeniden oynatılır. Amaç: integrity.sql kuralları backend akışını bozmuyor.
-- Her ifade backend'dekiyle aynı biçimdedir (parametreler literal yazıldı).
\set ON_ERROR_STOP on
\ir _helpers.sql
BEGIN;

-- ===========================================================================
\echo '--- Akış A: masraf (EUR kalemli) taslak -> gönderim -> proje lideri -> finans (rol) -> ödeme'
-- ===========================================================================
SELECT pg_temp.expect_ok('A1 taslak: talep + alt tür + kalemler + fişler', $$
  WITH r AS (INSERT INTO request (request_type, title, description, priority, project_id, requester_id)
             VALUES ('EXPENSE', 'Berlin yemek', NULL, 'NORMAL', 11, 1042) RETURNING request_id)
  INSERT INTO expense_request (request_id, business_purpose, trip_start, trip_end) SELECT request_id, 'Müşteri', CURRENT_DATE - 3, CURRENT_DATE - 1 FROM r;
  INSERT INTO expense_item (request_id, item_no, category_id, spent_on, merchant, amount, currency_code, description)
    SELECT currval(pg_get_serial_sequence('request', 'request_id')), 1, 1, CURRENT_DATE - 2, 'Café', 64.50, 'EUR', NULL;
  INSERT INTO expense_item (request_id, item_no, category_id, spent_on, merchant, amount, currency_code, description)
    SELECT currval(pg_get_serial_sequence('request', 'request_id')), 2, 2, CURRENT_DATE - 1, 'Taksi', 300, 'TRY', NULL;
  INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256)
    SELECT currval(pg_get_serial_sequence('request', 'request_id')), n, 'receipts/flowA' || n || '.jpg', 'image/jpeg', 100, repeat(n::text, 64) FROM generate_series(1, 2) n$$, 'workdesk_app');
SELECT set_config('wd.a', currval(pg_get_serial_sequence('request', 'request_id'))::text, true);

SELECT pg_temp.expect_ok('A2 gönderim: adımlar WAITING, durum PENDING, ilk adım aktif, bildirim, audit', format($$
  INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id) VALUES (%1$s, 1, 205, NULL);
  INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id) VALUES (%1$s, 2, NULL, 5);
  UPDATE request SET status = 'PENDING', updated_at = now() WHERE request_id = %1$s;
  SELECT * FROM approval_step WHERE request_id = %1$s AND status = 'WAITING' ORDER BY step_no LIMIT 1 FOR UPDATE;
  UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = %1$s AND step_no = 1;
  INSERT INTO notification (recipient_id, request_id, message) VALUES (205, %1$s, 'Onayınızı bekleyen yeni bir talep var.');
  INSERT INTO audit_log (actor_id, entity_name, entity_id, action, old_value, new_value) VALUES (1042, 'request', '%1$s', 'UPDATE', '"DRAFT"', '"PENDING"')$$,
  current_setting('wd.a')), 'workdesk_app');

SELECT pg_temp.expect_ok('A3 karar 1 (proje lideri 205) + sonraki adımı aç', format($$
  SELECT * FROM request WHERE request_id = %1$s FOR UPDATE;
  SELECT * FROM approval_step WHERE request_id = %1$s AND status = 'PENDING' FOR UPDATE;
  UPDATE approval_step SET status = 'APPROVED', decided_by_id = 205, delegation_id = NULL, decided_at = now(), comment = 'Uygun' WHERE request_id = %1$s AND step_no = 1;
  SELECT * FROM approval_step WHERE request_id = %1$s AND status = 'WAITING' ORDER BY step_no LIMIT 1 FOR UPDATE;
  UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = %1$s AND step_no = 2;
  UPDATE request SET status = 'PENDING', updated_at = now(), closed_at = CASE WHEN 'PENDING' = 'PENDING' THEN NULL ELSE now() END WHERE request_id = %1$s$$,
  current_setting('wd.a')), 'workdesk_app');

SELECT pg_temp.expect_error('A3b talep sahibi finans adımına karar veremez (rol üyesi olsa bile)', format($$
  UPDATE approval_step SET status = 'APPROVED', decided_by_id = 1042, decided_at = now() WHERE request_id = %1$s AND step_no = 2$$, current_setting('wd.a')), '23514', 'workdesk_app');

SELECT pg_temp.expect_ok('A4 karar 2 (finans rolü üyesi 311) -> talep APPROVED (masrafta kaynak etkisi yok)', format($$
  UPDATE approval_step SET status = 'APPROVED', decided_by_id = 311, delegation_id = NULL, decided_at = now(), comment = 'Uygun' WHERE request_id = %1$s AND step_no = 2;
  UPDATE request SET status = 'APPROVED', updated_at = now(), closed_at = CASE WHEN 'APPROVED' = 'PENDING' THEN NULL ELSE now() END WHERE request_id = %1$s$$,
  current_setting('wd.a')), 'workdesk_app');

SELECT pg_temp.expect_error('A5 ödeme öncesi talep FULFILLED yapılamaz (finans, ödemesiz)', format($$
  UPDATE request SET status = 'FULFILLED', updated_at = now(), closed_at = now() WHERE request_id = %1$s$$, current_setting('wd.a')), '23514', 'workdesk_finance');

SELECT pg_temp.expect_ok('A6 ödeme (finans havuzu): ödeme + FULFILLED + bildirim + audit', format($$
  SELECT * FROM request WHERE request_id = %1$s FOR UPDATE;
  SELECT payment_id FROM reimbursement_payment WHERE request_id = %1$s;
  INSERT INTO reimbursement_payment (request_id, amount_try, paid_by, bank_ref) VALUES (%1$s, 2800.00, 310, 'DEMO-001') RETURNING payment_id;
  UPDATE request SET status = 'FULFILLED', updated_at = now(), closed_at = now() WHERE request_id = %1$s;
  INSERT INTO audit_log (actor_id, entity_name, entity_id, action, new_value) VALUES (310, 'reimbursement_payment', '1', 'INSERT', '{"amount_try": "2800.00"}');
  INSERT INTO notification (recipient_id, request_id, message) VALUES (1042, %1$s, 'Masraf ödemeniz kaydedildi.')$$, current_setting('wd.a')), 'workdesk_finance');

SELECT pg_temp.expect_error('A7 aynı masraf ikinci kez ödenemez', format($$
  INSERT INTO reimbursement_payment (request_id, amount_try, paid_by) VALUES (%1$s, 1, 310)$$, current_setting('wd.a')), '23514', 'workdesk_finance');

SELECT pg_temp.expect_value('A8 view: masraf toplamı kalemlerden hesaplanır (kur + TRY)', format($$
  SELECT (total_try > 300 AND item_count = 2 AND receipt_count = 2 AND missing_rate_count = 0)::text FROM v_expense_request_total WHERE request_id = %s$$, current_setting('wd.a')), 'true');

-- ===========================================================================
\echo '--- Akış B: izin (son onayda DB fonksiyonu) ve iptal ile iade'
-- ===========================================================================
SELECT pg_temp.expect_ok('B1 izin taslağı + gönderim', $$
  WITH r AS (INSERT INTO request (request_type, title, priority, project_id, requester_id) VALUES ('LEAVE', 'Yıllık izin', 'NORMAL', 11, 1043) RETURNING request_id)
  INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count) SELECT request_id, 1, date_trunc('year', CURRENT_DATE)::date + 150, date_trunc('year', CURRENT_DATE)::date + 152, 3 FROM r;
  INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id) SELECT currval(pg_get_serial_sequence('request', 'request_id')), 1, 205, NULL;
  INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id) SELECT currval(pg_get_serial_sequence('request', 'request_id')), 2, 101, NULL;
  UPDATE request SET status = 'PENDING', updated_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id'));
  UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id')) AND step_no = 1$$, 'workdesk_app');
SELECT set_config('wd.b', currval(pg_get_serial_sequence('request', 'request_id'))::text, true);
INSERT INTO leave_balance (employee_id, leave_type_id, year, entitled_days, used_days)
    VALUES (1043, 1, EXTRACT(YEAR FROM CURRENT_DATE)::int, 14, 0) ON CONFLICT DO NOTHING;

SELECT pg_temp.expect_ok('B2 karar 1 (205) -> adım 2 aktif', format($$
  UPDATE approval_step SET status = 'APPROVED', decided_by_id = 205, decided_at = now() WHERE request_id = %1$s AND step_no = 1;
  UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = %1$s AND step_no = 2$$, current_setting('wd.b')), 'workdesk_app');

INSERT INTO approval_delegation (delegation_id, delegator_id, delegate_id, start_date, end_date)
    VALUES (8001, 101, 233, CURRENT_DATE - 1, CURRENT_DATE + 2);
SELECT pg_temp.expect_ok('B3 son karar vekil (233, vekâlet 8001) tarafından; ardından DB fonksiyonu; sonra talep APPROVED', format($$
  UPDATE approval_step SET status = 'APPROVED', decided_by_id = 233, delegation_id = 8001, decided_at = now(), comment = 'Vekâleten' WHERE request_id = %1$s AND step_no = 2;
  SELECT public.workdesk_apply_request_effect(CAST(%1$s AS bigint), CAST(233 AS integer), CAST(NULL AS integer), CAST(FALSE AS boolean));
  UPDATE request SET status = 'APPROVED', updated_at = now(), closed_at = now() WHERE request_id = %1$s$$, current_setting('wd.b')), 'workdesk_app');
SELECT pg_temp.expect_value('B4 bakiye 0 -> 3 gün düştü', $$SELECT used_days::text FROM leave_balance WHERE employee_id = 1043 AND leave_type_id = 1 AND year = EXTRACT(YEAR FROM CURRENT_DATE)::int$$, '3');
SELECT pg_temp.expect_value('B5 karar vereni vekil, atanan asıl onaylayıcı korunur', format($$SELECT approver_id || '/' || decided_by_id || '/' || delegation_id FROM approval_step WHERE request_id = %s AND step_no = 2$$, current_setting('wd.b')), '101/233/8001');
SELECT pg_temp.expect_ok('B6 İK onaylı izni iptal eder: fonksiyon iade eder, adımlar SKIPPED (zaten tamam), talep CANCELLED', format($$
  SELECT public.workdesk_apply_request_effect(CAST(%1$s AS bigint), CAST(150 AS integer), CAST(NULL AS integer), CAST(TRUE AS boolean));
  UPDATE approval_step SET status = 'SKIPPED' WHERE request_id = %1$s AND status IN ('WAITING', 'PENDING');
  UPDATE request SET status = 'CANCELLED', updated_at = now(), closed_at = now() WHERE request_id = %1$s$$, current_setting('wd.b')), 'workdesk_app');
SELECT pg_temp.expect_value('B7 iade: 3 -> 0', $$SELECT used_days::text FROM leave_balance WHERE employee_id = 1043 AND leave_type_id = 1 AND year = EXTRACT(YEAR FROM CURRENT_DATE)::int$$, '0');

-- ===========================================================================
\echo '--- Akış C: yazılım (rol adımı ADMIN, son onayda lisans -> FULFILLED)'
-- ===========================================================================
SELECT pg_temp.expect_ok('C1 yazılım talebi gönderimi', $$
  WITH r AS (INSERT INTO request (request_type, title, priority, project_id, requester_id) VALUES ('SOFTWARE', 'IDE', 'NORMAL', 11, 1043) RETURNING request_id)
  INSERT INTO software_request (request_id, product_id, seat_count, duration_months, justification) SELECT request_id, 1, 1, 12, 'x' FROM r;
  INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id) SELECT currval(pg_get_serial_sequence('request', 'request_id')), 1, 205, NULL;
  INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id) SELECT currval(pg_get_serial_sequence('request', 'request_id')), 2, NULL, 7;
  UPDATE request SET status = 'PENDING', updated_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id'));
  UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id')) AND step_no = 1$$, 'workdesk_app');
SELECT set_config('wd.c', currval(pg_get_serial_sequence('request', 'request_id'))::text, true);
SELECT pg_temp.expect_ok('C2 adım 1 onay, adım 2 (ADMIN rolü) aktif', format($$
  UPDATE approval_step SET status = 'APPROVED', decided_by_id = 205, decided_at = now() WHERE request_id = %1$s AND step_no = 1;
  UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = %1$s AND step_no = 2$$, current_setting('wd.c')), 'workdesk_app');
SELECT pg_temp.expect_ok('C3 son onay (ADMIN 412) + lisans fonksiyonu + talep FULFILLED', format($$
  UPDATE approval_step SET status = 'APPROVED', decided_by_id = 412, decided_at = now() WHERE request_id = %1$s AND step_no = 2;
  SELECT public.workdesk_apply_request_effect(CAST(%1$s AS bigint), CAST(412 AS integer), CAST(NULL AS integer), CAST(FALSE AS boolean));
  UPDATE request SET status = 'FULFILLED', updated_at = now(), closed_at = now() WHERE request_id = %1$s$$, current_setting('wd.c')), 'workdesk_app');
SELECT pg_temp.expect_value('C4 lisans açıldı', format($$SELECT count(*)::text FROM software_license WHERE request_id = %s$$, current_setting('wd.c')), '1');
SELECT pg_temp.expect_error('C5 tamamlanmış talep yeniden açılamaz', format($$UPDATE request SET status = 'PENDING' WHERE request_id = %s$$, current_setting('wd.c')), '23514', 'workdesk_app');

-- ===========================================================================
\echo '--- Akış D: red (kalan adımlar SKIPPED, araç serbest) ve gönderim sonrası iptal'
-- ===========================================================================
SELECT pg_temp.expect_ok('D1 araç talebi gönderimi', $$
  WITH r AS (INSERT INTO request (request_type, title, priority, project_id, requester_id) VALUES ('VEHICLE', 'Araç', 'NORMAL', 11, 1043) RETURNING request_id)
  INSERT INTO vehicle_request (request_id, start_at, end_at, destination, purpose) SELECT request_id, now() + interval '20 days', now() + interval '20 days 3 hours', 'Gebze', 'x' FROM r;
  INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id) SELECT currval(pg_get_serial_sequence('request', 'request_id')), 1, 205, NULL;
  INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id) SELECT currval(pg_get_serial_sequence('request', 'request_id')), 2, NULL, 7;
  UPDATE request SET status = 'PENDING', updated_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id'));
  UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id')) AND step_no = 1$$, 'workdesk_app');
SELECT set_config('wd.d', currval(pg_get_serial_sequence('request', 'request_id'))::text, true);
SELECT pg_temp.expect_ok('D2 red: adım REJECTED, kalan WAITING -> SKIPPED, araç aktifliği kapanır, talep REJECTED', format($$
  UPDATE approval_step SET status = 'REJECTED', decided_by_id = 205, delegation_id = NULL, decided_at = now(), comment = 'Gerekçe yok' WHERE request_id = %1$s AND step_no = 1;
  UPDATE approval_step SET status = 'SKIPPED' WHERE request_id = %1$s AND status = 'WAITING';
  UPDATE vehicle_request SET is_active = FALSE WHERE request_id = %1$s;
  UPDATE request SET status = 'REJECTED', updated_at = now(), closed_at = now() WHERE request_id = %1$s$$, current_setting('wd.d')), 'workdesk_app');
SELECT pg_temp.expect_value('D3 red sonrası adımlar: APPROVED/REJECTED/SKIPPED tutarlı', format($$SELECT string_agg(status, ',' ORDER BY step_no) FROM approval_step WHERE request_id = %s$$, current_setting('wd.d')), 'REJECTED,SKIPPED');

SELECT pg_temp.expect_ok('D4 gönderilmiş izin talebi, beklerken iptal (backend cancel)', $$
  WITH r AS (INSERT INTO request (request_type, title, priority, project_id, requester_id) VALUES ('LEAVE', 'iptal', 'NORMAL', 11, 1043) RETURNING request_id)
  INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count) SELECT request_id, 1, CURRENT_DATE + 30, CURRENT_DATE + 30, 1 FROM r;
  INSERT INTO approval_step (request_id, step_no, approver_id) SELECT currval(pg_get_serial_sequence('request', 'request_id')), 1, 205;
  INSERT INTO approval_step (request_id, step_no, approver_id) SELECT currval(pg_get_serial_sequence('request', 'request_id')), 2, 101;
  UPDATE request SET status = 'PENDING' WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id'));
  UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id')) AND step_no = 1;
  SELECT * FROM request WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id')) FOR UPDATE;
  UPDATE approval_step SET status = 'SKIPPED' WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id')) AND status IN ('WAITING', 'PENDING');
  UPDATE request SET status = 'CANCELLED', updated_at = now(), closed_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id'))$$, 'workdesk_app');

-- ===========================================================================
\echo '--- Akış E: ADMIN yeniden atama (reassign) ve organizasyon değişikliği'
-- ===========================================================================
SELECT pg_temp.expect_ok('E1 bekleyen adımın onaylayıcısı güncel kurallarla yeniden atanır', $$
  WITH r AS (INSERT INTO request (request_type, title, priority, project_id, requester_id) VALUES ('LEAVE', 'reassign', 'NORMAL', 11, 1043) RETURNING request_id)
  INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count) SELECT request_id, 1, CURRENT_DATE + 40, CURRENT_DATE + 40, 1 FROM r;
  INSERT INTO approval_step (request_id, step_no, approver_id) SELECT currval(pg_get_serial_sequence('request', 'request_id')), 1, 205;
  UPDATE request SET status = 'PENDING' WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id'));
  UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id')) AND step_no = 1;
  UPDATE approval_step SET approver_id = 101, approver_role_id = NULL, activated_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id')) AND step_no = 1;
  UPDATE approval_step SET approver_id = NULL, approver_role_id = 7, activated_at = now() WHERE request_id = currval(pg_get_serial_sequence('request', 'request_id')) AND step_no = 1$$, 'workdesk_app');

ROLLBACK;
\echo 'OK: 04_backend_flows.sql'
