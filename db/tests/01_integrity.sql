-- Bütünlük kuralları: kısıtlar, tetikleyiciler, exclusion constraint'ler. Demo adımları 5 ve 9'u da kapsar.
\set ON_ERROR_STOP on
\ir _helpers.sql
BEGIN;

-- Ortak fixture: seed_minimal.sql kimlikleri (1042 Mert -> 205 Kerem -> 101 Ayşe; 310 FINANCE; 412 ADMIN)
INSERT INTO request (request_id, requester_id, project_id, request_type, title, status) VALUES
    (900001, 1042, 11, 'LEAVE', 'test izin', 'DRAFT'),
    (900002, 1042, 11, 'EXPENSE', 'test masraf', 'DRAFT'),
    (900003, 1042, 11, 'VEHICLE', 'test araç', 'DRAFT'),
    (900004, 1042, 11, 'SOFTWARE', 'test yazılım', 'DRAFT'),
    (900005, 1043, 11, 'VEHICLE', 'test araç 2', 'DRAFT');
INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count)
    VALUES (900001, 1, CURRENT_DATE, CURRENT_DATE + 2, 3);
INSERT INTO expense_request (request_id, business_purpose) VALUES (900002, 'test');
INSERT INTO vehicle_request (request_id, vehicle_id, start_at, end_at, destination)
    VALUES (900003, 1, now() + interval '1 day', now() + interval '1 day 8 hours', 'Ankara OSB');
INSERT INTO vehicle_request (request_id, vehicle_id, start_at, end_at, destination)
    VALUES (900005, NULL, now() + interval '1 day 2 hours', now() + interval '1 day 4 hours', 'Gebze');
INSERT INTO software_request (request_id, product_id, seat_count, duration_months) VALUES (900004, 1, 1, 12);
-- Fixture alt kayıtlarıyla tamam; erteli kontrol commit anındadır. Aşağıdaki testler IMMEDIATE'e alıp hatayı gözlemler.
SET CONSTRAINTS ALL IMMEDIATE;
SET CONSTRAINTS ALL DEFERRED;

\echo '--- Superclass/subclass bütünlüğü (REVIEW #1)'
SELECT pg_temp.expect_error('alt kaydı olmayan talep COMMIT anında reddedilir',
    $$INSERT INTO request (request_id, requester_id, request_type, title) VALUES (900101, 1042, 'LEAVE', 'yetim');
      SET CONSTRAINTS ALL IMMEDIATE$$, '23000');
SELECT pg_temp.expect_error('yanlış türde alt kayıt eklenemez (LEAVE talebine expense_request)',
    $$INSERT INTO expense_request (request_id, business_purpose) VALUES (900001, 'x')$$, '23503');
SELECT pg_temp.expect_error('aynı talep ikinci alt tür tablosunda bulunamaz',
    $$INSERT INTO software_request (request_id, product_id, seat_count, duration_months) VALUES (900002, 1, 1, 1)$$, '23503');
SELECT pg_temp.expect_error('geçersiz request_type',
    $$INSERT INTO request (requester_id, request_type, title) VALUES (1042, 'TRAINING', 'x')$$, '23514');
SELECT pg_temp.expect_error('talep türü sonradan değiştirilemez (bileşik FK)',
    $$UPDATE request SET request_type = 'EXPENSE' WHERE request_id = 900001$$, '23503');

\echo '--- Talep durum makinesi'
SELECT pg_temp.expect_error('DRAFT -> APPROVED doğrudan geçilemez',
    $$UPDATE request SET status = 'APPROVED' WHERE request_id = 900001$$, '23514');
UPDATE request SET status = 'PENDING' WHERE request_id IN (900001, 900002, 900003, 900004, 900005);
UPDATE request SET status = 'REJECTED' WHERE request_id = 900005;
SELECT pg_temp.expect_error('REJECTED son durumdur',
    $$UPDATE request SET status = 'PENDING' WHERE request_id = 900005$$, '23514');
SELECT pg_temp.expect_error('izin talebi FULFILLED olamaz',
    $$UPDATE request SET status = 'FULFILLED' WHERE request_id = 900001$$, '23514');
UPDATE request SET status = 'APPROVED' WHERE request_id = 900002;
SELECT pg_temp.expect_error('ödemesiz masraf FULFILLED olamaz',
    $$UPDATE request SET status = 'FULFILLED' WHERE request_id = 900002$$, '23514');
SELECT pg_temp.expect_error('talep sahibi değiştirilemez',
    $$UPDATE request SET requester_id = 1043, status = 'CANCELLED' WHERE request_id = 900001$$, '23514');

\echo '--- Onay adımı kuralları'
INSERT INTO request (request_id, requester_id, project_id, request_type, title, status) VALUES (900010, 1042, 11, 'SOFTWARE', 'adım testi', 'PENDING');
INSERT INTO software_request (request_id, product_id, seat_count, duration_months) VALUES (900010, 2, 1, 6);
SELECT pg_temp.expect_error('talep sahibi kendi talebinin onaylayıcısı olamaz',
    $$INSERT INTO approval_step (request_id, step_no, approver_id, status, activated_at)
      VALUES (900010, 1, 1042, 'PENDING', now())$$, '23514');
INSERT INTO approval_step (request_id, step_no, approver_id, status, activated_at) VALUES (900010, 1, 205, 'PENDING', now());
SELECT pg_temp.expect_error('aynı talepte iki PENDING adım olamaz',
    $$INSERT INTO approval_step (request_id, step_no, approver_role_id, status, activated_at)
      VALUES (900010, 2, 7, 'PENDING', now())$$, '23505');
INSERT INTO approval_step (request_id, step_no, approver_role_id, status) VALUES (900010, 2, 7, 'WAITING');
SELECT pg_temp.expect_error('approver_id ve approver_role_id birlikte dolu olamaz',
    $$INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id) VALUES (900010, 3, 205, 7)$$, '23514');
SELECT pg_temp.expect_error('WAITING adımın activated_at değeri olamaz',
    $$INSERT INTO approval_step (request_id, step_no, approver_role_id, status, activated_at) VALUES (900010, 3, 5, 'WAITING', now())$$, '23514');
SELECT pg_temp.expect_error('talep sahibi kendi talebine karar veremez',
    $$UPDATE approval_step SET status = 'APPROVED', decided_by_id = 1042, decided_at = now() WHERE request_id = 900010 AND step_no = 1$$, '23514');
SELECT pg_temp.expect_error('atanan olmayan kişi vekâletsiz karar veremez',
    $$UPDATE approval_step SET status = 'APPROVED', decided_by_id = 233, decided_at = now() WHERE request_id = 900010 AND step_no = 1$$, '23514');
INSERT INTO approval_delegation (delegation_id, delegator_id, delegate_id, start_date, end_date, request_type)
    VALUES (9001, 205, 233, CURRENT_DATE - 1, CURRENT_DATE + 3, 'SOFTWARE');
INSERT INTO approval_delegation (delegation_id, delegator_id, delegate_id, start_date, end_date)
    VALUES (9002, 310, 233, CURRENT_DATE - 30, CURRENT_DATE - 20);
SELECT pg_temp.expect_error('süresi dolmuş vekâletle karar verilemez',
    $$UPDATE approval_step SET status = 'APPROVED', decided_by_id = 233, delegation_id = 9002, decided_at = now() WHERE request_id = 900010 AND step_no = 1$$, '23514');
SELECT pg_temp.expect_error('başka kişinin vekâleti kullanılamaz',
    $$UPDATE approval_step SET status = 'APPROVED', decided_by_id = 1043, delegation_id = 9001, decided_at = now() WHERE request_id = 900010 AND step_no = 1$$, '23514');
SELECT pg_temp.expect_ok('geçerli vekâletle (asıl onaylayıcı korunarak) karar verilir',
    $$UPDATE approval_step SET status = 'APPROVED', decided_by_id = 233, delegation_id = 9001, decided_at = now() WHERE request_id = 900010 AND step_no = 1$$);
SELECT pg_temp.expect_value('asıl onaylayıcı vekâlette de korunur', $$SELECT approver_id::text FROM approval_step WHERE request_id = 900010 AND step_no = 1$$, '205');
SELECT pg_temp.expect_error('verilmiş karar yeniden açılamaz',
    $$UPDATE approval_step SET status = 'PENDING' WHERE request_id = 900010 AND step_no = 1$$, '23514');
UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = 900010 AND step_no = 2;
SELECT pg_temp.expect_error('role atanan adımı role sahip olmayan karara bağlayamaz',
    $$UPDATE approval_step SET status = 'APPROVED', decided_by_id = 1043, decided_at = now() WHERE request_id = 900010 AND step_no = 2$$, '23514');
SELECT pg_temp.expect_ok('role sahip (ADMIN) çalışan role atanan adımı kapatır',
    $$UPDATE approval_step SET status = 'APPROVED', decided_by_id = 413, decided_at = now() WHERE request_id = 900010 AND step_no = 2$$);

\echo '--- Masraf ödemesi'
SELECT pg_temp.expect_error('APPROVED olmayan talebe ödeme yapılamaz',
    $$INSERT INTO reimbursement_payment (request_id, amount_try, paid_by) VALUES (900001, 100, 310)$$, '23514');
SELECT pg_temp.expect_error('FINANCE rolü olmayan ödeme yapamaz (HR)',
    $$INSERT INTO reimbursement_payment (request_id, amount_try, paid_by) VALUES (900002, 100, 150)$$, '23514');
SELECT pg_temp.expect_ok('FINANCE ödemeyi kaydeder',
    $$INSERT INTO reimbursement_payment (request_id, amount_try, paid_by, bank_ref) VALUES (900002, 100, 310, 'TEST-1')$$);
SELECT pg_temp.expect_error('aynı masrafa ikinci ödeme yapılamaz',
    $$INSERT INTO reimbursement_payment (request_id, amount_try, paid_by) VALUES (900002, 100, 310)$$, '23505');
SELECT pg_temp.expect_ok('ödemeden sonra masraf FULFILLED olur',
    $$UPDATE request SET status = 'FULFILLED' WHERE request_id = 900002$$);
SELECT pg_temp.expect_error('ödenmiş masraf silinemez (RESTRICT)',
    $$DELETE FROM expense_request WHERE request_id = 900002$$, '23503');

\echo '--- Fiş dosyası (demo adım 5: aynı fiş ikinci kez yüklenemez)'
INSERT INTO expense_item (request_id, item_no, category_id, spent_on, amount, currency_code) VALUES
    (900002, 1, 1, CURRENT_DATE - 3, 64.50, 'EUR'), (900002, 2, 2, CURRENT_DATE - 2, 120.00, 'TRY');
INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256)
    VALUES (900002, 1, 'receipts/t1.jpg', 'image/jpeg', 1000, repeat('a', 64));
SELECT pg_temp.expect_error('aynı SHA-256 ikinci kalemde yüklenemez',
    $$INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256)
      VALUES (900002, 2, 'receipts/t2.jpg', 'image/jpeg', 1000, repeat('a', 64))$$, '23505');
SELECT pg_temp.expect_error('bir kalemin ikinci fişi olamaz',
    $$INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256)
      VALUES (900002, 1, 'receipts/t3.jpg', 'image/jpeg', 1000, repeat('b', 64))$$, '23505');
INSERT INTO request (request_id, requester_id, project_id, request_type, title, status)
    VALUES (900090, 1042, 11, 'EXPENSE', 'iptal edilecek', 'DRAFT');
INSERT INTO expense_request (request_id, business_purpose) VALUES (900090, 'test');
INSERT INTO expense_item (request_id, item_no, category_id, spent_on, amount, currency_code)
    VALUES (900090, 1, 2, CURRENT_DATE - 2, 10, 'TRY');
INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256)
    VALUES (900090, 1, 'receipts/t7.jpg', 'image/jpeg', 1000, repeat('f', 64));
UPDATE request SET status = 'CANCELLED' WHERE request_id = 900090;
SELECT pg_temp.expect_value('iptal edilen talebin fişi pasifleşir',
    $$SELECT count(*)::text FROM receipt_file WHERE request_id = 900090 AND NOT is_active$$, '1');
SELECT pg_temp.expect_ok('pasif fişin dosyası başka talepte yeniden yüklenebilir',
    $$INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256)
      VALUES (900002, 2, 'receipts/t8.jpg', 'image/jpeg', 1000, repeat('f', 64))$$);
DELETE FROM receipt_file WHERE request_id = 900002 AND item_no = 2;
SELECT pg_temp.expect_error('olmayan kaleme fiş bağlanamaz',
    $$INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256)
      VALUES (900002, 9, 'receipts/t4.jpg', 'image/jpeg', 1000, repeat('c', 64))$$, '23503');
SELECT pg_temp.expect_error('10 MB üstü fiş reddedilir',
    $$INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256)
      VALUES (900002, 2, 'receipts/t5.jpg', 'image/jpeg', 10485761, repeat('d', 64))$$, '23514');
SELECT pg_temp.expect_error('geçersiz mime türü',
    $$INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256)
      VALUES (900002, 2, 'receipts/t6.gif', 'image/gif', 100, repeat('e', 64))$$, '23514');
SELECT pg_temp.expect_error('negatif tutarlı kalem', $$INSERT INTO expense_item (request_id, item_no, category_id, spent_on, amount) VALUES (900002, 3, 1, CURRENT_DATE, -5)$$, '23514');
SELECT pg_temp.expect_error('tanımsız para birimi', $$INSERT INTO expense_item (request_id, item_no, category_id, spent_on, amount, currency_code) VALUES (900002, 3, 1, CURRENT_DATE, 5, 'XXX')$$, '23503');

\echo '--- Araç çakışması (demo adım 9: EXCLUDE USING gist)'
SELECT pg_temp.expect_error('aynı araç çakışan saatlerde iki kez atanamaz',
    $$UPDATE vehicle_request SET vehicle_id = 1 WHERE request_id = 900005$$, '23P01');
UPDATE vehicle_request SET is_active = FALSE WHERE request_id = 900003;
SELECT pg_temp.expect_ok('iptal/red edilen rezervasyon aracı serbest bırakır (is_active=FALSE)',
    $$INSERT INTO request (request_id, requester_id, request_type, title) VALUES (900006, 1043, 'VEHICLE', 'x');
      INSERT INTO vehicle_request (request_id, vehicle_id, start_at, end_at, destination)
      SELECT 900006, 1, start_at, end_at, 'Aynı saat' FROM vehicle_request WHERE request_id = 900003$$);
SELECT pg_temp.expect_value('geçmiş atama korunur', $$SELECT count(*)::text FROM vehicle_request WHERE request_id = 900003 AND vehicle_id = 1 AND NOT is_active$$, '1');

\echo '--- Diğer exclusion constraint ve CHECK kuralları'
SELECT pg_temp.expect_error('çakışan vekâlet (aynı asıl onaylayıcı)',
    $$INSERT INTO approval_delegation (delegator_id, delegate_id, start_date, end_date) VALUES (205, 1043, CURRENT_DATE, CURRENT_DATE + 1)$$, '23P01');
SELECT pg_temp.expect_error('kendine vekâlet',
    $$INSERT INTO approval_delegation (delegator_id, delegate_id, start_date, end_date) VALUES (101, 101, CURRENT_DATE, CURRENT_DATE)$$, '23514');
SELECT pg_temp.expect_error('çakışan proje üyeliği dönemi',
    $$INSERT INTO project_member (project_id, employee_id, joined_at) VALUES (11, 1042, CURRENT_DATE - 10)$$, '23P01');
SELECT pg_temp.expect_error('bitişi başlangıçtan önce olan izin', $$INSERT INTO request (request_id, requester_id, request_type, title) VALUES (900020, 1042, 'LEAVE', 'x');
    INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count) VALUES (900020, 1, CURRENT_DATE, CURRENT_DATE - 1, 1)$$, '23514');
SELECT pg_temp.expect_error('izin bakiyesi alt sınırı: used_days > entitled_days + 5',
    $$UPDATE leave_balance SET used_days = 20 WHERE employee_id = 1042 AND leave_type_id = 1$$, '23514');
SELECT pg_temp.expect_error('negatif used_days', $$UPDATE leave_balance SET used_days = -1 WHERE employee_id = 1042 AND leave_type_id = 1$$, '23514');
SELECT pg_temp.expect_error('departman başkanı iki departmana atanamaz (UNIQUE)',
    $$UPDATE department SET head_employee_id = 101 WHERE dept_id = 3$$, '23505');
SELECT pg_temp.expect_error('çalışan kendi yöneticisi olamaz', $$UPDATE employee SET manager_id = 1042 WHERE employee_id = 1042$$, '23514');
SELECT pg_temp.expect_error('yönetici zincirinde döngü', $$UPDATE employee SET manager_id = 1042 WHERE employee_id = 101$$, '23514');
SELECT pg_temp.expect_error('departman kendi alt departmanının altına taşınamaz', $$UPDATE department SET parent_dept_id = 2 WHERE dept_id = 1$$, '23514');
SELECT pg_temp.expect_error('çalışan silinirken talepleri varsa RESTRICT', $$DELETE FROM employee WHERE employee_id = 1042$$, '23503');
SELECT pg_temp.expect_error('menüde olmayan yemek puanlanamaz', $$INSERT INTO meal_rating (employee_id, menu_id, dish_id, rating) VALUES (1042, 7002, 2, 4)$$, '23503');
SELECT pg_temp.expect_error('puan 1-5 dışında', $$INSERT INTO meal_rating (employee_id, menu_id, dish_id, rating) VALUES (1042, 7001, 1, 6)$$, '23514');
SELECT pg_temp.expect_ok('menüdeki yemek puanlanır', $$INSERT INTO meal_rating (employee_id, menu_id, dish_id, rating) VALUES (1042, 7001, 1, 5)$$);

\echo '--- Denetim kaydı değiştirilemez'
INSERT INTO audit_log (actor_id, entity_name, entity_id, action, new_value) VALUES (1042, 'test', '1', 'INSERT', 'x');
SELECT pg_temp.expect_error('audit_log UPDATE', $$UPDATE audit_log SET action = 'DELETE' WHERE entity_name = 'test'$$, '42501');
SELECT pg_temp.expect_error('audit_log DELETE', $$DELETE FROM audit_log WHERE entity_name = 'test'$$, '42501');
SELECT pg_temp.expect_error('audit_log TRUNCATE', $$TRUNCATE audit_log$$, '42501');

ROLLBACK;
\echo 'OK: 01_integrity.sql'
