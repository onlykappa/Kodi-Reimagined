"""Keep the highlight where the pointer is after a Search page reloads under it (owner photo, 2026-12-12: the pointer sat on one poster, the highlight on another).

Kodi picks the item under the pointer only when the pointer MOVES. When a result grid fills or reloads (a new search, coming back from a title) its selection goes back to the first poster
and a pointer that is not moving never takes it back. So when the number of results in the Search page's lists changes while the pointer was used a moment ago, the pointer is moved one pixel
and back (Windows only), which Kodi counts as movement and reselects the item under it. A pointer that is not over a poster changes nothing; a person using the arrow keys has no
recent pointer activity (System.IdleTime counts keyboard too, so the nudge only happens within PRESENT seconds of any input and only when the list changed). Compatible with Python 3.8.
"""
import os

SEARCH_WINDOW = 1105
LISTS = (5200, 5201, 5202)
PRESENT = 6            # seconds since any input for the person to count as present
MOUSEEVENTF_MOVE = 0x0001


def nudge():
    """Move the pointer by one pixel and back. Returns True when it was done."""
    if os.name != 'nt':
        return False
    import ctypes
    mouse_event = ctypes.windll.user32.mouse_event
    mouse_event(MOUSEEVENTF_MOVE, 1, 0, 0, 0)
    mouse_event(MOUSEEVENTF_MOVE, -1, 0, 0, 0)
    return True


def changed(before, now):
    """True when the results of some list changed: a different count that is not an empty list."""
    return before is not None and before != now and any(count > 0 for count in now)


def run(xbmc, monitor, log, doit=nudge):
    """Runs for the life of Kodi on its own thread. Never raises."""
    if os.name != 'nt' and doit is nudge:
        return
    before = None
    count = 0
    while not monitor.waitForAbort(0.3):
        try:
            if not xbmc.getCondVisibility('Window.IsActive(%d)' % SEARCH_WINDOW):
                before = None
                continue
            now = tuple(int(xbmc.getInfoLabel('Container(%d).NumItems' % ident) or 0) for ident in LISTS)
            if changed(before, now) and not xbmc.getCondVisibility('System.IdleTime(%d)' % PRESENT):
                if doit():
                    count += 1
                    if count <= 5:
                        log('Kodi Windows pointer nudge: results changed %s -> %s, pointer moved 1 px and back (%d)' % (before, now, count))
            before = now
        except Exception as error:
            log('Kodi Windows pointer nudge: ' + type(error).__name__)
            monitor.waitForAbort(5)
