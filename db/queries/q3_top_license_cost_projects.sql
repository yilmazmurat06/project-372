-- Q3  Her departmanda en çok lisans maliyeti üreten ilk 3 proje
-- Teknikler : JOIN (5 tablo), CTE/alt sorgu, ROW_NUMBER() OVER (PARTITION BY departman ORDER BY maliyet DESC)
-- Not       : Maliyet = lisansın atama anındaki birim fiyatı (software_license.unit_monthly_cost) x talep edilen süre (ay).
--             Ürün fiyatı sonradan değişse de tarihsel maliyet bozulmaz (REVIEW #5).
-- Aday indeks: software_license(request_id), request(project_id)
WITH project_cost AS (
    SELECT p.dept_id,
           p.project_id,
           p.code,
           p.name,
           count(*)                                          AS licenses,
           sum(l.unit_monthly_cost * sr.duration_months)     AS total_cost
    FROM software_license l
    JOIN software_request sr ON sr.request_id = l.request_id
    JOIN request r           ON r.request_id = sr.request_id
    JOIN project p           ON p.project_id = r.project_id
    GROUP BY p.dept_id, p.project_id, p.code, p.name
), ranked AS (
    SELECT pc.*, ROW_NUMBER() OVER (PARTITION BY pc.dept_id ORDER BY pc.total_cost DESC) AS rn
    FROM project_cost pc
)
SELECT d.name AS dept_name, ranked.code AS project_code, ranked.name AS project_name,
       ranked.licenses, round(ranked.total_cost, 2) AS total_cost_try, ranked.rn AS rank_in_dept
FROM ranked
JOIN department d ON d.dept_id = ranked.dept_id
WHERE ranked.rn <= 3
ORDER BY d.name, ranked.rn;
