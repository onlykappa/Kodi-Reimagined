"""Put a show page on its title block once its content has loaded. Compatible with Kodi's embedded Python 3.8.

Run as `RunScript(service.kodi.windows.bootstrap,showtop)` from the show page's onload. PC test 2026-12-12: opening a show from Home or TV landed scrolled down to the
episodes (a show opened from Search did not). The page's own two alarms at 3 s and 4 s move focus to Back and then Play, but the page is hidden until the folder has loaded,
and from Home the folder loads later than 4 s, so Play could not take focus. This waits (up to 20 s) for the page to be shown, then does the same two steps once.
"""
import time

CONTENT = 'Window.IsActive(videos) + [Container.Content(seasons) | Container.Content(episodes)] + Control.IsVisible(9002)'
IN_TITLE = 'Control.HasFocus(9001) | Control.HasFocus(9002) | Control.HasFocus(9003) | Control.HasFocus(9111) | Control.HasFocus(9112) | Control.HasFocus(61)'
STEP = 0.1              # poll while the page loads
MOVE = 0.15             # between the two focus moves
SETTLE = 0.4            # the page's own scroll animation (0.3 s) finishes before the cover is lifted
SETTLED = 'SetProperty(KodiWinSettled,1,videos)'   # lifts the cover the skin draws over a show page that was left scrolled down (see show.place): no visible bounce


PLACED = 'Control.HasFocus(9002) | Control.HasFocus(9003) | Control.HasFocus(9111) | Control.HasFocus(9112) | Control.HasFocus(61)'


def focus(ident, xbmc=None):
    """The page's timed focus moves, on a show page only. Asked on any other list, SetFocus of the hidden control left nothing focused: no tile ring, and Enter did nothing."""
    if xbmc is None:
        import xbmc
    if not xbmc.getCondVisibility(CONTENT) or xbmc.getCondVisibility(PLACED):
        return False               # not a show page, or already on the title block: the timed hop to Back and on would only be seen
    xbmc.executebuiltin('SetFocus(%d)' % int(ident))
    return True


def run(xbmc=None, monitor=None, clock=time.monotonic, wait=20.0):
    """True when focus was moved to the title block, False when it was already there, the page was left, or the page never loaded."""
    if xbmc is None:
        import xbmc
    if monitor is None:
        monitor = xbmc.Monitor()
    end = clock() + wait
    while clock() < end:
        if monitor.waitForAbort(STEP):
            return False
        if not xbmc.getCondVisibility('Window.IsActive(videos)'):
            return False
        if xbmc.getCondVisibility(CONTENT):
            break
    else:
        return False
    if xbmc.getCondVisibility(IN_TITLE):
        xbmc.executebuiltin(SETTLED)
        return False                       # already on the title block (the page's own alarms got there first)
    xbmc.executebuiltin('SetFocus(9001)')   # the grouplist only scrolls to Play when focus moves into it from outside
    if monitor.waitForAbort(MOVE):
        return False
    xbmc.executebuiltin('SetFocus(9002)')
    if not monitor.waitForAbort(SETTLE):
        xbmc.executebuiltin(SETTLED)
    return True
