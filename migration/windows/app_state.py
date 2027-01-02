"""Windows replacement for the iOS app_state module (copied over it in the package).

iOS ends a background app over about 80% CPU, so the shared module reads UIApplication and paces background
work. Windows has no such limit, and a desktop Kodi window is always the running application. The shared
module returns False when it cannot read UIKit, which would stop the episode-watch worker's passes on Windows.
Here Kodi is always on screen, and Pace never rests for the background share; it keeps only the playback
slowdown rest so a movie gets the CPU first.
"""
import time

BACKGROUND_SHARE = 0.7
ACTIVE, INACTIVE, BACKGROUND = 0, 1, 2


def foreground(clock=time.monotonic, read=None):
    return True


def background(clock=time.monotonic, read=None):
    return False


def _slow_rest(wall):
    try:
        import slowdown
        return slowdown.rest_for(wall, slowdown.share())
    except Exception:
        return 0.0


class Pace(object):
    def __init__(self, on_screen=foreground, cpu_clock=None, clock=time.monotonic, sleep=time.sleep, slow=None):
        self.on_screen = on_screen
        self.cpu_clock = cpu_clock or time.process_time
        self.clock = clock
        self.sleep = sleep
        self.window = [clock(), self.cpu_clock()]
        self.slow = slow or _slow_rest

    def tick(self):
        wall = self.clock() - self.window[0]
        if wall < 0.1:
            return 0.0
        pause = self.slow(wall)
        if pause:
            self.sleep(pause)
        self.window[:] = [self.clock(), self.cpu_clock()]
        return pause
