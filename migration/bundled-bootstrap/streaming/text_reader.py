"""The text reader (Version 1.2 board popups-04, approved by the owner 2026-12-23): one card for anything you only need to read.

show(heading, text, fallback=None): on Windows our card (IOSTextReader.xml, migration/windows/ui/textreader.py) with Close focused and Back the
same; a long text scrolls with a bar. Everywhere else, and on a Windows skin without the card, the caller's Kodi box (fallback, else Kodi's
text viewer), so the phone is unchanged.
"""
import math
import re

WINDOW = 'IOSTextReader.xml'
CLOSE0, BAR = 9790, 9782
MAX_LINES = 12
PER_LINE = 84          # characters on one line of the card (Inter 28 px on 1240 px)
BACK_KEYS = (9, 10, 92, 110)
MARKUP = re.compile(r'\[/?(?:B|I|COLOR[^\]]*|UPPERCASE|LOWERCASE|CAPITALIZE)\]', re.I)


def count_lines(text):
    """How many lines the text wraps to on the card."""
    total = 0
    for part in str(text or '').replace('[CR]', '\n').split('\n'):
        total += max(1, int(math.ceil(len(MARKUP.sub('', part)) / float(PER_LINE))))
    return total


def shape(text):
    """(tr.lines, tr.long)."""
    n = count_lines(text)
    return str(max(1, min(n, MAX_LINES))), '1' if n > MAX_LINES else ''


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


def show(heading, text, fallback=None, xbmcgui=None, xbmc=None, xbmcvfs=None, path=None):
    if not windows(xbmc, xbmcvfs):
        if fallback is not None:
            return fallback()
        if xbmcgui is None:
            import xbmcgui
        return xbmcgui.Dialog().textviewer(heading, text)
    if xbmcgui is None:
        import xbmcgui
    if path is None:
        import xbmcaddon
        path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    lines, long_text = shape(text)

    class Reader(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.setProperty('tr.title', heading or '')
            self.setProperty('tr.text', str(text or '').replace('\n', '[CR]'))
            self.setProperty('tr.lines', lines)
            self.setProperty('tr.long', long_text)
            self.setFocusId(CLOSE0 + int(lines))

        def onClick(self, control):
            if control != BAR:
                self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                self.close()

    reader = Reader(WINDOW, path, 'Default', '1080i')
    reader.doModal()
    del reader
