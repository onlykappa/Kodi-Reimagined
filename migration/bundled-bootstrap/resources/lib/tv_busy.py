"""Windows: Play was pressed on this PC while a film is on the TV (board airplay-01-hide-and-pill, screen 5). Only Stop on the Playing on TV page may end that film, so the press
starts nothing and one card says why. The phone never sets these marks, so there this always answers "go on"."""
import os
import time

BEAT, FILM, TV, WANTED = 'kw.tv.beat', 'kw.tv.film', 'kw.tv.tv', 'kw.tv.wanted'
ALIVE = 25          # seconds after its last sign the film on the TV counts as gone (playontv_ui.alive)


def film(window, now=None):
    """(film, TV) while one plays there, else None."""
    try:
        if not window.getProperty(FILM) or not 0 <= (now or time.time()) - float(window.getProperty(BEAT) or 0) < ALIVE:
            return None
    except (TypeError, ValueError):
        return None
    return window.getProperty(FILM), window.getProperty(TV)


def blocks(title='', xbmc=None, xbmcgui=None, windows=None):
    """True: a film is on the TV and the card is on its way; the caller starts nothing. Anything unexpected: False, so a play is never held up by this."""
    if not (os.name == 'nt' if windows is None else windows):
        return False
    try:
        if xbmc is None:
            import xbmc
        if xbmcgui is None:
            import xbmcgui
        window = xbmcgui.Window(10000)
        if film(window) is None:
            return False
        window.setProperty(WANTED, str(title or ''))
        xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,tvbusy)')
        xbmc.log('Kodi Windows play on TV: a play on this PC was held back, a film is on the TV', xbmc.LOGINFO)
        return True
    except Exception:   # noqa: BLE001
        return False
