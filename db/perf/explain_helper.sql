-- EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) sonucunu tek satırda özetleyen yardımcı.
-- Her sorgu N kez çalıştırılır (ilk çalıştırma önbelleği ısıtır, ölçüme dahil edilmez); süre = kalan çalıştırmaların medyanı.
-- Kullanım:  SELECT * FROM pg_temp.explain_summary($$ SELECT ... $$, 5);
CREATE OR REPLACE FUNCTION pg_temp.explain_summary(q text, runs int DEFAULT 5)
RETURNS TABLE (exec_ms numeric, plan_ms numeric, total_cost numeric, shared_hit bigint, shared_read bigint, rows_out bigint, scans text)
LANGUAGE plpgsql AS $$
DECLARE
    j     json;
    times numeric[] := '{}';
    i     int;
BEGIN
    FOR i IN 1 .. runs LOOP
        EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' || q INTO j;
        IF i > 1 OR runs = 1 THEN
            times := times || ((j -> 0 ->> 'Execution Time')::numeric);
        END IF;
    END LOOP;
    SELECT percentile_disc(0.5) WITHIN GROUP (ORDER BY t) INTO exec_ms FROM unnest(times) t;
    plan_ms     := (j -> 0 ->> 'Planning Time')::numeric;
    total_cost  := (j -> 0 -> 'Plan' ->> 'Total Cost')::numeric;
    shared_hit  := COALESCE((j -> 0 -> 'Plan' ->> 'Shared Hit Blocks')::bigint, 0);
    shared_read := COALESCE((j -> 0 -> 'Plan' ->> 'Shared Read Blocks')::bigint, 0);
    rows_out    := (j -> 0 -> 'Plan' ->> 'Actual Rows')::bigint;
    -- Plandaki tarama düğümleri: "Seq Scan on request", "Index Scan (idx_request_requester) on request", "Bitmap Index Scan (idx)" ...
    SELECT string_agg(DISTINCT d, '; ' ORDER BY d) INTO scans FROM (
        SELECT (n ->> 'Node Type') || COALESCE(' (' || (n ->> 'Index Name') || ')', '') || COALESCE(' on ' || (n ->> 'Relation Name'), '') AS d
        FROM jsonb_path_query(j::jsonb, 'strict $.** ? (@.type() == "object" && (exists(@."Relation Name") || exists(@."Index Name")))') AS n
    ) x;
    RETURN NEXT;
END $$;
