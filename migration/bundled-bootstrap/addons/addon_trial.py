"""What a source add-on on trial did (Windows: addon_selfupdate.py puts a new version on trial). The add-on's own process writes one line, our service reads them.
Nothing is written while nothing is on trial, and on the phone never. Python 3.8."""
import json
import os
from file_lock import replace as atomic_replace

FOLDER = 'special://profile/addon_data/service.kodi.windows.bootstrap/addon-updates/'
CODE = (ImportError, AttributeError, NameError, TypeError, SyntaxError, IndentationError)      # the add-on's code no longer fits, not the network or an account


def _path(name, folder=None):
    if folder is None:
        import xbmcvfs
        folder = xbmcvfs.translatePath(FOLDER)
    return os.path.join(folder, name)


def on(ident, folder=None):
    try:
        with open(_path('state.json', folder), encoding='utf-8') as handle:
            return any(e.get('stage') == 'trial' and e.get('starts') and ident in e.get('versions', {}) for e in json.load(handle).get('sets', {}).values())
    except Exception:
        return False


def saw(ident, what, folder=None):
    """what: 'began', 'works' or 'broken'. Never raises."""
    try:
        if on(ident, folder):
            with open(_path('trial.jsonl', folder), 'a', encoding='utf-8') as handle:
                handle.write(json.dumps({'id': ident, 'what': what}) + '\n')
    except Exception:
        pass


def error(ident, problem, folder=None):
    if isinstance(problem, CODE):
        saw(ident, 'broken', folder)


def take(folder):
    """-> [(id, what)] since the last time."""
    path, taken = _path('trial.jsonl', folder), _path('trial.taken', folder)
    try:
        atomic_replace(path, taken)
        with open(taken, encoding='utf-8') as handle:
            rows = [json.loads(line) for line in handle if line.strip()]
        os.remove(taken)
        return [(str(r.get('id')), str(r.get('what'))) for r in rows if isinstance(r, dict)]
    except (OSError, ValueError):
        return []


def verdicts(rows, unfinished):
    """{id: True | False} from the lines. Burst says when it begins and when it is through: beginning twice without ever getting through is a failure. `unfinished` is
    kept by the caller: {id: searches that began and did not end}."""
    out = {}
    for ident, what in rows:
        if what == 'began':
            unfinished[ident] = unfinished.get(ident, 0) + 1
        elif what == 'works':
            unfinished[ident] = 0
            out[ident] = True
        elif what == 'broken':
            out.setdefault(ident, False)
    for ident, count in unfinished.items():
        if count > 2 and ident not in out:      # one may still be running
            out[ident] = False
            unfinished[ident] = 0
    return out
