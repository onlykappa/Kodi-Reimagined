"""Start-up work steps aside while a page is opening (Sir, 2026-12-23: "pages need to load quickly"; Beta 2: the Add-ons page took 5.8 s half a minute after the start, 2.0 s later on).

All of it is Python in one process, so every warm-up that runs makes the page being opened wait for its turn. Those loops wait on Kodi's monitor between their steps; with this
one in its place each step first waits until nothing is opening (page_guard.py's KodiWindows.Opening, set with the tap) and AFTER seconds more, so the page can fill itself.
Never longer than LIMIT for one step. The torrent engine's lock at the start of the service does not go through here: it is first and waits for nothing.

A page that scrolls comes first too (Sir, 2026-12-26: "Fewer background loops asking Kodi things while a page scrolls"): every question to Kodi waits for its drawing lock and
holds the page up. input_feel tells scrolled() of each wheel, trackpad and touch step; the mark is kept here, in this process, so looking at it asks Kodi nothing. Scroll() is a
monitor for the watchers that can wait. NOT for one that moves a list or acts on Back (store_top, episode_start, back_guard, held_back): late, it would throw the page about.
"""
import time

PROPERTY = 'KodiWindows.Opening'
AFTER = 2.0
LIMIT = 15.0
STEP = .2
SCROLL_HOLD = .6        # s after the last step the page still glides
SCROLL_LIMIT = 3.0      # a watcher is held no longer than this at a time

_step = [None]


def scrolled(clock=time.monotonic):
    _step[0] = clock()


def scrolling(clock=time.monotonic):
    return _step[0] is not None and 0 <= clock() - _step[0] < SCROLL_HOLD


class Scroll:
    """Kodi's monitor, whose waits end only when no page is scrolling."""
    def __init__(self, monitor, clock=time.monotonic):
        self.monitor, self.clock = monitor, clock

    def __getattr__(self, name):
        return getattr(self.monitor, name)

    def waitForAbort(self, seconds=0):
        if self.monitor.waitForAbort(seconds):
            return True
        began = self.clock()
        while scrolling(self.clock) and self.clock() - began < SCROLL_LIMIT:
            if self.monitor.waitForAbort(STEP):
                return True
        return False


class Monitor:
    def __init__(self, monitor, home, clock=time.monotonic):
        self.monitor, self.home, self.clock = monitor, home, clock

    def __getattr__(self, name):
        return getattr(self.monitor, name)

    def rest(self):
        """Wait while a page is opening. True when Kodi is closing."""
        began = self.clock()
        try:
            if not self.home.getProperty(PROPERTY):
                return self.monitor.abortRequested()
            quiet = None
            while self.clock() - began < LIMIT:
                now = self.clock()
                if self.home.getProperty(PROPERTY):
                    quiet = None
                elif quiet is None:
                    quiet = now
                elif now - quiet >= AFTER:
                    break
                if self.monitor.waitForAbort(STEP):
                    return True
        except Exception:
            pass
        return self.monitor.abortRequested()

    def waitForAbort(self, seconds=0):
        return bool(self.monitor.waitForAbort(seconds)) or bool(self.rest())
