"""The Live page's last answer, kept on the phone, so the first opening draws at once (owner, build 1122 logs: the first opening after a launch took 12-13 s while every later one took
0.1-0.7 s; Sports is instant because its data is saved ahead). The service saves it a few seconds after launch and the page saves it after every build. The page draws it first and then builds
as usual; the build replaces it when it differs. A snapshot is used only when nothing the page depends on (playlists, switches, area, chosen channels, favourites, hidden) has changed since.
No Kodi imports."""
import hashlib
import json
import os
import time

NAME = 'live_snapshot.json'
LIFE = 24 * 3600          # older than a day: not drawn (the channel lists would be long out of date)
VOLATILE = ('fails', 'health', 'frames', 'frames_at', 'last', 'continue', 'read')     # change on every channel played or picture fetched; they do not change what is listed


def signature(settings):
    keep = {k: v for k, v in (settings or {}).items() if k not in VOLATILE}
    return hashlib.sha1(json.dumps(keep, sort_keys=True, default=str).encode()).hexdigest()


def save(profile, settings, data, now=None):
    """Writes the answer. Only a finished one (state ok) is kept. Never raises: a snapshot is a convenience."""
    if not isinstance(data, dict) or data.get('state') != 'ok':
        return False
    try:
        os.makedirs(profile, exist_ok=True)
        tmp = os.path.join(profile, NAME + '.tmp')
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'sig': signature(settings), 'at': time.time() if now is None else now, 'data': data}, f)
        os.replace(tmp, os.path.join(profile, NAME))
        return True
    except (OSError, TypeError, ValueError):
        return False


def load(profile, settings, now=None):
    """The saved answer when it is still about the same settings and not too old, else None."""
    try:
        with open(os.path.join(profile, NAME), encoding='utf-8') as f:
            rec = json.load(f)
        now = time.time() if now is None else now
        if rec.get('sig') != signature(settings) or not 0 <= now - float(rec.get('at', 0)) < LIFE:
            return None
        data = rec.get('data')
        return data if isinstance(data, dict) and data.get('state') == 'ok' else None
    except (OSError, ValueError, TypeError):
        return None
