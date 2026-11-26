-- WorkDesk: analitik sorgular için ek indeksler. Yalnızca db/perf/RESULTS.md ölçümünde fayda gösterenler alınmıştır.
-- Q5 (yemek puanı düşüşü): son 4 haftalık dar pencere, meal_rating(rated_at) üzerinde Bitmap Index Scan -> 21,1 ms -> 2,9 ms (7,2x), 6,8 MB.
-- Diğer aday indeksler (Q1-Q4, Q6-Q8) bu hacimde fayda sağlamadığı için eklenmedi: bkz. db/perf/ANALYSIS.md.
CREATE INDEX IF NOT EXISTS idx_meal_rating_rated_at ON meal_rating (rated_at);

-- Yük testi (26 Kasım): yemek takvimi ve ana sayfa her menü satırı için ortalama puanı okur. Birincil anahtar
-- employee_id ile başladığı için indeks yokken meal_rating her satırda baştan taranıyordu.
-- ~297 bin puanla /menus sorgusu 761 ms -> 1,3 ms (Index Only Scan), indeks 9 MB.
CREATE INDEX IF NOT EXISTS idx_meal_rating_menu_dish ON meal_rating (menu_id, dish_id) INCLUDE (rating);
