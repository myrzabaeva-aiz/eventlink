-- EventLink | Step 02: real SQL transaction and capacity checks.
-- Everything tested below is rolled back. Seed data survives unchanged.
\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE
 v_bektur BIGINT;
 v_sezim BIGINT;
 v_amina BIGINT;
 v_event BIGINT;
 v_original_registration BIGINT;
 v_repeated_registration BIGINT;
 v_new_registration BIGINT;
 v_ticket BIGINT;
 v_rejected BOOLEAN;
BEGIN
 SELECT user_id INTO STRICT v_bektur FROM eventlink.users WHERE email='bektur@eventlink.test';
 SELECT user_id INTO STRICT v_sezim FROM eventlink.users WHERE email='sezim@eventlink.test';
 SELECT user_id INTO STRICT v_amina FROM eventlink.users WHERE email='amina@eventlink.test';
 SELECT event_id INTO STRICT v_event FROM eventlink.events WHERE title='Youth Tech Networking Night';

 IF (SELECT capacity FROM eventlink.events WHERE event_id=v_event) <> 2 THEN
    RAISE EXCEPTION 'FAIL: expected sample event capacity 2';
 END IF;
 SELECT registration_id INTO STRICT v_original_registration
 FROM eventlink.event_registrations WHERE user_id=v_bektur AND event_id=v_event;
 RAISE NOTICE 'PASS: sample users, event and registration exist';

 v_repeated_registration := eventlink.register_for_event(v_bektur,v_event);
 IF v_repeated_registration <> v_original_registration OR
    (SELECT COUNT(*) FROM eventlink.event_registrations WHERE user_id=v_bektur AND event_id=v_event) <> 1 THEN
    RAISE EXCEPTION 'FAIL: duplicate registration created';
 END IF;
 RAISE NOTICE 'PASS: repeated registration reuses the original row';

 v_rejected := FALSE;
 BEGIN
   PERFORM eventlink.book_ticket(v_bektur,v_event);
 EXCEPTION WHEN unique_violation THEN
   IF SQLERRM = 'Ticket already booked for this registration' THEN
     v_rejected := TRUE;
   ELSE RAISE; END IF;
 END;
 IF NOT v_rejected THEN RAISE EXCEPTION 'FAIL: duplicate booking was allowed'; END IF;
 RAISE NOTICE 'PASS: duplicate ticket booking rejected';

 -- Second attendee books the last available seat.
 v_ticket := eventlink.book_ticket(v_sezim,v_event);
 IF v_ticket IS NULL OR
    (SELECT COUNT(*) FROM eventlink.tickets t
     JOIN eventlink.event_registrations r USING (registration_id)
     WHERE r.event_id=v_event AND r.status='confirmed' AND t.status='booked') <> 2 THEN
    RAISE EXCEPTION 'FAIL: second seat was not booked correctly';
 END IF;
 RAISE NOTICE 'PASS: last available ticket was booked';

 v_new_registration := eventlink.register_for_event(v_amina,v_event);
 IF v_new_registration IS NULL THEN RAISE EXCEPTION 'FAIL: registration failed'; END IF;
 v_rejected := FALSE;
 BEGIN
   PERFORM eventlink.book_ticket(v_amina,v_event);
 EXCEPTION WHEN raise_exception THEN
   IF SQLERRM = 'Event is sold out' THEN v_rejected := TRUE;
   ELSE RAISE; END IF;
 END;
 IF NOT v_rejected THEN RAISE EXCEPTION 'FAIL: overbooking was allowed'; END IF;
 RAISE NOTICE 'PASS: sold-out event rejects additional booking';

 PERFORM eventlink.cancel_registration(v_sezim,v_event);
 IF (SELECT status FROM eventlink.tickets WHERE ticket_id=v_ticket) <> 'cancelled' THEN
   RAISE EXCEPTION 'FAIL: ticket was not cancelled';
 END IF;
 RAISE NOTICE 'PASS: cancellation releases a booked ticket';

 v_ticket := eventlink.book_ticket(v_amina,v_event);
 IF v_ticket IS NULL THEN RAISE EXCEPTION 'FAIL: rebooking free capacity failed'; END IF;
 RAISE NOTICE 'PASS: freed capacity can be booked by another user';

 -- A cancelled registration cannot book until reactivated.
 v_rejected := FALSE;
 BEGIN
   PERFORM eventlink.book_ticket(v_sezim,v_event);
 EXCEPTION WHEN raise_exception THEN
   IF SQLERRM = 'A confirmed event registration is required' THEN v_rejected := TRUE;
   ELSE RAISE; END IF;
 END;
 IF NOT v_rejected THEN RAISE EXCEPTION 'FAIL: cancelled registration booked a ticket'; END IF;
 RAISE NOTICE 'PASS: cancelled registration cannot book directly';

 IF (SELECT COUNT(*) FROM eventlink.tickets t
     JOIN eventlink.event_registrations r USING (registration_id)
     WHERE r.event_id=v_event AND r.status='confirmed' AND t.status='booked') <> 2 THEN
   RAISE EXCEPTION 'FAIL: booked count exceeded capacity';
 END IF;
 RAISE NOTICE 'PASS: booked ticket count remains within event capacity';
END $$;

SAVEPOINT before_temporary_message;
INSERT INTO eventlink.messages(sender_id,recipient_id,message_body)
SELECT a.user_id, b.user_id, 'TEMPORARY_SAVEPOINT_TEST_2026'
FROM eventlink.users a CROSS JOIN eventlink.users b
WHERE a.email='amina@eventlink.test' AND b.email='bektur@eventlink.test';
ROLLBACK TO SAVEPOINT before_temporary_message;
DO $$
BEGIN
 IF EXISTS (SELECT 1 FROM eventlink.messages WHERE message_body='TEMPORARY_SAVEPOINT_TEST_2026') THEN
   RAISE EXCEPTION 'FAIL: savepoint rollback did not undo message';
 END IF;
 RAISE NOTICE 'PASS: ROLLBACK TO SAVEPOINT undoes temporary message';
END $$;

ROLLBACK;

-- Verify test transactions did not change seeded bookings.
SELECT e.title, e.capacity,
       COUNT(t.ticket_id) FILTER (WHERE t.status='booked' AND r.status='confirmed') AS booked
FROM eventlink.events e
LEFT JOIN eventlink.event_registrations r ON r.event_id=e.event_id
LEFT JOIN eventlink.tickets t ON t.registration_id=r.registration_id
WHERE e.title='Youth Tech Networking Night'
GROUP BY e.event_id,e.title,e.capacity;
