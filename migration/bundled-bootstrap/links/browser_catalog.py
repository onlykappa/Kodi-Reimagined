"""Retain observed UIndex metadata by hash. No networking or availability claims."""
import os
import re
import sqlite3
import time


def path(profile):
    if not profile:
        raise ValueError('An explicit Kodi profile is required')
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', 'browser-catalog.sqlite3')


def connect(profile):
    target = path(profile)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    connection = sqlite3.connect(target, timeout=5)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute('CREATE TABLE IF NOT EXISTS observed (hash TEXT PRIMARY KEY, name TEXT NOT NULL, normalized_name TEXT NOT NULL, first_seen REAL NOT NULL, last_seen REAL NOT NULL, seeders INTEGER NOT NULL, seeders_known INTEGER NOT NULL, size REAL NOT NULL)')
        connection.execute('CREATE INDEX IF NOT EXISTS observed_last_seen ON observed(last_seen)')
        return connection
    except Exception:
        # No caller owns the handle until initialization has succeeded. SQLite's
        # transaction context manager does not close a connection on failure.
        connection.close()
        raise


def merge(profile, scan):
    """Accept only the validated internal schema from browser_page_results.validate."""
    connection = connect(profile)
    added = refreshed = 0
    try:
        with connection:
            for row in scan['rows']:
                old = connection.execute('SELECT first_seen,last_seen FROM observed WHERE hash=?', (row['torrent_hash'],)).fetchone()
                normalized = ' '.join(re.findall(r'\w+', row['name'].casefold()))
                values = (row['name'], normalized, scan['at'], row['seeders'], int(row['seeders_known']), row['size'], row['torrent_hash'])
                if old is None:
                    connection.execute('INSERT INTO observed(name,normalized_name,last_seen,seeders,seeders_known,size,hash,first_seen) VALUES(?,?,?,?,?,?,?,?)', values + (scan['at'],))
                    added += 1
                else:
                    if scan['at'] >= old['last_seen']:
                        connection.execute('UPDATE observed SET name=?,normalized_name=?,last_seen=?,seeders=?,seeders_known=?,size=? WHERE hash=?', values)
                    connection.execute('UPDATE observed SET first_seen=? WHERE hash=?', (min(old['first_seen'], scan['at']), row['torrent_hash']))
                    refreshed += 1
        total = connection.execute('SELECT COUNT(*) FROM observed').fetchone()[0]
        return {'added': added, 'already_known': refreshed, 'total_unique_hashes': total}
    finally:
        connection.close()


def matching_rows(profile, request, now=None, limit=150):
    """Old metadata is searchable but has no current peer/availability proof."""
    if not profile or not os.path.isfile(path(profile)):
        return []
    words = re.findall(r'\w+', str(request.get('title') or '').casefold())[:20]
    if not words:
        return []
    now = time.time() if now is None else now
    connection = connect(profile)
    try:
        where = ' AND '.join("normalized_name LIKE ? ESCAPE '\\'" for word in words)
        args = ['%' + word.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%' for word in words]
        found = connection.execute('SELECT * FROM observed WHERE ' + where + ' ORDER BY last_seen DESC LIMIT ?', args + [min(500, max(1, int(limit)))]).fetchall()
        has_sources = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalogue_sources'").fetchone()
        result = []
        wanted = set(words)
        for row in found:
            if has_sources:
                sources = {r[0] for r in connection.execute('SELECT source FROM catalogue_sources WHERE hash=?', (row['hash'],))}
                if sources and 'uindex' not in sources:
                    continue
            if not wanted.issubset(set(row['normalized_name'].split())):
                continue
            fresh = -60 <= now - row['last_seen'] <= 600
            result.append({'name': row['name'], 'torrent_hash': row['hash'], 'size': row['size'],
                           'seeders': row['seeders'] if fresh else 0,
                           'seeders_known': bool(row['seeders_known']) if fresh else False,
                           'browser_first_seen': row['first_seen'], 'browser_last_seen': row['last_seen'],
                           'browser_metadata_only': not fresh, 'origin_sites': ['UIndex']})
        return result
    finally:
        connection.close()


def stats(profile):
    if not profile or not os.path.isfile(path(profile)):
        return {'total_unique_hashes': 0}
    connection = connect(profile)
    try:
        row = connection.execute('SELECT COUNT(*) AS count,MIN(first_seen) AS first,MAX(last_seen) AS last FROM observed').fetchone()
        return {'total_unique_hashes': row['count'], 'first_observed': row['first'], 'last_observed': row['last']}
    finally:
        connection.close()
