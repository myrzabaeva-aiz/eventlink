# EventLink — Evidence & Screenshot Guide

The screenshot archive is organized by **concept**, similar to a thorough database course portfolio. Only save **genuine** pgAdmin and Terminal captures, and keep the actual SQL/scripts in this repository. Don't invent PASS messages or label a planned feature as complete.

## First action: migrate existing screenshots and logs

From the `eventlink` folder in VS Code Terminal:

```bash
python3 scripts/organize_evidence.py
python3 scripts/check_evidence.py
```

The organizer moves legacy screenshots and logs into their categorized folders, without overwriting any existing destination. If an older file doesn't exist yet, it reports `NOT CAPTURED YET` and continues. The ERD is **copied** from `docs/er-diagram.png`, not generated as a fake pgAdmin capture. Your local database is not touched.

**Do not rerun `scripts/run_step01.sh` just to get screenshots**: Step 01 drops the `eventlink` schema and deletes its data.

## Images to capture now (Steps 01–03)

| Folder | Filename | Real evidence | How |
|---|---|---|---|
| `01-database-design/` | `er-diagram.png` | The generated 11-table ER diagram | Copied by the organizer from `docs/er-diagram.png` |
| `01-database-design/` | `pgadmin-table-structure.png` | Actual 11 tables and keys | In pgAdmin connect to `eventlink_db`, expand `Schemas > eventlink > Tables`; optionally capture a schema ERD |
| `02-core-queries/` | `event-reports.png` | `LEFT JOIN`, `COUNT FILTER`, grouping and occupancy | Run Q03 from `database/queries.sql` in pgAdmin |
| `02-core-queries/` | `participant-directory.png` | Multi-table JOIN, registration and ticket states | Run Q04 from `database/queries.sql` in pgAdmin |
| `03-advanced-queries/` | `event-rankings.png` | CTE, `ROW_NUMBER`, `RANK`, `DENSE_RANK` | Run Q12 from `database/queries.sql` in pgAdmin |
| `03-advanced-queries/` | `explain-plan.png` | The actual planner output | Run Q17 from `database/queries.sql` in pgAdmin (EXPLAIN only) |
| `04-transactions/` | `transaction-checks.png` | 10 real PASS notices, rollback and capacity | Run grep below on existing SQL test log |
| `05-backend/` | `api-test-results.png` | 26 live API checks | Show `cat output/logs/step03-backend-tests.txt` in VS Code Terminal |
| `05-backend/` | `api-data-in-pgadmin.png` | API-created event exists in PostgreSQL | Use the API verification query below |

For a screenshot, display the **query** and its **Data Output** in the same pgAdmin window whenever possible. For tests, show the actual terminal output; never type PASS lines manually.

### Core SQL: event summary (Q03)

```sql
SELECT e.title, e.capacity,
  COUNT(r.registration_id) FILTER (WHERE r.status='confirmed') AS confirmed_registrations,
  COUNT(t.ticket_id) FILTER (WHERE t.status='booked' AND r.status='confirmed') AS booked_tickets
FROM eventlink.events e
LEFT JOIN eventlink.event_registrations r ON r.event_id=e.event_id
LEFT JOIN eventlink.tickets t ON t.registration_id=r.registration_id
GROUP BY e.event_id, e.title, e.capacity
ORDER BY e.title;
```

### Core SQL: participant directory (Q04)

```sql
SELECT e.title AS event, u.full_name AS participant, r.status AS registration,
       COALESCE(t.status, 'not booked') AS ticket
FROM eventlink.event_registrations r
JOIN eventlink.events e ON e.event_id=r.event_id
JOIN eventlink.users u ON u.user_id=r.user_id
LEFT JOIN eventlink.tickets t ON t.registration_id=r.registration_id
ORDER BY e.title, u.full_name;
```

### Advanced SQL: event rankings (Q12)

```sql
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
```

### Metadata and query plan (Q17)

```sql
EXPLAIN SELECT COUNT(*)
FROM eventlink.tickets t
JOIN eventlink.event_registrations r ON r.registration_id=t.registration_id
WHERE r.event_id=(SELECT MIN(event_id) FROM eventlink.events)
  AND r.status='confirmed' AND t.status='booked';
```

### Existing SQL transaction notices

```bash
grep 'NOTICE:.*PASS:' output/logs/step02-transaction-tests.txt
```

Expected 10 messages if the prior Step 02 run completed successfully. The file should contain actual PostgreSQL `NOTICE` output.

### Existing API verification log

```bash
cat output/logs/step03-backend-tests.txt
```

Do **not** rerun the API test just to get the screenshot: it creates additional demonstration accounts and events. Use the existing log.

### Database proof of the API-created event

The prior successful API test generated event ID `6` in your local DB. If another API test was run since then, its ID may differ; the following query intentionally finds any recent `EventLink API Verification` events:

```sql
SELECT e.event_id, e.title, e.event_status, u.full_name AS organizer,
       COUNT(DISTINCT r.registration_id) FILTER (WHERE r.status='confirmed') AS registrations,
       COUNT(DISTINCT t.ticket_id) FILTER (WHERE t.status='booked') AS booked_tickets
FROM eventlink.events e
JOIN eventlink.users u ON u.user_id=e.organizer_id
LEFT JOIN eventlink.event_registrations r ON r.event_id=e.event_id
LEFT JOIN eventlink.tickets t ON t.registration_id=r.registration_id
WHERE e.title LIKE 'EventLink API Verification %'
GROUP BY e.event_id, e.title, e.event_status, u.full_name
ORDER BY e.event_id DESC LIMIT 5;
```

## Later evidence (not implemented yet)

- `03-indexes/` — planned before/after `EXPLAIN ANALYZE` evidence for indexing (not yet measured); `pg_indexes` metadata is already in Q16.
- `06-interface/` — screenshots of login, event feed, organizer page, ticket booking, contacts and messages after Step 04 frontend is connected to the live Flask API.
- `07-security/` — parameterized query tests and an isolated SQL-injection demonstration after Step 05. Never run unsafe SQL against the working demo database.
- `08-backup-restore/` — genuine `pg_dump`, `pg_restore` and row-count comparison after Step 06. Restore to a **separate test database**.
- `09-demo-video/` — cover/thumbnail for the final demo video. The video itself may be linked from the README when actually recorded.

## Working file paths

All real logs belong in `output/logs/`:

```text
step01-schema-session.txt
step01-smoke-test.txt
step02-seed-session.txt
step02-transactions-session.txt
step02-query-results.txt
step02-transaction-tests.txt
step03-backend-tests.txt
```

New executions of Steps 01–03 write to these paths because their scripts have been updated. **Do not rerun Step 01 to create new logs**; the migration script relocates the old logs without touching PostgreSQL.

You can inspect what exists with:

```bash
python3 scripts/check_evidence.py
```
