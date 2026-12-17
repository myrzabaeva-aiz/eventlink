#!/usr/bin/env python3
"""Read-only diagnostic for differences between EventLink source and restored schema.

Reads output/logs/step06-restore-db-name.txt created by run_step06.py.
Does not modify any database or file outside its own diagnostic log.
"""
import collections
import difflib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output' / 'logs'
RESTORE_FILE = OUT / 'step06-restore-db-name.txt'
SOURCE = 'eventlink_db'

CONSTRAINTS_SQL = """
SELECT json_build_object(
  'table', c.conrelid::regclass::text,
  'name', c.conname,
  'type', c.contype,
  'definition', pg_get_constraintdef(c.oid),
  'columns', (
    SELECT coalesce(json_agg(a.attname ORDER BY x.ord), '[]'::json)
    FROM unnest(c.conkey) WITH ORDINALITY AS x(attnum,ord)
    JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = x.attnum
  ),
  'ref_table', CASE WHEN c.confrelid = 0 THEN NULL ELSE c.confrelid::regclass::text END
)::text
FROM pg_constraint c
JOIN pg_namespace n ON n.oid = c.connamespace
WHERE n.nspname = 'eventlink'
ORDER BY c.conrelid::regclass::text, c.conname, c.contype;
"""
INDEXES_SQL = """
SELECT json_build_object(
  'table', tablename, 'name', indexname, 'definition', indexdef
)::text
FROM pg_indexes
WHERE schemaname='eventlink'
ORDER BY tablename, indexname;
"""


def read_rows(db, sql):
    p = subprocess.run(
        ['psql', '-X', '-qAt', '-v', 'ON_ERROR_STOP=1', '-d', db, '-c', sql],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(f'psql cannot read {db}: {p.stderr.strip()}')
    return [json.loads(line) for line in p.stdout.splitlines() if line.strip()]


def report(title, source_rows, restored_rows, *, indexes=False):
    lines = [f'\n=== {title} ===', f'source: {len(source_rows)}; restored: {len(restored_rows)}']
    key = lambda o: (o['table'], o['name'], o.get('type', ''))
    a, b = {key(o): o for o in source_rows}, {key(o): o for o in restored_rows}
    for k in sorted(set(a) - set(b)):
        lines.append(f'ONLY IN SOURCE: {k}: {a[k]}')
    for k in sorted(set(b) - set(a)):
        lines.append(f'ONLY IN RESTORE: {k}: {b[k]}')
    for k in sorted(set(a) & set(b)):
        if a[k] != b[k]:
            lines.append(f'DIFFERENT: {k}')
            for field in sorted(set(a[k]) | set(b[k])):
                if a[k].get(field) != b[k].get(field):
                    lines.append(f'  {field}: source={a[k].get(field)!r} restored={b[k].get(field)!r}')
    if a == b:
        lines.append('EXACT MATCH: all constraints/indexes have matching definitions and names.')
    else:
        # Isolate harmless auto-generated naming differences, if any.
        def semantic(o):
            fields = ['table', 'type', 'definition', 'columns', 'ref_table'] if not indexes else ['table', 'definition']
            return tuple(json.dumps(o.get(f), ensure_ascii=False, sort_keys=True) for f in fields)
        if collections.Counter(map(semantic, source_rows)) == collections.Counter(map(semantic, restored_rows)):
            lines.append('DETAIL: definitions match when constraint names are ignored.')
        else:
            lines.append('DETAIL: substantive definition differences may exist; inspect items above.')
    return lines


def main():
    if not RESTORE_FILE.exists():
        raise RuntimeError(f'Missing restore DB name file: {RESTORE_FILE}. Run Step 06 first.')
    restored_db = RESTORE_FILE.read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'eventlink_verify_\d{8}_\d{6}_\d{1,8}', restored_db):
        raise RuntimeError('Invalid restore database identifier; refusing to connect.')
    lines = [f'Read-only Step 06 diagnosis', f'Source: {SOURCE}', f'Restored: {restored_db}']
    for title, sql, indexes in [('Constraints', CONSTRAINTS_SQL, False), ('Indexes', INDEXES_SQL, True)]:
        sr = read_rows(SOURCE, sql)
        rr = read_rows(restored_db, sql)
        lines += report(title, sr, rr, indexes=indexes)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / 'step06-diagnostics.txt'
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))
    print(f'\nSaved diagnostics: {path}')
    print('No database records were changed.')

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'DIAGNOSTIC ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
