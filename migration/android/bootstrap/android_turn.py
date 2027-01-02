"""Android tablets: the app turns as the tablet is held, and its pages come from the folder for that direction. Phones stay upright (Sir, 2026-12-31: tablets come with 1.5).

Kodi picks a page's folder when it loads the page, so after a turn the skin is loaded once more. Our Kodi library has the built-in ReimaginedTurn for this
(migration/android/kodi/patch_source.py): `free` lets the tablet turn, `sideways` and `upright` say which folder the pages come from now. A library without it knows no
such command, and the app stays upright. While a film plays the screen belongs to the film, as on a phone.

Nothing happens as long as the package has no pages for a tablet held sideways (FOLDER)."""
from pathlib import Path

FOLDER = 'tablet'           # in the skin, beside `portrait` and `1080i`
LOOK, STEADY = .5, 3        # seconds between two looks; so many the same: Android takes a moment to turn back after a film
BUSY = 'Player.HasVideo | System.HasActiveModalDialog | Window.IsActive(startup)'      # a reload would close what the person has open


def sideways(xbmc):
    """How the screen stands, or None when Kodi does not say."""
    try:
        return int(xbmc.getInfoLabel('System.ScreenWidth')) > int(xbmc.getInfoLabel('System.ScreenHeight'))
    except ValueError:
        return None


def run(xbmc, skin, wait, ready, log, tablet=None):
    """The service's thread, until Kodi ends. ready(): the set-up is over."""
    if tablet is None:
        import portrait
        tablet = portrait.TABLET
    if not tablet or not (Path(skin) / FOLDER / 'Home.xml').is_file():
        return
    while not ready():
        if wait(1):
            return
    xbmc.executebuiltin('ReimaginedTurn(free)')
    pages, other = False, 0
    while not wait(LOOK):
        now = sideways(xbmc)
        other = other + 1 if now is not None and now != pages and not xbmc.getCondVisibility(BUSY) else 0
        if other >= STEADY:
            pages, other = now, 0
            log('Android tablet: turned, the pages are loaded %s' % ('sideways' if pages else 'upright'))
            xbmc.executebuiltin('ReimaginedTurn(%s)' % ('sideways' if pages else 'upright'), True)
            xbmc.executebuiltin('ReloadSkin()')
