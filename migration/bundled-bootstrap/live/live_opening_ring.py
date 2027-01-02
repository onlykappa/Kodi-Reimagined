"""The Windows live channel opening card: shown at once when a channel is pressed, closed at the first picture (see migration/windows/ui/liveopening.py).
Only used where os.name == 'nt' (live.py asks); the phone has its own opening and never loads this. Every call is safe on None: a missing card must never stop a channel from playing."""
import time
from reimagined_words import t

WINDOW = 'IOSWinLiveOpening.xml'
BACK_ACTIONS = (9, 10, 92)       # ACTION_PREVIOUS_MENU, ACTION_NAV_BACK, ACTION_BACKSPACE-like back keys
STOP = 13                        # nothing plays yet: only this card hears it
CANCEL, RETRY, BACK = 9001, 9011, 9012
STAGES = ((1, 'Opening your channel', 'Finding a stream'), (2, 'Connecting', 'Reaching the stream'), (3, 'Starting playback', 'Almost there'))


def initials(name):
    words = [w for w in str(name or '').replace('-', ' ').split() if w[:1].isalnum()]
    return ''.join(w[0] for w in words[:2]).upper() or '?'


def props(card):
    """The card's properties from a channel card ({label, logo (a file), show, times, quality, meta2})."""
    card = card or {}
    logo = str(card.get('logo') or '')
    if logo.startswith(('http://', 'https://', 'image://')):
        logo = ''                         # only a saved file draws at once; the initials stand in until then
    now = card.get('show') or ''
    when = card.get('meta2') or ' · '.join(x for x in (card.get('times'), card.get('quality')) if x)
    line = ' · '.join(x for x in (now if now != (card.get('quality') or '') else '', card.get('times') or '') if x) or when
    return {'lo.logo': logo, 'lo.initials': initials(card.get('label')), 'lo.name': str(card.get('label') or ''), 'lo.now': line,
            'lo.stage': t(STAGES[0][1]), 'lo.sub': t(STAGES[0][2]), 'lo.step': '1', 'lo.failed': ''}


def show(xbmcgui, home, card=None):
    """Open the card (not modal) and return it, or None when the page could not be made."""
    try:
        class Ring(xbmcgui.WindowXMLDialog):
            cancelled = False
            retry = False

            def onClick(self, control):
                if control in (CANCEL, BACK):
                    self.cancelled = True
                    self.close()
                elif control == RETRY:
                    self.retry = True

            def onAction(self, action):
                if action.getId() in BACK_ACTIONS:
                    self.cancelled = True
                    self.close()
                elif action.getId() == STOP:
                    self.cancelled = True      # live._walk closes the card when the stream is closed: Kodi is stopping it now, and close() waits for Kodi with Python locked (8.8 s
                                               # with a silent server, small Kodi 2026-12-31; stuck_close, which ends such a wait, stood still too)

        ring = Ring(WINDOW, home, 'Default', '1080i')
        for key, value in props(card).items():
            ring.setProperty(key, value)
        ring.show()
        try:
            xbmcgui.Window(10000).setProperty('KodiIOS.LiveRing', '1')      # the skin's own busy spinner hides while this ring is up
        except Exception:
            pass
        return ring
    except Exception:
        return None


def stage(ring, step, text=None, sub=None):
    """Move the stage line and the marks (1 found, 2 connecting, 3 starting); `text` and `sub` replace the standard words (for "Trying another stream", "Stream 2 of 3")."""
    if ring is None:
        return
    try:
        default = next((s for s in STAGES if s[0] == step), STAGES[0])
        ring.setProperty('lo.step', str(step))
        ring.setProperty('lo.stage', text or t(default[1]))
        ring.setProperty('lo.sub', sub if sub is not None else t(default[2]))
    except Exception:
        pass


def focus(window, control, sleep=time.sleep):
    """The button that a property has just brought out can take the focus only once Kodi has drawn it (log: "asked to focus, but it can't")."""
    for _ in range(20):
        sleep(0.05)
        window.setFocusId(control)
        sleep(0.05)
        try:
            if window.getFocusId() == control:
                return
        except RuntimeError:      # nothing has the focus yet
            pass


def failed(ring):
    """Nothing started: the ring gives way to one message and two buttons."""
    if ring is None:
        return
    try:
        ring.setProperty('lo.failed', '1')
        ring.setProperty('lo.stage', t('This channel did not start'))
        ring.setProperty('lo.sub', t('Channels can be off air for a few minutes.'))
        ring.retry = False
        focus(ring, RETRY)
    except Exception:
        pass


def retrying(ring):
    """Back to the opening state after Try again."""
    if ring is None:
        return
    try:
        ring.setProperty('lo.failed', '')
        ring.retry = False
        stage(ring, 1)
        focus(ring, CANCEL)
    except Exception:
        pass


def on_top(ring, xbmc):
    """Kodi's busy circle comes up over this card while a stream opens, and Back pressed then only took that circle away. This card is the loader, so the circle goes (as on the
    Sports card)."""
    try:
        if ring is not None and xbmc.getCondVisibility('Window.IsActive(busydialog)'):
            xbmc.executebuiltin('Dialog.Close(busydialog,true)')      # true: without its fade. Kodi throws keys away during that fade, and a Back was lost (tester, 2026-12-31)
    except Exception:
        pass


def cancelled(ring):
    return bool(ring is not None and getattr(ring, 'cancelled', False))


def wants_retry(ring):
    return bool(ring is not None and getattr(ring, 'retry', False))


def wait_choice(ring, monitor, pause=0.25):
    """After a failure: wait for Try again ('retry') or Back / Esc ('back'); 'abort' when Kodi is closing."""
    while True:
        if monitor.waitForAbort(pause):
            return 'abort'
        if cancelled(ring):
            return 'back'
        if wants_retry(ring):
            return 'retry'


def close(ring, xbmc=None):
    """Close the card and, when `xbmc` is given, the pages still open behind it (the Live and Sports pages stay up while the card shows; Dialog.Close(all,true) is what lets the picture come to the front)."""
    if ring is None:
        return
    try:
        ring.close()
    except Exception:
        pass
    try:
        import xbmcgui
        xbmcgui.Window(10000).clearProperty('KodiIOS.LiveRing')
    except Exception:
        pass
    if xbmc is not None:
        try:
            xbmc.executebuiltin('Dialog.Close(all,true)')
        except Exception:
            pass
