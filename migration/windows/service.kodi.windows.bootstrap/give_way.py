"""Start-up work steps aside while a page is opening (Sir, 2026-12-23: "pages need to load quickly"; Beta 2: the Add-ons page took 5.8 s half a minute after the start, 2.0 s later on).

All of it is Python in one process, so every warm-up that runs makes the page being opened wait for its turn. Those loops wait on Kodi's monitor between their steps; with this
one in its place each step first waits until nothing is opening (page_guard.py's KodiWindows.Opening, set with the tap) and AFTER seconds more, so the page can fill itself.
Never longer than LIMIT for one step. The torrent engine's lock at the start of the service does not go through here: it is first and waits for nothing."""
import time

PROPERTY = 'KodiWindows.Opening'
AFTER = 2.0
LIMIT = 15.0
STEP = .2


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
