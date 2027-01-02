"""Optional same-PC Chrome metadata jobs. SQLite + Python 3.8 stdlib; no server.

Chrome's separately registered native host uses the same explicit Kodi profile.
Every job is one HTML request. The normal provider-check Budget owns the outer
four-request/twenty-second limit. No cookies or page HTML cross this boundary.
"""
import json
import contextlib
import os
import re
import sqlite3
import time
import uuid
from urllib.parse import urlsplit, parse_qsl


def approved(url):
    try:
        p = urlsplit(url)
        return (p.scheme == 'https' and p.hostname == 'uindex.org' and p.port in (None, 443)
                and not p.username and not p.password and not p.fragment
                and p.path in ('/', '/search.php', '/top.php')
                and not any(re.search(r'token|pass|secret|key|cookie|auth', key, re.I) for key, value in parse_qsl(p.query)))
    except (ValueError, TypeError):
        return False


def query_signature(url):
    parsed = urlsplit(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    for key in ('p', 'page', 'offset', 'start'):
        query.pop(key, None)
    query.setdefault('c', '0')
    query.setdefault('search', '')
    return (parsed.scheme, parsed.hostname, parsed.path, tuple(sorted(query.items())))


class Store:
    def __init__(self, profile):
        if not profile:
            raise ValueError('An explicit Kodi profile is required')
        folder = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')
        os.makedirs(folder, exist_ok=True)
        self.path = os.path.join(folder, 'chrome-metadata-jobs.sqlite3')
        with self.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,url TEXT NOT NULL,state TEXT NOT NULL,deadline REAL NOT NULL,permit_until REAL NOT NULL,result TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS client(id INTEGER PRIMARY KEY,seen REAL NOT NULL,ready INTEGER NOT NULL)')

    @contextlib.contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=1)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def ready(self, now=None):
        now = time.time() if now is None else now
        with self.db() as db:
            row = db.execute('SELECT * FROM client WHERE id=1').fetchone()
        return bool(row and row['ready'] and 0 <= now - row['seen'] <= 3)

    def submit(self, url, seconds, now=None):
        if not approved(url):
            raise ValueError('Unapproved browser target')
        now = time.time() if now is None else now
        job = uuid.uuid4().hex
        with self.db() as db:
            db.execute("UPDATE jobs SET state='expired' WHERE state IN ('pending','active') AND deadline<=?", (now,))
            if db.execute("SELECT COUNT(*) FROM jobs WHERE state IN ('pending','active')").fetchone()[0] >= 8:
                raise ValueError('Browser queue is full')
            db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,NULL)', (job, url, 'pending', now + min(20, max(.01, seconds)), now + 2))
            db.execute("DELETE FROM jobs WHERE state NOT IN ('pending','active') AND deadline<?", (now - 3600,))
        return job

    def touch(self, job, now=None):
        now = time.time() if now is None else now
        with self.db() as db:
            db.execute("UPDATE jobs SET permit_until=? WHERE id=? AND state IN ('pending','active') AND deadline>?", (now + 2, job, now))

    def cancel(self, job):
        with self.db() as db:
            db.execute("UPDATE jobs SET state='canceled',result=NULL WHERE id=? AND state IN ('pending','active')", (job,))

    def status(self, job):
        with self.db() as db:
            row = db.execute('SELECT state,result FROM jobs WHERE id=?', (job,)).fetchone()
        return dict(row) if row else {'state': 'missing', 'result': None}

    def poll(self, ready, active=None, now=None):
        now = time.time() if now is None else now
        with self.db() as db:
            db.execute('INSERT OR REPLACE INTO client VALUES(1,?,?)', (now, int(ready is True)))
            db.execute("UPDATE jobs SET state='expired' WHERE state IN ('pending','active') AND (deadline<=? OR permit_until<?)", (now, now))
            current = db.execute('SELECT state FROM jobs WHERE id=?', (str(active or ''),)).fetchone()
            if active:
                return {'active_state': current['state'] if current else 'missing', 'job': None}
            if not ready:
                return {'job': None}
            row = db.execute("SELECT * FROM jobs WHERE state='pending' ORDER BY deadline LIMIT 1").fetchone()
            if not row:
                return {'job': None}
            cursor = db.execute("UPDATE jobs SET state='active' WHERE id=? AND state='pending'", (row['id'],))
            if cursor.rowcount != 1:
                return {'job': None}
            return {'job': {'id': row['id'], 'url': row['url'], 'deadline': row['deadline']}}

    def allowed(self, job, now=None):
        now = time.time() if now is None else now
        with self.db() as db:
            row = db.execute('SELECT state,deadline,permit_until FROM jobs WHERE id=?', (job,)).fetchone()
        return bool(row and row['state'] == 'active' and row['deadline'] > now and row['permit_until'] >= now)

    def finish(self, job, value, now=None):
        now = time.time() if now is None else now
        if not self.allowed(job, now):
            return False
        raw = json.dumps(value, separators=(',', ':'))
        if len(raw.encode('utf-8')) > 2 * 1024 * 1024:
            raise ValueError('Browser result is too large')
        with self.db() as db:
            changed = db.execute("UPDATE jobs SET state='done',result=? WHERE id=? AND state='active' AND deadline>? AND permit_until>=?", (raw, job, now, now))
        return changed.rowcount == 1


def existing(profile):
    if not profile:
        return None
    filename = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', 'chrome-metadata-jobs.sqlite3')
    if not os.path.isfile(filename):
        return None
    try:
        store = Store(profile)
        return store if store.ready() else None
    except (OSError, sqlite3.Error):
        return None


def request(profile, url, seconds, cancel, permitted):
    store = existing(profile)
    if store is None:
        raise OSError('The Chrome metadata bridge is not connected')
    if cancel() or not permitted():
        import source_contract
        raise source_contract.Outcome(source_contract.CANCELED)
    job = store.submit(url, seconds)
    end = time.monotonic() + min(20, max(.01, seconds))
    try:
        while time.monotonic() < end:
            if cancel() or not permitted():
                import source_contract
                raise source_contract.Outcome(source_contract.CANCELED)
            store.touch(job)
            status = store.status(job)
            if status['state'] == 'done':
                return json.loads(status['result'])
            if status['state'] in ('expired', 'canceled', 'missing'):
                raise OSError('Chrome job ended without a usable response')
            time.sleep(.05)
        raise TimeoutError('Chrome metadata job timed out')
    finally:
        store.cancel(job)


def page_payload(value, url):
    """A single browser observation, validated through the existing import boundary."""
    import browser_page_results
    if not approved(url) or not isinstance(value, dict):
        raise ValueError('Invalid browser observation')
    query = dict(parse_qsl(urlsplit(url).query))
    rows = value.get('rows')
    if not isinstance(rows, list):
        raise ValueError('Invalid browser rows')
    payload = dict(value, version=2, kind='uindex-browser-scan',
        source_origin='https://uindex.org', source_path=urlsplit(url).path or '/',
        query={'search': query.get('search', '')}, page_cap=5, pages_read=1,
        pages=[{}], requests=0, count=len(rows), complete=False,
        more_available=bool(value.get('next_url')),
        stop_reason=value['state'] if value.get('state') in ('verification-needed', 'rate-limited') else 'page-cap')
    browser_page_results.validate(payload)
    return payload


def routed_fetch(profile, fallback, cancel=None, permitted=None):
    """One queued browser HTML request consumes one outer Budget.get call."""
    def fetch(url, seconds):
        if not approved(url) or existing(profile) is None:
            return fallback(url, seconds)
        import html
        import urllib.error
        import source_contract
        value = request(profile, url, seconds, cancel or (lambda: False), permitted or (lambda: True))
        status = value.get('http', 0)
        if status in (403, 429) or (isinstance(status, int) and status >= 400):
            retry = value.get('retry_after_seconds', 0)
            headers = {'Retry-After': str(retry)} if type(retry) is int and 0 < retry <= 86400 else {}
            raise urllib.error.HTTPError(url, status, 'Browser request refused', headers, None)
        if value.get('state') == 'verification-needed':
            raise source_contract.Outcome(source_contract.REFUSED)
        if value.get('state') not in ('readable', 'empty'):
            raise ValueError('Unrecognized browser page')
        import browser_page_results
        clean = browser_page_results.validate(page_payload(value, url))
        # Generated transport envelope, never raw website HTML or scripts.
        rows = []
        for row in clean['rows']:
            peers = str(row['seeders']) if row['seeders_known'] else ''
            rows.append('<tr><td><a class="uk-link" title="%s">%s</a><a href="magnet:?xt=urn:btih:%s">magnet</a></td><td class="c-seed">%s</td><td class="c-size">%.12f GB</td></tr>' %
                        (html.escape(row['name'], quote=True), html.escape(row['name']), row['torrent_hash'], peers, row['size'] / 1024 ** 3))
        return '<form id="searchform"></form><table><tbody>' + ''.join(rows) + '</tbody></table>'
    return fetch
