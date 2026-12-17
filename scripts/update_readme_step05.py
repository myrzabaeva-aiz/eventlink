#!/usr/bin/env python3
"""Idempotently append Step 05 section to existing README without replacing it.

Only edits README.md; first stores a local backup in output/logs/.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
readme = ROOT / 'README.md'
if not readme.is_file():
    raise SystemExit('README.md not found; run from the EventLink project root.')
text = readme.read_text(encoding='utf-8')
marker = '## Step 05 — Security & SQL Injection'
if marker in text:
    print('README already contains Step 05; nothing changed.')
    raise SystemExit(0)
section = '''## Step 05 — Security & SQL Injection

A nondestructive classroom security audit checks **CSRF, anonymous authorization,
parameterized event search, login injection resistance, HTTP security headers**
and PostgreSQL's behavior against a fixed SQL injection example using only a
synthetic, temporary table. No application records are changed.

Run with the existing Flask server running:

```bash
bash scripts/run_step05.sh
```

- [Step 05 security explanation and limitations](docs/step05-security.md)
- [SQL injection demonstration for pgAdmin](database/security_demo.sql)
- [Security check script](scripts/test_step05.py)
- Results after running: `output/logs/step05-security-tests.txt` and `output/security-report.html`.
- Evidence: `output/screenshots/07-security/sql-injection-test.png` and
  `output/screenshots/07-security/parameterized-search.png` (genuine captures only).

This **does not claim production security**. In particular, a PostgreSQL
superuser connection triggers a warning; least-privilege deployment and broader
authorization testing still need attention.

'''
anchor = '## Coursework coverage'
if anchor in text:
    text = text.replace(anchor, section + anchor, 1)
else:
    text = text.rstrip() + '\n\n' + section
backup = ROOT / 'output' / 'logs' / 'README.before-step05.md'
backup.parent.mkdir(parents=True, exist_ok=True)
backup.write_text(readme.read_text(encoding='utf-8'), encoding='utf-8')
readme.write_text(text, encoding='utf-8')
print('README.md updated with Step 05 section. Original backed up to output/logs/README.before-step05.md')
