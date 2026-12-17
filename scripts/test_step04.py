#!/usr/bin/env python3
"""Non-destructive HTTP smoke test for the real Step 04 frontend + Flask API.
Run after starting scripts/run_step04.sh. Does NOT insert/update/delete data.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
BASE=os.getenv('EVENTLINK_URL','http://127.0.0.1:5000').rstrip('/')
OUTPUT=ROOT/'output'/'logs'/'step04-ui-tests.txt'
PASSED=[]

def get(path, *, json_data=False):
    req=Request(BASE+path,headers={'Accept':'application/json' if json_data else 'text/html'})
    try:
        with urlopen(req,timeout=8) as r:
            raw=r.read()
            return r.status,json.loads(raw) if json_data else raw.decode('utf-8')
    except HTTPError as e:
        return e.code,json.loads(e.read()) if json_data else e.read().decode('utf-8','replace')

def check(label,ok,detail=''):
    if not ok:raise AssertionError('FAIL '+label+((': '+detail) if detail else ''))
    line='PASS '+label+((': '+detail) if detail else '')
    print(line,flush=True);PASSED.append(line)

def main():
    status,html=get('/')
    check('Frontend served from Flask',status==200 and '<title>EventLink' in html and 'id="content"' in html)
    status,js=get('/static/app.js')
    check('Interactive JavaScript loaded',status==200 and 'renderDiscover' in js and 'csrf_token' in js)
    status,css=get('/static/styles.css')
    check('Responsive stylesheet loaded',status==200 and '.event-card' in css and '@media' in css)
    status,health=get('/api/health',json_data=True)
    check('Connected to PostgreSQL',status==200 and health.get('status')=='ok' and health.get('tables')==11,
          'tables='+str(health.get('tables')))
    status,data=get('/api/events',json_data=True)
    check('Event directory fetched from database',status==200 and isinstance(data.get('events'),list),
          str(len(data.get('events',[])))+' events')
    status,data=get('/api/auth/me',json_data=True)
    check('Private profile requires sign-in',status==401)
    status,data=get('/api/my/registrations',json_data=True)
    check('My tickets requires sign-in',status==401)
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    OUTPUT.write_text('\n'.join(PASSED)+f'\n\n{len(PASSED)}/{len(PASSED)} checks passed. Read-only HTTP requests; no database records changed.\n')
    print(f'\n{len(PASSED)}/{len(PASSED)} checks passed. Saved to {OUTPUT.relative_to(ROOT)}')

if __name__=='__main__':
    try:main()
    except (HTTPError,URLError,AssertionError,TimeoutError,ValueError) as exc:
        print('FAIL:',exc)
        raise SystemExit(1)
