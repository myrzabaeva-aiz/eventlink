# Step 04 — EventLink Web Frontend

The EventLink frontend is a responsive, single-page-style interface served **by the same Flask process** as the existing `/api/*` endpoints. No mock event records live in the JavaScript. Users, events, profiles, booking states, connections, messages and reports are retrieved from **PostgreSQL via Flask**.

## Architecture

```text
Browser (frontend/templates/index.html + frontend/static/*)
    -> fetch('/api/...') with session cookie and X-CSRF-Token
    -> Flask backend/app.py
    -> psycopg parameterized SQL and eventlink.* functions
    -> PostgreSQL eventlink_db
```

- `frontend/templates/index.html`: accessible shell, responsive navigation, icons and containers.
- `frontend/static/styles.css`: design tokens, responsive layout, UI components, dialogs, auth and chat.
- `frontend/static/app.js`: client navigation, API calls, forms, error handling and state refresh.
- `backend/app.py`: **existing backend** with one page route and a read-only `/api/my/registrations` route added. All 11 tables and booking functions are unchanged.
- `scripts/run_step04.sh`: starts the existing Python environment and Flask on `127.0.0.1:5000`; no database setup.
- `scripts/test_step04.py`: non-destructive 7-check smoke test (real HTTP requests).

## Starting from the previous working Step 03 project

1. **Stop the old Flask server:** in its Terminal, press **Control+C**. Do not run Step 01 again: it drops the `eventlink` schema.
2. Unzip the Step 04 update into the parent folder containing `eventlink`, keeping the `eventlink/` prefix in the archive (e.g. `unzip -o ... -d ~/Downloads`). Existing `.env`, PostgreSQL data, SQL files, screenshots and logs are not in the update.
3. From the project root run `bash scripts/run_step04.sh` and leave that terminal running.
4. Open **http://127.0.0.1:5000/** (not `/api/health`). The login screen is normal if there is no active session. **Create a fresh account** through the interface; do not assume fictional seeded accounts have known passwords.
5. In a second terminal run `python3 scripts/test_step04.py`. A healthy read-only run reports `7/7 checks passed` and records `output/logs/step04-ui-tests.txt`.

## Real browser workflow to verify

| Feature | Click path | Database effect |
|---|---|---|
| Register and sign in | Create account or Sign in | `users` insert / session cookie |
| Complete a profile | My profile | `users` update |
| Add a social profile with privacy | My profile > Social profiles | `social_accounts` upsert |
| Create an event | Create event | `events` insert |
| Add agenda sessions | Event details > Add session (organizer) | `event_sessions` insert |
| Register | Event details > Register | Calls `register_for_event()` in PostgreSQL |
| Book a ticket | Event details > Book ticket | Calls `book_ticket()` and checks capacity |
| My tickets | My events & tickets | Reads `event_registrations` joined with `tickets` |
| Participant directory | Event details > Participants | Real registered members, access checked |
| Connect to another member | Directory > Connect; second account > Connections > Accept | `contacts` insert/update |
| Send messages | Messages | `messages` insert; allowed only for accepted contacts |
| Mark attendance | Event details > Participants > Check in (organizer) | `attendance` insert |
| Complete an event | Event details > Manage status | `events` update |
| Post an event review | Completed event > Reviews | `event_reviews` insert/update |
| Organizer reports | Organizer reports | JOIN/GROUP BY/COUNT/AVG computed in PostgreSQL |

**Test as two different browser sessions** for contacts: create one account in a regular browser tab and another in an incognito/private window, or log out and switch users. Otherwise you cannot send and accept the same request as two different people.

**No payment gateway** is included. `ticket_price` is informational; a booked ticket is a database reservation, not a charge to a bank card. This is intentional for the course database demonstration.

## Screenshots for GitHub (take from the real app)

Store original screenshots in `output/screenshots/06-interface/`:

- `login.png` — account login or sign-up page.
- `events.png` — event directory with real PostgreSQL events.
- `create-event.png` — actual create event form.
- `tickets.png` — My events & tickets after making a real booking.
- `networking.png` — Connections or event participant directory.
- `messaging.png` — authorized conversation between accepted contacts.
- `profile.png` — profile with social accounts and visibility preferences.
- `reports.png` — organizer statistics retrieved from SQL aggregates.

Only screenshots taken from the running local app should be used as course evidence. Decorative images or prototype previews are **not** evidence of tested workflows.

## Security and privacy notes

- All user-supplied text inserted in HTML is escaped; user-provided social URLs are validated to use HTTPS in the backend and rendered with `rel="noopener noreferrer"`.
- The browser sends the session cookie automatically and sends the CSRF token returned by `/api/csrf` on write requests.
- The app does **not** embed a database password or SQL credentials in JavaScript. `.env` stays local.
- Authorization is checked by the Flask backend. The UI hiding a button does not confer security.
- SQL injection demonstration and broader security/authorization audit are reserved for Step 05.
- Automatic backups, `pg_dump`/`pg_restore` are reserved for Step 06; no backups are made by Step 04.

## Defense explanation

> EventLink is a responsive web frontend built with HTML, CSS and JavaScript. It talks to Flask through a same-origin JSON API with session-based authentication and CSRF protection. Flask runs parameterized SQL against PostgreSQL. When a user registers or books a ticket, PostgreSQL validates relational constraints and invokes our transactional functions. Event pages, participant lists, tickets, contacts, messages, and organizer reports use live database queries, not static frontend data.
