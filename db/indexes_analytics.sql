-- WorkDesk: analitik sorgular için ek indeksler. Yalnızca db/perf/RESULTS.md ölçümünde fayda gösterenler alınmıştır.
-- Q5 (yemek puanı düşüşü): son 4 haftalık dar pencere, meal_rating(rated_at) üzerinde Bitmap Index Scan -> 21,1 ms -> 2,9 ms (7,2x), 6,8 MB.
-- Diğer aday indeksler (Q1-Q4, Q6-Q8) bu hacimde fayda sağlamadığı için eklenmedi: bkz. db/perf/ANALYSIS.md.
CREATE INDEX IF NOT EXISTS idx_meal_rating_rated_at ON meal_rating (rated_at);
