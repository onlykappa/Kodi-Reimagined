"""A trail of what the person sees, for the PC logs (counts and ids only, never a title, a path or an account).

The PC reports that could not be explained from the log ("the header ignored my click", "the Providers list stops at row 2", "Backspace on the Trakt sheet left Accounts", "no gear in the
player") all lacked one thing: which window was on top and which control had focus at that moment. This thread writes a line whenever the window, the dialog on top or the focused control
changes. It looks four times a second, writes at most 6 lines a second and stops at LIMIT lines for the session. Compatible with Kodi's embedded Python 3.8.
"""
import time

LIMIT = 1500
PLAYER_CONTROLS = (7101, 7121, 7122, 7123, 7124)       # back, speed, audio, subtitles, gear: the gear question of PC #105


def describe(xbmc):
    """(window, dialog, control) as short text. Window names are Kodi's own ids; control is the focused control's id (empty when none)."""
    window = xbmc.getInfoLabel('System.CurrentWindow')
    control = xbmc.getInfoLabel('System.CurrentControlID')
    modal = 'dialog' if xbmc.getCondVisibility('System.HasActiveModalDialog') else ''
    return (window or '-', modal, control or '-')


def run(xbmc, monitor, log, clock=time.monotonic):
    """Runs for the life of Kodi on its own thread. Never raises."""
    last = None
    lines = 0
    window_seen = {}
    stamp = []
    while not monitor.waitForAbort(0.25):
        try:
            now = clock()
            state = describe(xbmc)
            if state == last:
                continue
            stamp = [t for t in stamp if now - t < 1.0]
            if len(stamp) >= 6:
                continue            # a burst (scrolling a list): the next change after the burst is logged
            stamp.append(now)
            if lines >= LIMIT:
                if lines == LIMIT:
                    log('Kodi Windows trail: stopped after %d lines' % LIMIT)
                    lines += 1
                continue
            last = state
            lines += 1
            extra = ''
            if state[0] == 'Video OSD' or state[0].lower().startswith('video osd'):
                if window_seen.get('osd') is None or now - window_seen['osd'] > 30:
                    window_seen['osd'] = now
                    extra = ' | player controls visible: ' + ','.join('%d=%s' % (i, 1 if xbmc.getCondVisibility('Control.IsVisible(%d)' % i) else 0) for i in PLAYER_CONTROLS)
            if xbmc.getCondVisibility('Window.IsActive(videos)'):
                # PC #139: "the grid starts Fall whatever tile is clicked": which position of how many the focused item is, and whether it is playable (numbers only, no title, no path)
                extra += ' | item %s of %s, playable %s' % (xbmc.getInfoLabel('Container.CurrentItem') or '-', xbmc.getInfoLabel('Container.NumItems') or '-',
                                                          1 if xbmc.getCondVisibility('!String.IsEmpty(ListItem.FileNameAndPath) + !ListItem.IsFolder') else 0)
            log('Kodi Windows trail: window "%s"%s, focus %s%s' % (state[0], ' + a dialog on top' if state[1] else '', state[2], extra))
        except Exception as error:
            log('Kodi Windows trail: ' + type(error).__name__)
            monitor.waitForAbort(5)
