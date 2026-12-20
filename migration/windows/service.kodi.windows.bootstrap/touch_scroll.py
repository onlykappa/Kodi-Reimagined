"""Windows Home vertical touch. Coordinates are in Kodi's 1920-wide skin units."""
import math
import time

TABS = {'': 9900, 'home': 9900, 'movies': 9901, 'tv': 9902}
TAB = 'Window(Home).Property(Portrait.Tab)'


class Track:
    def __init__(self, width, height, label):
        self.native, self.total = map(int, label.split('/'))
        canvas = min((1080, 1200, 1280), key=lambda h: abs(1920 * height / width - h))
        self.scale = height / canvas
        self.room = canvas - 120
        self.limit = self.total - self.room
        self.x = round(1907 * width / 1920)
        self.ratio = (self.room - 20) / self.total if self.total else 0
        if self.limit <= 0 or not 0 <= self.native <= self.limit:
            raise ValueError('no scroll range')

    def y(self, offset):
        return round((130 + (offset + self.room / 2) * self.ratio) * self.scale)


class Bar:
    """Route a drag to our own Kodi window. Never hold a system button or move the Windows cursor."""
    def __init__(self, hwnd, track):
        import ctypes
        from ctypes import wintypes
        self.post = ctypes.WinDLL('user32', use_last_error=True).PostMessageW
        self.post.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self.hwnd, self.track = hwnd, track
        self.last = track.y(track.native)
        self.held = False

    def event(self, code, y):
        if not self.post(self.hwnd, code, int(code != 0x202 and self.held), (y << 16) | self.track.x):
            raise OSError('Kodi scroll unavailable')

    def move(self, offset):
        y = self.track.y(offset)
        if y == self.last:
            return
        if not self.held:
            self.event(0x200, self.last)
            self.held = True
            self.event(0x201, self.last)
        self.event(0x200, y)
        self.last = y

    def close(self):
        if self.held:
            self.event(0x202, self.last)
            self.held = False

class Column:
    # A grouplist lays out the next child at y + height + gap. The empty
    # bookends move the rows without moving the clip or changing the range.
    def __init__(self, hwnd, track, ident, xbmc, valid):
        import xbmcgui
        self.track, self.ident, self.xbmc, self.valid = track, ident, xbmc, valid
        self.window = xbmcgui.Window(10000)
        first = 9800 + (ident - 9900) * 2
        self.lead = self.window.getControl(first)
        self.tail = self.window.getControl(first + 1)
        self.bar = Bar(hwnd, track)
        self.shift = 0
        # Wake the idle timer just once. No pointer motion over the row or header.
        self.bar.event(0x200, self.bar.last)

    def move(self, offset):
        shift = round(self.track.native - offset)
        if self.shift == shift:
            return
        # Extend before shrinking. Kodi may render between the two GUI locks.
        if shift > self.shift:
            self.lead.setPosition(0, -21 + shift)
            self.tail.setPosition(0, -21 - shift)
        else:
            self.tail.setPosition(0, -21 - shift)
            self.lead.setPosition(0, -21 + shift)
        self.shift = shift

    def close(self):
        if not self.shift:
            return
        try:
            if (self.valid() and self.xbmc.getCondVisibility(HOME)
                    and TABS.get(self.xbmc.getInfoLabel(TAB)) == self.ident
                    and self.xbmc.getCondVisibility('Control.IsVisible(%d)' % self.ident)):
                # Sync the native offset once when the finger and glide stop.
                label = 'Control.GetLabel(%d)' % self.ident
                target = self.track.native - self.shift
                self.bar.move(target)
                self.bar.close()
                deadline = time.perf_counter() + .18
                while time.perf_counter() < deadline and self.valid():
                    pos = self.xbmc.getInfoLabel(label).partition('/')[0]
                    if pos and abs(int(pos) - target) <= 3:
                        break
                    time.sleep(.002)
        finally:
            self.bar.close()
            self.move(self.track.native)


VERSION = 'v5-column'
HOME = 'Window.IsActive(home) + !System.HasModalDialog + !System.HasActiveModalDialog'
DECAY = 3.6


class Stroke:
    """Use original touch samples, including those before the worker wakes and after its last tick."""
    def __init__(self, hwnd, now):
        self.hwnd = hwnd
        self.points = [(now, 0)]
        self.started = self.lift = None
        self.cancelled = self.finished = False

    def add(self, now, dy):
        if self.started is None:
            self.started = now
        self.points.append((now, dy))
        del self.points[:-32]

    def velocity(self):
        end, pos = self.points[-1]
        if self.lift is None or self.lift - end > .055:
            return 0
        start, first = next(p for p in self.points if end - p[0] <= .075)
        if end - start < .012:
            return 0
        speed = (pos - first) / (end - start)
        return max(-4800, min(4800, speed)) if abs(speed) >= 350 else 0

    def sample(self, now):
        points = self.points[:]
        end, pos = points[-1]
        if self.lift is not None:
            dt = max(now - self.lift, 0)
            speed = self.velocity()
            friction = math.exp(-DECAY * dt)
            return pos + speed * (1 - friction) / DECAY, abs(speed) * friction < 38
        # Only interpolate when samples bracket this display tick. No artificial delay at onset.
        stamp = now - .008
        if len(points) > 2 and stamp < end:
            for i in range(len(points) - 2, -1, -1):
                t, y = points[i]
                if t <= stamp:
                    t2, y2 = points[i + 1]
                    return y + (y2-y)*(stamp-t)/(t2-t), False
        return pos, False


def drive(stroke, track, bar, valid, tick, clock=time.perf_counter):
    previous, offset = 0, track.native
    ticks = late = 0
    first = last = None
    try:
        while not stroke.cancelled and valid():
            now = clock()
            if stroke.lift is None and now - stroke.points[-1][0] > 3:
                break
            distance, done = stroke.sample(now)
            raw = offset - (distance - previous) / track.scale
            offset = min(track.limit, max(0, raw))
            previous = distance
            bar.move(offset)
            if first is None:
                first = clock()
            if last is not None:
                ticks += 1
                late += now - last > .025
            last = now
            if done or (stroke.lift is not None and raw != offset):
                break
            tick()
    finally:
        bar.close()
    return (round(1000*(first - stroke.started)) if first else -1, ticks, late, round(offset))


class HomeTouch:
    """Only the hook publishes strokes. Never wait for a Kodi lock in a low-level input callback."""
    def __init__(self):
        import queue
        self.queue = queue.Queue()
        self.current = None
        self.snapshot = None
        self.active = self.published = False

    def refresh(self, xbmc, window):
        """Read the native range outside the frame loop. GUI info calls can wait a full render."""
        ident = TABS.get(xbmc.getInfoLabel(TAB)) if xbmc.getCondVisibility(HOME) else None
        self.snapshot = None if not ident or not xbmc.getCondVisibility('Control.IsVisible(%d)' % ident) else (
            ident, xbmc.getInfoLabel('Control.GetLabel(%d)' % ident), time.perf_counter())
        if self.active != self.published:
            self.published = self.active
            if self.published:
                window.setProperty('Windows.TouchScroll', '1')
            else:
                window.clearProperty('Windows.TouchScroll')

    def press(self, hwnd, now):
        old = self.current
        if old:
            old.cancelled = True
        self.current = Stroke(hwnd, now)
        return bool(old and old.started is not None and old.lift is not None and
                    not old.finished and abs(old.velocity()) > 0)

    def move(self, dy, now):
        s = self.current
        if not s or s.cancelled or s.lift is not None:
            return
        first = s.started is None
        s.add(now, dy)
        if first:
            self.queue.put(s)

    def release(self, now):
        if self.current:
            self.current.lift = now

    def run(self, xbmc, monitor, log, user32):
        import ctypes
        import queue
        from ctypes import wintypes
        winmm = ctypes.WinDLL('winmm')
        # DwmFlush plus a GUI lock can consume two refreshes. Pace against absolute
        # deadlines, skipping missed ticks instead of building up a queue.
        def tick():
            nonlocal deadline
            now = time.perf_counter()
            deadline += 1/60
            if deadline < now - 1/60:
                deadline = now
            time.sleep(max(.001, deadline - now))
        while not monitor.abortRequested():
            try:
                s = self.queue.get(timeout=.25)
            except queue.Empty:
                continue
            try:
                snap = self.snapshot
                if s.cancelled or not snap or time.perf_counter() - snap[2] > .5:
                    continue
                ident, label, _ = snap
                rect = wintypes.RECT()
                if user32.GetForegroundWindow() != s.hwnd or not user32.GetClientRect(s.hwnd, ctypes.byref(rect)):
                    continue
                track = Track(rect.right, rect.bottom, label)
                def valid():
                    current = self.snapshot
                    return (current and current[0] == ident and time.perf_counter() - current[2] < .5
                            and user32.GetForegroundWindow() == s.hwnd)
                bar = Column(s.hwnd, track, ident, xbmc, valid)
                self.active = True
                fast_timer = winmm.timeBeginPeriod(1) == 0
                deadline = time.perf_counter()
                try:
                    metrics = drive(s, track, bar, valid, tick)
                finally:
                    self.active = False
                    if fast_timer:
                        winmm.timeEndPeriod(1)
                s.finished = True
                if self.snapshot and self.snapshot[0] == ident and metrics[0] >= 0:
                    self.snapshot = (ident, '%d/%d' % (metrics[3], track.total), time.perf_counter())
                log('TouchScroll %s bar=%s from=%s firstMs=%d ticks=%d gapsOver25ms=%d target=%d fps=%s' %
                    ((VERSION, ident, track.native) + metrics + (xbmc.getInfoLabel('System.FPS'),)))
            except Exception as error:
                log('TouchScroll %s skipped: %s' % (VERSION, type(error).__name__))
            finally:
                s.finished = True
