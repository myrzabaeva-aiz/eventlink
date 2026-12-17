#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if ! command -v python3 >/dev/null; then
  echo 'python3 not found. Install Python 3.11+ first.' >&2
  exit 1
fi
if [ ! -d .venv ]; then
  echo 'Creating local Python virtual environment .venv/'
  python3 -m venv .venv
fi
. .venv/bin/activate
python -m pip install -r requirements.txt
if [ ! -f .env ]; then
  cp .env.example .env
  python - <<'PY'
from pathlib import Path
import secrets
p=Path('.env')
s=p.read_text()
s=s.replace('FLASK_SECRET_KEY=\n', 'FLASK_SECRET_KEY='+secrets.token_urlsafe(48)+'\n')
p.write_text(s)
print('Created local .env with a random Flask session key. Never commit .env.')
PY
fi
printf '\nStarting EventLink backend at http://127.0.0.1:5000\n'
printf 'Press Control+C to stop. Open another terminal to run the API test.\n\n'
python -m backend.app
