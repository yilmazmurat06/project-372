-- Q4  Yıllık izin hakkının %80'inden fazlasını kullanan çalışanlar ve izinlerinin aylara göre kümülatif dağılımı
-- Teknikler : JOIN (5 tablo), GROUP BY / HAVING, SUM() OVER (PARTITION BY çalışan ORDER BY ay) kümülatif toplam
-- Parametre : params CTE'sindeki yıl (varsayılan: bu yıl)
-- Aday indeks: leave_request(start_date) WHERE balance_applied
WITH params AS (
    SELECT EXTRACT(YEAR FROM CURRENT_DATE)::int AS year
), heavy AS (
    SELECT b.employee_id, b.entitled_days, b.used_days
    FROM leave_balance b
    WHERE b.leave_type_id = 1 AND b.year = (SELECT year FROM params) AND b.entitled_days > 0
      AND b.used_days > 0.8 * b.entitled_days
), monthly AS (
    SELECT r.requester_id                         AS employee_id,
           extract(month FROM l.start_date)::int  AS month_no,
           sum(l.day_count)                       AS days
    FROM leave_request l
    JOIN request r ON r.request_id = l.request_id
    WHERE l.balance_applied AND l.leave_type_id = 1 AND extract(year FROM l.start_date) = (SELECT year FROM params)
    GROUP BY r.requester_id, extract(month FROM l.start_date)
    HAVING sum(l.day_count) > 0
)
SELECT d.name                              AS dept_name,
       e.employee_id,
       e.first_name || ' ' || e.last_name  AS employee,
       h.entitled_days,
       h.used_days,
       round(100.0 * h.used_days / h.entitled_days, 1) AS used_pct,
       m.month_no,
       m.days                              AS days_in_month,
       SUM(m.days) OVER (PARTITION BY m.employee_id ORDER BY m.month_no) AS cumulative_days
FROM heavy h
JOIN employee e   ON e.employee_id = h.employee_id
JOIN department d ON d.dept_id = e.dept_id
JOIN monthly m    ON m.employee_id = h.employee_id
ORDER BY d.name, e.employee_id, m.month_no
LIMIT 200;
