"""The Exit card (IOSExit.xml, drawn by migration/windows/ui/exitcard.py). Compatible with Kodi's embedded Python 3.8.

Close hides the window and keeps transfers going; Restart and Quit stop everything. When transfers run, Quit and Restart ask once more.
"""
ACTIONS = {9801: 'close', 9811: 'close', 9802: 'restart', 9812: 'restart', 9803: 'quit', 9813: 'quit', 9804: 'cancel', 9814: 'cancel', 9821: 'keep', 9822: 'confirm'}
FIRST = {'ask': 9801, 'ask_busy': 9811, 'confirm': 9821}


def transfers(window):
    """How many transfers run, from the same Home properties the bell reads (0 when none)."""
    if not window.getProperty('Notices.Active'):
        return 0
    try:
        return max(1, int(window.getProperty('Notices.Count') or 1))
    except ValueError:
        return 1


def decide(action, state, what, busy):
    """Pure decision table: returns (next state, builtin or '' , what). Close and Cancel never ask; Quit/Restart ask only while transfers run."""
    if state == 'confirm':
        if action == 'keep':
            return 'ask', '', ''
        if action == 'confirm':
            return ('restarting' if what == 'Restart' else 'closing'), ('RestartApp' if what == 'Restart' else 'Quit'), what
        return state, '', what
    if action == 'close':
        return 'closing', 'Minimize', ''
    if action == 'cancel':
        return 'closing', '', ''
    if action in ('quit', 'restart'):
        label = 'Quit' if action == 'quit' else 'Restart'
        if busy:
            return 'confirm', '', label
        return ('restarting' if action == 'restart' else 'closing'), ('RestartApp' if action == 'restart' else 'Quit'), label
    return state, '', what


def show():
    import xbmc, xbmcgui, xbmcaddon, xbmcvfs

    class Card(xbmcgui.WindowXMLDialog):
        state, what, count = 'ask', '', 0

        def onInit(self):
            self.count = transfers(xbmcgui.Window(10000))
            self.setProperty('Exit.busy', 'true' if self.count else '')
            self.setProperty('Exit.count', str(self.count))
            self.render()

        def render(self):
            self.setProperty('Exit.state', 'ask' if self.state == 'closing' else self.state)
            self.setProperty('Exit.what', self.what)
            key = 'confirm' if self.state == 'confirm' else ('ask_busy' if self.count else 'ask')
            if self.state in ('ask', 'confirm'):
                try:
                    self.setFocusId(FIRST[key])
                except Exception:
                    pass

        def onClick(self, control):
            action = ACTIONS.get(control)
            if not action:
                return
            self.state, builtin, self.what = decide(action, self.state, self.what, self.count)
            self.render()
            if self.state == 'closing':
                self.close()
            if builtin:
                if builtin == 'RestartApp':
                    xbmc.sleep(900)   # the "Restarting Kodi" card shows for a moment before the window goes
                if builtin in ('RestartApp', 'Quit') and xbmc.getCondVisibility('System.Platform.Windows'):
                    import quitter
                    quitter.press(xbmcgui.Window(10000), xbmcvfs.translatePath('special://xbmc/'), xbmcvfs.translatePath('special://profile/'), builtin == 'RestartApp',
                                  xbmc.Player().isPlayingVideo(), lambda text: xbmc.log(text, xbmc.LOGINFO))
                xbmc.executebuiltin(builtin)

        def onAction(self, action):
            if action.getId() in (9, 10, 92):   # back / previous menu: same as Cancel
                self.close()

    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    card = Card('IOSExit.xml', path, 'Default', '1080i')
    card.doModal()
    del card
