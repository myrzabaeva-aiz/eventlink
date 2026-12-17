# EventLink — Step 02: SQL and ticket business logic

## What Step 02 adds

1. `database/seed.sql` — realistic **fictional** local test data, repeatable without duplicating the same sample records.
2. `database/queries.sql` — 17 labeled real SQL queries (JOIN, LEFT JOIN, GROUP BY, HAVING, FILTER, COUNT, AVG, STRING_AGG, CTE, subqueries, window functions, INTERSECT, CASE, metadata, EXPLAIN).
3. `database/transactions.sql` — three real PostgreSQL PL/pgSQL functions:
   - `eventlink.register_for_event(user_id, event_id)`
   - `eventlink.book_ticket(user_id, event_id)`
   - `eventlink.cancel_registration(user_id, event_id)`
4. `database/transaction_tests.sql` — 10 checks with a transaction rollback and a savepoint demonstration.
5. `scripts/run_step02.sh` — executes the above and saves **actual** terminal logs.

## Why the event row is locked during ticket booking

A capacity check is a cross-row business rule. A plain `CHECK(capacity > 0)` cannot ensure that ticket count never exceeds the capacity.

`book_ticket()` locks its target `events` row using `SELECT ... FOR UPDATE`. Two concurrent booking transactions for the *same event* cannot pass this lock at the same time. After obtaining the lock, the second transaction rechecks the current booked-ticket count. If there are no seats left, it raises `Event is sold out`. It also checks the user's confirmed registration and a duplicate booked ticket. The entire function must be executed in a normal transaction and the caller must roll back when it raises an error.

**Important boundary:** these guarantees assume **all ticket-booking and cancellation writes go through the supplied functions**. A privileged actor who directly inserts into `tickets`, updates `events.capacity`, or deletes a registered event can bypass the *capacity rule*. Later we will grant the application a restricted PostgreSQL role and enforce the correct operations via backend authorization.

## Safe to run more than once

Step 02 does not drop the schema. `seed.sql` inserts records only when they are absent. The functions use `CREATE OR REPLACE FUNCTION`. `transaction_tests.sql` wraps the entire demonstration in `BEGIN`/`ROLLBACK`; data is not modified by testing. `query-results.txt` is regenerated with real query output.

**Step 01 is different** — `run_step01.sh` runs `schema.sql`, which contains `DROP SCHEMA eventlink CASCADE`. Do not rerun Step 01 after creating data you want to keep.

## Local demo accounts

The five fictional users have Werkzeug-compatible PBKDF2 password hashes generated from unique demo-only passwords. Their `.test` emails are fake. The future backend may use these for local demonstration, never for a public deployment. The real signup flow must hash passwords server-side and must not permit client-side user-ID impersonation.

## Scripts and direct commands

From the `eventlink` folder, with the PostgreSQL 18 tools on PATH:

```bash
bash scripts/run_step02.sh
```

Or execute separately:

```bash
psql -X -v ON_ERROR_STOP=1 -d eventlink_db -f database/seed.sql
psql -X -v ON_ERROR_STOP=1 -d eventlink_db -f database/transactions.sql
psql -X -v ON_ERROR_STOP=1 -d eventlink_db -f database/queries.sql
psql -X -v ON_ERROR_STOP=1 -d eventlink_db -f database/transaction_tests.sql
```

The script writes the true outputs to:
- `output/logs/step02-seed-session.txt`
- `output/logs/step02-transactions-session.txt`
- `output/logs/step02-query-results.txt`
- `output/logs/step02-transaction-tests.txt`

## Screenshots to capture in pgAdmin

1. `output/screenshots/02-core-queries/event-reports.png` — report query from `database/queries.sql` labeled **Q03**.
2. `output/screenshots/02-core-queries/participant-directory.png` — join query labeled **Q04**.
3. `output/screenshots/04-transactions/transaction-checks.png` — ten PASS notices printed by `grep 'NOTICE:.*PASS:' output/logs/step02-transaction-tests.txt`.

Do not fabricate screenshots or PASS logs. Capture from your running PostgreSQL instance.

## Backend work remaining

This milestone is still *database-side only*. Next we will build signup/login, session management, profile visibility, event create/edit, messaging, registration and booking endpoints. The backend must check **who** the logged-in user is and **what** they may read or modify. SQL injection defenses must use parameterized queries. A later milestone will test two simultaneous bookings for one remaining seat using independent connections.

See [Evidence & Screenshot Guide](evidence-guide.md) and [SQL Query Catalog](sql-query-catalog.md) for the updated evidence layout.
