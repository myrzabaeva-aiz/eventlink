-- EventLink Step 05. OPTIONAL psql/pgAdmin SQL-injection demonstration.
-- Safe for the actual EventLink database: uses only a TEMP table with fake data,
-- a fixed, SELECT-only teaching payload, and a final ROLLBACK.
-- Execute the whole file as one script; run inside eventlink_db.
BEGIN;
CREATE TEMP TABLE eventlink_security_demo_names (display_name TEXT NOT NULL) ON COMMIT DROP;
INSERT INTO pg_temp.eventlink_security_demo_names(display_name)
VALUES ('Demo One'), ('Demo Two'), ('Demo Three');

DO $$
DECLARE
    -- Constant teaching string; never supplied by the HTTP user.
    v_input TEXT := ''' OR ''1''=''1';
    v_unsafe BIGINT;
    v_safe BIGINT;
BEGIN
    -- DO NOT use this pattern against real tables or in production code.
    EXECUTE 'SELECT COUNT(*) FROM pg_temp.eventlink_security_demo_names WHERE display_name = '''
         || v_input || '''' INTO v_unsafe;

    -- Correct: SQL text and data remain separate.
    EXECUTE 'SELECT COUNT(*) FROM pg_temp.eventlink_security_demo_names WHERE display_name = $1'
         INTO v_safe USING v_input;

    IF v_unsafe <> 3 OR v_safe <> 0 THEN
        RAISE EXCEPTION 'Unexpected demo results: unsafe %, safe %', v_unsafe, v_safe;
    END IF;
    RAISE NOTICE 'PASS: fixed unsafe query returned % synthetic rows', v_unsafe;
    RAISE NOTICE 'PASS: parameterized query returned % synthetic rows', v_safe;
    RAISE NOTICE 'PASS: demonstration uses only a temporary table and will roll back';
END $$;
ROLLBACK;
