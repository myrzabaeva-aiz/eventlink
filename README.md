# EventLink — Event Networking and Social Profile Management

**AUCA Database Systems · Final Project · PostgreSQL 18 + Python Flask + HTML/CSS/JavaScript**

EventLink is an event-networking application for discovering events, sharing social profiles with privacy controls, registering, booking tickets, managing schedules, adding contacts, sending messages, checking attendance and leaving reviews. The goal is to demonstrate a **working relational database and realistic SQL-backed business operations**, not static sample pages.

> **Current development status:** Steps 01–03 have been executed locally: database schema (11 tables, 7 successful constraint checks), SQL/transactions (10 successful checks) and Flask API (26 successful live checks). **Step 04 frontend code is included; the full UI still needs to be run and verified locally.** Screenshots and logs must be captured from real local executions. Security testing, Backup & Restore, and final presentation/video remain.

## Database design

![EventLink ER Diagram — 11 normalized tables](docs/er-diagram.png)

The editable [Mermaid ERD](docs/er-diagram.mmd), [database-design notes](docs/database-design.md) and [PostgreSQL schema](database/schema.sql) explain entities, attributes, PK/FK relationships, indexes, 1:1, 1:N and M:N junction tables, and 1NF–3NF normalization. Main entities: `users`, `social_platforms`, `social_accounts`, `events`, `event_sessions`, `event_registrations`, `tickets`, `contacts`, `messages`, `attendance`, `event_reviews`.

**Key correctness rules:**
- `UNIQUE (user_id, event_id)` — one registration row per user/event.
- `tickets.registration_id UNIQUE` — one ticket per registration.
- Unique unordered contact pair — no duplicate friendship requests in reverse direction.
- `CHECK` constraints for dates, prices, capacity, and review ratings.
- `eventlink.book_ticket()` runs in a transaction and locks the event row via `FOR UPDATE` before counting booked seats. The booking constraint is enforced when writes use this function; direct database writes require appropriate role restrictions (Step 05).

## Run the project locally

Requirements: macOS, Homebrew PostgreSQL 18, Python 3.11+, VS Code or Terminal. Run all commands from the `eventlink/` project root.

```bash
export PATH="$(brew --prefix postgresql@18)/bin:$PATH"
```

**First-time only — destructive development schema setup:**

```bash
bash scripts/run_step01.sh
```

**Then seed and SQL/transaction checks:**

```bash
bash scripts/run_step02.sh
```

**Start the Flask backend and the Step 04 frontend** (leave this Terminal running):

```bash
bash scripts/run_step04.sh
```

Open **http://127.0.0.1:5000/** to view EventLink's login/sign-up screen and then the live web app. `http://127.0.0.1:5000/api/health` still returns JSON with `status: ok` and 11 tables.

Check the live UI and database connection from another Terminal (read-only; does not add records):

```bash
python3 scripts/test_step04.py
```

For additional end-to-end API verification, run the prior API tests **only if you intend to create another demo event**:

```bash
python3 scripts/test_step03.py
```

> **Important:** `scripts/run_step01.sh` drops and recreates the `eventlink` schema. **Do not rerun it** after entering data you want to keep. The existing logs and images can be organized without rerunning SQL or tests.

## Step 04 — Responsive event-networking frontend

The browser interface is part of **the same Flask application**, not a separate static website. It includes sign-up/sign-in, event discovery and search, event creation/management, agenda sessions, registration, ticket reservation, attendance, participant directory, connection requests, private messaging, reviews, a profile with social-link privacy, and SQL-powered reports. Only the real Flask `/api/*` endpoints produce application data. No database credentials are exposed to the browser.

**Files:** [`frontend/templates/index.html`](frontend/templates/index.html) · [`frontend/static/styles.css`](frontend/static/styles.css) · [`frontend/static/app.js`](frontend/static/app.js) · [`scripts/run_step04.sh`](scripts/run_step04.sh) · [`scripts/test_step04.py`](scripts/test_step04.py).

**Full walkthrough and real screenshot checklist:** [Step 04 Frontend Guide](docs/step04-frontend.md).

> A ticket price is a displayed value; there is no payment-provider integration. Tickets are real PostgreSQL reservations, not processed payments. Step 05 will cover a dedicated SQL-injection demo and security tests; Step 06 will cover backup/restore.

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

## Real execution evidence

The evidence is organized by topic instead of loose screenshot filenames. Run the **non-destructive, file-only organizer** once after adding this update:

```bash
python3 scripts/organize_evidence.py
python3 scripts/check_evidence.py
```

This moves existing output files to their new paths. It does **not** connect to PostgreSQL, overwrite existing destination files or fabricate results. It also copies the generated ERD to the database-design screenshots folder. Missing images are reported as not yet captured.

| Evidence category | Folder | Status |
|---|---|---|
| Database/ERD | [`01-database-design`](output/screenshots/01-database-design) | Generated ERD available; pgAdmin schema capture recommended |
| Core SQL queries | [`02-core-queries`](output/screenshots/02-core-queries) | Capture Q03 and Q04 in pgAdmin |
| Advanced SQL | [`03-advanced-queries`](output/screenshots/03-advanced-queries) | Capture Q12 and Q17 in pgAdmin |
| Indexes and performance | [`03-indexes`](output/screenshots/03-indexes) | Q16 index metadata exists; before/after performance capture planned |
| Transactions | [`04-transactions`](output/screenshots/04-transactions) | Existing 10/10 test log; screenshot if needed |
| Flask API | [`05-backend`](output/screenshots/05-backend) | Existing 26/26 test log; actual pgAdmin verification |
| Frontend | [`06-interface`](output/screenshots/06-interface) | Step 04 code prepared; capture real screenshots after running the app |
| SQL Injection & security | [`07-security`](output/screenshots/07-security) | **Pending Step 05** |
| Backup & Restore | [`08-backup-restore`](output/screenshots/08-backup-restore) | **Pending Step 06** |
| Demo Video | [`09-demo-video`](output/screenshots/09-demo-video) | **Pending Step 07** |

**Existing logs**, moved to `output/logs/`: `step01-schema-session.txt`, `step01-smoke-test.txt`, `step02-seed-session.txt`, `step02-transactions-session.txt`, `step02-query-results.txt`, `step02-transaction-tests.txt` and `step03-backend-tests.txt`. Actual log content is created only on the student's Mac; no generated PASS messages are shipped.

**How to take each screenshot:** [Evidence & Screenshot Guide](docs/evidence-guide.md).

## Project structure

```text
eventlink/
├── README.md
├── .env.example
├── requirements.txt
├── database/
│   ├── schema.sql
│   ├── smoke_test.sql
│   ├── seed.sql
│   ├── queries.sql
│   ├── transactions.sql
│   └── transaction_tests.sql
├── backend/
│   └── app.py
├── frontend/
│   ├── templates/index.html
│   └── static/{styles.css,app.js}
├── scripts/
│   ├── run_step01.sh
│   ├── run_step02.sh
│   ├── run_step03.sh
│   ├── run_step04.sh
│   ├── test_step03.py
│   ├── test_step04.py
│   ├── organize_evidence.py
│   └── check_evidence.py
├── docs/
│   ├── er-diagram.png
│   ├── er-diagram.mmd
│   ├── database-design.md
│   ├── sql-query-catalog.md
│   ├── evidence-guide.md
│   ├── step02-sql-business-logic.md
│   └── step03-backend.md
├── tests/
└── output/
    ├── logs/
    └── screenshots/
        ├── 01-database-design/
        ├── 02-core-queries/
        ├── 03-advanced-queries/
        ├── 04-transactions/
        ├── 05-backend/
        ├── 06-interface/
        ├── 07-security/
        ├── 08-backup-restore/
        └── 09-demo-video/
```

## Remaining work and final defense

**Step 04:** Frontend implementation prepared; local UI integration and screenshot verification pending. **Step 05:** SQL injection defense demonstration, security/authorization and concurrency tests. **Step 06:** CSV import/export plus verified backup/restore. **Step 07:** Final GitHub repository, a recorded demo video, pitch, slides, and Q&A preparation.

The final project must be in a **separate repository from all 17 labs**. Submission additionally requires an **Oracle Academy certificate totaling at least 19 hours**. Defense format: **3-minute pitch**, project presentation, **3-minute working-program demo**, and **4-minute Q&A**.

<!-- EVENTLINK_STEP06_START -->
## Step 06 — Verified PostgreSQL Backup & Restore

EventLink includes a non-destructive, repeatable backup and restore demonstration with `pg_dump -Fc`, `pg_restore`, a distinct verification database, row-count and MD5 checks across all 11 tables, and a `\copy` CSV round trip. Actual PASS logs are generated on the student's machine; backup archives are ignored by Git.

**Guide:** [Step 06 — Backup & Restore](docs/step06-backup-restore.md) · **Script:** [`run_step06.sh`](scripts/run_step06.sh) · **Daily-backup example:** [`backup_daily.sh`](scripts/backup_daily.sh).

**Evidence:** [`output/screenshots/08-backup-restore/`](output/screenshots/08-backup-restore/) and local log files at `output/logs/step06-results.txt`, `output/logs/step06-session.txt`. **Backups themselves must never be pushed to a public repository.**
<!-- EVENTLINK_STEP06_END -->
