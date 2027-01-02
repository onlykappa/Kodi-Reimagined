"""Validated, opt-in browser scan import. Python 3.8 standard library only.

No Chrome cookies, browser control or network transport. An explicit importer
stores a user-exported snapshot; normal checks can reuse it for 120 seconds.
The optional native bridge reuses this metadata validation boundary.
"""
import datetime
import file_lock
import json
import math
import os
import re
import time

FILE = 'uindex-browser-scan.json'
MAX_JSON = 8 * 1024 * 1024
STOPPED = ('stopped', 'popup-closed')


def path(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', FILE)


def integer(value, low, high):
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError('Missing browser observation time')
    parsed = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('Browser time must include its timezone')
    return parsed.timestamp()


def validate(payload, now=None):
    now = time.time() if now is None else now
    if (not isinstance(payload, dict) or payload.get('version') not in (2, 3)
            or payload.get('kind') != 'uindex-browser-scan'
            or payload.get('source_origin') != 'https://uindex.org'
            or payload.get('source_path') not in ('/search.php', '/', '/top.php')):
        raise ValueError('Not a supported UIndex browser scan')
    at = timestamp(payload.get('checked_at'))
    if at > now + 60 or now - at > 86400:
        raise ValueError('Browser snapshot is too old or future-dated')
    version = payload['version']
    max_pages = 100 if version == 3 else 5
    if version == 3 and payload.get('mode') not in ('count', 'all'):
        raise ValueError('Unknown browser scan mode')
    if (not integer(payload.get('page_cap'), 1, max_pages)
            or not integer(payload.get('pages_read'), 1, payload['page_cap'])
            or not integer(payload.get('requests'), 0, payload['page_cap'] - 1)):
        raise ValueError('Invalid browser scan limits')
    pages = payload.get('pages')
    if not isinstance(pages, list) or len(pages) != payload['pages_read']:
        raise ValueError('Missing browser page evidence')
    reasons = ('page-cap', 'safety-cap', 'no-next-page', 'verification-needed', 'rate-limited', 'repeated-page',
               'time-limit', 'page-time-limit', 'request-failed', 'empty', 'unrecognized', 'catalogue',
               'unapproved-link', 'response-too-large', 'http-404', 'http-500') + STOPPED
    reason = payload.get('stop_reason')
    if reason not in reasons:
        raise ValueError('Unknown browser scan completion state')
    rows = payload.get('rows')
    if not isinstance(rows, list) or len(rows) > 10000:
        raise ValueError('Invalid browser result count')
    best = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        digest = row.get('torrent_hash')
        name = row.get('name')
        if (not isinstance(digest, str) or not re.fullmatch('[a-fA-F0-9]{40}', digest)
                or set(digest) == {'0'} or not isinstance(name, str) or not name.strip()):
            continue
        digest = digest.lower()
        known = row.get('seeders_known') is True and integer(row.get('seeders'), 0, 10 ** 9)
        size_text = str(row.get('size_text') or '')[:80]
        match = re.search(r'([\d.,]+)\s*([KMGT]?i?B)\b', size_text, re.I)
        units = {'b': 1, 'kb': 1024, 'kib': 1024, 'mb': 1024 ** 2, 'mib': 1024 ** 2,
                 'gb': 1024 ** 3, 'gib': 1024 ** 3, 'tb': 1024 ** 4, 'tib': 1024 ** 4}
        size = float(match.group(1).replace(',', '')) * units[match.group(2).lower()] if match else 0
        item = {'name': re.sub(r'[\x00-\x1f\x7f]', ' ', name).strip()[:600],
                'torrent_hash': digest, 'seeders': row['seeders'] if known else 0,
                'seeders_known': known, 'size': size if math.isfinite(size) else 0,
                'origin_sites': ['UIndex']}
        if digest not in best or item['seeders'] > best[digest]['seeders']:
            best[digest] = item
    if not integer(payload.get('count'), 0, 10000) or payload.get('count') != len(best):
        raise ValueError('Browser count does not match valid unique hashes')
    query = payload.get('query') if isinstance(payload.get('query'), dict) else {}
    return {'version': version, 'mode': payload.get('mode', 'count'), 'at': at,
            'source_path': payload['source_path'], 'stop_reason': reason,
            'query': str(query.get('search') or '')[:300], 'rows': list(best.values()),
            'pages_read': payload['pages_read'], 'page_cap': payload['page_cap'],
            'requests': payload['requests'], 'complete': payload.get('complete') is True,
            'more_available': payload.get('more_available') is True,
            'duplicates_removed': payload.get('duplicates_removed') if integer(payload.get('duplicates_removed'), 0, 10000) else 0,
            'retry_after_seconds': payload.get('retry_after_seconds') if integer(payload.get('retry_after_seconds'), 0, 86400) else 0}


def import_scan(profile, payload, now=None, cancel=None):
    if not profile:
        raise ValueError('Choose a Kodi profile explicitly')
    clean = validate(payload, now)
    if clean['stop_reason'] in STOPPED or (cancel and cancel()):
        return False
    target = path(profile)
    encoded = json.dumps(clean, separators=(',', ':'), ensure_ascii=False)
    if len(encoded.encode('utf-8')) > MAX_JSON:
        raise ValueError('Imported browser metadata is too large')
    os.makedirs(os.path.dirname(target), exist_ok=True)
    temp = target + '.tmp'
    with open(temp, 'w', encoding='utf-8') as handle:
        handle.write(encoded)
    if cancel and cancel():
        os.remove(temp)
        return False
    file_lock.replace(temp, target)
    import browser_catalog
    browser_catalog.merge(profile, clean)
    import shared_link_catalog
    shared_link_catalog.observe(profile, clean['rows'], source='uindex', at=clean['at'], cancel=cancel)
    return True


def load(profile, now=None, max_age=120):
    if not profile:
        return None
    now = time.time() if now is None else now
    try:
        with open(path(profile), encoding='utf-8') as handle:
            raw = handle.read(MAX_JSON + 1)
        if len(raw.encode('utf-8')) > MAX_JSON:
            return None
        value = json.loads(raw)
        # Revalidate disk data through the same untrusted-input boundary.
        payload = dict(version=value.get('version', 2), mode=value.get('mode', 'count'), kind='uindex-browser-scan', source_origin='https://uindex.org',
                       source_path=value['source_path'], checked_at=datetime.datetime.fromtimestamp(value['at'], datetime.timezone.utc).isoformat(),
                       query={'search': value['query']}, rows=[dict(r, size_text=str(r.get('size', 0)) + ' B') for r in value['rows']],
                       count=len(value['rows']), pages=[{}] * value['pages_read'], **{k: value[k] for k in
                       ('pages_read', 'page_cap', 'requests', 'stop_reason', 'complete', 'more_available', 'duplicates_removed', 'retry_after_seconds')})
        clean = validate(payload, now)
        return clean if -60 <= now - clean['at'] <= max_age else None
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        return None


def check_record(profile, now=None, cancel=None):
    if cancel and cancel():
        return None
    scan = load(profile, now)
    if not scan:
        return None
    reason, rows = scan['stop_reason'], scan['rows']
    refused = reason in ('verification-needed', 'rate-limited')
    result = 'Refuses us' if refused else ('Working' if rows else 'Works but had no test title')
    return {'at': int(scan['at']), 'state': 'blocked' if refused else 'working',
            'kind': 'refused' if refused else ('ok' if rows else 'empty'), 'http': 0,
            'found': len(rows), 'first': 0.0, 'sample': '', 'tried': 0, 'test_title': scan['query'],
            'verdict': 'refuses' if refused else '', 'check_version': 2, 'result': result,
            'completed': True, 'certainty': 'PROVEN' if rows else 'GUESS',
            'reason': 'Imported browser observation: %d page(s), %d unique hashes; stopped: %s. Availability is not tested.' % (scan['pages_read'], len(rows), reason),
            'result_limit': 10000, 'limited': reason != 'no-next-page',
            'wait_until': int(scan['at'] + scan['retry_after_seconds']) if scan['retry_after_seconds'] else 0,
            'count_kind': 'unique-browser-results', 'origin_sites': ['UIndex'],
            'browser_complete': scan['complete'], 'browser_imported': True,
            'network_comparison_eligible': False,
            'evidence': {'reader': 'working' if rows else 'no-rows', 'search': 'browser-query-observation',
                         'coverage': 'not-tested', 'reach': 'browser-reported', 'http': 0, 'requests': 0,
                         'browser_requests': scan['requests'], 'browser_pages': scan['pages_read'],
                         'stage': 'browser-import', 'entries': len(rows), 'seconds': 0}}


def matching_rows(profile, request, now=None):
    """Candidates only. Existing identity, peer and debrid checks still decide use."""
    scan = load(profile, now=now, max_age=600)
    wanted = set(re.findall(r'\w+', str(request.get('title') or '').casefold()))
    if not wanted:
        return []
    import browser_catalog
    import sqlite3
    try:
        historical = browser_catalog.matching_rows(profile, request, now=now)
    except (OSError, sqlite3.Error):
        historical = []
    recent = [dict(row) for row in (scan or {}).get('rows', [])
              if wanted.issubset(set(re.findall(r'\w+', row['name'].casefold())))]
    best = {row['torrent_hash']: row for row in historical}
    best.update({row['torrent_hash']: row for row in recent})
    return list(best.values())
