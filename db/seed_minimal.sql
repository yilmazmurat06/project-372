-- WorkDesk: küçük, deterministik demo/test seed'i (BEM Software Technology örnek organizasyonu)
-- docs/proje/TABLOLAR.md'deki örnek kimlikleri (101, 205, 1042, 310, 412 ...) kullanır. Backend entegrasyon testleri ve demo içindir.
-- Büyük hacimli sentetik veri (data-gen/) bu seed ile AYNI veritabanına yüklenmez: ikisinden biri seçilir.
-- Demo hesapların ortak parolası YALNIZCA yerel geliştirme içindir: db/README.md.
-- Kurulum sırası: schema.sql -> integrity.sql -> functions.sql -> views.sql -> roles.sql -> seed_minimal.sql
SET client_min_messages = warning;

BEGIN;

-- Roller (docs/proje/YETKILENDIRME_MODELI.md §2)
INSERT INTO app_role (role_id, code) VALUES
    (1, 'EMPLOYEE'), (2, 'PROJECT_LEAD'), (3, 'DEPT_HEAD'), (4, 'HR'), (5, 'FINANCE'), (6, 'CAFETERIA'), (7, 'ADMIN');

-- Organizasyon (başkanlar çalışanlar eklendikten sonra atanır)
INSERT INTO department (dept_id, name, parent_dept_id) VALUES
    (1, 'Engineering', NULL), (3, 'Finance', NULL), (4, 'Information Technology', NULL),
    (5, 'Human Resources', NULL), (6, 'Operations', NULL);
INSERT INTO department (dept_id, name, parent_dept_id) VALUES (2, 'Backend Platform', 1);

INSERT INTO job_title (job_title_id, name, level) VALUES
    (1, 'Software Engineer', 3), (2, 'Team Lead', 5), (3, 'Head of Engineering', 8), (4, 'Finance Specialist', 4),
    (5, 'IT Administrator', 4), (6, 'HR Specialist', 4), (7, 'Cafeteria Manager', 3);

-- Yönetici önce eklenir (manager_id FK)
INSERT INTO employee (employee_id, first_name, last_name, email, phone, hire_date, dept_id, manager_id, job_title_id, employment_type, is_active) VALUES
    (101,  'Ayşe',   'Demir',   'ayse.demir@bem.com.tr',   '05320000101', '2015-03-01', 1, NULL, 3, 'FULL_TIME', TRUE),
    (310,  'Selin',  'Öztürk',  'selin.ozturk@bem.com.tr', '05550000310', '2019-05-20', 3, NULL, 4, 'FULL_TIME', TRUE),
    (412,  'Can',    'Özkan',   'can.ozkan@bem.com.tr',    '05550000412', '2017-09-04', 4, NULL, 5, 'FULL_TIME', TRUE),
    (150,  'Zeynep', 'Koç',     'zeynep.koc@bem.com.tr',   '05550000150', '2018-02-12', 5, NULL, 6, 'FULL_TIME', TRUE),
    (160,  'Hakan',  'Polat',   'hakan.polat@bem.com.tr',  '05550000160', '2020-06-01', 6, NULL, 7, 'FULL_TIME', TRUE),
    (205,  'Kerem',  'Aydın',   'kerem.aydin@bem.com.tr',  '05330000205', '2018-09-10', 2, 101,  2, 'FULL_TIME', TRUE),
    (233,  'Deniz',  'Arslan',  'deniz.arslan@bem.com.tr', '05330000233', '2019-11-18', 1, 101,  1, 'FULL_TIME', TRUE),
    (311,  'Burak',  'Yıldız',  'burak.yildiz@bem.com.tr', '05550000311', '2021-01-11', 3, 310,  4, 'FULL_TIME', TRUE),
    (413,  'Elif',   'Şahin',   'elif.sahin@bem.com.tr',   '05550000413', '2021-04-19', 4, 412,  5, 'FULL_TIME', TRUE),
    (1042, 'Mert',   'Kaya',    'mert.kaya@bem.com.tr',    '05440001042', '2023-02-06', 2, 205,  1, 'FULL_TIME', TRUE),
    (1043, 'Aylin',  'Çelik',   'aylin.celik@bem.com.tr',  '05440001043', '2024-03-04', 2, 205,  1, 'FULL_TIME', TRUE);

UPDATE department SET head_employee_id = 101 WHERE dept_id = 1;
UPDATE department SET head_employee_id = 205 WHERE dept_id = 2;
UPDATE department SET head_employee_id = 310 WHERE dept_id = 3;
UPDATE department SET head_employee_id = 412 WHERE dept_id = 4;
UPDATE department SET head_employee_id = 150 WHERE dept_id = 5;
UPDATE department SET head_employee_id = 160 WHERE dept_id = 6;

-- Hesaplar (ortak yerel geliştirme parolası, bcrypt)
INSERT INTO user_account (employee_id, username, password_hash)
SELECT v.employee_id, v.username, '$2a$12$hxosWEgFc1ZKYdQnmXKaYu6kVzQZdzZ7RlwU4jqqnEk8fULuFhNTu'
FROM (VALUES
    (101, 'ayse.demir'), (310, 'selin.ozturk'), (412, 'can.ozkan'), (150, 'zeynep.koc'), (160, 'hakan.polat'),
    (205, 'kerem.aydin'), (233, 'deniz.arslan'), (311, 'burak.yildiz'), (413, 'elif.sahin'),
    (1042, 'mert.kaya'), (1043, 'aylin.celik')
) AS v(employee_id, username);

-- Uygulama rolleri (çalışan rolü tüm aktif hesaplarda zımni; tablo yalnızca özel rolleri taşır)
INSERT INTO employee_role (employee_id, role_id) VALUES
    (101, 3), (205, 2), (205, 3), (310, 5), (310, 3), (311, 5), (412, 7), (412, 3), (413, 7), (150, 4), (150, 3),
    (160, 6), (160, 3), (1042, 1), (1043, 1), (233, 1);

INSERT INTO project (project_id, code, name, dept_id, lead_employee_id, start_date, end_date, status) VALUES
    (11, 'PAY-API', 'Payment Gateway API', 2, 205, '2025-01-15', NULL, 'ACTIVE'),
    (12, 'MOB-APP', 'BEM Mobile App',      1, 101, '2024-06-01', NULL, 'ACTIVE');
INSERT INTO project_member (project_id, employee_id, joined_at, left_at, role_in_project) VALUES
    (11, 205,  '2025-01-15', NULL, 'Tech Lead'),
    (11, 1042, '2025-01-15', NULL, 'Backend Developer'),
    (11, 1043, '2025-02-01', NULL, 'Backend Developer'),
    (12, 101,  '2024-06-01', NULL, 'Sponsor'),
    (12, 233,  '2024-06-01', NULL, 'Mobile Developer');

-- Kaynaklar ve yapılandırma
INSERT INTO leave_type (leave_type_id, name, annual_quota, is_paid) VALUES
    (1, 'Yıllık İzin', 14, TRUE), (2, 'Mazeret İzni', 3, TRUE), (3, 'Ücretsiz İzin', 0, FALSE);
INSERT INTO leave_balance (employee_id, leave_type_id, year, entitled_days, used_days) VALUES
    (1042, 1, EXTRACT(YEAR FROM CURRENT_DATE)::int, 14, 9),
    (1042, 2, EXTRACT(YEAR FROM CURRENT_DATE)::int, 3, 0),
    (1043, 1, EXTRACT(YEAR FROM CURRENT_DATE)::int, 14, 0),
    (205,  1, EXTRACT(YEAR FROM CURRENT_DATE)::int, 20, 2),
    (233,  1, EXTRACT(YEAR FROM CURRENT_DATE)::int, 14, 12);
-- Diğer çalışanlar, izin türleri ve gelecek yıl: bakiyesi olmayan izin gönderilemez.
INSERT INTO leave_balance (employee_id, leave_type_id, year, entitled_days, used_days)
SELECT e.employee_id, t.leave_type_id, EXTRACT(YEAR FROM CURRENT_DATE)::int + y.delta, t.annual_quota, 0
FROM employee e CROSS JOIN leave_type t CROSS JOIN (VALUES (0), (1)) AS y(delta)
ON CONFLICT DO NOTHING;
INSERT INTO expense_category (category_id, name, max_per_item) VALUES
    (1, 'Yemek', 2500.00), (2, 'Ulaşım', 5000.00), (3, 'Konaklama', 10000.00);
INSERT INTO currency (currency_code, name, symbol) VALUES
    ('TRY', 'Türk Lirası', '₺'), ('EUR', 'Euro', '€'), ('USD', 'ABD Doları', '$'), ('GBP', 'İngiliz Sterlini', '£');
-- Son 60 günün iş günleri için sabit kur (hafta sonu kuru yoktur: en yakın önceki iş günü kullanılır)
INSERT INTO exchange_rate (currency_code, rate_date, rate_to_try)
SELECT c.code, d::date, round((c.base + (extract(doy FROM d)::numeric - 100) * c.slope)::numeric, 6)
FROM generate_series(CURRENT_DATE - 60, CURRENT_DATE, interval '1 day') d
CROSS JOIN (VALUES ('EUR', 39.4000, 0.0030), ('USD', 35.9000, 0.0020), ('GBP', 46.2000, 0.0040)) AS c(code, base, slope)
WHERE extract(isodow FROM d) < 6;

INSERT INTO vehicle (vehicle_id, plate, brand, model, seats, status) VALUES
    (1, '06 BEM 101', 'Renault', 'Megane', 5, 'AVAILABLE'),
    (2, '06 BEM 102', 'Ford', 'Tourneo', 8, 'MAINTENANCE'),
    (3, '06 BEM 103', 'Toyota', 'Corolla', 5, 'AVAILABLE');
INSERT INTO software_product (product_id, vendor, name, license_model, monthly_cost) VALUES
    (1, 'JetBrains', 'IntelliJ IDEA Ultimate', 'PER_SEAT', 950.00),
    (2, 'GitHub', 'Copilot Business', 'PER_SEAT', 720.00),
    (3, 'Figma', 'Figma Professional', 'PER_SEAT', 560.00);

-- Onay kuralları (docs/proje/ARA_RAPOR.md §6.2; eşikler örnek değerdir)
INSERT INTO approval_rule (rule_id, request_type, step_no, approver_kind, min_amount) VALUES
    (1, 'LEAVE', 1, 'PROJECT_LEAD', NULL), (2, 'LEAVE', 2, 'DEPT_HEAD', NULL),
    (3, 'EXPENSE', 1, 'PROJECT_LEAD', NULL), (4, 'EXPENSE', 2, 'FINANCE', NULL), (5, 'EXPENSE', 3, 'DEPT_HEAD', 5000.00),
    (6, 'SOFTWARE', 1, 'PROJECT_LEAD', NULL), (7, 'SOFTWARE', 2, 'ADMIN', NULL), (8, 'SOFTWARE', 3, 'DEPT_HEAD', 1000.00),
    (9, 'VEHICLE', 1, 'PROJECT_LEAD', NULL), (10, 'VEHICLE', 2, 'ADMIN', NULL);

-- Yemekhane (bugünden itibaren yedi günlük demo takvimi)
INSERT INTO cafeteria (cafeteria_id, name, location) VALUES
    (1, 'Merkez Yemekhane', 'Ankara, Kat -1'), (2, 'Teknopark Yemekhane', 'ODTÜ Teknokent');
INSERT INTO dish (dish_id, name, category, calories, is_vegetarian) VALUES
    (1, 'Mercimek Çorbası', 'Çorba', 180, TRUE), (2, 'Izgara Köfte', 'Ana Yemek', 520, FALSE),
    (3, 'Sebzeli Bulgur Pilavı', 'Yardımcı', 310, TRUE), (4, 'Sütlaç', 'Tatlı', 260, TRUE);
INSERT INTO allergen (allergen_id, name) VALUES (1, 'Gluten'), (2, 'Süt'), (3, 'Yumurta');
INSERT INTO dish_allergen (dish_id, allergen_id) VALUES (2, 1), (2, 3), (4, 2);
INSERT INTO daily_menu (menu_id, cafeteria_id, menu_date, meal_period)
SELECT 7000 + day_offset * 2 + meal_no, 1, CURRENT_DATE + day_offset, meal_period
FROM generate_series(0, 6) AS day_offset
CROSS JOIN (VALUES (1, 'LUNCH'), (2, 'DINNER')) AS meals(meal_no, meal_period);
INSERT INTO menu_item (menu_id, dish_id)
SELECT menu_id, unnest(CASE WHEN meal_period = 'LUNCH' THEN ARRAY[1, 2, 3, 4] ELSE ARRAY[1, 3] END)
FROM daily_menu WHERE menu_id BETWEEN 7001 AND 7014;

-- Sequence'ları açık kimliklerin ötesine taşı
DO $$
DECLARE t record;
BEGIN
    FOR t IN SELECT * FROM (VALUES ('department','dept_id'),('job_title','job_title_id'),('employee','employee_id'),
        ('app_role','role_id'),('project','project_id'),('leave_type','leave_type_id'),('expense_category','category_id'),
        ('vehicle','vehicle_id'),('software_product','product_id'),('approval_rule','rule_id'),('cafeteria','cafeteria_id'),
        ('dish','dish_id'),('allergen','allergen_id'),('daily_menu','menu_id')) AS v(tbl, col)
    LOOP
        EXECUTE format('SELECT setval(pg_get_serial_sequence(%L, %L), (SELECT max(%I) FROM %I))', t.tbl, t.col, t.col, t.tbl);
    END LOOP;
END $$;

COMMIT;
