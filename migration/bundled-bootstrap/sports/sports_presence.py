"""Whether a Sports page is open, kept on the Home window so the service, the add-on scripts and the pages all see the same answer.

Owner, build 1037 log 00858c55: after a game was watched and closed, tapping Sports did nothing while Crew and Loop kept searching in the background (the
search ran for three hours after Sports was last seen). The search now runs only while a Sports page is open: it stops when the last page closes and starts
again when one opens. A page that never closed (a hung script) counts as open, which is how it was before this.
"""
OPEN = 'KodiIOS.SportsPagesOpen'
CLOSED_AT = 'KodiIOS.SportsClosedAt'
CARD = 'KodiIOS.SportsOpeningWindow'   # the dialog id of the "Opening your game" card while it is up


def count(home):
    try:
        return max(0, int(home.getProperty(OPEN) or 0))
    except (TypeError, ValueError):
        return 0


def enter(home):
    home.setProperty(OPEN, str(count(home) + 1))
    home.clearProperty(CLOSED_AT)


def leave(home, now):
    left = max(0, count(home) - 1)
    home.setProperty(OPEN, str(left))
    if not left:
        home.setProperty(CLOSED_AT, str(now))


def is_open(home):
    return count(home) > 0


def close_stale_card(xbmc, home):
    """A Sports page is opening: an "Opening your game" card still on screen from an earlier game is closed (owner: it popped up over the Library page)."""
    window = home.getProperty(CARD)
    if window:
        home.clearProperty(CARD)
        try:
            xbmc.executebuiltin('Dialog.Close(%s,true)' % window)
        except Exception:
            pass
        return True
    return False
