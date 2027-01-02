"""The checked data that goes with a build (repair system part 9, 1.4). Python 3.8, no Kodi.

A small file in our add-on (provider-starter.json) with the results of the check run made before release. The app takes a result in only for a provider it has
nothing of its own for; its own checks always win, and switches stay as they are. The page says "Checked before release" with the date: it does not claim that a
site works here. Such a result never starts a repair.

Only what is listed below may be in the file: provider keys the app has, a few words from fixed lists, numbers and the date. No title, address, key, account or
switch; anything else is refused, both when the file is made and when it is read. The known links (digests only) go in only when asked for by name: shipping a
list of links needs the owner's yes."""
import calendar
import json
import os
import re
import time

import check_verdict
import provider_results

FILE = 'provider-starter.json'
MAX_BYTES = 1024 * 1024
NUMBERS = ('at', 'found', 'tried', 'first', 'listed', 'on', 'playable')
WORDS = {'state': ('working', 'listing', 'broken', 'failed'),
         'verdict': ('', check_verdict.CHANGED, check_verdict.EMPTY, check_verdict.NO_MATCH, check_verdict.NO_SEEDERS, check_verdict.UNCOUNTED, check_verdict.NO_STREAM),
         'sample': ('', 'movie', 'episode', 'anime'), 'type': ('movie', 'episode'), 'count_kind': ('unique-matching-results',)}
_DATE = re.compile(r'\d{4}-\d{2}-\d{2}')
_DIGEST = re.compile(r'[0-9a-f]{24}')


def known_keys():
    """{section: the provider keys the app has}."""
    import hosted_providers as hp
    import own_sources
    import stream_providers as sp
    return {'debrid': set(sp.order()), 'hosted': set(hp.KEYS), 'sports': {e.key for e in own_sources.EXTRACTORS}}


def kept(record):
    """The part of a saved check that may travel; None when nothing about it should: a silence or a refusal says more about that PC than about the site."""
    if not record.get('at') or record.get('state') not in WORDS['state'] or record.get('verdict', '') not in WORDS['verdict']:
        return None
    out = {name: record[name] for name in NUMBERS if isinstance(record.get(name), (int, float)) and not isinstance(record.get(name), bool)}
    out.update({name: record[name] for name, allowed in WORDS.items() if record.get(name) in allowed and name in record})
    return out


def problems(data):
    """Why this is not a starter file; [] when it is one."""
    if not isinstance(data, dict) or set(data) - {'format', 'made', 'checks', 'links'} or data.get('format') != 1:
        return ['not the starter format']
    out = []
    if not (isinstance(data.get('made'), str) and _DATE.fullmatch(data['made'])):
        out.append('made is not a date')
    keys = known_keys()
    checks = data.get('checks')
    if not isinstance(checks, dict) or set(checks) - set(keys):
        return out + ['checks: unknown section']
    for section, records in checks.items():
        for key, record in records.items() if isinstance(records, dict) else [('?', None)]:
            if key not in keys[section] or not isinstance(record, dict) or kept(record) != record:
                out.append('%s: an entry that is not allowed' % section)
    names = keys['debrid'] | keys['hosted'] | keys['sports']
    links = data.get('links', {})
    if not isinstance(links, dict):
        return out + ['links: not a table']
    for digest, row in links.items():
        if not (_DIGEST.fullmatch(str(digest)) and isinstance(row, list) and len(row) == 4 and all(type(n) is int for n in row[:3])
                and isinstance(row[3], list) and all(name in names for name in row[3])):
            out.append('links: an entry that is not allowed')
            break
    return out


def build(profile, with_links=False, now=None):
    """The file's content, from the saved checks under this Kodi profile folder."""
    now = time.time() if now is None else now
    keys = known_keys()
    checks = {}
    for section in provider_results.SECTIONS:
        records = provider_results.store(profile, section)[0]()
        checks[section] = {key: kept(r) for key, r in sorted(records.items()) if key in keys[section] and kept(r) and not r.get('starter')}
    data = {'format': 1, 'made': time.strftime('%Y-%m-%d', time.gmtime(now)), 'checks': checks}
    if with_links:
        import link_history
        names = keys['debrid'] | keys['hosted'] | keys['sports']
        data['links'] = {d: v[:3] + [[n for n in v[3] if n in names]] for d, v in link_history.load(provider_results.folder_of(profile)).items()}
    return data


def read(path):
    """A starter file that passes every rule, else None."""
    try:
        with open(path, 'rb') as handle:
            data = json.loads(handle.read(MAX_BYTES + 1).decode('utf-8'))
        return None if problems(data) else data
    except (OSError, ValueError, UnicodeError, TypeError, AttributeError):
        return None


def _own(record, key, data, packed):
    """A result that says it came with a build, but was checked here since: until 2026-12-31 a new check kept the mark, and the page went on saying "Checked before release"."""
    if not record.get('starter') or not record.get('at'):
        return False
    if record['starter'] == data['made'] and key in packed:
        return record['at'] != packed[key].get('at')
    try:
        return record['at'] >= calendar.timegm(time.strptime(record['starter'], '%Y-%m-%d')) + 86400      # a build's file is never older than what is in it
    except (TypeError, ValueError):
        return False


def take(profile, path):
    """Put into the app what it has nothing of its own for. -> how many results were taken. Never raises."""
    try:
        data = read(path)
        if not data:
            return 0
        taken = 0
        for section, records in data['checks'].items():
            load, save = provider_results.store(profile, section)
            own = load()
            healed = {key: {k: v for k, v in r.items() if k != 'starter'} for key, r in own.items() if isinstance(r, dict) and _own(r, key, data, records)}
            own.update(healed)
            new = {key: dict(r, starter=data['made'], **({'off': own[key]['off']} if 'off' in own.get(key, {}) else {}))
                   for key, r in records.items() if not own.get(key, {}).get('at')}
            if new or healed:
                save(dict(own, **new))
                taken += len(new)
        folder = provider_results.folder_of(profile)
        if data.get('links'):
            import link_history
            if not link_history.load(folder):
                where = link_history.path(folder)
                if where:
                    os.makedirs(os.path.dirname(where), exist_ok=True)
                    with open(where, 'w', encoding='utf-8') as handle:
                        json.dump({'links': data['links']}, handle, separators=(',', ':'))
        return taken
    except Exception:      # noqa: BLE001 - a start is never held up by this
        return 0
