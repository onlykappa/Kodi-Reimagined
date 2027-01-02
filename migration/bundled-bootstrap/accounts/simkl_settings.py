"""What the person chose on the Simkl page (Version 1.1, "Simkl alongside Trakt"), and when Simkl was last synced.

Two small JSON files in the add-on's profile folder (`addon_data/service.kodi.ios.bootstrap`), written atomically:
  simkl-settings.json  the four switches: mark (mark what I watch), resume (resume points), import (import my history), home_lists (Simkl rows on Home)
  simkl-sync.json      last_sync (unix time of the last finished sync, 0 = never), simkl_time (the same moment by Simkl's clock) and requested (the Sync now button's flag; the service loop clears it)
Plain Python 3.8; the folder is a parameter so host tests pass a temporary one. Nothing secret is kept here (the sign-in lives in more_token)."""
import json
import os
import tempfile
import time
from file_lock import exclusive, replace as atomic_replace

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
        atomic_replace(tmp, where)
        return True
    except OSError:
        return False


def _change(profile, name, change):
    """change(data) and save. A page (Sync now) and the service both write these files: one lock over read, change and save. True when saved."""
    try:
        os.makedirs(str(profile), exist_ok=True)
        with exclusive(os.path.join(str(profile), name) + '.lock'):
            data = _read(profile, name)
            before = dict(data)
            change(data)
            return data == before or _write(profile, name, data)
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
    return _change(profile, SETTINGS, lambda data: data.update({key: bool(value)}))


def last_sync(profile):
    """Unix time of the last finished sync; 0 when there has not been one."""
    value = _read(profile, STATE).get('last_sync')
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else 0


def synced_at_simkl(profile):
    """The same moment by Simkl's clock (0 when it is not known): what the next sync asks the changes since, however wrong this device's clock is."""
    value = _read(profile, STATE).get('simkl_time')
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else 0


def synced_whose(profile):
    """Whose history that sync brought (simkl_api.whose); None: an older version did not write it."""
    return _read(profile, STATE).get('whose')


def history_from(profile, is_mine):
    """By Simkl's clock: how far the list of what was watched was brought in (0: not at all). Not the same as the last sync: with the import switched off, or a Library that could not
    be told, the syncs go on and this stays. An older version kept only the sync's own time."""
    data = _read(profile, STATE)
    if 'history' not in data:
        return synced_at_simkl(profile) if is_mine(synced_whose(profile)) else 0
    value = data['history']
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 and is_mine(data.get('history_whose')) else 0


def synced_history(profile):
    """Has a sync noted how far the list was brought in?"""
    return 'history' in _read(profile, STATE)


def seen(profile):
    """What simkl_sync.run_cycle noted of the last whole sync (Simkl's own time of its last change, and for what)."""
    return _read(profile, STATE).get('seen')


def mark_synced(profile, now=None, simkl_time=None, whose=None, **more):
    """`more`: history (history_from) and seen, when they are to change."""
    now = time.time() if now is None else now

    def change(data):
        data.update(whose=whose, last_sync=now, simkl_time=now if simkl_time is None else simkl_time)
        data.update(more)
        if 'history' in more:
            data['history_whose'] = whose
    return _change(profile, STATE, change)


def sync_now(profile):
    """The Sync now button: ask the service for a sync at its next turn (within a few seconds)."""
    return _change(profile, STATE, lambda data: data.update(requested=True))


request_sync = sync_now


def sync_requested(profile):
    return _read(profile, STATE).get('requested') is True


def clear_request(profile):
    return _change(profile, STATE, lambda data: data.pop('requested', None))
