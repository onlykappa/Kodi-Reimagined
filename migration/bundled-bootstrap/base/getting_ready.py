"""The "Getting Kodi ready" screen: shown only on the first open, while the one-time set-up runs (owner-approved docs/design/getting-ready-mockups.html, 2026-12-03).

Kodi's own K mark on black, one thin blue line, a percentage and one status line. The K is drawn here from its four shapes (the repository takes no images: portrait.football
is the precedent) and written to the skin as extras/portrait/kodi_k.png. The service sets three Home window properties as set-up moves on (set_stage); the window only reads them.
Plain Python apart from the Screen class: no Kodi modules are imported at the top."""
import math
from reimagined_words import t

WINDOW = 'IOSGettingReady.xml'
PCT, STATUS, LEAD = 'KodiIOS.Ready.Pct', 'KodiIOS.Ready.Status', 'KodiIOS.Ready.Lead'
TEXTURE = 'kodi_k.png'
BLUE = 'FF12B2E7'
FIRST_LEAD = 'This only happens the first time.'
RESUME_LEAD = 'Picking up where it left off.'

# The service's startup stages (service.stage) and how far along they are, with the plain-words status for the person. Percentages are a guide, not a measurement:
# the log of the first open on the iPhone 7 (build 933) shows set-up taking about 89 s, most of it the skin copy (initialize) and the menu build.
STAGES = {
    'prepare': (2, 'Preparing the app'), 'navigation': (6, 'Preparing the app'), 'initialize': (12, 'Setting up add-ons'),
    'await_skin_confirmation': (42, 'Setting up add-ons'), 'skin_preferences': (52, 'Building Home'), 'phone_menus': (64, 'Building Home'),
    'build_views': (74, 'Building Home'), 'build_shortcuts': (82, 'Building Home'), 'generation_verified': (90, 'Loading your first rows'), 'portrait_files': (91, 'Building Home'),
    'enable_addons': (93, 'Loading your first rows'), 'sources': (96, 'Setting up Sports'), 'complete': (100, 'Loading your first rows'),
}


def progress(stage, last=0):
    """(percent, status) for a startup stage. Never goes backwards; a stage the table does not know keeps where it was."""
    pct, status = STAGES.get(stage, (last, ''))
    return max(pct, last), t(status) if status else ''


# --- the K, from its four shapes ------------------------------------------------------------------------------------
# Corner points of the four shapes in a 305 x 302 box (read off Kodi's own logo): the tall left shape, the right and bottom diamonds, the small triangle.
SHAPES = (((95, 50), (152, 0), (208, 62), (95, 173)),
          ((181, 146), (241, 90), (298, 146), (237, 208)),
          ((0, 147), (52, 94), (51, 204)),
          ((153, 180), (209, 236), (156, 296), (91, 241)))
BOX = (305, 302)
CORNER = 9      # the logo's corner radius in that box


def _ccw(points):
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))
    return list(points) if area > 0 else list(reversed(points))


def _inset(points, r):
    """The convex polygon with every edge moved inwards by r."""
    pts = _ccw(points)
    lines = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        nx, ny = dy / length, -dx / length        # outward normal of a counter-clockwise polygon in y-down coordinates is (dy, -dx)
        lines.append((nx, ny, nx * a[0] + ny * a[1] - r))
    out = []
    for i in range(len(lines)):
        a1, b1, c1 = lines[i - 1]
        a2, b2, c2 = lines[i]
        det = a1 * b2 - a2 * b1
        out.append(((c1 * b2 - c2 * b1) / det, (a1 * c2 - a2 * c1) / det))
    return out


def _signed(points, x, y):
    """Signed distance from (x, y) to a convex polygon: negative inside."""
    pts = _ccw(points)
    inside = -1e9
    near = 1e9
    for a, b in zip(pts, pts[1:] + pts[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        inside = max(inside, (dy * (x - a[0]) - dx * (y - a[1])) / length)
        t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (length * length)))
        near = min(near, math.hypot(x - a[0] - t * dx, y - a[1] - t * dy))
    return inside if inside < 0 else near


def k_png(size=240, png=None):
    """The K as PNG bytes, size pixels wide, white-blue on transparent. png(width, height, pixel) is portrait.png (passed in so this file stays standalone)."""
    if png is None:
        import portrait
        png = portrait.png
    scale = size / BOX[0]
    height = max(1, round(BOX[1] * scale))
    # One distance per pixel (not a grid of samples): a rounded shape is its corner polygon moved in by CORNER, then grown by CORNER; the pixel's coverage is
    # 0.5 minus that distance in pixels. A shape is only measured near its own box, which keeps this to well under a second on a phone.
    shapes = []
    for s in SHAPES:
        xs, ys = [q[0] for q in s], [q[1] for q in s]
        shapes.append((_inset(s, CORNER), min(xs) - 3, max(xs) + 3, min(ys) - 3, max(ys) + 3))
    top, bottom = (0x3C, 0xC6, 0xF1), (0x12, 0xB2, 0xE7)       # Kodi's blue, a little lighter at the top

    def pixel(px, py):
        x, y = (px + .5) / scale, (py + .5) / scale
        best = 1e9
        for poly, x0, x1, y0, y1 in shapes:
            if x0 <= x <= x1 and y0 <= y <= y1:
                best = min(best, _signed(poly, x, y) - CORNER)
        alpha = max(0.0, min(1.0, .5 - best * scale))
        if alpha <= 0:
            return (0, 0, 0, 0)
        k = py / max(1, height - 1)
        return (int(top[0] + (bottom[0] - top[0]) * k), int(top[1] + (bottom[1] - top[1]) * k), int(top[2] + (bottom[2] - top[2]) * k), int(255 * alpha))
    return png(size, height, pixel)


# --- the window -----------------------------------------------------------------------------------------------------
def glow_png(png, size=160):
    """The soft blue glow behind the K: a round fade from the centre, scaled up smoothly by Kodi."""
    half = size / 2

    def pixel(x, y):
        d = math.hypot(x + .5 - half, y + .5 - half) / half
        return (0x12, 0xB2, 0xE7, int(120 * max(0.0, 1 - d) ** 2.2))
    return png(size, size, pixel)


COVER = '!Skin.HasSetting(Portrait.FuseStartupDone) | Skin.HasSetting(Portrait.FirstCover)'
COVER_SETTING = 'Portrait.FirstCover'
COVER_TAB = 'cover'   # Window(home) Portrait.Tab while the cover is up: the native tab bar shows only for '', movies or tv (the Kodi patch's kGlassBarPages), so it stays hidden over the cover


def cover(p):
    """The same screen drawn inside Startup.xml and Home.xml, on top of everything, from the first frame of a first launch (owner, 2026-12-03, build 971: "it was not the first screen seen
    upon opening the app": Kodi showed Home for about 16 s before the service could open the dialog). Shown only while Portrait.FirstCover is set: Startup.xml sets it on a fresh install
    (an install that already ran has Portrait.FuseStartupDone and never gets it) and the service clears it when set-up ends. Skin settings survive the skin reloads set-up makes."""
    # The button takes every touch, so nothing under the cover can be tapped or swiped (build 971: the person could swipe around Home before the screen came).
    return ('<control type="group"><visible>%s</visible><control type="button" id="9399"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus /></control>%s</control>'
            % (COVER, p.WIDTH, p.HEIGHT, body(p, fallback=True)))


def body(p, fallback=False):
    """The Getting ready controls (also used by the cover). `fallback` shows the first status words before the service has set any."""
    side, width = p.SIDE + 36, p.WIDTH - 2 * (p.SIDE + 36)
    k_w = 400
    k_h = round(k_w * BOX[1] / BOX[0])
    glow = 1000
    body = p.backdrop()
    body += ('<control type="image"><centerleft>50%%</centerleft><centertop>40%%</centertop><width>%d</width><height>%d</height><texture>%s%s</texture></control>'
             % (glow, glow, p.MEDIA, 'kodi_glow.png'))
    body += ('<control type="image"><centerleft>50%%</centerleft><centertop>40%%</centertop><width>%d</width><height>%d</height><texture>%s%s</texture></control>'
             % (k_w, k_h, p.MEDIA, TEXTURE))
    body += '<control type="group"><bottom>330</bottom><width>%d</width><height>340</height>' % p.WIDTH
    body += p.label(side, 0, width, 100, t('Getting Kodi ready'), 'p_title', p.WHITE, 'center')
    body += p.label(side, 104, width, 60, '$INFO[Window(Home).Property(%s)]' % LEAD, 'p_sub', p.GREY, 'center')
    if fallback:
        body += p.label(side, 104, width, 60, FIRST_LEAD, 'p_sub', p.GREY, 'center', '<visible>String.IsEmpty(Window(Home).Property(%s))</visible>' % LEAD)
    # The line: a faint track and 100 one-percent slices that show as the percentage passes them (a progress control reads only whole-number infolabels, not a window property).
    body += p.image(side, 232, width, 8, p.MEDIA + 'white.png', '33FFFFFF')
    for i in range(100):
        x0, x1 = side + round(i * width / 100), side + round((i + 1) * width / 100)
        body += p.image(x0, 232, x1 - x0 + 1, 8, p.MEDIA + 'white.png', BLUE, '<visible>Integer.IsGreater(Window(Home).Property(%s),%d)</visible>' % (PCT, i))
    body += p.label(side, 262, width - 200, 56, '$INFO[Window(Home).Property(%s)]' % STATUS, 'p_foot', p.GREY)
    if fallback:
        body += p.label(side, 262, width - 200, 56, t('Preparing the app'), 'p_foot', p.GREY, 'left', '<visible>String.IsEmpty(Window(Home).Property(%s))</visible>' % STATUS)
    body += p.label(side + width - 200, 262, 200, 56, '$INFO[Window(Home).Property(%s)] %%' % PCT, 'p_foot', p.GREY, 'right', '<visible>!String.IsEmpty(Window(Home).Property(%s))</visible>' % PCT if fallback else '')
    if fallback:
        body += p.label(side + width - 200, 262, 200, 56, '0 %', 'p_foot', p.GREY, 'right', '<visible>String.IsEmpty(Window(Home).Property(%s))</visible>' % PCT)
    body += '</control>'
    # Bottom middle, centred, in the same two-weight style as the approved board.
    body += '<control type="group"><bottom>96</bottom><width>%d</width><height>150</height>' % p.WIDTH
    body += p.label(side, 0, width, 64, t('Stay in Kodi'), 'p_foot_b', p.WHITE, 'center')
    body += p.label(side, 64, width, 64, 'until this finishes. Leaving pauses it.', 'p_foot', p.GREY, 'center')
    body += '</control>'
    return body


def page(p):
    """portrait/IOSGettingReady.xml: black, the K on a soft glow, a title, one status line, one thin blue line. Positions are percentages / bottom-anchored so the 1920 and 2090 canvases both fit."""
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: first-open Getting ready screen -->'
            '<window type="dialog"><defaultcontrol always="true">9300</defaultcontrol><controls>'
            '<control type="button" id="9300"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus /></control>'
            % (p.WIDTH, p.HEIGHT) + body(p) + '</controls></window>')


def files(p):
    xml = page(p).encode()
    out = {folder + '/' + WINDOW: xml for folder in ('portrait', '1080i')}
    out['extras/portrait/' + TEXTURE] = k_png(240, p.png)
    out['extras/portrait/kodi_glow.png'] = glow_png(p.png)
    return out


# --- running it ------------------------------------------------------------------------------------------------------
class Screen:
    """Opens the window without blocking once Home is up, keeps it up (a skin reload closes dialogs) and updates the three properties.
    Kodi modules are passed in: show_window(name) returns the opened window, home_ready() says whether Home is showing."""

    def __init__(self, xbmc, xbmcgui, show_window, home_ready, log=lambda text: None):
        self.xbmc, self.show_window, self.home_ready, self.log = xbmc, show_window, home_ready, log
        self.pct = 0          # where the last stage put it
        self.shown = 0        # what the person sees: creeps forward between stages so the line never sits still
        self.stop = False
        self.window = None
        import threading
        self.lock = threading.Lock()   # open and finish never overlap (build 1069, owner fresh-device log: the keeper re-opened the screen just after finish closed it, and it stayed up under the checklist)
        self.home = xbmcgui.Window(10000)

    def start(self, resume=False):
        import threading
        self.home.setProperty(LEAD, t(RESUME_LEAD if resume else FIRST_LEAD))
        self.home.setProperty(PCT, '0')
        self.home.setProperty(STATUS, t('Resuming set-up') if resume else t('Preparing the app'))
        threading.Thread(target=self._keep, daemon=True).start()

    def _open(self):
        with self.lock:
            if self.stop:return     # finish() already ran: never open it again
            try:
                self.window = self.show_window(WINDOW)
            except Exception as error:      # never hold set-up back for a picture
                self.window = None
                self.log('getting ready: could not open (%s)' % type(error).__name__)

    def _keep(self):
        monitor = self.xbmc.Monitor()
        tick = 0
        while not self.stop and not monitor.waitForAbort(0.5):
            tick += 1
            if tick % 3 == 0:
                self._creep()
            try:
                if not self.home_ready():
                    continue
                if self.window is None or not self.xbmc.getCondVisibility('Window.IsActive(%s)' % WINDOW):     # by file name: a window object has no id to ask (rig, 2026-12-03: asking it re-opened the screen every half second)
                    self._open()
            except Exception:
                self.window = None

    def _creep(self):
        """One percent forward, never past the point just before the next stage's own figure (so a slow stage keeps moving and a fast one is never overtaken)."""
        later = [v for v, _ in STAGES.values() if v > self.pct]
        cap = (min(later) if later else 100) - 1
        if self.shown < min(cap, 99):
            self.shown += 1
            self.home.setProperty(PCT, str(self.shown))

    def set_stage(self, stage):
        self.pct, status = progress(stage, self.pct)
        self.shown = max(self.shown, self.pct)
        self.home.setProperty(PCT, str(self.shown))
        if status:
            self.home.setProperty(STATUS, status)

    def finish(self):
        with self.lock:
            self.stop = True
            try:
                if self.window is not None:
                    self.window.close()
            except Exception:
                pass
        for key in (PCT, STATUS, LEAD):
            self.home.clearProperty(key)
