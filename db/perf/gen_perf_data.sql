-- WorkDesk: performans ölçümü için veritabanı içi sentetik veri üretici (yalnızca SQL, generate_series).
-- AMAÇ: Q1-Q8 sorgularının ve indekslerin gerçek hacimde EXPLAIN ANALYZE ölçümü. Ata'nın data-gen/ (Faker + COPY) çalışmasının
-- yerine geçmez; aynı dağılımları (db/perf/DISTRIBUTIONS.md) kullanır ve ona referans veri/test oracle'ı olarak hizmet eder.
--
-- Önkoşul: schema.sql, integrity.sql, views.sql uygulanmış BOŞ bir veritabanı (seed_minimal.sql YÜKLÜ OLMAMALI).
-- Çalıştırma:  psql -v scale=1 -f db/perf/gen_perf_data.sql     (scale=1 ~300k talep; 0.02 hızlı deneme)
-- Deterministiktir (setseed). Satır tetikleyicileri yükleme sırasında kapatılır; FK/CHECK/UNIQUE/EXCLUDE açık kalır.
-- Yükleme sonrası db/checks.sql ile tutarlılık doğrulanır.
\set ON_ERROR_STOP on
\if :{?scale}
\else
  \set scale 1
\endif
SET client_min_messages = warning;
SET synchronous_commit = off;
SET maintenance_work_mem = '512MB';
SET work_mem = '128MB';
SELECT setseed(0.372);

ALTER TABLE employee DISABLE TRIGGER USER;
ALTER TABLE department DISABLE TRIGGER USER;
ALTER TABLE request DISABLE TRIGGER USER;
ALTER TABLE approval_step DISABLE TRIGGER USER;
ALTER TABLE reimbursement_payment DISABLE TRIGGER USER;
ALTER TABLE audit_log DISABLE TRIGGER USER;

\echo '== 1/9 Organizasyon'
INSERT INTO app_role (role_id, code) VALUES (1,'EMPLOYEE'),(2,'PROJECT_LEAD'),(3,'DEPT_HEAD'),(4,'HR'),(5,'FINANCE'),(6,'CAFETERIA'),(7,'ADMIN');
INSERT INTO job_title (job_title_id, name, level) VALUES
  (1,'Software Engineer',3),(2,'Senior Engineer',4),(3,'Team Lead',5),(4,'Specialist',3),(5,'Manager',6),(6,'Director',7),(7,'Head of Department',8),(8,'Intern',1);
INSERT INTO department (dept_id, name, parent_dept_id) VALUES
  (1,'Engineering',NULL),(2,'Finance',NULL),(3,'Information Technology',NULL),(4,'Human Resources',NULL),(5,'Operations',NULL),
  (6,'Sales',NULL),(7,'Marketing',NULL),(8,'Customer Success',NULL),(9,'Legal',NULL),(10,'Product',NULL),(11,'Data & Analytics',NULL),(12,'Security',NULL),
  (13,'Backend Platform',1),(14,'Frontend',1),(15,'Mobile',1),(16,'Quality Assurance',1),(17,'Infrastructure',3),(18,'Payroll',2),(19,'Recruiting',4),(20,'Inside Sales',6);

-- Çalışan dağılımı: departman ağırlıkları (Engineering alt birimleri ağır). Eşik dizisi width_bucket için kümülatif oran.
CREATE TEMP TABLE dw (dept_id int PRIMARY KEY, w int);
INSERT INTO dw VALUES (1,40),(2,50),(3,40),(4,30),(5,80),(6,70),(7,50),(8,90),(9,20),(10,60),(11,70),(12,40),
                      (13,260),(14,150),(15,130),(16,90),(17,60),(18,30),(19,20),(20,60);
CREATE TEMP TABLE dthr AS
  SELECT array_agg((cum::float8 / tot) ORDER BY dept_id) FILTER (WHERE dept_id < 20) AS thr
  FROM (SELECT dept_id, sum(w) OVER (ORDER BY dept_id) AS cum, sum(w) OVER () AS tot FROM dw) x;

\set emp 1500
-- 1..20 departman başkanları, 21..120 takım liderleri, kalanlar çalışan
INSERT INTO employee (employee_id, first_name, last_name, email, phone, hire_date, dept_id, manager_id, job_title_id, employment_type, is_active)
SELECT g,
       (ARRAY['Ahmet','Ayşe','Mehmet','Fatma','Mustafa','Zeynep','Ali','Elif','Hasan','Merve','İbrahim','Esra','Emre','Selin','Burak','Deniz','Can','Büşra','Kerem','Ceren',
              'Murat','Gamze','Oğuz','Pınar','Serkan','Derya','Onur','Seda','Tolga','Aslı','Volkan','Gizem','Barış','İrem','Cem','Yağmur','Arda','Naz','Kaan','Dilara'])[1 + g % 40],
       (ARRAY['Yılmaz','Kaya','Demir','Şahin','Çelik','Yıldız','Yıldırım','Öztürk','Aydın','Özdemir','Arslan','Doğan','Kılıç','Aslan','Çetin','Kara','Koç','Kurt','Özkan','Şimşek',
              'Polat','Korkmaz','Aksoy','Erdoğan','Güneş','Aktaş','Tekin','Bulut','Karaca','Ünal','Taş','Avcı','Çakır','Sezer','Acar','Bozkurt','Işık','Turan','Bayram','Duman'])[1 + (g * 7) % 40],
       'e' || g || '@bem.com.tr',
       '05' || lpad((300000000 + g)::text, 9, '0'),
       CASE WHEN g <= 120 OR random() < 0.88 THEN date '2012-01-01' + (random() * (date '2022-10-31' - date '2012-01-01'))::int
            ELSE date '2022-11-01' + (random() * (date '2026-06-30' - date '2022-11-01'))::int END,
       CASE WHEN g <= 20 THEN g ELSE width_bucket(random(), (SELECT thr FROM dthr)) + 1 END,
       NULL,
       CASE WHEN g <= 20 THEN 7 WHEN g <= 120 THEN 3 ELSE (ARRAY[1,1,1,2,2,4,4,8])[1 + floor(random() * 8)::int] END,
       CASE WHEN g <= 120 THEN 'FULL_TIME' ELSE (ARRAY['FULL_TIME','FULL_TIME','FULL_TIME','FULL_TIME','FULL_TIME','FULL_TIME','FULL_TIME','PART_TIME','INTERN','CONTRACTOR'])[1 + floor(random() * 10)::int] END,
       NOT (g > 120 AND random() < 0.04)
FROM generate_series(1, :emp) g;

UPDATE department SET head_employee_id = dept_id;
UPDATE employee e SET manager_id = CASE WHEN e.employee_id BETWEEN 21 AND 120 THEN e.dept_id
       ELSE COALESCE((SELECT l.arr[1 + floor(random() * cardinality(l.arr))::int]
                        FROM (SELECT array_agg(employee_id) AS arr FROM employee WHERE employee_id BETWEEN 21 AND 120 AND dept_id = e.dept_id) l), e.dept_id) END
 WHERE e.employee_id > 20;
-- Departman başkanlarının yöneticisi yok; kendi kendinin lideri olan olmasın
UPDATE employee SET manager_id = NULL WHERE employee_id <= 20;

INSERT INTO user_account (employee_id, username, password_hash, last_login_at)
SELECT employee_id, 'u' || employee_id, '$2a$12$hxosWEgFc1ZKYdQnmXKaYu6kVzQZdzZ7RlwU4jqqnEk8fULuFhNTu',
       CASE WHEN random() < 0.8 THEN now() - random() * interval '30 days' END FROM employee;

-- Projeler: lider = departmanın takım liderlerinden biri
INSERT INTO project (project_id, code, name, dept_id, lead_employee_id, start_date, end_date, status)
SELECT p, 'PRJ-' || lpad(p::text, 3, '0'), 'Project ' || p, d.dept_id,
       COALESCE((SELECT employee_id FROM employee WHERE employee_id BETWEEN 21 AND 120 AND dept_id = d.dept_id ORDER BY random() + p * 0 LIMIT 1), d.dept_id),
       date '2022-01-01' + (random() * 1200)::int,
       NULL, 'ACTIVE'
FROM generate_series(1, 80) p
CROSS JOIN LATERAL (SELECT width_bucket(random() + p * 0, (SELECT thr FROM dthr)) + 1 AS dept_id) d;
UPDATE project SET status = 'CLOSED', end_date = start_date + 200 + (random() * 400)::int WHERE project_id % 10 = 0 AND start_date + 600 < CURRENT_DATE;

INSERT INTO project_member (project_id, employee_id, joined_at, left_at, role_in_project)
SELECT p.project_id, e.employee_id, GREATEST(e.hire_date, p.start_date), NULL, CASE WHEN e.employee_id = p.lead_employee_id THEN 'Lead' ELSE 'Member' END
FROM employee e
JOIN LATERAL (SELECT project_id, lead_employee_id, start_date FROM project WHERE dept_id = e.dept_id AND status = 'ACTIVE' ORDER BY random() + e.employee_id * 0 LIMIT 1) p ON TRUE
WHERE GREATEST(e.hire_date, p.start_date) <= CURRENT_DATE;
INSERT INTO project_member (project_id, employee_id, joined_at, left_at, role_in_project)
SELECT p.project_id, e.employee_id, GREATEST(e.hire_date, p.start_date), NULL, 'Member'
FROM employee e
JOIN LATERAL (SELECT project_id, start_date FROM project WHERE dept_id = e.dept_id AND status = 'ACTIVE' ORDER BY random() + e.employee_id * 0 LIMIT 1) p ON TRUE
WHERE e.employee_id > 120 AND random() < 0.3 AND GREATEST(e.hire_date, p.start_date) <= CURRENT_DATE
  AND NOT EXISTS (SELECT 1 FROM project_member m WHERE m.project_id = p.project_id AND m.employee_id = e.employee_id);

-- Uygulama rolleri
INSERT INTO employee_role (employee_id, role_id) SELECT employee_id, 1 FROM employee;
INSERT INTO employee_role (employee_id, role_id) SELECT employee_id, 3 FROM employee WHERE employee_id <= 20;
INSERT INTO employee_role (employee_id, role_id) SELECT DISTINCT lead_employee_id, 2 FROM project;
INSERT INTO employee_role (employee_id, role_id) SELECT employee_id, 5 FROM employee WHERE dept_id IN (2, 18) AND is_active ORDER BY employee_id LIMIT 6;
INSERT INTO employee_role (employee_id, role_id) SELECT employee_id, 7 FROM employee WHERE dept_id IN (3, 17) AND is_active ORDER BY employee_id LIMIT 5;
INSERT INTO employee_role (employee_id, role_id) SELECT employee_id, 4 FROM employee WHERE dept_id IN (4, 19) AND is_active ORDER BY employee_id LIMIT 4;
INSERT INTO employee_role (employee_id, role_id) SELECT employee_id, 6 FROM employee WHERE dept_id = 5 AND is_active ORDER BY employee_id LIMIT 2;
-- Karar verecek rol üyeleri (departman başkanları da dahil olabilir; ikinci kez eklenmesin)
DELETE FROM employee_role a USING employee_role b WHERE a.ctid > b.ctid AND a.employee_id = b.employee_id AND a.role_id = b.role_id;

\echo '== 2/9 Kataloglar ve döviz kurları'
INSERT INTO leave_type VALUES (1,'Yıllık İzin',14,TRUE),(2,'Mazeret İzni',3,TRUE),(3,'Ücretsiz İzin',0,FALSE);
INSERT INTO expense_category VALUES (1,'Yemek',2500),(2,'Ulaşım',5000),(3,'Konaklama',10000),(4,'Eğitim',15000),(5,'Yazılım/Abonelik',3000),(6,'Temsil',4000),(7,'Ofis Malzemesi',1500),(8,'Diğer',2000);
INSERT INTO currency VALUES ('TRY','Türk Lirası','₺'),('EUR','Euro','€'),('USD','ABD Doları','$'),('GBP','İngiliz Sterlini','£');
INSERT INTO exchange_rate (currency_code, rate_date, rate_to_try)
SELECT c.code, d::date,
       round((c.r0 + (c.r1 - c.r0) * ((d::date - date '2022-10-25')::numeric / (date '2026-10-30' - date '2022-10-25')) + c.noise * sin(extract(doy FROM d) / 7.0))::numeric, 6)
FROM generate_series(date '2022-10-25', date '2026-10-30', interval '1 day') d
CROSS JOIN (VALUES ('EUR', 19.5, 39.4, 0.25), ('USD', 18.6, 36.0, 0.20), ('GBP', 22.5, 46.2, 0.30)) AS c(code, r0, r1, noise)
WHERE extract(isodow FROM d) < 6;
INSERT INTO vehicle (vehicle_id, plate, brand, model, seats, status)
SELECT v, '06 BEM ' || (100 + v), (ARRAY['Renault','Ford','Toyota','Fiat','Volkswagen'])[1 + v % 5], (ARRAY['Megane','Tourneo','Corolla','Egea','Passat'])[1 + v % 5],
       (ARRAY[5,5,5,8,5])[1 + v % 5], CASE WHEN v % 15 = 0 THEN 'MAINTENANCE' ELSE 'AVAILABLE' END FROM generate_series(1, 30) v;
INSERT INTO software_product (product_id, vendor, name, license_model, monthly_cost)
SELECT p, (ARRAY['JetBrains','GitHub','Figma','Atlassian','Slack','Microsoft','Adobe','Datadog','Postman','Notion'])[1 + p % 10],
       (ARRAY['IntelliJ IDEA Ultimate','Copilot Business','Professional','Jira Software','Business+','M365 E3','Creative Cloud','Pro','Team','Plus'])[1 + (p / 10 + p) % 10] || ' ' || p,
       'PER_SEAT', (ARRAY[120, 280, 560, 720, 950, 1400, 1800, 2400])[1 + p % 8] FROM generate_series(1, 30) p;
INSERT INTO approval_rule (rule_id, request_type, step_no, approver_kind, min_amount) VALUES
  (1,'LEAVE',1,'PROJECT_LEAD',NULL),(2,'LEAVE',2,'DEPT_HEAD',NULL),(3,'EXPENSE',1,'PROJECT_LEAD',NULL),(4,'EXPENSE',2,'FINANCE',NULL),(5,'EXPENSE',3,'DEPT_HEAD',5000),
  (6,'SOFTWARE',1,'PROJECT_LEAD',NULL),(7,'SOFTWARE',2,'ADMIN',NULL),(8,'SOFTWARE',3,'DEPT_HEAD',1000),(9,'VEHICLE',1,'PROJECT_LEAD',NULL),(10,'VEHICLE',2,'ADMIN',NULL);

\echo '== 3/9 Yemekhane'
INSERT INTO cafeteria VALUES (1,'Merkez Yemekhane','Ankara, Kat -1'),(2,'Teknopark Yemekhane','ODTÜ Teknokent');
INSERT INTO allergen VALUES (1,'Gluten'),(2,'Süt'),(3,'Yumurta'),(4,'Fıstık'),(5,'Soya'),(6,'Balık'),(7,'Kereviz'),(8,'Susam');
INSERT INTO dish (dish_id, name, category, calories, is_vegetarian)
SELECT d, (ARRAY['Mercimek','Ezogelin','Domates','Tarhana','Yayla','Izgara Köfte','Tavuk Sote','Kuru Fasulye','Etli Nohut','Karnıyarık','Hamsi Tava','Mantı','Lahmacun','Pilav','Bulgur Pilavı','Makarna','Börek','Salata','Cacık','Sütlaç','Baklava','Revani','Kemalpaşa','Meyve','Ayran'])[1 + d % 25] || ' ' || d,
       (ARRAY['Çorba','Ana Yemek','Ana Yemek','Yardımcı','Yardımcı','Tatlı','İçecek'])[1 + d % 7], 100 + (d * 37) % 600, d % 3 = 0
FROM generate_series(1, 60) d;
INSERT INTO dish_allergen (dish_id, allergen_id) SELECT d, 1 + (d * 3 + k) % 8 FROM generate_series(1, 60) d CROSS JOIN generate_series(0, 1) k WHERE d % 3 <> 0 ON CONFLICT DO NOTHING;
INSERT INTO daily_menu (cafeteria_id, menu_date, meal_period)
SELECT c, d::date, p FROM generate_series(date '2022-11-01', date '2026-10-30', interval '1 day') d CROSS JOIN generate_series(1, 2) c CROSS JOIN (VALUES ('LUNCH'), ('DINNER')) AS m(p);
INSERT INTO menu_item (menu_id, dish_id)
SELECT DISTINCT m.menu_id, 1 + ((m.menu_id * 7 + k * 13) % 60) FROM daily_menu m CROSS JOIN generate_series(1, 5) k;

\echo '== 4/9 Talepler (üst tür)'
SELECT (:scale::numeric * 300000)::int AS nreq \gset

-- Takvim: hafta içi/Pazartesi yoğunluğu (Pazartesi 1.8x, hafta sonu ~0.08x)
CREATE TEMP TABLE cal AS
SELECT d::date AS day,
       CASE extract(isodow FROM d) WHEN 1 THEN 1.8 WHEN 2 THEN 1.2 WHEN 3 THEN 1.0 WHEN 4 THEN 1.0 WHEN 5 THEN 0.8 ELSE 0.08 END
         * (0.8 + 0.4 * (d::date - date '2022-11-01')::numeric / 1460) AS w          -- şirket büyüdükçe talep artar
FROM generate_series(date '2022-11-01', date '2026-10-29', interval '1 day') d;
CREATE TEMP TABLE calc AS SELECT day, sum(w) OVER (ORDER BY day) - w AS lo, sum(w) OVER (ORDER BY day) AS hi FROM cal;
CREATE INDEX ON calc (lo);
SELECT max(hi) AS caltot FROM calc \gset

CREATE TEMP TABLE rq AS
WITH b AS (
  SELECT g AS request_id,
         (ARRAY['LEAVE','EXPENSE','VEHICLE','SOFTWARE'])[width_bucket(random(), ARRAY[0.18, 0.64, 0.76]) + 1] AS rtype,
         1 + floor(random() * :emp)::int AS requester_id,
         random() * :caltot AS u
  FROM generate_series(1, :nreq) g)
SELECT b.request_id, b.rtype, b.requester_id, c.day + (interval '8 hours' + random() * interval '10 hours') AS created_at
FROM b JOIN calc c ON b.u >= c.lo AND b.u < c.hi;
CREATE UNIQUE INDEX ON rq (request_id);

-- Yeni işe başlayanların talebi işe girişten sonraya kayar; gelecekte talep olmaz
UPDATE rq SET created_at = LEAST(GREATEST(rq.created_at, e.hire_date + interval '1 day' + random() * interval '20 days'), now() - interval '2 hours')
FROM employee e WHERE e.employee_id = rq.requester_id AND rq.created_at < e.hire_date + interval '1 day';

ALTER TABLE rq ADD COLUMN outcome text, ADD COLUMN status text, ADD COLUMN project_id int, ADD COLUMN trip_start timestamptz, ADD COLUMN vehicle_id int;
UPDATE rq SET project_id = (SELECT m.project_id FROM project_member m WHERE m.employee_id = rq.requester_id ORDER BY random() + rq.request_id * 0 LIMIT 1) WHERE random() < 0.75;
-- Sonuç: yeni talepler çoğunlukla PENDING, eskiler çoğunlukla onaylı
UPDATE rq SET outcome = (CASE
        WHEN created_at > now() - interval '10 days'
          THEN (ARRAY['PENDING','OK','DRAFT','REJECTED','CANCELLED'])[width_bucket(random(), ARRAY[0.55, 0.85, 0.90, 0.96]) + 1]
        WHEN created_at > now() - interval '30 days'
          THEN (ARRAY['OK','REJECTED','CANCELLED','DRAFT','PENDING'])[width_bucket(random(), ARRAY[0.70, 0.78, 0.83, 0.88]) + 1]
        ELSE (ARRAY['OK','REJECTED','CANCELLED','DRAFT','PENDING'])[width_bucket(random(), ARRAY[0.80, 0.88, 0.93, 0.995]) + 1] END);   -- eski talepler nadiren takılı kalır
-- Güvenilen projeler: project_id % 5 = 0 olan projelerde izin ve araç talepleri hiç reddedilmez (Q7: hiç reddedilmemiş ama yavaş)
UPDATE rq SET outcome = 'OK' WHERE outcome = 'REJECTED' AND rtype IN ('LEAVE', 'VEHICLE') AND project_id IS NOT NULL AND project_id % 5 = 0;
UPDATE rq SET status = CASE outcome
    WHEN 'OK' THEN CASE rtype WHEN 'LEAVE' THEN 'APPROVED' WHEN 'VEHICLE' THEN 'APPROVED' WHEN 'SOFTWARE' THEN 'FULFILLED'
                              ELSE CASE WHEN created_at < now() - interval '12 days' AND random() < 0.97 THEN 'FULFILLED' ELSE 'APPROVED' END END
    ELSE outcome END;

-- Araç talepleri: onaylılar için araç başına hafta içi gün slotu (çakışma yok); gezi tarihinden önce talep oluşturulur
CREATE TEMP TABLE wd AS SELECT row_number() OVER (ORDER BY day) AS n, day FROM cal WHERE extract(isodow FROM day) < 6;
WITH a AS (
  SELECT request_id, 1 + (request_id % 30) AS v,
         row_number() OVER (PARTITION BY request_id % 30 ORDER BY request_id) AS k,
         count(*) OVER (PARTITION BY request_id % 30) AS cnt
  FROM rq WHERE rtype = 'VEHICLE' AND status = 'APPROVED')
UPDATE rq SET vehicle_id = a.v,
       trip_start = (SELECT w.day FROM wd w WHERE w.n = 1 + floor((a.k - 1) * (SELECT count(*) FROM wd)::numeric / a.cnt)::int) + interval '8 hours' + (a.v % 4) * interval '30 minutes',
       created_at = LEAST(now() - interval '2 hours',
                          (SELECT w.day FROM wd w WHERE w.n = 1 + floor((a.k - 1) * (SELECT count(*) FROM wd)::numeric / a.cnt)::int) - (1 + floor(random() * 7)) * interval '1 day' + interval '9 hours')
FROM a WHERE rq.request_id = a.request_id;
UPDATE rq SET trip_start = date_trunc('day', created_at) + (2 + floor(random() * 12)) * interval '1 day' + interval '9 hours' WHERE rtype = 'VEHICLE' AND trip_start IS NULL;

INSERT INTO request (request_id, requester_id, project_id, request_type, title, description, priority, status, created_at, updated_at, closed_at)
SELECT request_id, requester_id, project_id, rtype,
       CASE rtype WHEN 'LEAVE' THEN 'İzin talebi' WHEN 'EXPENSE' THEN 'Masraf iadesi' WHEN 'VEHICLE' THEN 'Araç talebi' ELSE 'Yazılım talebi' END || ' #' || request_id,
       NULL, (ARRAY['LOW','NORMAL','NORMAL','NORMAL','NORMAL','NORMAL','HIGH'])[1 + floor(random() * 7)::int], status, created_at, created_at, NULL
FROM rq ORDER BY request_id;

\echo '== 5/9 Alt türler, masraf kalemleri, fişler'
INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count, balance_applied)
SELECT request_id, lt, sd, sd + dc - 1, dc, status = 'APPROVED'
FROM (SELECT request_id, status,
             (ARRAY[1,1,1,1,1,1,1,1,1,2,2,3])[1 + floor(random() * 12)::int] AS lt,
             created_at::date + 3 + floor(random() * 40)::int AS sd,
             (ARRAY[1,2,3,5,7,10,14])[1 + width_bucket(random(), ARRAY[0.55, 0.75, 0.85, 0.93, 0.98, 0.995])] AS dc
      FROM rq WHERE rtype = 'LEAVE') s;

INSERT INTO expense_request (request_id, business_purpose, trip_start, trip_end)
SELECT request_id, (ARRAY['Müşteri ziyareti','Eğitim','Konferans','Saha kurulumu','Ekip toplantısı','Satış görüşmesi','Ofis alımı'])[1 + floor(random() * 7)::int],
       created_at::date - 8, created_at::date - 6 FROM rq WHERE rtype = 'EXPENSE';

-- Kalem sayısı 1..5 (ortalama ~1.9); kategori medyanı x departman çarpanı x log-normal; %18 döviz
CREATE TEMP TABLE dfac AS SELECT dept_id, CASE dept_id WHEN 6 THEN 1.7 WHEN 20 THEN 1.6 WHEN 8 THEN 1.3 WHEN 9 THEN 1.2 WHEN 7 THEN 1.2 WHEN 2 THEN 0.7 WHEN 18 THEN 0.7 WHEN 4 THEN 0.8 WHEN 3 THEN 0.9 ELSE 1.0 END::numeric AS f FROM department;
CREATE TEMP TABLE items0 AS
SELECT r.request_id, k AS item_no, r.created_at, e.dept_id,
       width_bucket(random(), ARRAY[0.35, 0.60, 0.72, 0.76, 0.84, 0.90, 0.96]) + 1 AS category_id,
       (ARRAY['TRY','TRY','TRY','TRY','TRY','TRY','TRY','TRY','TRY','TRY','TRY','TRY','TRY','TRY','TRY','EUR','EUR','USD','USD','GBP'])[1 + floor(random() * 20)::int] AS currency_code,
       (r.created_at::date - (1 + floor(random() * 10))::int) AS spent_on,
       exp((random() + random() + random() - 1.5) * 1.7) AS noise
FROM rq r JOIN employee e ON e.employee_id = r.requester_id
CROSS JOIN LATERAL generate_series(1, 1 + width_bucket(random() + r.request_id * 0, ARRAY[0.45, 0.75, 0.90, 0.97])) k
WHERE r.rtype = 'EXPENSE';
INSERT INTO expense_item (request_id, item_no, category_id, spent_on, merchant, amount, currency_code, description)
SELECT i.request_id, i.item_no, i.category_id, i.spent_on,
       (ARRAY['Café Einstein','Uber','Turkish Airlines','Hilton','Migros','Starbucks','Udemy','Amazon','Shell','Booking.com'])[1 + floor(random() * 10)::int],
       round(((ARRAY[450, 600, 1800, 3500, 1500, 1800, 1200, 800])[i.category_id] * i.noise * f.f / CASE i.currency_code WHEN 'EUR' THEN 38 WHEN 'USD' THEN 35 WHEN 'GBP' THEN 45 ELSE 1 END)::numeric, 2),
       i.currency_code, NULL
FROM items0 i JOIN dfac f ON f.dept_id = i.dept_id
ORDER BY i.request_id, i.item_no;
UPDATE expense_item SET amount = 1 WHERE amount < 1;
-- Kur tarihi: hafta sonu harcamaları için kur önceki iş gününden gelir (LATERAL); 2022-10-25 öncesi yok
UPDATE expense_item SET spent_on = date '2022-10-28' WHERE spent_on < date '2022-10-28';

INSERT INTO receipt_file (request_id, item_no, storage_path, mime_type, size_bytes, sha256, uploaded_at, is_active)
SELECT i.request_id, i.item_no, 'receipts/' || to_char(r.created_at, 'YYYY/MM') || '/' || i.request_id || '-' || i.item_no || '.jpg',
       (ARRAY['image/jpeg','image/jpeg','image/png','application/pdf'])[1 + floor(random() * 4)::int], 50000 + floor(random() * 900000)::int,
       encode(sha256(convert_to('receipt-' || i.request_id || '-' || i.item_no, 'UTF8')), 'hex'),
       r.created_at + interval '1 minute', r.status NOT IN ('REJECTED', 'CANCELLED')
FROM expense_item i JOIN rq r USING (request_id)
WHERE r.status <> 'DRAFT' OR random() < 0.6;

INSERT INTO vehicle_request (request_id, vehicle_id, start_at, end_at, destination, purpose, is_active)
SELECT request_id, CASE WHEN status = 'APPROVED' THEN vehicle_id END, trip_start, trip_start + (3 + floor(random() * 6)) * interval '1 hour',
       (ARRAY['Ankara OSB','Gebze','İstanbul','Bursa','İzmir','Eskişehir','Konya'])[1 + floor(random() * 7)::int], 'Müşteri ziyareti',
       status NOT IN ('REJECTED', 'CANCELLED')
FROM rq WHERE rtype = 'VEHICLE';

INSERT INTO software_request (request_id, product_id, seat_count, duration_months, justification)
SELECT request_id, 1 + floor(random() * 30)::int, (ARRAY[1,1,1,1,1,1,1,2,3,5])[1 + floor(random() * 10)::int], (ARRAY[12,12,12,6,24,3])[1 + floor(random() * 6)::int], 'Proje ihtiyacı'
FROM rq WHERE rtype = 'SOFTWARE';

\echo '== 6/9 Onay adımları'
-- Toplam tutar (TL) ve adım sayısı
CREATE TEMP TABLE tot AS
SELECT rq.request_id,
       CASE rq.rtype WHEN 'EXPENSE' THEN COALESCE((SELECT sum(t.amount_try) FROM v_expense_item_try t WHERE t.request_id = rq.request_id), 0)
                     WHEN 'SOFTWARE' THEN (SELECT p.monthly_cost * s.seat_count FROM software_request s JOIN software_product p USING (product_id) WHERE s.request_id = rq.request_id)
                     ELSE 0 END AS amount
FROM rq WHERE rq.rtype IN ('EXPENSE', 'SOFTWARE');
CREATE UNIQUE INDEX ON tot (request_id);
ALTER TABLE rq ADD COLUMN nsteps int, ADD COLUMN cur int, ADD COLUMN amount numeric;
UPDATE rq SET amount = t.amount FROM tot t WHERE t.request_id = rq.request_id;
UPDATE rq SET nsteps = CASE WHEN status = 'DRAFT' THEN 0
                            WHEN rtype = 'EXPENSE' AND amount > 5000 THEN 3 WHEN rtype = 'SOFTWARE' AND amount > 1000 THEN 3 ELSE 2 END;
UPDATE rq SET cur = 1 + floor(random() * nsteps)::int WHERE nsteps > 0;   -- red/iptal/bekleme adımı

CREATE TEMP TABLE fin AS SELECT array_agg(employee_id ORDER BY employee_id) AS arr FROM employee_role WHERE role_id = 5;
CREATE TEMP TABLE adm AS SELECT array_agg(employee_id ORDER BY employee_id) AS arr FROM employee_role WHERE role_id = 7;

CREATE TEMP TABLE st AS
SELECT r.request_id, n.step_no, r.rtype, r.status, r.requester_id, r.created_at, r.cur, r.nsteps,
       CASE WHEN n.step_no = 1 THEN 'PROJECT_LEAD'
            WHEN n.step_no = 2 THEN CASE r.rtype WHEN 'LEAVE' THEN 'DEPT_HEAD' WHEN 'EXPENSE' THEN 'FINANCE' ELSE 'ADMIN' END
            ELSE 'DEPT_HEAD' END AS kind,
       r.project_id, e.dept_id, e.manager_id
FROM rq r JOIN employee e ON e.employee_id = r.requester_id
CROSS JOIN LATERAL generate_series(1, r.nsteps) AS n(step_no);

CREATE TEMP TABLE st2 AS
SELECT s.*,
       CASE s.kind
         WHEN 'PROJECT_LEAD' THEN (CASE WHEN COALESCE((SELECT lead_employee_id FROM project WHERE project_id = s.project_id), s.manager_id) = s.requester_id THEN s.manager_id
                                        ELSE COALESCE((SELECT lead_employee_id FROM project WHERE project_id = s.project_id), s.manager_id) END)
         WHEN 'DEPT_HEAD' THEN (CASE WHEN s.dept_id = s.requester_id THEN COALESCE((SELECT d.parent_dept_id FROM department d WHERE d.dept_id = s.dept_id), 1) ELSE s.dept_id END)
       END AS person
FROM st s;
-- Yöneticisi olmayan (başkan) talep sahipleri için yedek: 1 numaralı başkan (kendisiyse 2)
UPDATE st2 SET person = CASE WHEN requester_id = 1 THEN 2 ELSE 1 END WHERE kind IN ('PROJECT_LEAD', 'DEPT_HEAD') AND (person IS NULL OR person = requester_id);

-- Onaylayıcı hızı: bazı kişiler yavaş (id % 7 = 0 ortalama ~3.2 gün; diğerleri ~0.6 gün; rol adımları ~1.2 gün). Üstel dağılım.
CREATE TEMP TABLE st3 AS
SELECT s.*,
       CASE WHEN s.kind IN ('FINANCE', 'ADMIN') THEN CASE s.kind WHEN 'FINANCE' THEN (SELECT arr[1 + floor(random() * cardinality(arr))::int] FROM fin)
                                                                  ELSE (SELECT arr[1 + floor(random() * cardinality(arr))::int] FROM adm) END
            ELSE s.person END AS decider,
       (-ln(1 - random())) * CASE WHEN s.kind IN ('FINANCE', 'ADMIN') THEN 1.2 WHEN s.person % 7 = 0 THEN 3.2 ELSE 0.6 END
         * CASE WHEN s.project_id IS NOT NULL AND s.project_id % 10 = 0 THEN 1.8 ELSE 1 END * interval '1 day' AS dur
FROM st2 s;
-- Finans/ADMIN karar vereni talep sahibi olmasın
UPDATE st3 SET decider = (SELECT arr[1 + (floor(random() * (cardinality(arr) - 1))::int + array_position(arr, st3.requester_id)) % cardinality(arr)] FROM fin)
 WHERE kind = 'FINANCE' AND decider = requester_id;
UPDATE st3 SET decider = (SELECT arr[1 + (floor(random() * (cardinality(arr) - 1))::int + array_position(arr, st3.requester_id)) % cardinality(arr)] FROM adm)
 WHERE kind = 'ADMIN' AND decider = requester_id;

CREATE TEMP TABLE st4 AS
SELECT s.*,
       s.created_at + interval '5 minutes' + COALESCE(sum(s.dur) OVER (PARTITION BY s.request_id ORDER BY s.step_no ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), interval '0') AS act_at,
       s.created_at + interval '5 minutes' + sum(s.dur) OVER (PARTITION BY s.request_id ORDER BY s.step_no) AS dec_at
FROM st3 s;

INSERT INTO approval_step (request_id, step_no, approver_id, approver_role_id, decided_by_id, delegation_id, status, activated_at, decided_at, comment)
SELECT request_id, step_no,
       CASE WHEN kind IN ('FINANCE', 'ADMIN') THEN NULL ELSE person END,
       CASE kind WHEN 'FINANCE' THEN 5 WHEN 'ADMIN' THEN 7 END,
       CASE WHEN st_status IN ('APPROVED', 'REJECTED') THEN decider END, NULL, st_status,
       CASE WHEN st_status <> 'WAITING' AND NOT (st_status = 'SKIPPED' AND step_no > cur) THEN LEAST(act_at, now() - interval '1 minute') END,
       CASE WHEN st_status IN ('APPROVED', 'REJECTED') THEN LEAST(dec_at, now() - interval '30 seconds') END,
       CASE st_status WHEN 'REJECTED' THEN 'Uygun değil' WHEN 'APPROVED' THEN 'Uygun' END
FROM (SELECT s.*,
        CASE s.status
          WHEN 'APPROVED'  THEN 'APPROVED' WHEN 'FULFILLED' THEN 'APPROVED'
          WHEN 'REJECTED'  THEN CASE WHEN s.step_no < s.cur THEN 'APPROVED' WHEN s.step_no = s.cur THEN 'REJECTED' ELSE 'SKIPPED' END
          WHEN 'CANCELLED' THEN CASE WHEN s.step_no < s.cur THEN 'APPROVED' ELSE 'SKIPPED' END
          WHEN 'PENDING'   THEN CASE WHEN s.step_no < s.cur THEN 'APPROVED' WHEN s.step_no = s.cur THEN 'PENDING' ELSE 'WAITING' END
        END AS st_status FROM st4 s) x;

-- Talebin kapanış zamanı: son karar anı
UPDATE request r SET closed_at = x.t, updated_at = x.t
FROM (SELECT request_id, max(decided_at) AS t FROM approval_step GROUP BY request_id) x
WHERE x.request_id = r.request_id AND r.status IN ('APPROVED', 'REJECTED', 'FULFILLED', 'CANCELLED') AND x.t IS NOT NULL;
UPDATE request SET closed_at = created_at + interval '1 day', updated_at = created_at + interval '1 day' WHERE status = 'CANCELLED' AND closed_at IS NULL;

\echo '== 7/9 Lisanslar, ödemeler, izin bakiyeleri'
INSERT INTO software_license (product_id, employee_id, request_id, start_date, end_date, unit_monthly_cost)
SELECT s.product_id, r.requester_id, r.request_id, d.day, (d.day + make_interval(months => s.duration_months))::date - 1,
       -- fiyat zamanla artmış: lisans anındaki birim fiyat (tarihsel maliyet, Q3)
       round(p.monthly_cost * (1 + 0.12 * (d.day - date '2022-11-01')::numeric / 1460), 2)
FROM request r JOIN software_request s USING (request_id) JOIN software_product p USING (product_id)
CROSS JOIN LATERAL (SELECT r.closed_at::date AS day) d
CROSS JOIN LATERAL generate_series(1, s.seat_count) seat
WHERE r.status = 'FULFILLED';

INSERT INTO reimbursement_payment (request_id, amount_try, paid_at, paid_by, bank_ref)
SELECT r.request_id, t.total_try, r.closed_at, (SELECT arr[1 + (r.request_id % cardinality(arr))::int] FROM fin), 'TR-EFT-' || r.request_id
FROM request r JOIN v_expense_request_total t USING (request_id) WHERE r.request_type = 'EXPENSE' AND r.status = 'FULFILLED' AND t.total_try > 0;

-- İzin bakiyeleri: kıdeme göre hak; onaylı izin günleri başlangıç yılından düşer (üst sınır hak+5)
INSERT INTO leave_balance (employee_id, leave_type_id, year, entitled_days, used_days)
SELECT e.employee_id, lt.leave_type_id, y, CASE lt.leave_type_id WHEN 1 THEN LEAST(26, 14 + (GREATEST(y - extract(year FROM e.hire_date), 0) / 5)::int * 3) WHEN 2 THEN 3 ELSE 0 END, 0
FROM employee e CROSS JOIN leave_type lt CROSS JOIN generate_series(2022, 2027) y WHERE y >= extract(year FROM e.hire_date);
UPDATE leave_balance b SET used_days = LEAST(b.entitled_days + 5, u.d)
FROM (SELECT r.requester_id AS emp, l.leave_type_id AS lt, extract(year FROM l.start_date)::int AS y, sum(l.day_count) AS d
      FROM leave_request l JOIN request r USING (request_id) WHERE l.balance_applied GROUP BY 1, 2, 3) u
WHERE b.employee_id = u.emp AND b.leave_type_id = u.lt AND b.year = u.y;
-- Hakkı olmayan yıla düşen onaylı izinler için bakiye satırı yoksa balance_applied geri alınır (tutarlılık)
UPDATE leave_request l SET balance_applied = FALSE
WHERE l.balance_applied AND NOT EXISTS (SELECT 1 FROM leave_balance b JOIN request r ON r.request_id = l.request_id
                                        WHERE b.employee_id = r.requester_id AND b.leave_type_id = l.leave_type_id AND b.year = extract(year FROM l.start_date)::int);

\echo '== 8/9 Yemek puanı, sohbet, bildirim'
-- Her menü kaleminin birkaç çalışan puanı vardır; çalışan = (menü, yemek, k) üzerinden bir hash, k için 97 adımı 1500 ile aralarında asal olduğundan
-- aynı kalemde çalışan tekrarlanmaz. Hedef ~300k satır.
INSERT INTO meal_rating (employee_id, menu_id, dish_id, rating, comment, rated_at)
SELECT 1 + ((mi.menu_id * 31 + mi.dish_id * 17 + k * 97) % :emp), mi.menu_id, mi.dish_id,
       -- yemek kalitesi bazı yemeklerde son 4 haftada düşer (Q5): dish_id % 9 = 0 olan yemeklerin puanı 1 Ekim'den itibaren doğrusal azalır
       GREATEST(1, LEAST(5, round(3.7 + (random() - 0.5) * 2.2 - CASE WHEN mi.dish_id % 9 = 0 AND m.menu_date > date '2026-10-01' THEN 1.8 * (m.menu_date - date '2026-10-01') / 29.0 ELSE 0 END)))::smallint,
       NULL, m.menu_date + interval '12 hours' + random() * interval '3 hours'
FROM menu_item mi JOIN daily_menu m USING (menu_id)
CROSS JOIN generate_series(1, 12) k
WHERE random() < LEAST(1, :scale::numeric * 0.88) AND m.menu_date <= CURRENT_DATE
ON CONFLICT DO NOTHING;

INSERT INTO chat_session (employee_id, started_at, last_message_at)
SELECT 1 + floor(random() * :emp)::int, t, t + interval '3 minutes'
FROM (SELECT now() - random() * interval '700 days' AS t FROM generate_series(1, (:scale::numeric * 50000)::int)) s;
INSERT INTO chat_message (session_id, sender, content, intent, latency_ms, created_at)
SELECT s.session_id, CASE WHEN k % 2 = 1 THEN 'USER' ELSE 'ASSISTANT' END, CASE WHEN k % 2 = 1 THEN 'Soru ' || s.session_id ELSE 'Cevap ' || s.session_id END,
       CASE WHEN k % 2 = 0 THEN (ARRAY['MENU','POLICY','POLICY','LEAVE_BALANCE','OTHER'])[1 + floor(random() * 5)::int] END,
       CASE WHEN k % 2 = 0 THEN 300 + floor(random() * 2500)::int END, s.started_at + k * interval '30 seconds'
FROM chat_session s CROSS JOIN LATERAL generate_series(1, 1 + 2 * (1 + (s.session_id % 4))) k;

INSERT INTO notification (recipient_id, request_id, message, is_read, created_at)
SELECT r.requester_id, r.request_id, (ARRAY['Talep durumunuz güncellendi','Onayınızı bekleyen yeni bir talep var','Talebiniz onaylandı','Masraf ödemeniz kaydedildi'])[1 + (r.request_id + k) % 4],
       r.created_at < now() - interval '30 days' OR random() < 0.4, r.created_at + k * interval '6 hours'
FROM request r CROSS JOIN LATERAL generate_series(1, 1 + (r.request_id % 5)) k WHERE r.status <> 'DRAFT'
ORDER BY r.request_id
LIMIT (:scale::numeric * 800000)::int;

\echo '== 9/9 Denetim kaydı'
INSERT INTO audit_log (actor_id, entity_name, entity_id, action, old_value, new_value, created_at)
SELECT s.decided_by_id, 'approval_step', s.request_id || '/' || s.step_no, 'UPDATE', 'status=PENDING', 'status=' || s.status, s.decided_at
FROM approval_step s WHERE s.decided_at IS NOT NULL ORDER BY s.decided_at LIMIT (:scale::numeric * 600000)::int;
INSERT INTO audit_log (actor_id, entity_name, entity_id, action, old_value, new_value, created_at)
SELECT r.requester_id, 'expense_item', i.request_id || '/' || i.item_no, 'INSERT', NULL, 'amount=' || i.amount || ' ' || i.currency_code, r.created_at
FROM expense_item i JOIN request r USING (request_id) ORDER BY r.created_at LIMIT (:scale::numeric * 100000)::int;
INSERT INTO audit_log (actor_id, entity_name, entity_id, action, old_value, new_value, created_at)
SELECT r.requester_id, 'request', r.request_id::text, 'INSERT', NULL, 'status=DRAFT', r.created_at FROM request r ORDER BY r.created_at LIMIT (:scale::numeric * 400000)::int;

-- Sequence'ları yüklenen kimliklerin ötesine taşı
DO $$
DECLARE t record;
BEGIN
    FOR t IN SELECT * FROM (VALUES ('department','dept_id'),('job_title','job_title_id'),('employee','employee_id'),('app_role','role_id'),('project','project_id'),
        ('leave_type','leave_type_id'),('expense_category','category_id'),('vehicle','vehicle_id'),('software_product','product_id'),('approval_rule','rule_id'),
        ('cafeteria','cafeteria_id'),('dish','dish_id'),('allergen','allergen_id'),('request','request_id')) AS v(tbl, col)
    LOOP
        EXECUTE format('SELECT setval(pg_get_serial_sequence(%L, %L), (SELECT max(%I) FROM %I))', t.tbl, t.col, t.col, t.tbl);
    END LOOP;
END $$;

ALTER TABLE employee ENABLE TRIGGER USER;
ALTER TABLE department ENABLE TRIGGER USER;
ALTER TABLE request ENABLE TRIGGER USER;
ALTER TABLE approval_step ENABLE TRIGGER USER;
ALTER TABLE reimbursement_payment ENABLE TRIGGER USER;
ALTER TABLE audit_log ENABLE TRIGGER USER;
ANALYZE;

SELECT 'employee' AS tablo, count(*) FROM employee UNION ALL SELECT 'request', count(*) FROM request
UNION ALL SELECT 'approval_step', count(*) FROM approval_step UNION ALL SELECT 'expense_item', count(*) FROM expense_item
UNION ALL SELECT 'receipt_file', count(*) FROM receipt_file UNION ALL SELECT 'notification', count(*) FROM notification
UNION ALL SELECT 'audit_log', count(*) FROM audit_log UNION ALL SELECT 'meal_rating', count(*) FROM meal_rating
UNION ALL SELECT 'chat_message', count(*) FROM chat_message UNION ALL SELECT 'software_license', count(*) FROM software_license
UNION ALL SELECT 'reimbursement_payment', count(*) FROM reimbursement_payment UNION ALL SELECT 'exchange_rate', count(*) FROM exchange_rate
UNION ALL SELECT 'leave_balance', count(*) FROM leave_balance ORDER BY 2 DESC;
