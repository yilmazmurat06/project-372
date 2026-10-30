-- İndeksli / indekssiz karşılaştırma: sorguyu önce indeks YOKKEN, sonra indeks VARKEN ölçer ve bir markdown satırı döndürür.
-- Parametreler: etiket, sorgu, indeksi kaldıran SQL, indeksi kuran SQL, ANALYZE SQL, boyutu ölçülecek indeks adı, temizlik SQL'i.
-- Temizlik '' ise indeks bırakılır (şemadaki kalıcı indeksler); dolu ise aday indeks ölçüm sonrası kaldırılır.
CREATE OR REPLACE FUNCTION pg_temp.run_case(label text, q text, drop_sql text, create_sql text, analyze_sql text, size_idx text, cleanup_sql text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE b record; a record; sz text;
BEGIN
    IF drop_sql <> '' THEN EXECUTE drop_sql; END IF;
    IF analyze_sql <> '' THEN EXECUTE analyze_sql; END IF;
    SELECT * INTO b FROM pg_temp.explain_summary(q, 5);
    EXECUTE create_sql;
    IF analyze_sql <> '' THEN EXECUTE analyze_sql; END IF;
    SELECT * INTO a FROM pg_temp.explain_summary(q, 5);
    sz := pg_size_pretty(pg_relation_size(to_regclass(size_idx)));
    IF cleanup_sql <> '' THEN EXECUTE cleanup_sql; END IF;
    RETURN format('| %s | %s | %s | %sx | %s | %s | %s |', label, b.exec_ms, a.exec_ms,
                  COALESCE(round(b.exec_ms / NULLIF(a.exec_ms, 0), 1)::text, '-'), sz, b.scans, a.scans);
END $$;
