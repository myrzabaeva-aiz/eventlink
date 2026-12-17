# Step 03 — Flask Backend & Authentication

**Status:** Code prepared. PostgreSQL/HTTP checks must be run locally on your Mac; the repository contains **no fabricated PASS logs**.

## Architecture

```
Browser (Step 04, next milestone)
         |
         | JSON, same-origin cookie + CSRF header
         v
Flask API (backend/app.py)
         |
         | psycopg 3 parameterized queries
         v
PostgreSQL: eventlink_db / eventlink schema
         |
         +-- eventlink.register_for_event(user_id, event_id)
         +-- eventlink.book_ticket(user_id, event_id)
         +-- eventlink.cancel_registration(user_id, event_id)
```

The app does not contain a separate in-memory database. Writes and reads use PostgreSQL. The app passes `user_id` from the authenticated session, **never from a user-supplied JSON field**.

## First run (Mac Terminal)

In the root of the `eventlink` project:

```bash
# Only if Step 01 has NEVER been run. This deletes eventlink schema data!
bash scripts/run_step01.sh

# Install SQL functions and sample data. Safe to rerun.
bash scripts/run_step02.sh

# Create virtual environment, install packages, generate local .env on first run, start Flask:
bash scripts/run_step03.sh
```

The application runs at `http://127.0.0.1:5000`. **Keep this terminal open.** In a second Terminal window:

```bash
# No third-party dependencies needed to run this checker:
python3 scripts/test_step03.py
cat output/logs/step03-backend-tests.txt
```

The test creates three new *fictional* accounts and one event in `eventlink_db`. Their IDs are randomized; existing data is not reset. The script prints PASS lines **only after it gets the expected live response**. It tests constraints, organizer permissions, accepted contacts, messages, attendance, reviews, reporting and a harmless injection string supplied as search text.

If the server cannot connect, try first:

```bash
psql -d eventlink_db -c 'SELECT COUNT(*) FROM eventlink.users;'
```

With a different PostgreSQL role or password, edit `.env` locally. `.env` is gitignored. **Never commit it.**

## Routes implemented

| Method | Endpoint | Behavior | Authentication |
|---|---|---|---|
| GET | `/api/health` | Live PostgreSQL schema count | Public |
| GET | `/api/csrf` | Token for write requests | Public |
| POST | `/api/auth/register` | Create user with scrypt password hash | CSRF |
| POST | `/api/auth/login` | Sign in, server-signed cookie session | CSRF |
| POST | `/api/auth/logout` | Sign out | Login + CSRF |
| GET | `/api/auth/me` | Current user's own profile | Login |
| PATCH | `/api/profile` | Edit own name, university and bio | Login + CSRF |
| GET | `/api/users/<id>` | Other profile; enforce social link visibility | Login |
| GET | `/api/social-platforms` | Lookup platforms from DB | Public |
| PUT | `/api/profile/social-accounts` | Add or update own account link | Login + CSRF |
| GET | `/api/events` | Search published/completed events + own drafts | Public |
| GET | `/api/events/<id>` | Event and its schedule | Public/owner |
| POST | `/api/events` | Create event as logged-in organizer | Login + CSRF |
| PATCH | `/api/events/<id>` | Edit fields or status; organizer only | Login + CSRF |
| POST | `/api/events/<id>/sessions` | Add session within event dates | Organizer + CSRF |
| POST | `/api/events/<id>/registrations` | Database-backed idempotent registration | Login + CSRF |
| POST | `/api/events/<id>/tickets` | Book seat using locked PostgreSQL function | Login + CSRF |
| DELETE | `/api/events/<id>/registrations/me` | Cancel registration and booked ticket | Login + CSRF |
| GET | `/api/events/<id>/participants` | Directory for organizer or confirmed participant | Login |
| POST/GET | `/api/contacts` | Send request / list own contacts | Login (+ CSRF for POST) |
| POST | `/api/contacts/<id>/accept` | Accept received request | Addressee + CSRF |
| POST | `/api/contacts/<id>/decline` | Decline received request | Addressee + CSRF |
| POST | `/api/messages` | Message only an accepted contact | Login + CSRF |
| GET | `/api/messages/<other_id>` | Only your own conversation | Login |
| POST | `/api/events/<id>/attendance` | Check-in by organizer | Organizer + CSRF |
| GET/POST | `/api/events/<id>/reviews` | Read reviews / review completed event | Login for POST + CSRF |
| GET | `/api/reports/events` | JOIN, GROUP BY and aggregates for own events | Login |

For demo testing, an organizer may mark an event as `completed` through PATCH; only then can registered participants write reviews. In production, status transitions and time validation should be stricter.

## Example HTTP request flow

1. `GET /api/csrf` saves a cookie and returns a token.
2. `POST /api/auth/register` uses the cookie and sends header `X-CSRF-Token` with that token.
3. On registration or login the server **rotates** its CSRF token. Use the new one from the JSON response.
4. Requests after that use the signed session cookie; the server reads your user ID from the session.

The `scripts/test_step03.py` file implements the complete flow, including separate cookie jars for three people.

## Database skills demonstrated

- Normalized relational schema: Step 01 ERD + 11 tables + PK/FK/UNIQUE/CHECK/indexes.
- Live CRUD: register, profile, social links, create/edit events, session insertion, check-in, messages and reviews.
- **M:N:** user-to-event through `event_registrations`; user-to-user through `contacts`.
- JOIN + GROUP BY + aggregates: participant directory and organizer reports.
- Database transactions: psycopg connection context commits or rolls back as one unit; `book_ticket()` locks the event row and checks capacity.
- Prevention: idempotent registrations, one ticket per registration, overbooking rejection, organizer permissions, message privacy.
- Password security: scrypt (Werkzeug); server-signed cookies; CSRF header for state-changing API requests; placeholders `%s` instead of unsafe string interpolation for user values.
- No public disclosure of password hashes or other people's private social accounts.

**Remaining:** Step 04 frontend; Step 05 deeper security/concurrency and automation tests; Step 06 verified backup/restore; Step 07 screenshot evidence, demo video, presentation and GitHub submission. This milestone does not claim that all previous labs were repeated.

## Screenshots to save (after the live API run)

- `output/screenshots/05-backend/api-test-results.png`: Terminal showing `python3 scripts/test_step03.py` and PASS results.
- `output/screenshots/05-backend/api-data-in-pgadmin.png`: pgAdmin Query Tool running:

```sql
SELECT e.event_id, e.title, e.capacity,
       COUNT(DISTINCT r.registration_id) AS registrations,
       COUNT(DISTINCT t.ticket_id) FILTER (WHERE t.status='booked') AS tickets
FROM eventlink.events e
LEFT JOIN eventlink.event_registrations r ON r.event_id=e.event_id
LEFT JOIN eventlink.tickets t ON t.registration_id=r.registration_id
WHERE e.title LIKE 'EventLink API Verification %'
GROUP BY e.event_id, e.title, e.capacity
ORDER BY e.event_id DESC LIMIT 5;
```

This screenshot proves API-created records exist in PostgreSQL.

## Common failure modes

- `ModuleNotFoundError: flask`: run `bash scripts/run_step03.sh` (installs dependencies in `.venv`).
- `FLASK_SECRET_KEY`: if you created `.env` manually, paste a secure random value; the launcher generates one automatically on first use.
- `connection refused` / `authentication failed`: check Homebrew PostgreSQL and the local `.env` values; try the `psql` command above.
- `relation eventlink.users does not exist`: Step 01 hasn't been executed in `eventlink_db`.
- `function eventlink.book_ticket does not exist`: run Step 02 to install transaction functions.
- HTTP 403 on POST: first GET `/api/csrf` with the same cookie jar, send `X-CSRF-Token`, and refresh the token after login/registration.

**Do not use the built-in Flask development server for public deployment.** This milestone is for local coursework demos, not an internet-facing production service.

For screenshot categories and existing-log migration, see [Evidence & Screenshot Guide](evidence-guide.md).
