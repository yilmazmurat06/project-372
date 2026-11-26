-- workdesk_apply_request_effect: izin bakiyesi (-5 sınırı, iade), araç ataması (çakışma), lisans açma, tekrar çağrı koruması.
-- Fonksiyon backend'deki gibi workdesk_app rolüyle çağrılır. Demo adımı 8 (bakiye -5 altına inemez) burada.
\set ON_ERROR_STOP on
\ir _helpers.sql
BEGIN;

-- Fixture: tamamlanmış onay zincirleri (talep PENDING, son adım APPROVED; backend o an böyle bırakır)
-- 910001: Mert (1042) 5 gün yıllık izin; bakiye 14 hak / 9 kullanılan
-- 910002/910003: Deniz (233) 14 hak / 12 kullanılan; 7 gün -> tam -5, ardından 1 gün -> -6
-- 910010/910011: araç talepleri (çakışan saat), 910012: bakım araçlı talep
-- 910020: Mert 2 koltuk IntelliJ, 12 ay
INSERT INTO request (request_id, requester_id, project_id, request_type, title, status) VALUES
    (910001, 1042, 11, 'LEAVE',    'izin 5 gün',   'PENDING'),
    (910002, 233,  12, 'LEAVE',    'izin 7 gün',   'PENDING'),
    (910003, 233,  12, 'LEAVE',    'izin 1 gün',   'PENDING'),
    (910010, 1043, 11, 'VEHICLE',  'araç A',       'PENDING'),
    (910011, 1042, 11, 'VEHICLE',  'araç B',       'PENDING'),
    (910012, 1042, 11, 'VEHICLE',  'araç C',       'PENDING'),
    (910020, 1042, 11, 'SOFTWARE', 'lisans',       'PENDING'),
    (910030, 1042, 11, 'EXPENSE',  'masraf',       'PENDING'),
    (910040, 1042, 11, 'LEAVE',    'zincir bitmedi','PENDING'),
    (910041, 1042, 11, 'LEAVE',    'taslak',       'DRAFT');
INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count) VALUES
    (910001, 1, date_trunc('year', CURRENT_DATE)::date + 100, date_trunc('year', CURRENT_DATE)::date + 104, 5),
    (910002, 1, date_trunc('year', CURRENT_DATE)::date + 110, date_trunc('year', CURRENT_DATE)::date + 116, 7),
    (910003, 1, date_trunc('year', CURRENT_DATE)::date + 120, date_trunc('year', CURRENT_DATE)::date + 120, 1),
    (910040, 1, date_trunc('year', CURRENT_DATE)::date + 130, date_trunc('year', CURRENT_DATE)::date + 130, 1),
    (910041, 1, date_trunc('year', CURRENT_DATE)::date + 140, date_trunc('year', CURRENT_DATE)::date + 140, 1);
INSERT INTO vehicle_request (request_id, start_at, end_at, destination) VALUES
    (910010, now() + interval '3 days',          now() + interval '3 days 8 hours', 'Ankara OSB'),
    (910011, now() + interval '3 days 2 hours',  now() + interval '3 days 5 hours', 'Gebze'),
    (910012, now() + interval '9 days',          now() + interval '9 days 4 hours', 'Bursa');
INSERT INTO software_request (request_id, product_id, seat_count, duration_months) VALUES (910020, 1, 2, 12);
INSERT INTO expense_request (request_id, business_purpose) VALUES (910030, 'test');

-- Her talep için: 1. adım kişiye atanmış (APPROVED), 2. adım ADMIN rolü (APPROVED, karar veren ADMIN üyesi)
INSERT INTO approval_step (request_id, step_no, approver_id, decided_by_id, status, activated_at, decided_at)
SELECT r, 1, CASE WHEN r IN (910002, 910003) THEN 101 ELSE 205 END,
       CASE WHEN r IN (910002, 910003) THEN 101 ELSE 205 END,
       'APPROVED', now() - interval '3 hours', now() - interval '2 hours'
FROM unnest(ARRAY[910001, 910002, 910003, 910010, 910011, 910012, 910020, 910030]) r;
INSERT INTO approval_step (request_id, step_no, approver_id, decided_by_id, status, activated_at, decided_at)
VALUES (910001, 2, 101, 101, 'APPROVED', now() - interval '2 hours', now() - interval '1 hour'),
       (910002, 2, 310, 310, 'APPROVED', now() - interval '2 hours', now() - interval '1 hour'),
       (910003, 2, 310, 310, 'APPROVED', now() - interval '2 hours', now() - interval '1 hour');
INSERT INTO approval_step (request_id, step_no, approver_role_id, decided_by_id, status, activated_at, decided_at)
SELECT r, 2, 7, 412, 'APPROVED', now() - interval '2 hours', now() - interval '1 hour'
FROM unnest(ARRAY[910010, 910011, 910012, 910020]) r;
INSERT INTO approval_step (request_id, step_no, approver_id, decided_by_id, status, activated_at, decided_at)
VALUES (910030, 2, 310, 310, 'APPROVED', now() - interval '2 hours', now() - interval '1 hour');
INSERT INTO approval_step (request_id, step_no, approver_id, decided_by_id, status, activated_at, decided_at)
VALUES (910040, 1, 205, 205, 'APPROVED', now() - interval '2 hours', now() - interval '1 hour');
INSERT INTO approval_step (request_id, step_no, approver_id, status) VALUES (910040, 2, 101, 'WAITING');

\echo '--- İzin: bakiye düşme ve tekrar çağrı koruması'
SELECT pg_temp.expect_value('izin son onayı APPROVED döner',
    $$SELECT public.workdesk_apply_request_effect(910001, 101, NULL, FALSE)$$, 'APPROVED', 'workdesk_app');
SELECT pg_temp.expect_value('used_days 9 -> 14', $$SELECT used_days::text FROM leave_balance WHERE employee_id = 1042 AND leave_type_id = 1$$, '14');
SELECT pg_temp.expect_value('balance_applied TRUE', $$SELECT balance_applied::text FROM leave_request WHERE request_id = 910001$$, 'true');
-- Backend 910001'i APPROVED yapar; aynı güne denk gelen ikinci izin son onayda reddedilir.
UPDATE request SET status = 'APPROVED' WHERE request_id = 910001;
INSERT INTO request (request_id, requester_id, project_id, request_type, title, status)
    VALUES (910050, 1042, 11, 'LEAVE', 'çakışan', 'PENDING');
INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count)
    VALUES (910050, 1, date_trunc('year', CURRENT_DATE)::date + 102, date_trunc('year', CURRENT_DATE)::date + 102, 1);
INSERT INTO approval_step (request_id, step_no, approver_id, decided_by_id, status, activated_at, decided_at)
    VALUES (910050, 1, 205, 205, 'APPROVED', now() - interval '2 hours', now() - interval '1 hour');
SELECT pg_temp.expect_error('çakışan ikinci izin son onayda reddedilir',
    $$SELECT public.workdesk_apply_request_effect(910050, 205, NULL, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('aynı onay bakiyeyi ikinci kez düşemez',
    $$SELECT public.workdesk_apply_request_effect(910001, 101, NULL, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_value('tekrar çağrıdan sonra bakiye değişmedi', $$SELECT used_days::text FROM leave_balance WHERE employee_id = 1042 AND leave_type_id = 1$$, '14');
SELECT pg_temp.expect_value('audit kaydı yazıldı (aktör=101)',
    $$SELECT old_value || '>' || new_value FROM audit_log WHERE entity_name = 'leave_balance' AND entity_id LIKE '1042/1/%' ORDER BY log_id DESC LIMIT 1$$, 'used_days=9>used_days=14');

\echo '--- İzin: kalan bakiye -5 sınırı (demo adım 8)'
SELECT pg_temp.expect_value('tam -5 kalan bakiyeye inen izin onaylanır (14 hak, 12+7=19)',
    $$SELECT public.workdesk_apply_request_effect(910002, 310, NULL, FALSE)$$, 'APPROVED', 'workdesk_app');
SELECT pg_temp.expect_value('kalan bakiye -5', $$SELECT remaining_days::text FROM v_leave_balance_remaining WHERE employee_id = 233 AND leave_type_id = 1$$, '-5');
SELECT pg_temp.expect_error('-5''in altına inecek izin ROLLBACK (23514)',
    $$SELECT public.workdesk_apply_request_effect(910003, 310, NULL, FALSE)$$, '23514', 'workdesk_app');
SELECT pg_temp.expect_value('reddedilen onay bakiyeyi değiştirmedi', $$SELECT used_days::text FROM leave_balance WHERE employee_id = 233 AND leave_type_id = 1$$, '19');
SELECT pg_temp.expect_value('reddedilen izinde balance_applied FALSE', $$SELECT balance_applied::text FROM leave_request WHERE request_id = 910003$$, 'false');

\echo '--- Onaylı izin iptali: günler iade edilir'
UPDATE request SET status = 'APPROVED' WHERE request_id = 910001;   -- backend bunu PENDING -> APPROVED yazar
SELECT pg_temp.expect_error('İK olmayan başka çalışan iptal edemez',
    $$SELECT public.workdesk_apply_request_effect(910001, 101, NULL, TRUE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_value('İK iptal eder -> CANCELLED',
    $$SELECT public.workdesk_apply_request_effect(910001, 150, NULL, TRUE)$$, 'CANCELLED', 'workdesk_app');
SELECT pg_temp.expect_value('günler iade edildi 14 -> 9', $$SELECT used_days::text FROM leave_balance WHERE employee_id = 1042 AND leave_type_id = 1$$, '9');
SELECT pg_temp.expect_value('balance_applied FALSE', $$SELECT balance_applied::text FROM leave_request WHERE request_id = 910001$$, 'false');
SELECT pg_temp.expect_error('ikinci iade yapılamaz',
    $$SELECT public.workdesk_apply_request_effect(910001, 1042, NULL, TRUE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('PENDING izin için iade yok',
    $$SELECT public.workdesk_apply_request_effect(910040, 1042, NULL, TRUE)$$, 'P0001', 'workdesk_app');

\echo '--- Araç ataması'
SELECT pg_temp.expect_error('araç seçilmeden son onay olmaz',
    $$SELECT public.workdesk_apply_request_effect(910010, 412, NULL, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('bakımdaki araç atanamaz',
    $$SELECT public.workdesk_apply_request_effect(910012, 412, 2, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('olmayan araç', $$SELECT public.workdesk_apply_request_effect(910012, 412, 999, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_value('uygun araç atanır -> APPROVED',
    $$SELECT public.workdesk_apply_request_effect(910010, 412, 1, FALSE)$$, 'APPROVED', 'workdesk_app');
SELECT pg_temp.expect_value('vehicle_id yazıldı', $$SELECT vehicle_id::text FROM vehicle_request WHERE request_id = 910010$$, '1');
SELECT pg_temp.expect_error('çakışan saatlerde aynı araç ROLLBACK (23P01)',
    $$SELECT public.workdesk_apply_request_effect(910011, 412, 1, FALSE)$$, '23P01', 'workdesk_app');
SELECT pg_temp.expect_value('çakışmayan saatte aynı araç atanır',
    $$SELECT public.workdesk_apply_request_effect(910012, 412, 1, FALSE)$$, 'APPROVED', 'workdesk_app');
SELECT pg_temp.expect_error('araç ikinci kez atanamaz',
    $$SELECT public.workdesk_apply_request_effect(910010, 412, 3, FALSE)$$, 'P0001', 'workdesk_app');

\echo '--- Yazılım lisansı'
SELECT pg_temp.expect_value('lisans açılır -> FULFILLED',
    $$SELECT public.workdesk_apply_request_effect(910020, 412, NULL, FALSE)$$, 'FULFILLED', 'workdesk_app');
SELECT pg_temp.expect_value('koltuk sayısı kadar lisans (2)', $$SELECT count(*)::text FROM software_license WHERE request_id = 910020$$, '2');
SELECT pg_temp.expect_value('atama anındaki birim fiyat saklanır', $$SELECT DISTINCT unit_monthly_cost::text FROM software_license WHERE request_id = 910020$$, '950.00');
SELECT pg_temp.expect_value('bitiş = başlangıç + 12 ay - 1 gün',
    $$SELECT (end_date = (CURRENT_DATE + interval '12 months' - interval '1 day')::date)::text FROM software_license WHERE request_id = 910020 LIMIT 1$$, 'true');
SELECT pg_temp.expect_value('lisans talep sahibine açılır', $$SELECT DISTINCT employee_id::text FROM software_license WHERE request_id = 910020$$, '1042');
SELECT pg_temp.expect_error('tekrar çağrı ikinci lisans seti açamaz',
    $$SELECT public.workdesk_apply_request_effect(910020, 412, NULL, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_value('lisans sayısı değişmedi', $$SELECT count(*)::text FROM software_license WHERE request_id = 910020$$, '2');

\echo '--- Ön koşullar ve yetki'
SELECT pg_temp.expect_error('zincir tamamlanmadan (WAITING adım) kaynak etkisi uygulanamaz',
    $$SELECT public.workdesk_apply_request_effect(910040, 205, NULL, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('son kararı vermeyen aktör çağıramaz',
    $$SELECT public.workdesk_apply_request_effect(910011, 205, 3, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('talep sahibi kendi talebinin etkisini uygulayamaz',
    $$SELECT public.workdesk_apply_request_effect(910020, 1042, NULL, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('DRAFT talep', $$SELECT public.workdesk_apply_request_effect(910041, 205, NULL, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('masraf talebi için kaynak etkisi yok',
    $$SELECT public.workdesk_apply_request_effect(910030, 310, NULL, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('olmayan aktör', $$SELECT public.workdesk_apply_request_effect(910011, 99999, 3, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('olmayan talep', $$SELECT public.workdesk_apply_request_effect(999999, 412, 3, FALSE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('NULL parametre', $$SELECT public.workdesk_apply_request_effect(910011, NULL, 3, FALSE)$$, 'P0001', 'workdesk_app');

\echo '--- Yalnızca workdesk_app çalıştırabilir (PUBLIC EXECUTE kaldırıldı)'
SELECT pg_temp.expect_error('hr rolü fonksiyonu çağıramaz', $$SELECT public.workdesk_apply_request_effect(910011, 412, 3, FALSE)$$, '42501', 'workdesk_hr');
SELECT pg_temp.expect_error('finance rolü fonksiyonu çağıramaz', $$SELECT public.workdesk_apply_request_effect(910011, 412, 3, FALSE)$$, '42501', 'workdesk_finance');
SELECT pg_temp.expect_error('reporting rolü fonksiyonu çağıramaz', $$SELECT public.workdesk_apply_request_effect(910011, 412, 3, FALSE)$$, '42501', 'workdesk_reporting');
SELECT pg_temp.expect_error('chatbot rolü fonksiyonu çağıramaz', $$SELECT public.workdesk_apply_request_effect(910011, 412, 3, FALSE)$$, '42501', 'workdesk_chatbot');
SELECT pg_temp.expect_value('fonksiyon süper kullanıcı değil, workdesk_admin sahibidir',
    $$SELECT proowner::regrole::text FROM pg_proc WHERE proname = 'workdesk_apply_request_effect'$$, 'workdesk_admin');
SELECT pg_temp.expect_value('fonksiyon sabit search_path ile tanımlı',
    $$SELECT (proconfig @> ARRAY['search_path=pg_catalog, pg_temp'])::text FROM pg_proc WHERE proname = 'workdesk_apply_request_effect'$$, 'true');

ROLLBACK;
\echo 'OK: 02_workflow_function.sql'
