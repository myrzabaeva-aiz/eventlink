#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [ ! -f .env ]; then
  echo 'Missing .env: Step 03 must be configured first (do NOT rerun Step 01).' >&2
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo 'Missing .venv: install dependencies or run scripts/run_step03.sh once.' >&2
  exit 1
fi
printf '\nStarting the EventLink frontend + backend at http://127.0.0.1:5000\n'
printf 'Leave this terminal running. Press Control+C to stop.\n\n'
exec .venv/bin/python -m backend.app
