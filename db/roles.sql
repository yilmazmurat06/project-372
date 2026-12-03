-- WorkDesk: 9 PostgreSQL rolü ve hedefli GRANT/REVOKE (PostgreSQL 16)
-- Kaynak: docs/proje/YETKILENDIRME_MODELI.md §3 ve backend/DB_CONTRACT.md. Yetkiler backend'in gerçek SQL'lerinden türetildi.
-- Kurulum sırası: schema.sql -> integrity.sql -> functions.sql -> views.sql -> roles.sql
-- Süper kullanıcı (kurulum hesabı) ile çalıştırılır. Yeniden çalıştırılabilir (idempotent).
--
-- Parolalar bu dosyada YOKTUR. Roller parolasız oluşur; db/set-role-passwords.sh ortam değişkenlerinden atar.
-- Runtime rolleri: süper kullanıcı değil, tablo sahibi değil, BYPASSRLS yok, birbirinin yetkisini miras almaz.
-- workdesk_admin nesne sahibidir (migration/GRANT yönetimi); normal uygulama trafiğinde kullanılmaz.

-- ---------------------------------------------------------------------------
-- 1. Roller
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    r text;
BEGIN
    FOREACH r IN ARRAY ARRAY['workdesk_admin', 'workdesk_app', 'workdesk_hr', 'workdesk_finance', 'workdesk_assets',
                             'workdesk_cafeteria', 'workdesk_management', 'workdesk_reporting', 'workdesk_chatbot']
    LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('CREATE ROLE %I LOGIN', r);
        END IF;
        EXECUTE format('ALTER ROLE %I NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT', r);
    END LOOP;
END $$;

-- ---------------------------------------------------------------------------
-- 2. Nesne sahipliği: tablolar, view'lar ve fonksiyonlar workdesk_admin'e geçer.
--    SECURITY DEFINER fonksiyon bu sınırlı sahiple çalışır (süper kullanıcı değil).
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    o record;
BEGIN
    FOR o IN
        SELECT c.relname, c.relkind
        FROM pg_class c
        WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'v', 'p')
          AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype = 'e')
    LOOP
        EXECUTE format('ALTER %s public.%I OWNER TO workdesk_admin',
                       CASE o.relkind WHEN 'v' THEN 'VIEW' ELSE 'TABLE' END, o.relname);
    END LOOP;
    FOR o IN
        SELECT p.oid::regprocedure AS sig
        FROM pg_proc p
        WHERE p.pronamespace = 'public'::regnamespace
          AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')
    LOOP
        EXECUTE format('ALTER FUNCTION %s OWNER TO workdesk_admin', o.sig);
    END LOOP;
END $$;

-- ---------------------------------------------------------------------------
-- 3. Temizlik: PUBLIC'ten her şey alınır, sonra hedefli verilir
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    EXECUTE format('REVOKE ALL ON DATABASE %I FROM PUBLIC', current_database());
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO workdesk_admin, workdesk_app, workdesk_hr, workdesk_finance, '
                   'workdesk_assets, workdesk_cafeteria, workdesk_management, workdesk_reporting, workdesk_chatbot',
                   current_database());
END $$;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO workdesk_app, workdesk_hr, workdesk_finance, workdesk_assets,
    workdesk_cafeteria, workdesk_management, workdesk_reporting, workdesk_chatbot;
GRANT USAGE, CREATE ON SCHEMA public TO workdesk_admin;

REVOKE ALL ON ALL TABLES    IN SCHEMA public FROM PUBLIC, workdesk_app, workdesk_hr, workdesk_finance, workdesk_assets,
    workdesk_cafeteria, workdesk_management, workdesk_reporting, workdesk_chatbot;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, workdesk_app, workdesk_hr, workdesk_finance, workdesk_assets,
    workdesk_cafeteria, workdesk_management, workdesk_reporting, workdesk_chatbot;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;
-- pgvector operatör/dönüşüm fonksiyonları eklenti üyesidir; sorgularda gerekli oldukları için yeniden açılır.
DO $$
DECLARE p record;
BEGIN
    FOR p IN SELECT pr.oid::regprocedure AS sig FROM pg_proc pr
             WHERE pr.pronamespace = 'public'::regnamespace
               AND EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = pr.oid AND d.deptype = 'e')
    LOOP
        EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO PUBLIC', p.sig);
    END LOOP;
END $$;

-- Yeni nesneler otomatik yetki kazanmasın
ALTER DEFAULT PRIVILEGES FOR ROLE workdesk_admin IN SCHEMA public REVOKE ALL ON TABLES    FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE workdesk_admin IN SCHEMA public REVOKE ALL ON SEQUENCES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE workdesk_admin REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

-- ---------------------------------------------------------------------------
-- 4. workdesk_app: kimlik, temel çalışan işlemleri, talep/onay akışı
--    Rol atama, ödeme, katalog yönetimi, genel bakiye/lisans yazımı YOK.
-- ---------------------------------------------------------------------------
-- Kimlik: parola özeti yalnızca app giriş sorgusunda okunur
GRANT SELECT (employee_id, username, password_hash) ON user_account TO workdesk_app;
GRANT UPDATE (last_login_at)                        ON user_account TO workdesk_app;
GRANT SELECT ON employee, employee_role, app_role, department, project, project_member, approval_rule TO workdesk_app;
GRANT SELECT (job_title_id, name) ON job_title TO workdesk_app;

-- Talep akışı
GRANT SELECT, INSERT ON request TO workdesk_app;
-- request_type güncellenemez (bileşik FK zaten korur); backend taslak UPDATE'inde de SET etmez.
GRANT UPDATE (project_id, title, description, priority, status, updated_at, closed_at) ON request TO workdesk_app;
GRANT SELECT, INSERT, UPDATE ON leave_request, expense_request, software_request TO workdesk_app;
GRANT SELECT, INSERT, UPDATE ON vehicle_request TO workdesk_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON expense_item TO workdesk_app;   -- taslak kalem silme
GRANT SELECT, INSERT, UPDATE ON receipt_file TO workdesk_app;           -- kalem silinince CASCADE sahip yetkisiyle işler
GRANT SELECT, INSERT, UPDATE ON approval_step TO workdesk_app;
GRANT SELECT, INSERT ON approval_delegation TO workdesk_app;
-- Vekâleti sonlandırma: kullanılmamışsa silinir, kullanılmışsa yalnız bitiş tarihi kısaltılır (geçmiş karar korunur).
GRANT DELETE ON approval_delegation TO workdesk_app;
GRANT UPDATE (end_date) ON approval_delegation TO workdesk_app;
GRANT SELECT, INSERT ON notification TO workdesk_app;
GRANT UPDATE (is_read) ON notification TO workdesk_app;
GRANT INSERT ON audit_log TO workdesk_app;                              -- yalnızca INSERT

-- Salt okunur katalog/bakiye (yazma: kısıtlı DB fonksiyonu veya yönetim rolleri)
GRANT SELECT ON leave_type, leave_balance, software_product, software_license, vehicle, expense_category,
    currency, exchange_rate, reimbursement_payment TO workdesk_app;

-- Yemekhane okuma + puanlama
GRANT SELECT ON cafeteria, dish, allergen, dish_allergen, daily_menu, menu_item TO workdesk_app;
GRANT SELECT, INSERT ON meal_rating TO workdesk_app;
GRANT UPDATE (rating, comment, rated_at) ON meal_rating TO workdesk_app;

-- Sohbet geçmişini sunma (sahiplik kontrolüyle)
GRANT SELECT, INSERT ON chat_session TO workdesk_app;
GRANT SELECT ON chat_message, chat_message_source TO workdesk_app;

GRANT EXECUTE ON FUNCTION public.workdesk_apply_request_effect(bigint, integer, integer, boolean) TO workdesk_app;

-- ---------------------------------------------------------------------------
-- 5. workdesk_hr: çalışan, izin türü/hakkı, hesap açma, mevzuat yükleme (uygulama rolü atama YOK)
-- ---------------------------------------------------------------------------
GRANT SELECT, INSERT, UPDATE ON employee, leave_type TO workdesk_hr;
GRANT SELECT ON department, job_title, employee_role, app_role TO workdesk_hr;
GRANT SELECT (employee_id, username, last_login_at) ON user_account TO workdesk_hr;
GRANT INSERT (employee_id, username, password_hash) ON user_account TO workdesk_hr;
GRANT UPDATE (username, password_hash) ON user_account TO workdesk_hr;
GRANT SELECT ON leave_balance TO workdesk_hr;
GRANT INSERT (employee_id, leave_type_id, year, entitled_days) ON leave_balance TO workdesk_hr;
GRANT UPDATE (entitled_days) ON leave_balance TO workdesk_hr;            -- used_days yalnızca DB fonksiyonuyla değişir
GRANT SELECT, INSERT ON policy_document, policy_chunk TO workdesk_hr;
GRANT INSERT ON audit_log TO workdesk_hr;

-- ---------------------------------------------------------------------------
-- 6. workdesk_finance: onaylı masrafı okuma, ödeme ekleme, sınırlı durum güncelleme
-- ---------------------------------------------------------------------------
GRANT SELECT (employee_id, dept_id, is_active) ON employee TO workdesk_finance;
GRANT SELECT (employee_id) ON user_account TO workdesk_finance;
GRANT SELECT ON employee_role, app_role TO workdesk_finance;
GRANT SELECT ON request, expense_request, expense_item, receipt_file, exchange_rate TO workdesk_finance;
GRANT UPDATE (status, updated_at, closed_at) ON request TO workdesk_finance;
GRANT SELECT, INSERT ON reimbursement_payment TO workdesk_finance;       -- UPDATE/DELETE yok: ödenmiş masraf değişmez
GRANT INSERT ON notification, audit_log TO workdesk_finance;

-- ---------------------------------------------------------------------------
-- 7. workdesk_assets: araç/yazılım katalogları ve atamalar
-- ---------------------------------------------------------------------------
GRANT SELECT (employee_id, dept_id, is_active) ON employee TO workdesk_assets;
GRANT SELECT (employee_id) ON user_account TO workdesk_assets;
GRANT SELECT ON employee_role, app_role TO workdesk_assets;
GRANT SELECT, INSERT, UPDATE ON vehicle, software_product TO workdesk_assets;
GRANT SELECT, INSERT ON software_license TO workdesk_assets;
GRANT UPDATE (end_date) ON software_license TO workdesk_assets;
GRANT SELECT ON request, vehicle_request, software_request TO workdesk_assets;
GRANT INSERT ON audit_log TO workdesk_assets;

-- ---------------------------------------------------------------------------
-- 8. workdesk_cafeteria: yemek, alerjen, menü ve ilişki tabloları
-- ---------------------------------------------------------------------------
GRANT SELECT (employee_id, dept_id, is_active) ON employee TO workdesk_cafeteria;
GRANT SELECT (employee_id) ON user_account TO workdesk_cafeteria;
GRANT SELECT ON employee_role, app_role TO workdesk_cafeteria;
GRANT SELECT, INSERT, UPDATE ON cafeteria, dish, allergen, daily_menu TO workdesk_cafeteria;
GRANT SELECT, INSERT, DELETE ON dish_allergen, menu_item TO workdesk_cafeteria;   -- hedefli DELETE
GRANT INSERT ON audit_log TO workdesk_cafeteria;

-- ---------------------------------------------------------------------------
-- 9. workdesk_management: organizasyon, proje, uygulama rolü, onay kuralı, ortak yapılandırma, mevzuat
-- ---------------------------------------------------------------------------
GRANT SELECT (employee_id, first_name, last_name, dept_id, job_title_id, is_active) ON employee TO workdesk_management;
GRANT SELECT (employee_id, username, last_login_at) ON user_account TO workdesk_management;
GRANT SELECT ON app_role TO workdesk_management;
GRANT SELECT, INSERT ON employee_role TO workdesk_management;
GRANT DELETE ON employee_role TO workdesk_management;                      -- rol atamasını geri alma
GRANT SELECT, INSERT, UPDATE ON department, job_title, project, approval_rule, expense_category, currency,
    exchange_rate TO workdesk_management;
GRANT SELECT, INSERT ON project_member TO workdesk_management;
GRANT UPDATE (left_at, role_in_project) ON project_member TO workdesk_management;
GRANT SELECT, INSERT ON policy_document, policy_chunk TO workdesk_management;
GRANT INSERT ON audit_log TO workdesk_management;

-- ---------------------------------------------------------------------------
-- 10. workdesk_reporting: yalnızca açıkça izin verilen rapor view'ı
-- ---------------------------------------------------------------------------
GRANT SELECT ON v_department_monthly_spend, v_department_approval_duration, v_project_license_cost TO workdesk_reporting;

-- ---------------------------------------------------------------------------
-- 11. workdesk_chatbot: iki izinli view + dar sohbet kaydı
-- ---------------------------------------------------------------------------
GRANT SELECT ON v_chatbot_menu, v_chatbot_policy TO workdesk_chatbot;
GRANT SELECT (session_id, employee_id) ON chat_session TO workdesk_chatbot;
GRANT UPDATE (last_message_at) ON chat_session TO workdesk_chatbot;
GRANT INSERT ON chat_message, chat_message_source TO workdesk_chatbot;
GRANT SELECT (message_id) ON chat_message TO workdesk_chatbot;            -- INSERT ... RETURNING için

-- ---------------------------------------------------------------------------
-- 12. Sequence'lar: her rol, INSERT yetkisi olduğu tabloların serial kolonlarını kullanabilir
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    r  text;
    c  record;
BEGIN
    FOREACH r IN ARRAY ARRAY['workdesk_app', 'workdesk_hr', 'workdesk_finance', 'workdesk_assets',
                             'workdesk_cafeteria', 'workdesk_management', 'workdesk_chatbot']
    LOOP
        FOR c IN
            SELECT cl.relname, a.attname, pg_get_serial_sequence(format('public.%I', cl.relname), a.attname) AS seq
            FROM pg_class cl
            JOIN pg_attribute a ON a.attrelid = cl.oid AND a.attnum > 0 AND NOT a.attisdropped
            WHERE cl.relnamespace = 'public'::regnamespace AND cl.relkind = 'r'
              AND pg_get_serial_sequence(format('public.%I', cl.relname), a.attname) IS NOT NULL
        LOOP
            IF has_any_column_privilege(r, format('public.%I', c.relname), 'INSERT') THEN
                EXECUTE format('GRANT USAGE ON SEQUENCE %s TO %I', c.seq, r);
            END IF;
        END LOOP;
    END LOOP;
END $$;
