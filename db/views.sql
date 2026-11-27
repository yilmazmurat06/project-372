-- WorkDesk: view'lar (PostgreSQL 16)
-- Kurulum sırası: schema.sql -> integrity.sql -> functions.sql -> views.sql -> roles.sql
--
-- View sahibi (workdesk_admin) ham tablolara erişebilir; reporting ve chatbot rolleri ise yalnızca
-- kendilerine GRANT edilen view'ları okur (security_invoker kapalı). Kolon sözleşmesi: backend/DB_CONTRACT.md.

-- ---------------------------------------------------------------------------
-- Masraf kalemi TL karşılığı: harcama tarihindeki ya da ondan önceki en yakın kur (LATERAL)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_expense_item_try AS
SELECT i.request_id,
       i.item_no,
       r.requester_id,
       e.dept_id,
       i.category_id,
       c.name              AS category_name,
       i.spent_on,
       i.merchant,
       i.amount,
       i.currency_code,
       CASE WHEN i.currency_code = 'TRY' THEN 1 ELSE x.rate_to_try END AS rate_to_try,
       x.rate_date,
       i.amount * CASE WHEN i.currency_code = 'TRY' THEN 1 ELSE x.rate_to_try END AS amount_try,
       -- kategori limiti TL cinsinden; döviz kaleminde TL karşılığı ile karşılaştırılır
       (c.max_per_item IS NOT NULL
        AND i.amount * CASE WHEN i.currency_code = 'TRY' THEN 1 ELSE x.rate_to_try END > c.max_per_item)
                           AS exceeds_category_limit
FROM expense_item i
JOIN expense_request er ON er.request_id = i.request_id
JOIN request r          ON r.request_id = er.request_id
JOIN employee e         ON e.employee_id = r.requester_id
JOIN expense_category c ON c.category_id = i.category_id
LEFT JOIN LATERAL (
    SELECT t.rate_to_try, t.rate_date
    FROM exchange_rate t
    WHERE t.currency_code = i.currency_code
      AND t.rate_date <= i.spent_on
    ORDER BY t.rate_date DESC
    LIMIT 1
) x ON i.currency_code <> 'TRY';

COMMENT ON VIEW v_expense_item_try IS 'Masraf kalemi başına TL karşılığı. Kur yoksa rate_to_try/amount_try NULL (backend gönderimde reddeder).';

-- ---------------------------------------------------------------------------
-- Masraf talebi başına toplam (talepte saklanmaz, türetilir)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_expense_request_total AS
SELECT t.request_id,
       t.requester_id,
       r.status,
       count(*)                                            AS item_count,
       count(f.file_id)                                    AS receipt_count,
       count(*) FILTER (WHERE t.amount_try IS NULL)        AS missing_rate_count,
       round(sum(t.amount_try), 2)                         AS total_try
FROM v_expense_item_try t
JOIN request r ON r.request_id = t.request_id
LEFT JOIN receipt_file f ON f.request_id = t.request_id AND f.item_no = t.item_no
GROUP BY t.request_id, t.requester_id, r.status;

-- ---------------------------------------------------------------------------
-- Kalan izin günleri (negatif olabilir: avans izin, en az -5)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_leave_balance_remaining AS
SELECT b.employee_id,
       e.first_name || ' ' || e.last_name AS employee_name,
       e.dept_id,
       b.leave_type_id,
       t.name                             AS leave_type,
       b.year,
       b.entitled_days,
       b.used_days,
       b.entitled_days - b.used_days      AS remaining_days
FROM leave_balance b
JOIN employee e   ON e.employee_id = b.employee_id
JOIN leave_type t ON t.leave_type_id = b.leave_type_id;

-- ---------------------------------------------------------------------------
-- Bugün geçerli vekâletler
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_active_delegations AS
SELECT d.delegation_id,
       d.delegator_id,
       a.first_name || ' ' || a.last_name AS delegator_name,
       d.delegate_id,
       b.first_name || ' ' || b.last_name AS delegate_name,
       d.start_date,
       d.end_date,
       d.request_type,
       d.reason
FROM approval_delegation d
JOIN employee a ON a.employee_id = d.delegator_id AND a.is_active
JOIN employee b ON b.employee_id = d.delegate_id  AND b.is_active
WHERE CURRENT_DATE BETWEEN d.start_date AND d.end_date;

-- ---------------------------------------------------------------------------
-- Talep özeti: talep + talep eden + departman + proje + mevcut onay adımı
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_request_overview AS
SELECT r.request_id,
       r.request_type,
       r.title,
       r.status,
       r.priority,
       r.created_at,
       r.closed_at,
       r.requester_id,
       e.first_name || ' ' || e.last_name AS requester_name,
       e.dept_id,
       d.name                             AS dept_name,
       r.project_id,
       p.code                             AS project_code,
       s.step_no                          AS current_step_no,
       s.approver_id                      AS current_approver_id,
       ar.code                            AS current_approver_role,
       CASE WHEN s.approver_id IS NOT NULL THEN ap.first_name || ' ' || ap.last_name END AS current_approver_name
FROM request r
JOIN employee e        ON e.employee_id = r.requester_id
JOIN department d      ON d.dept_id = e.dept_id
LEFT JOIN project p    ON p.project_id = r.project_id
LEFT JOIN approval_step s ON s.request_id = r.request_id AND s.status = 'PENDING'
LEFT JOIN employee ap  ON ap.employee_id = s.approver_id
LEFT JOIN app_role ar  ON ar.role_id = s.approver_role_id;

-- ---------------------------------------------------------------------------
-- Onay kutusu: her PENDING adım için karar verebilecek kişiler (atanan, role üye, aktif vekil).
-- Filtre: WHERE eligible_employee_id = :kullanıcı. Talep sahibi hiçbir kolda yer almaz.
-- Not: organizasyon değişikliği sonrası atama tutarlılığını backend (step_authority) ayrıca doğrular.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_my_pending_approvals AS
SELECT s.request_id, s.step_no, r.request_type, r.title, r.priority, r.requester_id, s.activated_at,
       s.approver_id, s.approver_role_id,
       s.approver_id AS eligible_employee_id, 'ASSIGNED'::text AS via, NULL::int AS delegation_id
FROM approval_step s
JOIN request r  ON r.request_id = s.request_id AND r.status = 'PENDING'
JOIN employee a ON a.employee_id = s.approver_id AND a.is_active
WHERE s.status = 'PENDING' AND s.approver_id <> r.requester_id
UNION ALL
SELECT s.request_id, s.step_no, r.request_type, r.title, r.priority, r.requester_id, s.activated_at,
       s.approver_id, s.approver_role_id,
       er.employee_id, 'ROLE', NULL
FROM approval_step s
JOIN request r        ON r.request_id = s.request_id AND r.status = 'PENDING'
JOIN employee_role er ON er.role_id = s.approver_role_id
JOIN employee m       ON m.employee_id = er.employee_id AND m.is_active
WHERE s.status = 'PENDING' AND er.employee_id <> r.requester_id
UNION ALL
SELECT s.request_id, s.step_no, r.request_type, r.title, r.priority, r.requester_id, s.activated_at,
       s.approver_id, s.approver_role_id,
       d.delegate_id, 'DELEGATION', d.delegation_id
FROM approval_step s
JOIN request r             ON r.request_id = s.request_id AND r.status = 'PENDING'
JOIN approval_delegation d ON d.delegator_id = s.approver_id
                          AND CURRENT_DATE BETWEEN d.start_date AND d.end_date
                          AND (d.request_type IS NULL OR d.request_type = r.request_type)
JOIN employee dl           ON dl.employee_id = d.delegate_id AND dl.is_active
WHERE s.status = 'PENDING' AND s.approver_id IS NOT NULL AND d.delegate_id <> r.requester_id;

-- ---------------------------------------------------------------------------
-- Yemekhane: bugünün menüsü, alerjenler, ortalama puan
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_today_menu AS
SELECT m.menu_id,
       c.cafeteria_id,
       c.name                AS cafeteria_name,
       m.menu_date,
       m.meal_period,
       d.dish_id,
       d.name                AS dish_name,
       d.category,
       d.calories,
       d.is_vegetarian,
       (SELECT string_agg(a.name, ', ' ORDER BY a.name)
          FROM dish_allergen da JOIN allergen a ON a.allergen_id = da.allergen_id
         WHERE da.dish_id = d.dish_id)                                   AS allergens,
       (SELECT round(avg(mr.rating), 2) FROM meal_rating mr
         WHERE mr.menu_id = m.menu_id AND mr.dish_id = d.dish_id)        AS avg_rating,
       (SELECT count(*) FROM meal_rating mr
         WHERE mr.menu_id = m.menu_id AND mr.dish_id = d.dish_id)        AS rating_count
FROM daily_menu m
JOIN cafeteria c ON c.cafeteria_id = m.cafeteria_id
JOIN menu_item mi ON mi.menu_id = m.menu_id
JOIN dish d ON d.dish_id = mi.dish_id
WHERE m.menu_date = CURRENT_DATE;

-- ---------------------------------------------------------------------------
-- Raporlama: departman bazında aylık onaylı masraf (TL). Departman = talep edenin güncel departmanı.
-- Yalnızca APPROVED ve FULFILLED talepler (para çıkışı olanlar). Ay: harcama tarihi.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_department_monthly_spend WITH (security_barrier = true) AS
SELECT d.dept_id,
       d.name                                   AS dept_name,
       date_trunc('month', t.spent_on)::date    AS month,
       count(DISTINCT t.request_id)             AS request_count,
       count(*)                                 AS item_count,
       count(*) FILTER (WHERE t.amount_try IS NULL) AS missing_rate_items,
       round(sum(t.amount_try), 2)              AS total_try
FROM v_expense_item_try t
JOIN request r    ON r.request_id = t.request_id AND r.status IN ('APPROVED', 'FULFILLED')
JOIN department d ON d.dept_id = t.dept_id
GROUP BY d.dept_id, d.name, date_trunc('month', t.spent_on);

-- ---------------------------------------------------------------------------
-- Asistanın okuyabildiği tek veri kaynakları
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_chatbot_menu WITH (security_barrier = true) AS
SELECT c.name AS cafeteria_name,
       m.menu_date,
       m.meal_period,
       d.name AS dish_name,
       COALESCE((SELECT string_agg(a.name, ', ' ORDER BY a.name)
                   FROM dish_allergen da JOIN allergen a ON a.allergen_id = da.allergen_id
                  WHERE da.dish_id = d.dish_id), 'yok') AS allergens
FROM daily_menu m
JOIN cafeteria c  ON c.cafeteria_id = m.cafeteria_id
JOIN menu_item mi ON mi.menu_id = m.menu_id
JOIN dish d       ON d.dish_id = mi.dish_id;

CREATE OR REPLACE VIEW v_chatbot_policy WITH (security_barrier = true) AS
SELECT pc.doc_id,
       pc.chunk_no,
       pd.title,
       pd.version,
       pc.content,
       pc.embedding
FROM policy_chunk pc
JOIN policy_document pd ON pd.doc_id = pc.doc_id
WHERE pd.is_active
  AND (pd.effective_date IS NULL OR pd.effective_date <= CURRENT_DATE);

-- ---------------------------------------------------------------------------
-- Rapor: onay süreleri (son 12 ay). Talep sahibinin departmanı × talep türü; süre adım sırası geldiği andan karara (Q2).
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_department_approval_duration AS
SELECT d.dept_id,
       d.name AS dept_name,
       r.request_type,
       count(*) AS decisions,
       round((extract(epoch FROM avg(s.decided_at - s.activated_at)) / 3600)::numeric, 1) AS avg_hours,
       round((extract(epoch FROM max(s.decided_at - s.activated_at)) / 3600)::numeric, 1) AS max_hours
FROM approval_step s
JOIN request r    ON r.request_id = s.request_id
JOIN employee e   ON e.employee_id = r.requester_id
JOIN department d ON d.dept_id = e.dept_id
WHERE s.status IN ('APPROVED', 'REJECTED')
  AND s.decided_at >= now() - interval '12 months'
GROUP BY d.dept_id, d.name, r.request_type;

-- ---------------------------------------------------------------------------
-- Rapor: projeye göre lisans maliyeti (Q3). Atama anındaki birim fiyat x talep edilen süre; projesiz talepler dışarıda.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_project_license_cost AS
SELECT p.dept_id,
       d.name AS dept_name,
       p.project_id,
       p.code AS project_code,
       p.name AS project_name,
       count(*) AS licenses,
       round(sum(l.unit_monthly_cost * sr.duration_months), 2) AS total_cost_try
FROM software_license l
JOIN software_request sr ON sr.request_id = l.request_id
JOIN request r           ON r.request_id = sr.request_id
JOIN project p           ON p.project_id = r.project_id
JOIN department d        ON d.dept_id = p.dept_id
GROUP BY p.dept_id, d.name, p.project_id, p.code, p.name;
