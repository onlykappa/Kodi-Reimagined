"""Windows: measure the picture size and speed of EVERY working source of a live game in the background, so its page opens with real sizes.

The game page checks sources itself, but stops after 3 work ("3 of 11 already checked"), so the other rows showed "Size unknown" / "Measuring speed" until the
person opened the page and waited. After the prefetch search has found a game's sources, this reads the first seconds of each stream (the same sports_source_check
code and the same saved results file the page uses, sports-source-checks.json) with at most WORKERS streams at a time, one game at a time, and stops the moment the person
uses the screen, a video plays or Sports is closed. Phone untouched: only the Windows service starts it.
"""
import os
import queue
import threading
import time

WORKERS = 2        # streams read at once (the page's own check also uses 2)
FILE = 'sports-source-checks.json'


def wanted(sources, saved, clock, probe, check):
    """The checkable sources that have no fresh saved result yet."""
    out = []
    for source in sources or []:
        if probe.checkable(source) and not check.fresh((saved or {}).get(check.source_key(source)), clock()):
            out.append(source)
    return out


def measure_game(game_id, sources, store, resolve, fetch, stop, log, clock=time.time, workers=WORKERS, check=None, probe=None):
    """Check every stale checkable source of one game. Returns (measured, seconds)."""
    if check is None:
        import sports_source_check as check
    if probe is None:
        import sports_source_probe as probe
    todo = wanted(sources, store.get(game_id), clock, probe, check)
    if not todo:
        return 0, 0.0
    began = clock()
    checker = check.Checker(store, resolve, fetch, clock, log, target=len(todo) + 1000, workers=workers)
    checker.run(game_id, todo, stop)
    took = clock() - began
    saved = store.get(game_id)
    measured = len([s for s in todo if check.source_key(s) in saved])
    return measured, took


class Measurer:
    def __init__(self, xbmc, xbmcgui, xbmcvfs, get_provider, busy, log):
        self.xbmc, self.xbmcgui, self.xbmcvfs, self.get_provider, self.busy, self.log = xbmc, xbmcgui, xbmcvfs, get_provider, busy, log
        self.jobs = queue.Queue()
        self.queued = set()
        threading.Thread(target=self.loop, name='kodi-windows-sports-measure', daemon=True).start()

    def submit(self, game_id):
        """Called after a game's search has finished (the prefetch's `after` hook)."""
        if game_id not in self.queued:
            self.queued.add(game_id)
            self.jobs.put(game_id)

    def loop(self):
        import sports_source_check as check
        import sports_source_probe as probe
        path = os.path.join(self.xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap'), FILE)
        while True:
            game_id = self.jobs.get()
            self.queued.discard(game_id)
            try:
                while self.busy():            # not while the person uses the screen, a video plays or Sports is closed: wait, then go on
                    time.sleep(2)
                game = self.get_provider().game(game_id) or {}
                sources = game.get('sources') or []
                if not sources:
                    continue
                store = check.Store(path, time.time)
                stop = threading.Event()
                done = threading.Event()

                def watch():
                    while not done.wait(1):
                        if self.busy():
                            stop.set()
                            return
                threading.Thread(target=watch, name='kodi-windows-sports-measure-watch', daemon=True).start()
                try:
                    resolve = probe.Resolver(self.xbmc, self.xbmcgui, log=self.log, play=False)
                    measured, took = measure_game(game_id, sources, store, resolve, probe.fetch, stop, self.log)
                finally:
                    done.set()
                if measured or took:
                    self.log('sports measure: %s: %d of %d sources measured in %.1f s (%.1f s each)%s' % (
                        game_id, measured, len(sources), took, took / measured if measured else 0.0, ', stopped early' if stop.is_set() else ''))
            except Exception as error:
                self.log('sports measure: %s failed (%s)' % (game_id, type(error).__name__))
