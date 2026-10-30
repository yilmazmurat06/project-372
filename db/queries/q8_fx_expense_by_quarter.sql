-- Q8  Döviz cinsinden masrafların TL karşılığı: para birimi ve çeyrek bazında toplam (ara toplam ve genel toplam dahil)
-- Teknikler : JOIN (4 tablo), LATERAL alt sorgu (harcama tarihine en yakın önceki kur), GROUP BY ROLLUP, GROUPING()
-- Aday indeks: expense_item(currency_code, spent_on) WHERE currency_code <> 'TRY'
SELECT CASE WHEN GROUPING(i.currency_code) = 1 THEN 'GENEL TOPLAM' ELSE i.currency_code END AS currency,
       CASE WHEN GROUPING(date_trunc('quarter', i.spent_on)) = 1 THEN 'ara toplam'
            ELSE to_char(date_trunc('quarter', i.spent_on), 'YYYY "Ç"Q') END                  AS quarter,
       count(*)                              AS items,
       round(sum(i.amount), 2)               AS foreign_total,
       round(sum(i.amount * x.rate_to_try), 2) AS try_total
FROM expense_item i
JOIN expense_request er ON er.request_id = i.request_id
JOIN request r          ON r.request_id = er.request_id AND r.status IN ('APPROVED', 'FULFILLED')
JOIN currency c         ON c.currency_code = i.currency_code
CROSS JOIN LATERAL (
    SELECT t.rate_to_try
    FROM exchange_rate t
    WHERE t.currency_code = i.currency_code AND t.rate_date <= i.spent_on
    ORDER BY t.rate_date DESC
    LIMIT 1
) x
WHERE i.currency_code <> 'TRY'
GROUP BY ROLLUP (i.currency_code, date_trunc('quarter', i.spent_on))
ORDER BY GROUPING(i.currency_code), i.currency_code, GROUPING(date_trunc('quarter', i.spent_on)), date_trunc('quarter', i.spent_on);
