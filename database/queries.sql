-- EventLink | Step 02: practical SQL queries for AUCA Database Systems.
-- Run against eventlink_db after database/seed.sql.
\pset pager off
\echo 'Q01 | Data overview — COUNT(*)'
SELECT 'users' AS entity, COUNT(*) AS rows FROM eventlink.users
UNION ALL SELECT 'events', COUNT(*) FROM eventlink.events
UNION ALL SELECT 'sessions', COUNT(*) FROM eventlink.event_sessions
UNION ALL SELECT 'registrations', COUNT(*) FROM eventlink.event_registrations
UNION ALL SELECT 'tickets', COUNT(*) FROM eventlink.tickets
UNION ALL SELECT 'contacts', COUNT(*) FROM eventlink.contacts
UNION ALL SELECT 'messages', COUNT(*) FROM eventlink.messages
ORDER BY entity;

\echo 'Q02 | Inner join: upcoming event details and organizers'
SELECT e.event_id, e.title, u.full_name AS organizer, e.starts_at, e.capacity
FROM eventlink.events e
JOIN eventlink.users u ON u.user_id = e.organizer_id
WHERE e.event_status = 'published' AND e.starts_at > NOW()
ORDER BY e.starts_at;

\echo 'Q03 | LEFT JOIN + GROUP BY: include events with no registrations'
SELECT e.title, e.capacity,
       COUNT(r.registration_id) FILTER (WHERE r.status = 'confirmed') AS confirmed_registrations,
       COUNT(t.ticket_id) FILTER (WHERE t.status = 'booked' AND r.status = 'confirmed') AS booked_tickets,
       ROUND(100.0 * COUNT(t.ticket_id)
         FILTER (WHERE t.status = 'booked' AND r.status = 'confirmed') / e.capacity, 2)
         AS booked_percentage
FROM eventlink.events e
LEFT JOIN eventlink.event_registrations r ON r.event_id=e.event_id
LEFT JOIN eventlink.tickets t ON t.registration_id=r.registration_id
GROUP BY e.event_id, e.title, e.capacity
ORDER BY e.title;

\echo 'Q04 | Participant directory + booking status'
SELECT e.title AS event, u.full_name AS participant, r.status AS registration,
       COALESCE(t.status, 'not booked') AS ticket
FROM eventlink.event_registrations r
JOIN eventlink.events e ON e.event_id=r.event_id
JOIN eventlink.users u ON u.user_id=r.user_id
LEFT JOIN eventlink.tickets t ON t.registration_id=r.registration_id
ORDER BY e.title, u.full_name;

\echo 'Q05 | Event schedule from a multi-table JOIN'
SELECT e.title AS event, s.session_title, s.room, s.starts_at, s.ends_at
FROM eventlink.event_sessions s
JOIN eventlink.events e ON e.event_id=s.event_id
ORDER BY e.title, s.starts_at;

\echo 'Q06 | Public social links only (do not expose private links)'
SELECT u.full_name, p.platform_name, a.profile_url
FROM eventlink.social_accounts a
JOIN eventlink.users u ON u.user_id=a.user_id
JOIN eventlink.social_platforms p ON p.platform_id=a.platform_id
WHERE a.visibility='public'
ORDER BY u.full_name, p.platform_name;

\echo 'Q07 | Accepted contacts — self-referencing junction table'
SELECT req.full_name AS requester, rec.full_name AS addressee, c.status
FROM eventlink.contacts c
JOIN eventlink.users req ON req.user_id=c.requester_id
JOIN eventlink.users rec ON rec.user_id=c.addressee_id
WHERE c.status='accepted'
ORDER BY req.full_name;

\echo 'Q08 | Message history with sender and recipient'
SELECT s.full_name AS sender, r.full_name AS recipient,
       m.message_body, m.sent_at
FROM eventlink.messages m
JOIN eventlink.users s ON s.user_id=m.sender_id
JOIN eventlink.users r ON r.user_id=m.recipient_id
ORDER BY m.message_id;

\echo 'Q09 | Reports: attendance rates and event ratings'
SELECT e.title,
       COUNT(r.registration_id) FILTER (WHERE r.status='confirmed') AS registrations,
       COUNT(a.attendance_id) FILTER (WHERE r.status='confirmed') AS checked_in,
       COALESCE(ROUND(100.0 * COUNT(a.attendance_id)
          FILTER (WHERE r.status='confirmed') /
          NULLIF(COUNT(r.registration_id) FILTER (WHERE r.status='confirmed'),0),2), 0)
          AS attendance_percent,
       ROUND(AVG(v.rating), 2) AS avg_rating
FROM eventlink.events e
LEFT JOIN eventlink.event_registrations r ON r.event_id=e.event_id
LEFT JOIN eventlink.attendance a ON a.registration_id=r.registration_id
LEFT JOIN eventlink.event_reviews v ON v.registration_id=r.registration_id
GROUP BY e.event_id, e.title
ORDER BY e.title;

\echo 'Q10 | HAVING: events with at least two confirmed registrations'
SELECT e.title, COUNT(*) AS registrations
FROM eventlink.events e
JOIN eventlink.event_registrations r ON r.event_id=e.event_id
WHERE r.status='confirmed'
GROUP BY e.event_id, e.title
HAVING COUNT(*) >= 2
ORDER BY registrations DESC;

\echo 'Q11 | Subquery EXISTS: users who attended any completed event'
SELECT u.full_name, u.university
FROM eventlink.users u
WHERE EXISTS (
  SELECT 1 FROM eventlink.event_registrations r
  JOIN eventlink.events e ON e.event_id=r.event_id
  JOIN eventlink.attendance a ON a.registration_id=r.registration_id
  WHERE r.user_id=u.user_id AND e.event_status='completed'
)
ORDER BY u.full_name;

\echo 'Q12 | CTE + window functions: event popularity ranks'
WITH summary AS (
 SELECT e.event_id, e.title,
        COUNT(r.registration_id) FILTER (WHERE r.status='confirmed') AS participants
 FROM eventlink.events e
 LEFT JOIN eventlink.event_registrations r ON r.event_id=e.event_id
 GROUP BY e.event_id, e.title
)
SELECT title, participants,
       ROW_NUMBER() OVER (ORDER BY participants DESC, title) AS row_number,
       RANK() OVER (ORDER BY participants DESC) AS event_rank,
       DENSE_RANK() OVER (ORDER BY participants DESC) AS dense_rank
FROM summary ORDER BY row_number;

\echo 'Q13 | Aggregate STRING_AGG: confirmed attendees per event'
SELECT e.title, STRING_AGG(u.full_name, ', ' ORDER BY u.full_name) AS attendees
FROM eventlink.events e
JOIN eventlink.event_registrations r ON r.event_id=e.event_id AND r.status='confirmed'
JOIN eventlink.users u ON u.user_id=r.user_id
GROUP BY e.event_id, e.title
ORDER BY e.title;

\echo 'Q14 | Set operations: people attending both future and completed events'
SELECT u.full_name FROM eventlink.users u
JOIN eventlink.event_registrations r ON r.user_id=u.user_id
JOIN eventlink.events e ON e.event_id=r.event_id
WHERE r.status='confirmed' AND e.event_status='published'
INTERSECT
SELECT u.full_name FROM eventlink.users u
JOIN eventlink.event_registrations r ON r.user_id=u.user_id
JOIN eventlink.events e ON e.event_id=r.event_id
WHERE r.status='confirmed' AND e.event_status='completed'
ORDER BY full_name;

\echo 'Q15 | CASE and scalar subquery: occupancy labels'
SELECT e.title,
       (SELECT COUNT(*) FROM eventlink.tickets t
          JOIN eventlink.event_registrations r ON r.registration_id=t.registration_id
          WHERE r.event_id=e.event_id AND t.status='booked' AND r.status='confirmed') AS tickets,
       CASE WHEN e.event_status='completed' THEN 'Completed'
            WHEN (SELECT COUNT(*) FROM eventlink.tickets t
                  JOIN eventlink.event_registrations r ON r.registration_id=t.registration_id
                  WHERE r.event_id=e.event_id AND t.status='booked' AND r.status='confirmed') >= e.capacity
                 THEN 'Sold out'
            ELSE 'Available' END AS availability
FROM eventlink.events e ORDER BY e.title;

\echo 'Q16 | Metadata inspection and existing indexes'
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema='eventlink' AND table_name IN ('events','tickets')
ORDER BY table_name, ordinal_position;
SELECT tablename, indexname FROM pg_indexes WHERE schemaname='eventlink'
ORDER BY tablename, indexname;

\echo 'Q17 | Explain the booking-count query plan (estimates only)'
EXPLAIN SELECT COUNT(*)
FROM eventlink.tickets t
JOIN eventlink.event_registrations r ON r.registration_id=t.registration_id
WHERE r.event_id=(SELECT MIN(event_id) FROM eventlink.events)
  AND r.status='confirmed' AND t.status='booked';
