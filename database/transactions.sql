-- EventLink | Step 02: atomic registration, ticket booking and cancellation.
-- PostgreSQL 18. The caller controls the transaction boundary (commit/rollback).
-- A Python `with psycopg.connect(...) as conn:` context commits on success,
-- rolls back if an exception propagates. Never interpolate user input into SQL.

CREATE OR REPLACE FUNCTION eventlink.register_for_event(
    p_user_id BIGINT, p_event_id BIGINT
) RETURNS BIGINT
LANGUAGE plpgsql AS $$
DECLARE
    v_event_status VARCHAR(15);
    v_starts_at TIMESTAMPTZ;
    v_registration_id BIGINT;
BEGIN
    SELECT event_status, starts_at INTO v_event_status, v_starts_at
    FROM eventlink.events WHERE event_id = p_event_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Event not found' USING ERRCODE = 'P0001';
    END IF;
    IF v_event_status <> 'published' OR v_starts_at <= NOW() THEN
        RAISE EXCEPTION 'Registration is closed for this event' USING ERRCODE = 'P0001';
    END IF;

    -- ON CONFLICT reuses a cancelled registration instead of creating a second row.
    INSERT INTO eventlink.event_registrations AS r (user_id, event_id, status)
    VALUES (p_user_id, p_event_id, 'confirmed')
    ON CONFLICT (user_id, event_id) DO UPDATE
        SET status = 'confirmed',
            registered_at = CASE WHEN r.status = 'cancelled'
                                 THEN NOW() ELSE r.registered_at END
    RETURNING registration_id INTO v_registration_id;
    RETURN v_registration_id;
END;
$$;

CREATE OR REPLACE FUNCTION eventlink.book_ticket(
    p_user_id BIGINT, p_event_id BIGINT
) RETURNS BIGINT
LANGUAGE plpgsql AS $$
DECLARE
    v_capacity INTEGER;
    v_event_status VARCHAR(15);
    v_starts_at TIMESTAMPTZ;
    v_registration_id BIGINT;
    v_booked BIGINT;
    v_ticket_id BIGINT;
BEGIN
    -- Serialize ALL bookings for the same event; row lock held to transaction end.
    SELECT e.capacity, e.event_status, e.starts_at
      INTO v_capacity, v_event_status, v_starts_at
    FROM eventlink.events AS e
    WHERE e.event_id = p_event_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Event not found' USING ERRCODE = 'P0001';
    END IF;
    IF v_event_status <> 'published' OR v_starts_at <= NOW() THEN
        RAISE EXCEPTION 'Booking is closed for this event' USING ERRCODE = 'P0001';
    END IF;

    SELECT r.registration_id INTO v_registration_id
    FROM eventlink.event_registrations AS r
    WHERE r.user_id = p_user_id AND r.event_id = p_event_id
      AND r.status = 'confirmed'
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'A confirmed event registration is required'
            USING ERRCODE = 'P0001';
    END IF;

    IF EXISTS (SELECT 1 FROM eventlink.tickets
               WHERE registration_id = v_registration_id AND status = 'booked') THEN
        RAISE EXCEPTION 'Ticket already booked for this registration'
            USING ERRCODE = '23505';
    END IF;

    SELECT COUNT(*) INTO v_booked
    FROM eventlink.tickets AS t
    JOIN eventlink.event_registrations AS r ON r.registration_id = t.registration_id
    WHERE r.event_id = p_event_id AND r.status = 'confirmed' AND t.status = 'booked';

    IF v_booked >= v_capacity THEN
        RAISE EXCEPTION 'Event is sold out' USING ERRCODE = 'P0001';
    END IF;

    -- If a cancelled ticket exists, restore it; UNIQUE(registration_id) still holds.
    INSERT INTO eventlink.tickets AS t (registration_id, status)
    VALUES (v_registration_id, 'booked')
    ON CONFLICT (registration_id) DO UPDATE
        SET status = 'booked', booked_at = NOW()
    RETURNING ticket_id INTO v_ticket_id;

    RETURN v_ticket_id;
END;
$$;

CREATE OR REPLACE FUNCTION eventlink.cancel_registration(
    p_user_id BIGINT, p_event_id BIGINT
) RETURNS BIGINT
LANGUAGE plpgsql AS $$
DECLARE
    v_registration_id BIGINT;
BEGIN
    -- Keep lock order consistent with book_ticket(): events -> registrations.
    PERFORM 1 FROM eventlink.events WHERE event_id = p_event_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Event not found' USING ERRCODE = 'P0001';
    END IF;

    UPDATE eventlink.event_registrations
       SET status = 'cancelled'
     WHERE user_id = p_user_id AND event_id = p_event_id AND status = 'confirmed'
    RETURNING registration_id INTO v_registration_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Active registration not found' USING ERRCODE = 'P0001';
    END IF;

    UPDATE eventlink.tickets SET status = 'cancelled'
    WHERE registration_id = v_registration_id AND status = 'booked';
    RETURN v_registration_id;
END;
$$;

-- Production note: the authenticated backend must derive p_user_id from a session,
-- enforce organizer/attendee permissions, and use a restricted DB role.
-- This teaching demo assumes all writes use the functions, not direct table access.
