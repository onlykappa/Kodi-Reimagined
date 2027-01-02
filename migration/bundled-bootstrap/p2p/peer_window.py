"""Windows only: the desktop cards for streaming from peers (board p2p-dialogs.png; windows/ui/peercard.py draws IOSWinPeers.xml).

The shared stream code asks for the same three things it asked of Kodi's plain boxes, so each has a stand-in with the same calls:
  ask(...)     the question before it starts (replaces Dialog().yesno in torrent_prompt.ask): True to go on.
  Progress()   create / update / iscanceled / close, in place of DialogProgress (the card draws the numbers from Window(home) IOSTorrent.*).
  another()    "No version started": True for Try another stream.
  skip(props)  the small card while a skip in a P2P film waits (p2p_skip.py).
The start card is drawn from p2p_start.py (board p2p-loader-01).
Every function returns None when the card cannot be shown (no Kodi, the skin lacks the file), and the caller then uses the plain box it used before.
"""
import os
import threading
from reimagined_words import t

FILE = 'IOSWinPeers.xml'
STOP, ANOTHER, CLOSE, CANCEL, YES = 9951, 9952, 9953, 9961, 9962
OTHER, BACK_TO, SKIP_STOP = 9954, 9955, 9956      # the link on a slow start; the skip card's two
OTHER_PROPERTY = 'KodiIOS.PeerAnother'      # set by the link, as STOP_PROPERTY is by Stop
SMALL, SMALL_UNDER = 'KodiIOS.PeerSmall', 1280      # Home window: Kodi's window is narrower than this, so the card is drawn larger, without the ring
CARD_UP = 'KodiIOS.PeerCardUp'      # set while the wait card is up: the skin draws Elementum's own progress box invisible (kodisettings, Dialog_DialogConfirm.xml)
STOP_PROPERTY = 'KodiIOS.PeerStop'      # set by the Stop button in the skin (a window shown without a modal loop gets no script callbacks while the script sleeps)
BUTTONS = (9971, 9972, 9973)
LINK = 9974
CHOICE = (9981, 9982, 9983, 9984)      # stacked pills: the 'choice' card
ROWS = (9985, 9986, 9987, 9988)        # stacked pills under explaining rows: the 'rows' card
FOCUS = {'ask': CANCEL, 'wait': STOP, 'failed': ANOTHER, 'info': 9971, 'addr': 9971, 'choice': CHOICE[0], 'rows': ROWS[0], 'skip': BACK_TO}


def available():
    return os.name == 'nt'


HEADING_SIZE, HEADING_ROOM = 46, 708      # peercard.py: the font wd_page and the width between the card's edges


def _window(mode, props, on_stop=None):
    import notifications_skin
    import xbmcgui
    if notifications_skin.text_width(props.get('pe.heading', ''), HEADING_SIZE, True) > HEADING_ROOM:
        props = dict(props, **{'pe.small': '1'})

    class Peers(xbmcgui.WindowXMLDialog):
        def onInit(self):
            for key, value in props.items():
                self.setProperty(key, value)
            self.setProperty('pe.mode', mode)
            try:
                self.setFocusId(FOCUS[mode] if mode != 'skip' or props.get('pe.back') else SKIP_STOP)
            except Exception:
                pass

        def onClick(self, control):
            self.answer = control
            if control == STOP:
                if on_stop:
                    on_stop()
            elif control in (OTHER, BACK_TO, SKIP_STOP):
                pass      # the skin sets a property, read by the loop
            elif control in (CANCEL, YES, ANOTHER, CLOSE, LINK) or control in BUTTONS + CHOICE + ROWS:
                self.close()

        def onAction(self, action):
            if action.getId() in (9, 10, 92, 216, 247, 257, 275):    # back / escape: the safe answer
                self.answer = STOP if mode == 'wait' else BACK_TO if mode == 'skip' else CANCEL if mode == 'ask' else CLOSE
                if mode == 'wait' and on_stop:
                    on_stop()      # Back is Stop
                if mode != 'skip' or props.get('pe.back'):
                    self.close()

    import xbmcaddon
    here = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    win = Peers(FILE, here, 'Default', '1080i')
    win.answer = None
    for key, value in props.items():      # set before it opens: a window shown without a modal loop gets onInit late (the script may be asleep in time.sleep)
        win.setProperty(key, value)
    win.setProperty('pe.mode', mode)
    return win


def ask(heading, body, status, yes):
    """The question card; True when Stream (the yes button) was pressed, False for Cancel or Back, None if the card could not be shown."""
    if not available():
        return None
    try:
        win = _window('ask', {'pe.heading': heading, 'pe.body': body, 'pe.status': status, 'pe.yes': yes})
        win.doModal()
        answer = win.answer
        del win
        return answer == YES
    except Exception as error:
        __import__('quiet').note('peer window ask', error)
        return None


def info(mode, props):
    """A generic card (mode 'info' or 'addr', board vpn-home-network.png). -> 1, 2 or 3 for the pill pressed, 4 for the small link, 0 for Back, None if it could not be shown.
    Modes 'choice' and 'rows' (boards v1.2/settings-14 and 15): up to four stacked pills, -> 1..4."""
    if not available():
        return None
    try:
        win = _window(mode, props)
        win.doModal()
        answer = win.answer
        del win
        for ids in (BUTTONS, CHOICE, ROWS):
            if answer in ids:
                return ids.index(answer) + 1
        return 4 if answer == LINK else 0
    except Exception as error:
        __import__('quiet').note('peer window info', error)
        return None


def busy(props, work):
    """A 'choice' card that stays up while work(cancelled) runs beside it; its one button or Back cancels. -> work's answer, None when cancelled or no card could be shown.

    This thread opens, watches and closes the card. It was doModal with the worker closing it: work that finished before the card had opened closed nothing, and the card
    stayed for good (2026-12-28, reproduced 4 of 4 in a test copy). Cancel also returns at once when the work does not answer."""
    if not available():
        return None
    try:
        import xbmc
        win = _window('choice', props)
        done = threading.Event()
        box = []

        def go():
            try:
                box.append(work(lambda: done.is_set() or win.answer is not None))
            except Exception as error:
                __import__('quiet').note('peer window work', error)
                box.append(False)
            done.set()
        worker = threading.Thread(target=go, daemon=True)
        monitor = xbmc.Monitor()
        win.show()
        worker.start()
        while not done.is_set() and win.answer is None:
            if monitor.waitForAbort(.1):      # the callbacks of the card (its button, Back) arrive while we wait here
                win.answer = CLOSE
        cancelled = win.answer is not None      # no del win here: after a cancel the worker may still be running, and it reads this window
        win.close()
        return None if cancelled or not box else box[0]
    except Exception as error:
        __import__('quiet').note('peer window busy', error)
        return None


def another():
    """The nothing-started card; True for Try another stream, False for Close, None if it could not be shown."""
    if not available():
        return None
    try:
        win = _window('failed', {})
        win.doModal()
        answer = win.answer
        del win
        return answer == ANOTHER
    except Exception as error:
        __import__('quiet').note('peer window failed', error)
        return None


def small():
    """Says on the home window whether Kodi's own window is a small one (the person may drag it while the card is up)."""
    import xbmcgui
    try:
        xbmcgui.Window(10000).setProperty(SMALL, '1' if 0 < xbmcgui.getScreenWidth() < SMALL_UNDER else '')
    except Exception as error:
        __import__('quiet').note('peer window size', error)


class SkipCard:
    def __init__(self, win, home):
        self.win, self.home = win, home

    def answer(self):
        """'back', 'stop', or None while nothing was pressed. Back and Esc are the same as Back to."""
        pressed = self.home.getProperty('KodiIOS.PeerSkip')
        return pressed or ('back' if self.win.answer == BACK_TO else 'stop' if self.win.answer == SKIP_STOP else None)

    def close(self):
        self.home.clearProperty('KodiIOS.PeerSkip')
        self.win.close()


def skip(props):
    """The skip card, open; None when it cannot be shown."""
    if not available():
        return None
    try:
        import xbmcgui
        home = xbmcgui.Window(10000)
        home.clearProperty('KodiIOS.PeerSkip')
        small()
        win = _window('skip', props)
        win.show()
        return SkipCard(win, home)
    except Exception as error:
        __import__('quiet').note('peer window skip', error)
        return None


class Progress:
    """DialogProgress's calls over the card. Stop sets the cancel flag the stream loop polls (iscanceled); the card reads its numbers from Window(home)."""

    def __init__(self):
        self.win = None
        self.stopped = False

    def create(self, heading, text=''):
        try:
            import xbmcgui
            xbmcgui.Window(10000).clearProperty(STOP_PROPERTY)
            xbmcgui.Window(10000).clearProperty(OTHER_PROPERTY)
            xbmcgui.Window(10000).setProperty(CARD_UP, '1')
            small()
            win = _window('wait', {}, on_stop=lambda: setattr(self, 'stopped', True))
            win.show()
            self.win = win
        except Exception as error:
            __import__('quiet').note('peer window wait', error)
            self.win = None

    def update(self, percent=0, text=''):
        small()
        try:      # the link goes when it is no longer slow: the focus is not left on nothing
            import xbmcgui
            if self.win is not None and self.win.getFocusId() == OTHER and not xbmcgui.Window(10000).getProperty('IOSTorrent.Link'):
                self.win.setFocusId(STOP)
        except Exception:
            pass
        # the numbers come from IOSTorrent.* on Window(home); Elementum's own box is drawn invisible while the card is up (kodisettings) and passes the Stop click on to it

    def another(self):
        """Try another stream was pressed on a slow start."""
        try:
            import xbmcgui
            return xbmcgui.Window(10000).getProperty(OTHER_PROPERTY) == '1'
        except Exception:
            return False

    def iscanceled(self):
        if self.stopped:
            return True
        try:
            import xbmcgui
            self.stopped = xbmcgui.Window(10000).getProperty(STOP_PROPERTY) == '1'
        except Exception:
            pass
        return self.stopped

    def close(self):
        win, self.win = self.win, None
        try:
            import xbmcgui
            xbmcgui.Window(10000).clearProperty(STOP_PROPERTY)
            xbmcgui.Window(10000).clearProperty(OTHER_PROPERTY)
            xbmcgui.Window(10000).clearProperty(CARD_UP)
            if win is not None:
                win.close()
        except Exception as error:
            __import__('quiet').note('peer window close', error)


def progress():
    """A Progress when the card can be shown, else None."""
    if not available():
        return None
    try:
        import xbmcgui   # noqa: F401
    except Exception:
        return None
    box = Progress()
    box.create(t('Streaming from peers'))
    return box if box.win is not None else None
