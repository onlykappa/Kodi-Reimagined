"""Is Elementum's engine meant to be running (Sir, 2026-12-26: "can elementum be turned off until p2p is on for speed")? Windows; on the phone off() is always False.

The engine runs while P2P is on. With a debrid service in use P2P is off, but the older search route still asks the engine to look for sources (no peers: it stays locked), so
ensure_here() can ask for it: it then runs until KEEP seconds after the last such search. migration/windows/engine_hold.py starts and ends it and says on the Home window how far
it is. Nothing here opens the engine's network or says anything about the VPN: that is the gate's (elementum_download._torrent_gate). Python 3.8."""
import os
import time

import p2p_switch

STATE = 'KodiIOS.EngineState'      # Home window property. Nothing: not known (another version of the add-on, or Kodi has only just started), so the engine is asked as before
OFF, STARTING, UP, STOPPING, FAILED = 'off', 'starting', 'up', 'stopping', 'failed'
ASKED = 'KodiIOS.EngineAsked'      # time.time() of the last debrid search that needed it
KEEP = 900                         # a search may take 600 s (elementum_download.follow)
QUITTING = 'KodiIOS.Quitting'      # Kodi was told to quit (p2p_quit): from then on the engine is not wanted


def _home():
    import xbmcgui
    return xbmcgui.Window(10000)


def state(home=None):
    if os.name != 'nt':
        return ''
    try:
        return (home or _home()).getProperty(STATE)
    except Exception:
        return ''


def quitting(home=None):
    if os.name != 'nt':
        return False
    try:
        return bool((home or _home()).getProperty(QUITTING))
    except Exception:
        return False


def off(home=None):
    """True while it is off on purpose: nobody asks it anything then (Windows tries a closed local port for 2 s) and nothing is reported as broken.
    A phone has no engine (Version 1.5), so there it is always off."""
    if not p2p_switch.windows():
        return True
    return quitting(home) or state(home) in (OFF, STOPPING)


def starting(home=None):
    return state(home) == STARTING


def asked(home=None, clock=time.time):
    try:
        return -5 <= clock() - float((home or _home()).getProperty(ASKED) or 0) < KEEP
    except Exception:
        return False


def unask(home=None):
    if os.name == 'nt':
        try:
            (home or _home()).clearProperty(ASKED)
        except Exception:
            pass


def wanted(profile=None, home=None):
    """Cheap enough to ask twice a second: one small file and one window property."""
    return not quitting(home) and (p2p_switch.on(profile) or asked(home))


def ask(profile=None, home=None):
    """Something needs the engine now. -> False when it must stay off: P2P is off and no debrid service is in use."""
    if not p2p_switch.windows():
        return False      # a phone has no engine
    if p2p_switch.allowed(profile):
        return True
    import torrent_gate
    if not torrent_gate.debrid(profile):
        return False
    try:
        (home or _home()).setProperty(ASKED, '%.3f' % time.time())
    except Exception:
        return False
    return True


def wait_up(cancel=None):
    """Before the VPN question: an engine that is still coming up is waited for, so that question's answer is fresh when it is used. The engine being there never counts as an
    answer about the VPN. -> False only when cancelled."""
    if state() not in (OFF, STARTING, STOPPING):
        return True
    import elementum_engine
    elementum_engine.ensure_here(cancel=cancel)
    return not (cancel and cancel())
