"""The trailer window (board addon-windows-09, approved by the owner 2026-12-24; ui/trailer.py draws IOSTrailer.xml). A click on a video of the row "Videos & Trailers" opens it over
the title's page, so closing it leaves that page as it was, on the same video.

It opens at once with the trailer's own still and plays the trailer inside itself. Nothing plays by itself after a trailer. Compatible with Kodi's embedded Python 3.8."""
import os
import threading
import time

try:
    from shared import t                    # Windows
except ImportError:
    from reimagined_words import t          # a phone, where this file is copied into the shared lib

YOUTUBE = 'plugin.video.youtube'

ROW, AT = 'KodiIOS.Trailer.Row', 'KodiIOS.Trailer.At'
BACK, PICTURE, PAUSE, SEEK, REPLAY, NEXT, AGAIN, CLOSE, MORE = 9001, 9300, 9301, 9302, 9311, 9312, 9321, 9322, 9400
RESOLVING, LEAVE, RUN = 'KodiIOS.Trailer.Resolving', 'KodiIOS.Trailer.Leave', 'KodiIOS.Trailer.Run'
# While Kodi's loading spinner is up it takes Back itself, and cancelling there stops the YouTube add-on's script by force (twice before the crash of 2026-12-28).
# So as long as RESOLVING is set, held_back.py turns that Back into LEAVE: this window closes, the add-on's script ends by itself, and what starts late is stopped.
NEVER_BUSY = 10.0            # no spinner by then: there is nothing left to guard
MOST = 40                    # videos read from the row
PATIENCE = 30.0              # seconds without a picture: it could not be played
QUIET = 8.0                  # the spinner came and went, and nothing plays for so long: the add-on gave no video (a dead trailer kept the page waiting for all of PATIENCE)
FIRST = {'loading': BACK, 'playing': PICTURE, 'ended': REPLAY, 'failed': AGAIN}
lengths = {}                 # address -> how long it is, once it has played


def videos(label, row):
    """What the row holds: [{'name', 'path', 'thumb', 'length'}]. label(text) asks Kodi."""
    count = int(label('Container(%s).NumItems' % row) or 0)
    out = []
    for n in range(min(count, MOST)):
        of = lambda what, n=n: label('Container(%s).ListItemAbsolute(%d).%s' % (row, n, what))
        out.append({'name': of('Label'), 'path': of('FileNameAndPath'), 'thumb': of('Art(thumb)') or of('Icon'), 'length': of('Duration')})
    return out


def clock(seconds):
    seconds = int(seconds)
    return '%d:%02d' % divmod(seconds, 60) if seconds > 0 else ''


class Show:
    """What the window shows: which trailer, and how it is going. Kodi's player says played(), over() and broken(); each counts only for the trailer that is meant."""

    def __init__(self, rows, at, now=time.monotonic):
        self.rows, self.at, self.now = rows, at, now
        self.state, self.began = 'loading', now()

    @property
    def video(self):
        return self.rows[self.at]

    @property
    def following(self):
        return self.at + 1 if self.at + 1 < len(self.rows) else None

    def others(self):
        """(place, trailer, is it the next one) of all but the one in the picture."""
        return [(n, row, self.state == 'ended' and n == self.following) for n, row in enumerate(self.rows) if n != self.at]

    def start(self, at):
        self.at, self.state, self.began = at, 'loading', self.now()

    def played(self):
        if self.state == 'loading':
            self.state = 'playing'

    def over(self):
        """The trailer ran to its end."""
        self.state = 'ended' if self.state == 'playing' else 'failed' if self.state == 'loading' else self.state

    def broken(self):
        if self.state in ('loading', 'playing'):
            self.state = 'failed'

    def waited(self, silent=False):
        """Nothing came for too long. silent: nothing is on its way any more (Guard.silent)."""
        if self.state == 'loading' and (silent or self.now() - self.began > PATIENCE):
            self.state = 'failed'
            return True
        return False


class Guard:
    """Whether Back on the spinner is still ours. Over once the spinner has come and gone, or never came."""

    def __init__(self, now):
        self.began, self.seen, self.quiet = now, False, None

    def over(self, busy, now):
        self.seen = self.seen or busy
        return not busy and (self.seen or now - self.began >= NEVER_BUSY)

    def silent(self, busy, playing, now):
        """The spinner has come and gone and Kodi has played nothing for QUIET seconds."""
        if busy or playing or not self.seen:
            self.quiet = None
            return False
        self.quiet = now if self.quiet is None else self.quiet
        return now - self.quiet >= QUIET


def keep_back(asks, command):
    """A phone: the buttons on the spinner that take Kodi's own Back (pages.trailer_back) have the keys; every touch takes them away. A PC's spinner has no such buttons."""
    if asks('Window.IsActive(busydialog) + Control.IsVisible(9852) + !Control.HasFocus(9852) + !Control.HasFocus(9853)'):
        command('SetFocus(9852)')


def run():
    import xbmc
    import xbmcaddon
    import xbmcgui
    home = xbmcgui.Window(10000)
    row = home.getProperty(ROW)
    rows = videos(xbmc.getInfoLabel, row) if row.isdigit() else []
    try:
        at = int(home.getProperty(AT)) - 1
    except ValueError:
        at = 0
    if not 0 <= at < len(rows) or not rows[at]['path']:
        return
    film = xbmc.getCondVisibility('Window.IsVisible(movieinformation)')
    name = xbmc.getInfoLabel('ListItem.Title') if film else xbmc.getInfoLabel('Container(50).ListItem.TVShowTitle') or xbmc.getInfoLabel('ListItem.TVShowTitle')
    show = Show(rows, at)
    # a phone app without the YouTube add-on says so instead of trying (Windows carries it)
    absent = os.name != 'nt' and rows[at]['path'].startswith('plugin://%s' % YOUTUBE) and not xbmc.getCondVisibility('System.HasAddon(%s)' % YOUTUBE)
    lock = threading.RLock()
    token = str(time.monotonic())            # a newer trailer window takes over: an older one must not stop its video
    home.setProperty(RUN, token)
    home.clearProperty(LEAVE)
    guard = [Guard(time.monotonic())]

    def watch_spinner():
        if home.getProperty(RESOLVING) and guard[0].over(xbmc.getCondVisibility('Window.IsActive(busydialog)'), time.monotonic()):
            home.clearProperty(RESOLVING)

    class Player(xbmc.Player):
        """Kodi's player tells every script about every video: only what happens while this window's own trailer is on counts."""
        window = None
        stopping = 0            # stops this window asked for: another trailer was chosen while one played

        def tell(self, what):
            with lock:
                what()
            if self.window:
                self.window.draw()

        def onAVStarted(self):
            try:
                lengths[show.video['path']] = clock(self.getTotalTime())
            except RuntimeError:
                pass
            self.stopping = 0
            home.clearProperty(RESOLVING)
            if not self.window:
                return
            if self.window.pending:              # the one before came after all: the chosen one follows it
                self.stopping += 1
                xbmc.executebuiltin('PlayerControl(Stop)')
                return
            if show.state != 'loading':          # it came after all, when the card already said it could not
                xbmc.executebuiltin('PlayerControl(Stop)')
                return
            self.tell(show.played)

        def onPlayBackEnded(self):
            self.tell(show.over)

        def onPlayBackError(self):
            if not (self.window and self.window.pending):      # not the trailer that is meant now
                self.tell(show.broken)

        def onPlayBackStopped(self):
            if self.stopping:
                self.stopping -= 1
            elif self.window and self.window.pending:
                pass
            elif show.state == 'playing':       # stopped from elsewhere (a stop key): the same place as its end
                self.tell(show.over)
            else:
                self.tell(show.broken)

    class Trailer(xbmcgui.WindowXMLDialog):
        shown, shut = None, False
        pending = False         # a trailer chosen while the one before it is still being looked up: it starts when that is over (a start inside a start froze Kodi, 2026-12-28)

        def onInit(self):
            if self.shown:
                return
            self.setProperty('TMDbHelper.ServicePause', 'True')
            self.setProperty('tr.name', name)
            if absent:
                show.state = 'failed'
                self.setProperty('tr.absent', '1')
                self.draw()
                return
            self.draw()
            threading.Thread(target=self.watch, daemon=True).start()
            self.play(show.at)

        def play(self, at):
            if absent:
                return
            with lock:
                self.pending = bool(home.getProperty(RESOLVING))
                if not self.pending and player.isPlayingVideo():
                    player.stopping += 1
                    xbmc.executebuiltin('PlayerControl(Stop)', True)
                show.start(at)
            self.draw()
            if not self.pending:
                self.begin()

        def begin(self):
            guard[0] = Guard(time.monotonic())
            home.setProperty(RESOLVING, str(time.monotonic()))      # held_back.py drops an old one: a stopped script never clears it
            xbmc.executebuiltin('PlayMedia("%s",False,1)' % show.video['path'].replace('"', ''))

        def watch(self):
            while not self.shut and not xbmc.Monitor().waitForAbort(.2):
                if home.getProperty(LEAVE):
                    home.clearProperty(LEAVE)
                    self.leave()
                    return
                keep_back(xbmc.getCondVisibility, xbmc.executebuiltin)
                watch_spinner()
                if self.pending and not home.getProperty(RESOLVING) and not player.isPlaying():
                    with lock:
                        self.pending = False
                        show.start(show.at)             # its own time to load begins now
                    self.begin()
                silent = not self.pending and guard[0].silent(xbmc.getCondVisibility('Window.IsActive(busydialog)'), player.isPlaying(), time.monotonic())
                with lock:
                    late = show.waited(silent)
                    if late:
                        self.pending = False
                if late:
                    if player.isPlaying():
                        player.stopping += 1
                        xbmc.executebuiltin('PlayerControl(Stop)')
                    self.draw()

        def draw(self):
            with lock:
                now = (show.at, show.state)
                if self.shut or now == self.shown:
                    return
                before, self.shown = self.shown, now
                focus = self.getFocusId() if before else 0
                self.setProperty('tr.still', show.video['thumb'])
                self.setProperty('tr.next', t('Play next: %s') % rows[show.following]['name'] if show.following is not None else '')
                self.setProperty('tr.state', show.state)
                control = self.getControl(MORE)
                spot = control.getSelectedPosition() if before and before[0] == show.at else 0
                out = []
                for n, video, following in show.others():
                    item = xbmcgui.ListItem(video['name'], video['length'] or lengths.get(video['path'], ''), offscreen=True)
                    item.setArt({'thumb': video['thumb']} if video['thumb'] else {})
                    item.setProperty('n', str(n))
                    item.setProperty('next', '1' if following else '')
                    out.append(item)
                control.reset()
                control.addItems(out)
                if out and 0 < spot < len(out):
                    control.selectItem(spot)
            xbmc.sleep(60)                  # what this state shows can take the keys in the next frame
            if focus == MORE and out and before[0] == show.at:
                self.setFocusId(MORE)       # someone looking through the list stays there
            else:
                self.setFocusId(CLOSE if absent else FIRST[show.state])

        def leave(self):
            self.shut = True
            self.close()

        def onClick(self, control):
            if control in (BACK, CLOSE):
                self.leave()
            elif control in (PICTURE, PAUSE):
                xbmc.executebuiltin('PlayerControl(Play)')
            elif control in (REPLAY, AGAIN):
                self.play(show.at)
            elif control == NEXT and show.following is not None:
                self.play(show.following)
            elif control == MORE:
                item = self.getControl(MORE).getSelectedItem()
                if item:
                    self.play(int(item.getProperty('n')))

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.leave()

    player = Player()
    window = Trailer('IOSTrailer.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    player.window = window
    try:
        window.doModal()
    finally:
        window.shut, player.window = True, None
        ours = lambda: xbmc.getInfoLabel('Player.FileNameAndPath') == show.video['path']
        if player.isPlaying() and not absent:           # never a video this window did not start
            xbmc.executebuiltin('PlayerControl(Stop)')
        elif show.state == 'loading' or home.getProperty(RESOLVING):      # closed before it began: it must not start behind the page
            monitor, until = xbmc.Monitor(), time.monotonic() + PATIENCE
            while time.monotonic() < until and not monitor.waitForAbort(.2):
                if home.getProperty(RUN) != token:
                    break
                watch_spinner()
                if player.isPlaying():
                    if ours() or window.pending:        # pending: what comes is the one chosen before
                        xbmc.executebuiltin('PlayerControl(Stop)')
                    break
        if home.getProperty(RUN) == token:
            home.clearProperty(RESOLVING)
            home.clearProperty(LEAVE)
        del window
