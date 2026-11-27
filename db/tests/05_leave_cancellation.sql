-- Başlangıç günü sınırı ve güncel İK yetkisi; tüm fixture değişiklikleri geri alınır.
\set ON_ERROR_STOP on
\ir _helpers.sql
BEGIN;

INSERT INTO leave_balance(employee_id, leave_type_id, year, entitled_days, used_days)
SELECT 1042, 3, year, 20, 3
FROM (SELECT DISTINCT EXTRACT(YEAR FROM CURRENT_DATE + delta)::smallint AS year
      FROM unnest(ARRAY[-1,0,1]) delta) years
ON CONFLICT (employee_id, leave_type_id, year) DO UPDATE SET entitled_days = 20, used_days = 3;
INSERT INTO request(request_id, requester_id, request_type, title, status) VALUES
    (950001,1042,'LEAVE','yarın','APPROVED'),
    (950002,1042,'LEAVE','bugün','APPROVED'),
    (950003,1042,'LEAVE','dün','APPROVED');
INSERT INTO leave_request(request_id, leave_type_id, start_date, end_date, day_count, balance_applied) VALUES
    (950001,3,CURRENT_DATE+1,CURRENT_DATE+1,1,TRUE),
    (950002,3,CURRENT_DATE,CURRENT_DATE,1,TRUE),
    (950003,3,CURRENT_DATE-1,CURRENT_DATE-1,1,TRUE);

SELECT pg_temp.expect_value('gelecekteki izni sahibi iptal edebilir',
    $$SELECT public.workdesk_apply_request_effect(950001,1042,NULL,TRUE)$$, 'CANCELLED', 'workdesk_app');
SELECT pg_temp.expect_error('başlangıç günü sahibi iptal edemez',
    $$SELECT public.workdesk_apply_request_effect(950002,1042,NULL,TRUE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_error('geçmiş izni sahibi iptal edemez',
    $$SELECT public.workdesk_apply_request_effect(950003,1042,NULL,TRUE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_value('reddedilen iptaller gün iade etmedi',
    $$SELECT bool_and(balance_applied)::text FROM leave_request WHERE request_id IN (950002,950003)$$, 'true');
SELECT pg_temp.expect_error('ADMIN yetkisi İK yerine geçmez',
    $$SELECT public.workdesk_apply_request_effect(950002,412,NULL,TRUE)$$, 'P0001', 'workdesk_app');
INSERT INTO employee_role(employee_id,role_id) VALUES(1042,4);
SELECT pg_temp.expect_error('İK kendi başlamış iznini iptal edemez',
    $$SELECT public.workdesk_apply_request_effect(950002,1042,NULL,TRUE)$$, 'P0001', 'workdesk_app');
DELETE FROM employee_role WHERE employee_id=1042 AND role_id=4;
DELETE FROM employee_role WHERE employee_id=150 AND role_id=4;
SELECT pg_temp.expect_error('kaldırılmış İK rolü iptal edemez',
    $$SELECT public.workdesk_apply_request_effect(950002,150,NULL,TRUE)$$, 'P0001', 'workdesk_app');
INSERT INTO employee_role(employee_id,role_id) VALUES(150,4);
UPDATE employee SET is_active=FALSE WHERE employee_id=150;
SELECT pg_temp.expect_error('pasif İK hesabı iptal edemez',
    $$SELECT public.workdesk_apply_request_effect(950002,150,NULL,TRUE)$$, 'P0001', 'workdesk_app');
UPDATE employee SET is_active=TRUE WHERE employee_id=150;
SELECT pg_temp.expect_value('güncel İK başlayan izni düzeltebilir',
    $$SELECT public.workdesk_apply_request_effect(950002,150,NULL,TRUE)$$, 'CANCELLED', 'workdesk_app');
SELECT pg_temp.expect_value('güncel İK geçmiş izni düzeltebilir',
    $$SELECT public.workdesk_apply_request_effect(950003,150,NULL,TRUE)$$, 'CANCELLED', 'workdesk_app');
SELECT pg_temp.expect_error('ikinci İK iadesi reddedilir',
    $$SELECT public.workdesk_apply_request_effect(950002,150,NULL,TRUE)$$, 'P0001', 'workdesk_app');
SELECT pg_temp.expect_value('iade denetim kaydı gerçek İK aktörünü içerir',
    $$SELECT actor_id::text FROM audit_log WHERE entity_name='leave_balance'
      AND entity_id LIKE '1042/3/%' ORDER BY log_id DESC LIMIT 1$$, '150');

ROLLBACK;
\echo 'OK: 05_leave_cancellation.sql'
