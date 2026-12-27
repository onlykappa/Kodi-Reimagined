"""Movies and TV rows load in the background, not with the stop refresh (owner 2026-12-15: after a stream, Home's rows took about 15 s to fill).

Kodi reloads every Home row when playback stops, 0.4 s each, 9 or 10 of them for the Movies and TV tabs that are not showing. The skin gives those rows no source unless Portrait.Seen.<tab> is
set on Home (windows/ui/home.py, lazy_tab_rows). This watcher clears the marks when a video starts, so the stop refresh has nothing hidden to load, and sets them again a few seconds after Home
has filled, one tab at a time, so the tabs are ready before they are tapped. The tab's own button sets its mark too. Compatible with Kodi's embedded Python 3.8."""
import time

TABS = ('movies', 'tv')
QUIET = 6.0           # seconds Home has been filled and idle before the first tab loads
GAP = 8.0             # seconds between one tab's load and the next
POLL = 0.5


def mark(xbmc, tab):
    return xbmc.getInfoLabel('Window(Home).Property(Portrait.Seen.%s)' % tab) == '1'


def step(xbmc, state, now):
    """One poll. Returns the commands to run (builtins) and updates state."""
    playing = xbmc.getCondVisibility('Player.HasVideo')
    out = []
    if playing:
        state['quiet_since'] = None
        for tab in TABS:
            if mark(xbmc, tab):
                out.append('ClearProperty(Portrait.Seen.%s,home)' % tab)
        state['last_set'] = 0.0
        return out
    if xbmc.getCondVisibility('Window.IsActive(home)'):
        shown = xbmc.getInfoLabel('Window(Home).Property(Portrait.Tab)')
        if shown in TABS and not mark(xbmc, shown):
            # PC 2026-12-18: a live game played from the TV tab and stopped there; the tab came back with its preview pictures over empty lists (nothing could be
            # tapped) and stayed so, because only its button or the background reload below sets the mark again. The tab on screen reloads at once.
            state['last_set'] = now
            return ['SetProperty(Portrait.Seen.%s,1,home)' % shown]
    # Items, not 'not IsUpdating': on the same PC Container(5004) had its 21 items and still reported updating minutes after the stop, so this never went on.
    filled = xbmc.getCondVisibility('Window.IsActive(home)') and int(xbmc.getInfoLabel('Container(5004).NumItems') or 0) > 0
    if not filled:
        state['quiet_since'] = None
        return out
    if state.get('quiet_since') is None:
        state['quiet_since'] = now
    if now - state['quiet_since'] < QUIET or now - state.get('last_set', 0.0) < GAP:
        return out
    for tab in TABS:
        if not mark(xbmc, tab):
            state['last_set'] = now
            out.append('SetProperty(Portrait.Seen.%s,1,home)' % tab)
            break
    return out


def run(xbmc, monitor, log):
    state = {}
    while not monitor.abortRequested():
        try:
            for command in step(xbmc, state, time.monotonic()):
                xbmc.executebuiltin(command)
                log('Kodi Windows tab rows: %s' % command.split('(')[0] + ' ' + command.split('.')[-1].split(',')[0])
        except Exception:
            pass
        if monitor.waitForAbort(POLL):
            return
