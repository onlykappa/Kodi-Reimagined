"""Windows only: the desktop cards for streaming from peers (board p2p-dialogs.png; windows/ui/peercard.py draws IOSWinPeers.xml).

The shared stream code asks for the same three things it asked of Kodi's plain boxes, so each has a stand-in with the same calls:
  ask(...)     the question before it starts (replaces Dialog().yesno in torrent_prompt.ask): True to go on.
  Progress()   create / update / iscanceled / close, in place of DialogProgress (the card draws the numbers from Window(home) IOSTorrent.*).
  another()    "No version started": True for Try another stream.
Every function returns None when the card cannot be shown (no Kodi, the skin lacks the file), and the caller then uses the plain box it used before.
"""
import os
import threading

FILE = 'IOSWinPeers.xml'
STOP, ANOTHER, CLOSE, CANCEL, YES = 9951, 9952, 9953, 9961, 9962
CARD_UP = 'KodiIOS.PeerCardUp'      # set while the wait card is up: the skin draws Elementum's own progress box invisible (kodisettings, Dialog_DialogConfirm.xml)
STOP_PROPERTY = 'KodiIOS.PeerStop'      # set by the Stop button in the skin (a window shown without a modal loop gets no script callbacks while the script sleeps)
BUTTONS = (9971, 9972, 9973)
LINK = 9974
FOCUS = {'ask': CANCEL, 'wait': STOP, 'failed': ANOTHER, 'info': 9971, 'addr': 9971}


def available():
    return os.name == 'nt'


def _window(mode, props, on_stop=None):
    import xbmcgui

    class Peers(xbmcgui.WindowXMLDialog):
        def onInit(self):
            for key, value in props.items():
                self.setProperty(key, value)
            self.setProperty('pe.mode', mode)
            try:
                self.setFocusId(FOCUS[mode])
            except Exception:
                pass

        def onClick(self, control):
            self.answer = control
            if control == STOP:
                if on_stop:
                    on_stop()
            elif control in (CANCEL, YES, ANOTHER, CLOSE) or control in BUTTONS or control == LINK:
                self.close()

        def onAction(self, action):
            if action.getId() in (9, 10, 92, 216, 247, 257, 275):    # back / escape: the safe answer
                self.answer = STOP if mode == 'wait' else CANCEL if mode == 'ask' else CLOSE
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
    """A generic card (mode 'info' or 'addr', board vpn-home-network.png). -> 1, 2 or 3 for the pill pressed, 4 for the small link, 0 for Back, None if it could not be shown."""
    if not available():
        return None
    try:
        win = _window(mode, props)
        win.doModal()
        answer = win.answer
        del win
        if answer in BUTTONS:
            return BUTTONS.index(answer) + 1
        return 4 if answer == LINK else 0
    except Exception as error:
        __import__('quiet').note('peer window info', error)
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


class Progress:
    """DialogProgress's calls over the card. Stop sets the cancel flag the stream loop polls (iscanceled); the card reads its numbers from Window(home)."""

    def __init__(self):
        self.win = None
        self.stopped = False

    def create(self, heading, text=''):
        try:
            import xbmcgui
            xbmcgui.Window(10000).clearProperty(STOP_PROPERTY)
            xbmcgui.Window(10000).setProperty(CARD_UP, '1')
            win = _window('wait', {}, on_stop=lambda: setattr(self, 'stopped', True))
            win.show()
            self.win = win
        except Exception as error:
            __import__('quiet').note('peer window wait', error)
            self.win = None

    def update(self, percent=0, text=''):
        pass     # the numbers come from IOSTorrent.* on Window(home); Elementum's own box is drawn invisible while the card is up (kodisettings) and passes the Stop click on to it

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
    box.create('Streaming from peers')
    return box if box.win is not None else None
