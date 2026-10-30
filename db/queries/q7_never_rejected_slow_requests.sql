-- Q7  Hiç reddedilmemiş ama ortalamadan uzun bekleyen talep türleri ve projeleri
-- Teknikler : korelasyonlu NOT EXISTS, GROUP BY / HAVING içinde korelasyonlu skaler alt sorgu, JOIN (3 tablo)
-- Not       : Bekleme = kapanış (veya hâlâ açıksa şimdi) - oluşturulma. Karşılaştırma aynı talep türünün genel ortalamasıdır.
--             Taslaklar (DRAFT) hiç gönderilmediği için kapsam dışıdır.
-- Aday indeks: request(project_id, request_type, status)
SELECT d.name  AS dept_name,
       p.code  AS project_code,
       r.request_type,
       count(*) AS requests,
       round(extract(epoch FROM avg(COALESCE(r.closed_at, now()) - r.created_at)) / 86400, 2) AS avg_wait_days,
       round(extract(epoch FROM (SELECT avg(COALESCE(c.closed_at, now()) - c.created_at)
                                   FROM request c
                                  WHERE c.request_type = r.request_type AND c.status <> 'DRAFT')) / 86400, 2) AS type_avg_wait_days
FROM request r
JOIN project p    ON p.project_id = r.project_id
JOIN department d ON d.dept_id = p.dept_id
WHERE r.status <> 'DRAFT'
  AND NOT EXISTS (SELECT 1 FROM request x
                   WHERE x.project_id = r.project_id AND x.request_type = r.request_type AND x.status = 'REJECTED')
GROUP BY d.name, p.project_id, p.code, r.request_type
HAVING avg(COALESCE(r.closed_at, now()) - r.created_at)
     > (SELECT avg(COALESCE(c.closed_at, now()) - c.created_at) FROM request c
         WHERE c.request_type = r.request_type AND c.status <> 'DRAFT')
ORDER BY avg_wait_days DESC
LIMIT 50;
