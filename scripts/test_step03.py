"""Real end-to-end API exercise, requires a running EventLink Flask server.

Creates three throwaway demo accounts and one event in the live eventlink_db.
Does not fake results or remove existing records. Writes real PASS checks to output/.
Run from project root: python3 scripts/test_step03.py
"""
import json
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPCookieProcessor, Request, build_opener

BASE = os.getenv("EVENTLINK_URL", "http://127.0.0.1:5000").rstrip("/")
ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "output" / "logs" / "step03-backend-tests.txt"
LOG.parent.mkdir(parents=True, exist_ok=True)
PASS = []


def check(name, condition, details=""):
    if not condition:
        raise AssertionError(f"FAIL {name}: {details}")
    line = f"PASS {name}" + (f": {details}" if details else "")
    print(line, flush=True)
    PASS.append(line)


class Client:
    def __init__(self):
        self.http = build_opener(HTTPCookieProcessor(CookieJar()))
        self.csrf = ""

    def call(self, method, path, payload=None):
        headers = {"Accept": "application/json"}
        raw = None
        if payload is not None:
            raw = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if method not in ("GET", "HEAD"):
            headers["X-CSRF-Token"] = self.csrf
        req = Request(BASE + path, data=raw, headers=headers, method=method)
        try:
            with self.http.open(req, timeout=10) as response:
                status = response.status
                data = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            status = error.code
            data = json.loads(error.read().decode("utf-8"))
        if isinstance(data, dict) and data.get("csrf_token"):
            self.csrf = data["csrf_token"]
        return status, data

    def csrf_first(self):
        status, data = self.call("GET", "/api/csrf")
        assert status == 200, data
        self.csrf = data["csrf_token"]

    def register(self, name, email):
        self.csrf_first()
        return self.call("POST", "/api/auth/register",
                         {"full_name": name, "email": email, "password": "LocalDemoPassword123!"})


def run():
    test_id = secrets.token_hex(5)
    organizer = Client()
    person = Client()
    outsider = Client()
    status, health = organizer.call("GET", "/api/health")
    check("PostgreSQL schema available", status == 200 and health.get("tables") == 11,
          f"tables={health.get('tables')}")

    status, o = organizer.register("API Test Organizer", f"api-organizer-{test_id}@example.org")
    check("Create organizer account", status == 201)
    owner_id = o["user"]["user_id"]
    status, a = person.register("API Test Participant", f"api-member-{test_id}@example.org")
    check("Create attendee account", status == 201)
    member_id = a["user"]["user_id"]
    status, b = outsider.register("API Test Guest", f"api-guest-{test_id}@example.org")
    check("Create second attendee", status == 201)

    start = datetime.now(timezone.utc) + timedelta(days=3)
    end = start + timedelta(hours=3)
    event_payload = {
        "title": f"EventLink API Verification {test_id}",
        "description": "End-to-end database-backed demo",
        "venue": "AUCA Test Hall",
        "capacity": 1,
        "ticket_price": "0",
        "event_status": "published",
        "starts_at": start.isoformat(),
        "ends_at": end.isoformat(),
    }
    status, event = organizer.call("POST", "/api/events", event_payload)
    check("Create event through PostgreSQL", status == 201)
    event_id = event["event"]["event_id"]

    status, schedule = organizer.call("POST", f"/api/events/{event_id}/sessions", {
        "session_title": "Welcome", "room": "Main Hall",
        "starts_at": (start + timedelta(minutes=20)).isoformat(),
        "ends_at": (start + timedelta(hours=1)).isoformat(),
    })
    check("Create session in real database", status == 201)
    status, _ = person.call("PATCH", f"/api/events/{event_id}", {"capacity": 10})
    check("Organizer permissions enforced", status == 403)

    status, first = person.call("POST", f"/api/events/{event_id}/registrations", {})
    check("Register attendee", status == 200)
    registration_id = first["registration_id"]
    status, again = person.call("POST", f"/api/events/{event_id}/registrations", {})
    check("Duplicate registration reuses one record",
          status == 200 and again.get("registration_id") == registration_id)
    status, _ = person.call("POST", f"/api/events/{event_id}/tickets", {})
    check("Book ticket", status == 201)
    status, _ = person.call("POST", f"/api/events/{event_id}/tickets", {})
    check("Duplicate ticket is rejected", status == 409)
    status, _ = outsider.call("POST", f"/api/events/{event_id}/registrations", {})
    check("Second attendee can register", status == 200)
    status, data = outsider.call("POST", f"/api/events/{event_id}/tickets", {})
    check("Capacity / overbooking rejected", status == 409, data.get("error", ""))
    status, listing = organizer.call("GET", f"/api/events/{event_id}/participants")
    check("Participant directory reads DB", status == 200 and len(listing.get("participants", [])) == 2)

    status, _ = outsider.call("POST", "/api/messages",
                              {"recipient_id": owner_id, "message_body": "Hi!"})
    check("Messaging without approved contact blocked", status == 403)
    status, contact = person.call("POST", "/api/contacts", {"user_id": owner_id})
    check("Send contact request", status == 201)
    contact_id = contact["contact"]["contact_id"]
    status, _ = organizer.call("POST", f"/api/contacts/{contact_id}/accept", {})
    check("Accept contact request", status == 200)
    status, msg = person.call("POST", "/api/messages",
                              {"recipient_id": owner_id, "message_body": "Hi from the API demo!"})
    check("Message saved to PostgreSQL", status == 201)
    status, thread = organizer.call("GET", f"/api/messages/{member_id}")
    check("Authorized conversation works", status == 200 and any(
          row["message_body"] == "Hi from the API demo!" for row in thread.get("messages", [])))
    status, _ = organizer.call("POST", f"/api/events/{event_id}/attendance",
                               {"registration_id": registration_id})
    check("Organizer checks attendee in", status == 201)
    status, _ = organizer.call("PATCH", f"/api/events/{event_id}", {"event_status": "completed"})
    check("Complete event", status == 200)
    status, _ = person.call("POST", f"/api/events/{event_id}/reviews",
                            {"rating": 5, "review_text": "Useful networking event"})
    check("Attendee posts review", status == 200)
    status, report = organizer.call("GET", "/api/reports/events")
    this_event = next((r for r in report.get("reports", []) if r["event_id"] == event_id), None)
    check("Live SQL aggregation report", status == 200 and this_event is not None and
          this_event["registrations"] == 2 and this_event["tickets_booked"] == 1 and
          this_event["checked_in"] == 1)
    status, search = person.call("GET", "/api/events?q=" + quote("' OR 1=1 --"))
    check("Parameterized search treats injection as text", status == 200 and
          not search.get("events"))
    status, social_platforms = person.call("GET", "/api/social-platforms")
    check("Social platforms loaded from DB", status == 200 and
          len(social_platforms.get("platforms", [])) >= 4)
    status, _ = person.call("GET", f"/api/users/{owner_id}")
    check("Profiles accessible to authenticated participants", status == 200)
    print(f"\n{len(PASS)} live API checks passed.")
    print(f"Created demonstration event: {event_id}. Data is preserved for pgAdmin screenshots.")


if __name__ == "__main__":
    import contextlib
    from io import StringIO

    class Tee:
        def __init__(self, *out):
            self.out = out
        def write(self, string):
            for stream in self.out:
                stream.write(string)
        def flush(self):
            for stream in self.out:
                stream.flush()

    try:
        with LOG.open("w", encoding="utf-8") as fp, contextlib.redirect_stdout(Tee(sys.stdout, fp)):
            run()
    except (URLError, AssertionError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print("No PASS claims beyond the checks already completed.", file=sys.stderr)
        sys.exit(1)
