# EventLink — SQL Query Catalog

All queries below are real statements in [`database/queries.sql`](../database/queries.sql), executed against **`eventlink_db`** after seed data is loaded. To view a query or its actual result, open the SQL file or the generated `output/logs/step02-query-results.txt` after local execution/migration.

| ID | Concept | What the query demonstrates | Evidence screenshot |
|---|---|---|---|
| Q01 | `COUNT(*)`, `UNION ALL` | Entity row counts | — |
| Q02 | `INNER JOIN`, `WHERE`, `ORDER BY` | Published events with organizers | — |
| Q03 | `LEFT JOIN`, `GROUP BY`, `FILTER`, percentages | Registrations and tickets by event | `02-core-queries/event-reports.png` |
| Q04 | Multi-table `JOIN`, `COALESCE` | Participant directory and ticket state | `02-core-queries/participant-directory.png` |
| Q05 | `JOIN`, timestamp sorting | Event session schedule | — |
| Q06 | 3-table `JOIN`, privacy filtering | Public social-profile links only | — |
| Q07 | Self-referencing relationship via `contacts` | Approved user-to-user connections | — |
| Q08 | Two joins to the `users` table | Sender and recipient names in message history | — |
| Q09 | `COUNT FILTER`, `AVG`, `NULLIF` | Attendance rates and average reviews | — |
| Q10 | `HAVING` | Events meeting minimum attendance registration count | — |
| Q11 | Correlated `EXISTS` subquery | Users checked in to a completed event | — |
| Q12 | CTE, `ROW_NUMBER`, `RANK`, `DENSE_RANK` | Ranking events by confirmed registration | `03-advanced-queries/event-rankings.png` |
| Q13 | `STRING_AGG` | Attendee names per event | — |
| Q14 | `INTERSECT` | Users in both upcoming and completed event groups | — |
| Q15 | Scalar subquery, `CASE` | Event availability labels | — |
| Q16 | `information_schema`, `pg_indexes` | Table metadata and indexes | — |
| Q17 | `EXPLAIN` | PostgreSQL planner estimate for booking count | `03-advanced-queries/explain-plan.png` |

### Interpreting the results

- **`GROUP BY` vs window functions:** Q03 collapses registration rows into an event summary; Q12 uses windows to rank each event row from a CTE.
- **`WHERE` vs `HAVING`:** Q10 selects confirmed registration rows with `WHERE` *before* grouping and requires `COUNT(*) >= 2` with `HAVING` *after* grouping.
- **`JOIN` and optional data:** Q04 uses `LEFT JOIN` to show confirmed registrations even when no ticket exists, displaying `not booked`.
- **Privacy:** Q06 only returns social links marked public. Access to connection-only links is enforced in the backend.
- **Query plans:** `EXPLAIN` only estimates. Later performance evidence can use `EXPLAIN (ANALYZE, BUFFERS)` on read-only SELECT queries with real timings.

For screenshot capture commands, see [`Evidence & Screenshot Guide`](evidence-guide.md). For business transactions, see [`Step 02 transaction notes`](step02-sql-business-logic.md).
