"""Windows: the small card while a skip in a P2P film waits for its part (board p2p-loader-01, screen 5). It stands on the open film: "Back to 12:05" and Stop.

How much of that part is there is not known (the engine names no piece on its way), so the card has only words and the ring: no bar, no MB, no time.
"Back to" asks nobody for anything: Kodi is told to go back first, then the read it still waits in is ended (p2p_direct.Film.give_up), else it could not go back before that part came."""
import threading
import time

from reimagined_words import t

SKIP_AFTER = 1.0        # seconds a skip may wait before the card comes (the Designer's number, not measured)
EVERY = 0.2
SETTLE = 0.3            # seconds Kodi gets to take the order to go back before the waiting read ends
PRESS = 'KodiIOS.PeerSkip'      # set by the card's buttons: back, stop


def clock_text(seconds):
    seconds = int(seconds)
    hours, minutes = seconds // 3600, seconds // 60 % 60
    return '%d:%02d:%02d' % (hours, minutes, seconds % 60) if hours else '%d:%02d' % (minutes, seconds % 60)


class Skip:
    """film: p2p_direct.Film. player: Kodi's. card(props) -> an open card with answer (None, 'back', 'stop') and close(), or None. stop(): ends the film."""
    def __init__(self, film, player, card, stop, title='', clock=time.monotonic, sleep=time.sleep):
        self.film, self.player, self.make, self.stop, self.title, self.clock, self.sleep = film, player, card, stop, title, clock, sleep
        self.at, self.target, self.shown = [], None, None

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

    def look(self):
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


def start(film, title):
    """Its own thread: the player and the card are made on it, so Kodi can hand it the skip and the presses while it waits."""
    def work():
        try:
            import peer_window
            import xbmc
            box = []

            class Player(xbmc.Player):
                def onPlayBackSeek(self, time, offset):
                    if box:
                        box[0].seeked(time / 1000.0)
            box.append(Skip(film, Player(), peer_window.skip, lambda: xbmc.executebuiltin('PlayerControl(Stop)'), title))
            box[0].run(xbmc.Monitor().waitForAbort)
        except Exception as error:
            __import__('quiet').note('p2p skip card', error)
    threading.Thread(target=work, name='p2p-skip', daemon=True).start()
