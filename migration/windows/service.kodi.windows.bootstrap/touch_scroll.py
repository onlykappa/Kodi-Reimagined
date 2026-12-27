"""Windows vertical touch and trackpad scrolling on Home and the show page. Coordinates are in Kodi's 1920-wide skin units."""
import math
import re
import time

CANVASES = (1080, 1200, 1280)   # the 1920-wide canvases the skin may declare (screenshape.py); the one nearest the window's shape is Kodi's

TABS = {'': 9900, 'home': 9900, 'movies': 9901, 'tv': 9902}
TAB = 'Window(Home).Property(Portrait.Tab)'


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
    def __init__(self, width, height, label, canvases=CANVASES, less=120, bar_less=None):
        """The scrolled control is the canvas less `less` (Home's column: its 120 header; the show page: 0); its bar starts at y 130 and is the canvas less `bar_less`
        (default: the control less 20). Both end at the canvas bottom, so a 16:10 or 3:2 canvas gives them its extra height."""
        self.native, self.total = map(int, label.split('/'))
        canvas = min(canvases, key=lambda h: abs(1920 * height / width - h))
        self.scale = height / canvas
        self.room = canvas - less
        self.limit = self.total - self.room
        self.x = round(1907 * width / 1920)
        self.ratio = ((self.room - 20) if bar_less is None else canvas - bar_less) / self.total if self.total else 0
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

class PageBar:
    """The show page has no native scroller: a stroke moves our own page (page_scroll)."""
    def __init__(self, page):
        self.page = page

    def move(self, offset):
        self.page.to(offset)

    def close(self):
        pass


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
                # Seen 2026-12-26: one press was not always taken in time, the rows went back and the next stroke started far from where this one ended. Press again.
                for attempt in range(3):
                    self.bar.move(target)
                    self.bar.close()
                    deadline = time.perf_counter() + .18
                    taken = False
                    while not taken and time.perf_counter() < deadline and self.valid():
                        pos = self.xbmc.getInfoLabel(label).partition('/')[0]
                        taken = bool(pos) and abs(int(pos) - target) <= 3
                        if not taken:
                            time.sleep(.002)
                    if taken or not self.valid():
                        break
        finally:
            self.bar.close()
            self.move(self.track.native)


VERSION = 'v5-column'
HOME = 'Window.IsActive(home) + !System.HasModalDialog + !System.HasActiveModalDialog'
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


class HomeTouch:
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
        """True on the page a vertical finger or trackpad stroke scrolls as a whole: the show page. Home, Movies and TV take a finger and the trackpad as Live
        does, rows step and Kodi glides there (Sir, 2026-12-26: "keep what we have"). Their smooth stroke (Column) is unused since; its removal is 1.4's."""
        return bool(xbmc.getCondVisibility(SHOW))

    def refresh(self, xbmc, window):
        """Read the native range outside the frame loop. GUI info calls can wait a full render."""
        if xbmc.getCondVisibility(HOME):
            ident = TABS.get(xbmc.getInfoLabel(TAB))
        elif xbmc.getCondVisibility(SHOW):
            ident = SHOW_BAR
        else:
            ident = None
        if ident == SHOW_BAR:
            page = self.page
            self.snapshot = (ident, '%d/%d' % (round(page.offset), page.content), time.perf_counter()) if page and page.limit else None
        else:
            self.snapshot = None if not ident or not xbmc.getCondVisibility('Control.IsVisible(%d)' % ident) else (
                ident, xbmc.getInfoLabel('Control.GetLabel(%d)' % ident), time.perf_counter())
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
        if not snap or snap[0] != SHOW_BAR:
            return
        now = time.perf_counter()
        if now - self.asked >= HOLD_ASK:
            self.asked = now
            if not self.pannable(xbmc):
                self.snapshot = None
                return
        self.snapshot = (snap[0], snap[1], now)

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
                why = 'cancelled' if s.cancelled else 'no list seen' if not snap else 'list seen %.1f s ago' % (time.perf_counter() - snap[2]) if time.perf_counter() - snap[2] > .5 else None
                if why:
                    log('TouchScroll %s %s stroke dropped: %s' % (VERSION, 'trackpad' if s.wheel else 'finger', why))
                    continue
                ident, label, _ = snap
                rect = wintypes.RECT()
                if user32.GetForegroundWindow() != s.hwnd or not user32.GetClientRect(s.hwnd, ctypes.byref(rect)):
                    continue
                if ident == SHOW_BAR:
                    track = Track(rect.right, rect.bottom, label, self.canvases, 0)
                else:
                    track = Track(rect.right, rect.bottom, label, self.canvases)
                def valid():
                    current = self.snapshot
                    return (current and current[0] == ident and time.perf_counter() - current[2] < .5
                            and user32.GetForegroundWindow() == s.hwnd)
                if ident == SHOW_BAR:
                    bar = PageBar(self.page)
                else:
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
                log('TouchScroll %s bar=%s %s from=%s firstMs=%d ticks=%d gapsOver25ms=%d target=%d fps=%s' %
                    ((VERSION, ident, 'trackpad' if s.wheel else 'finger', track.native) + metrics + (xbmc.getInfoLabel('System.FPS'),)))
            except Exception as error:
                log('TouchScroll %s skipped: %s' % (VERSION, type(error).__name__))
            finally:
                s.finished = True
