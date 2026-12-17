-- EventLink | Step 02: original fictional sample data
-- Safe to rerun: inserts are skipped if the sample records already exist.
-- This file does not DROP schemas or overwrite existing users.
-- Demo credentials below are FOR LOCAL CLASS DEMO ONLY. Never deploy these accounts publicly.
BEGIN;

-- The password values are actual Werkzeug-compatible PBKDF2 hashes, NOT plaintext passwords.
-- For later backend use, hashes use pbkdf2:sha256:600000 and can be checked by Werkzeug.
INSERT INTO eventlink.users (full_name, email, password_hash, university, bio) VALUES
    ('Amina Kasymova', 'amina@eventlink.test', 'pbkdf2:sha256:600000$eventlinkDemoSalt1A$0f1aba444dd9918a4f25947244c168ebfcb14c125ece4e69dd0982cda68797ef', 'American University of Central Asia', 'AI, youth leadership and community projects'),
    ('Bektur Asanov', 'bektur@eventlink.test', 'pbkdf2:sha256:600000$eventlinkDemoSalt2A$0ae6026f94c50f098e5d2e8249953083bc673ef145ec2e5a3e66add5ab4e36da', 'AUCA', 'Software development and technology events'),
    ('Sezim Turgunova', 'sezim@eventlink.test', 'pbkdf2:sha256:600000$eventlinkDemoSalt3A$0f61589a236dddd14413af5250efc65b7059cbbd1e5fb65f9a2e12d122414b18', 'Kyrgyz National University', 'Design and media storytelling'),
    ('Timur Erkinov', 'timur@eventlink.test', 'pbkdf2:sha256:600000$eventlinkDemoSalt4A$8567a0438e70fe8d2f9f8adbd2b949a4a28ade23977a67c8eed380766c4b2b75', 'AUCA', 'Research and startup development'),
    ('Dana Omorova', 'dana@eventlink.test', 'pbkdf2:sha256:600000$eventlinkDemoSalt5A$dbe9ea58f9aa5d0bcab8806f0011be30e50ae5a01e300c0009a2b364c8059efc', 'Osh State University', 'Education and mentorship')
ON CONFLICT DO NOTHING;


INSERT INTO eventlink.social_platforms(platform_name)
VALUES ('LinkedIn'), ('Instagram'), ('Telegram'), ('GitHub')
ON CONFLICT (platform_name) DO NOTHING;

-- User account links belong to fictional sample profiles only.
INSERT INTO eventlink.social_accounts(user_id, platform_id, profile_url, visibility)
SELECT u.user_id, p.platform_id, x.url, x.visibility
FROM (VALUES
 ('amina@eventlink.test', 'LinkedIn', 'https://example.org/profiles/amina-linkedin', 'public'),
 ('amina@eventlink.test', 'Telegram', 'https://example.org/profiles/amina-telegram', 'connections'),
 ('bektur@eventlink.test', 'GitHub', 'https://example.org/profiles/bektur-github', 'public'),
 ('sezim@eventlink.test', 'Instagram', 'https://example.org/profiles/sezim-instagram', 'public'),
 ('timur@eventlink.test', 'LinkedIn', 'https://example.org/profiles/timur-linkedin', 'public'),
 ('dana@eventlink.test', 'Telegram', 'https://example.org/profiles/dana-telegram', 'private')
) AS x(email, platform, url, visibility)
JOIN eventlink.users u ON u.email = x.email
JOIN eventlink.social_platforms p ON p.platform_name = x.platform
ON CONFLICT (user_id, platform_id) DO NOTHING;

-- Future events use relative dates: the very first seed run places them in the future.
-- Subsequent runs leave event dates unchanged rather than silently modifying user data.
INSERT INTO eventlink.events
    (organizer_id, title, description, venue, starts_at, ends_at, capacity, ticket_price, event_status)
SELECT u.user_id, 'Youth Tech Networking Night',
       'Connect with developers, designers and youth leaders.',
       'AUCA Innovation Hall', NOW() + INTERVAL '45 days', NOW() + INTERVAL '45 days 3 hours',
       2, 0.00, 'published'
FROM eventlink.users u
WHERE u.email = 'amina@eventlink.test'
  AND NOT EXISTS (SELECT 1 FROM eventlink.events e
                  WHERE e.organizer_id = u.user_id AND e.title = 'Youth Tech Networking Night');

INSERT INTO eventlink.events
    (organizer_id, title, description, venue, starts_at, ends_at, capacity, ticket_price, event_status)
SELECT u.user_id, 'Central Asia Research Meetup',
       'Present research posters and find collaborators.',
       'Bishkek Learning Hub', NOW() + INTERVAL '75 days', NOW() + INTERVAL '75 days 6 hours',
       4, 250.00, 'published'
FROM eventlink.users u
WHERE u.email = 'timur@eventlink.test'
  AND NOT EXISTS (SELECT 1 FROM eventlink.events e
                  WHERE e.organizer_id = u.user_id AND e.title = 'Central Asia Research Meetup');

INSERT INTO eventlink.events
    (organizer_id, title, description, venue, starts_at, ends_at, capacity, ticket_price, event_status)
SELECT u.user_id, 'Community Skills Workshop',
       'Completed workshop for training and networking.',
       'Media Lab', NOW() - INTERVAL '30 days', NOW() - INTERVAL '30 days' + INTERVAL '4 hours',
       15, 0.00, 'completed'
FROM eventlink.users u
WHERE u.email = 'amina@eventlink.test'
  AND NOT EXISTS (SELECT 1 FROM eventlink.events e
                  WHERE e.organizer_id = u.user_id AND e.title = 'Community Skills Workshop');

INSERT INTO eventlink.event_sessions(event_id, session_title, room, starts_at, ends_at)
SELECT e.event_id, x.session_title, x.room,
       e.starts_at + x.start_offset, e.starts_at + x.end_offset
FROM (VALUES
 ('Youth Tech Networking Night','Welcome and introductions','Main room',INTERVAL '15 minutes',INTERVAL '50 minutes'),
 ('Youth Tech Networking Night','Networking circles','Main room',INTERVAL '1 hour',INTERVAL '2 hours 30 minutes'),
 ('Central Asia Research Meetup','Opening research talks','Lecture room',INTERVAL '15 minutes',INTERVAL '1 hour 30 minutes'),
 ('Central Asia Research Meetup','Poster discussions','Conference room',INTERVAL '2 hours',INTERVAL '4 hours'),
 ('Community Skills Workshop','Digital storytelling session','Media lab',INTERVAL '20 minutes',INTERVAL '3 hours')
) AS x(event_title, session_title, room, start_offset, end_offset)
JOIN eventlink.events e ON e.title = x.event_title
WHERE NOT EXISTS (
    SELECT 1 FROM eventlink.event_sessions s
    WHERE s.event_id = e.event_id AND s.session_title = x.session_title
);

INSERT INTO eventlink.event_registrations(user_id, event_id, status)
SELECT u.user_id, e.event_id, x.status
FROM (VALUES
 ('bektur@eventlink.test','Youth Tech Networking Night','confirmed'),
 ('sezim@eventlink.test','Youth Tech Networking Night','confirmed'),
 ('amina@eventlink.test','Central Asia Research Meetup','confirmed'),
 ('dana@eventlink.test','Central Asia Research Meetup','confirmed'),
 ('bektur@eventlink.test','Central Asia Research Meetup','cancelled'),
 ('bektur@eventlink.test','Community Skills Workshop','confirmed'),
 ('sezim@eventlink.test','Community Skills Workshop','confirmed'),
 ('dana@eventlink.test','Community Skills Workshop','confirmed')
) AS x(email, event_title, status)
JOIN eventlink.users u ON u.email = x.email
JOIN eventlink.events e ON e.title = x.event_title
ON CONFLICT (user_id, event_id) DO NOTHING;

-- Initial bookings: first event has just one of its two seats booked.
INSERT INTO eventlink.tickets(registration_id, status)
SELECT r.registration_id, 'booked'
FROM eventlink.event_registrations r
JOIN eventlink.users u ON u.user_id = r.user_id
JOIN eventlink.events e ON e.event_id = r.event_id
WHERE (u.email, e.title) IN (
 ('bektur@eventlink.test','Youth Tech Networking Night'),
 ('amina@eventlink.test','Central Asia Research Meetup'),
 ('bektur@eventlink.test','Community Skills Workshop'),
 ('sezim@eventlink.test','Community Skills Workshop'))
ON CONFLICT (registration_id) DO NOTHING;

INSERT INTO eventlink.attendance(registration_id, checked_in_by)
SELECT r.registration_id, e.organizer_id
FROM eventlink.event_registrations r
JOIN eventlink.users u ON u.user_id = r.user_id
JOIN eventlink.events e ON e.event_id = r.event_id
WHERE e.title = 'Community Skills Workshop'
  AND u.email IN ('bektur@eventlink.test','sezim@eventlink.test')
ON CONFLICT (registration_id) DO NOTHING;

INSERT INTO eventlink.event_reviews(registration_id, rating, review_text)
SELECT r.registration_id, x.rating, x.review_text
FROM (VALUES
 ('bektur@eventlink.test','Community Skills Workshop',5,'Useful exercises and friendly trainers.'),
 ('sezim@eventlink.test','Community Skills Workshop',4,'Great practical activities.')
) AS x(email, event_title, rating, review_text)
JOIN eventlink.users u ON u.email = x.email
JOIN eventlink.events e ON e.title = x.event_title
JOIN eventlink.event_registrations r ON r.user_id = u.user_id AND r.event_id=e.event_id
ON CONFLICT (registration_id) DO NOTHING;

INSERT INTO eventlink.contacts(requester_id, addressee_id, status, responded_at)
SELECT u1.user_id, u2.user_id, x.status,
       CASE WHEN x.status = 'accepted' THEN NOW() ELSE NULL END
FROM (VALUES
 ('amina@eventlink.test','bektur@eventlink.test','accepted'),
 ('bektur@eventlink.test','sezim@eventlink.test','accepted'),
 ('timur@eventlink.test','amina@eventlink.test','pending')
) AS x(requester_email, addressee_email, status)
JOIN eventlink.users u1 ON u1.email=x.requester_email
JOIN eventlink.users u2 ON u2.email=x.addressee_email
ON CONFLICT DO NOTHING;

INSERT INTO eventlink.messages(sender_id, recipient_id, message_body)
SELECT u1.user_id, u2.user_id, x.message_body
FROM (VALUES
 ('amina@eventlink.test','bektur@eventlink.test','Looking forward to our networking event!'),
 ('bektur@eventlink.test','amina@eventlink.test','I will bring my project notes.'),
 ('bektur@eventlink.test','sezim@eventlink.test','Are you attending the next meetup?')
) AS x(sender_email, recipient_email, message_body)
JOIN eventlink.users u1 ON u1.email=x.sender_email
JOIN eventlink.users u2 ON u2.email=x.recipient_email
WHERE NOT EXISTS (
 SELECT 1 FROM eventlink.messages m
 WHERE m.sender_id=u1.user_id AND m.recipient_id=u2.user_id
   AND m.message_body=x.message_body
);

COMMIT;

-- Quick row-count summary (no modification).
SELECT 'users' AS entity, COUNT(*) AS rows FROM eventlink.users
UNION ALL SELECT 'events', COUNT(*) FROM eventlink.events
UNION ALL SELECT 'registrations', COUNT(*) FROM eventlink.event_registrations
UNION ALL SELECT 'tickets', COUNT(*) FROM eventlink.tickets
UNION ALL SELECT 'messages', COUNT(*) FROM eventlink.messages
ORDER BY entity;
