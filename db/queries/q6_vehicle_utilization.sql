-- Q6  Araç filosu doluluk oranı: araç başına aylık kullanılan saat / aydaki toplam saat (son 12 ay)
-- Teknikler : generate_series ile ay takvimi, CROSS JOIN + LEFT JOIN (3 tablo), aralık kesişimi (LEAST/GREATEST), GROUP BY
-- Not       : Yalnızca ONAYLI ve aktif rezervasyonlar sayılır; ay sınırını aşan rezervasyon aylara bölünür.
-- Aday indeks: vehicle_request(start_at) WHERE is_active AND vehicle_id IS NOT NULL
WITH months AS (
    SELECT m AS month_start, m + interval '1 month' AS month_end
    FROM generate_series(date_trunc('month', now()) - interval '11 months', date_trunc('month', now()), interval '1 month') m
)
SELECT v.plate,
       to_char(mo.month_start, 'YYYY-MM') AS month,
       round(COALESCE(sum(extract(epoch FROM LEAST(vr.end_at, mo.month_end) - GREATEST(vr.start_at, mo.month_start))) / 3600, 0), 1) AS used_hours,
       round(100 * COALESCE(sum(extract(epoch FROM LEAST(vr.end_at, mo.month_end) - GREATEST(vr.start_at, mo.month_start))), 0)
                 / extract(epoch FROM mo.month_end - mo.month_start), 2) AS utilization_pct
FROM vehicle v
CROSS JOIN months mo
LEFT JOIN vehicle_request vr ON vr.vehicle_id = v.vehicle_id AND vr.is_active
                            AND vr.start_at < mo.month_end AND vr.end_at > mo.month_start
LEFT JOIN request r ON r.request_id = vr.request_id AND r.status = 'APPROVED'
GROUP BY v.vehicle_id, v.plate, mo.month_start, mo.month_end
ORDER BY v.plate, mo.month_start;
