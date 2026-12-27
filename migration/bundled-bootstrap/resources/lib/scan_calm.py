"""When may the background Drive scan and preparation start? (owner log 3d2571b0, iPhone 16, build 1072, 2026-12-06)
The scan walks Drive folders and reads each video's details with eight workers, in the same Python the Sports pages and the local stream proxy use. It began while the Broncos
stream was still opening (first picture 17 s after the tap instead of 1.5 to 2.3 s on the other two games) and right after each game ended (the Sports hub's first frame took
1.4 to 4.0 s instead of about 25 ms). A new scan now waits until no video is open or playing, 20 s have passed since one stopped, and no finger has touched the screen for 8 s.
A scan already running is not stopped here (the Sports-page rule in service.py still stops it)."""
import os

GRACE = 20        # seconds after a video stops
TOUCH_QUIET = 8   # seconds without a finger on the screen


class Calm:
    def __init__(self, has_media, idle_seconds, clock):
        self.has_media, self.idle_seconds, self.clock = has_media, idle_seconds, clock
        self.last_media = None

    def poll(self):
        """Called about once a second: remembers when a video was last open."""
        try:
            if self.has_media():
                self.last_media = self.clock()
        except Exception:
            pass

    def ok(self):
        try:
            if self.has_media():
                self.last_media = self.clock()
                return False
        except Exception:
            pass
        if self.last_media is not None and self.clock() - self.last_media < GRACE:
            return False
        if os.name == 'nt':
            return True   # PC #127: a PC has no finger to wait for, and a mouse that never rests kept the scan from ever starting (index never built, every show "0 ep"); only a playing video holds it
        try:
            return float(self.idle_seconds()) >= TOUCH_QUIET
        except (TypeError, ValueError):
            return True
