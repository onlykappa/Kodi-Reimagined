"""The Episodes list opens on its first row (owner 2026-12-17: every show and season opens at the top with episode 1 visible; this replaces item D of 2026-12-14, which put the
cursor on the first unwatched episode and scrolled the list there). The cursor of a list Kodi remembered from an earlier visit is brought back to row 1. The first unwatched row is only logged.

Control 60 is the page's episode list. Once it has rows, this puts its cursor on row 1, without taking focus (Control.Move moves the cursor of a list that does not
have focus; the title block keeps focus). It acts once per list (folder and row count) and never while the list has focus. Logs one line per list: how many rows and the first unwatched row (numbers only). Compatible with Kodi's embedded Python 3.8.
"""
import time

LIST = 60
LIMIT = 400


def first_unwatched(counts):
    """Index of the first row whose play count is empty or 0; 0 when every row is watched or there are none."""
    for index, value in enumerate(counts):
        if str(value or '0').strip() in ('0', ''):
            return index
    return 0


def run(xbmc, monitor, log, clock=time.monotonic):
    """Never raises. Looks four times a second."""
    done = None
    while not monitor.waitForAbort(0.25):
        try:
            if not xbmc.getCondVisibility('Window.IsActive(videos) + Control.IsVisible(%d)' % LIST):
                done = None if not xbmc.getCondVisibility('Window.IsActive(videos)') else done
                continue
            try:
                rows = int(xbmc.getInfoLabel('Container(%d).NumItems' % LIST) or 0)
            except ValueError:
                rows = 0
            if rows <= 0 or xbmc.getCondVisibility('Container(%d).IsUpdating | Control.HasFocus(%d)' % (LIST, LIST)):
                continue
            key = (xbmc.getInfoLabel('Container(%d).FolderPath' % LIST), rows)
            if key == done:
                continue
            done = key
            counts = [xbmc.getInfoLabel('Container(%d).ListItemAbsolute(%d).PlayCount' % (LIST, i)) for i in range(min(rows, LIMIT))]
            index = first_unwatched(counts)
            try:
                current = int(xbmc.getInfoLabel('Container(%d).CurrentItem' % LIST) or 1)
            except ValueError:
                current = 1
            log('Kodi Windows episodes: %d rows, opened on row 1 (was %d), first unwatched row %d' % (rows, current, index + 1))
            if current != 1:
                xbmc.executebuiltin('Control.Move(%d,%d)' % (LIST, 1 - current))
        except Exception as error:
            log('Kodi Windows episodes: ' + type(error).__name__)
            monitor.waitForAbort(5)
