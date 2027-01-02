"""Pausing Trakt while Simkl is the Watch history service in use (Version 1.1, owner rule 2026-12-22: one at a time; Advisor-approved conditions), and putting it back.

script.trakt has no "paused" state, so pausing turns its own switches off through its Addon object (`xbmcaddon.Addon('script.trakt').getSetting / setSetting`; settings.xml is never edited by hand):
  1. the original value of each key in KEYS is saved to `watch-history-paused.json` in the app's profile folder FIRST (atomic: temp file + os.replace), then
  2. the keys are set to false, then
  3. the file is marked "armed" (so a crash between 1 and 3 is told apart from the person switching Trakt back on by hand).
Restoring puts back exactly the saved values and then deletes the file. It runs when Trakt is turned back on, when Simkl signs out, and at start-up / every few seconds (reconcile) if the file is
left behind (a crash) while Trakt is the one in use or Simkl is not signed in. If the person turns Trakt's scrobbling back on by hand while paused (Trakt's own settings), that counts as
switching Trakt back on: the choice becomes Trakt (Simkl is paused by the one-at-a-time rule) and the saved values are restored, keeping anything the person just switched on.
Never touched: Trakt's tokens (authorization, user), TMDb Helper's settings, and every key not in KEYS. While paused the Trakt page shows and edits the SAVED copy, not the live flags.
Plain Python 3.8; Kodi is injected (an `addon` object with getSetting / setSetting), so host tests use a fake."""
import json
import os
import tempfile
from file_lock import replace as atomic_replace

NAME = 'watch-history-paused.json'
ADDON = 'script.trakt'

# The Trakt setting ids (script.trakt 3.9.0 resources/settings.xml, checked 2026-12-22), named ONCE here. The three page switches write exactly these:
MARK = ('scrobble_movie', 'scrobble_episode')                              # Mark what I watch: scrobbling a film / an episode
RESUME = ('trakt_movie_playback', 'trakt_episode_playback')                # Resume points: "Sync movie / episode playback progress to Kodi"
IMPORT = ('kodi_movie_playcount', 'kodi_episode_playcount')                # Import watched history: "Mark movies / episodes from Trakt history as watched in Kodi"
ALSO = ('sync_on_update', 'trakt_movie_playcount', 'trakt_episode_playcount')   # paused too (no page switch): sync on library update, and "Add watched movies / episodes to Trakt history"
KEYS = MARK + RESUME + IMPORT + ALSO       # every key pause() saves and turns off, and restore() puts back: nothing else is ever written
SWITCHES = {'mark': MARK, 'resume': RESUME, 'import': IMPORT}
GUARD = MARK                               # these turning true while paused = the person switched Trakt back on by hand


def path(profile):
    return os.path.join(str(profile), NAME)


def _load(profile):
    try:
        with open(path(profile), 'r', encoding='utf-8') as handle:
            data = json.loads(handle.read())
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get('values'), dict):
        return None
    values = {k: v for k, v in data['values'].items() if k in KEYS and v in ('true', 'false')}
    return {'values': values, 'armed': data.get('armed') is True}


def _write(profile, values, armed):
    where = path(profile)
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.paused-')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                handle.write(json.dumps({'version': 1, 'armed': bool(armed), 'values': values}))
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


def is_paused(profile):
    """True while the file is there (also a file a crash left behind)."""
    return os.path.exists(path(profile))


def saved(profile):
    """The saved original values {key: 'true' | 'false'} or None when there is no readable file."""
    data = _load(profile)
    return None if data is None else dict(data['values'])


def _live(addon, key):
    try:
        value = str(addon.getSetting(key)).strip().lower()
    except Exception:
        return ''
    return value if value in ('true', 'false') else ''


def _put(addon, key, value):
    if _live(addon, key) == value:
        return True
    try:
        addon.setSetting(key, value)
        return True
    except Exception:
        return False


def pause(profile, addon):
    """Save the originals, then turn the keys off, then arm. True when Trakt is paused. A file that is already there keeps its (older, original) values."""
    data = _load(profile)
    if data is None:
        values = {k: v for k, v in ((k, _live(addon, k)) for k in KEYS) if v}
        if not values or not _write(profile, values, False):      # nothing readable, or the copy could not be saved: nothing is changed
            return False
    else:
        values = data['values']
    ok = all(_put(addon, key, 'false') for key in values)
    if ok and not (data and data['armed']):
        ok = _write(profile, values, True)
    return ok


def restore(profile, addon, keep_on=False):
    """Put back exactly the saved values, then delete the file. keep_on: a key the person has switched on by hand since stays on. True when Trakt is back as it was."""
    values = saved(profile)
    if values is None:
        return False
    ok = True
    for key, value in values.items():
        if keep_on and _live(addon, key) == 'true':
            continue
        ok = _put(addon, key, value) and ok
    if not ok:
        return False
    try:
        os.remove(path(profile))
    except OSError:
        return not os.path.exists(path(profile))
    return True


def switched_on_by_hand(profile, addon):
    """Paused and armed, yet a scrobble switch is on again: the person did that in Trakt's own settings."""
    data = _load(profile)
    return bool(data and data['armed'] and any(_live(addon, key) == 'true' for key in GUARD))


# ---- the page's switches: live while Trakt is in use, the saved copy while it is paused --------------------------------

def read_switch(profile, name, addon):
    """True when the page switch is on (any of its keys is on). Paused: the saved copy; a key with no saved value counts as on (Trakt's default)."""
    keys = SWITCHES[name]
    data = _load(profile)
    if data is not None:
        return any(data['values'].get(key, 'true') == 'true' for key in keys)
    return any(_live(addon, key) == 'true' for key in keys)


def write_switch(profile, name, value, addon):
    """Set the page switch. Paused: only the saved copy changes (the live flags stay off). Returns True when it was saved."""
    text = 'true' if value else 'false'
    data = _load(profile)
    if data is not None:
        values = dict(data['values'])
        values.update({key: text for key in SWITCHES[name]})
        return _write(profile, values, data['armed'])
    return all([_put(addon, key, text) for key in SWITCHES[name]])


# ---- who is in use -> what Trakt does ---------------------------------------------------------------------------------

def reconcile(profile, trakt_signed, simkl_signed, addon):
    """Make Trakt's flags match the service in use. Returns 'paused', 'restored', 'switched' (the person turned Trakt back on by hand) or ''."""
    import watch_history_choice as wc
    use = wc.resolve(profile, trakt_signed, simkl_signed)
    there = is_paused(profile)
    if use == wc.SIMKL and trakt_signed:
        if not there:
            return 'paused' if pause(profile, addon) else ''
        if switched_on_by_hand(profile, addon):
            wc.write(profile, wc.TRAKT)
            return 'switched' if restore(profile, addon, keep_on=True) else ''
        data = _load(profile)
        if data is None or not data['armed']:      # a crash left it half done: finish
            return 'paused' if pause(profile, addon) else ''
        return ''
    if there and (use == wc.TRAKT or not simkl_signed):
        return 'restored' if restore(profile, addon) else ''
    return ''


def kodi_state():
    """(addon, trakt_signed, simkl_signed) asked of Kodi, or None when that cannot be done (host tests, Trakt not installed)."""
    try:
        import xbmc
        import xbmcaddon
        import more_token
        import setup_state
        if not xbmc.getCondVisibility('System.HasAddon(%s)' % ADDON):
            return None
        return xbmcaddon.Addon(ADDON), bool(setup_state.trakt_state(xbmc, xbmcaddon)[0]), bool(more_token.has('simkl', _profile(xbmc)))
    except Exception:
        return None


def _profile(xbmc):
    import xbmcvfs
    return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')


def apply(profile, state=None, log=None):
    """Called after the service in use changes, a sign-out, and from the service loop. `state` is (addon, trakt_signed, simkl_signed) (kodi_state() when None). Never raises."""
    try:
        state = kodi_state() if state is None else state
        if state is None:
            return ''
        result = reconcile(profile, state[1], state[2], state[0])
        if result and log:
            log('watch history: Trakt %s' % result)
        return result
    except Exception:
        return ''
