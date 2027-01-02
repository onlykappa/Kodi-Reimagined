"""Keeps Elementum's torrent engine quiet when no peer-to-peer video is playing (owner, 2026-12-06: "when I tap a show on p2p it will start and when I exit the show it will end").

The engine is Go code loaded into Kodi; it cannot be unloaded or started a second time in the same session (elementum_engine), so "ending" it means pausing its whole session: no peers, no
DHT traffic, no downloading. Its own routes do that (`/torrents/pause`, `/torrents/resume`). wake() before a peer-to-peer play, download or data test, after the torrent question;
rest_if_idle() when a picture closes or an attempt ends: a paused session holds every torrent, so it is paused only when no download is going on.
The new threads it costs while idle are the only thing left; the next search logs how many are alive (ISSUE-657)."""
import source_fence  # noqa: F401  from the source folder the engine on this PC is out of reach
import json
import os
import threading
import traceback
import time
import urllib.request

BASE = 'http://127.0.0.1:18220/torrents/'
IDLE_CODES = (4, 5, 8)      # finished, seeding, paused: the engine's status_code (its status words are in Kodi's language)
IDLE_WORDS = ('paused', 'finished', 'seeding')      # for a row that carries no code


def call(route, open_url=urllib.request.urlopen, log=lambda text: None, seconds=3):
    """True when the engine answered. Never raises (an engine that is not running has nothing to pause)."""
    if __import__('engine_want').off():      # Windows: off on purpose, so there is nothing to pause or resume
        return False
    try:
        open_url(BASE + route, timeout=seconds).close()
        log('p2p engine: %s' % route)
        if route == 'pause':      # the whole engine: say who asked (a pause nobody logged hit a running try, 2026-12-25; one without this line came from outside our code)
            log('p2p engine: pause asked by %s' % ' < '.join('%s:%d' % (os.path.basename(f.filename), f.lineno) for f in traceback.extract_stack(limit=6)[-2::-1]))
        return True
    except Exception as error:
        log('p2p engine: %s not sent (%s)' % (route, type(error).__name__))
        return False


def vpn_confirmed():
    """Windows: a VPN is confirmed right now: the same answer the gate needs before it opens the engine, but looked up anew, never the one kept from seconds ago (the VPN
    may have gone since). Never on a phone."""
    if not __import__('p2p_switch').windows():
        return False      # a phone has no P2P (Version 1.5), so nothing may wake it
    try:
        import peer_permit
        return bool(peer_permit.look(fresh=True).get('tunnel'))
    except Exception:
        return False


def wake(open_url=urllib.request.urlopen, log=lambda text: None, confirmed=None):
    """Resume the session. Only for something the person asked for, after the torrent question said yes; a VPN that has gone since then leaves it paused. Torrents paused on
    their own (by the person, or by p2p_guard when the VPN dropped) stay paused."""
    if not (confirmed or vpn_confirmed)():
        log('p2p engine: left paused, the VPN is not confirmed')
        return False
    return call('resume', open_url, log)


class Gone:
    """Windows: has the engine died under a try? (2026-12-25: it crashed 0.3 s into four tries in a row, was restarted within 6 s, and each try waited its 30 s and blamed missing peers.)
    Only a refused connection counts: a slow answer or a timeout means busy (it can be slow while it reloads). Once the engine has answered in this try, one refusal is enough (Windows
    itself keeps trying a closed local port for 2 s, and a reload does not close the engine's web server); before any answer it takes two in a row. A side thread asks, for those 2 s. It starts at the first gone() call, so after the gate and its reload."""
    def __init__(self, open_url=urllib.request.urlopen, every=1.0, apart=2.0):
        self.open_url, self.every, self.apart = open_url, every, apart
        self.lost, self.stop, self.thread = threading.Event(), threading.Event(), None
        self.ident, self.removed, self.seen, self.missing = '', threading.Event(), False, 0      # ident: this try's torrent; removed: it left the engine

    def gone(self):
        if self.thread is None:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
        return self.lost.is_set()

    def _run(self):
        refused, answered = 0, False
        while not self.stop.is_set():
            began = time.monotonic()
            try:
                answer = self.open_url(BASE + 'list', timeout=5)      # the list is safe to ask; never /info (it crashes the engine for a torrent with no metadata)
                body = answer.read()
                answer.close()
                refused, answered, pause = 0, True, self.every
                self._look(body)
            except Exception as error:
                refused = refused + 1 if isinstance(getattr(error, 'reason', error), ConnectionRefusedError) else 0
                if refused >= (1 if answered else 2):
                    self.lost.set()
                    return
                pause = self.apart if refused else self.every
            self.stop.wait(max(0.0, pause - (time.monotonic() - began)))

    def close(self):
        self.stop.set()

    def _look(self, body):
        """Two lists in a row without a torrent that was in them: it is gone, and the try has nothing to wait for."""
        if not self.ident:
            return
        try:
            there = any(str(row.get('id') or '').lower() == self.ident for row in json.loads(body) or ())
        except (ValueError, TypeError, AttributeError):
            return
        self.seen, self.missing = self.seen or there, self.missing + 1 if self.seen and not there else 0
        if self.missing >= 2:
            self.removed.set()


def gone_watch():
    """One watch for one try, on the PC only."""
    return Gone() if os.name == 'nt' else None


def working(row):
    """True when this row of the engine's list (peer_download.normal) is downloading or looking."""
    code = row.get('code')
    if code is None:
        return str(row.get('status') or '').lower() not in IDLE_WORDS
    return int(code) not in IDLE_CODES


def _rows(open_url):
    import peer_download
    return peer_download.Engine(BASE[:-len('/torrents/')], get=lambda url, timeout: open_url(url, timeout=timeout).read()).torrents()


def _looking():
    """A download that is still trying swarms: between two of them it has no row in the engine."""
    import peer_download
    return peer_download.read(peer_download.state_path()).get('stage') == 'finding'


def rest_if_idle(rows=None, looking=None, mine=(), open_url=urllib.request.urlopen, log=lambda text: None, confirmed=None):
    """Pause the session when nothing is left to do (owner, 2026-12-06). A download that is going on keeps it awake, but never without a confirmed VPN. `mine`: hashes that do
    not count (a stream's own). -> True when it paused."""
    busy = False
    try:
        busy = any(working(row) and row.get('id') not in mine for row in (rows or (lambda: _rows(open_url)))())
    except Exception:
        pass      # an engine that does not answer has nothing running
    if not busy:
        try:
            busy = bool((looking or _looking)())
        except Exception:
            pass
    if busy and (confirmed or vpn_confirmed)():
        log('p2p engine: left awake, a download is going on')
        return False
    return rest(open_url, log)


def forget(info_hash, open_url=urllib.request.urlopen, log=lambda text: None):
    """Remove one streamed torrent and its files (the same route the app's Cancel uses). True when the engine answered."""
    return call('delete/%s?files=true&torrent=true' % str(info_hash).lower(), open_url, log) if info_hash else False


def rest(open_url=urllib.request.urlopen, log=lambda text: None):
    return call('pause', open_url, log)


def rest_when_done(is_playing, aborted, open_url=urllib.request.urlopen, log=lambda text: None, wait_start=90, tick=1.0, sleep=None, done=None, idle=None, position=None, stopped=None):
    """Blocks: waits for the video to start (up to wait_start seconds), then for it to end, runs done() (the stream's torrent is removed), then rests the engine with idle()
    (rest() when none is given). Returns True when it paused it."""
    sleep = sleep or (lambda seconds: aborted(seconds))      # aborted(seconds) waits and returns True when Kodi is closing
    waited = 0.0

    def ended():
        if done:
            done()          # the stream is over: its torrent is not a download
        return idle() if idle else rest(open_url, log)
    while not is_playing():
        if sleep(tick) or waited >= wait_start:
            if waited >= wait_start:
                return ended()
            return False
        waited += tick
    at = None
    while is_playing():
        if position:
            try:
                at = position() or at      # (seconds in, seconds long)
            except Exception:
                pass
        if sleep(CLOSE_TICK):
            return False
    if stopped and at and at[1] > 0 and at[0] < 0.9 * at[1]:      # closed before the end: the person pressed Stop, so nothing goes on (Sir, 2026-12-26)
        stopped()
        if done:
            done()
        return True
    return ended()


CLOSE_TICK = 0.2      # while the film plays: a Stop is acted on at once (Sir, 2026-12-26), not up to a second later
TRY_BEAT = 10.0      # a try ticks the card about every second (KodiIOS.P2PBeat, peer_card.py)


def after_tries(rest_now, beat, is_playing, sleep):
    """The delayed rest of an earlier stream never lands on a running try: wait while the card still ticks. A new picture has its own watch, and Kodi closing ends the wait."""
    while time.time() - beat() < TRY_BEAT:
        if is_playing() or sleep(5):
            return False
    return rest_now()


def watch(xbmc, log=lambda text: None, done=None, stopped=None):
    """Starts the waiting above on its own thread inside Kodi."""
    monitor = xbmc.Monitor()

    def work():
        def beat():
            try:
                import xbmcgui
                return float(xbmcgui.Window(10000).getProperty('KodiIOS.P2PBeat') or 0)
            except Exception:
                return 0.0

        def playing():
            return xbmc.Player().isPlaying()

        def position():
            player = xbmc.Player()
            return player.getTime(), player.getTotalTime()
        rest_when_done(playing, monitor.waitForAbort, log=log, done=done, position=position, stopped=stopped, idle=lambda: after_tries(lambda: rest_if_idle(log=log), beat, playing, monitor.waitForAbort))
    try:
        threading.Thread(target=work, daemon=True).start()
    except RuntimeError:
        rest(log=log)      # no thread to wait on: rest it now rather than leave it running
