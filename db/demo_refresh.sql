-- Demo gününden önce çalıştırılır: seed/data-gen menüleri ve döviz kurları yüklendiği güne göre üretilir, eskir.
-- Eksik iş günü kurlarını son bilinen değerle doldurur ve bugünden itibaren yedi günün menüsünü tamamlar.
-- Veri silmez; yeniden çalıştırmak zararsızdır.
BEGIN;

INSERT INTO exchange_rate (currency_code, rate_date, rate_to_try)
SELECT last.currency_code, d::date, last.rate_to_try
FROM (SELECT DISTINCT ON (currency_code) currency_code, rate_date, rate_to_try
      FROM exchange_rate ORDER BY currency_code, rate_date DESC) AS last
CROSS JOIN LATERAL generate_series(last.rate_date + 1, CURRENT_DATE, interval '1 day') AS d
WHERE extract(isodow FROM d) < 6
ON CONFLICT DO NOTHING;

-- Eski seed açık numarayla eklediği menülerden sonra sayacı ilerletmemişti; yoksa yeni menü var olan numarayı alır.
SELECT setval(pg_get_serial_sequence('daily_menu', 'menu_id'), (SELECT max(menu_id) FROM daily_menu))
WHERE EXISTS (SELECT 1 FROM daily_menu);

-- Her yemekhane ve öğün için en son menünün yemekleri eksik günlere kopyalanır.
WITH template AS (
    SELECT DISTINCT ON (cafeteria_id, meal_period) cafeteria_id, meal_period, menu_id
    FROM daily_menu ORDER BY cafeteria_id, meal_period, menu_date DESC
), added AS (
    INSERT INTO daily_menu (cafeteria_id, menu_date, meal_period)
    SELECT t.cafeteria_id, CURRENT_DATE + day, t.meal_period
    FROM template t CROSS JOIN generate_series(0, 6) AS day
    ON CONFLICT (cafeteria_id, menu_date, meal_period) DO NOTHING
    RETURNING menu_id, cafeteria_id, meal_period
)
INSERT INTO menu_item (menu_id, dish_id)
SELECT a.menu_id, i.dish_id
FROM added a
JOIN template t ON t.cafeteria_id = a.cafeteria_id AND t.meal_period = a.meal_period
JOIN menu_item i ON i.menu_id = t.menu_id;

COMMIT;
