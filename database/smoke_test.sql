-- EventLink | Step 01: real database constraint checks.
-- Run AFTER schema.sql in eventlink_db. Test records are rolled back; the schema remains.
\set ON_ERROR_STOP on
BEGIN;

DO $$
DECLARE
    v_a BIGINT;
    v_b BIGINT;
    v_event BIGINT;
    v_registration BIGINT;
BEGIN
    INSERT INTO eventlink.users(full_name, email, password_hash)
    VALUES ('Demo Amina', 'amina@demo.test', 'not-a-real-login-hash-example-1')
    RETURNING user_id INTO v_a;

    INSERT INTO eventlink.users(full_name, email, password_hash)
    VALUES ('Demo Bektur', 'bektur@demo.test', 'not-a-real-login-hash-example-2')
    RETURNING user_id INTO v_b;

    INSERT INTO eventlink.events(organizer_id, title, starts_at, ends_at, capacity, event_status)
    VALUES (v_a, 'Student Tech Meetup',
            TIMESTAMPTZ '2027-01-20 14:00:00+06',
            TIMESTAMPTZ '2027-01-20 18:00:00+06', 2, 'published')
    RETURNING event_id INTO v_event;

    INSERT INTO eventlink.event_registrations(user_id, event_id)
    VALUES (v_b, v_event) RETURNING registration_id INTO v_registration;

    BEGIN
        INSERT INTO eventlink.event_registrations(user_id, event_id) VALUES (v_b, v_event);
        RAISE EXCEPTION 'FAIL: duplicate registration was allowed';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'PASS: duplicate event registration rejected';
    END;

    INSERT INTO eventlink.tickets(registration_id) VALUES (v_registration);
    BEGIN
        INSERT INTO eventlink.tickets(registration_id) VALUES (v_registration);
        RAISE EXCEPTION 'FAIL: duplicate ticket was allowed';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'PASS: second ticket for one registration rejected';
    END;

    INSERT INTO eventlink.contacts(requester_id, addressee_id)
    VALUES (v_a, v_b);
    BEGIN
        INSERT INTO eventlink.contacts(requester_id, addressee_id)
        VALUES (v_b, v_a);
        RAISE EXCEPTION 'FAIL: reverse duplicate contact was allowed';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'PASS: reversed duplicate contact rejected';
    END;

    BEGIN
        INSERT INTO eventlink.contacts(requester_id, addressee_id) VALUES (v_a, v_a);
        RAISE EXCEPTION 'FAIL: self-contact was allowed';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: self-contact rejected';
    END;

    BEGIN
        INSERT INTO eventlink.event_reviews(registration_id, rating)
        VALUES (v_registration, 6);
        RAISE EXCEPTION 'FAIL: rating 6 was allowed';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: invalid review rating rejected';
    END;

    BEGIN
        INSERT INTO eventlink.events(organizer_id, title, starts_at, ends_at, capacity)
        VALUES (v_a, 'Invalid Event',
                TIMESTAMPTZ '2027-01-21 18:00:00+06',
                TIMESTAMPTZ '2027-01-21 14:00:00+06', 50);
        RAISE EXCEPTION 'FAIL: invalid event dates were allowed';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: invalid event date range rejected';
    END;

    IF (SELECT COUNT(*) FROM eventlink.event_registrations
        WHERE user_id = v_b AND event_id = v_event) <> 1 THEN
        RAISE EXCEPTION 'FAIL: unexpected registration row count';
    END IF;
    RAISE NOTICE 'PASS: valid event and registration can be created';
END $$;

-- Keep the project's database empty until the app's registration/seed step.
ROLLBACK;

SELECT COUNT(*) AS schema_tables
FROM information_schema.tables
WHERE table_schema = 'eventlink' AND table_type = 'BASE TABLE';
