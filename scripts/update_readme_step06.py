#!/usr/bin/env python3
"""Append Step 06 documentation without clobbering existing README edits."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
readme = root / "README.md"
content = readme.read_text(encoding="utf-8")
start_marker = "<!-- EVENTLINK_STEP06_START -->"
end_marker = "<!-- EVENTLINK_STEP06_END -->"
section = f"""\n{start_marker}
## Step 06 — Verified PostgreSQL Backup & Restore

EventLink includes a non-destructive, repeatable backup and restore demonstration with `pg_dump -Fc`, `pg_restore`, a distinct verification database, row-count and MD5 checks across all 11 tables, and a `\\copy` CSV round trip. Actual PASS logs are generated on the student's machine; backup archives are ignored by Git.

**Guide:** [Step 06 — Backup & Restore](docs/step06-backup-restore.md) · **Script:** [`run_step06.sh`](scripts/run_step06.sh) · **Daily-backup example:** [`backup_daily.sh`](scripts/backup_daily.sh).

**Evidence:** [`output/screenshots/08-backup-restore/`](output/screenshots/08-backup-restore/) and local log files at `output/logs/step06-results.txt`, `output/logs/step06-session.txt`. **Backups themselves must never be pushed to a public repository.**
{end_marker}
"""
if start_marker in content:
    before, remainder = content.split(start_marker, 1)
    if end_marker not in remainder:
        raise RuntimeError("Step 06 section has no closing marker; refusing to overwrite README")
    _, after = remainder.split(end_marker, 1)
    content = before.rstrip() + "\n\n" + section.strip() + after
else:
    content = content.rstrip() + "\n\n" + section.strip() + "\n"

content = content.replace("**Planned Step 06**: CSV, pg_dump, pg_restore, verified restore (not implemented yet)",
                          "[`run_step06.sh`](scripts/run_step06.sh): CSV, pg_dump, pg_restore, checksums and verified restore")

# Existing README is backed up into an ignored folder, not the root of the repo.
backup = root / "output" / "backups" / "README.before-step06.md"
backup.parent.mkdir(parents=True, exist_ok=True)
backup.write_text(readme.read_text(encoding="utf-8"), encoding="utf-8")
readme.write_text(content, encoding="utf-8")
print("README updated with Step 06 (idempotent). Prior copy saved under output/backups/ (gitignored).")
