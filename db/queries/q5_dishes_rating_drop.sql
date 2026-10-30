-- Q5  Yemekhanede puanı son 4 haftada en çok düşen yemekler
-- Teknikler : JOIN (4 tablo), haftalık AVG ile GROUP BY / HAVING, LAG() penceresi, toplam değişim
-- Not       : Her hafta en az 5 puan olan yemekler değerlendirilir; "düşüş" = ardışık haftalık ortalama farklarının toplamı.
-- Aday indeks: meal_rating(rated_at)
WITH weekly AS (
    SELECT mr.dish_id,
           date_trunc('week', mr.rated_at)::date AS week_start,
           avg(mr.rating)                        AS avg_rating,
           count(*)                              AS rating_count
    FROM meal_rating mr
    JOIN daily_menu m ON m.menu_id = mr.menu_id
    WHERE mr.rated_at >= date_trunc('week', now()) - interval '4 weeks'
    GROUP BY mr.dish_id, date_trunc('week', mr.rated_at)
    HAVING count(*) >= 5
), changes AS (
    SELECT w.*, LAG(w.avg_rating) OVER (PARTITION BY w.dish_id ORDER BY w.week_start) AS prev_avg
    FROM weekly w
)
SELECT d.dish_id,
       d.name,
       d.category,
       count(*) FILTER (WHERE c.prev_avg IS NOT NULL)        AS compared_weeks,
       round(max(c.avg_rating) FILTER (WHERE c.prev_avg IS NULL), 2) AS first_week_avg,
       round(sum(c.avg_rating - c.prev_avg), 2)              AS total_change
FROM changes c
JOIN dish d ON d.dish_id = c.dish_id
GROUP BY d.dish_id, d.name, d.category
HAVING sum(c.avg_rating - c.prev_avg) < 0
ORDER BY total_change ASC
LIMIT 10;
