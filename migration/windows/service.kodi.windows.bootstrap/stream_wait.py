"""Whether a person is waiting for a stream or watching one: background work holds back then (Advisor, 2026-12-26)."""
import time

SHOWING = 'Player.HasVideo | System.HasActiveModalDialog | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)'
BEAT = 10.0      # a stream try ticks KodiIOS.P2PBeat about every second


def waiting(xbmc, home=None, clock=time.time):
    """True from the pick (Kodi's spinner, then our card) until the video is gone again. `home` is Window(10000), for a try's heartbeat."""
    if xbmc.getCondVisibility(SHOWING):
        return True
    try:
        return bool(home) and clock() - float(home.getProperty('KodiIOS.P2PBeat') or 0) < BEAT
    except ValueError:
        return False
