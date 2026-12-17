#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ ! -x .venv/bin/python ]]; then
  echo 'Missing .venv/bin/python. Run from the existing EventLink setup (do not rerun Step 01).' >&2
  exit 1
fi
printf 'EventLink Step 05 — running non-destructive security checks against localhost:5000\n'
printf 'Flask must already be running via scripts/run_step04.sh in a different terminal.\n\n'
exec .venv/bin/python scripts/test_step05.py
