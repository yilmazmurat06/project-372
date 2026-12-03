-- Rol yetkileri. "OK" satırları backend'in (backend/workdesk/*.py) o havuzda gerçekten çalıştırdığı SQL'lerdir;
-- "DENY" satırları docs/proje/YETKILENDIRME_MODELI.md §9 kabul testleridir (demo adım 10: ham tabloya erişim -> permission denied).
\set ON_ERROR_STOP on
\ir _helpers.sql
BEGIN;

-- Fixture (süper kullanıcı): bir masraf taslağı + adım + bildirim + sohbet oturumu
INSERT INTO request (request_id, requester_id, project_id, request_type, title, status) VALUES
    (920001, 1042, 11, 'EXPENSE', 'yetki test masrafı', 'DRAFT'),
    (920002, 1042, 11, 'EXPENSE', 'onaylı masraf', 'APPROVED'),
    (920003, 1042, 11, 'VEHICLE', 'araç', 'PENDING');
INSERT INTO expense_request (request_id, business_purpose) VALUES (920001, 't'), (920002, 't');
INSERT INTO vehicle_request (request_id, start_at, end_at, destination) VALUES (920003, now() + interval '5 days', now() + interval '5 days 2 hours', 'x');
INSERT INTO expense_item (request_id, item_no, category_id, spent_on, amount, currency_code) VALUES
    (920001, 1, 1, CURRENT_DATE - 2, 50, 'EUR'), (920002, 1, 1, CURRENT_DATE - 2, 80, 'TRY');
INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256)
    VALUES (920001, 1, 'receipts/g1.jpg', 'image/jpeg', 10, repeat('1', 64)), (920002, 1, 'receipts/g2.jpg', 'image/jpeg', 10, repeat('2', 64));
INSERT INTO approval_step (request_id, step_no, approver_id, status, activated_at) VALUES (920003, 1, 205, 'PENDING', now());
INSERT INTO notification (notification_id, recipient_id, request_id, message) VALUES (920001, 1042, 920001, 'test');
INSERT INTO chat_session (session_id, employee_id) VALUES (920001, 1042);
INSERT INTO audit_log (log_id, actor_id, entity_name, entity_id, action) VALUES (920001, 1042, 't', '1', 'INSERT');

-- ===========================================================================
\echo '--- workdesk_app'
-- ===========================================================================
\set R workdesk_app
SELECT pg_temp.expect_ok('app: kimlik doğrulama (kullanıcı + parola özeti)', $$SELECT u.employee_id, u.password_hash FROM user_account u JOIN employee e USING (employee_id) WHERE u.username = 'mert.kaya' AND e.is_active = TRUE$$, :'R');
SELECT pg_temp.expect_ok('app: son giriş zamanı', $$UPDATE user_account SET last_login_at = now() WHERE employee_id = 1042$$, :'R');
SELECT pg_temp.expect_ok('app: load_user roller', $$SELECT r.code FROM employee_role er JOIN app_role r USING (role_id) WHERE er.employee_id = 1042$$, :'R');
SELECT pg_temp.expect_ok('app: talep + alt tür oluşturma (RETURNING + sequence)', $$WITH r AS (INSERT INTO request (request_type, title, description, priority, project_id, requester_id) VALUES ('LEAVE', 't', NULL, 'NORMAL', 11, 1042) RETURNING request_id) INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count) SELECT request_id, 1, CURRENT_DATE, CURRENT_DATE, 1 FROM r$$, :'R');
SELECT pg_temp.expect_error('app: talep türünü güncelleyemez', $$UPDATE request SET request_type = 'LEAVE' WHERE request_id = 920001$$, '42501', :'R');
SELECT pg_temp.expect_ok('app: taslak güncelleme (backend, request_type SET edilmez)', $$UPDATE request SET title = 'y', description = NULL, priority = 'LOW', project_id = 11, updated_at = now() WHERE request_id = 920001$$, :'R');
SELECT pg_temp.expect_ok('app: talep kilitleme', $$SELECT * FROM request WHERE request_id = 920001 FOR UPDATE$$, :'R');
SELECT pg_temp.expect_ok('app: masraf kalemi upsert', $$INSERT INTO expense_item (request_id, item_no, category_id, spent_on, merchant, amount, currency_code, description) VALUES (920001, 2, 1, CURRENT_DATE, 'm', 10, 'TRY', 'd') ON CONFLICT (request_id, item_no) DO UPDATE SET category_id = excluded.category_id, amount = excluded.amount$$, :'R');
SELECT pg_temp.expect_ok('app: fiş ekleme', $$INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256) VALUES (920001, 2, 'receipts/g3.jpg', 'image/jpeg', 10, repeat('3', 64)) RETURNING file_id$$, :'R');
SELECT pg_temp.expect_ok('app: fiş değiştirme', $$UPDATE receipt_file SET storage_path = 'receipts/g4.jpg', mime_type = 'image/png', size_bytes = 11, sha256 = repeat('4', 64), uploaded_at = now() WHERE request_id = 920001 AND item_no = 2$$, :'R');
SELECT pg_temp.expect_ok('app: taslak kalem silme (fiş CASCADE ile gider)', $$DELETE FROM expense_item WHERE request_id = 920001 AND item_no = 2$$, :'R');
SELECT pg_temp.expect_value('app: CASCADE fişi sildi', $$SELECT count(*)::text FROM receipt_file WHERE request_id = 920001 AND item_no = 2$$, '0');
SELECT pg_temp.expect_ok('app: onay adımı oluşturma', $$INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id) VALUES (920001, 1, NULL, 7)$$, :'R');
SELECT pg_temp.expect_ok('app: durum + adım aktivasyonu', $$UPDATE request SET status = 'PENDING', updated_at = now() WHERE request_id = 920001; UPDATE approval_step SET status = 'PENDING', activated_at = now() WHERE request_id = 920001 AND step_no = 1$$, :'R');
SELECT pg_temp.expect_ok('app: karar yazma', $$UPDATE approval_step SET status = 'REJECTED', decided_by_id = 413, delegation_id = NULL, decided_at = now(), comment = 'x' WHERE request_id = 920001 AND step_no = 1$$, :'R');
SELECT pg_temp.expect_ok('app: red sonrası araç serbest bırakma', $$UPDATE vehicle_request SET is_active = FALSE WHERE request_id = 920003$$, :'R');
SELECT pg_temp.expect_ok('app: talep kapatma', $$UPDATE request SET status = 'REJECTED', updated_at = now(), closed_at = CASE WHEN 'REJECTED' = 'PENDING' THEN NULL ELSE now() END WHERE request_id = 920001$$, :'R');
SELECT pg_temp.expect_ok('app: bildirim + audit', $$INSERT INTO notification (recipient_id, request_id, message) VALUES (1042, 920001, 'x'); INSERT INTO audit_log (actor_id, entity_name, entity_id, action, old_value, new_value) VALUES (1042, 'request', '1', 'UPDATE', 'a', 'b')$$, :'R');
SELECT pg_temp.expect_ok('app: bildirim okundu işareti', $$UPDATE notification SET is_read = TRUE WHERE notification_id = 920001 AND recipient_id = 1042 RETURNING notification_id$$, :'R');
SELECT pg_temp.expect_ok('app: vekâlet oluşturma', $$INSERT INTO approval_delegation (delegator_id, delegate_id, start_date, end_date, request_type, reason) VALUES (101, 233, CURRENT_DATE, CURRENT_DATE + 2, NULL, 'x') RETURNING delegation_id$$, :'R');
SELECT pg_temp.expect_ok('app: karar için vekâlet satırını kilitleme', $$SELECT delegation_id FROM approval_delegation WHERE delegator_id = 101 AND delegate_id = 233 AND CURRENT_DATE BETWEEN start_date AND end_date FOR SHARE$$, :'R');
SELECT pg_temp.expect_ok('app: kullanılmamış vekâleti silme', $$DELETE FROM approval_delegation WHERE delegator_id = 101 AND delegate_id = 233$$, :'R');
SELECT pg_temp.expect_error('app: vekâletin kişisi değiştirilemez', $$UPDATE approval_delegation SET delegate_id = 1043 WHERE delegator_id = 101$$, '42501', :'R');
SELECT pg_temp.expect_ok('app: onay kutusu sorgusu', $$SELECT r.*, s.step_no, s.approver_id, s.approver_role_id FROM request r JOIN approval_step s USING (request_id) WHERE r.status = 'PENDING' AND s.status = 'PENDING' AND r.requester_id <> 1 AND (s.approver_id = 205 OR EXISTS (SELECT 1 FROM employee_role er WHERE er.employee_id = 205 AND er.role_id = s.approver_role_id) OR EXISTS (SELECT 1 FROM approval_delegation d WHERE d.delegator_id = s.approver_id AND d.delegate_id = 205 AND CURRENT_DATE BETWEEN d.start_date AND d.end_date)) LIMIT 5$$, :'R');
SELECT pg_temp.expect_ok('app: izin bakiyesi, lisans, katalog okuma', $$SELECT b.*, t.name, b.entitled_days - b.used_days FROM leave_balance b JOIN leave_type t USING (leave_type_id) WHERE b.employee_id = 1042; SELECT l.*, p.vendor FROM software_license l JOIN software_product p USING (product_id) LIMIT 1; SELECT * FROM vehicle; SELECT * FROM currency; SELECT * FROM cafeteria; SELECT * FROM app_role; SELECT * FROM expense_category; SELECT * FROM leave_type; SELECT * FROM software_product$$, :'R');
SELECT pg_temp.expect_ok('app: araç takvimi', $$SELECT start_at, end_at FROM vehicle_request WHERE vehicle_id = 1 AND is_active = TRUE AND start_at < CAST(CURRENT_DATE AS date) + INTERVAL '1 day'$$, :'R');
SELECT pg_temp.expect_ok('app: menü + puan upsert', $$SELECT m.menu_id, c.name, d.*, (SELECT string_agg(a.name, ',') FROM dish_allergen da JOIN allergen a USING (allergen_id) WHERE da.dish_id = d.dish_id), (SELECT AVG(rating) FROM meal_rating r WHERE r.menu_id = m.menu_id AND r.dish_id = d.dish_id) FROM daily_menu m JOIN cafeteria c USING (cafeteria_id) JOIN menu_item mi USING (menu_id) JOIN dish d USING (dish_id) LIMIT 3; INSERT INTO meal_rating (employee_id, menu_id, dish_id, rating, comment) VALUES (1042, 7001, 1, 4, 'a') ON CONFLICT (employee_id, menu_id, dish_id) DO UPDATE SET rating = excluded.rating, comment = excluded.comment, rated_at = now()$$, :'R');
SELECT pg_temp.expect_ok('app: sohbet oturumu + geçmiş', $$INSERT INTO chat_session (employee_id) VALUES (1042) RETURNING session_id; SELECT * FROM chat_session WHERE employee_id = 1042; SELECT * FROM chat_message WHERE session_id = 920001; SELECT doc_id, chunk_no FROM chat_message_source WHERE message_id = 1$$, :'R');
SELECT pg_temp.expect_ok('app: departman başkanı rapor kapsamı', $$SELECT dept_id FROM department WHERE head_employee_id = 205$$, :'R');
SELECT pg_temp.expect_ok('app: hiyerarşi okuma (resolve_person)', $$SELECT manager_id, dept_id FROM employee WHERE employee_id = 1042; SELECT head_employee_id, parent_dept_id FROM department WHERE dept_id = 2; SELECT lead_employee_id FROM project WHERE project_id = 11; SELECT 1 FROM project_member pm JOIN project p USING (project_id) WHERE pm.employee_id = 1042$$, :'R');
SELECT pg_temp.expect_error('app: rol atayamaz', $$INSERT INTO employee_role (employee_id, role_id) VALUES (1042, 7)$$, '42501', :'R');
SELECT pg_temp.expect_error('app: rol silemez', $$DELETE FROM employee_role WHERE employee_id = 412$$, '42501', :'R');
SELECT pg_temp.expect_error('app: ödeme ekleyemez', $$INSERT INTO reimbursement_payment (request_id, amount_try, paid_by) VALUES (920002, 80, 310)$$, '42501', :'R');
SELECT pg_temp.expect_error('app: ödeme değiştiremez', $$UPDATE reimbursement_payment SET amount_try = amount_try WHERE FALSE$$, '42501', :'R');
SELECT pg_temp.expect_error('app: izin bakiyesini doğrudan değiştiremez', $$UPDATE leave_balance SET used_days = 0 WHERE employee_id = 1042$$, '42501', :'R');
SELECT pg_temp.expect_error('app: lisans oluşturamaz', $$INSERT INTO software_license (product_id, employee_id, start_date, unit_monthly_cost) VALUES (1, 1042, CURRENT_DATE, 0)$$, '42501', :'R');
SELECT pg_temp.expect_error('app: audit_log UPDATE', $$UPDATE audit_log SET action = action WHERE FALSE$$, '42501', :'R');
SELECT pg_temp.expect_error('app: audit_log DELETE', $$DELETE FROM audit_log WHERE FALSE$$, '42501', :'R');
SELECT pg_temp.expect_error('app: audit_log okuyamaz', $$SELECT * FROM audit_log$$, '42501', :'R');
SELECT pg_temp.expect_error('app: çalışan kaydı değiştiremez', $$UPDATE employee SET is_active = FALSE WHERE employee_id = 1042$$, '42501', :'R');
SELECT pg_temp.expect_error('app: katalog yönetemez (araç)', $$UPDATE vehicle SET status = 'RETIRED' WHERE vehicle_id = 1$$, '42501', :'R');
SELECT pg_temp.expect_error('app: onay kuralı değiştiremez', $$UPDATE approval_rule SET approver_kind = 'HR' WHERE rule_id = 1$$, '42501', :'R');
SELECT pg_temp.expect_error('app: talep silemez', $$DELETE FROM request WHERE request_id = 920001$$, '42501', :'R');
SELECT pg_temp.expect_error('app: talep sahibini değiştiremez', $$UPDATE request SET requester_id = 1043 WHERE request_id = 920001$$, '42501', :'R');
SELECT pg_temp.expect_error('app: kullanıcı adı/parola değiştiremez', $$UPDATE user_account SET password_hash = 'x' WHERE employee_id = 1042$$, '42501', :'R');
SELECT pg_temp.expect_error('app: DDL (CREATE TABLE)', $$CREATE TABLE public.hack (x int)$$, '42501', :'R');
-- Arayüz okuma uçları (backend/workdesk/main.py /me, /me/projects, /menus; directory.py /employees)
SELECT pg_temp.expect_ok('app: /me profil (ad, soyad, departman)', $$SELECT e.employee_id, e.dept_id, e.first_name, e.last_name, d.name AS department_name FROM employee e JOIN department d USING (dept_id) WHERE e.employee_id = 1042$$, :'R');
SELECT pg_temp.expect_ok('app: /me/projects güncel aktif üyelikler', $$SELECT p.project_id, p.code, p.name, pm.role_in_project FROM project_member pm JOIN project p USING (project_id) WHERE pm.employee_id = 1042 AND pm.joined_at <= CURRENT_DATE AND (pm.left_at IS NULL OR pm.left_at > CURRENT_DATE) AND p.status = 'ACTIVE' ORDER BY p.code$$, :'R');
SELECT pg_temp.expect_ok('app: çalışan arama (vekil seçimi, unvan adıyla)', $$SELECT e.employee_id, e.first_name, e.last_name, e.dept_id, d.name AS department_name, j.name AS job_title, e.is_active FROM employee e JOIN department d USING (dept_id) JOIN job_title j USING (job_title_id) LEFT JOIN user_account u USING (employee_id) WHERE u.employee_id IS NOT NULL AND e.employee_id <> 205 AND e.is_active = TRUE AND ((e.first_name || ' ' || e.last_name) ILIKE '%mert%' ESCAPE '!' OR u.username ILIKE '%mert%' ESCAPE '!') ORDER BY e.last_name, e.first_name, e.employee_id LIMIT 20$$, :'R');
SELECT pg_temp.expect_ok('app: /menus ortalama + kişisel puan (my_rating)', $$SELECT m.menu_id, m.menu_date, m.meal_period, c.name AS cafeteria_name, d.*, (SELECT string_agg(a.name, ', ' ORDER BY a.name) FROM dish_allergen da JOIN allergen a USING (allergen_id) WHERE da.dish_id = d.dish_id) AS allergens, (SELECT AVG(rating) FROM meal_rating r WHERE r.menu_id = m.menu_id AND r.dish_id = d.dish_id) AS rating, mine.rating AS my_rating FROM daily_menu m JOIN cafeteria c USING (cafeteria_id) JOIN menu_item mi USING (menu_id) JOIN dish d USING (dish_id) LEFT JOIN meal_rating mine ON mine.menu_id = m.menu_id AND mine.dish_id = d.dish_id AND mine.employee_id = 1042 WHERE m.menu_date BETWEEN CURRENT_DATE - 6 AND CURRENT_DATE ORDER BY m.menu_date, m.menu_id, d.dish_id$$, :'R');
SELECT pg_temp.expect_error('app: unvan tablosunda yalnız numara/ad okunur (level kapalı)', $$SELECT level FROM job_title$$, '42501', :'R');
SELECT pg_temp.expect_error('app: hesap özetinde son giriş zamanı kapalı', $$SELECT last_login_at FROM user_account$$, '42501', :'R');

-- ===========================================================================
\echo '--- workdesk_hr'
-- ===========================================================================
\set R workdesk_hr
SELECT pg_temp.expect_ok('hr: load_user', $$SELECT e.employee_id, e.dept_id FROM employee e JOIN user_account u ON u.employee_id = e.employee_id WHERE e.employee_id = 150 AND e.is_active; SELECT r.code FROM employee_role er JOIN app_role r USING (role_id) WHERE er.employee_id = 150$$, :'R');
SELECT pg_temp.expect_ok('hr: çalışan oluşturma', $$INSERT INTO employee (first_name, last_name, email, phone, hire_date, dept_id, manager_id, job_title_id, employment_type, is_active) VALUES ('A', 'B', 'a.b@bem.com.tr', NULL, CURRENT_DATE, 2, 205, 1, 'FULL_TIME', TRUE) RETURNING employee_id$$, :'R');
SELECT pg_temp.expect_ok('hr: çalışan güncelleme / pasifleştirme', $$SELECT * FROM employee WHERE employee_id = 1043 FOR UPDATE; UPDATE employee SET first_name = 'Aylin', last_name = 'Çelik', email = 'aylin.celik@bem.com.tr', phone = NULL, hire_date = '2024-03-04', dept_id = 2, manager_id = 205, job_title_id = 1, employment_type = 'FULL_TIME', is_active = TRUE WHERE employee_id = 1043$$, :'R');
SELECT pg_temp.expect_ok('hr: izin türü oluşturma/güncelleme', $$INSERT INTO leave_type (name, annual_quota, is_paid) VALUES ('Doğum İzni', 112, TRUE) RETURNING leave_type_id; UPDATE leave_type SET annual_quota = 15 WHERE leave_type_id = 1$$, :'R');
SELECT pg_temp.expect_ok('hr: yeni hesap açma (INSERT)', $$INSERT INTO employee (first_name, last_name, email, hire_date, dept_id, job_title_id, employment_type) VALUES ('Yeni', 'Kisi', 'y.k@bem.com.tr', CURRENT_DATE, 2, 1, 'FULL_TIME'); INSERT INTO user_account (employee_id, username, password_hash) SELECT employee_id, 'yeni.kisi', 'h' FROM employee WHERE email = 'y.k@bem.com.tr'$$, :'R');
SELECT pg_temp.expect_ok('hr: parola sıfırlama (parametreli ON CONFLICT)', $$INSERT INTO user_account (employee_id, username, password_hash) VALUES (1043, 'aylin.celik', 'h') ON CONFLICT (employee_id) DO UPDATE SET username = 'aylin.celik', password_hash = 'h2'$$, :'R');
-- UYUMSUZLUK (backend/workdesk/admin.py account()): "SET password_hash = excluded.password_hash" PostgreSQL'de o kolonda SELECT
-- yetkisi ister. HR'nin parola özetlerini okuyabilmesini kabul etmediğimiz için DB gevşetilmedi; backend değerleri parametre olarak bağlamalı.
SELECT pg_temp.expect_error('hr: excluded.password_hash biçimi reddedilir (özet okuma yetkisi yok)', $$INSERT INTO user_account (employee_id, username, password_hash) VALUES (1043, 'aylin.celik', 'h') ON CONFLICT (employee_id) DO UPDATE SET username = excluded.username, password_hash = excluded.password_hash$$, '42501', :'R');
SELECT pg_temp.expect_ok('hr: izin hakkı upsert', $$INSERT INTO leave_balance (employee_id, leave_type_id, year, entitled_days) VALUES (1043, 1, 2027, 14) ON CONFLICT (employee_id, leave_type_id, year) DO UPDATE SET entitled_days = excluded.entitled_days$$, :'R');
SELECT pg_temp.expect_ok('hr: mevzuat yükleme (vector cast)', $$INSERT INTO policy_document (title, version, category, effective_date, uploaded_by) VALUES ('T', '1', 'İK', CURRENT_DATE, 150) RETURNING doc_id; INSERT INTO policy_chunk (doc_id, chunk_no, content, embedding) VALUES (currval(pg_get_serial_sequence('policy_document', 'doc_id'))::int, 1, 'c', CAST(translate(array_fill(0.1::real, ARRAY[768])::text, '{}', '[]') AS vector))$$, :'R');
SELECT pg_temp.expect_ok('hr: audit ekleme', $$INSERT INTO audit_log (actor_id, entity_name, entity_id, action) VALUES (150, 'employee', '1', 'INSERT')$$, :'R');
SELECT pg_temp.expect_error('hr: uygulama rolü atayamaz', $$INSERT INTO employee_role (employee_id, role_id) VALUES (150, 7)$$, '42501', :'R');
SELECT pg_temp.expect_error('hr: parola özetini okuyamaz', $$SELECT password_hash FROM user_account$$, '42501', :'R');
SELECT pg_temp.expect_error('hr: used_days doğrudan değiştiremez', $$UPDATE leave_balance SET used_days = 0 WHERE employee_id = 1042$$, '42501', :'R');
SELECT pg_temp.expect_error('hr: masraf ödeyemez', $$INSERT INTO reimbursement_payment (request_id, amount_try, paid_by) VALUES (920002, 80, 150)$$, '42501', :'R');
SELECT pg_temp.expect_error('hr: talep okuyamaz', $$SELECT * FROM request$$, '42501', :'R');
SELECT pg_temp.expect_error('hr: çalışan silemez', $$DELETE FROM employee WHERE employee_id = 1043$$, '42501', :'R');
-- Yönetim ekranı okumaları (backend/workdesk/directory.py, İK havuzu)
SELECT pg_temp.expect_ok('hr: çalışan detayı (iletişim + hesap özeti + roller)', $$SELECT e.employee_id, e.first_name, e.last_name, e.dept_id, d.name AS department_name, j.name AS job_title, e.is_active, e.job_title_id, u.employee_id IS NOT NULL AS has_account, u.username, u.last_login_at, e.email, e.phone, e.hire_date, e.manager_id, e.employment_type FROM employee e JOIN department d USING (dept_id) JOIN job_title j USING (job_title_id) LEFT JOIN user_account u USING (employee_id) WHERE e.employee_id = 1042; SELECT r.role_id, r.code FROM employee_role er JOIN app_role r USING (role_id) WHERE er.employee_id = 1042 ORDER BY r.code$$, :'R');
SELECT pg_temp.expect_ok('hr: başka çalışanın izin bakiyeleri', $$SELECT employee_id FROM employee WHERE employee_id = 1042; SELECT b.*, t.name, b.entitled_days - b.used_days AS remaining_days FROM leave_balance b JOIN leave_type t USING (leave_type_id) WHERE b.employee_id = 1042 ORDER BY year DESC, b.leave_type_id$$, :'R');
SELECT pg_temp.expect_error('hr: hesabın tüm kolonları okunamaz (SELECT *)', $$SELECT * FROM user_account$$, '42501', :'R');

-- ===========================================================================
\echo '--- workdesk_finance'
-- ===========================================================================
\set R workdesk_finance
SELECT pg_temp.expect_ok('finance: load_user', $$SELECT e.employee_id, e.dept_id FROM employee e JOIN user_account u ON u.employee_id = e.employee_id WHERE e.employee_id = 310 AND e.is_active; SELECT r.code FROM employee_role er JOIN app_role r USING (role_id) WHERE er.employee_id = 310$$, :'R');
SELECT pg_temp.expect_ok('finance: talep kilitleme + ödeme kontrolü', $$SELECT * FROM request WHERE request_id = 920002 FOR UPDATE; SELECT payment_id FROM reimbursement_payment WHERE request_id = 920002$$, :'R');
SELECT pg_temp.expect_ok('finance: TL toplamı sorgusu (kalem + fiş + kur)', $$SELECT i.*, f.file_id, CASE WHEN i.currency_code = 'TRY' THEN 1 ELSE (SELECT rate_to_try FROM exchange_rate x WHERE x.currency_code = i.currency_code AND x.rate_date <= i.spent_on ORDER BY x.rate_date DESC LIMIT 1) END AS rate FROM expense_item i LEFT JOIN receipt_file f USING (request_id, item_no) WHERE i.request_id = 920002 ORDER BY i.item_no$$, :'R');
SELECT pg_temp.expect_ok('finance: ödeme + durum + bildirim + audit', $$INSERT INTO reimbursement_payment (request_id, amount_try, paid_by, bank_ref) VALUES (920002, 80, 310, 'B1') RETURNING payment_id; UPDATE request SET status = 'FULFILLED', updated_at = now(), closed_at = now() WHERE request_id = 920002; INSERT INTO notification (recipient_id, request_id, message) VALUES (1042, 920002, 'ok'); INSERT INTO audit_log (actor_id, entity_name, entity_id, action) VALUES (310, 'reimbursement_payment', '1', 'INSERT')$$, :'R');
SELECT pg_temp.expect_ok('finance: ödeme bekleyenler listesi', $$SELECT request_id, requester_id, title, created_at FROM request WHERE request_type = 'EXPENSE' AND status = 'APPROVED' ORDER BY request_id LIMIT 10$$, :'R');
SELECT pg_temp.expect_error('finance: ödemeyi değiştiremez', $$UPDATE reimbursement_payment SET amount_try = 1$$, '42501', :'R');
SELECT pg_temp.expect_error('finance: ödemeyi silemez', $$DELETE FROM reimbursement_payment$$, '42501', :'R');
SELECT pg_temp.expect_error('finance: rol atayamaz', $$INSERT INTO employee_role (employee_id, role_id) VALUES (310, 7)$$, '42501', :'R');
SELECT pg_temp.expect_error('finance: talep başlığı/sahibi değiştiremez', $$UPDATE request SET title = 'x' WHERE request_id = 920002$$, '42501', :'R');
SELECT pg_temp.expect_error('finance: izin bakiyesi', $$UPDATE leave_balance SET used_days = 0$$, '42501', :'R');
SELECT pg_temp.expect_error('finance: parola özeti', $$SELECT password_hash FROM user_account$$, '42501', :'R');
SELECT pg_temp.expect_error('finance: onay adımı karar yazamaz', $$UPDATE approval_step SET status = 'APPROVED' WHERE FALSE$$, '42501', :'R');
SELECT pg_temp.expect_error('finance: audit okuyamaz', $$SELECT * FROM audit_log$$, '42501', :'R');

-- ===========================================================================
\echo '--- workdesk_assets / cafeteria / management'
-- ===========================================================================
SELECT pg_temp.expect_ok('assets: araç ve yazılım kataloğu', $$INSERT INTO vehicle (plate, brand, model, seats, status) VALUES ('06 BEM 999', 'B', 'M', 5, 'AVAILABLE') RETURNING vehicle_id; SELECT * FROM vehicle WHERE vehicle_id = 1 FOR UPDATE; UPDATE vehicle SET plate = '06 BEM 101', brand = 'Renault', model = 'Megane', seats = 5, status = 'AVAILABLE' WHERE vehicle_id = 1; INSERT INTO software_product (vendor, name, license_model, monthly_cost) VALUES ('V', 'N', 'PER_SEAT', 10) RETURNING product_id$$, 'workdesk_assets');
SELECT pg_temp.expect_ok('assets: manuel lisans ataması', $$INSERT INTO software_license (product_id, employee_id, start_date, unit_monthly_cost) VALUES (1, 1042, CURRENT_DATE, 950); INSERT INTO audit_log (actor_id, entity_name, entity_id, action) VALUES (412, 'software_license', '1', 'INSERT')$$, 'workdesk_assets');
SELECT pg_temp.expect_error('assets: izin bakiyesi yok', $$SELECT * FROM leave_balance$$, '42501', 'workdesk_assets');
SELECT pg_temp.expect_error('assets: ödeme yok', $$INSERT INTO reimbursement_payment (request_id, amount_try, paid_by) VALUES (920002, 1, 310)$$, '42501', 'workdesk_assets');
SELECT pg_temp.expect_error('assets: rol atayamaz', $$INSERT INTO employee_role (employee_id, role_id) VALUES (412, 7)$$, '42501', 'workdesk_assets');

SELECT pg_temp.expect_ok('cafeteria: yemek/menü yönetimi', $$INSERT INTO dish (name, category, calories, is_vegetarian) VALUES ('Yeni', 'Ana', 100, TRUE) RETURNING dish_id; INSERT INTO allergen (name) VALUES ('Fıstık') RETURNING allergen_id; INSERT INTO daily_menu (cafeteria_id, menu_date, meal_period) VALUES (2, CURRENT_DATE + 1, 'LUNCH') RETURNING menu_id; INSERT INTO menu_item (menu_id, dish_id) VALUES (7002, 2) ON CONFLICT DO NOTHING; DELETE FROM menu_item WHERE menu_id = 7002 AND dish_id = 2; INSERT INTO dish_allergen (dish_id, allergen_id) VALUES (1, 3) ON CONFLICT DO NOTHING; DELETE FROM dish_allergen WHERE dish_id = 1 AND allergen_id = 3; INSERT INTO cafeteria (name, location) VALUES ('C', 'L') RETURNING cafeteria_id$$, 'workdesk_cafeteria');
SELECT pg_temp.expect_error('cafeteria: çalışan verisi okuyamaz', $$SELECT first_name FROM employee$$, '42501', 'workdesk_cafeteria');
SELECT pg_temp.expect_error('cafeteria: menü kalemi dışında silme (dish)', $$DELETE FROM dish WHERE dish_id = 1$$, '42501', 'workdesk_cafeteria');

SELECT pg_temp.expect_ok('management: organizasyon/proje/kural/kur yönetimi', $$INSERT INTO department (name, parent_dept_id, head_employee_id) VALUES ('Yeni Birim', 1, NULL) RETURNING dept_id; INSERT INTO job_title (name, level) VALUES ('Y', 2) RETURNING job_title_id; INSERT INTO project (code, name, dept_id, lead_employee_id, start_date, status) VALUES ('X-1', 'X', 1, 101, CURRENT_DATE, 'ACTIVE') RETURNING project_id; INSERT INTO approval_rule (request_type, step_no, approver_kind, min_amount) VALUES ('LEAVE', 3, 'HR', NULL) RETURNING rule_id; INSERT INTO expense_category (name, max_per_item) VALUES ('Yeni', 1) RETURNING category_id; INSERT INTO currency (currency_code, name, symbol) VALUES ('JPY', 'Yen', '¥') ON CONFLICT (currency_code) DO UPDATE SET name = excluded.name, symbol = excluded.symbol; INSERT INTO exchange_rate (currency_code, rate_date, rate_to_try) VALUES ('EUR', CURRENT_DATE, 40) ON CONFLICT (currency_code, rate_date) DO UPDATE SET rate_to_try = excluded.rate_to_try$$, 'workdesk_management');
SELECT pg_temp.expect_ok('management: rol atama/geri alma + proje üyeliği', $$INSERT INTO employee_role (employee_id, role_id) VALUES (233, 5) ON CONFLICT DO NOTHING; DELETE FROM employee_role WHERE employee_id = 233 AND role_id = 5; INSERT INTO project_member (project_id, employee_id, joined_at, left_at, role_in_project) VALUES (12, 1042, CURRENT_DATE, NULL, 'x') ON CONFLICT (project_id, employee_id, joined_at) DO UPDATE SET left_at = excluded.left_at, role_in_project = excluded.role_in_project; SELECT * FROM department WHERE dept_id = 1 FOR UPDATE$$, 'workdesk_management');
SELECT pg_temp.expect_ok('management: mevzuat yükleme', $$INSERT INTO policy_document (title, version, category, effective_date, uploaded_by) VALUES ('M', '1', 'X', CURRENT_DATE, 412) RETURNING doc_id$$, 'workdesk_management');
SELECT pg_temp.expect_error('management: ödeme yapamaz (ADMIN finans yetkisi kazanmaz)', $$INSERT INTO reimbursement_payment (request_id, amount_try, paid_by) VALUES (920002, 1, 412)$$, '42501', 'workdesk_management');
SELECT pg_temp.expect_error('management: çalışan kaydı değiştiremez (HR işi)', $$UPDATE employee SET is_active = FALSE WHERE employee_id = 1042$$, '42501', 'workdesk_management');
SELECT pg_temp.expect_error('management: izin bakiyesi', $$UPDATE leave_balance SET entitled_days = 99$$, '42501', 'workdesk_management');
SELECT pg_temp.expect_error('management: parola özeti', $$SELECT password_hash FROM user_account$$, '42501', 'workdesk_management');
-- Yönetim ekranı okumaları (backend/workdesk/directory.py, management havuzu)
SELECT pg_temp.expect_ok('management: çalışan detayı (rol atama: ad, unvan, hesap özeti, roller)', $$SELECT e.employee_id, e.first_name, e.last_name, e.dept_id, d.name AS department_name, j.name AS job_title, e.is_active, e.job_title_id, u.employee_id IS NOT NULL AS has_account, u.username, u.last_login_at FROM employee e JOIN department d USING (dept_id) JOIN job_title j USING (job_title_id) LEFT JOIN user_account u USING (employee_id) WHERE e.employee_id = 1042; SELECT r.role_id, r.code FROM employee_role er JOIN app_role r USING (role_id) WHERE er.employee_id = 1042 ORDER BY r.code$$, 'workdesk_management');
SELECT pg_temp.expect_ok('management: proje listesi (departman + lider adı)', $$SELECT p.*, d.name AS department_name, e.first_name AS lead_first_name, e.last_name AS lead_last_name FROM project p JOIN department d USING (dept_id) JOIN employee e ON e.employee_id = p.lead_employee_id ORDER BY p.code LIMIT 100 OFFSET 0$$, 'workdesk_management');
SELECT pg_temp.expect_ok('management: proje üyeleri', $$SELECT project_id FROM project WHERE project_id = 11; SELECT pm.employee_id, e.first_name, e.last_name, pm.joined_at, pm.left_at, pm.role_in_project FROM project_member pm JOIN employee e USING (employee_id) WHERE pm.project_id = 11 ORDER BY e.last_name, e.first_name, pm.employee_id, pm.joined_at DESC LIMIT 100 OFFSET 0$$, 'workdesk_management');
SELECT pg_temp.expect_error('management: çalışan e-postası (İK verisi)', $$SELECT email FROM employee$$, '42501', 'workdesk_management');
SELECT pg_temp.expect_error('management: telefon/işe giriş/yönetici/istihdam türü (İK verisi)', $$SELECT phone, hire_date, manager_id, employment_type FROM employee$$, '42501', 'workdesk_management');
SELECT pg_temp.expect_error('management: çalışanın tüm kolonları okunamaz (SELECT *)', $$SELECT * FROM employee$$, '42501', 'workdesk_management');
SELECT pg_temp.expect_error('management: izin bakiyesi okuyamaz (İK verisi)', $$SELECT * FROM leave_balance$$, '42501', 'workdesk_management');
SELECT pg_temp.expect_error('management: hesabın tüm kolonları okunamaz (SELECT *)', $$SELECT * FROM user_account$$, '42501', 'workdesk_management');

-- ===========================================================================
\echo '--- workdesk_reporting (demo adım 10)'
-- ===========================================================================
SELECT pg_temp.expect_ok('reporting: departman harcama view''ı', $$SELECT * FROM v_department_monthly_spend WHERE dept_id IN (1, 2) ORDER BY dept_id, month DESC LIMIT 10$$, 'workdesk_reporting');
SELECT pg_temp.expect_ok('reporting: onay süresi view''ı', $$SELECT * FROM v_department_approval_duration WHERE dept_id IN (1, 2) ORDER BY dept_id, request_type LIMIT 10$$, 'workdesk_reporting');
SELECT pg_temp.expect_ok('reporting: lisans maliyeti view''ı', $$SELECT * FROM v_project_license_cost ORDER BY total_cost_try DESC LIMIT 10$$, 'workdesk_reporting');
SELECT pg_temp.expect_ok('reporting: kimlik kontrolü sorgusu', $$SELECT current_user AS name, rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user$$, 'workdesk_reporting');
SELECT pg_temp.expect_error('reporting: ham masraf kalemi', $$SELECT amount FROM expense_item$$, '42501', 'workdesk_reporting');
SELECT pg_temp.expect_error('reporting: parola özeti', $$SELECT password_hash FROM user_account WHERE FALSE$$, '42501', 'workdesk_reporting');
SELECT pg_temp.expect_error('reporting: çalışan tablosu', $$SELECT * FROM employee$$, '42501', 'workdesk_reporting');
SELECT pg_temp.expect_error('reporting: talep tablosu', $$SELECT * FROM request$$, '42501', 'workdesk_reporting');
SELECT pg_temp.expect_error('reporting: izin verilmeyen view (v_expense_item_try)', $$SELECT * FROM v_expense_item_try$$, '42501', 'workdesk_reporting');
SELECT pg_temp.expect_error('reporting: izin verilmeyen view (v_request_overview)', $$SELECT * FROM v_request_overview$$, '42501', 'workdesk_reporting');
SELECT pg_temp.expect_error('reporting: sohbet içerikleri', $$SELECT * FROM chat_message$$, '42501', 'workdesk_reporting');
SELECT pg_temp.expect_error('reporting: yazma', $$INSERT INTO audit_log (entity_name, entity_id, action) VALUES ('x', '1', 'INSERT')$$, '42501', 'workdesk_reporting');

-- ===========================================================================
\echo '--- workdesk_chatbot (demo adım 10)'
-- ===========================================================================
SELECT pg_temp.expect_ok('chatbot: menü view''ı', $$SELECT cafeteria_name, menu_date, meal_period, dish_name, allergens FROM v_chatbot_menu WHERE menu_date = CURRENT_DATE ORDER BY cafeteria_name, dish_name$$, 'workdesk_chatbot');
SELECT pg_temp.expect_ok('chatbot: mevzuat view''ı (vektör sıralama)', $$SELECT doc_id, chunk_no, title, version, content FROM v_chatbot_policy ORDER BY embedding <=> CAST(translate(array_fill(0.1::real, ARRAY[768])::text, '{}', '[]') AS vector) LIMIT 5$$, 'workdesk_chatbot');
SELECT pg_temp.expect_ok('chatbot: oturum sahipliği + kilit', $$SELECT session_id FROM chat_session WHERE session_id = 920001 AND employee_id = 1042; SELECT session_id FROM chat_session WHERE session_id = 920001 AND employee_id = 1042 FOR UPDATE$$, 'workdesk_chatbot');
SELECT pg_temp.expect_ok('chatbot: cevap kaydı + kaynak + oturum zamanı', $$INSERT INTO chat_message (session_id, sender, content) VALUES (920001, 'USER', 'q'); INSERT INTO chat_message (session_id, sender, content, intent, latency_ms) VALUES (920001, 'ASSISTANT', 'a', 'POLICY', 10) RETURNING message_id; UPDATE chat_session SET last_message_at = now() WHERE session_id = 920001$$, 'workdesk_chatbot');
SELECT pg_temp.expect_error('chatbot: masraf kalemleri', $$SELECT amount FROM expense_item$$, '42501', 'workdesk_chatbot');
SELECT pg_temp.expect_error('chatbot: çalışan tablosu', $$SELECT * FROM employee$$, '42501', 'workdesk_chatbot');
SELECT pg_temp.expect_error('chatbot: ham mevzuat tablosu', $$SELECT * FROM policy_chunk$$, '42501', 'workdesk_chatbot');
SELECT pg_temp.expect_error('chatbot: talep tablosu', $$SELECT * FROM request$$, '42501', 'workdesk_chatbot');
SELECT pg_temp.expect_error('chatbot: sohbet içeriğini geri okuyamaz', $$SELECT content FROM chat_message$$, '42501', 'workdesk_chatbot');
SELECT pg_temp.expect_error('chatbot: başka view (v_today_menu)', $$SELECT * FROM v_today_menu$$, '42501', 'workdesk_chatbot');
SELECT pg_temp.expect_error('chatbot: masraf verisi yazamaz', $$INSERT INTO expense_item (request_id, item_no, category_id, spent_on, amount) VALUES (920001, 9, 1, CURRENT_DATE, 1)$$, '42501', 'workdesk_chatbot');
SELECT pg_temp.expect_error('chatbot: audit yazamaz', $$INSERT INTO audit_log (entity_name, entity_id, action) VALUES ('x', '1', 'INSERT')$$, '42501', 'workdesk_chatbot');

-- ===========================================================================
\echo '--- Genel: runtime rolleri güvenli yapılandırılmış'
-- ===========================================================================
SELECT pg_temp.expect_value('hiçbir runtime rolü süper kullanıcı/BYPASSRLS/CREATEROLE değil',
    $$SELECT count(*)::text FROM pg_roles WHERE rolname LIKE 'workdesk\_%' AND (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)$$, '0');
SELECT pg_temp.expect_value('hiçbir runtime rolü tablo sahibi değil',
    $$SELECT count(*)::text FROM pg_tables WHERE schemaname = 'public' AND tableowner <> 'workdesk_admin'$$, '0');
SELECT pg_temp.expect_value('hiçbir runtime rolü workdesk_admin rolüne geçebilir değil (SET ROLE yolu kapalı)',
    $$SELECT count(*)::text FROM pg_roles r WHERE r.rolname LIKE 'workdesk\_%' AND r.rolname <> 'workdesk_admin' AND pg_has_role(r.rolname, 'workdesk_admin', 'MEMBER')$$, '0');
SELECT pg_temp.expect_value('runtime rolleri arasında üyelik/miras yok',
    $$SELECT count(*)::text FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.roleid WHERE r.rolname LIKE 'workdesk\_%'$$, '0');
SELECT pg_temp.expect_value('PUBLIC hiçbir uygulama tablosunda yetkili değil',
    $$SELECT count(*)::text FROM information_schema.role_table_grants WHERE table_schema = 'public' AND grantee = 'PUBLIC'$$, '0');

ROLLBACK;
\echo 'OK: 03_role_grants.sql'
