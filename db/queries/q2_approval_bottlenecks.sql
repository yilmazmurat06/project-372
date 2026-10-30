-- Q2  Onay darboğazları: karar veren başına ortalama karar süresi ve departman içi sıralaması
-- Teknikler : JOIN (4 tablo), AVG(interval), HAVING, RANK() OVER (PARTITION BY departman)
-- Not       : Süre = decided_at - activated_at (talebin açılışı değil, adımın sıra ona geldiği an). Karar veren = fiilen karar veren.
-- Aday indeks: approval_step(decided_at) WHERE decided_at IS NOT NULL
SELECT d.name                                                              AS dept_name,
       e.employee_id,
       e.first_name || ' ' || e.last_name                                  AS approver,
       count(*)                                                            AS decisions,
       round(extract(epoch FROM avg(s.decided_at - s.activated_at)) / 3600, 1) AS avg_hours,
       RANK() OVER (PARTITION BY d.dept_id
                    ORDER BY avg(s.decided_at - s.activated_at) DESC)      AS slowness_rank_in_dept
FROM approval_step s
JOIN employee e   ON e.employee_id = s.decided_by_id
JOIN department d ON d.dept_id = e.dept_id
JOIN request r    ON r.request_id = s.request_id
WHERE s.status IN ('APPROVED', 'REJECTED')
  AND s.decided_at >= now() - interval '12 months'
GROUP BY d.dept_id, d.name, e.employee_id, e.first_name, e.last_name
HAVING count(*) >= 20
ORDER BY d.name, slowness_rank_in_dept
LIMIT 100;
