#!/usr/bin/env python3
"""EventLink Step 06: safe, real PostgreSQL backup + full restore verification.

Uses the existing local PostgreSQL credentials (same as `psql -d eventlink_db`).
Never resets/drops/alters eventlink_db. Creates a uniquely named restore database.
"""
from __future__ import annotations

import csv
from datetime import datetime
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "output" / "logs"
BACKUPS = ROOT / "output" / "backups"
SOURCE = "eventlink_db"
EXPECTED_TABLES = 11
TABLE_NAME = re.compile(r"^[a-z_][a-z0-9_]*$")
SESSION = []
CHECKS = []
RESTORE = None


def write_session():
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / "step06-session.txt").write_text("\n".join(SESSION) + "\n", encoding="utf-8")


def note(message):
    print(message, flush=True)
    SESSION.append(message)
    write_session()


def run(args, *, input_text=None, capture=True, show=True):
    """Run a fixed argv sequence; never call a shell or interpolate user input."""
    note("$ " + shlex.join(str(x) for x in args))
    p = subprocess.run(
        list(map(str, args)), input=input_text, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        env=os.environ.copy(),
    )
    if p.stdout.strip():
        SESSION.append(p.stdout.rstrip())
        if show:
            print(p.stdout.rstrip(), flush=True)
    if p.stderr.strip():
        SESSION.append("STDERR: " + p.stderr.rstrip())
        if p.returncode or show:
            print(p.stderr.rstrip(), file=sys.stderr, flush=True)
    write_session()
    if p.returncode:
        raise RuntimeError(f"Command exited with status {p.returncode}: {args[0]}\n{p.stderr.strip()}")
    return p.stdout.strip()


def psql(dbname, sql, *, show=False):
    return run(["psql", "-X", "-A", "-t", "-v", "ON_ERROR_STOP=1", "-d", dbname, "-c", sql], show=show)


def check(label, condition, details=""):
    verdict = "PASS" if condition else "FAIL"
    line = f"{verdict} {label}" + (f": {details}" if details else "")
    CHECKS.append((verdict, label, details))
    note(line)
    if not condition:
        raise AssertionError(line)


def sql_fingerprint(dbname, tablename):
    # Table names come from information_schema and are verified against a strict allowlist.
    if not TABLE_NAME.fullmatch(tablename):
        raise ValueError("Unexpected table identifier from PostgreSQL")
    sql = (f"SELECT COUNT(*)::text || '|' || "
           f"md5(COALESCE(string_agg(to_jsonb(t)::text, E'\\n' "
           f"ORDER BY to_jsonb(t)::text), '')) "
           f"FROM eventlink.{tablename} AS t")
    value = psql(dbname, sql)
    match = re.fullmatch(r"(\d+)\|([0-9a-f]{32})", value)
    if not match:
        raise ValueError(f"Unexpected PostgreSQL summary for {tablename}: {value!r}")
    return int(match.group(1)), match.group(2)


# PostgreSQL can pretty-print the same VARCHAR/text-array CHECK expression in
# two equivalent ways after pg_dump/pg_restore. Normalize ONLY these precise
# syntactic forms; other constraint definitions must still match exactly.
_ENUM_SRC = re.compile(
    r"^CHECK \(\(\((\w+)\)::text = ANY \(\(ARRAY\[(.*)\]\)::text\[\]\)\)\)$"
)
_ENUM_DST = re.compile(
    r"^CHECK \(\(\((\w+)\)::text = ANY \(ARRAY\[(.*)\]\)\)\)$"
)
_ENUM_SRC_ITEM = re.compile(r"^'((?:''|[^'])*)'::character varying$")
_ENUM_DST_ITEM = re.compile(r"^\('((?:''|[^'])*)'::character varying\)::text$")


def canonical_constraint_definition(definition, kind):
    """Keep exact semantics; allow only known equivalent PostgreSQL casts."""
    if kind == "c":
        for pattern, item_pattern in ((_ENUM_SRC, _ENUM_SRC_ITEM),
                                      (_ENUM_DST, _ENUM_DST_ITEM)):
            m = pattern.fullmatch(definition)
            if not m:
                continue
            parts = m.group(2).split(", ")
            parsed = [item_pattern.fullmatch(part) for part in parts]
            if parts and all(parsed):
                return ("varchar_enum_check", m.group(1),
                        tuple(v.group(1) for v in parsed))
    return ("exact_definition", definition)


def canonical_constraint_rows(text_output):
    result = []
    for line in text_output.splitlines():
        # Included table, name and constraint type prevent false matches
        # between unrelated constraints with identical expressions.
        table, name, kind, definition = line.split("|", 3)
        result.append((table, name, kind,
                       canonical_constraint_definition(definition, kind)))
    return sorted(result)


def main():
    global RESTORE
    LOGS.mkdir(parents=True, exist_ok=True)
    BACKUPS.mkdir(parents=True, exist_ok=True)
    missing = [cmd for cmd in ("psql", "pg_dump", "pg_restore", "createdb") if not shutil.which(cmd)]
    if missing:
        raise RuntimeError("PostgreSQL commands missing from PATH: " + ", ".join(missing) +
                           ". On macOS run: export PATH=\"$(brew --prefix postgresql@18)/bin:$PATH\"")

    note("EventLink Step 06 — verified local PostgreSQL backup and restore")
    note("SOURCE DATABASE (never modified by this program): " + SOURCE)

    db = psql(SOURCE, "SELECT current_database()")
    check("Correct source database connected", db == SOURCE, db)

    tables = psql(SOURCE,
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema='eventlink' AND table_type='BASE TABLE' ORDER BY table_name"
    ).splitlines()
    check("EventLink relational schema available", len(tables) == EXPECTED_TABLES,
          f"{len(tables)} tables")
    check("No unexpected table identifiers", all(TABLE_NAME.fullmatch(t) for t in tables))

    # Sample data may be changing in a running web application. Ask the user not to edit
    # or create records during this very brief backup and verification window.
    source_before = {t: sql_fingerprint(SOURCE, t) for t in tables}
    check("Source data measured", len(source_before) == EXPECTED_TABLES,
          f"users={source_before['users'][0]}, events={source_before['events'][0]}")

    tag = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + str(os.getpid())
    BACKUP = BACKUPS / (f"eventlink_{tag}.dump")
    RESTORE = f"eventlink_verify_{tag}"
    if not re.fullmatch(r"eventlink_verify_[0-9]{8}_[0-9]{6}_[0-9]{1,8}", RESTORE):
        raise RuntimeError("Unsafe restore database name")

    run(["pg_dump", "-Fc", "--no-owner", "--no-acl", "--dbname", SOURCE, "--file", str(BACKUP)])
    check("Custom-format database backup created", BACKUP.is_file() and BACKUP.stat().st_size > 0,
          f"{BACKUP.name} ({BACKUP.stat().st_size:,} bytes)")

    catalog = run(["pg_restore", "--list", str(BACKUP)], show=False)
    (LOGS / "step06-archive-catalog.txt").write_text(catalog + "\n", encoding="utf-8")
    check("Archive catalog readable", "TABLE DATA" in catalog and "eventlink" in catalog)

    # Fresh, distinct database name; never uses --if-exists, and never issues DROP DATABASE.
    run(["createdb", "-T", "template0", RESTORE])
    (LOGS / "step06-restore-db-name.txt").write_text(RESTORE + "\n", encoding="utf-8")
    note("RESTORE DATABASE (created for inspection): " + RESTORE)
    run(["pg_restore", "--no-owner", "--no-acl", "--exit-on-error", "--dbname", RESTORE, str(BACKUP)], show=False)
    check("pg_restore completed without SQL errors", True, RESTORE)

    restored_tables = psql(RESTORE,
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema='eventlink' AND table_type='BASE TABLE' ORDER BY table_name"
    ).splitlines()
    check("All 11 tables restored", restored_tables == tables, f"{len(restored_tables)} tables")

    constraints_sql = (
        "SELECT c.conrelid::regclass::text || '|' || c.conname || '|' || "
        "c.contype::text || '|' || pg_get_constraintdef(c.oid) "
        "FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace "
        "WHERE n.nspname='eventlink' "
        "ORDER BY c.conrelid::regclass::text, c.conname, c.contype"
    )
    indexes_sql = (
        "SELECT indexname || '|' || indexdef FROM pg_indexes "
        "WHERE schemaname='eventlink' ORDER BY indexname"
    )
    source_constraints = canonical_constraint_rows(psql(SOURCE, constraints_sql))
    restored_constraints = canonical_constraint_rows(psql(RESTORE, constraints_sql))
    same_constraints = restored_constraints == source_constraints
    if not same_constraints:
        # Do not silently accept genuinely different constraints.
        only_src = [item for item in source_constraints if item not in restored_constraints]
        only_dst = [item for item in restored_constraints if item not in source_constraints]
        for item in only_src[:5]:
            note(f"CONSTRAINT ONLY IN SOURCE: {item}")
        for item in only_dst[:5]:
            note(f"CONSTRAINT ONLY IN RESTORE: {item}")
    check("Primary/foreign/check constraints restored", same_constraints,
          f"{len(source_constraints)} definitions; equivalent text-array CHECK casts normalized")
    source_indexes = psql(SOURCE, indexes_sql)
    restored_indexes = psql(RESTORE, indexes_sql)
    check("Indexes and unique keys restored", restored_indexes == source_indexes,
          f"{len(source_indexes.splitlines())} indexes")

    # Read source again: a concurrent app write would otherwise be mistaken for failed restore.
    source_after = {t: sql_fingerprint(SOURCE, t) for t in tables}
    if source_after != source_before:
        note("WARNING: Source database changed during this run; use a quiet period for exact comparison.")
        raise RuntimeError("Source data changed during the backup window. No source data was modified by this script. Re-run when the web app is idle.")

    for table in tables:
        restored = sql_fingerprint(RESTORE, table)
        check(f"Data preserved: eventlink.{table}", restored == source_before[table],
              f"rows={restored[0]}, md5={restored[1]}")

    # Export by psql's *client-side* CSV command (not server-side file access).
    exported = BACKUPS / f"eventlink_events_{tag}.csv"
    safe_path = str(exported).replace("'", "''")
    copy_sql = ("\\copy (SELECT event_id, title, event_status, capacity FROM eventlink.events "
                f"ORDER BY event_id) TO '{safe_path}' WITH (FORMAT csv, HEADER true)")
    run(["psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", SOURCE, "-c", copy_sql])
    with exported.open(newline="", encoding="utf-8") as stream:
        csv_rows = list(csv.DictReader(stream))
    check("Client-side CSV exported", len(csv_rows) == source_before["events"][0],
          f"{len(csv_rows)} event rows")

    # Import into a TEMP table of the RESTORE database, then roll it back. The verified
    # restored database remains pristine (and the original database is untouched).
    safe_import = str(exported).replace("'", "''")
    import_script = "\n".join([
        "\\set ON_ERROR_STOP on",
        "BEGIN;",
        "CREATE TEMP TABLE csv_import_check (event_id bigint, title text, event_status text, capacity integer) ON COMMIT DROP;",
        "\\copy csv_import_check (event_id,title,event_status,capacity) FROM '" + safe_import + "' WITH (FORMAT csv, HEADER true)",
        "SELECT CASE WHEN "
        "(SELECT COUNT(*) FROM csv_import_check)=(SELECT COUNT(*) FROM eventlink.events) "
        "AND NOT EXISTS (SELECT event_id,title,event_status,capacity FROM eventlink.events "
        "EXCEPT ALL SELECT event_id,title,event_status,capacity FROM csv_import_check) "
        "AND NOT EXISTS (SELECT event_id,title,event_status,capacity FROM csv_import_check "
        "EXCEPT ALL SELECT event_id,title,event_status,capacity FROM eventlink.events) "
        "THEN 'CSV_MATCH' ELSE 'CSV_MISMATCH' END;",
        "ROLLBACK;",
        ""
    ])
    csv_result = run(["psql", "-X", "-A", "-t", "-v", "ON_ERROR_STOP=1", "-d", RESTORE],
                     input_text=import_script)
    check("CSV import round trip matches original events", "CSV_MATCH" in csv_result and "CSV_MISMATCH" not in csv_result)

    check("Source data still intact", {t: sql_fingerprint(SOURCE, t) for t in tables} == source_before)

    note(f"SUCCESS: {len(CHECKS)} / {len(CHECKS)} checks passed")
    note("Original eventlink_db was NEVER dropped, reset, or modified by this script.")
    note("Demo restore database preserved for pgAdmin inspection: " + RESTORE)
    note("Backup .dump and CSV files are ignored by Git; do not upload actual user data.")


def finalize():
    LOGS.mkdir(parents=True, exist_ok=True)
    lines = [f"{v} {label}" + (f": {details}" if details else "") for v, label, details in CHECKS]
    passes = sum(v == "PASS" for v, _, _ in CHECKS)
    total = len(CHECKS)
    lines.append(f"{passes}/{total} checks passed" if passes == total else f"{passes}/{total} checks passed; inspect failures above")
    if RESTORE:
        lines.append("Restore database: " + RESTORE)
    (LOGS / "step06-results.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_session()


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        note(f"ERROR: {exc}")
        note("No destructive operation was issued against eventlink_db. Restore test databases are not automatically deleted.")
        sys.exit(1)
    finally:
        finalize()
