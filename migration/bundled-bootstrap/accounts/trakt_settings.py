"""What the person chose on the Trakt page that is the app's own (Version 1.1, board docs/design/trakt-page-mockups.html), and when Sync now was last pressed.

One small JSON file in the add-on's profile folder (`addon_data/service.kodi.ios.bootstrap/trakt-settings.json`), written atomically:
  home_lists   the Trakt rows on Home (TMDb Helper's own Trakt rows; trakt_rows.py hides or shows them, TMDb Helper's settings are never changed). On by default: that is how Home is today.
  last_sync    unix time Sync now was last asked of Trakt (script.trakt keeps no "last sync" of its own that can be read), 0 = never
Trakt's own switches (scrobbling, resume points, imports) are NOT here: they are script.trakt's settings, written through its Addon object (watch_history_pause.py).
Plain Python 3.8; the folder is a parameter so host tests pass a temporary one. Nothing secret is kept here."""
import json
import os
import tempfile
import time
from file_lock import replace as atomic_replace

NAME = 'trakt-settings.json'
DEFAULTS = {'home_lists': True}


def _read(profile):
    try:
        with open(os.path.join(str(profile), NAME), 'r', encoding='utf-8') as handle:
            data = json.loads(handle.read())
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(profile, data):
    where = os.path.join(str(profile), NAME)
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.trakt-')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                handle.write(json.dumps(data))
            atomic_replace(tmp, where)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return True
    except OSError:
        return False


def get(profile, key):
    if key not in DEFAULTS:
        raise KeyError(key)
    value = _read(profile).get(key)
    return value if isinstance(value, bool) else DEFAULTS[key]


def set(profile, key, value):    # noqa: A001
    if key not in DEFAULTS:
        raise KeyError(key)
    data = _read(profile)
    data[key] = bool(value)
    return _write(profile, data)


def last_sync(profile):
    value = _read(profile).get('last_sync')
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else 0


def mark_synced(profile, now=None):
    data = _read(profile)
    data['last_sync'] = time.time() if now is None else now
    return _write(profile, data)
