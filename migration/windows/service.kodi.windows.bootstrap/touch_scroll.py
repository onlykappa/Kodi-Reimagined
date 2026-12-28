"""Windows vertical touch and trackpad scrolling of the show page. Coordinates are in Kodi's 1920-wide skin units. Home, Movies and TV step by row and Kodi glides
there, as on Live (Sir, 2026-12-26: "keep what we have")."""
import math
import re
import time

CANVASES = (1080, 1200, 1280)   # the 1920-wide canvases the skin may declare (screenshape.py); the one nearest the window's shape is Kodi's

def declared(addon_text):
    """The canvas heights the skin's addon.xml declares for its 1920-wide 1080i folder. Owner 2026-12-20 (#196 on a 3:2 screen, swipes "laggy"): the package kept only
    1080, so Kodi stretched it, while the scroller assumed 1280 and dragged the bar to the wrong place when a swipe ended."""
    heights = []
    for tag in re.findall(r'<res\b[^>]*>', addon_text or ''):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', tag))
        if attrs.get('folder') == '1080i' and attrs.get('width') == '1920' and attrs.get('height', '').isdigit():
            heights.append(int(attrs['height']))
    return tuple(sorted(set(heights))) or (1080,)


class Track:
    def __init__(self, width, height, label, canvases=CANVASES):
        """The show page is as high as the canvas, so a 16:10 or 3:2 canvas gives it its extra height. label: 'offset/content'."""
        self.native, self.total = map(int, label.split('/'))
        self.room = min(canvases, key=lambda h: abs(1920 * height / width - h))
        self.scale = height / self.room
        self.limit = self.total - self.room
        if self.limit <= 0 or not 0 <= self.native <= self.limit:
            raise ValueError('no scroll range')


class PageBar:
    """The show page has no native scroller: a stroke moves our own page (page_scroll)."""
    def __init__(self, page):
        self.page = page

    def move(self, offset):
        self.page.to(offset)

    def close(self):
        pass


VERSION = 'v6-page'
# Owner 2026-12-20: "when i use touch screen on tv epsiode page it only drags the episode list not the whole page". The show page is one page we move ourselves
# (page_scroll; ui/show.py: group 9900, bar 9990).
SHOW = 'Window.IsActive(videos) + [Container.Content(seasons) | Container.Content(episodes)] + !System.HasModalDialog + !System.HasActiveModalDialog'
SHOW_BAR = 9990
HOLD_ASK = .25   # seconds between looks, mid-stroke, at whether the show page is still the one in front
DECAY = 3.6
WHEEL_PX = 1.2      # screen pixels per trackpad wheel unit (a mouse notch is 120)
WHEEL_END = .12     # s without a trackpad message ends the stroke; Windows sends the trackpad's own glide, so no glide is added


class Stroke:
    """Use original touch samples, including those before the worker wakes and after its last tick."""
    def __init__(self, hwnd, now):
        self.hwnd = hwnd
        self.points = [(now, 0)]
        self.started = self.lift = None
        self.cancelled = self.finished = False
        self.wheel = False
        self.acc = 0.0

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
            if stroke.wheel and stroke.lift is None and now - stroke.points[-1][0] > WHEEL_END:
                stroke.lift = now   # late after the last sample: no added glide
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


class PageTouch:
    """Only the hook publishes strokes. Never wait for a Kodi lock in a low-level input callback."""
    def __init__(self, page=None):
        import queue
        self.page = page
        self.queue = queue.Queue()
        self.current = None
        self.snapshot = None
        self.asked = 0.0
        self.active = self.published = False
        self.canvases = CANVASES

    def pannable(self, xbmc):
        """True on the page a vertical finger or trackpad stroke scrolls as a whole: the show page."""
        return bool(xbmc.getCondVisibility(SHOW))

    def refresh(self, shown, window):
        """Where the page is, for the next stroke. shown: pannable()'s answer. Asks Kodi nothing itself."""
        page = self.page
        self.snapshot = ('%d/%d' % (round(page.offset), page.content), time.perf_counter()) if shown and page and page.limit else None
        if self.active != self.published:
            self.published = self.active
            if self.published:
                window.setProperty('Windows.TouchScroll', '1')
            else:
                window.clearProperty('Windows.TouchScroll')

    def hold(self, xbmc):
        """Mid-stroke on the show page what was read before the stroke stays good (the page's range there is our own number); without this the stroke counted its list
        as unseen after half a second and stopped under the finger. Every HOLD_ASK it is asked, and nothing else, whether that page is still in front: leaving it, or
        a card opening, ends the stroke at once."""
        snap = self.snapshot
        if not snap:
            return
        now = time.perf_counter()
        if now - self.asked >= HOLD_ASK:
            self.asked = now
            if not self.pannable(xbmc):
                self.snapshot = None
                return
        self.snapshot = (snap[0], now)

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

    def wheel(self, hwnd, delta, now):
        """A trackpad message (a fraction of a notch) as part of one continuous stroke; a pause of WHEEL_END starts a new one. Wheel up moves the page down, as a finger does."""
        s = self.current
        if not s or not s.wheel or s.cancelled or s.lift is not None or now - s.points[-1][0] > WHEEL_END:
            if s and not s.cancelled and s.lift is None:
                s.lift = now
            s = self.current = Stroke(hwnd, now)
            s.wheel = True
        s.acc += delta * WHEEL_PX
        self.move(s.acc, now)

    def run(self, xbmc, monitor, log, user32):
        import ctypes
        import queue
        from ctypes import wintypes
        winmm = ctypes.WinDLL('winmm')
        try:
            import xbmcvfs
            with open(xbmcvfs.translatePath('special://skin/addon.xml'), encoding='utf-8') as handle:
                self.canvases = declared(handle.read())
        except Exception as error:
            log('TouchScroll canvases unknown (%s): assuming %s' % (type(error).__name__, self.canvases))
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
                why = 'cancelled' if s.cancelled else 'no list seen' if not snap else 'list seen %.1f s ago' % (time.perf_counter() - snap[1]) if time.perf_counter() - snap[1] > .5 else None
                if why:
                    log('TouchScroll %s %s stroke dropped: %s' % (VERSION, 'trackpad' if s.wheel else 'finger', why))
                    continue
                rect = wintypes.RECT()
                if user32.GetForegroundWindow() != s.hwnd or not user32.GetClientRect(s.hwnd, ctypes.byref(rect)):
                    continue
                track = Track(rect.right, rect.bottom, snap[0], self.canvases)
                def valid():
                    current = self.snapshot
                    return (current and time.perf_counter() - current[1] < .5 and user32.GetForegroundWindow() == s.hwnd)
                bar = PageBar(self.page)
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
                if self.snapshot and metrics[0] >= 0:
                    self.snapshot = ('%d/%d' % (metrics[3], track.total), time.perf_counter())
                log('TouchScroll %s bar=%s %s from=%s firstMs=%d ticks=%d gapsOver25ms=%d target=%d fps=%s' %
                    ((VERSION, SHOW_BAR, 'trackpad' if s.wheel else 'finger', track.native) + metrics + (xbmc.getInfoLabel('System.FPS'),)))
            except Exception as error:
                log('TouchScroll %s skipped: %s' % (VERSION, type(error).__name__))
            finally:
                s.finished = True
