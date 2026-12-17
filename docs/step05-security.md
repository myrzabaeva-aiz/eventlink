# Step 05 — Security, SQL Injection & Access Control

**Database Systems final project — EventLink / PostgreSQL 18 / Flask**

This step documents security tests against the **already running EventLink Step 04 application**. It deliberately does **not** reset the schema, create user accounts, book tickets, alter real data, or overwrite the frontend.

## Scope and learning objectives

1. **SQL injection:** compare unsafe string interpolation with a prepared/parameterized query. The unsafe query runs **only** on a temporary, three-row table with invented data. No SQL injection is submitted to a real application's write endpoint.
2. **Real application resistance:** send a harmless injection-shaped *string* to the real event-search and login endpoints. Check that it is treated as data and does not bypass authentication.
3. **Authorization:** verify that anonymous users cannot access private profiles, the participant directory, contacts, tickets or organizer reports.
4. **CSRF:** verify that API writes with no token or an invalid token return HTTP 403. Test valid-token/unauthenticated writes return HTTP 401.
5. **HTTP protections:** verify `nosniff`, `Cache-Control: no-store`, and the referrer policy. Inspect the Flask session cookie settings.
6. **Data preservation:** check counts of eight application tables before and after the demonstration. All SQL demo changes are in a temporary table and explicitly rolled back.
7. **Least privilege (audit):** detect and report if the application DB connection uses a PostgreSQL superuser. This is a warning that requires deployment hardening, not a fake PASS.

## Prerequisites

- The existing project is in `~/Downloads/eventlink`.
- PostgreSQL `eventlink_db` already contains your real local test data.
- Flask is running via `bash scripts/run_step04.sh` **in its own Terminal**.
- Python dependencies and `.venv` from Step 03/04 are present.

## Run the real security checks

From the EventLink project root in a **second** VS Code Terminal:

```bash
bash scripts/run_step05.sh
```

The script prints actual PASS/FAIL checks and records:

- [`output/logs/step05-security-tests.txt`](../output/logs/step05-security-tests.txt) — real HTTP and PostgreSQL verification output.
- [`output/security-report.html`](../output/security-report.html) — visual report generated from those same results for your screenshots. Open this file locally in Chrome.

**The number of checks is calculated at runtime.** Do not assume a PASS total in advance. Any failing check is reported as FAIL and the script exits nonzero. Deployment warnings are separately shown.

### Optional pgAdmin demonstration

In pgAdmin Query Tool connected to `eventlink_db`, open [`database/security_demo.sql`](../database/security_demo.sql) and **execute the entire file**. The Messages tab should show the two comparison results followed by `ROLLBACK`:

```text
PASS: fixed unsafe query returned 3 synthetic rows
PASS: parameterized query returned 0 synthetic rows
PASS: demonstration uses only a temporary table and will roll back
```

These lines are **expected**, not fabricated screenshots. If the script fails, review the actual error instead of using this sample output as evidence.

## How SQL injection works

Suppose the database has a *synthetic* table of three display names. A naïve query builds its SQL by concatenating user text:

```python
# NEVER use this with real app data; demonstration on a temporary table only.
unsafe_sql = "SELECT count(*) FROM pg_temp.security_demo_people WHERE display_name = '" + text + "'"
```

An example string starting with a quote and adding an always-true condition can change the meaning of the SQL. In the isolated demonstration, the unsafe query sees three invented rows.

**Correct approach in EventLink:**

```python
conn.execute(
    "SELECT count(*) FROM pg_temp.security_demo_people WHERE display_name = %s",
    (text,),
)
```

For the same string, PostgreSQL treats it as one literal value, so the safe query returns zero matching invented names. The real Flask app also passes search phrases and email addresses as parameters, instead of inserting them into SQL statements.

**This demo must not be repurposed as a public endpoint.** The project never runs interpolated SQL over application users, bookings, messages or other personal data.

## Evidence for GitHub

Save genuine screenshots in `output/screenshots/07-security/`:

| Filename | Capture |
|---|---|
| `sql-injection-test.png` | Open `output/security-report.html` in your browser; show the Synthetic TEMP-table SQL injection comparison and actual check results. You can also capture the pgAdmin Messages tab from the optional SQL demo. |
| `parameterized-search.png` | VS Code Terminal showing `PASS Parameterized event search treats SQL injection as text`, `PASS Login injection fails to bypass authentication` and the final PASS count. |

The existing `python3 scripts/check_evidence.py` should then report `FOUND` for these two screenshots. Do not make a screenshot from a mocked screenshot or from this Markdown's sample output.

## Findings and important limitations

- **Not proven production-ready:** automated checks can find some failures but do not constitute a penetration test or guarantee security.
- **Superuser warning:** if the `DB_USER` is a PostgreSQL superuser, the program will warn you. Use a restricted application role with only the required grants before deploying, and consider database-side write restrictions for ticket functions. Do not change the role blindly before the class defense because it can break connections if grants are incomplete.
- **Cookie in production:** `FLASK_COOKIE_SECURE=0` is appropriate only for local HTTP. For HTTPS hosting set `FLASK_COOKIE_SECURE=1`, configure TLS and protect the reverse proxy.
- **Rate limiting & session hardening:** a production service should add rate limiting for login and API endpoints, session rotation/expiration policy, and email verification. The current script does not prove these are present.
- **Concurrent booking:** the database booking function locks the event row, but a dedicated two-connection stress test is still useful for a defense demonstration. It is not performed here.
- **Cross-account access:** previous Step 03 tests verified several organizer and messaging permission rules. This Step 05 check focuses on anonymous access and does not exhaust all cross-account authorization scenarios.
- **XSS:** the UI escapes user-visible text, but browser-level XSS testing and a Content Security Policy remain for deployment hardening.
- **Privacy:** the application has profile-link visibility settings; use fictional test accounts only and do not commit `.env`, secrets, or real private user records to GitHub.

**Defense summary:**

> EventLink uses parameterized SQL to prevent SQL injection. We verified that the attack-shaped search string remains data, login is not bypassed, unauthenticated access is blocked, and write requests require valid CSRF tokens. We compared an unsafe and safe query on a disposable PostgreSQL temporary table, then rolled the demonstration back. We also audited the database connection privileges and documented deployment risks.
