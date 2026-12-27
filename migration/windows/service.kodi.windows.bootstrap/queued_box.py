"""After a download is queued on the PC, TMDb Helper's player finds nothing to play and Kodi shows a "Playback failed" box (#122 tester).
The box is wrong: the download was queued. This closes an OK box that appears within WINDOW seconds of a queued download. Nothing else is touched."""
import time

WINDOW = 12.0
PROP = 'KodiIOS.DownloadQueuedAt'


def due(stamp, now, window=WINDOW):
    """True while the queued-download stamp is fresh."""
    try:
        return 0 <= now - float(stamp) <= window
    except (TypeError, ValueError):
        return False


def run(xbmc, xbmcgui, monitor, log, sleep=None):
    home = xbmcgui.Window(10000)
    closed = 0
    while not monitor.abortRequested():
        if monitor.waitForAbort(0.4):
            break
        stamp = home.getProperty(PROP)
        if not stamp:
            continue
        if not due(stamp, time.time()):
            home.clearProperty(PROP)
            continue
        if xbmc.getCondVisibility('Window.IsActive(okdialog)'):
            xbmc.executebuiltin('Dialog.Close(okdialog,true)')
            closed += 1
            log('Kodi Windows queued box: closed a "Playback failed" box after a queued download (%d)' % closed)
            home.clearProperty(PROP)
