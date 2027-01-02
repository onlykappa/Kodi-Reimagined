"""A page that is waiting for something on purpose (an episode list, the download engine) holds the loading circle (owner, 2026-11-30: "after I press Download Season it stops the
loading circle; it should continue until the list shows up"). busy_watchdog closes a circle nobody lowers after 2.5 s; while this hold is fresh it leaves it alone.
The hold expires by itself (MAX seconds), so a page that crashed cannot keep the circle up."""
import time

KEY = 'KodiIOS.BusyHold'
WATCH = 'KodiIOS.WatchHold'      # while set (with KEY), the loading dialog shows the get-it page's own backdrop and card (pages.busy_dialog) instead of the circle
MAX = 90
NEW = 'KodiIOS.CircleNew'        # on the phones, for the first TWICE seconds of a loading circle: a tap on it does nothing (pages.young_circle)
TWICE = 2        # seconds. Very many people tap Play twice: the second tap closed the circle, or the card that had just opened, and no film came (Android, 2027-01-01). Also back_shield.TWICE


def hold(window, now=None):
    window.clearProperty(WATCH)
    window.clearProperty(SHEET)
    window.setProperty(KEY, str(time.time() if now is None else now))


def release(window):
    window.clearProperty(KEY)
    window.clearProperty(WATCH)
    window.clearProperty(SHEET)


SHEET = 'KodiIOS.SheetHolds'        # while set, the loading dialog draws nothing: the quality sheet is the screen (pages.busy_dialog)
NAMES = ('busydialognocancel', 'busydialog')


LOWERED = 'KodiIOS.CircleLowered'      # our own code took busydialognocancel away (back_shield.pressed; cleared there before the next one is raised)
LOWERED_BUSY = 'KodiIOS.BusyLowered'   # the same for Kodi's own busydialog (back_shield.up)


def close_circle(xbmc, window, name):
    """Dialog.Close for one of NAMES, with a note that it was us. back_shield raises busydialognocancel before a card opens and takes its absence for a Back: with a saved search the quality was
    settled before the card's first word, opening() closed the circle, and the shield closed the card (the blink on the HOME PC and the laptop, 2027-01-01). No note for a circle that is gone
    already: that was a person's Back."""
    try:
        if name in NAMES and xbmc.getCondVisibility('Window.IsActive(%s)' % name):
            window.setProperty(LOWERED if name == NAMES[0] else LOWERED_BUSY, '1')
    except Exception:
        pass
    xbmc.executebuiltin('Dialog.Close(%s,true)' % name)


def sheet_holds(window, close=None):
    """A quality was chosen and the quality sheet stays on screen until the picture (owner, 2026-12-14: its pressed row turns and says Opening; no other card): the get-it copy goes
    (WatchHold), the loading dialog draws nothing (SHEET) and is closed (`close(name)`), so nothing covers the sheet. `release` and `sheet_free` undo it."""
    window.clearProperty(WATCH)
    window.setProperty(SHEET, '1')
    for name in NAMES:
        try:
            if close:
                close(name)
        except Exception:
            pass


def lower(window, stamp, close):
    """A play that began under the circle of the Stream tap (`stamp`: KEY as it was then) ended with nothing: that circle goes too. Only `opening` closed it, once a quality was settled: Cancel
    on the question left it over the page until Esc (HOME PC, 2027-01-01; a PC has no watchdog). Another stamp is the next film's circle, and busydialog is Kodi's own: both stay."""
    if not stamp or window.getProperty(KEY) != stamp:
        return False
    close(NAMES[0])
    return True


def sheet_free(window):
    window.clearProperty(SHEET)


def held(window, now=None):
    try:
        began = float(window.getProperty(KEY) or 0)
    except (TypeError, ValueError):
        return False
    return 0 <= (time.time() if now is None else now) - began < MAX
