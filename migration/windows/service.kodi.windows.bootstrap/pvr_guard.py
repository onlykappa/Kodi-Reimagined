"""The stock "No PVR add-on enabled" box never stays (item F). Kodi shows it when anything opens its Live TV or Radio window and no PVR add-on is installed: a stray key (a media key,
a typed letter that matches a Live TV shortcut) or a tab that points at that window. This app's Live is its own page and has no PVR add-on, so the box only confuses.
A watcher closes an OK box whose heading or text names PVR, and logs one line (a count, no text). Any other OK box is left alone. Compatible with Kodi's embedded Python 3.8.
"""
import time

STRINGS = (19296, 19272)       # Kodi's own "No PVR add-on enabled" heading and its body text


def is_pvr_box(heading, text, known=()):
    """True when the OK box is Kodi's PVR notice: its heading or text is one of the localized strings, or says PVR in either."""
    for part in (heading or '', text or ''):
        low = part.lower()
        if part and (part in known or 'pvr' in low or 'live tv' in low and 'add-on' in low):
            return True
    return False


def run(xbmc, monitor, log, clock=time.monotonic):
    """Never raises. Looks 5 times a second (the box is gone within about 0.2 s)."""
    known = ()
    try:
        known = tuple(xbmc.getLocalizedString(i) for i in STRINGS)
    except Exception:
        pass
    closed = 0
    while not monitor.waitForAbort(0.2):
        try:
            if not xbmc.getCondVisibility('Window.IsActive(okdialog)'):
                continue
            if is_pvr_box(xbmc.getInfoLabel('Control.GetLabel(1)'), xbmc.getInfoLabel('Control.GetLabel(9)'), known):
                xbmc.executebuiltin('Dialog.Close(okdialog,true)')
                closed += 1
                log('Kodi Windows PVR guard: closed the stock "no PVR add-on" box (%d)' % closed)
                monitor.waitForAbort(1.0)
        except Exception as error:
            log('Kodi Windows PVR guard: ' + type(error).__name__)
            monitor.waitForAbort(5)
