"""Portable torrent metadata union, Python 3.8 stdlib. No network or credentials.

Shares browser_catalog's SQLite file; the portable JSON is a mergeable snapshot,
not a live availability report. Hashes rebuild bare magnets on the receiving host.
"""
import base64
import json
import math
import os
import queue
import re
import sqlite3
import tempfile
import threading
import time

import browser_catalog
import file_lock

KIND = 'kodi-shared-link-catalog'
VERSION = 1
MAX_ROWS = 100000
MAX_BYTES = 64 * 1024 * 1024
_PENDING = queue.Queue(maxsize=8)
_WORKER = None
_WORKER_LOCK = threading.Lock()


def digest(value):
    value = str(value or '').strip()
    if re.fullmatch(r'[A-Za-z2-7]{32}', value):
        value = base64.b32decode(value.upper()).hex()
    value = value.lower()
    return value if re.fullmatch(r'[0-9a-f]{40}', value) and value != '0' * 40 else ''


def source_id(value):
    value = str(value or '').strip().lower()
    return value if re.fullmatch(r'[a-z0-9][a-z0-9._-]{0,63}', value) else ''


def _number(value, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError('Invalid metadata number')
    try:
        valid = math.isfinite(value) and 0 <= value <= maximum
    except OverflowError:
        valid = False
    if not valid:
        raise ValueError('Invalid metadata number')
    return float(value)


def _name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 2048 or any(ord(c) < 32 for c in value):
        raise ValueError('Invalid release name')
    return value.strip()


def _open(profile):
    db = browser_catalog.connect(profile)
    try:
        db.execute('CREATE TABLE IF NOT EXISTS catalogue_sources (hash TEXT NOT NULL, source TEXT NOT NULL, first_seen REAL NOT NULL, last_seen REAL NOT NULL, PRIMARY KEY(hash,source))')
        db.execute('CREATE TABLE IF NOT EXISTS catalogue_aliases (hash TEXT NOT NULL, name TEXT NOT NULL, normalized_name TEXT NOT NULL, PRIMARY KEY(hash,name))')
        return db
    except Exception:
        db.close()
        raise


def _clean(row, now):
    if not isinstance(row, dict) or not digest(row.get('torrent_hash')):
        raise ValueError('Invalid torrent hash')
    first = _number(row.get('first_seen'), now + 60)
    last = _number(row.get('last_seen'), now + 60)
    if first > last:
        raise ValueError('Reversed observation dates')
    sources = row.get('sources')
    if not isinstance(sources, list) or not 1 <= len(sources) <= 64:
        raise ValueError('Missing source provenance')
    clean_sources = []
    for source in sources:
        if not isinstance(source, dict) or not source_id(source.get('id')):
            raise ValueError('Invalid source provenance')
        began = _number(source.get('first_seen'), now + 60)
        ended = _number(source.get('last_seen'), now + 60)
        if not first <= began <= ended <= last:
            raise ValueError('Invalid source observation dates')
        clean_sources.append({'id': source_id(source['id']), 'first_seen': began, 'last_seen': ended})
    aliases = row.get('aliases', [])
    if not isinstance(aliases, list) or len(aliases) > 8:
        raise ValueError('Too many release aliases')
    return {'torrent_hash': digest(row['torrent_hash']), 'name': _name(row.get('name')),
            'size': _number(row.get('size', 0), 2 ** 63 - 1), 'first_seen': first, 'last_seen': last,
            'sources': clean_sources, 'aliases': [_name(name) for name in aliases]}


def merge(profile, payload, now=None, cancel=None):
    """Validate then transactionally union a snapshot; cancel rolls back all rows.

    Imported dates and provider labels are unverified metadata, never fresh checks.
    Unknown extra fields are dropped, including cached/seeders/URLs/headers.
    """
    now = time.time() if now is None else now
    if not isinstance(payload, dict) or payload.get('kind') != KIND or type(payload.get('version')) is not int or payload['version'] != VERSION:
        raise ValueError('Unsupported shared catalogue')
    rows = payload.get('rows')
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError('Too many catalogue rows')
    clean = []
    for row in rows:
        if cancel and cancel():
            return {'canceled': True, 'added': 0}
        clean.append(_clean(row, now))
    db = _open(profile)
    added = updated = 0
    try:
        with db:
            total = db.execute('SELECT COUNT(*) FROM observed').fetchone()[0]
            for row in clean:
                if cancel and cancel():
                    db.rollback()
                    return {'canceled': True, 'added': 0}
                key = row['torrent_hash']
                old = db.execute('SELECT * FROM observed WHERE hash=?', (key,)).fetchone()
                normalized = ' '.join(re.findall(r'\w+', row['name'].casefold()))
                if old is None:
                    if total >= MAX_ROWS:
                        raise ValueError('Catalogue capacity reached; existing records retained')
                    db.execute('INSERT INTO observed VALUES(?,?,?,?,?,?,?,?)',
                               (key, row['name'], normalized, row['first_seen'], row['last_seen'], 0, 0, row['size']))
                    added += 1
                    total += 1
                else:
                    # A foreign snapshot must never refresh old peer evidence.
                    newer = row['last_seen'] > old['last_seen']
                    if (row['last_seen'], row['name'], row['size']) > (old['last_seen'], old['name'], old['size']):
                        db.execute('UPDATE observed SET name=?,normalized_name=?,last_seen=?,seeders=0,seeders_known=0,size=? WHERE hash=?',
                                   (row['name'], normalized, row['last_seen'], row['size'], key))
                        if not newer:
                            db.execute('UPDATE observed SET seeders=?,seeders_known=? WHERE hash=?', (old['seeders'], old['seeders_known'], key))
                    db.execute('UPDATE observed SET first_seen=MIN(first_seen,?) WHERE hash=?', (row['first_seen'], key))
                    updated += 1
                names = row['aliases'] + [row['name']] + ([old['name']] if old else [])
                for name in names:
                    db.execute('INSERT OR IGNORE INTO catalogue_aliases VALUES(?,?,?)', (key, name, ' '.join(re.findall(r'\w+', name.casefold()))))
                # Stable deterministic bound, so repeated cross-device merges converge.
                db.execute('DELETE FROM catalogue_aliases WHERE hash=? AND name NOT IN (SELECT name FROM catalogue_aliases WHERE hash=? ORDER BY name LIMIT 8)', (key, key))
                for source in row['sources']:
                    db.execute('INSERT INTO catalogue_sources VALUES(?,?,?,?) ON CONFLICT(hash,source) DO UPDATE SET first_seen=MIN(first_seen,excluded.first_seen),last_seen=MAX(last_seen,excluded.last_seen)',
                               (key, source['id'], source['first_seen'], source['last_seen']))
                if db.execute('SELECT COUNT(*) FROM catalogue_sources WHERE hash=?', (key,)).fetchone()[0] > 64:
                    raise ValueError('Too many sources for one hash')
            total = db.execute('SELECT COUNT(*) FROM observed').fetchone()[0]
        return {'canceled': False, 'added': added, 'already_known': updated, 'total_unique_hashes': total}
    finally:
        db.close()


def observe(profile, rows, source=None, at=None, cancel=None):
    """Capture metadata from a completed search or a validated browser scan.

    Returns cross-provider dedup counts. Does not fetch or invent new providers.
    """
    at = time.time() if at is None else at
    records = []
    for row in rows:
        key = digest(row.get('torrent_hash')) if isinstance(row, dict) else ''
        if not key:
            continue
        sites = row.get('sites')
        sources = [source] if source else (list(sites) if isinstance(sites, (list, tuple)) else []) + [row.get('site')]
        sources = sorted({source_id(s) for s in sources if source_id(s)})
        if not sources:
            continue
        records.append({'torrent_hash': key, 'name': row.get('name'), 'size': row.get('size') or 0,
                        'first_seen': at, 'last_seen': at,
                        'sources': [{'id': s, 'first_seen': at, 'last_seen': at} for s in sources]})
    return merge(profile, {'kind': KIND, 'version': VERSION, 'rows': records}, now=at, cancel=cancel)


def note(profile, rows):
    """Best-effort bounded background capture; never blocks playback on SQLite.

    False means queue full or no profile. Explicit imports use merge synchronously
    so they report any storage error. A queued write can be lost at app shutdown.
    """
    global _WORKER
    if not profile:
        return False
    clean = [{key: row[key] for key in ('torrent_hash', 'name', 'size', 'site', 'sites') if key in row}
             for row in rows[:10000] if isinstance(row, dict)]
    for row in clean:
        if isinstance(row.get('sites'), list):
            row['sites'] = list(row['sites'])
    try:
        _PENDING.put_nowait((str(profile), clean, time.time()))
    except queue.Full:
        return False
    with _WORKER_LOCK:
        if _WORKER is None or not _WORKER.is_alive():
            _WORKER = threading.Thread(target=_capture, name='shared-link-metadata', daemon=True)
            _WORKER.start()
    return True


def _capture():
    """Ends when nothing is left to write: Kodi waits for every thread of a script before the script counts as over (the busy circle stayed over the list for good, 2026-12-31)."""
    global _WORKER
    while True:
        with _WORKER_LOCK:      # note() adds first and looks for a worker afterwards: nothing is left lying
            try:
                profile, rows, at = _PENDING.get_nowait()
            except queue.Empty:
                _WORKER = None
                return
        try:
            observe(profile, rows, at=at)
        except (OSError, ValueError, TypeError, sqlite3.Error):
            pass
        finally:
            _PENDING.task_done()


def snapshot(profile):
    """Export a portable union. Never exports peers, account state or stream URLs."""
    db = _open(profile)
    try:
        # One read transaction avoids mixing different generations during a write.
        db.execute('BEGIN')
        sources = {}
        for row in db.execute('SELECT * FROM catalogue_sources ORDER BY hash,source'):
            sources.setdefault(row['hash'], []).append({'id': row['source'], 'first_seen': row['first_seen'], 'last_seen': row['last_seen']})
        aliases = {}
        for row in db.execute('SELECT * FROM catalogue_aliases ORDER BY hash,name'):
            aliases.setdefault(row['hash'], []).append(row['name'])
        rows = []
        for row in db.execute('SELECT * FROM observed ORDER BY hash'):
            # Legacy UIndex-only records predate provenance storage.
            provenance = sources.get(row['hash']) or [{'id': 'uindex', 'first_seen': row['first_seen'], 'last_seen': row['last_seen']}]
            rows.append({'torrent_hash': row['hash'], 'name': row['name'], 'size': row['size'],
                         'first_seen': row['first_seen'], 'last_seen': row['last_seen'],
                         'sources': provenance, 'aliases': aliases.get(row['hash'], [])})
        return {'kind': KIND, 'version': VERSION, 'count': len(rows), 'rows': rows}
    finally:
        db.close()


def export_file(profile, target, cancel=None):
    if cancel and cancel():
        raise InterruptedError('Catalogue export stopped')
    value = snapshot(profile)
    if value['count'] > MAX_ROWS:
        raise ValueError('Shared catalogue exceeds row limit')
    data = json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
    if len(data) > MAX_BYTES:
        raise ValueError('Shared catalogue exceeds file limit')
    if cancel and cancel():
        raise InterruptedError('Catalogue export stopped')
    target = os.path.abspath(str(target))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.shared-links-', dir=os.path.dirname(target))
    try:
        with os.fdopen(descriptor, 'wb') as handle:
            handle.write(data)
        if cancel and cancel():
            raise InterruptedError('Catalogue export stopped')
        file_lock.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
    return {'count': value['count'], 'bytes': len(data)}


def import_file(profile, filename, now=None, cancel=None):
    with open(filename, 'rb') as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('Shared catalogue exceeds file limit')
    return merge(profile, json.loads(data.decode('utf-8')), now=now, cancel=cancel)


def discover_missing(profile, request, current=(), off=(), limit=150, cancel=None):
    """Identity-checked metadata absent from this search, for host availability checks.

    Pure local discovery: the host must enforce its gate before any cache/peer call.
    These are NOT admitted as playable results by this function.
    """
    import provider_fallback
    import source_match
    if not provider_fallback.eligible(request) or (cancel and cancel()):
        return []
    known = {digest(row.get('torrent_hash')) for row in current}
    disabled = {source_id(s) for s in off}
    expected = provider_fallback.expected(request)
    db = _open(profile)
    try:
        # Search aliases too: the same hash may be labelled differently by a site.
        words = re.findall(r'\w+', str(request.get('title') or request.get('show_title') or '').casefold())[:20]
        if not words:
            return []
        matches = []
        terms = ' AND '.join("normalized_name LIKE ? ESCAPE '\\'" for word in words)
        args = ['%' + word.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%' for word in words]
        query = ('SELECT * FROM observed WHERE (' + terms + ') OR hash IN '
                 '(SELECT hash FROM catalogue_aliases WHERE ' + terms + ') ORDER BY last_seen DESC LIMIT 2000')
        for row in db.execute(query, args + args):
            if cancel and cancel():
                return []
            if row['hash'] in known:
                continue
            names = [row['name']] + [a[0] for a in db.execute('SELECT name FROM catalogue_aliases WHERE hash=?', (row['hash'],))]
            name = next((name for name in names if set(words).issubset(set(re.findall(r'\w+', name.casefold()))) and source_match.check(name, expected)[0]), None)
            if not name:
                continue
            sources = [s[0] for s in db.execute('SELECT source FROM catalogue_sources WHERE hash=?', (row['hash'],))] or ['uindex']
            sources = sorted(set(sources) - disabled)
            if not sources:
                continue
            matches.append({'name': name, 'torrent_hash': row['hash'], 'magnet': 'magnet:?xt=urn:btih:' + row['hash'],
                            'size': row['size'], 'sites': sources, 'seeders': 0, 'seeders_known': False,
                            'needs_availability_check': True, 'catalogue_metadata_only': True,
                            'first_seen': row['first_seen'], 'last_seen': row['last_seen']})
            if len(matches) >= min(500, max(1, int(limit))):
                break
        return matches
    finally:
        db.close()
