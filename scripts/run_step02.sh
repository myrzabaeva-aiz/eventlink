#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"
mkdir -p output/logs

if ! command -v psql >/dev/null 2>&1; then
  echo 'psql not found. On Mac: export PATH="$(brew --prefix postgresql@18)/bin:$PATH"' >&2
  exit 1
fi

if ! psql -X -qAt -v ON_ERROR_STOP=1 -d postgres -c \
  "SELECT 1 FROM pg_database WHERE datname='eventlink_db';" | grep -qx 1; then
  echo 'eventlink_db does not exist. First run: bash scripts/run_step01.sh' >&2
  exit 1
fi
count=$(psql -X -qAt -v ON_ERROR_STOP=1 -d eventlink_db -c \
  "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='eventlink' AND table_type='BASE TABLE';")
if [ "$count" -ne 11 ]; then
  echo "Expected 11 EventLink tables but found $count. Run Step 01 first." >&2
  exit 1
fi

run_sql() {
  local file="$1" log="$2"
  printf '\n=== %s ===\n' "$file"
  psql -X -a -v ON_ERROR_STOP=1 -P pager=off -d eventlink_db -f "$file" 2>&1 | tee "$log"
}

run_sql database/seed.sql output/logs/step02-seed-session.txt
run_sql database/transactions.sql output/logs/step02-transactions-session.txt
run_sql database/queries.sql output/logs/step02-query-results.txt
run_sql database/transaction_tests.sql output/logs/step02-transaction-tests.txt

actual=$(grep -c 'NOTICE:.*PASS:' output/logs/step02-transaction-tests.txt || true)
if [ "$actual" -ne 10 ]; then
  echo "Unexpected PASS count $actual (expected 10). Check output/logs/step02-transaction-tests.txt" >&2
  exit 1
fi
printf '\nSUCCESS: 10/10 SQL transaction checks passed.\n'
echo 'Saved real PostgreSQL output in eventlink/output/.'
echo 'Step 02 is safe to rerun; Step 01 resets the schema and is destructive.'
