#!/usr/bin/env bash
# Optional daily backup helper, intentionally does NOT delete any old files.
# Use only in a trusted local environment with PostgreSQL tools on PATH.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p output/backups output/logs
STAMP="$(date +%Y%m%d_%H%M%S)_$$"
FILE="output/backups/eventlink_daily_${STAMP}.dump"
pg_dump -Fc --no-owner --no-acl --dbname=eventlink_db --file="$FILE"
pg_restore --list "$FILE" >/dev/null
printf 'PASS Daily custom backup created and catalog verified: %s\n' "$FILE" | tee -a output/logs/step06-daily-backups.txt
printf 'No automatic deletion of backup files is performed.\n'
