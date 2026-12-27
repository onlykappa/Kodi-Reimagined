"""What the person chose on the Simkl page (Version 1.1, "Simkl alongside Trakt"), and when Simkl was last synced.

Two small JSON files in the add-on's profile folder (`addon_data/service.kodi.ios.bootstrap`), written atomically:
  simkl-settings.json  the four switches: mark (mark what I watch), resume (resume points), import (import my history), home_lists (Simkl rows on Home)
  simkl-sync.json      last_sync (unix time of the last finished sync, 0 = never) and requested (the Sync now button's flag; the service loop clears it)
Plain Python 3.8; the folder is a parameter so host tests pass a temporary one. Nothing secret is kept here (the sign-in lives in more_token)."""
import json
import os
import tempfile
import time

SETTINGS = 'simkl-settings.json'
STATE = 'simkl-sync.json'
DEFAULTS = {'mark': True, 'resume': True, 'import': True, 'home_lists': False}


def _read(profile, name):
    try:
        with open(os.path.join(str(profile), name), 'r', encoding='utf-8') as handle:
            data = json.loads(handle.read())
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(profile, name, data):
    where = os.path.join(str(profile), name)
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.simkl-')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(data))
        os.replace(tmp, where)
        return True
    except OSError:
        return False


def get(profile, key):
    """The switch's value (a bool); the default when it was never set or the file cannot be read."""
    if key not in DEFAULTS:
        raise KeyError(key)
    value = _read(profile, SETTINGS).get(key)
    return value if isinstance(value, bool) else DEFAULTS[key]


def set(profile, key, value):    # noqa: A001  (the UI calls simkl_settings.set)
    if key not in DEFAULTS:
        raise KeyError(key)
    data = _read(profile, SETTINGS)
    data[key] = bool(value)
    return _write(profile, SETTINGS, data)


def last_sync(profile):
    """Unix time of the last finished sync; 0 when there has not been one."""
    value = _read(profile, STATE).get('last_sync')
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else 0


def mark_synced(profile, now=None):
    data = _read(profile, STATE)
    data['last_sync'] = time.time() if now is None else now
    return _write(profile, STATE, data)


def sync_now(profile):
    """The Sync now button: ask the service for a sync at its next turn (within a few seconds)."""
    data = _read(profile, STATE)
    data['requested'] = True
    return _write(profile, STATE, data)


request_sync = sync_now


def sync_requested(profile):
    return _read(profile, STATE).get('requested') is True


def clear_request(profile):
    data = _read(profile, STATE)
    if 'requested' not in data:
        return True
    data.pop('requested')
    return _write(profile, STATE, data)
