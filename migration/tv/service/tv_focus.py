"""On a TV something is always selected. A few pages open on a button that is hidden at that moment, or hide the one that is selected: Kodi then has no
selection, and the remote seems dead. This puts it on the first thing that is on the screen (the list is made by migration/tv/ui/arrows.py).
Coming back to a page whose rows are being filled again is the same: Kodi cannot select the row it left, so this waits for that row and selects it."""
import json
from pathlib import Path

EVERY = 0.25
PATIENCE = 2        # looks in a row before stepping in: a page that is still being filled gets its own chance first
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


def run(xbmc, monitor, log, path=None):
    pages = json.loads((path or Path(__file__).resolve().parents[1] / 'service.kodi.ios.bootstrap/tv_focus.json').read_text(encoding='utf-8'))
    seen, told, last = 0, set(), {}
    while not monitor.waitForAbort(EVERY):
        page = xbmc.getInfoLabel('Window.Property(xmlfile)').replace('\\', '/').rsplit('/', 1)[-1]
        if page not in pages:
            seen = 0
            continue
        places, current = pages[page], xbmc.getInfoLabel('System.CurrentControlID')
        target = lost(current, places, xbmc.getCondVisibility)
        if not target:
            seen = 0
            if current:
                last[page] = current
            continue
        seen += 1
        again = back(last.get(page), places, xbmc.getCondVisibility)
        if again:
            target = int(last[page])
        elif again is False and seen < RETURN:
            continue
        if seen >= PATIENCE:
            xbmc.executebuiltin('SetFocus(%d)' % target)
            last.pop(page, None)
            seen = 0
            if page not in told:
                told.add(page)
                log('Kodi TV: nothing was selected on %s, now %d' % (page, target))
