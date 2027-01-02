"""The Exit card (IOSExit.xml, drawn by migration/windows/ui/exitcard.py). Compatible with Kodi's embedded Python 3.8.

Close hides the window and keeps transfers going; Restart and Quit stop everything. When transfers run, Quit and Restart ask once more.
"""
from shared import t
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
    restart = what == t('Restart')
    stops = t('It stops if you restart Kodi.') if restart else t('It stops if you quit Kodi.')
    one = count == 1
    pause = (t('%d transfer will pause.') if one else t('%d transfers will pause.')) % count
    if film:
        on = t('%s is playing on %s.') % film
        if count:
            note = (t('%s It stops if you quit Kodi, and %d transfer will pause. Close keeps everything going.') if one
                    else t('%s It stops if you quit Kodi, and %d transfers will pause. Close keeps everything going.')) % (on, count)
            return note, '%s %s %s' % (on, stops, pause)
        return t('%s It stops if you quit Kodi. Close keeps it going.') % on, '%s %s' % (on, stops)
    if count:
        note = (t('%d transfer is running. Close keeps it going. Quit or Restart pauses it until you open Kodi again.') if one
                else t('%d transfers are running. Close keeps them going. Quit or Restart pauses them until you open Kodi again.')) % count
        after = t('It continues the next time you open Kodi.') if one else t('They continue the next time you open Kodi.')
        return note, '%s %s' % (pause, after)
    return '', ''


def decide(action, state, what, busy):
    """Pure decision table: returns (next state, builtin or '' , what). Close and Cancel never ask; Quit/Restart ask only while transfers run."""
    if state == 'confirm':
        if action == 'keep':
            return 'ask', '', ''
        if action == 'confirm':
            return ('restarting' if what == t('Restart') else 'closing'), ('RestartApp' if what == t('Restart') else 'Quit'), what
        return state, '', what
    if action == 'close':
        return 'closing', 'Minimize', ''
    if action == 'cancel':
        return 'closing', '', ''
    if action in ('quit', 'restart'):
        label = t('Quit') if action == 'quit' else t('Restart')
        if busy:
            return 'confirm', '', label
        return ('restarting' if action == 'restart' else 'closing'), ('RestartApp' if action == 'restart' else 'Quit'), label
    return state, '', what


def show():
    import xbmc, xbmcgui, xbmcaddon, xbmcvfs

    class Card(xbmcgui.WindowXMLDialog):
        state, what, count, film, after = 'ask', '', 0, None, ''

        def onInit(self):
            self.count = transfers(xbmcgui.Window(10000))
            self.film = film_on_tv(xbmcgui.Window(10000))
            self.setProperty('Exit.busy', 'true' if self.count or self.film else '')
            self.setProperty('Exit.count', str(self.count))
            self.render()

        def render(self):
            self.setProperty('Exit.state', 'ask' if self.state == 'closing' else self.state)
            self.setProperty('Exit.what', self.what)
            again = self.what == t('Restart')
            self.setProperty('Exit.title', t('Restart Kodi?') if again else t('Quit Kodi?'))
            self.setProperty('Exit.anyway', t('Restart anyway') if again else t('Quit anyway'))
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
            if builtin == 'Minimize':
                self.after = builtin   # only when the card is gone: a hidden Kodi draws nothing, so its fade never ended and every key was refused
            elif builtin:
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
    after = card.after
    del card
    if after:
        xbmc.executebuiltin(after)
