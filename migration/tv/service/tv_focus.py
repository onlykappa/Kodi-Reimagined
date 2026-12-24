"""On a TV something is always selected. A few pages open on a button that is hidden at that moment, or hide the one that is selected: Kodi then has no
selection, and the remote seems dead. This puts it on the first thing that is on the screen (the list is made by migration/tv/ui/arrows.py).
Coming back to a page whose rows are being filled again is the same: Kodi cannot select the row it left, so this waits for that row and selects it."""
import json
from pathlib import Path

EVERY = 0.25
PATIENCE = 2        # looks in a row before stepping in: a page that is still being filled gets its own chance first
# No rows to wait for. The next-episode card is there for seconds only; the others opened on an X that a TV does not show.
AT_ONCE = ('IOSUpNext.xml', 'IOSTrackMenu.xml', 'IOSPictureMenu.xml', 'IOSNoticeDetail.xml', 'IOSLibraryItem.xml', 'IOSUpscaleCopy.xml', 'IOSPlayOnTV.xml')
RETURN = 16         # looks to wait for the row that was selected before the page was left


def lost(current, places, on_screen):
    """The control to select, or None when the selection is fine or this page is not known."""
    known = dict((str(ident), condition) for ident, condition in places)
    if current and (current not in known or not known[current] or on_screen(known[current])):
        return None
    for ident, condition in places:
        if str(ident) != current and (not condition or on_screen(condition)):
            return ident
    return None


def back(previous, places, on_screen):
    """True when the control that was selected on this page can be selected again; None when this page has no such control."""
    for ident, condition in places:
        if str(ident) == previous:
            return not condition or bool(on_screen(condition))
    return None


def place(xbmc, control):
    """Which title of a row is selected; 0 when the control is not a row."""
    text = xbmc.getInfoLabel('Container(%s).CurrentItem' % control) if control else ''
    return int(text) if text.isdigit() else 0


def run(xbmc, monitor, log, path=None):
    pages = json.loads((path or Path(__file__).resolve().parents[1] / 'service.kodi.ios.bootstrap/tv_focus.json').read_text(encoding='utf-8'))
    seen, told, last, shown, wanted, looks = 0, set(), {}, None, None, 0
    while not monitor.waitForAbort(EVERY):
        page = xbmc.getInfoLabel('Window.Property(xmlfile)').replace('\\', '/').rsplit('/', 1)[-1]
        if page != shown:           # just come back to a page: the title that was selected there is wanted again
            wanted, looks, shown = last.get(page), 0, page
        if page not in pages:
            seen = 0
            continue
        places, current = pages[page], xbmc.getInfoLabel('System.CurrentControlID')
        target = lost(current, places, xbmc.getCondVisibility)
        looks += 1
        if not target:
            seen = 0
            now = place(xbmc, current)
            if wanted and wanted[1] > 1 and looks <= RETURN and current == wanted[0] and now <= 1:      # Kodi filled the row again and stands at its start
                titles = xbmc.getInfoLabel('Container(%s).NumItems' % current)
                if titles.isdigit() and int(titles) >= wanted[1]:
                    xbmc.executebuiltin('SetFocus(%s,%d,absolute)' % (current, wanted[1] - 1))
                    wanted = None
                continue
            if wanted and (current != wanted[0] or now > 1 or looks > RETURN):
                wanted = None
            if current:
                last[page] = current, now
            continue
        seen += 1
        before = last.get(page, ('', 0))
        again = back(before[0], places, xbmc.getCondVisibility)
        if again:
            target = int(before[0])
        elif again is False and seen < RETURN and page not in AT_ONCE:
            continue
        if seen >= PATIENCE:
            if again:
                wanted, looks = before, 0
            else:
                last.pop(page, None)
            xbmc.executebuiltin('SetFocus(%d)' % target)
            seen = 0
            if page not in told:
                told.add(page)
                log('Kodi TV: nothing was selected on %s, now %d' % (page, target))
