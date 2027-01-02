"""Which Watch history service is in use (owner rule 2026-12-22, replacing "both on at once"): ONE at a time, Trakt or Simkl. The first one signed in is "In use" by itself; the other stays
signed in but is PAUSED until the person turns it on, which turns the first one off. This mirrors debrid_choice.py: one word in a small file in the app's profile, and nothing here knows Kodi
except the profile folder lookup (host tests pass a folder).

The sync side asks `active(profile, trakt_signed, simkl_signed)` ('trakt', 'simkl' or '' for none) before it marks, resumes or imports, and `set_active(profile, key)` changes it.
This module itself never touches script.trakt's or TMDb Helper's settings: pausing Simkl only stops the app's own Simkl work, and pausing Trakt is watch_history_pause.py (called by set_active and tap)."""
import json
import os
import tempfile
from reimagined_words import t
from file_lock import replace as atomic_replace

NAME = 'watch_history_use.json'
TRAKT, SIMKL, OFF = 'trakt', 'simkl', 'off'
ORDER = (TRAKT, SIMKL)
LABEL = {TRAKT: 'Trakt', SIMKL: 'Simkl'}


def path(profile=None):
    if profile is None:
        try:
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        except Exception:
            return ''
    return os.path.join(str(profile), NAME)


def read(profile=None):
    """The saved word ('trakt', 'simkl', 'off') or '' when nothing readable is saved."""
    where = path(profile)
    if not where:
        return ''
    try:
        with open(where, 'r', encoding='utf-8') as handle:
            use = json.loads(handle.read()).get('use')
    except (OSError, ValueError, AttributeError):
        return ''
    return use if use in (TRAKT, SIMKL, OFF) else ''


def write(profile, value):
    """Save 'trakt', 'simkl' or 'off'. True when saved."""
    where = path(profile)
    if not where or value not in (TRAKT, SIMKL, OFF):
        return False
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.use-')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                handle.write(json.dumps({'use': value}))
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


def resolve(profile, trakt_signed, simkl_signed):
    """'trakt', 'simkl', 'off' (the person turned both off) or '' (nothing signed in). The first service signed in becomes the one in use and is remembered; a saved service that is no
    longer signed in gives way to the other one that is. Trakt wins a tie (both signed in and nothing saved: an existing Trakt user adds Simkl later)."""
    signed = {TRAKT: bool(trakt_signed), SIMKL: bool(simkl_signed)}
    saved = read(profile)
    if saved == OFF and any(signed.values()):
        return OFF
    if saved in signed and signed[saved]:
        return saved
    pick = next((key for key in ORDER if signed[key]), '')
    if pick and pick != saved:
        write(profile, pick)
    return pick


def active(profile, trakt_signed, simkl_signed):
    """The service in use: 'trakt', 'simkl' or '' for none (nothing signed in, or both turned off)."""
    use = resolve(profile, trakt_signed, simkl_signed)
    return '' if use == OFF else use


def set_active(profile, key):
    """Make `key` the one in use (the other is paused). 'off' pauses both. True when saved. Trakt's own switches follow (watch_history_pause: paused while Simkl is in use, put back after)."""
    done = write(profile, key)
    if done:
        _follow(profile)
    return done


def _follow(profile):
    """Pause or restore Trakt's flags for the service now in use. Quiet when Kodi or Trakt is not there (host tests)."""
    try:
        import watch_history_pause
        watch_history_pause.apply(profile)
    except Exception:
        pass


def after_tap(tapped, signed, use):
    """The word after the switch of `tapped` is pressed. `signed` is {'trakt': bool, 'simkl': bool}, `use` what resolve() said. A service not signed in does nothing; the one in use turns
    off (both paused); a paused one turns on and the other turns off."""
    if not signed.get(tapped):
        return use
    return OFF if use == tapped else tapped


def tap(profile, tapped, trakt_signed, simkl_signed):
    """Flip the switch of `tapped`. Returns the service in use afterwards ('' for none)."""
    signed = {TRAKT: bool(trakt_signed), SIMKL: bool(simkl_signed)}
    use = resolve(profile, trakt_signed, simkl_signed)
    new = after_tap(tapped, signed, use)
    if new != use:
        write(profile, new)
        _follow(profile)
    return '' if new == OFF else new


def rows(signed, use):
    """What Accounts shows for each signed-in service: {key: {'pill': 'on' | 'off', 'sub': text}}. 'sub' is "In use" or "Paused · Trakt is in use" ("Paused" when none is)."""
    out = {}
    for key in ORDER:
        if not signed.get(key):
            continue
        if use == key:
            out[key] = {'pill': 'on', 'sub': t('In use')}
        else:
            other = next((LABEL[k] for k in ORDER if k != key and use == k), '')
            out[key] = {'pill': 'off', 'sub': t('Paused \u00b7 %s is in use') % other if other else t('Paused')}
    return out
