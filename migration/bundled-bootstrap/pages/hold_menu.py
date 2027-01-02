"""The hold menu (Version 1.2 board popups-01, approved by the owner 2026-12-23): what a held or right-clicked transfer, conversion or
queue row offers.

On Windows it is our own card (IOSHoldMenu.xml, drawn by migration/windows/ui/holdmenu.py): a title, a grey line under it, the choices
with their glyphs (Cancel ... in red), then Close. Everywhere else, and on a Windows skin without the card, it is Kodi's context menu
as before, so the phone is unchanged.

pick(title, sub, rows) -> the chosen row's index, or -1 for Close / Back. rows: [(label, action)]; the action picks the glyph and
the colour (GLYPHS, RED).
"""
import os
import time

from reimagined_words import t
WINDOW = 'IOSHoldMenu.xml'
MAX = 5
ROW0, CLOSE0 = 9711, 9720
BACK_KEYS = (9, 10, 92, 110)
ICONS = 'special://skin/extras/icons/'
GLYPHS = {'pause': 'pause.png', 'resume': 'play.png', 'speed': 'chart-line.png', 'cancel': 'xmark.png', 'cancel_all': 'xmark.png',
          'top': 'arrows-up-to-line.png', 'up': 'arrow-up.png', 'down': 'arrow-down.png', 'next': 'arrows-up-to-line.png', 'keep': 'check.png', 'stop': 'xmark.png'}
RED = ('cancel', 'cancel_all', 'stop')
AGAIN = 0.4      # seconds; kodi_menu. To be set by what a real Android phone needs between the two actions of one long press



def pressed(action):
    """Is this the long press (or right click) on a held row? It can arrive as Previous menu (10) too. On a PC 10 is also Esc, which means Back: Esc comes from a key and has its number, a press
    has none. Esc opened the menu of a poster and never left the page (Favourites on Windows, 2027-01-01). The phones stay as they were: there every 10 on a held row is the press."""
    code = action.getId()
    return code in (101, 117) or code == 10 and not (os.name == 'nt' and action.getButtonCode())


def line(kind, item, queued=0):
    """The grey line under the title: Downloading · 42%, Copying to Google Drive · 2 more waiting, Converting · 10%."""
    item = item or {}
    pct = item.get('progress', item.get('pct'))
    pct = ' \u00b7 %d%%' % int(pct) if isinstance(pct, (int, float)) and not isinstance(pct, bool) and 0 < pct <= 100 else ''
    if kind == 'down':
        return (t('Paused') if item.get('paused') else t('Downloading')) + pct
    if kind == 'up':
        words = t('Copying to Google Drive') if item.get('source') == 'debrid' else t('Uploading to Google Drive')
        return words + (t(' \u00b7 %d more waiting') % (queued - 1) if queued > 1 else '')
    if kind == 'conv':
        return (t('Paused') if item.get('paused') else t('Converting')) + pct
    return ''


def glyph(label, action):
    if action == 'toggle':
        action = 'resume' if str(label).startswith(('Resume', t('Resume'))) else 'pause'
    name = GLYPHS.get(action)
    return ICONS + name if name else ''


def properties(title, sub, rows):
    props = {'hm.title': title or '', 'hm.sub': sub or '', 'hm.count': str(min(len(rows), MAX))}
    for n in range(MAX):
        label, action = rows[n] if n < len(rows) else ('', '')
        props['hm.label.%d' % n] = label
        props['hm.glyph.%d' % n] = glyph(label, action) if label else ''
        props['hm.red.%d' % n] = '1' if action in RED else ''
    return props


def result(control, count):
    if ROW0 <= control < ROW0 + count:
        return control - ROW0
    return -1


def windows(xbmc=None, xbmcvfs=None):
    """True on Windows when the skin has the card."""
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


def note(text):
    try:
        import xbmc
        xbmc.log('Kodi iOS hold menu: ' + text, xbmc.LOGINFO)
    except Exception:      # noqa: BLE001 - a log line only
        pass


def kodi_menu(dialog, labels, clock=time.monotonic, log=note):
    """Kodi's own menu for a held row; the chosen index or -1. A phone sends two actions for one long press, and this menu closes on the second when it is open already
    (GUIDialogContextMenu.cpp: ACTION_CONTEXT_MENU): the menu vanished, and the next Cancel closed the page. Gone within AGAIN with nothing chosen, it opens once more, never twice."""
    began = clock()
    pick = dialog.contextmenu(list(labels))
    stood = clock() - began
    if pick >= 0 or stood > 2:
        return pick
    again = stood < AGAIN
    log('nothing chosen after %.2f s%s' % (stood, ', opened once more' if again else ''))
    return dialog.contextmenu(list(labels)) if again else pick


def pick(title, sub, rows, xbmcgui=None, xbmc=None, xbmcvfs=None, path=None, phone=None):
    """phone: the labels Kodi's menu shows instead (the phone's own words), when they differ from the card's."""
    rows = list(rows)[:MAX]
    if xbmcgui is None:
        import xbmcgui
    if not rows:
        return -1
    if not windows(xbmc, xbmcvfs):
        return kodi_menu(xbmcgui.Dialog(), list(phone) if phone else [label for label, _ in rows])
    if path is None:
        import xbmcaddon
        path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    props = properties(title, sub, rows)
    chosen = [-1]

    class Menu(xbmcgui.WindowXMLDialog):
        def onInit(self):
            for key, value in props.items():
                self.setProperty(key, value)
            self.setFocusId(ROW0)

        def onClick(self, control):
            chosen[0] = result(control, len(rows))
            self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                chosen[0] = -1
                self.close()

    menu = Menu(WINDOW, path, 'Default', '1080i')
    menu.doModal()
    del menu
    return chosen[0]
