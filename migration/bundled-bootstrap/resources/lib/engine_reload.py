"""Windows: the engine takes a changed setting only when it is told to reload. Elementum's own service does that from Kodi's settings callback, and that cannot be relied on (PC,
2026-12-26, 13:43): the callback came within a second of our writes, but a sign-in token read differently in the same moment, so Elementum took both writes for a token refresh
and logged "Ignoring Elementum settings change". The engine then played for 40 s without the VPN's port and without DHT, and a shut can be missed the same way.

So whoever writes the engine's settings here also tells it: GET /reload answers only after the engine has read them and applied them to its session (0.2 to 0.7 s, measured), and
apply() writes down which settings it took. Elementum's own callback (migration/windows/engine_hold.settings_changed) then finds nothing new and does not reload a second time
under a running film; a change by the person is something new and is still loaded. Sign-in tokens never count as a change. Nothing here says anything about the VPN. Python 3.8."""
import source_fence  # noqa: F401  from the source folder the engine on this PC is out of reach
import hashlib
import os
import threading
import time
import urllib.request

URL = 'http://127.0.0.1:18220/reload'
AGAIN = 0.3                          # seconds before it is told a second time
SECONDS = 2.0                        # the longest wait for an answer
APPLIED = 'KodiIOS.EngineApplied'    # Home window property: which settings the engine has (a hash of them, no value)
BUSY = 'KodiIOS.EngineApplying'      # when apply() began: Kodi's add-ons do not share memory, so Elementum's service sees it here
TOKENS = ('trakt_token', 'trakt_refresh_token', 'trakt_token_expiry', 'simkl_token', 'simkl_refresh_token', 'simkl_token_expiry', 'mdblist_token', 'mdblist_refresh_token',
          'mdblist_token_expiry', 'scrob_token', 'scrob_refresh_token', 'scrob_token_expiry', 'opensubtitles_token', 'opensubtitles_token_expiry')      # monitor.py's own list
_LOCK = threading.Lock()


def _home():
    import xbmcgui
    return xbmcgui.Window(10000)


def settings_path():
    import xbmcvfs
    return xbmcvfs.translatePath('special://profile/addon_data/plugin.video.elementum/settings.xml')


def signature(path=None):
    """What the engine's settings are now, without the tokens; '' when that cannot be told."""
    import xml.etree.ElementTree as ET
    try:
        rows = sorted((s.get('id') or '', s.text or s.get('value') or '') for s in ET.parse(path or settings_path()).getroot().iter('setting') if s.get('id') not in TOKENS)
        return hashlib.sha1(repr(rows).encode('utf-8')).hexdigest()
    except Exception:
        return ''


def note(home=None, path=None):
    """An engine that is about to start reads its settings itself: these are the ones it will have."""
    try:
        (home or _home()).setProperty(APPLIED, signature(path))
    except Exception:
        pass


def has(home=None, path=None):
    """True when the engine is known to have exactly the settings as they are now."""
    now = signature(path)
    try:
        return bool(now) and (home or _home()).getProperty(APPLIED) == now
    except Exception:
        return False


def busy(home=None, clock=time.time):
    """True while someone is in apply(), here or in another add-on."""
    try:
        return -0.1 <= clock() - float((home or _home()).getProperty(BUSY) or 0) < SECONDS + 1
    except Exception:
        return False


def forget(home=None):
    """The engine's log shows it did not take the settings: has() is not true for them, so it is told again."""
    try:
        (home or _home()).clearProperty(APPLIED)
    except Exception:
        pass


def _get(url):
    with urllib.request.urlopen(url, timeout=SECONDS) as answer:
        answer.read()


def apply(home=None, path=None, get=None):
    """Tell the engine once. -> True when it answered, which it does after it has taken the settings."""
    with _LOCK:
        try:
            home = home or _home()
            until = time.monotonic() + SECONDS
            while busy(home) and time.monotonic() < until:      # one at a time, or an older answer would be written down over a newer one
                time.sleep(0.05)
            now = signature(path)      # before the engine reads them: a change that lands meanwhile still counts as new
            home.clearProperty(APPLIED)
            home.setProperty(BUSY, '%.3f' % time.time())
            try:
                (get or _get)(URL)
                home.setProperty(APPLIED, now)
            finally:
                home.clearProperty(BUSY)
            return True
        except Exception:
            return False


def opened(before, port, dht, wait, home=None, path=None, send=None):
    """Tell an engine that was just opened, and read its log for what it took; once more after a moment when it shows the old settings. before: engine_ready.mark() from before
    the settings were written. -> None when it did not answer, else what its log does not show ([] is proof). Settings that are not proven are never noted as taken."""
    import engine_ready
    if not apply(home, path, send):
        return None
    missing = engine_ready.proof(before, port, dht, wait)
    if any(name == 'DHT allowed' or 'port' in name for name in missing) and not wait(AGAIN):
        again = engine_ready.mark()
        if apply(home, path, send):
            missing = engine_ready.proof(again, port, dht, wait)
    if missing:
        forget(home)
    return missing


def shut(get, put, log=lambda text: None, home=None, path=None, send=None):
    """Lock the engine (engine_net.lock) and see to it that the running engine takes it at once. -> the settings that were changed. Nothing is sent when the engine is off, or
    already has them. What protects while it does not answer: it stays tied to the VPN's adapter, the callers pause its session first, and engine_net.Watch tells it again."""
    import engine_net
    import engine_want
    changed = engine_net.lock(get, put)
    if os.name != 'nt' or engine_want.off() or engine_want.starting() or (not changed and has(home, path)):
        return changed
    import engine_ready
    answered, took = False, None
    for again in (False, True):      # once more after a moment when its log shows the old settings
        if again:
            time.sleep(AGAIN)
        try:
            before = engine_ready.mark()
        except Exception:      # no log to read
            before = None
        answered = apply(home, path, send)
        took = engine_ready.locked(before) if answered and before else None
        if took is not False:
            break
    if took is False:
        forget(home)
        log('engine: the lock is written but its log shows DHT still allowed; it stays tied to the VPN and is told again')
    elif answered and before and took is None:      # it answered and its log says neither: not proven, so the watch tells it again
        forget(home)
        log('engine: the lock is written but its log does not show it yet; it stays tied to the VPN and is told again')
    elif answered:
        log('engine: the running engine took the lock (DHT off, 127.0.0.1 only)')
    else:
        log('engine: the lock is written but the engine did not answer; it stays tied to the VPN and is told again')
    return changed
