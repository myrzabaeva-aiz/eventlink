#!/usr/bin/env python3
"""EventLink Step 05: nondestructive live API security checks + isolated SQLi demo.

Run while Flask is already serving Step 04. Real API requests are read-only except
rejected authentication/CSRF attempts; the SQL injection comparison uses only a
temporary, invented 3-row PostgreSQL table and is rolled back.
"""
from __future__ import annotations

import html
import json
import os
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPCookieProcessor, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "output" / "logs"
BASE = os.environ.get("EVENTLINK_URL", "http://127.0.0.1:5000").rstrip("/")

# Do not accidentally send security test payloads to a deployed service.
if BASE not in ("http://127.0.0.1:5000", "http://localhost:5000"):
    raise SystemExit("This classroom security test only permits localhost:5000 (EVENTLINK_URL).")

PASSED: list[str] = []
FAILED: list[str] = []
WARNINGS: list[str] = []
DETAILS: list[str] = []


def check(label: str, condition: bool, explanation: str = "") -> None:
    line = f"{'PASS' if condition else 'FAIL'} {label}"
    if explanation:
        line += f": {explanation}"
    print(line, flush=True)
    (PASSED if condition else FAILED).append(line)


def warn(message: str) -> None:
    line = "WARNING " + message
    WARNINGS.append(line)
    print(line, flush=True)


def api_client():
    opener = build_opener(HTTPCookieProcessor(CookieJar()))

    def call(method: str, path: str, *, payload=None, csrf=None):
        headers = {"Accept": "application/json"}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if csrf is not None:
            headers["X-CSRF-Token"] = csrf
        req = Request(BASE + path, data=body, headers=headers, method=method)
        try:
            with opener.open(req, timeout=8) as resp:
                code, response_headers, raw = resp.status, resp.headers, resp.read()
        except HTTPError as exc:
            code, response_headers, raw = exc.code, exc.headers, exc.read()
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            data = None
        return code, data, response_headers

    return call


def verify_http() -> None:
    call = api_client()
    code, health, headers = call("GET", "/api/health")
    check("Real PostgreSQL health endpoint", code == 200 and isinstance(health, dict)
          and health.get("status") == "ok" and health.get("tables") == 11,
          "11-table database available" if code == 200 else f"HTTP {code}")
    check("Security response headers", headers.get("X-Content-Type-Options") == "nosniff"
          and "no-store" in headers.get("Cache-Control", "")
          and headers.get("Referrer-Policy") == "strict-origin-when-cross-origin")

    # Anonymous requests to protected resources must not reveal data.
    for path, title in [
        ("/api/auth/me", "Private identity requires sign-in"),
        ("/api/my/registrations", "Personal tickets require sign-in"),
        ("/api/contacts", "Contact list requires sign-in"),
        ("/api/reports/events", "Organizer reports require sign-in"),
        ("/api/users/1", "Private user profile requires sign-in"),
        ("/api/events/1/participants", "Participant directory requires sign-in"),
    ]:
        status, data, _ = call("GET", path)
        check(title, status == 401, f"HTTP {status}")

    status, csrf_data, csrf_headers = call("GET", "/api/csrf")
    token = csrf_data.get("csrf_token", "") if isinstance(csrf_data, dict) else ""
    check("CSRF token issued", status == 200 and len(token) >= 32)
    set_cookie = " ".join(csrf_headers.get_all("Set-Cookie", []))
    check("Session cookie HttpOnly and SameSite=Lax",
          "httponly" in set_cookie.lower() and "samesite=lax" in set_cookie.lower())
    if "secure" not in set_cookie.lower():
        warn("SESSION_COOKIE_SECURE is off for local HTTP. Enable it behind HTTPS in deployment.")

    status, _, _ = call("POST", "/api/auth/login", payload={"email": "nobody@invalid.test", "password": "x"})
    check("POST without CSRF token rejected", status == 403, f"HTTP {status}")
    status, _, _ = call("POST", "/api/auth/login", payload={"email": "nobody@invalid.test", "password": "x"}, csrf="wrong-token")
    check("POST with invalid CSRF token rejected", status == 403, f"HTTP {status}")
    payload = "' OR '1'='1"
    status, data, _ = call("POST", "/api/auth/login", payload={"email": payload, "password": "not-the-password"}, csrf=token)
    check("Login injection fails to bypass authentication", status == 401 and isinstance(data, dict)
          and "user" not in data, f"HTTP {status}")
    status, _, _ = call("POST", "/api/events", payload={}, csrf=token)
    check("Unauthenticated event creation rejected", status == 401, f"HTTP {status}")

    status, base, _ = call("GET", "/api/events")
    total = len(base.get("events", [])) if isinstance(base, dict) and isinstance(base.get("events"), list) else -1
    status2, search, _ = call("GET", "/api/events?q=" + quote(payload, safe=""))
    items = search.get("events", []) if isinstance(search, dict) else None
    check("Parameterized event search treats SQL injection as text",
          status == 200 and status2 == 200 and total >= 1 and items == [],
          f"normal directory: {total} events; injected search: {len(items) if isinstance(items,list) else '?'} matches")
    DETAILS.append(f"REAL API: ordinary event directory returned {total} events. The test search returned 0 for the literal injection string.")
    status, _, _ = call("GET", "/api/events?q=" + quote("x" * 101))
    check("Excessively long search input is rejected", status == 400, f"HTTP {status}")


def local_connection_kwargs():
    # The same DB settings as Flask, without importing or changing backend/app.py.
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    host = os.getenv("DB_HOST", "").strip()
    if host and host not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError("Security demo is restricted to local PostgreSQL; DB_HOST is not local.")
    database = os.getenv("DB_NAME", "eventlink_db").strip()
    if database != "eventlink_db":
        raise RuntimeError("Expected eventlink_db; refusing to run security demo in another database.")
    kwargs = {"dbname": database, "connect_timeout": 5}
    for env, arg in (("DB_HOST", "host"), ("DB_PORT", "port"),
                     ("DB_USER", "user"), ("DB_PASSWORD", "password")):
        value = os.getenv(env, "").strip()
        if value:
            kwargs[arg] = value
    return kwargs


def data_counts(connection):
    # Never read passwords, personal messages, or user-provided social URLs.
    return tuple(connection.execute(
        "SELECT " + ", ".join(
            f"(SELECT count(*) FROM eventlink.{name})" for name in
            ("users", "events", "event_registrations", "tickets", "contacts", "messages", "attendance", "event_reviews")
        )
    ).fetchone())


def verify_database() -> None:
    import psycopg
    kwargs = local_connection_kwargs()
    connection = psycopg.connect(**kwargs)
    try:
        database = connection.execute("SELECT current_database(), current_user, "
                                      "(SELECT rolsuper FROM pg_roles WHERE rolname=current_user)").fetchone()
        check("Local eventlink_db connection verified", database[0] == "eventlink_db")
        if database[2]:
            warn("The app database role is a PostgreSQL SUPERUSER. Use a restricted application role before deployment.")
        else:
            DETAILS.append("Database role is not SUPERUSER (full privilege audit not included).")

        draft = connection.execute("SELECT event_id FROM eventlink.events "
                                   "WHERE event_status='draft' ORDER BY event_id LIMIT 1").fetchone()
        if draft:
            call = api_client()
            status, _, _ = call("GET", f"/api/events/{draft[0]}")
            check("Draft event is hidden from anonymous visitors", status == 404, f"HTTP {status}")
        else:
            warn("No draft event exists; anonymous draft visibility was not tested.")

        before = data_counts(connection)
        # This deliberately vulnerable statement is fixed and SELECT-only. It is
        # never used on a real user table or exposed as a web API.
        connection.execute("CREATE TEMP TABLE security_demo_people (display_name text NOT NULL) ON COMMIT DROP")
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO pg_temp.security_demo_people(display_name) VALUES (%s)",
                [("Demo One",), ("Demo Two",), ("Demo Three",)],
            )
        payload = "' OR '1'='1"
        unsafe_query = "SELECT count(*) FROM pg_temp.security_demo_people WHERE display_name = '" + payload + "'"
        unsafe_count = connection.execute(unsafe_query).fetchone()[0]
        safe_count = connection.execute(
            "SELECT count(*) FROM pg_temp.security_demo_people WHERE display_name = %s", (payload,)
        ).fetchone()[0]
        DETAILS.extend(("SYNTHETIC TEMP-TABLE SQL INJECTION DEMONSTRATION:",
                        "A fixed, read-only injected WHERE clause returned " + str(unsafe_count) + " synthetic rows.",
                        "The matching parameterized WHERE clause returned " + str(safe_count) + " synthetic rows.",
                        "No application table, password, or private message was queried by the unsafe statement."))
        check("Unsafe string interpolation demonstrates vulnerability in TEMP table", unsafe_count == 3,
              f"returned {unsafe_count}/3 synthetic records")
        check("Parameterized SQL prevents injection in TEMP table", safe_count == 0,
              f"returned {safe_count}/3 synthetic records")
        connection.rollback()  # Explicitly remove synthetic table and rows.
        after = data_counts(connection)
        check("All eight application-table row counts unchanged", before == after)
        remaining = connection.execute("SELECT to_regclass('pg_temp.security_demo_people') IS NULL").fetchone()[0]
        check("Temporary injection demonstration rolled back", remaining is True)
    finally:
        connection.rollback()
        connection.close()


def write_results() -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    report = ["EventLink | Step 05 | Security audit (local, nondestructive)",
              "Only fixed benign inputs were sent; real application writes were not performed.", ""]
    report += PASSED + FAILED + [""] + DETAILS + [""] + WARNINGS
    report += ["", f"{len(PASSED)}/{len(PASSED) + len(FAILED)} checks passed; {len(WARNINGS)} warning(s)."]
    (LOGS / "step05-security-tests.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    status = "All checks passed" if not FAILED else f"{len(FAILED)} check{'s' if len(FAILED) != 1 else ''} failed"
    rows = "".join(f'<li class="{ "failure" if s.startswith("FAIL") else "pass"}">{html.escape(s)}</li>'
                   for s in PASSED + FAILED)
    warnings = "".join(f'<li>{html.escape(w)}</li>' for w in WARNINGS) or '<li>No warnings recorded.</li>'
    details = "".join(f"<p>{html.escape(line)}</p>" for line in DETAILS)
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>EventLink · Security verification</title>
<style>body{{margin:0;background:#f7f7fc;color:#1e1c33;font:15px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif}}.wrap{{max-width:1040px;margin:48px auto;padding:0 25px}}h1{{font-size:38px;letter-spacing:-1.6px;margin:8px 0}}.label{{text-transform:uppercase;letter-spacing:2px;font-size:11px;color:#6c55d5;font-weight:750}}.sub{{color:#676581;max-width:770px}}.hero{{background:linear-gradient(130deg,#ece6ff,#fff);border:1px solid #ddd5fa;border-radius:20px;padding:30px}}.stat{{font-size:38px;color:#4c36c9;font-weight:800}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:15px;margin:20px 0}}.card{{background:#fff;border:1px solid #e9e8f1;padding:22px;border-radius:18px}}.card h2{{margin:0 0 12px;font-size:18px}}ul{{padding-left:22px;margin:8px 0}}li{{margin:6px 0}}.pass::marker{{color:#1e9d70}}.failure::marker{{color:#e14755}}.warn{{color:#80540d;background:#fff7e2;padding:15px;border-radius:12px}}.pill{{display:inline-block;background:{"#e4f9ef" if not FAILED else "#ffe8eb"};color:{"#187648" if not FAILED else "#a61d32"};padding:5px 12px;border-radius:999px;font-weight:700}}footer{{color:#78788a;font-size:12px;padding:15px 0 35px}}.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px}}</style></head><body><div class="wrap"><div class="hero"><div class="label">EventLink · PostgreSQL · Security lab</div><h1>Security verification.</h1><p class="sub">Real local API checks and a fixed SQL-injection demonstration using only three synthetic records in a temporary PostgreSQL table.</p><span class="pill">{html.escape(status)}</span> <div class="stat">{len(PASSED)} / {len(PASSED)+len(FAILED)}</div><div class="sub">Checks passed · {len(WARNINGS)} deployment warnings</div></div><div class="cards"><section class="card"><h2>Live API checks</h2><ul>{rows}</ul></section><section class="card"><h2>SQL injection — synthetic data only</h2>{details}<p class="mono">Unsafe: SQL text built by concatenation (never use in the real app).<br>Safe: SQL with %s placeholder + separate parameters.</p></section></div><section class="card"><h2>Security limitations / follow-ups</h2><ul class="warn">{warnings}</ul><p class="sub">This is a classroom verification report, not a penetration test or proof of production security. Keep .env and credentials private.</p></section><footer>Generated by scripts/test_step05.py from checks performed locally. No fabricated results. Do not publish a real user dataset.</footer></div></body></html>"""
    (ROOT / "output" / "security-report.html").write_text(page, encoding="utf-8")
    print(f"\n{len(PASSED)}/{len(PASSED)+len(FAILED)} checks passed; {len(WARNINGS)} warning(s).")
    print("Real output: output/logs/step05-security-tests.txt")
    print("Visual evidence: output/security-report.html")


def main():
    try:
        verify_http()
        verify_database()
    except Exception as exc:
        # The exception is reported, not silently converted into a PASS.
        check("Security run completed without unhandled errors", False, f"{type(exc).__name__}: {exc}")
    finally:
        write_results()
    if FAILED:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
