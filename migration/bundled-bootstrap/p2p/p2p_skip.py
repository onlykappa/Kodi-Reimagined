"""Windows: the small card while a skip in a P2P film waits for its part (board p2p-loader-01, screen 5). It stands on the open film: "Back to 12:05" and Stop.

How much of that part is there is not known (the engine names no piece on its way), so the card has only words and the ring: no bar, no MB, no time.
"Back to" asks nobody for anything: Kodi is told to go back first, then the read it still waits in is ended (p2p_direct.Film.give_up), else it could not go back before that part came.

It also looks whether the running film waits for a piece: the film's server gives out what it kept back once Kodi has nothing left (film.hungry), and stream_recovery hears since when
nothing came (WAITS): it asks the person after PEER_SECONDS."""
import json
import threading
import time

from reimagined_words import t

SKIP_AFTER = 1.0        # seconds a skip may wait before the card comes (the Designer's number, not measured)
EVERY = 0.2
SETTLE = 0.3            # seconds Kodi gets to take the order to go back before the waiting read ends
PRESS = 'KodiIOS.PeerSkip'      # set by the card's buttons: back, stop
LEFT = 1.5              # seconds of film in Kodi's buffer that count as nothing
STILL = 1.5             # seconds without a movement of the picture that say the same


def clock_text(seconds):
    seconds = int(seconds)
    hours, minutes = seconds // 3600, seconds // 60 % 60
    return '%d:%02d:%02d' % (hours, minutes, seconds % 60) if hours else '%d:%02d' % (minutes, seconds % 60)


class Skip:
    """film: p2p_direct.Film. player: Kodi's. card(props) -> an open card with answer (None, 'back', 'stop') and close(), or None. stop(): ends the film."""
    def __init__(self, film, player, card, stop, title='', clock=time.monotonic, sleep=time.sleep, left=lambda: None, tell=lambda since: None, now=time.time):
        self.film, self.player, self.make, self.stop, self.title, self.clock, self.sleep = film, player, card, stop, title, clock, sleep
        self.at, self.target, self.shown = [], None, None
        self.left, self.tell, self.now = left, tell, now      # left() -> seconds of film in Kodi's buffer, or None; tell(time of day nothing came since, or None)
        self.place, self.moved_at, self.told = None, clock(), False

    def seeked(self, seconds):
        """Kodi's own word on where the skip goes, when it gives it in time."""
        self.target = (self.clock(), seconds)

    def before(self, since):
        """Where the film was when this wait began: seconds, or None."""
        was = [at for when, at in self.at if when < since]
        return was[-1] if was else None

    def close(self):
        if self.shown is not None:
            self.shown.close()
            self.shown = None

    def wait_for_piece(self):
        """The film runs and its next piece is missing: has Kodi still something to play?"""
        missing = self.film.missing()
        place = self.player.getTime() if missing else None
        if place is None or self.place is None or abs(place - self.place) >= 0.1:
            self.place, self.moved_at = place, self.clock()
        if not missing:
            self.film.hungry = False
        elif not self.film.hungry:
            left = self.left()
            self.film.hungry = self.clock() - self.moved_at >= STILL or (left is not None and left <= LEFT)
        alone = bool(missing) and self.film.skipping() is None      # a skip has its own card
        if alone != self.told:
            self.told = alone
            self.tell(self.now() - missing if alone else None)

    def look(self):
        try:
            self.wait_for_piece()
        except Exception:      # the film is closing
            pass
        self.look_at_skip()

    def look_at_skip(self):
        """One look. The film's place is only noted while nothing waits: during a skip Kodi may already name the new one."""
        since = self.film.skipping()
        if since is None:
            self.close()
            try:
                if self.player.isPlaying():
                    self.at = (self.at + [(self.clock(), self.player.getTime())])[-20:]
            except Exception:
                pass
            return
        if self.shown is None and self.clock() - since >= SKIP_AFTER:
            was = self.before(since)
            going = self.target[1] if self.target and self.target[0] >= since - 1 else None
            self.was = was
            self.shown = self.make({'pe.sub': ' \u00b7 '.join(x for x in (self.title, clock_text(going) if going is not None else '') if x),
                                    'pe.back': t('Back to %s') % clock_text(was) if was is not None else ''})
        answer = self.shown.answer() if self.shown is not None else None
        if answer == 'back' and self.was is None:
            answer = None      # nowhere known to go back to: only Stop ends it
        if answer:
            self.close()
            if answer == 'stop':
                self.stop()
            else:
                self.player.seekTime(self.was)
                self.sleep(SETTLE)
                self.film.give_up()

    def run(self, wait):
        """Until the film is over. wait(seconds) -> True when Kodi closes."""
        try:
            while not self.film.closed.is_set():
                self.look()
                if wait(EVERY):
                    return
        finally:
            self.close()
            self.tell(None)


def buffered(xbmc):
    """left() from Kodi's own numbers: both in percent of the film."""
    def ask(method, **params):
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))['result']

    def left():
        try:
            one = next(p for p in ask('Player.GetActivePlayers') if p.get('type') == 'video')
            said = ask('Player.GetProperties', playerid=one['playerid'], properties=['cachepercentage', 'percentage', 'totaltime'])
            total = said['totaltime']['hours'] * 3600 + said['totaltime']['minutes'] * 60 + said['totaltime']['seconds']
            return max(0.0, (float(said['cachepercentage']) - float(said['percentage'])) * total / 100.0) if total else None
        except Exception:
            return None
    return left


def start(film, title, values=None):
    """Its own thread: the player and the card are made on it, so Kodi can hand it the skip and the presses while it waits."""
    def work():
        try:
            import peer_window
            import xbmc
            import xbmcgui
            import stream_recovery
            home, box = xbmcgui.Window(10000), []
            if values:
                stream_recovery.note_peers(home, film.url, values)

            class Player(xbmc.Player):
                def onPlayBackSeek(self, time, offset):
                    if box:
                        box[0].seeked(time / 1000.0)
            box.append(Skip(film, Player(), peer_window.skip, lambda: xbmc.executebuiltin('PlayerControl(Stop)'), title, left=buffered(xbmc),
                            tell=lambda since: home.setProperty(stream_recovery.WAITS, '%.1f' % since) if since else home.clearProperty(stream_recovery.WAITS)))
            box[0].run(xbmc.Monitor().waitForAbort)
        except Exception as error:
            __import__('quiet').note('p2p skip card', error)
    threading.Thread(target=work, name='p2p-skip', daemon=True).start()
