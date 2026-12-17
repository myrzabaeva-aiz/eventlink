-- EventLink | Step 01: relational schema (PostgreSQL 18)
-- IMPORTANT: Development only. Re-running destroys and recreates ONLY the eventlink schema.
-- Execute while connected to the eventlink_db database.
-- No real participants or real social-media credentials are stored in this script.

BEGIN;
DROP SCHEMA IF EXISTS eventlink CASCADE;
CREATE SCHEMA eventlink;

-- 01 | Users: one person can organize events, attend events and share social links.
-- Store password hashes only. Authentication and password hashing belong to the backend.
CREATE TABLE eventlink.users (
    user_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name       VARCHAR(120) NOT NULL CHECK (length(btrim(full_name)) > 0),
    email           VARCHAR(254) NOT NULL CHECK (position('@' in email) > 1),
    password_hash   TEXT NOT NULL CHECK (length(password_hash) >= 20),
    university      VARCHAR(150),
    bio             TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
-- Uniqueness is case-insensitive: Example@Site.org and example@site.org cannot coexist.
CREATE UNIQUE INDEX uq_users_email_lower ON eventlink.users (lower(email));

-- 02 | Platforms are a separate lookup table (normalization).
CREATE TABLE eventlink.social_platforms (
    platform_id     SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    platform_name   VARCHAR(40) NOT NULL UNIQUE
);

-- 03 | Each user may list multiple platforms; privacy is per social account.
CREATE TABLE eventlink.social_accounts (
    social_account_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES eventlink.users(user_id) ON DELETE CASCADE,
    platform_id     SMALLINT NOT NULL REFERENCES eventlink.social_platforms(platform_id) ON DELETE RESTRICT,
    profile_url     TEXT NOT NULL CHECK (profile_url LIKE 'https://%'),
    visibility      VARCHAR(15) NOT NULL DEFAULT 'public'
                    CHECK (visibility IN ('public', 'connections', 'private')),
    CONSTRAINT uq_social_account_platform UNIQUE (user_id, platform_id)
);

-- 04 | Events are organized by users.
CREATE TABLE eventlink.events (
    event_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    organizer_id    BIGINT NOT NULL REFERENCES eventlink.users(user_id) ON DELETE RESTRICT,
    title           VARCHAR(180) NOT NULL CHECK (length(btrim(title)) > 0),
    description     TEXT,
    venue           VARCHAR(180),
    starts_at       TIMESTAMPTZ NOT NULL,
    ends_at         TIMESTAMPTZ NOT NULL,
    capacity        INTEGER NOT NULL CHECK (capacity > 0),
    ticket_price    NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (ticket_price >= 0),
    event_status    VARCHAR(15) NOT NULL DEFAULT 'draft'
                    CHECK (event_status IN ('draft', 'published', 'cancelled', 'completed')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_event_dates CHECK (ends_at > starts_at)
);

-- 05 | Agenda/session details belong to an event.
CREATE TABLE eventlink.event_sessions (
    session_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id        BIGINT NOT NULL REFERENCES eventlink.events(event_id) ON DELETE CASCADE,
    session_title   VARCHAR(180) NOT NULL CHECK (length(btrim(session_title)) > 0),
    room            VARCHAR(100),
    starts_at       TIMESTAMPTZ NOT NULL,
    ends_at         TIMESTAMPTZ NOT NULL,
    CONSTRAINT chk_session_dates CHECK (ends_at > starts_at)
);

-- 06 | Junction table: users <-> events (M:N).
-- A cancelled registration is updated/re-activated, not inserted as a second row.
CREATE TABLE eventlink.event_registrations (
    registration_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES eventlink.users(user_id) ON DELETE CASCADE,
    event_id        BIGINT NOT NULL REFERENCES eventlink.events(event_id) ON DELETE CASCADE,
    status          VARCHAR(15) NOT NULL DEFAULT 'confirmed'
                    CHECK (status IN ('confirmed', 'cancelled')),
    registered_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_user_event_registration UNIQUE (user_id, event_id)
);

-- 07 | One booking per registration, hence also one per user + event.
-- Ticket capacity is a cross-row rule: enforce later with an event row lock
-- and transaction in the booking service (not with a CHECK constraint).
CREATE TABLE eventlink.tickets (
    ticket_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    registration_id BIGINT NOT NULL UNIQUE REFERENCES eventlink.event_registrations(registration_id)
                    ON DELETE CASCADE,
    ticket_code     UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    status          VARCHAR(15) NOT NULL DEFAULT 'booked'
                    CHECK (status IN ('booked', 'cancelled')),
    booked_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 08 | Undirected contacts. A unique expression index also rejects reverse pairs.
CREATE TABLE eventlink.contacts (
    contact_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    requester_id    BIGINT NOT NULL REFERENCES eventlink.users(user_id) ON DELETE CASCADE,
    addressee_id    BIGINT NOT NULL REFERENCES eventlink.users(user_id) ON DELETE CASCADE,
    status          VARCHAR(15) NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'accepted', 'declined')),
    requested_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    responded_at    TIMESTAMPTZ,
    CONSTRAINT chk_no_self_contact CHECK (requester_id <> addressee_id)
);
CREATE UNIQUE INDEX uq_contacts_unordered_pair
    ON eventlink.contacts (LEAST(requester_id, addressee_id), GREATEST(requester_id, addressee_id));

-- 09 | Direct messages; the backend will authorize viewing/sending messages.
CREATE TABLE eventlink.messages (
    message_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sender_id       BIGINT NOT NULL REFERENCES eventlink.users(user_id) ON DELETE CASCADE,
    recipient_id    BIGINT NOT NULL REFERENCES eventlink.users(user_id) ON DELETE CASCADE,
    message_body    TEXT NOT NULL CHECK (length(btrim(message_body)) BETWEEN 1 AND 2000),
    sent_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    read_at         TIMESTAMPTZ,
    CONSTRAINT chk_no_self_message CHECK (sender_id <> recipient_id)
);

-- 10 | One check-in per event registration.
CREATE TABLE eventlink.attendance (
    attendance_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    registration_id BIGINT NOT NULL UNIQUE REFERENCES eventlink.event_registrations(registration_id)
                    ON DELETE CASCADE,
    checked_in_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    checked_in_by   BIGINT REFERENCES eventlink.users(user_id) ON DELETE SET NULL
);

-- 11 | One review per event registration; rating must be between 1 and 5.
CREATE TABLE eventlink.event_reviews (
    review_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    registration_id BIGINT NOT NULL UNIQUE REFERENCES eventlink.event_registrations(registration_id)
                    ON DELETE CASCADE,
    rating          SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    review_text     TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- FK-side indexes: helpful for common event participant lists and conversations.
CREATE INDEX idx_events_organizer ON eventlink.events(organizer_id);
CREATE INDEX idx_sessions_event_time ON eventlink.event_sessions(event_id, starts_at);
CREATE INDEX idx_registrations_event_status ON eventlink.event_registrations(event_id, status);
CREATE INDEX idx_social_accounts_user ON eventlink.social_accounts(user_id);
CREATE INDEX idx_messages_inbox ON eventlink.messages(recipient_id, sent_at DESC);
CREATE INDEX idx_messages_sender ON eventlink.messages(sender_id, sent_at DESC);

COMMIT;

-- Verify that the correct schema was created.
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'eventlink' AND table_type = 'BASE TABLE'
ORDER BY table_name;
