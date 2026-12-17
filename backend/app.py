"""EventLink Steps 03–04: Flask backend and real browser frontend.

Run from the project root with: python3 -m backend.app
No table data is hard-coded in API responses.
"""
from __future__ import annotations

import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from functools import wraps
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session
from psycopg.rows import dict_row
from werkzeug.security import check_password_hash, generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

app = Flask(__name__, template_folder=str(ROOT / "frontend" / "templates"),
            static_folder=str(ROOT / "frontend" / "static"), static_url_path="/static")
secret_key = os.environ.get("FLASK_SECRET_KEY", "").strip()
if len(secret_key) < 32:
    raise RuntimeError("Set FLASK_SECRET_KEY in .env (at least 32 characters). See README.")
app.config.update(
    SECRET_KEY=secret_key,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("FLASK_COOKIE_SECURE", "0") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=64 * 1024,
)


def connect():
    """Connection context handles COMMIT on success and ROLLBACK on exceptions."""
    kwargs = {"dbname": os.getenv("DB_NAME", "eventlink_db"), "row_factory": dict_row,
              "connect_timeout": 5}
    for env_name, pg_name in [("DB_HOST", "host"), ("DB_PORT", "port"),
                              ("DB_USER", "user"), ("DB_PASSWORD", "password")]:
        value = os.getenv(env_name, "").strip()
        if value:
            kwargs[pg_name] = value
    return psycopg.connect(**kwargs)


def fail(message, status=400):
    return jsonify({"error": message}), status


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def bounded_text(value, field, max_len, *, required=True):
    if not isinstance(value, str):
        if not required and value is None:
            return None
        raise ValueError(f"{field} must be a string")
    value = value.strip()
    if (required and not value) or len(value) > max_len:
        raise ValueError(f"{field} must contain 1–{max_len} characters")
    return value


def positive_id(value, field):
    try:
        integer = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a positive integer") from None
    if integer < 1 or isinstance(value, bool):
        raise ValueError(f"{field} must be a positive integer")
    return integer


def date_time(value, field):
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO 8601 date-time with a timezone")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"{field} must be an ISO 8601 date-time") from None
    if result.tzinfo is None:
        raise ValueError(f"{field} must contain a timezone (e.g. +06:00 or Z)")
    return result


def who():
    return session.get("user_id")


def login_required(func):
    @wraps(func)
    def wrapped(*args, **kwargs):
        if not who():
            return fail("Sign in required", 401)
        return func(*args, **kwargs)
    return wrapped


@app.before_request
def csrf_check():
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return None
    if request.path.startswith("/api/"):
        provided = request.headers.get("X-CSRF-Token", "")
        expected = session.get("_csrf", "")
        if not expected or not secrets.compare_digest(provided, expected):
            return fail("Invalid or missing CSRF token; GET /api/csrf first", 403)
    return None


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(ValueError)
def bad_input(exc):
    return fail(str(exc), 400)


@app.errorhandler(psycopg.Error)
def db_error(exc):
    if exc.sqlstate == "23505":
        return fail("This record already exists (unique constraint)", 409)
    if exc.sqlstate in ("23503", "23514", "23502"):
        return fail("Invalid value or database constraint violation", 400)
    if exc.sqlstate == "P0001":
        message = getattr(getattr(exc, "diag", None), "message_primary", "") or ""
        known_messages = {
            "Event not found", "Registration is closed for this event",
            "Booking is closed for this event", "A confirmed event registration is required",
            "Event is sold out", "Active registration not found",
        }
        return fail(message if message in known_messages else "Business rule rejected the operation", 409)
    app.logger.exception("PostgreSQL operation failed")
    return fail("Database operation failed", 500)


@app.get("/")
def home():
    """Serve the real Step 04 UI; the existing JSON API stays under /api/."""
    if request.accept_mimetypes.best == "application/json":
        return jsonify({"name": "EventLink API", "milestone": "Step 04 — Full-stack UI",
                        "hint": "GET /api/health"})
    return render_template("index.html")


@app.get("/api/health")
def health():
    with connect() as conn:
        row = conn.execute("SELECT current_database() AS database, "
                           "(SELECT COUNT(*) FROM information_schema.tables "
                           "WHERE table_schema='eventlink' AND table_type='BASE TABLE') AS tables").fetchone()
    return jsonify({"status": "ok", **row})


@app.get("/api/csrf")
def csrf():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return jsonify({"csrf_token": session["_csrf"]})


@app.post("/api/auth/register")
def signup():
    data = body()
    full_name = bounded_text(data.get("full_name"), "full_name", 120)
    email = bounded_text(data.get("email"), "email", 254).lower()
    password = data.get("password")
    if "@" not in email or email.startswith("@") or " " in email:
        raise ValueError("Enter a valid email address")
    if not isinstance(password, str) or not 10 <= len(password) <= 128:
        raise ValueError("Password must be 10–128 characters")
    password_hash = generate_password_hash(password, method="scrypt")
    with connect() as conn:
        row = conn.execute(
            "INSERT INTO eventlink.users (full_name, email, password_hash) "
            "VALUES (%s, %s, %s) RETURNING user_id, full_name, email",
            (full_name, email, password_hash),
        ).fetchone()
    session.clear()
    session["user_id"] = row["user_id"]
    session["_csrf"] = secrets.token_urlsafe(32)
    session.permanent = True
    return jsonify({"user": row, "csrf_token": session["_csrf"]}), 201


@app.post("/api/auth/login")
def signin():
    data = body()
    email = bounded_text(data.get("email"), "email", 254).lower()
    password = data.get("password")
    if not isinstance(password, str):
        raise ValueError("password must be a string")
    with connect() as conn:
        record = conn.execute(
            "SELECT user_id, full_name, email, password_hash FROM eventlink.users "
            "WHERE lower(email) = %s", (email,),
        ).fetchone()
    if not record or not check_password_hash(record["password_hash"], password):
        return fail("Incorrect email or password", 401)
    session.clear()
    session["user_id"] = record["user_id"]
    session["_csrf"] = secrets.token_urlsafe(32)
    session.permanent = True
    return jsonify({"user": {k: record[k] for k in ("user_id", "full_name", "email")},
                    "csrf_token": session["_csrf"]})


@app.post("/api/auth/logout")
@login_required
def signout():
    session.clear()
    return jsonify({"message": "Signed out"})


@app.get("/api/auth/me")
@login_required
def me():
    with connect() as conn:
        record = conn.execute("SELECT user_id, full_name, email, university, bio, created_at "
                              "FROM eventlink.users WHERE user_id=%s", (who(),)).fetchone()
    if record is None:
        session.clear()
        return fail("Account no longer exists", 401)
    return jsonify({"user": record})


@app.patch("/api/profile")
@login_required
def edit_profile():
    data = body()
    allowed = {"full_name": 120, "university": 150, "bio": 1500}
    if not data or any(k not in allowed for k in data):
        raise ValueError("Allowed fields: full_name, university, bio")
    values = {}
    for key, value in data.items():
        values[key] = bounded_text(value, key, allowed[key], required=(key == "full_name"))
    # Identifiers are from the fixed allowlist, never concatenated from user input.
    assignments = ", ".join(f"{key}=%s" for key in values)
    with connect() as conn:
        record = conn.execute(
            f"UPDATE eventlink.users SET {assignments} WHERE user_id=%s "
            "RETURNING user_id, full_name, university, bio",
            (*values.values(), who()),
        ).fetchone()
    return jsonify({"profile": record})


@app.get("/api/my/registrations")
@login_required
def my_registrations():
    """Provide the actual member's events and tickets for the browser UI."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT r.registration_id, r.event_id, r.status, r.registered_at, "
            "e.title, e.venue, e.starts_at, e.event_status, e.ticket_price, "
            "t.ticket_id, t.ticket_code, t.status AS ticket_status, "
            "(a.attendance_id IS NOT NULL) AS checked_in "
            "FROM eventlink.event_registrations r "
            "JOIN eventlink.events e ON e.event_id=r.event_id "
            "LEFT JOIN eventlink.tickets t ON t.registration_id=r.registration_id "
            "LEFT JOIN eventlink.attendance a ON a.registration_id=r.registration_id "
            "WHERE r.user_id=%s ORDER BY e.starts_at DESC, r.registration_id DESC",
            (who(),),
        ).fetchall()
    return jsonify({"registrations": rows})


@app.get("/api/social-platforms")
def social_platforms():
    with connect() as conn:
        rows = conn.execute("SELECT platform_id, platform_name FROM eventlink.social_platforms "
                            "ORDER BY platform_name").fetchall()
    return jsonify({"platforms": rows})


@app.put("/api/profile/social-accounts")
@login_required
def set_social_account():
    data = body()
    platform = positive_id(data.get("platform_id"), "platform_id")
    url = bounded_text(data.get("profile_url"), "profile_url", 600)
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Use a valid HTTPS profile URL")
    visibility = data.get("visibility", "public")
    if visibility not in ("public", "connections", "private"):
        raise ValueError("Invalid visibility setting")
    with connect() as conn:
        exists = conn.execute("SELECT 1 FROM eventlink.social_platforms WHERE platform_id=%s",
                              (platform,)).fetchone()
        if not exists:
            raise ValueError("Unknown social platform")
        record = conn.execute(
            "INSERT INTO eventlink.social_accounts "
            "(user_id, platform_id, profile_url, visibility) VALUES (%s,%s,%s,%s) "
            "ON CONFLICT (user_id, platform_id) DO UPDATE "
            "SET profile_url=EXCLUDED.profile_url, visibility=EXCLUDED.visibility "
            "RETURNING social_account_id, platform_id, profile_url, visibility",
            (who(), platform, url, visibility),
        ).fetchone()
    return jsonify({"social_account": record})


@app.get("/api/users/<int:user_id>")
@login_required
def user_profile(user_id):
    with connect() as conn:
        person = conn.execute("SELECT user_id, full_name, university, bio "
                              "FROM eventlink.users WHERE user_id=%s", (user_id,)).fetchone()
        if not person:
            return fail("User not found", 404)
        connected = conn.execute(
            "SELECT 1 FROM eventlink.contacts WHERE status='accepted' AND "
            "((requester_id=%s AND addressee_id=%s) OR "
            " (requester_id=%s AND addressee_id=%s))",
            (who(), user_id, user_id, who()),
        ).fetchone() is not None
        visibility = ("public", "connections", "private") if user_id == who() else (
            ("public", "connections") if connected else ("public",))
        rows = conn.execute(
            "SELECT p.platform_name, a.profile_url, a.visibility "
            "FROM eventlink.social_accounts a JOIN eventlink.social_platforms p "
            "ON p.platform_id=a.platform_id WHERE a.user_id=%s "
            "AND a.visibility = ANY(%s) ORDER BY p.platform_name",
            (user_id, list(visibility)),
        ).fetchall()
    return jsonify({"profile": person, "social_accounts": rows,
                    "is_connection": connected})


@app.get("/api/events")
def list_events():
    phrase = bounded_text(request.args.get("q", ""), "q", 100, required=False) or ""
    with connect() as conn:
        rows = conn.execute(
            "SELECT e.event_id, e.organizer_id, e.title, e.description, e.venue, e.starts_at, e.ends_at, "
            "e.capacity, e.ticket_price, e.event_status, u.full_name AS organizer, "
            "(SELECT COUNT(*) FROM eventlink.event_registrations r "
            " WHERE r.event_id=e.event_id AND r.status='confirmed') AS registrations, "
            "(SELECT COUNT(*) FROM eventlink.tickets t JOIN eventlink.event_registrations r "
            " ON r.registration_id=t.registration_id WHERE r.event_id=e.event_id "
            " AND t.status='booked' AND r.status='confirmed') AS tickets_booked "
            "FROM eventlink.events e JOIN eventlink.users u ON u.user_id=e.organizer_id "
            "WHERE (e.event_status IN ('published','completed') OR e.organizer_id=%s) "
            "AND e.title ILIKE %s ORDER BY e.starts_at, e.event_id LIMIT 100",
            (who() or -1, f"%{phrase}%"),
        ).fetchall()
    return jsonify({"events": rows})


def event_visible(conn, event_id):
    record = conn.execute(
        "SELECT e.*, u.full_name AS organizer FROM eventlink.events e "
        "JOIN eventlink.users u ON u.user_id=e.organizer_id "
        "WHERE e.event_id=%s AND (e.event_status IN ('published','completed') OR e.organizer_id=%s)",
        (event_id, who() or -1),
    ).fetchone()
    return record


@app.get("/api/events/<int:event_id>")
def get_event(event_id):
    with connect() as conn:
        record = event_visible(conn, event_id)
        if record is None:
            return fail("Event not found", 404)
        sessions = conn.execute("SELECT session_id, session_title, room, starts_at, ends_at "
                                "FROM eventlink.event_sessions WHERE event_id=%s "
                                "ORDER BY starts_at", (event_id,)).fetchall()
    return jsonify({"event": record, "sessions": sessions})


@app.post("/api/events")
@login_required
def create_event():
    data = body()
    title = bounded_text(data.get("title"), "title", 180)
    description = bounded_text(data.get("description"), "description", 3000, required=False)
    venue = bounded_text(data.get("venue"), "venue", 180, required=False)
    start = date_time(data.get("starts_at"), "starts_at")
    end = date_time(data.get("ends_at"), "ends_at")
    if end <= start or start <= datetime.now(timezone.utc):
        raise ValueError("Event must start in the future and end after it starts")
    capacity = positive_id(data.get("capacity"), "capacity")
    if capacity > 100000:
        raise ValueError("Capacity exceeds demo limit")
    try:
        price = Decimal(str(data.get("ticket_price", "0")))
    except (ValueError, TypeError, ArithmeticError):
        raise ValueError("ticket_price must be numeric") from None
    if not price.is_finite() or price < 0 or price > 99999999:
        raise ValueError("Invalid ticket price")
    status = data.get("event_status", "published")
    if status not in ("draft", "published"):
        raise ValueError("New events must be draft or published")
    with connect() as conn:
        row = conn.execute(
            "INSERT INTO eventlink.events "
            "(organizer_id, title, description, venue, starts_at, ends_at, capacity, ticket_price, event_status) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "RETURNING event_id, title, capacity, starts_at, event_status",
            (who(), title, description, venue, start, end, capacity, price, status),
        ).fetchone()
    return jsonify({"event": row}), 201


@app.patch("/api/events/<int:event_id>")
@login_required
def update_event(event_id):
    data = body()
    allowed = {"title", "description", "venue", "capacity", "event_status"}
    if not data or any(k not in allowed for k in data):
        raise ValueError("Allowed fields: title, description, venue, capacity, event_status")
    if "title" in data:
        data["title"] = bounded_text(data["title"], "title", 180)
    for key, size in [("description", 3000), ("venue", 180)]:
        if key in data:
            data[key] = bounded_text(data[key], key, size, required=False)
    if "capacity" in data:
        data["capacity"] = positive_id(data["capacity"], "capacity")
    if "event_status" in data and data["event_status"] not in (
            "draft", "published", "cancelled", "completed"):
        raise ValueError("Invalid event status")
    with connect() as conn:
        owner = conn.execute("SELECT organizer_id FROM eventlink.events WHERE event_id=%s FOR UPDATE",
                             (event_id,)).fetchone()
        if not owner:
            return fail("Event not found", 404)
        if owner["organizer_id"] != who():
            return fail("Only the event organizer may edit this event", 403)
        if "capacity" in data:
            booked = conn.execute(
                "SELECT COUNT(*) AS total FROM eventlink.tickets t "
                "JOIN eventlink.event_registrations r USING(registration_id) "
                "WHERE r.event_id=%s AND r.status='confirmed' AND t.status='booked'",
                (event_id,),
            ).fetchone()["total"]
            if data["capacity"] < booked:
                return fail("Capacity cannot be smaller than the booked ticket count", 409)
        # Column names here are checked against the constant allowlist above.
        assignments = ", ".join(f"{field}=%s" for field in data)
        row = conn.execute(
            f"UPDATE eventlink.events SET {assignments} WHERE event_id=%s "
            "RETURNING event_id, title, capacity, event_status",
            (*data.values(), event_id),
        ).fetchone()
    return jsonify({"event": row})


@app.post("/api/events/<int:event_id>/sessions")
@login_required
def create_session(event_id):
    data = body()
    name = bounded_text(data.get("session_title"), "session_title", 180)
    room = bounded_text(data.get("room"), "room", 100, required=False)
    start = date_time(data.get("starts_at"), "starts_at")
    end = date_time(data.get("ends_at"), "ends_at")
    with connect() as conn:
        event = conn.execute("SELECT organizer_id, starts_at, ends_at "
                             "FROM eventlink.events WHERE event_id=%s", (event_id,)).fetchone()
        if not event:
            return fail("Event not found", 404)
        if event["organizer_id"] != who():
            return fail("Only the event organizer can edit the schedule", 403)
        if start < event["starts_at"] or end > event["ends_at"] or end <= start:
            raise ValueError("Session must fit inside the event schedule")
        row = conn.execute(
            "INSERT INTO eventlink.event_sessions "
            "(event_id, session_title, room, starts_at, ends_at) VALUES (%s,%s,%s,%s,%s) "
            "RETURNING session_id, session_title, starts_at, ends_at",
            (event_id, name, room, start, end),
        ).fetchone()
    return jsonify({"session": row}), 201


@app.post("/api/events/<int:event_id>/registrations")
@login_required
def register_event(event_id):
    with connect() as conn:
        row = conn.execute("SELECT eventlink.register_for_event(%s,%s) AS registration_id",
                           (who(), event_id)).fetchone()
    return jsonify(row), 200  # intentionally idempotent


@app.post("/api/events/<int:event_id>/tickets")
@login_required
def book_event_ticket(event_id):
    with connect() as conn:
        row = conn.execute("SELECT eventlink.book_ticket(%s,%s) AS ticket_id",
                           (who(), event_id)).fetchone()
    return jsonify(row), 201


@app.delete("/api/events/<int:event_id>/registrations/me")
@login_required
def cancel_my_registration(event_id):
    with connect() as conn:
        row = conn.execute("SELECT eventlink.cancel_registration(%s,%s) AS registration_id",
                           (who(), event_id)).fetchone()
    return jsonify({"cancelled": True, **row})


@app.get("/api/events/<int:event_id>/participants")
@login_required
def participants(event_id):
    with connect() as conn:
        event = conn.execute("SELECT organizer_id FROM eventlink.events WHERE event_id=%s",
                             (event_id,)).fetchone()
        if not event:
            return fail("Event not found", 404)
        is_registered = conn.execute(
            "SELECT 1 FROM eventlink.event_registrations WHERE event_id=%s "
            "AND user_id=%s AND status='confirmed'", (event_id, who()),
        ).fetchone()
        if event["organizer_id"] != who() and not is_registered:
            return fail("Only organizers and registered participants can see the directory", 403)
        rows = conn.execute(
            "SELECT u.user_id, u.full_name, u.university, r.registration_id, r.registered_at, "
            "t.status AS ticket_status FROM eventlink.event_registrations r "
            "JOIN eventlink.users u ON u.user_id=r.user_id "
            "LEFT JOIN eventlink.tickets t ON t.registration_id=r.registration_id "
            "WHERE r.event_id=%s AND r.status='confirmed' "
            "ORDER BY u.full_name, u.user_id", (event_id,),
        ).fetchall()
    return jsonify({"participants": rows})


@app.post("/api/contacts")
@login_required
def request_contact():
    data = body()
    other = positive_id(data.get("user_id"), "user_id")
    if other == who():
        raise ValueError("You cannot add yourself as a contact")
    with connect() as conn:
        if not conn.execute("SELECT 1 FROM eventlink.users WHERE user_id=%s", (other,)).fetchone():
            return fail("User not found", 404)
        record = conn.execute(
            "INSERT INTO eventlink.contacts(requester_id,addressee_id) "
            "VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING contact_id,status",
            (who(), other),
        ).fetchone()
        if record is None:
            return fail("A contact request already exists for these users", 409)
    return jsonify({"contact": record}), 201


@app.get("/api/contacts")
@login_required
def list_contacts():
    with connect() as conn:
        records = conn.execute(
            "SELECT c.contact_id,c.requester_id,c.addressee_id,c.status, "
            "u.user_id AS other_user_id,u.full_name AS other_name "
            "FROM eventlink.contacts c JOIN eventlink.users u "
            "ON u.user_id=(CASE WHEN c.requester_id=%s THEN c.addressee_id ELSE c.requester_id END) "
            "WHERE c.requester_id=%s OR c.addressee_id=%s ORDER BY c.requested_at DESC",
            (who(), who(), who()),
        ).fetchall()
    return jsonify({"contacts": records})


@app.post("/api/contacts/<int:contact_id>/<action>")
@login_required
def respond_contact(contact_id, action):
    if action not in ("accept", "decline"):
        return fail("Unknown contact action", 404)
    new_status = "accepted" if action == "accept" else "declined"
    with connect() as conn:
        row = conn.execute(
            "UPDATE eventlink.contacts SET status=%s, responded_at=NOW() "
            "WHERE contact_id=%s AND addressee_id=%s AND status='pending' "
            "RETURNING contact_id,status",
            (new_status, contact_id, who()),
        ).fetchone()
        if not row:
            return fail("Request is missing, already answered, or not addressed to you", 403)
    return jsonify({"contact": row})


def accepted_connection(conn, first, second):
    return conn.execute(
        "SELECT 1 FROM eventlink.contacts WHERE status='accepted' "
        "AND ((requester_id=%s AND addressee_id=%s) "
        "OR (requester_id=%s AND addressee_id=%s))",
        (first, second, second, first),
    ).fetchone() is not None


@app.post("/api/messages")
@login_required
def send_message():
    data = body()
    recipient = positive_id(data.get("recipient_id"), "recipient_id")
    message = bounded_text(data.get("message_body"), "message_body", 2000)
    if recipient == who():
        raise ValueError("You cannot message yourself")
    with connect() as conn:
        if not accepted_connection(conn, who(), recipient):
            return fail("Messaging is available between accepted contacts only", 403)
        row = conn.execute(
            "INSERT INTO eventlink.messages(sender_id,recipient_id,message_body) "
            "VALUES (%s,%s,%s) RETURNING message_id,sender_id,recipient_id,message_body,sent_at",
            (who(), recipient, message),
        ).fetchone()
    return jsonify({"message": row}), 201


@app.get("/api/messages/<int:other_id>")
@login_required
def conversation(other_id):
    with connect() as conn:
        if not accepted_connection(conn, who(), other_id):
            return fail("Conversation is available between accepted contacts only", 403)
        records = conn.execute(
            "SELECT message_id,sender_id,recipient_id,message_body,sent_at,read_at "
            "FROM eventlink.messages WHERE "
            "(sender_id=%s AND recipient_id=%s) OR (sender_id=%s AND recipient_id=%s) "
            "ORDER BY sent_at,message_id LIMIT 200",
            (who(), other_id, other_id, who()),
        ).fetchall()
    return jsonify({"messages": records})


@app.post("/api/events/<int:event_id>/attendance")
@login_required
def mark_attendance(event_id):
    registration_id = positive_id(body().get("registration_id"), "registration_id")
    with connect() as conn:
        owner = conn.execute("SELECT organizer_id FROM eventlink.events WHERE event_id=%s",
                             (event_id,)).fetchone()
        if not owner:
            return fail("Event not found", 404)
        if owner["organizer_id"] != who():
            return fail("Only the organizer can check in participants", 403)
        row = conn.execute(
            "INSERT INTO eventlink.attendance(registration_id,checked_in_by) "
            "SELECT registration_id,%s FROM eventlink.event_registrations "
            "WHERE registration_id=%s AND event_id=%s AND status='confirmed' "
            "ON CONFLICT (registration_id) DO NOTHING RETURNING attendance_id",
            (who(), registration_id, event_id),
        ).fetchone()
        if not row:
            return fail("Unknown registration or already checked in", 409)
    return jsonify({"attendance": row}), 201


@app.get("/api/events/<int:event_id>/reviews")
def list_reviews(event_id):
    with connect() as conn:
        event = event_visible(conn, event_id)
        if not event:
            return fail("Event not found", 404)
        rows = conn.execute(
            "SELECT u.full_name, v.rating, v.review_text, v.created_at "
            "FROM eventlink.event_reviews v JOIN eventlink.event_registrations r "
            "ON r.registration_id=v.registration_id JOIN eventlink.users u ON u.user_id=r.user_id "
            "WHERE r.event_id=%s ORDER BY v.created_at DESC", (event_id,),
        ).fetchall()
    return jsonify({"reviews": rows})


@app.post("/api/events/<int:event_id>/reviews")
@login_required
def review_event(event_id):
    data = body()
    rating = positive_id(data.get("rating"), "rating")
    if rating > 5:
        raise ValueError("rating must be between 1 and 5")
    review = bounded_text(data.get("review_text"), "review_text", 1500, required=False)
    with connect() as conn:
        found = conn.execute(
            "SELECT r.registration_id FROM eventlink.event_registrations r "
            "JOIN eventlink.events e ON e.event_id=r.event_id "
            "WHERE r.event_id=%s AND r.user_id=%s AND r.status='confirmed' "
            "AND e.event_status='completed'", (event_id, who()),
        ).fetchone()
        if not found:
            return fail("Reviews require a confirmed registration for a completed event", 403)
        row = conn.execute(
            "INSERT INTO eventlink.event_reviews(registration_id,rating,review_text) "
            "VALUES (%s,%s,%s) ON CONFLICT (registration_id) DO UPDATE "
            "SET rating=EXCLUDED.rating,review_text=EXCLUDED.review_text,created_at=NOW() "
            "RETURNING review_id,rating,review_text",
            (found["registration_id"], rating, review),
        ).fetchone()
    return jsonify({"review": row})


@app.get("/api/reports/events")
@login_required
def organizer_reports():
    with connect() as conn:
        rows = conn.execute(
            "SELECT e.event_id,e.title,e.capacity,COUNT(DISTINCT r.registration_id) "
            "FILTER (WHERE r.status='confirmed') AS registrations, "
            "COUNT(DISTINCT t.ticket_id) FILTER (WHERE r.status='confirmed' AND t.status='booked') "
            "AS tickets_booked, COUNT(DISTINCT a.attendance_id) AS checked_in, "
            "ROUND(AVG(v.rating),2) AS average_rating "
            "FROM eventlink.events e "
            "LEFT JOIN eventlink.event_registrations r ON r.event_id=e.event_id "
            "LEFT JOIN eventlink.tickets t ON t.registration_id=r.registration_id "
            "LEFT JOIN eventlink.attendance a ON a.registration_id=r.registration_id "
            "LEFT JOIN eventlink.event_reviews v ON v.registration_id=r.registration_id "
            "WHERE e.organizer_id=%s GROUP BY e.event_id,e.title,e.capacity "
            "ORDER BY e.event_id DESC",
            (who(),),
        ).fetchall()
    return jsonify({"reports": rows})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("FLASK_PORT", "5000")), debug=False)
