"""Back at the moment a window of ours opens, in a script Kodi is waiting for (a tap on a film: TMDb Helper's play route).

While Kodi waits for such a script its busy circle is up, and Back on that circle cancels the script: Kodi's main thread then waits for Python's lock. A script's window opens
the other way round: show() and doModal() wait for the main thread and keep Python locked (WindowDialogMixin.cpp, Kodi 21.3). Both at once is a hang for good (tester's dump,
2026-12-31; shown again in a small Kodi). A Back a moment later ended the script and left its window on the screen, dead.

So before a window opens, Kodi's other circle, the one Back does not cancel, goes on top, and the script waits with Python free until Kodi has put it there. From then on nobody
cancels the script while its window opens; the circle goes when the window is there. Was the script cancelled before that, it ends here and opens nothing.

While Kodi cancels a script its main thread holds the drawing lock for up to 5 s: a getCondVisibility() then stands still, and Kodi with it (measured in the small Kodi). So the
question whether Back ended the script comes before each of those too. An item for a list is built with offscreen=True for the same reason.

On a phone the cards of such a script also take no tap for its first two seconds (TWICE): that is the second of two quick taps on Play. It hit the button around the card that had just
opened, and the card was gone (Android run 53163454669). The card's Cancel and Back always count.

install() is for scripts Kodi waits for only. Kodi's own boxes (xbmcgui.Dialog) let go of Python and need none of this."""
import os
import secrets
import sys
import time

CIRCLE = 'busydialognocancel'
BUSY = 'busydialog'
ROUNDS = 3          # A Back and our circle can be handled in one pass of Kodi's: it cancels only at the end of that pass, takes its own circle away, makes one more pass and then waits
PAUSE = 0.02        # for Python. With one answer waited for, the small Kodi still hung (1 in 26). Three answers, apart, are three passes.
LIMIT = 15.0        # seconds: Kodi does not answer at all (it is closing a film). Opening a window then would lock Python for as long.
ENABLED = 'System.AddonIsEnabled('
LOWERED = 'KodiIOS.CircleLowered'      # = busy_hold.LOWERED: when our own code took the circle away
LOWERED_BUSY = 'KodiIOS.BusyLowered'   # = busy_hold.LOWERED_BUSY: the same for Kodi's own circle
CANCELLED = 'kr.cancelled'      # held_back.py: the person ended this start, so Kodi's "Playback failed" box is closed when it follows
ENDED = 'kr.ended'              # held_back.py: when it handed on the Back that ends a start. Kodi tells a script only once, and only what listens by then
TWICE = 2.0         # seconds, = busy_hold.TWICE: the same for the loading circle
CANCELS = (9811, 9813)      # Cancel on both cards (watch_get.CANCEL, stream_quality.CANCEL and CANCEL_BUSY)
TOUCH = os.name != 'nt'      # a PC's mouse and keys stay as they are
_now = {}


class Ears:
    """Kodi's Monitor of this run, which also hears that the run was given up (let_go.py: Back then never reaches Kodi)."""
    def __init__(self, monitor, given_up):
        self.monitor, self.given_up = monitor, given_up

    def abortRequested(self):
        return self.given_up() or self.monitor.abortRequested()

    def waitForAbort(self, seconds):
        return self.given_up() or self.monitor.waitForAbort(seconds)


class Shield:
    def __init__(self, xbmc, home, monitor, limit=LIMIT, clock=time.monotonic):
        self.xbmc, self.home, self.monitor, self.limit, self.clock = xbmc, home, monitor, limit, clock
        self.ours = False

    def up(self):
        """Back cannot cancel this script any more, or SystemExit: it is cancelled already (what Kodi itself would raise in it a moment later). That is asked first and in between:
        while Kodi cancels a script its other answers wait up to 5 s."""
        if self.monitor.abortRequested():
            self.leave('Back ended the script')
        there = lambda name: self.xbmc.getCondVisibility('Window.IsActive(%s)' % name)
        self.home.clearProperty(LOWERED_BUSY)
        waited_for = there(BUSY)
        self.ours = not there(CIRCLE)      # one that is up already belongs to somebody else and stays
        if self.ours:
            self.home.clearProperty(LOWERED)      # a note from before this circle; no times: Windows' clock stands still for 16 ms, and the circle can go in the same step
            self.xbmc.executebuiltin('ActivateWindow(%s)' % CIRCLE)
        end = self.clock() + self.limit
        for _ in range(ROUNDS):
            self.round(end)
        # Kodi's circle is gone: a Back, unless it was our own watchdog, which closes it after 2.5 s on the phones (iPhone 1403, run 53156561611: Play on a film's page started nothing)
        if self.monitor.abortRequested() or waited_for and not there(BUSY) and not self.home.getProperty(LOWERED_BUSY):
            self.leave('Back ended the script')

    def round(self, end):
        """Until Kodi's main thread has done what it was handed so far."""
        name = 'KodiIOS.Shield.%s' % secrets.token_hex(6)      # a name of its own, as p2p_direct.probe
        self.xbmc.executebuiltin('SetProperty(%s,1,home)' % name)
        while True:
            if self.monitor.waitForAbort(PAUSE):
                self.leave('Back ended the script')
            if self.home.getProperty(name):
                break
            if self.clock() >= end:
                self.leave('Kodi does not answer')
        self.home.clearProperty(name)

    def leave(self, why):
        self.down()
        over(self.xbmc, self.home, why)

    def pressed(self):
        """Back on our circle takes it away: it was meant for what is opening. Not when our own code took it away meanwhile (busy_hold.close_circle)."""
        return self.ours and not self.xbmc.getCondVisibility('Window.IsActive(%s)' % CIRCLE) and not self.home.getProperty(LOWERED)

    def down(self):
        if self.ours:
            self.ours = False
            self.xbmc.executebuiltin('Dialog.Close(%s,true)' % CIRCLE)


def began():
    """When this run began, as time.time(): Kodi makes a thread for each. 0 where that is not known (the phones have no held Back)."""
    if os.name != 'nt':
        return 0
    import ctypes
    core, times = ctypes.WinDLL('kernel32'), [ctypes.c_uint64() for _ in range(4)]
    core.GetCurrentThread.restype = ctypes.c_void_p
    core.GetThreadTimes.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_uint64)] * 4
    if not core.GetThreadTimes(core.GetCurrentThread(), *[ctypes.byref(one) for one in times]):
        return 0
    return times[0].value / 1e7 - 11644473600      # counted from 1601


def ended_before(home, start=began):
    """Did Back end this run before anything of ours listened (0.5 to 1 s, while Python starts and TMDb Helper loads)?"""
    try:
        mark = float(home.getProperty(ENDED) or 0)
        return bool(mark) and 0 < start() < mark
    except Exception:      # noqa: BLE001 - the play goes on
        return False


def over(xbmc, home, why='Back ended the script'):
    if not given_up():      # then held_back.py knows already, and the next film may be opening
        home.setProperty(CANCELLED, '%.3f' % time.time())
    xbmc.log('Kodi iOS watch: no window opened, ' + why, xbmc.LOGINFO)
    raise SystemExit


def given_up():
    try:
        import let_go
    except ImportError:
        return False
    return let_go.ended()()


def asking(ask):
    """getCondVisibility() of the run that is going on: a script that Back has ended asks nothing more."""
    def asked(condition):
        _now['ended']()
        text = str(condition)
        if text.startswith(ENABLED) and text.endswith(')') and text.count('(') == 1:      # most of what is asked before the first card, and Kodi answers it without that lock
            try:
                import xbmcaddon
            except ImportError:
                return ask(condition)
            try:
                xbmcaddon.Addon(text[len(ENABLED):-1].strip())
                return True
            except RuntimeError:
                return False
        return ask(condition)
    asked.shielded = True
    return asked


def second_tap():
    """Is this run so young that a tap can only be the second one on Play? It began a moment after the first."""
    return TOUCH and 0 <= time.monotonic() - _now.get('since', -TWICE) < TWICE


def shielded(base):
    """`base` (WindowXMLDialog) whose windows open behind the shield of the run that is going on."""
    class Shielded(base):
        def show(self):
            shield = _now['make']()
            shield.up()
            try:
                base.show(self)
            finally:
                shield.down()

        def doModal(self):
            shield = _now['make']()
            init, click = self.onInit, getattr(self, 'onClick', None)

            def on_click(control):
                if control in CANCELS or not second_tap():
                    click(control)

            def on_init():
                back = shield.pressed()
                shield.down()
                init()
                if back:
                    getattr(self, 'went_back', self.close)()      # a window that has to know why it goes
            shield.up()
            self.onInit = on_init
            if click and TOUCH:
                self.onClick = on_click
            try:
                base.doModal(self)
            finally:
                shield.down()
                del self.onInit      # it holds the window: Kodi frees it when the script lets go
                self.__dict__.pop('onClick', None)
    Shielded.shielded = True
    return Shielded


class OnePlay:
    """A phone: while one Play of a film or an episode is under way, a second Play of the same one starts nothing. The circle over the list goes after 2.5 s (busy_watchdog), the list takes
    taps again, and the second run of an episode brought its own card and its own search; when its film ran, the first run came back and opened the film once more (a phone's log, build 1406).

    The note on Home is "mark|until|what". Every run takes its own note away at its end (TMDb Helper's router, choose_player and own_play each in a finally), so the next Play is free at
    once; the times are only for a run that Kodi ends without a word."""
    NOTE, LASTS, HANDED = 'KodiIOS.OnePlay', 120.0, 8.0      # seconds: a run; from TMDb Helper's answer to the start of own_play

    def __init__(self, home, clock=time.time):
        self.home, self.clock, self.mark = home, clock, ''

    @staticmethod
    def what(kind, tmdb, season='', episode=''):
        """-> '' for anything that is not surely one film or one episode: that is never refused."""
        kind, tmdb, season, episode = (str(one or '') for one in (kind, tmdb, season, episode))
        if kind == 'movie':
            return 'movie.' + tmdb if tmdb.isdigit() else ''
        return 'tv.%s.%s.%s' % (tmdb, season, episode) if tmdb.isdigit() and season.isdigit() and episode.isdigit() else ''

    def read(self):
        mark, _, rest = self.home.getProperty(self.NOTE).partition('|')
        until, _, what = rest.partition('|')
        try:
            return mark, float(until), what
        except ValueError:
            return '', 0.0, ''

    def write(self, mark, seconds, what):
        self.home.setProperty(self.NOTE, '%s|%.3f|%s' % (mark, self.clock() + seconds, what))

    def under_way(self, what):
        _, until, other = self.read()
        return bool(what) and other == what and 0 < until - self.clock() <= self.LASTS

    def begin(self, what):
        self.mark = ''
        if what:
            self.mark = secrets.token_hex(6)
            self.write(self.mark, self.LASTS, what)

    def hand_on(self):
        """This run ends with an answer Kodi opens as the next step (own_play): the Play goes on."""
        mark, _, what = self.read()
        if self.mark and mark == self.mark:
            self.write(mark, self.HANDED, what)
        self.mark = ''

    def over(self):
        """This run is at its end. Never the note of another one."""
        if self.mark and self.read()[0] == self.mark:
            self.home.clearProperty(self.NOTE)
        self.mark = ''


def install(xbmc, xbmcgui):
    """In this script only, as early as it can: its windows are shielded ones. Again for each run, because Kodi may keep the interpreter: a Monitor hears only what comes after it."""
    monitor = Ears(xbmc.Monitor(), given_up)
    home = xbmcgui.Window(10000)
    _now['since'] = time.monotonic()
    _now['make'] = lambda: Shield(xbmc, home, monitor)
    _now['ended'] = lambda: monitor.abortRequested() and over(xbmc, home)
    plain = xbmc.getCondVisibility
    if not getattr(plain, 'shielded', False):
        xbmc.getCondVisibility = asking(plain)
        for module in list(sys.modules.values()):      # TMDb Helper took it under its own name before this runs
            if getattr(module, '__dict__', {}).get('get_condvisibility') is plain:
                module.get_condvisibility = xbmc.getCondVisibility
    if not getattr(xbmcgui.WindowXMLDialog, 'shielded', False):
        xbmcgui.WindowXMLDialog = shielded(xbmcgui.WindowXMLDialog)
    if ended_before(home):
        over(xbmc, home, 'Back had ended the script already')
