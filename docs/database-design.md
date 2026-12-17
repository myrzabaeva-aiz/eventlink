# EventLink — relational database design notes

## 1. Requirements analysis

| Final-project feature | Storage model | Implementation status |
|---|---|---|
| Create user profiles | `users` | Schema and Flask auth API implemented (Step 03) |
| List social links | `social_platforms`, `social_accounts` | Schema and privacy checks in API; frontend pending |
| Organize events | `events` | Schema and event API implemented; frontend pending |
| Manage schedules | `event_sessions` | Schema and API session creation implemented; frontend pending |
| Register to events | `event_registrations` | Unique constraint and registration API implemented |
| Book tickets | `tickets` | Unique constraint and transaction capacity check implemented |
| Browse participants | Join `events` → `event_registrations` → `users` | Query catalog and API reports implemented |
| Add contacts | `contacts` | Unique index and request/accept API implemented; frontend pending |
| Exchange messages | `messages` | Database/API implemented with contact authorization; frontend pending |
| Record attendance | `attendance` | Unique check-in and organizer API implemented |
| Leave event reviews | `event_reviews` | Rating constraint and review API implemented |
| Event statistics | SQL JOIN / GROUP BY / COUNT | Queries and API reports implemented |
| Backup / restore | `pg_dump` / `pg_restore` | Pending (Step 06) |

## 2. Conceptual ER relationships

- **One-to-many:** One organizer (`users`) creates many `events`. One event has many `event_sessions`. One user has many `social_accounts`.
- **Many-to-many:** Users attend many events and events have many users. `event_registrations` resolves this M:N relationship.
- **Many-to-many (recursive):** Users connect with other users through `contacts`; both endpoints reference `users`.
- **One-to-zero-or-one:** A `registration` can have one `ticket`, one `attendance` record, and one `event_review`. They are optional during the event lifecycle.
- **Multiple references to the same entity:** `messages.sender_id` and `messages.recipient_id` reference `users`.

## 3. Normalization rationale

- **First Normal Form (1NF):** User social accounts are rows in `social_accounts`, not a multi-valued cell such as `instagram,telegram,linkedin`. A participant's event list is similarly stored as separate `event_registrations` rows.
- **Second Normal Form (2NF):** Registration is determined by `(user_id, event_id)`; details such as `status` and `registered_at` belong to that association, while user names and event titles remain in their respective tables. Although `registration_id` is a surrogate PK, the combined natural key is preserved with a UNIQUE constraint.
- **Third Normal Form (3NF):** Platform names are stored in `social_platforms`, not repeated per account. Tickets refer to `registration_id` rather than duplicating both `user_id` and `event_id`; reviews and attendance also refer to registrations.

## 4. Constraint decisions

| Rule | PostgreSQL implementation |
|---|---|
| Duplicate registration forbidden | `UNIQUE (user_id, event_id)` |
| Duplicate ticket booking forbidden | `UNIQUE (registration_id)` on `tickets` plus registration uniqueness |
| Email case-insensitive uniqueness | Unique expression index over `lower(email)` |
| Both directions of same contact forbidden | Unique expression index over `LEAST()` / `GREATEST()` |
| Users cannot connect/message themselves | `CHECK (requester_id <> addressee_id)` and corresponding message check |
| Event and session dates are chronological | `CHECK (ends_at > starts_at)` |
| Positive capacity and nonnegative price | `CHECK (capacity > 0)` / `CHECK (ticket_price >= 0)` |
| Ratings are 1–5 | `CHECK (rating BETWEEN 1 AND 5)` |
| All references point to existing rows | Foreign keys |

### Rules that require **business logic or additional database procedures**

The **schema alone** cannot enforce a cross-row capacity rule. Step 02 now implements `eventlink.book_ticket()`, which locks the event row with `FOR UPDATE`, verifies confirmed registration and counts booked tickets before issuing a ticket. Step 03 calls this function from authenticated Flask endpoints. The backend additionally restricts access to messages and private links. Future Step 05 will add stronger concurrency/security tests and database role permissions.

### Security notes

- Keep only password hashes in `password_hash`, never plaintext passwords.
- Do not commit real access credentials, personal data or social account tokens to GitHub.
- In later API endpoints, enforce authentication, authorization and consent-based profile visibility.
- `DROP SCHEMA ... CASCADE` in `schema.sql` is **for development only**.

## 5. How to explain the database during defense (English)

> EventLink is built on a normalized PostgreSQL database with eleven related tables. Users can register for multiple events, and each event can have multiple participants. We model this many-to-many relationship through the event_registrations junction table. A unique constraint prevents duplicate registration, and a ticket references one registration, preventing duplicate tickets. Separate tables manage event sessions, social media links, messages, contacts, attendance and reviews. An atomic ticket-booking function currently locks the event row and checks capacity before booking; the authenticated Flask API calls that function.
