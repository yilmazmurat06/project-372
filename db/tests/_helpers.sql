-- Test yardımcıları. Her test dosyası başında \ir _helpers.sql ile alır; süper kullanıcı olarak çalışır.
-- Her dosya BEGIN ... ROLLBACK içindedir: veritabanı testten sonra başlangıç durumuna döner.
SET client_min_messages = notice;

-- stmt çalıştırılır (isteğe bağlı olarak bir rolle); beklenen SQLSTATE ile hata vermezse test düşer.
CREATE OR REPLACE FUNCTION pg_temp.expect_error(label text, stmt text, expected text, as_role text DEFAULT NULL)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE got text := NULL; msg text;
BEGIN
    BEGIN
        IF as_role IS NOT NULL THEN EXECUTE format('SET LOCAL ROLE %I', as_role); END IF;
        EXECUTE stmt;
    EXCEPTION WHEN OTHERS THEN
        got := SQLSTATE; msg := left(SQLERRM, 300);
    END;
    RESET ROLE;
    IF got IS NULL THEN
        RAISE EXCEPTION 'FAIL: % (hata bekleniyordu, işlem başarılı oldu)', label;
    ELSIF got <> expected THEN
        RAISE EXCEPTION 'FAIL: % (beklenen %, gelen %: %)', label, expected, got, msg;
    END IF;
    RAISE NOTICE 'PASS: % [%]', label, got;
END $$;

-- stmt başarıyla çalışmalı
CREATE OR REPLACE FUNCTION pg_temp.expect_ok(label text, stmt text, as_role text DEFAULT NULL)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE got text := NULL; msg text;
BEGIN
    BEGIN
        IF as_role IS NOT NULL THEN EXECUTE format('SET LOCAL ROLE %I', as_role); END IF;
        EXECUTE stmt;
    EXCEPTION WHEN OTHERS THEN
        got := SQLSTATE; msg := left(SQLERRM, 300);
    END;
    RESET ROLE;
    IF got IS NOT NULL THEN
        RAISE EXCEPTION 'FAIL: % (başarı bekleniyordu, hata: % %)', label, got, msg;
    END IF;
    RAISE NOTICE 'PASS: %', label;
END $$;

-- skaler sonuç denetimi
CREATE OR REPLACE FUNCTION pg_temp.expect_value(label text, query text, expected text, as_role text DEFAULT NULL)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE got text;
BEGIN
    IF as_role IS NOT NULL THEN EXECUTE format('SET LOCAL ROLE %I', as_role); END IF;
    EXECUTE query INTO got;
    RESET ROLE;
    IF got IS DISTINCT FROM expected THEN
        RAISE EXCEPTION 'FAIL: % (beklenen %, gelen %)', label, expected, got;
    END IF;
    RAISE NOTICE 'PASS: % = %', label, got;
END $$;

-- Sonuç tablolarını sustur; PASS satırları NOTICE olarak stderr'e düşer, \echo çıktısı etkilenmez.
\o /dev/null
