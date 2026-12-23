"""Loading and progress (Version 1.2 board popups-03, approved by the owner 2026-12-23).

progress() -> Kodi's DialogProgress, or on Windows our card (IOSLoading.xml, migration/windows/ui/loadingcard.py) with the same calls:
create(heading, message), update(percent, message), iscanceled(), close(). The card's lines come from what the caller already says:
the bold line is what it is doing (create's message, else its heading); update's message gives the item and, when it reads "22 of 40",
the count under the bar. Cancel and Back set the flag the caller polls, so Cancel really stops the wait.

background() -> Kodi's DialogProgressBG, or on Windows the same box marked as ours (Note) so the skin draws the corner note (screen 4).
The phone, and a Windows skin without the card, keep Kodi's boxes.
"""
import re

WINDOW = 'IOSLoading.xml'
BAR, CANCEL = 9821, 9822
BACK_KEYS = (9, 10, 92, 110)
NOTE = 'KodiIOS.Note'
CARD_UP = 'KodiIOS.CardUp'      # set while our loading card is on screen
COUNT = re.compile(r'\(?\b(\d+) of (\d+)\b\)?')


def lines(message):
    """(item, count) from an update message: 'Finding X · S01E02 (3 of 9)' -> ('Finding X · S01E02', '3 of 9')."""
    text = str(message or '').replace('[CR]', ' ').strip()
    found = COUNT.search(text)
    if not found:
        return text, ''
    count = '%s of %s' % (found.group(1), found.group(2))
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
        try:
            self.xbmcgui.Window(10000).setProperty(CARD_UP, '1')      # the plain busy circle waits behind our card (windows/ui/watch.py hide_for_card)
        except Exception:
            pass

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
        try:
            self.xbmcgui.Window(10000).clearProperty(CARD_UP)
        except Exception:
            pass
        if win is not None:
            win.close()


class Note(object):
    """Kodi's DialogProgressBG, marked as ours while it runs so the skin draws the corner note."""

    def __init__(self, real, xbmcgui):
        self._real, self._home = real, xbmcgui.Window(10000)

    def create(self, heading, message=''):
        self._home.setProperty(NOTE, '1')
        return self._real.create(heading, message)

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


def background(xbmcgui=None, xbmc=None, xbmcvfs=None):
    if xbmcgui is None:
        import xbmcgui
    real = xbmcgui.DialogProgressBG()
    return Note(real, xbmcgui) if windows(xbmc, xbmcvfs) else real
