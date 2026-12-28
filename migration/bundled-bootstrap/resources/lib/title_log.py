"""What each provider gave for the titles it was checked with (repair system parts 6 and 8, 1.4). Python 3.8, no Kodi.

A provider that used to give many files for a title and now answers with none for the same title is marked "Needs a look", also when it works for another one.
Only that: a hint for the checks and the quiet repair; nothing that searches, ranks or plays reads it. Different titles are never compared.

A small file in the app's data folder, per provider the titles of the checks: [TMDb id, kind, last checked, files then, most files ever, when]. The titles are
the check's own test titles, never anything the person searched for. A site that refused, did not answer or was cut short writes nothing."""
import json
import os
import time

FILE = 'provider-titles.json'
LIMIT = 40              # titles kept per provider, the longest unasked go first
MANY = 5                # "used to give many"
FRESH = 120 * 86400     # an older best says nothing about today
HINT = 'fewer'


def path(folder):
    return os.path.join(str(folder), FILE)


def load(folder):
    try:
        with open(path(folder), encoding='utf-8') as handle:
            data = json.loads(handle.read(524289))
    except (OSError, ValueError):
        return {}
    out = {}
    for key, rows in data.items() if isinstance(data, dict) else ():
        kept = [r for r in rows if isinstance(r, list) and len(r) == 6 and isinstance(r[0], str) and isinstance(r[1], str)
                and all(isinstance(n, (int, float)) for n in r[2:])] if isinstance(rows, list) else []
        if kept:
            out[key] = kept[:LIMIT]
    return out


def record(folder, key, asked, now=None):
    """`asked`: [(TMDb id, kind, files)] of the titles this check got an answer for. -> HINT when one of them used to give many and gave none, else ''.
    Never raises: a check is not lost over it."""
    from file_lock import exclusive, replace
    asked = [(str(i), str(kind), int(found)) for i, kind, found in asked or () if i]
    if not folder or not asked:
        return ''
    now = int(time.time() if now is None else now)
    hint = ''
    try:
        os.makedirs(str(folder), exist_ok=True)
        with exclusive(path(folder) + '.lock'):
            data = load(folder)
            rows = {(r[0], r[1]): r for r in data.get(key, [])}
            for ident, kind, found in asked:
                old = rows.get((ident, kind))
                best, when = (old[4], old[5]) if old and now - old[5] <= FRESH else (0, now)
                if found >= best:
                    best, when = found, now
                elif not found and best >= MANY:
                    hint = HINT
                rows[(ident, kind)] = [ident, kind, now, found, best, when]
            data[key] = sorted(rows.values(), key=lambda r: -r[2])[:LIMIT]
            with open(path(folder) + '.tmp', 'w', encoding='utf-8') as handle:
                json.dump(data, handle, separators=(',', ':'))
            replace(path(folder) + '.tmp', path(folder))
    except OSError:
        pass
    return hint


def shown(state, record):
    """The state a page shows: working, but with the hint, needs a look."""
    return 'failed' if state == 'working' and record.get('hint') == HINT else state
