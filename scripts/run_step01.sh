#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"
mkdir -p output/logs

if ! command -v psql >/dev/null 2>&1 || ! command -v createdb >/dev/null 2>&1; then
  echo 'PostgreSQL client tools not found. On macOS, try:' >&2
  echo 'export PATH="$(brew --prefix postgresql@18)/bin:$PATH"' >&2
  exit 1
fi

echo 'Checking database eventlink_db...'
if ! psql -X -qAt -v ON_ERROR_STOP=1 -d postgres -c \
  "SELECT 1 FROM pg_database WHERE datname = 'eventlink_db';" | grep -qx 1; then
  createdb eventlink_db
  echo 'Created eventlink_db.'
else
  echo 'eventlink_db already exists.'
fi

printf '\n=== APPLY SCHEMA (development only: replaces eventlink schema) ===\n'
psql -X -a -v ON_ERROR_STOP=1 -d eventlink_db -f database/schema.sql \
  2>&1 | tee output/logs/step01-schema-session.txt

printf '\n=== RUN CONSTRAINT CHECKS ===\n'
psql -X -a -v ON_ERROR_STOP=1 -d eventlink_db -f database/smoke_test.sql \
  2>&1 | tee output/logs/step01-smoke-test.txt

printf '\nDone. Real logs saved to output/logs/step01-schema-session.txt and output/logs/step01-smoke-test.txt\n'
