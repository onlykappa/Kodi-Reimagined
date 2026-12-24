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


def film_on_tv(window, now=None):
    """(film, TV) while a film plays on the TV from this PC (playontv_ui.film_props), else None."""
    import time
    try:
        if window.getProperty('kw.tv.film') and 0 <= (now or time.time()) - float(window.getProperty('kw.tv.beat') or 0) < 25:
            return window.getProperty('kw.tv.film'), window.getProperty('kw.tv.tv')
    except (TypeError, ValueError):
        pass
    return None


def words(count, film, what=''):
    """(the amber note, the second question's line): one question for the film on the TV and the transfers together, never two in a row (board airplay-01, screen 6)."""
    some = '%d transfer%s' % (count, '' if count == 1 else 's')
    ends = 'It stops if you %s Kodi.' % ('restart' if what == 'Restart' else 'quit')
    if film:
        on = '%s is playing on %s.' % film
        if count:
            return ('%s It stops if you quit Kodi, and %s will pause. Close keeps everything going.' % (on, some), '%s %s %s will pause.' % (on, ends, some))
        return '%s It stops if you quit Kodi. Close keeps it going.' % on, '%s %s' % (on, ends)
    if count:
        return ('%s %s running. Close keeps %s going. Quit or Restart pauses %s until you open Kodi again.' % ((some, 'is', 'it', 'it') if count == 1 else (some, 'are', 'them', 'them')),
                '%s will pause. %s the next time you open Kodi.' % (some, 'It continues' if count == 1 else 'They continue'))
    return '', ''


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
        state, what, count, film = 'ask', '', 0, None

        def onInit(self):
            self.count = transfers(xbmcgui.Window(10000))
            self.film = film_on_tv(xbmcgui.Window(10000))
            self.setProperty('Exit.busy', 'true' if self.count or self.film else '')
            self.setProperty('Exit.count', str(self.count))
            self.render()

        def render(self):
            self.setProperty('Exit.state', 'ask' if self.state == 'closing' else self.state)
            self.setProperty('Exit.what', self.what)
            note, question = words(self.count, self.film, self.what)
            self.setProperty('Exit.note', note)
            self.setProperty('Exit.question', question)
            key = 'confirm' if self.state == 'confirm' else ('ask_busy' if self.count or self.film else 'ask')
            if self.state in ('ask', 'confirm'):
                try:
                    self.setFocusId(FIRST[key])
                except Exception:
                    pass

        def onClick(self, control):
            action = ACTIONS.get(control)
            if not action:
                return
            self.state, builtin, self.what = decide(action, self.state, self.what, self.count or self.film)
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
