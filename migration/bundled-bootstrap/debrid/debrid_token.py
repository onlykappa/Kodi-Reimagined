"""The AllDebrid key, kept in the app's own profile so removing or breaking Umbrella does not take it away.

Umbrella stays the place you sign in: its setting `alldebridtoken` is read first, so a fresh sign-in or a new key is picked up at once.
Every successful read is mirrored into the app's profile (alldebrid.token, owner-only file); when Umbrella is missing, disabled or
empty, that copy is used. The key lives only in the phone's profile folder: never in the repository, the IPA, a log or a diagnostic.
"""
import os

NAME = 'alldebrid.token'
OWN = 'alldebrid.own'          # present when the key was obtained by the app's own sign-in: it then wins over Umbrella's setting
UMBRELLA = 'plugin.video.umbrella'
SETTING = 'alldebridtoken'
ENABLE = 'alldebrid.enable'


def _path(profile=None):
    if profile is None:
        try:
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        except Exception:
            return ''                         # no Kodi (or no profile): the mirror is simply off
    return os.path.join(str(profile), NAME)


_CACHE = {'at': -1e9, 'value': None}
WAIT = 2.0               # seconds a read of Umbrella's setting may take before the mirrored copy is used instead
FRESH = 20.0             # seconds a good read is reused


def _read_umbrella():
    try:
        import xbmc, xbmcaddon
        # Kodi logs an error while constructing a missing add-on even when the exception is caught.
        if not xbmc.getCondVisibility('System.HasAddon(%s)' % UMBRELLA):
            return ''
        return (xbmcaddon.Addon(UMBRELLA).getSetting(SETTING) or '').strip()
    except Exception:
        return ''


def _umbrella(wait=None, clock=None, read=None):
    """Umbrella's key, or '' (then the mirrored copy is used). Kodi's add-on settings call can block for many seconds while Kodi is busy (owner log, iPhone 7: the peer
    tries froze 9 s+ here, "stuck: debrid_token.py:31 _umbrella"), so it runs on a helper thread, is waited for at most WAIT seconds, and a good answer is reused for FRESH seconds."""
    import threading, time
    now = (clock or time.monotonic)()
    if _CACHE['value'] and now - _CACHE['at'] < FRESH:
        return _CACHE['value']
    box = {}
    def run():
        box['v'] = (read or _read_umbrella)()
    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(WAIT if wait is None else wait)
    if 'v' in box:
        if box['v']:
            _CACHE['value'], _CACHE['at'] = box['v'], now      # only a real key is kept: a sign-out or a new key shows within FRESH seconds
        return box['v']
    return _CACHE['value'] or ''            # no answer in time: the last good one, else nothing (the mirrored copy then answers)


def _read(path):
    if not path:
        return ''
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            return handle.read().strip()
    except OSError:
        return ''


def _write(path, token):
    from private_file import write
    return write(path, token)


def save_own(token, profile=None):
    """Store a key from the app's own sign-in (owner-only file plus a marker that it outranks Umbrella's setting)."""
    path = _path(profile)
    token = str(token or '').strip()
    if not path or not token or not _write(path, token):
        return False
    return _write(os.path.join(os.path.dirname(path), OWN), '1')


def clear(profile=None):
    """Sign out: remove the stored key and the marker (Umbrella's own setting is never touched)."""
    path = _path(profile)
    if not path:
        return False
    for name in (path, os.path.join(os.path.dirname(path), OWN)):
        try:
            os.unlink(name)
        except FileNotFoundError:
            pass
        except OSError:
            return False
    return True


def own(profile=None):
    path = _path(profile)
    return bool(path) and os.path.exists(os.path.join(os.path.dirname(path), OWN)) and bool(_read(path))


def get(profile=None, umbrella=None):
    """The current AllDebrid key, or ''. `umbrella` is a function returning Umbrella's setting (tests pass one)."""
    path = _path(profile)
    if own(profile):
        return _read(path)               # the app's own sign-in outranks Umbrella's setting
    live = (umbrella or _umbrella)()
    if live:
        if _read(path) != live:
            _write(path, live)               # mirror a new or changed sign-in
        return live
    return _read(path)


def has(profile=None, umbrella=None):
    return bool(get(profile, umbrella))


def _umbrella_addon(addon=None):
    if addon is not None:
        return addon
    import xbmc, xbmcaddon
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % UMBRELLA):
        return None
    return xbmcaddon.Addon(UMBRELLA)


def share_with_umbrella(token, addon=None):
    """Put the app's own key into Umbrella (its `alldebridtoken`, and `alldebrid.enable` on) so its source list asks AllDebrid too. Before this the app's own
    sign-in was used only by the app's own downloads (ISSUE-488); Umbrella streamed only with a key typed into Umbrella. `addon` is Umbrella's xbmcaddon.Addon
    (tests pass a fake). False when Umbrella is not there."""
    try:
        addon = _umbrella_addon(addon)
        if addon is None or not token:
            return False
        if (addon.getSetting(SETTING) or '').strip() != token:
            addon.setSetting(SETTING, token)
        if addon.getSetting(ENABLE) != 'true':
            addon.setSetting(ENABLE, 'true')
        return True
    except Exception:
        return False


def unshare_from_umbrella(token, addon=None):
    """Sign out: take the key out of Umbrella only when it is the very key this app put there (a key the owner typed into Umbrella stays)."""
    try:
        addon = _umbrella_addon(addon)
        if addon is not None and token and (addon.getSetting(SETTING) or '').strip() == token:
            addon.setSetting(SETTING, '')
            addon.setSetting(ENABLE, 'false')
            return True
    except Exception:
        pass
    return False


def sync_umbrella(profile=None, addon=None):
    """A phone that signed in through the app before keys were shared: give Umbrella the app's own key once, only when Umbrella holds none. True when it wrote."""
    try:
        if not own(profile):
            return False
        addon = _umbrella_addon(addon)
        if addon is None or (addon.getSetting(SETTING) or '').strip():
            return False
        return share_with_umbrella(_read(_path(profile)), addon)
    except Exception:
        return False
