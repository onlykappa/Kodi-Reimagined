"""The pick list (Version 1.2 board popups-02, approved by the owner 2026-12-23): one card for every "choose one" question.

On Windows it is our own card (IOSPickList.xml, drawn by migration/windows/ui/picklist.py): the question, the choices (a grey line under
each when given, a tick on the one in use), then Close; a long list scrolls with a bar and opens at the ticked row. Everywhere else, and on
a Windows skin without the card, the caller's own Kodi box runs as before (fallback), so the phone is unchanged.

select(heading, labels, preselect=-1, details=None, fallback=None) -> the chosen index, or -1 for Close / Back.
"""
WINDOW = 'IOSPickList.xml'
LIST, LIST2, CLOSE0 = 9741, 9742, 9760
MAX_ROWS = {0: 6, 1: 5}
BACK_KEYS = (9, 10, 92, 110)


def shape(count, lines):
    """(pl.shape, pl.long) for count choices."""
    shown = max(1, min(count, MAX_ROWS[lines]))
    return '%d_%d' % (lines, shown), '1' if count > MAX_ROWS[lines] else ''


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


def select(heading, labels, preselect=-1, details=None, fallback=None, xbmcgui=None, xbmc=None, xbmcvfs=None, path=None):
    labels = [str(label) for label in labels]
    if xbmcgui is None:
        import xbmcgui
    if not windows(xbmc, xbmcvfs):
        if fallback is not None:
            return fallback()
        return xbmcgui.Dialog().select(heading, labels, preselect=preselect)
    if not labels:
        return -1
    if path is None:
        import xbmcaddon
        path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    lines = 1 if details and any(details) else 0
    ident = LIST2 if lines else LIST
    form, long_list = shape(len(labels), lines)
    chosen = [-1]

    class Pick(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.setProperty('pl.title', heading or '')
            self.setProperty('pl.shape', form)
            self.setProperty('pl.long', long_list)
            items = []
            for n, label in enumerate(labels):
                item = xbmcgui.ListItem(label, (details[n] if lines and n < len(details) else '') or '')
                item.setProperty('ticked', '1' if n == preselect else '')
                items.append(item)
            control = self.getControl(ident)
            control.reset()
            control.addItems(items)
            if 0 <= preselect < len(labels):
                control.selectItem(preselect)
            self.setFocusId(ident)

        def onClick(self, control):
            if control == ident:
                chosen[0] = self.getControl(ident).getSelectedPosition()
            else:
                chosen[0] = -1
            self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                chosen[0] = -1
                self.close()

    pick = Pick(WINDOW, path, 'Default', '1080i')
    pick.doModal()
    del pick
    return chosen[0] if 0 <= chosen[0] < len(labels) else -1
