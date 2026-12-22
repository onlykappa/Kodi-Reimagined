"""A video window with nothing focused takes no key and no wheel tick (PC #119, T051: the wheel did nothing on the Drama list and on the genre tiles page).

The wheel is mapped to Up and Down. Kodi sends an Up or Down to the focused control; when none has focus it only tries the window's default control (50 on the video pages, the season chips,
which are hidden on a plain list), fails ("Control 50 ... asked to focus, but it can't") and the tick is lost. This watcher gives focus to the first visible list or grid that has items when the
window has none. Logs one line each time it acts (counts, no addresses). Compatible with Kodi's embedded Python 3.8.
"""
import time

WINDOWS = {10025: (60, 52, 53, 51), 1105: (5101,)}      # Videos (MyVideoNav.xml): episodes, episodes of a season page, poster grid, plain list; Search: the box


def pick(candidates, visible, items):
    """The first control that is visible and, for a list, has items; None when there is none."""
    for ident in candidates:
        if visible(ident) and (items(ident) > 0 or ident == 5101):
            return ident
    return None


def run(xbmc, monitor, log, clock=time.monotonic):
    """Never raises. Checks once a second; acts only after two checks in a row with nothing focused (a page that is just loading)."""
    state = {'empty': 0, 'last': 0.0}

    def number(label):
        try:
            return int(xbmc.getInfoLabel(label) or 0)
        except ValueError:
            return 0

    while not monitor.waitForAbort(1.0):
        try:
            for window, candidates in WINDOWS.items():
                if not xbmc.getCondVisibility('Window.IsActive(%d) + !System.HasActiveModalDialog + !Window.IsVisible(busydialog)' % window):
                    continue
                if xbmc.getInfoLabel('System.CurrentControlId'):
                    state['empty'] = 0
                    break
                state['empty'] += 1
                if state['empty'] < 2 or clock() - state['last'] < 5:
                    break
                target = pick(candidates, lambda i: xbmc.getCondVisibility('Control.IsVisible(%d)' % i), lambda i: number('Container(%d).NumItems' % i))
                if target:
                    state['last'], state['empty'] = clock(), 0
                    xbmc.executebuiltin('SetFocus(%d)' % target)
                    log('Kodi Windows focus rescue: window %d had no focus, gave it to control %d' % (window, target))
                break
        except Exception as error:
            log('Kodi Windows focus rescue: ' + type(error).__name__)
