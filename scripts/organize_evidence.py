#!/usr/bin/env python3
"""Reorganize *existing* EventLink screenshots and local text logs (no database access).

Run from any directory: python3 scripts/organize_evidence.py
The script is idempotent. Existing destinations are never overwritten.
"""
from pathlib import Path
import hashlib
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
FILES = {
    # Already-captured images (if they exist on your Mac)
    "screenshots/01-event-reports.png": "screenshots/02-core-queries/event-reports.png",
    "screenshots/02-participant-directory.png": "screenshots/02-core-queries/participant-directory.png",
    "screenshots/03-transaction-checks.png": "screenshots/04-transactions/transaction-checks.png",
    "screenshots/04-api-test-results.png": "screenshots/05-backend/api-test-results.png",
    "screenshots/05-api-data-in-pgadmin.png": "screenshots/05-backend/api-data-in-pgadmin.png",
    # Genuine terminal logs from Steps 01–03
    "schema-session.txt": "logs/step01-schema-session.txt",
    "smoke-test.txt": "logs/step01-smoke-test.txt",
    "seed-session.txt": "logs/step02-seed-session.txt",
    "transactions-session.txt": "logs/step02-transactions-session.txt",
    "query-results.txt": "logs/step02-query-results.txt",
    "transaction-tests.txt": "logs/step02-transaction-tests.txt",
    "backend-tests.txt": "logs/step03-backend-tests.txt",
}
SCREENSHOT_FOLDERS = [
    "01-database-design", "02-core-queries", "03-advanced-queries",
    "03-indexes", "04-transactions", "05-backend", "06-interface", "07-security",
    "08-backup-restore", "09-demo-video",
]

def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()

def main():
    (OUT / "logs").mkdir(parents=True, exist_ok=True)
    for folder in SCREENSHOT_FOLDERS:
        (OUT / "screenshots" / folder).mkdir(parents=True, exist_ok=True)
    moved, already, absent, conflicts = 0, 0, 0, 0
    for old_name, new_name in FILES.items():
        src, dst = OUT / old_name, OUT / new_name
        if src.exists() and not src.is_file():
            print(f"CONFLICT: source is not a regular file: {src}")
            conflicts += 1
            continue
        if dst.exists():
            if src.is_file() and checksum(src) != checksum(dst):
                print(f"CONFLICT: both paths have DIFFERENT content; neither changed: {old_name}")
                conflicts += 1
            else:
                print(f"ALREADY: {new_name}")
                already += 1
            continue
        if not src.is_file():
            print(f"NOT CAPTURED YET: {old_name}")
            absent += 1
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        print(f"MOVED: output/{old_name} -> output/{new_name}")
        moved += 1
    # Source is the original ERD; copy it, don't move it away from docs.
    erd, erd_evidence = ROOT / "docs" / "er-diagram.png", OUT / "screenshots" / "01-database-design" / "er-diagram.png"
    if erd.is_file() and not erd_evidence.exists():
        shutil.copy2(erd, erd_evidence)
        print("COPIED: docs/er-diagram.png -> output/screenshots/01-database-design/er-diagram.png (generated ERD, not a pgAdmin screenshot)")
    elif erd_evidence.exists():
        print("ALREADY: output/screenshots/01-database-design/er-diagram.png")
    print(f"\nSummary: moved {moved}, already {already}, not captured {absent}, conflicts {conflicts}")
    print("No SQL was executed. Database records have not been touched.")
    if conflicts:
        print("Some destinations already have DIFFERENT files. Resolve manually; nothing was overwritten.")
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
