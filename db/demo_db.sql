-- WorkDesk: veritabanı demosu (YAPILACAKLAR §7, adım 9–11). Tek dosya; üç bölüm de sırayla çalışır, istenirse bölüm bölüm kopyalanır.
-- Hiçbir bölüm kalıcı veri bırakmaz: her şey transaction içinde yapılır ve ROLLBACK ile biter.
--
-- Çalıştırma (backend/ klasöründen, veritabanı sahibi hesabıyla):
--   docker compose --profile local-db exec -T db psql -U postgres -d workdesk -X < ../db/demo_db.sql
-- Etkileşimli kullanım (bölüm bölüm yapıştırmak için):
--   docker compose --profile local-db exec db psql -U postgres -d workdesk
--
-- Adım 11'in gösterimi toplu veri gerektirir (data-gen ya da db/perf/gen_perf_data.sql): küçük seed'de tablolar küçük olduğundan
-- PostgreSQL indeks olsa bile sıralı taramayı seçer ve fark görünmez.
\set ON_ERROR_STOP off
\pset pager off
\pset null '∅'
\timing off

\echo
\echo '============================================================================'
\echo ' ADIM 9: Çakışan araç rezervasyonu -> EXCLUDE kısıtı (23P01), ROLLBACK'
\echo '============================================================================'
\echo ' Aynı araç, aynı saatlerde iki aktif talebe atanamaz. Kısıt veritabanındadır: uygulama atlansa da çalışır.'
BEGIN;
SELECT min(employee_id) AS emp FROM employee WHERE is_active \gset
SELECT min(vehicle_id)  AS veh FROM vehicle   WHERE status = 'AVAILABLE' \gset

INSERT INTO request (requester_id, request_type, title, status) VALUES (:emp, 'VEHICLE', 'Demo araç talebi A', 'PENDING') RETURNING request_id AS talep_a \gset
INSERT INTO vehicle_request (request_id, vehicle_id, start_at, end_at, destination)
VALUES (:talep_a, :veh, now() + interval '90 days', now() + interval '90 days 4 hours', 'Ankara');
\echo '-> A talebi araca atandı (90 gün sonrası, 4 saatlik).'

INSERT INTO request (requester_id, request_type, title, status) VALUES (:emp, 'VEHICLE', 'Demo araç talebi B', 'PENDING') RETURNING request_id AS talep_b \gset
\echo '-> B talebi AYNI aracı, çakışan saatlerde (A başladıktan 1 saat sonra) istiyor:'
INSERT INTO vehicle_request (request_id, vehicle_id, start_at, end_at, destination)
VALUES (:talep_b, :veh, now() + interval '90 days 1 hour', now() + interval '90 days 5 hours', 'İzmir');
ROLLBACK;
\echo '-> Hata: vehicle_request_vehicle_id_tstzrange_excl. Transaction geri alındı; A talebi de kaydedilmedi.'
\echo ' (Kısıt yalnızca AKTİF rezervasyonlar içindir: reddedilen/iptal edilen talep is_active = FALSE olur ve aracı serbest bırakır.)'

\echo
\echo '============================================================================'
\echo ' ADIM 10: Sınırlı rollerle ham tablo erişimi -> permission denied (42501)'
\echo '============================================================================'
\echo ' Backend süper kullanıcıyla değil, işleme göre ayrılmış 8 sınırlı rolle bağlanır. Aynı kimlikle deneyelim.'

\echo
\echo '--- workdesk_reporting: ham tablo okuyamaz ---'
BEGIN; SET LOCAL ROLE workdesk_reporting;
SELECT count(*) FROM employee;
ROLLBACK;
\echo '--- ... ama izin verilen rapor view''ını okuyabilir ---'
BEGIN; SET LOCAL ROLE workdesk_reporting;
SELECT dept_name, to_char(month, 'YYYY-MM') AS ay, request_count, total_try FROM v_department_monthly_spend ORDER BY month DESC, total_try DESC NULLS LAST LIMIT 5;
ROLLBACK;

\echo
\echo '--- workdesk_chatbot: masraf kalemlerini okuyamaz ---'
BEGIN; SET LOCAL ROLE workdesk_chatbot;
SELECT * FROM expense_item LIMIT 1;
ROLLBACK;
\echo '--- ... ama asistana açılan menü view''ını okuyabilir ---'
BEGIN; SET LOCAL ROLE workdesk_chatbot;
SELECT cafeteria_name, meal_period, dish_name FROM v_chatbot_menu ORDER BY menu_date DESC LIMIT 3;
ROLLBACK;

\echo
\echo '--- workdesk_app: kendine rol atayamaz, ödeme kaydı giremez ---'
BEGIN; SET LOCAL ROLE workdesk_app;
INSERT INTO employee_role (employee_id, role_id) VALUES (1, 7);
ROLLBACK;
BEGIN; SET LOCAL ROLE workdesk_app;
INSERT INTO reimbursement_payment (request_id, amount_try, paid_by) VALUES (1, 1, 1);
ROLLBACK;

\echo
\echo '--- workdesk_hr: uygulama rolü atayamaz (ADMIN\'e ait); parola özetini okuyamaz ---'
BEGIN; SET LOCAL ROLE workdesk_hr;
INSERT INTO employee_role (employee_id, role_id) VALUES (1, 7);
ROLLBACK;
BEGIN; SET LOCAL ROLE workdesk_hr;
SELECT password_hash FROM user_account LIMIT 1;
ROLLBACK;

\echo
\echo '--- denetim kaydı hiçbir servis rolüyle (ve sahibiyle bile) değiştirilemez ---'
BEGIN; SET LOCAL ROLE workdesk_app;
UPDATE audit_log SET new_value = 'sahte' WHERE log_id = (SELECT min(log_id) FROM audit_log);
ROLLBACK;
BEGIN;
UPDATE audit_log SET new_value = 'sahte' WHERE log_id = (SELECT min(log_id) FROM audit_log);
ROLLBACK;
\echo '-> İlk üçü GRANT sınırı (permission denied); sonuncusu tetikleyici (audit_log kayıtları değiştirilemez).'

\echo
\echo '============================================================================'
\echo ' ADIM 11: İndeksli / indekssiz EXPLAIN ANALYZE'
\echo '============================================================================'
\echo ' Sorgu: "Taleplerim" ekranı = bir çalışanın son 50 talebi. İndeks: idx_request_requester (requester_id, created_at DESC).'
SELECT requester_id AS calisan FROM request GROUP BY requester_id ORDER BY count(*) DESC, requester_id LIMIT 1 \gset
SELECT count(*) AS toplam_talep, count(*) FILTER (WHERE requester_id = :calisan) AS bu_calisanin FROM request;

\echo
\echo '--- 1) İNDEKSLİ (mevcut şema) ---'
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF)
SELECT request_id, title, status, created_at FROM request WHERE requester_id = :calisan ORDER BY created_at DESC LIMIT 50;

\echo
\echo '--- 2) İNDEKSSİZ (indeks bu transaction içinde kaldırılır, sonunda ROLLBACK ile geri gelir) ---'
BEGIN;
DROP INDEX idx_request_requester;
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF)
SELECT request_id, title, status, created_at FROM request WHERE requester_id = :calisan ORDER BY created_at DESC LIMIT 50;
ROLLBACK;
SELECT indexname FROM pg_indexes WHERE indexname = 'idx_request_requester';
\echo '-> İndeks yerinde (ROLLBACK). Paralel Seq Scan + Sort yerine Index Scan: okunan sayfa sayısına (Buffers) ve süreye bakın.'

\echo
\echo '--- Ek örnek: bir sohbetin mesaj geçmişi (idx_chat_msg_session) ---'
SELECT session_id AS oturum FROM chat_message GROUP BY session_id ORDER BY count(*) DESC, session_id LIMIT 1 \gset
EXPLAIN (ANALYZE, COSTS OFF)
SELECT message_id, sender, content FROM chat_message WHERE session_id = :oturum ORDER BY created_at;
BEGIN;
DROP INDEX idx_chat_msg_session;
EXPLAIN (ANALYZE, COSTS OFF)
SELECT message_id, sender, content FROM chat_message WHERE session_id = :oturum ORDER BY created_at;
ROLLBACK;

\echo
\echo '--- Karşı örnek: indeks her zaman hızlandırmaz (Q8, aday indeks ölçümde 0,7x idi, eklenmedi; bkz. db/perf/ANALYSIS.md) ---'
\echo ' Toplu analitik sorgular tablonun büyük kısmını okuduğu için PostgreSQL sıralı taramayı doğru olarak seçer.'
