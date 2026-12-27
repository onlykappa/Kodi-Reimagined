"""The TorBox key, kept in the app's own profile exactly like the AllDebrid key (debrid_token.py): owner-only file, the app's own sign-in outranks Umbrella's
setting `torboxtoken`, a key Umbrella holds is mirrored here, and the key lives only in the phone's profile folder: never in the repository, the IPA, a log or a diagnostic.

A sign-in made in the app is also handed to Umbrella (`share_with_umbrella`), so streams can use TorBox at once.
"""
import os

NAME = 'torbox.token'
OWN = 'torbox.own'          # present when the key was obtained by the app's own sign-in: it then wins over Umbrella's setting
UMBRELLA = 'plugin.video.umbrella'
SETTING = 'torboxtoken'
ENABLE = 'torbox.enable'


def _path(profile=None):
    if profile is None:
        try:
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        except Exception:
            return ''                         # no Kodi (or no profile): the mirror is simply off
    return os.path.join(str(profile), NAME)


def _umbrella():
    try:
        import xbmc, xbmcaddon
        # Kodi logs an error while constructing a missing add-on even when the exception is caught.
        if not xbmc.getCondVisibility('System.HasAddon(%s)' % UMBRELLA):
            return ''
        return (xbmcaddon.Addon(UMBRELLA).getSetting(SETTING) or '').strip()
    except Exception:
        return ''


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
    """The current TorBox key, or ''. `umbrella` is a function returning Umbrella's setting (tests pass one)."""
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


def share_with_umbrella(token, addon=None):
    """Put the app's own key into Umbrella (its `torboxtoken`, and `torbox.enable` on) so its source list asks TorBox too. `addon` is Umbrella's xbmcaddon.Addon
    (tests pass a fake). False when Umbrella is not there. Only a key Umbrella does not already hold is written."""
    try:
        if addon is None:
            import xbmc, xbmcaddon
            if not xbmc.getCondVisibility('System.HasAddon(%s)' % UMBRELLA):
                return False
            addon = xbmcaddon.Addon(UMBRELLA)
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
        if addon is None:
            import xbmc, xbmcaddon
            if not xbmc.getCondVisibility('System.HasAddon(%s)' % UMBRELLA):
                return False
            addon = xbmcaddon.Addon(UMBRELLA)
        if token and (addon.getSetting(SETTING) or '').strip() == token:
            addon.setSetting(SETTING, '')
            addon.setSetting(ENABLE, 'false')
            return True
    except Exception:
        pass
    return False


def sync_umbrella(profile=None, addon=None):
    """Give Umbrella the app's own key once when Umbrella holds none (same as debrid_token.sync_umbrella). True when it wrote."""
    try:
        if not own(profile):
            return False
        if addon is None:
            import xbmc, xbmcaddon
            if not xbmc.getCondVisibility('System.HasAddon(%s)' % UMBRELLA):
                return False
            addon = xbmcaddon.Addon(UMBRELLA)
        if (addon.getSetting(SETTING) or '').strip():
            return False
        return share_with_umbrella(_read(_path(profile)), addon)
    except Exception:
        return False
