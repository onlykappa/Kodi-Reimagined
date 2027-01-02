"""Stop ends all traffic at once (Sir, 2026-12-26). Stop, Cancel or Back on a try: the card closes, the engine session is paused and the engine locked (DHT off, 127.0.0.1
only), our own look-ups send nothing more, and nothing of that attempt may wake or open the engine again. A running download is paused with the rest, its files stay.

The press is looked for on its own thread, so it also works while the gate, an add or the buffer wait holds the try. A removal runs after this, with the engine still shut."""
import os
import threading
import time

HALTED = threading.Event()          # this process's attempt was stopped: swarm_scan and dht_peers send nothing more
ATTEMPT = 'KodiIOS.P2PAttempt'      # which try is the newest: an older one never shuts the engine under it
SHUTTING = 'KodiIOS.P2PStopping'    # set while the engine is being shut: a new try waits
PAUSE_SECONDS = 2


class Attempt:
    """One try. pressed() -> Stop, Cancel or Back was pressed. shut() pauses and locks; locked() -> it still is; close_card() takes the card away."""
    def __init__(self, home, pressed, shut, locked, close_card, every=0.1):
        self.home, self.pressed, self.shut, self.locked, self.close_card, self.every = home, pressed, shut, locked, close_card, every
        waited = 0.0
        while home.getProperty(SHUTTING) and waited < 5:      # Stop then Play at once: the lock finishes first
            time.sleep(0.1)
            waited += 0.1
        HALTED.clear()
        self.ident = '%.6f %s' % (time.time(), os.urandom(3).hex())      # Windows' clock moves in steps: two tries must never look the same
        home.setProperty(ATTEMPT, self.ident)
        self.event, self.over = threading.Event(), threading.Event()
        self.thread = threading.Thread(target=self._watch, name='p2p-stop', daemon=True)
        self.thread.start()

    def stopped(self):
        return self.event.is_set()

    def newest(self):
        return self.home.getProperty(ATTEMPT) == self.ident

    def stop(self):
        if self.event.is_set():
            return
        self.event.set()
        HALTED.set()
        self.home.setProperty(SHUTTING, '1')
        card = threading.Thread(target=self._quietly, args=(self.close_card,), daemon=True)
        card.start()
        try:
            self._quietly(self.shut)
        finally:
            self.home.clearProperty(SHUTTING)

    def _quietly(self, work):
        try:
            work()
        except Exception as error:
            __import__('quiet').note('p2p stop', error)

    def _watch(self):
        while not self.over.wait(self.every):
            if not self.event.is_set():
                try:
                    if self.pressed():
                        self.stop()
                except Exception as error:
                    __import__('quiet').note('p2p stop look', error)
            elif self.newest() and not self._still_locked():      # something that was already on its way opened it again
                self._quietly(self.shut)

    def _still_locked(self):
        try:
            return self.locked()
        except Exception:
            return False

    def film_closed(self, shut):
        """Its film was closed before the end: shut, unless a newer try has started since."""
        if self.newest():
            self._quietly(shut)

    def finish(self):
        """At the end of the try, however it ended: a stopped one is shut once more."""
        self.over.set()
        self.thread.join(3)
        if self.event.is_set() and self.newest():
            self._quietly(self.shut)


def shut(engine_settings, log=lambda text: None, rows=None, call=None):
    """Pause the session (2 s at most), lock the engine whether or not it answered, then pause each torrent by itself so a download stays paused."""
    import engine_reload
    import p2p_engine_rest
    call = call or (lambda route: p2p_engine_rest.call(route, log=log, seconds=PAUSE_SECONDS))
    call('pause')
    if os.name == 'nt':      # the lock is Windows': on the phone nothing opens a locked engine again
        get, put = engine_settings
        engine_reload.shut(get, put, log)
        log('p2p stop: the session is paused and the engine locked')
    try:
        listed = (rows or (lambda: p2p_engine_rest._rows(__import__('urllib.request').request.urlopen)))()
    except Exception:
        return
    for row in listed:
        if row.get('id'):
            call('pause/%s' % row['id'])
