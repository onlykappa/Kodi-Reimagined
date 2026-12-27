"""Loading and progress (Version 1.2 board popups-03, approved by the owner 2026-12-23).

progress() -> Kodi's DialogProgress, or on Windows our card (IOSLoading.xml, migration/windows/ui/loadingcard.py) with the same calls:
create(heading, message), update(percent, message), iscanceled(), close(). The card's lines come from what the caller already says:
the bold line is what it is doing (create's message, else its heading); update's message gives the item and, when it reads "22 of 40",
the count under the bar. Cancel and Back set the flag the caller polls, so Cancel really stops the wait.

background() -> Kodi's DialogProgressBG, or on Windows the same box marked as ours (Note) so the skin draws the corner note (screen 4).
The phone, and a Windows skin without the card, keep Kodi's boxes.
"""
import re
from reimagined_words import t

WINDOW = 'IOSLoading.xml'
RING = 'IOSRing.xml'      # the plain circle, no card and no words (Windows)
BAR, CANCEL = 9821, 9822
BACK_KEYS = (9, 10, 92, 110)
NOTE = 'KodiIOS.Note'
COUNT = re.compile(r'\(?\b(\d+) of (\d+)\b(?: ([kKMGT]B)\b)?\)?')   # with its unit, when it counts a download


def lines(message):
    """(item, count) from an update message: 'Finding X · S01E02 (3 of 9)' -> ('Finding X · S01E02', '3 of 9'); '40 of 95 MB' -> ('', '40 of 95 MB')."""
    text = str(message or '').replace('[CR]', ' ').strip()
    found = COUNT.search(text)
    if not found:
        return text, ''
    count = t('%s of %s') % (found.group(1), found.group(2)) + (' ' + found.group(3) if found.group(3) else '')
    item = (text[:found.start()] + text[found.end():]).strip()
    item = re.sub(r'^[\s\u00b7\-:]+|[\s\u00b7\-:]+$', '', item)
    return item, count


def windows(xbmc=None, xbmcvfs=None):
    try:
        if xbmc is None:
            import xbmc
        if not xbmc.getCondVisibility('System.Platform.Windows'):
            return False
        if xbmcvfs is None:
            import xbmcvfs
        return bool(xbmcvfs.exists('special://skin/1080i/' + WINDOW))
    except Exception:
        return False


class Card(object):
    """DialogProgress's calls over our card."""

    def __init__(self, xbmcgui, path):
        self.xbmcgui, self.path = xbmcgui, path
        self.win, self.stopped = None, False

    def create(self, heading, message=''):
        card = self

        class Window(self.xbmcgui.WindowXMLDialog):
            def onInit(self):
                self.setFocusId(CANCEL)

            def onClick(self, control):
                if control == CANCEL:
                    card.stopped = True

            def onAction(self, action):
                if action.getId() in BACK_KEYS:
                    card.stopped = True

        self.win = Window(WINDOW, self.path, 'Default', '1080i')
        self.win.setProperty('ld.title', message or heading or '')
        self.win.setProperty('ld.sub', '')
        self.win.setProperty('ld.count', '')
        self.win.show()

    def update(self, percent=0, message=''):
        if self.win is None:
            return
        if message:
            item, count = lines(message)
            self.win.setProperty('ld.sub', item)
            self.win.setProperty('ld.count', count)
        try:
            self.win.getControl(BAR).setPercent(max(0, min(100, int(percent or 0))))
        except Exception:
            pass

    def iscanceled(self):
        return self.stopped

    def close(self):
        win, self.win = self.win, None
        if win is not None:
            win.close()


class Ring(Card):
    """The same calls over the plain loading circle: nothing is written on it, and Back sets the flag the caller polls."""

    def create(self, heading, message=''):
        card = self

        class Window(self.xbmcgui.WindowXMLDialog):
            def onAction(self, action):
                if action.getId() in BACK_KEYS:
                    card.stopped = True

        self.win = Window(RING, self.path, 'Default', '1080i')
        self.win.show()

    def update(self, percent=0, message=''):
        pass


class Note(object):
    """Kodi's DialogProgressBG with our mark on its heading, so the skin draws the corner note for this box and no other.

    The mark is a no-break space at the end of the heading (it draws nothing), and the Home property holds the same heading: the skin shows the note only
    while the box on screen has that very heading. A script that dies takes its box with it (Kodi closes it); the property may stay, but no other add-on's
    heading equals it."""
    MARK = '\u00a0'

    def __init__(self, real, xbmcgui):
        self._real, self._home = real, xbmcgui.Window(10000)

    def _ours(self, heading):
        heading = str(heading or '') + self.MARK
        self._home.setProperty(NOTE, heading)
        return heading

    def create(self, heading, message=''):
        return self._real.create(self._ours(heading), message)

    def update(self, percent=0, heading='', message=''):
        return self._real.update(percent, self._ours(heading) if heading else '', message)    # Kodi keeps the old heading for an empty one

    def close(self):
        self._home.clearProperty(NOTE)
        return self._real.close()

    def __getattr__(self, name):
        return getattr(self._real, name)


def _path():
    import xbmcaddon
    return xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')


def progress(xbmcgui=None, xbmc=None, xbmcvfs=None, path=None):
    if xbmcgui is None:
        import xbmcgui
    if not windows(xbmc, xbmcvfs):
        return xbmcgui.DialogProgress()
    return Card(xbmcgui, path if path is not None else _path())


def ring(xbmcgui=None, xbmc=None, xbmcvfs=None, path=None):
    """The plain circle where the skin has it, else what progress() gives."""
    if xbmcgui is None:
        import xbmcgui
    if windows(xbmc, xbmcvfs):
        check = xbmcvfs
        if check is None:
            import xbmcvfs as check
        if check.exists('special://skin/1080i/' + RING):
            return Ring(xbmcgui, path if path is not None else _path())
    return progress(xbmcgui, xbmc, xbmcvfs, path)


def background(xbmcgui=None, xbmc=None, xbmcvfs=None):
    if xbmcgui is None:
        import xbmcgui
    real = xbmcgui.DialogProgressBG()
    return Note(real, xbmcgui) if windows(xbmc, xbmcvfs) else real
