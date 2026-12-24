"""On a TV something is always selected. A few pages open on a button that is hidden at that moment, or hide the one that is selected: Kodi then has no
selection, and the remote seems dead. This puts it on the first thing that is on the screen (the list is made by migration/tv/ui/arrows.py)."""
import json
from pathlib import Path

EVERY = 0.25
PATIENCE = 2        # looks in a row before stepping in: a page that is still being filled gets its own chance first


def lost(current, places, on_screen):
    """The control to select, or None when the selection is fine or this page is not known."""
    known = dict((str(ident), condition) for ident, condition in places)
    if current and (current not in known or not known[current] or on_screen(known[current])):
        return None
    for ident, condition in places:
        if str(ident) != current and (not condition or on_screen(condition)):
            return ident
    return None


def run(xbmc, monitor, log, path=None):
    pages = json.loads((path or Path(__file__).resolve().parents[1] / 'service.kodi.ios.bootstrap/tv_focus.json').read_text(encoding='utf-8'))
    seen, told = 0, set()
    while not monitor.waitForAbort(EVERY):
        page = xbmc.getInfoLabel('Window.Property(xmlfile)').replace('\\', '/').rsplit('/', 1)[-1]
        target = lost(xbmc.getInfoLabel('System.CurrentControlID'), pages.get(page, ()), xbmc.getCondVisibility) if page in pages else None
        seen = seen + 1 if target else 0
        if seen >= PATIENCE:
            xbmc.executebuiltin('SetFocus(%d)' % target)
            seen = 0
            if page not in told:
                told.add(page)
                log('Kodi TV: nothing was selected on %s, now %d' % (page, target))
