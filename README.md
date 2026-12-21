# EventLink — Event Networking & Social Profile Management

**AUCA · Database Systems Final Project**

**Tech stack:** PostgreSQL 18 · Python 3.11+ · Flask · psycopg · HTML · CSS · JavaScript

EventLink is a full-stack event networking application where organizers create events and schedules, participants register and reserve tickets, and attendees connect through profiles, contact requests and messages. PostgreSQL stores the real application data and enforces relational constraints and transactional business rules.

> **Project status (December 2026):** Database, SQL/transactions, Flask API, web frontend, security checks, and backup/restore were implemented and tested locally. The separate GitHub repository and evidence are available. A final recorded demo, presentation/defense, and the required Oracle Academy certificate are still pending.

## At a glance

| Component | Verified local result | Evidence |
|---|---|---|
| Database model | 11 tables, **7/7** constraint smoke checks | [ER diagram](docs/er-diagram.png) · [SQL smoke-test log](output/logs/step01-smoke-test.txt) |
| SQL transactions | **10/10** checks | [Transaction test log](output/logs/step02-transaction-tests.txt) |
| Flask backend API | **26/26** live API checks | [API test log](output/logs/step03-backend-tests.txt) |
| Frontend integration | **7/7** HTTP smoke checks | [UI smoke-test log](output/logs/step04-ui-tests.txt) |
| Security & SQL injection | **21/21** checks, with 3 deployment warnings | [Security test log](output/logs/step05-security-tests.txt) |
| PostgreSQL backup & restore | **24/24** checks | [Restore verification log](output/logs/step06-results.txt) |

*The frontend smoke checks validate page/assets, database connectivity, and access protection; they are not a substitute for manually demonstrating every user journey during the defense. These results are records of local runs, not continuously running CI.*

## Application preview

| Event discovery | Organizer reports |
|---|---|
| ![EventLink event directory](output/screenshots/06-interface/events.png) | ![EventLink organizer reports](output/screenshots/06-interface/reports.png) |
| My events and tickets | Networking |
| ![EventLink tickets](output/screenshots/06-interface/tickets.png) | ![EventLink connections](output/screenshots/06-interface/networking.png) |

More real local UI screenshots: [sign-in](output/screenshots/06-interface/login.png), [create event](output/screenshots/06-interface/create-event.png), [messages](output/screenshots/06-interface/messages.png), [profile](output/screenshots/06-interface/profile.png).

## What users can do

- Create an account, sign in and manage a profile with social accounts and privacy settings.
- Discover events, filter/search, view schedules and see other participants where authorized.
- As an organizer, create events, add agenda sessions, manage participation/check-in and view SQL-powered reports.
- As a participant, register for events and book tickets with capacity and duplicate-booking protection.
- Send and accept contact requests, exchange messages between accepted contacts and leave reviews for completed events.

Ticket reservations are stored in PostgreSQL; **there is no payment gateway**. EventLink is a locally demonstrated course project, not a deployed production service.

## Architecture

~~~text
Browser (HTML/CSS/JavaScript)
          | fetch('/api/...') + session cookie + CSRF token
          v
Flask HTTP API (backend/app.py)
          | parameterized SQL via psycopg
          v
PostgreSQL 18 (eventlink_db, schema: eventlink)
          | constraints, JOINs, stored functions, transactions
          v
Users · Events · Registrations · Tickets · Contacts · Messages · More
~~~

The frontend is served by the same Flask application and uses live API data rather than hardcoded sample records. See [frontend implementation](docs/step04-frontend.md) and [backend API documentation](docs/step03-backend.md).

## Database design

![ER diagram showing the eleven EventLink tables](docs/er-diagram.png)

**11 tables:** `users`, `social_platforms`, `social_accounts`, `events`, `event_sessions`, `event_registrations`, `tickets`, `contacts`, `messages`, `attendance`, and `event_reviews`.

- Normalized relationships through **3NF**, including a many-to-many user/event junction table (`event_registrations`).
- **PK / FK / UNIQUE / CHECK** constraints support data integrity.
- `UNIQUE(user_id, event_id)` prevents duplicate registration; `tickets.registration_id UNIQUE` prevents a second ticket for one registration.
- A unique unordered contact-pair index prevents reversed duplicate connections.
- `eventlink.book_ticket()` uses an event-row `FOR UPDATE` lock to enforce capacity through the intended transactional booking path.
- **17 example SQL queries** cover joins, filtering, grouping/aggregates, subqueries, CTEs, window functions and query plans.

Database resources: [PostgreSQL schema](database/schema.sql) · [editable Mermaid ERD](docs/er-diagram.mmd) · [design and 1NF–3NF explanation](docs/database-design.md) · [SQL catalog](docs/sql-query-catalog.md) · [queries.sql](database/queries.sql) · [transaction logic](database/transactions.sql).

## Run locally

**Requirements:** macOS, Homebrew PostgreSQL 18 running locally, Python 3.11+, and a local PostgreSQL account with permission to create a database. These instructions describe a new local development setup, not a production deployment.

**1. Clone the project.**

~~~bash
git clone https://github.com/myrzabaeva-aiz/eventlink.git
cd eventlink
export PATH="$(brew --prefix postgresql@18)/bin:$PATH"
~~~

**2. On a brand-new, disposable local database only, initialize schema and sample data.**

~~~bash
bash scripts/run_step01.sh
bash scripts/run_step02.sh
~~~

> **Destructive operation:** `run_step01.sh` executes the schema reset and drops/recreates `eventlink` objects. **Never rerun Step 01 on an existing EventLink database whose records you want to keep.** The project author should use her already-configured database as-is.

**3. Configure the Python environment and start the web application (first launch).**

~~~bash
bash scripts/run_step03.sh
~~~

`run_step03.sh` creates `.venv`, installs `requirements.txt`, generates a local `.env` with a random Flask session key if absent, and starts the server. Set database connection variables in your local `.env` only if PostgreSQL does not use your default local credentials. **Never commit `.env` or real credentials.**

Open **http://127.0.0.1:5000/**. To start the same app on subsequent runs without reinitializing data, use `bash scripts/run_step04.sh`.

**4. Optional read-only UI smoke check** (use a second Terminal while Flask runs):

~~~bash
python3 scripts/test_step04.py
~~~

`scripts/test_step03.py` is an additional live API test but **creates demo users/events and modifies sample data**; run it only when that is intentional. Security checks (`bash scripts/run_step05.sh`) are nondestructive. Backup/restore (`bash scripts/run_step06.sh`) creates new local backup files and a separate verification database; it does not reset `eventlink_db`.

## Coursework coverage — Labs 01–17

| Lab | Database Systems topic | Evidence in EventLink |
|---|---|---|
| 01 | Relational database concepts | [ER model and design notes](docs/database-design.md) |
| 02 | PostgreSQL and pgAdmin setup | Local PostgreSQL 18 + [run instructions](#run-the-project-locally) |
| 03 | `psql` command-line usage | [`run_step01.sh`](scripts/run_step01.sh), [`run_step02.sh`](scripts/run_step02.sh) |
| 04 | First SQL queries | [`queries.sql`](database/queries.sql): `SELECT`, `WHERE`, `ORDER BY` |
| 05 | Creating databases | [`run_step01.sh`](scripts/run_step01.sh) creates `eventlink_db` if needed |
| 06 | Tables, types, constraints | [`schema.sql`](database/schema.sql): `CREATE TABLE`, `CHECK`, `UNIQUE`, `DEFAULT` |
| 07 | Primary keys | `IDENTITY` primary keys; composite uniqueness in registrations |
| 08 | Foreign keys, relationships | Foreign keys, 1:N / M:N joins and contact relationship |
| 09 | ER modeling, normalization | [ERD](docs/er-diagram.png), [1NF–3NF notes](docs/database-design.md) |
| 10 | Inspect schema/structure | [`queries.sql`](database/queries.sql) Q16, `information_schema`, indexes |
| 11 | Basic data operations | [`seed.sql`](database/seed.sql) plus API-driven INSERT, UPDATE and DELETE/changes |
| 12 | Querying/filtering | `WHERE`, `CASE`, `EXISTS`, sorting and filtering in [`queries.sql`](database/queries.sql) |
| 13 | Aggregate functions | Q01, Q03, Q09, Q10 and Q13: COUNT, AVG, GROUP BY, HAVING, STRING_AGG |
| 14 | Joining tables | Q02–Q09: INNER and LEFT joins over registered participants, tickets and users |
| 15 | Advanced querying | Q11–Q17: correlated EXISTS, CTE, windows, INTERSECT, EXPLAIN |
| 16 | Transactions and ACID | [`transactions.sql`](database/transactions.sql), [`transaction_tests.sql`](database/transaction_tests.sql), row locks, rollback, savepoints |
| 17 | Import/export and backup | [`run_step06.sh`](scripts/run_step06.sh): CSV, pg_dump, pg_restore, checksums and verified restore |

**SQL query index:** [17-query catalog](docs/sql-query-catalog.md) · [SQL & transaction explanations](docs/step02-sql-business-logic.md) · [Backend and HTTP API](docs/step03-backend.md).

## Evidence gallery

All screenshots below were captured from the locally running application, pgAdmin or real local test output. Files are organized by database topic rather than by submission order.

| Topic | Screenshot evidence | Source/query/log |
|---|---|---|
| ER model & table structure | [ER Diagram](output/screenshots/01-database-design/er-diagram.png) · [pgAdmin columns](output/screenshots/01-database-design/pgadmin-table-structure.png) | [schema.sql](database/schema.sql) |
| Core SQL & JOINs | [INNER JOIN](output/screenshots/02-core-queries/inner-join.png) · [Aggregates](output/screenshots/02-core-queries/aggregate-functions.png) · [Reports](output/screenshots/02-core-queries/event-reports.png) | [SQL query output](output/logs/step02-query-results.txt) |
| Advanced SQL | [Subqueries](output/screenshots/03-advanced-queries/subqueries.png) · [Window functions](output/screenshots/03-advanced-queries/window-functions.png) · [EXPLAIN plan](output/screenshots/03-advanced-queries/explain-plan.png) | [queries.sql](database/queries.sql) |
| Indexes & performance | [Indexed EXPLAIN / ANALYZE result](output/screenshots/03-indexes/index-performance.png) | Index usage evidenced; a separate pre-index screenshot is not included |
| Transactions | [Transaction checks](output/screenshots/04-transactions/transaction-checks.png) | [10/10 log](output/logs/step02-transaction-tests.txt) |
| Backend | [API tests](output/screenshots/05-backend/api-test-results.png) · [Data in pgAdmin](output/screenshots/05-backend/api-data-in-pgadmin.png) | [26/26 log](output/logs/step03-backend-tests.txt) |
| Frontend | [Events](output/screenshots/06-interface/events.png) · [Tickets](output/screenshots/06-interface/tickets.png) · [Messages](output/screenshots/06-interface/messages.png) | [7/7 smoke-test log](output/logs/step04-ui-tests.txt) |
| Security | [Injection comparison](output/screenshots/07-security/sql-injection-test.png) · [Parameterized search](output/screenshots/07-security/parameterized-search.png) | [21/21 log](output/logs/step05-security-tests.txt) |
| Backup / restore | [Backup created](output/screenshots/08-backup-restore/backup-created.png) · [Restore verification](output/screenshots/08-backup-restore/restore-verification.png) | [24/24 log](output/logs/step06-results.txt) |
| Demo video | [Demo evidence folder](output/screenshots/09-demo-video/.gitkeep) | **Recording pending** |

For detailed screenshot instructions, see the [evidence guide](docs/evidence-guide.md). `python3 scripts/check_evidence.py` verifies **file existence only**; it does not independently prove the accuracy of each screenshot.

## Security demonstration and limitations

The security exercises show access-control checks, CSRF validation, protected session settings and the difference between string-built SQL and parameterized SQL. The intentionally unsafe SQL example executes **only in a temporary table of synthetic data**, never against real user records. Read the [security explanation](docs/step05-security.md) and [test log](output/logs/step05-security-tests.txt).

**Known deployment warnings from the local audit:**

1. The session cookie has `Secure` disabled for local HTTP; production HTTPS should enable it.
2. The local application database connection uses a PostgreSQL superuser; production should use a restricted role.
3. Anonymous visibility of draft events was not tested because no draft event existed during the audit.

Passing these checks **does not certify production security**.

## Backup and restore

PostgreSQL `pg_dump -Fc` creates a custom-format backup; `pg_restore` restores into a separate verification database. The audit compared all 11 tables, 104 constraints, 26 indexes, row counts and data checksums, and verified a CSV export/import round trip. **24/24 checks passed** without altering the original source database.

See [backup and restore guide](docs/step06-backup-restore.md), [verification log](output/logs/step06-results.txt) and [backup script](scripts/run_step06.sh). Real `.dump` backups and exported CSV data stay local and are intentionally **excluded from GitHub**.

## Repository structure

~~~text
eventlink/
├── backend/         Flask API, authentication and SQL-backed operations
├── frontend/        HTML template, responsive CSS and JavaScript
├── database/        DDL, seed data, business functions and SQL exercises
├── docs/            ER diagrams, design and walkthrough guides
├── scripts/         Local run scripts, test scripts and verification tools
├── tests/           Additional code checks
├── output/
│   ├── logs/        Local test evidence saved as text
│   └── screenshots/ Local pgAdmin, app and result captures
├── .env.example     Safe environment configuration template
├── .gitignore       Excludes private credentials and backup archives
├── requirements.txt
└── README.md
~~~

## Oracle MyLearn learning progress (21 December 2026)

![Oracle MyLearn dashboard showing 20 learning hours and 30 courses](docs/oracle-certification/oracle-mylearn-dashboard-20-hours-2026-12-21.webp)

**[View original MyLearn screenshot](docs/oracle-certification/oracle-mylearn-dashboard-20-hours-2026-12-21.webp)** — submitted as dashboard evidence, not as a separate official course-completion certificate.

The student's Oracle MyLearn dashboard shows **20 hours of learning activity across 30 courses**. This has been observed on the MyLearn dashboard but **is not itself a course-completion certificate**. The dashboard screenshot and any official course completion certificates/progress report should be submitted as separate evidence; individual completions and their eligible hours still need confirmation against the course requirement.

**Status:** learning hours displayed; official documentation for the required **19 hours of completed courses** still to be verified.

## Remaining deliverables for the AUCA defense

- [ ] **Recorded demo video:** show the working site, account creation, event creation, registration/tickets, contacts/messages and reporting; add the recording or a working link.
- [ ] **Presentation / pitch:** prepare a 3-minute pitch and a 3-minute live program demo.
- [ ] **Q&A preparation:** practice explaining the ERD, 1NF–3NF, joins, transaction safety, injection prevention and backup/restore in approximately 4 minutes of questions.
- [ ] **Oracle Academy certificate:** submit certificates confirming **at least 19 hours** of completed coursework as required by the course.

**Submission:** This repository is separate from the Database Systems labs. Demo and defense assets are not marked complete until they actually exist.
