"""The addresses that were proven, per provider, with the date (1.4): when a new one fails, the last good one is tried again. Python 3.8, no Kodi.

Only an address our own reader got something from is written here. A small file in the app's data folder, KEEP per provider, the newest first:
{"p2p:limetorrents": [["www.limetorrents.lol", 1800000000], ...]}. Public host names of providers the app already has; nothing of what was searched."""
import json
import os
import re
import time

FILE = 'provider-proven.json'
KEEP = 5
_HOST = re.compile(r'(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,20}')


def path(folder):
    return os.path.join(str(folder), FILE)


def folder():
    """The running app's data folder, '' outside Kodi (then nothing is kept)."""
    import own_providers
    profile = own_providers.profile_dir()
    return os.path.join(profile, 'addon_data', 'service.kodi.ios.bootstrap') if profile else ''


def load(folder):
    try:
        with open(path(folder), encoding='utf-8') as handle:
            data = json.loads(handle.read(65537))
    except (OSError, ValueError):
        return {}
    out = {}
    for key, rows in data.items() if isinstance(data, dict) else ():
        kept = [[r[0], r[1]] for r in rows if isinstance(r, list) and len(r) == 2 and isinstance(r[0], str) and _HOST.fullmatch(r[0])
                and isinstance(r[1], (int, float))] if isinstance(rows, list) else []
        if kept:
            out[key] = sorted(kept, key=lambda r: -r[1])[:KEEP]
    return out


def known(folder, key):
    """[(host, when it was last proven)], the newest first."""
    return [tuple(row) for row in load(folder).get(key, [])] if folder else []


def note(folder, key, host, now=None):
    """This address was just proven. Never raises: a check is not lost over it."""
    from file_lock import exclusive, replace
    host = str(host or '').replace('https://', '').strip('/').lower()
    if not folder or not _HOST.fullmatch(host):
        return False
    try:
        os.makedirs(folder, exist_ok=True)
        with exclusive(path(folder) + '.lock'):
            data = load(folder)
            data[key] = ([[host, int(time.time() if now is None else now)]] + [r for r in data.get(key, []) if r[0] != host])[:KEEP]
            with open(path(folder) + '.tmp', 'w', encoding='utf-8') as handle:
                json.dump(data, handle, separators=(',', ':'))
            replace(path(folder) + '.tmp', path(folder))
        return True
    except OSError:
        return False


def note_evidence(folder, key, host, via='', now=None):
    """Keep the old host/date memory and a separate bounded evidence companion.

    Called only after the provider reader returned real name/hash rows. Store
    hosts, not paths, configuration values, titles, cookies or raw headers.
    """
    from file_lock import exclusive, replace
    host = str(host or '').replace('https://', '').strip('/').lower()
    via = str(via or '').replace('https://', '').strip('/').lower()
    if not _HOST.fullmatch(host) or (via and not _HOST.fullmatch(via)):
        return False
    if not note(folder, key, host, now):
        return False
    target = os.path.join(folder, 'provider-proven-evidence.json')
    try:
        with exclusive(target + '.lock'):
            try:
                with open(target, encoding='utf-8') as handle:
                    data = json.loads(handle.read(65537))
            except (OSError, ValueError):
                data = {}
            data = data if isinstance(data, dict) else {}
            old = data.get(key) if isinstance(data.get(key), list) else []
            row = {'host': host, 'via': via, 'at': int(time.time() if now is None else now),
                   'evidence': 'redirect-and-reader' if via and via != host else 'reader', 'certainty': 'PROVEN'}
            data[key] = [row] + [r for r in old if isinstance(r, dict) and r.get('host') != host][:KEEP - 1]
            data = dict(list(data.items())[-128:])
            with open(target + '.tmp', 'w', encoding='utf-8') as handle:
                json.dump(data, handle, separators=(',', ':'))
            replace(target + '.tmp', target)
        return True
    except OSError:
        return False
