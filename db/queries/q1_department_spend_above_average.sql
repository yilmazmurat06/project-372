-- Q1  Son 12 ayda departman başına aylık masraf iadesi; şirket ortalamasının üstündeki departmanlar
-- Teknikler : 5 tablo JOIN (view içinde LATERAL kur araması dahil), GROUP BY / HAVING, alt sorgu (şirket ortalaması), CTE
-- Not       : Yalnızca para çıkışı olan talepler (APPROVED, FULFILLED) sayılır; TL karşılığı harcama tarihindeki kurdandır.
-- Aday indeks: expense_item(spent_on)  -> 12 aylık aralık taraması
WITH monthly AS (
    SELECT d.dept_id,
           d.name                                  AS dept_name,
           date_trunc('month', t.spent_on)::date   AS month,
           sum(t.amount_try)                       AS total_try
    FROM v_expense_item_try t
    JOIN request r    ON r.request_id = t.request_id AND r.status IN ('APPROVED', 'FULFILLED')
    JOIN department d ON d.dept_id = t.dept_id
    WHERE t.spent_on >= (date_trunc('month', CURRENT_DATE) - interval '12 months')::date
    GROUP BY d.dept_id, d.name, date_trunc('month', t.spent_on)
)
SELECT dept_id,
       dept_name,
       count(*)                        AS active_months,
       round(avg(total_try), 2)        AS avg_monthly_try,
       round(sum(total_try), 2)        AS total_12m_try,
       round((SELECT avg(total_try) FROM monthly), 2) AS company_avg_monthly_try
FROM monthly
GROUP BY dept_id, dept_name
HAVING avg(total_try) > (SELECT avg(total_try) FROM monthly)
ORDER BY avg_monthly_try DESC;
