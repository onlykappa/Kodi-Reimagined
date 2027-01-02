"""Windows-only Play on TV pages (approved boards 1-6c of docs/design/windows-airplay-mockups.html, 2026-12-13).

Two windows, both written by install(skin) and opened by playontv_ui.py in the Windows bootstrap add-on:
  IOSWinPlayOnTV.xml     a centred dark card (820 wide) whose content follows Window.Property(pt.state):
                         search (looking for TVs) | choose (the TVs found, "Ready" / "Needs PIN") | pin (four boxes) | connect (the iPhone's ring and three steps) | error (icon, title, text, two buttons).
  IOSWinPlayOnTVNow.xml  the full "playing on <TV>" page, round 2 (docs/design/windows-airplay-now-v2-mockups.html, boards A-F, owner approved 2026-12-13): a large poster, the title,
                         a bar that can be dragged or clicked (Kodi's slider) with time played and time left, plain -10 / +10 arrows, one round pause button, "Watch on this PC" and
                         "Stop" that show at once that they are working (pt.busy), and the key hint.
The loader is the one the iPhone has: a grey ring with a blue arc that turns, and a full blue ring when the picture starts. Colours are the shared tokens; the Now page is tinted from the
poster (Window.Property(pt.tint), a dark ARGB colour the script works out). Nothing here is shown until the script opens it, and the corner button stays hidden until AirPlay is proven.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p

CARD_FILE, NOW_FILE = 'IOSWinPlayOnTV.xml', 'IOSWinPlayOnTVNow.xml'
CARD_W, PAD = 820, 56
INNER = CARD_W - 2 * PAD
INK = 'FF000000'
AMBER, RED = 'FFFF9F0A', 'FFFF453A'
QUIET = 'FFA1A1A6'      # neutral grey for the accents the pages had in blue (owner, 2026-12-15: black pages, grey and white accents, Live in red)
BLACK = 'FF000000'
SPORT = 'String.IsEqual(Window.Property(pt.sport),1)'
SEARCH_CANCEL = 9701
CHOOSE_CANCEL = 9710
CHOOSE_ROWS = (9711, 9712, 9713, 9714, 9715)      # five TVs show at once (the list showed four and hid a fifth); more scroll under a bar
CHOOSE_TRACK, CHOOSE_THUMB = 9717, 9718      # the scroll bar of the TV list, drawn only when more than five TVs answered (the script sizes the thumb)
TRACK_X, TRACK_W = CARD_W - 28, 6
PIN_CANCEL = 9720
STOP = 9730
PRIMARY, SECONDARY = 9741, 9742
PAUSE, HIDE, WATCH, END = 9812, 9820, 9821, 9822
SUBS, SUB_LIST, SUB_BAR, SUB_ROWS = 9830, 9832, 9833, 5      # the Subtitles button and its list (boards airplay-02 and 02b, approved by Sir, 2026-12-31)
FILL = 9804                       # the played part of the bar (an image as high as the track, its width set by the script, under the slider)
ROW = 96


def state(*names):
    return ' | '.join('String.IsEqual(Window.Property(pt.state),%s)' % n for n in names)


def prop(name):
    return '$INFO[Window.Property(%s)]' % name


def _text(y, h, text, font, color, extra=''):
    return p.label(PAD, y, INNER, h, text, font, color, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>' + extra)


def _card(height, condition, body):
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s</control>'
            % (condition, CARD_W, height, p.surface(0, 0, CARD_W, height, 'group.png', p.SURFACE, 72), body))


def _pill(ident, y, fill, text, onup, ondown, dark=False, show=''):
    ink = INK if dark else p.WHITE
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>72</height><label>[B]%s[/B]</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>'
            '<onup>%d</onup><ondown>%d</ondown>%s</control>' % (ident, PAD, y, INNER, text, ink, ink, fill, p.MEDIA, fill, p.MEDIA, onup, ondown, show))


def _link(ident, y, text, onup, ondown, show=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>60</height><label>%s</label><font>wd_body</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown>%d</ondown>%s</control>' % (ident, PAD, y, INNER, text, QUIET, p.WHITE, onup, ondown, show))


def _round(y, size=96):
    """A round glass icon (the TV or the crossed-out TV) centred on the card."""
    x = (CARD_W - size) // 2
    return p.surface(x, y, size, size, 'pill_72.png', p.SURFACE2, 36) + p.icon(x + size // 4, y + size // 4, size // 2, 'tv.png', p.GREY)


def _search():
    track_w, seg = 480, 200
    x = (CARD_W - track_w) // 2
    body = _text(52, 52, '[B]Looking for TVs[/B]', 'wd_page', p.WHITE)
    body += _text(120, 90, 'Make sure the TV is on and on the same Wi-Fi as this PC.', 'wd_body', p.GREY, '<height>90</height>')
    body += p.image(x, 262, track_w, 8, p.MEDIA + 'white.png', '33FFFFFF')
    body += ('<control type="group"><left>%d</left><top>262</top><width>%d</width><height>8</height>'
             '<animation effect="slide" start="0,0" end="%d,0" time="1100" tween="sine" easing="inout" pulse="true" condition="true">Conditional</animation>%s</control>'
             % (x, seg, track_w - seg, p.image(0, 0, seg, 8, p.MEDIA + 'white.png', p.WHITE)))
    body += _link(SEARCH_CANCEL, 330, 'Cancel', SEARCH_CANCEL, SEARCH_CANCEL)
    return _card(430, state('search'), body)


def _choose(rows, cond):
    body = _text(48, 52, '[B]Choose a TV[/B]', 'wd_page', p.WHITE)
    body += _text(112, 40, 'Play this video on a TV near you.', 'wd_body', p.GREY)
    y = 180
    for i in range(rows):
        ident, k = CHOOSE_ROWS[i], i + 1
        here = '!String.IsEmpty(Window.Property(pt.n%d))' % k
        hot, cold = 'Control.HasFocus(%d)' % ident, '!Control.HasFocus(%d)' % ident
        up = CHOOSE_ROWS[i - 1] if i else CHOOSE_CANCEL
        down = CHOOSE_ROWS[i + 1] if i + 1 < rows else CHOOSE_CANCEL
        body += p.surface(PAD, y, INNER, ROW - 8, 'pill_72.png', p.SURFACE2, 36, '<visible>%s + %s</visible>' % (here, cold))
        body += p.surface(PAD, y, INNER, ROW - 8, 'pill_72.png', p.WHITE, 36, '<visible>%s + %s</visible>' % (here, hot))
        body += p.icon(PAD + 30, y + 24, 40, 'tv.png', p.GREY, '<visible>%s + %s</visible>' % (here, cold))
        body += p.icon(PAD + 30, y + 24, 40, 'tv.png', INK, '<visible>%s + %s</visible>' % (here, hot))
        for color, vis in ((p.WHITE, cold), (INK, hot)):
            body += p.label(PAD + 94, y, 420, ROW - 8, '[B]%s[/B]' % prop('pt.n%d' % k), 'wd_body', color, 'left', '<aligny>center</aligny><visible>%s + %s</visible>' % (here, vis))
        ready = 'String.IsEqual(Window.Property(pt.s%d),ready)' % k
        pin = 'String.IsEqual(Window.Property(pt.s%d),pin)' % k
        body += p.label(PAD + INNER - 30 - 200, y, 200, ROW - 8, 'Ready', 'wd_caption', p.GREEN, 'right', '<aligny>center</aligny><visible>%s + %s + %s</visible>' % (here, ready, cold))
        body += p.label(PAD + INNER - 30 - 200, y, 200, ROW - 8, 'Ready', 'wd_caption', INK, 'right', '<aligny>center</aligny><visible>%s + %s + %s</visible>' % (here, ready, hot))
        body += p.label(PAD + INNER - 30 - 200, y, 200, ROW - 8, 'Needs PIN', 'wd_caption', AMBER, 'right', '<aligny>center</aligny><visible>%s + %s + %s</visible>' % (here, pin, cold))
        body += p.label(PAD + INNER - 30 - 200, y, 200, ROW - 8, 'Needs PIN', 'wd_caption', INK, 'right', '<aligny>center</aligny><visible>%s + %s + %s</visible>' % (here, pin, hot))
        body += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus />'
                 '<onup>%d</onup><ondown>%d</ondown><visible>%s</visible></control>' % (ident, PAD, y, INNER, ROW - 8, up, down, here))
        y += ROW
    if rows == len(CHOOSE_ROWS):
        more = '<visible>String.IsEqual(Window.Property(pt.more),1)</visible>'
        for ident, color in ((CHOOSE_TRACK, '33FFFFFF'), (CHOOSE_THUMB, 'CCFFFFFF')):
            body += ('<control type="image" id="%d"><left>%d</left><top>180</top><width>%d</width><height>%d</height>%s<texture colordiffuse="%s">%swhite.png</texture></control>'
                     % (ident, TRACK_X, TRACK_W, rows * ROW - 8, more, color, p.MEDIA))
    body += _link(CHOOSE_CANCEL, y + 16, 'Cancel', CHOOSE_ROWS[rows - 1], CHOOSE_ROWS[0])
    return _card(y + 16 + 60 + 40, cond, body)


def _pin():
    body = _text(48, 52, '[B]Enter the PIN on your TV[/B]', 'wd_page', p.WHITE)
    body += _text(112, 80, 'Type the 4 digits shown on the TV screen.', 'wd_body', p.GREY, '<height>80</height>')
    box_w, gap = 112, 24
    x0 = (CARD_W - (4 * box_w + 3 * gap)) // 2
    for k in range(4):
        x = x0 + k * (box_w + gap)
        here = 'String.IsEqual(Window.Property(pt.pos),%d)' % k
        body += p.surface(x, 224, box_w, 136, 'round_s.png', p.SURFACE2, 26)
        body += p.surface(x, 224, box_w, 136, 'round_s.png', '334FA8FF', 26, '<visible>%s</visible>' % here)
        body += p.label(x, 224, box_w, 136, '[B]%s[/B]' % prop('pt.d%d' % (k + 1)), 'wd_title', p.WHITE, 'center', '<aligny>center</aligny>')
    body += _link(PIN_CANCEL, 404, 'Cancel', PIN_CANCEL, PIN_CANCEL)
    return _card(520, state('pin'), body)


BOLT, BOLT_LINE = 'pt_bolt.png', 'pt_bolt_line.png'      # the fast method's solid bolt and the slow method's outline one (white, tinted here)
WHY = 'String.IsEqual(Window.Property(pt.stage),1) + !String.IsEmpty(Window.Property(pt.bolt))'      # only while it prepares, and only for a converted video
WHY_H = 84                        # the card grows by the reason line under Stop


def _bolt_shape():
    """The bolt's corners in a 24-unit box (the outline icon of board v4)."""
    return [(13, 2), (3, 14), (12, 14), (11, 22), (21, 10), (12, 10)]


def _bolt_distance(points, x, y):
    """Signed distance from (x, y) to the bolt's edge: negative inside (even-odd rule; the bolt is not convex)."""
    import math
    near, inside = 1e9, False
    for a, b in zip(points, points[1:] + points[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / float(dx * dx + dy * dy)))
        near = min(near, math.hypot(x - a[0] - t * dx, y - a[1] - t * dy))
        if (a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) * dx / float(dy):
            inside = not inside
    return -near if inside else near


def bolt_png(size=96, outline=False, png=None):
    """The bolt as white PNG bytes on transparent: solid, or a 2-unit outline with round joins. portrait.png draws it."""
    png = png or p.png
    scale = size / 24.0
    points = _bolt_shape()

    def pixel(px, py):
        d = _bolt_distance(points, (px + .5) / scale, (py + .5) / scale)
        edge = (abs(d) - 1.0) if outline else d
        alpha = max(0.0, min(1.0, .5 - edge * scale))
        return (255, 255, 255, int(255 * alpha)) if alpha > 0 else (0, 0, 0, 0)
    return png(size, size, pixel)


def _connect():
    size = 150
    x = (CARD_W - size) // 2
    body = p.image(x, 60, size, size, p.MEDIA + 'qc_track.png', '33FFFFFF')
    body += ('<control type="group"><left>%d</left><top>60</top><width>%d</width><height>%d</height><visible>!String.IsEqual(Window.Property(pt.stage),3)</visible>'
             '<animation effect="rotate" start="0" end="-360" center="auto" time="1200" loop="true" condition="true">Conditional</animation>%s</control>'
             % (x, size, size, p.image(0, 0, size, size, p.MEDIA + 'qc_arc.png', p.WHITE)))
    body += p.image(x, 60, size, size, p.MEDIA + 'qc_track.png', p.WHITE, '<visible>String.IsEqual(Window.Property(pt.stage),3)</visible>')
    body += p.icon(x + 45, 105, 60, 'tv.png', p.WHITE)
    body += _text(250, 56, '[B]%s[/B]' % prop('pt.title'), 'wd_page', p.WHITE)
    body += _text(314, 40, prop('pt.text'), 'wd_body', p.GREY)
    gap, dot = 36, 14
    d0 = (CARD_W - (3 * dot + 2 * gap)) // 2
    for k in range(1, 4):
        reached = ' | '.join('String.IsEqual(Window.Property(pt.stage),%d)' % s for s in range(k, 4))
        body += p.image(d0 + (k - 1) * (dot + gap), 392, dot, dot, p.MEDIA + 'dot.png', '33FFFFFF', border=7)
        body += p.image(d0 + (k - 1) * (dot + gap), 392, dot, dot, p.MEDIA + 'dot.png', p.WHITE, '<visible>%s</visible>' % reached, border=7)
    body += _pill(STOP, 452, p.SURFACE2, 'Stop', STOP, STOP)
    # Approved board v4 (owner 2026-12-19): a bolt in the top-right corner of this card only while it prepares (green and solid: pieces feed the TV as they are made; outline: the whole
    # file first) and one light grey line under Stop with what it means and, for the slow one, its real reason. The Playing page is unchanged.
    fast = 'String.IsEqual(Window.Property(pt.bolt),fast)'
    body += p.image(CARD_W - 40 - 48, 36, 48, 48, p.MEDIA + BOLT, p.GREEN, '<visible>%s + %s</visible>' % (WHY, fast))
    body += p.image(CARD_W - 40 - 48, 36, 48, 48, p.MEDIA + BOLT_LINE, p.GREY, '<visible>%s + !%s</visible>' % (WHY, fast))
    body += p.label(PAD, 540, INNER, 76, prop('pt.why'), 'wd_caption', p.GREY, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline><visible>%s</visible>' % WHY)
    # The card is as tall as the grown face; without the line it shows the 592 face and moves down by half the difference, so it is centred as before.
    tall = 592 + WHY_H
    faces = (p.surface(0, 0, CARD_W, 592, 'group.png', p.SURFACE, 72, '<visible>!%s</visible>' % WHY.replace(' + ', ' + ').join(('[', ']')))
             + p.surface(0, 0, CARD_W, tall, 'group.png', p.SURFACE, 72, '<visible>%s</visible>' % WHY))
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>'
            '<animation effect="slide" end="0,%d" time="0" condition="!%s">Conditional</animation>%s%s</control>'
            % (state('connect'), CARD_W, tall, WHY_H // 2, WHY.join(('[', ']')), faces, body))


def _error():
    body = _round(52)
    body += _text(176, 52, '[B]%s[/B]' % prop('pt.title'), 'wd_page', p.WHITE)
    body += _text(244, 120, prop('pt.text'), 'wd_body', p.GREY, '<height>120</height>')
    body += _pill(PRIMARY, 392, p.WHITE, prop('pt.primary'), SECONDARY, SECONDARY, True)
    body += _link(SECONDARY, 480, prop('pt.secondary'), PRIMARY, PRIMARY, '<visible>!String.IsEmpty(Window.Property(pt.secondary))</visible>')
    return _card(600, state('error'), body)


def card_window():
    dim = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '99000000')
    cards = _search() + _choose(2, state('choose') + ' + String.IsEmpty(Window.Property(pt.n3))') + _choose(4, state('choose') + ' + !String.IsEmpty(Window.Property(pt.n3)) + String.IsEmpty(Window.Property(pt.n5))') + _choose(5, state('choose') + ' + !String.IsEmpty(Window.Property(pt.n5))')
    cards += _pin() + _connect() + _error()
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop Play on TV card -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<onload>SetFocus(9701)</onload>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n') % (p.MARKER, SEARCH_CANCEL, dim, cards)


BUSY = 'Window.Property(pt.busy)'
IDLE = 'String.IsEmpty(%s)' % BUSY
KNOWN = 'String.IsEqual(Window.Property(pt.bar),1)'
DRAG = 'String.IsEqual(Window.Property(pt.drag),1)'
PAUSED = 'String.IsEqual(Window.Property(pt.paused),1)'
RX, RW = 820, 940                 # the right column (board A: 410 and 470 at half size)
CX = RX + RW // 2
BAR_Y, TRACK_H = 470, 6          # the bar is a display: a slim track and the played part, nothing to grab (round 3, owner 2026-12-14: the TV remote does the seeking)
PILL_H, PILL_GAP, MINI_W = 96, 28, 140
SPORT_DX, SPORT_DY = 960 - CX, 102     # a game's controls: centred on the page (the column's centre moves to 960) and down under the game head
NO_SUBS, NOT_LISTED, NOT_SAID, HAS_BUILT_IN = ['String.IsEmpty(Window.Property(pt.%s))' % x for x in ('subs', 'sublist', 'subhead', 'subnone')]
HAS_SUBS = '!' + NO_SUBS      # a film or an episode: the button is there and what stands under Pause makes room; else the page is as it was
SUBS_ON = 'String.IsEqual(Window.Property(pt.subs),on)'
SUBS_BUSY = 'String.IsEqual(Window.Property(pt.subs),busy)'
SUBS_SAY = '!' + NOT_SAID  # the block of the TV remote says something about the subtitles
LISTED = '!' + NOT_LISTED
SUBS_Y, SUBS_W, SUBS_H = 652, 420, 72
CC, SUB_RING, SUB_PILL, SUB_PANEL, SUB_ROW = 'pt_cc.png', 'pt_sub_ring.png', 'pt_sub_pill.png', 'pt_sub_panel.png', 'pt_sub_row.png'
BUTTONS = {'hide': 220, 'watch': 440, 'stop': 220, 'watch_busy': 600, 'stop_busy': 420}


def _cc_distance(x, y):
    """Distance from (x, y) to the strokes of the CC icon in its 24-unit box: a rounded frame and two open rings (the paths of board airplay-02)."""
    import math
    dx, dy = abs(x - 12) - (10 - 3), abs(y - 12) - (7.5 - 3)
    near = abs(math.hypot(max(dx, 0), max(dy, 0)) + min(max(dx, dy), 0) - 3)
    for end in (10.3, 17.3):      # an arc of radius 2.4 from (end, 10.2) round the left side to (end, 13.8)
        cx = end - math.sqrt(2.4 ** 2 - 1.8 ** 2)
        open_side = x > cx and abs(math.atan2(y - 12, x - cx)) < math.atan2(1.8, end - cx)
        near = min(near, min(math.hypot(x - end, y - 10.2), math.hypot(x - end, y - 13.8)) if open_side else abs(math.hypot(x - cx, y - 12) - 2.4))
    return near


def cc_png(size=84, png=None):
    scale = size / 24.0

    def pixel(px, py):
        alpha = max(0.0, min(1.0, .5 - (_cc_distance((px + .5) / scale, (py + .5) / scale) - .95) * scale))
        return (255, 255, 255, int(255 * alpha)) if alpha > 0 else (0, 0, 0, 0)
    return (png or p.png)(size, size, pixel)


def _slide(dy):
    """What stands lower or higher once the Subtitles button is there."""
    return '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (dy, HAS_SUBS)


def _shown(*conditions):
    return '<visible>%s</visible>' % ' + '.join(conditions)


def _subtitles():
    """The Subtitles button under Pause: off, on (green, with the language), or a ring and its words while the film starts again."""
    x, y, focus = CX - SUBS_W // 2, SUBS_Y, 'Control.HasFocus(%d)' % SUBS
    out = p.surface(x - 10, y - 10, SUBS_W + 20, SUBS_H + 20, SUB_RING, p.WHITE, 46, _shown(focus))
    out += p.surface(x, y, SUBS_W, SUBS_H, SUB_PILL, '2EFFFFFF', 36, _shown('!' + SUBS_ON)) + p.surface(x, y, SUBS_W, SUBS_H, SUB_PILL, '3330D158', 36, _shown(SUBS_ON))
    ring = (p.image(0, 18, 36, 36, p.MEDIA + 'qc_track.png', '40FFFFFF') +
            '<control type="image"><left>0</left><top>18</top><width>36</width><height>36</height><texture colordiffuse="FFFFFFFF">%sqc_arc.png</texture>'
            '<animation effect="rotate" end="-360" center="auto" time="900" tween="linear" loop="true" reversible="false" condition="true">Conditional</animation></control>' % p.MEDIA)
    cell = lambda w, body, when: '<control type="group">%s<width>%d</width><height>%d</height>%s</control>' % (_shown(when), w, SUBS_H, body)
    word = lambda ink, when: ('<control type="label">%s<width>auto</width><height>%d</height><font>wd_body</font><textcolor>%s</textcolor><aligny>center</aligny><label>[B]%s[/B]</label></control>'
                              % (_shown(when), SUBS_H, ink, prop('pt.subword')))
    out += ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>horizontal</orientation><align>center</align><itemgap>14</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords>%s</control>'
            % (x, y, SUBS_W, SUBS_H, cell(36, ring, SUBS_BUSY) + cell(42, p.image(0, 15, 42, 42, p.MEDIA + CC, p.WHITE), '!%s + !%s' % (SUBS_ON, SUBS_BUSY)) +
               cell(42, p.image(0, 15, 42, 42, p.MEDIA + CC, p.GREEN), SUBS_ON) + word(p.WHITE, '!' + SUBS_ON) + word(p.GREEN, SUBS_ON)))
    out += ('<control type="button" id="%d"><enable>%s</enable><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control>' % (SUBS, NOT_LISTED, x, y, SUBS_W, SUBS_H, PAUSE, WATCH, SUBS, SUBS))
    return '<control type="group">%s%s</control>' % (_shown(HAS_SUBS), out)


def _subtitle_row(focused):
    out = p.surface(0, 0, 580, 100, SUB_ROW, p.WHITE if focused else p.SURFACE2, 24)
    out += p.label(34, 0, 440, 100, '[B]$INFO[ListItem.Label][/B]', 'wd_action', INK if focused else p.WHITE, 'left', '<scroll>false</scroll>')
    return out + p.icon(580 - 34 - 44, 28, 44, 'check.png', p.GREEN, _shown('String.IsEqual(ListItem.Property(on),1)'))


def _subtitle_list():
    """The list over the page (board B; board E when the film has none built in: one line more). Up to five rows show, the others come with the arrow keys or the wheel."""
    x, top, w, step = CX - 320, 230, 640, 118
    none = '!' + HAS_BUILT_IN
    out = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', 'B8000000')
    for extra, when in ((0, HAS_BUILT_IN), (48, none)):
        for n in range(1, SUB_ROWS + 1):
            high = 182 + n * step + extra
            out += '<control type="group">%s%s%s</control>' % (
                _shown('String.IsEqual(Window.Property(pt.sublist),%d)' % n, when), p.surface(x, top, w, high, SUB_PANEL, p.SURFACE, 34),
                p.label(x, top + high - 26 - 34, w, 34, 'Esc closes this list', 'wd_caption', 'FF8E8E93', 'center'))
    out += p.label(x + 30, top + 34, w - 60, 60, '[B]Subtitles[/B]', 'wd_title', p.WHITE, 'left')
    out += p.label(x + 30, top + 96, w - 60, 40, 'This film has none built in.', 'wd_caption', 'FF8E8E93', 'left', _shown(none))
    out += ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>580</width><height>%d</height><orientation>vertical</orientation>'
            '<animation effect="slide" start="0,0" end="0,48" time="0" condition="%s">Conditional</animation><scrolltime tween="cubic" easing="out">200</scrolltime>'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><pagecontrol>%d</pagecontrol>'
            '<itemlayout height="%d" width="580">%s</itemlayout><focusedlayout height="%d" width="580">%s</focusedlayout></control>'
            % (SUB_LIST, x + 30, top + 116, SUB_ROWS * step, none, SUB_LIST, SUB_LIST, SUB_LIST, SUB_LIST, SUB_BAR, step, _subtitle_row(False), step, _subtitle_row(True)))
    # more languages than rows: the slim bar the app's other pop-up lists have (picklist.py). Kodi hides it when every row fits.
    out += ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height>'
            '<texturesliderbackground border="5" colordiffuse="FF3A3A3C">%spop_bar.png</texturesliderbackground><texturesliderbar border="5" colordiffuse="FF8E8E93">%spop_bar.png</texturesliderbar>'
            '<texturesliderbarfocus border="5" colordiffuse="FF0A84FF">%spop_bar.png</texturesliderbarfocus><orientation>vertical</orientation><showonepage>false</showonepage>'
            '<onleft>%d</onleft></control>' % (SUB_BAR, x + w - 24, top + 116, SUB_ROWS * step - 18, p.MEDIA, p.MEDIA, p.MEDIA, SUB_LIST))
    return '<control type="group">%s%s</control>' % (_shown(LISTED), out)


def _pause(cy, nav):
    """One clean round button (round 3, a size smaller): a drawn 108 disc (a real circle texture), the 44 ink glyph, a thin ring while focused; hit area 120."""
    disc, hit = 108, 120
    x = CX - hit // 2
    out = p.surface(CX - hit // 2, cy - hit // 2, hit, hit, 'pill_150.png', '59FFFFFF', 0, '<visible>Control.HasFocus(%d)</visible>' % PAUSE)
    out += p.surface(CX - hit // 2 + 6, cy - hit // 2 + 6, hit - 12, hit - 12, 'pill_150.png', '99000000', 0, '<visible>Control.HasFocus(%d)</visible>' % PAUSE)
    out += p.surface(CX - disc // 2, cy - disc // 2, disc, disc, 'pill_128.png', p.WHITE)
    out += p.icon(CX - 22, cy - 22, 44, 'pause.png', INK, '<visible>!%s</visible>' % PAUSED)
    out += p.icon(CX - 19, cy - 22, 44, 'play.png', INK, '<visible>%s</visible>' % PAUSED)
    return out + ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus /><enable>%s</enable>%s</control>'
                  % (PAUSE, x, cy - hit // 2, hit, hit, NOT_LISTED, nav))


def _pill_face(x, y, w, fill, text, ink, mini='', extra=''):
    """A capsule with its text (and a sliding mini bar after it while busy, boards D and E). Not a button: the busy faces take no input."""
    out = p.surface(x, y, w, PILL_H, 'pill_96.png', fill, 48)
    if not mini:
        return '<control type="group">%s%s%s</control>' % (extra, out, p.label(x, y, w, PILL_H, '[B]%s[/B]' % text, 'wd_action', ink, 'center', '<aligny>center</aligny>'))
    text_w = w - 2 * 52 - MINI_W - 24
    out += p.label(x + 52, y, text_w, PILL_H, '[B]%s[/B]' % text, 'wd_action', ink, 'left', '<aligny>center</aligny>')
    bx, seg = x + 52 + text_w + 24, 48
    out += p.image(bx, y + PILL_H // 2 - 4, MINI_W, 8, p.MEDIA + 'dot.png', mini[0], border='4')
    out += ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>8</height>'
            '<animation effect="slide" start="0,0" end="%d,0" time="900" tween="sine" easing="inout" pulse="true" condition="true">Conditional</animation>%s</control>'
            % (bx, y + PILL_H // 2 - 4, seg, MINI_W - seg, p.image(0, 0, seg, 8, p.MEDIA + 'dot.png', mini[1], border='4')))
    return '<control type="group">%s%s</control>' % (extra, out)


def _buttons(y):
    """Hide, Watch on this PC and Stop in one row (board airplay-01 screen 1); while one of the last two works, those two as a pair. pt.busy=watch or stop swaps in the busy face at once (the script sets it before any network call); the other one dims."""
    def row(left_w, right_w):
        x0 = CX - (left_w + PILL_GAP + right_w) // 2
        return x0, x0 + left_w + PILL_GAP
    hx = CX - (BUTTONS['hide'] + BUTTONS['watch'] + BUTTONS['stop'] + 2 * PILL_GAP) // 2
    wx = hx + BUTTONS['hide'] + PILL_GAP
    sx = wx + BUTTONS['watch'] + PILL_GAP
    out, up = '', '<onup condition="%s">%d</onup><onup condition="%s">%d</onup>' % (NO_SUBS, PAUSE, HAS_SUBS, SUBS)
    for ident, x, w, fill, hot, text, ink_hot, nav in (
            (HIDE, hx, BUTTONS['hide'], '2EFFFFFF', p.WHITE, 'Hide', INK, '<onright>%d</onright><onleft>%d</onleft>%s<ondown>%d</ondown>' % (WATCH, HIDE, up, HIDE)),
            (WATCH, wx, BUTTONS['watch'], '2EFFFFFF', p.WHITE, 'Watch on this PC', INK, '<onright>%d</onright><onleft>%d</onleft>%s<ondown>%d</ondown>' % (END, HIDE, up, WATCH)),
            (END, sx, BUTTONS['stop'], '38FF453A', RED, 'Stop', p.WHITE, '<onleft>%d</onleft><onright>%d</onright>%s<ondown>%d</ondown>' % (WATCH, END, up, END))):
        out += ('<control type="button" id="%d"><visible>%s</visible><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>wd_action</font>'
                '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><disabledcolor>%s</disabledcolor><enable>%s</enable><align>center</align><aligny>center</aligny>'
                '<texturefocus border="48" colordiffuse="%s">%spill_96.png</texturefocus><texturenofocus border="48" colordiffuse="%s">%spill_96.png</texturenofocus>%s</control>'
                % (ident, IDLE, x, y, w, PILL_H, text, 'FFFF6961' if ident == END else p.WHITE, ink_hot, 'FFFF6961' if ident == END else p.WHITE, NOT_LISTED, hot, p.MEDIA, fill, p.MEDIA, nav))
    dim = '<animation effect="fade" start="100" end="35" time="0" condition="true">Conditional</animation>'
    wx, sx = row(BUTTONS['watch_busy'], BUTTONS['stop'])
    face = _pill_face(wx, y, BUTTONS['watch_busy'], '2EFFFFFF', 'Moving to this PC', p.WHITE, ('40FFFFFF', p.WHITE))
    face += _pill_face(sx, y, BUTTONS['stop'], '38FF453A', 'Stop', 'FFFF6961', '', dim)
    out += '<control type="group"><visible>String.IsEqual(%s,watch)</visible>%s</control>' % (BUSY, face)
    wx, sx = row(BUTTONS['watch'], BUTTONS['stop_busy'])
    face = _pill_face(wx, y, BUTTONS['watch'], '2EFFFFFF', 'Watch on this PC', p.WHITE, '', dim)
    face += _pill_face(sx, y, BUTTONS['stop_busy'], '38FF453A', 'Stopping', 'FFFF6961', ('4DFF6961', 'FFFF6961'))
    out += '<control type="group"><visible>String.IsEqual(%s,stop)</visible>%s</control>' % (BUSY, face)
    return out


def _scrubber():
    """The bar, display only (round 3): a slim track and the played part (image 9804, its width set from the script). Nothing to click, drag or focus, no bubble.
    With no length yet (pt.bar 0) a slim segment slides along the track; on a live link the page says Live instead (pt.live)."""
    live = 'String.IsEqual(Window.Property(pt.live),1)'
    out = p.image(RX, BAR_Y, RW, TRACK_H, p.MEDIA + 'pill_6.png', '38FFFFFF', border='3')
    out += ('<control type="image" id="%d"><visible>%s</visible><left>%d</left><top>%d</top><width>0</width><height>%d</height><texture border="3" colordiffuse="%s">%spill_6.png</texture></control>'
            % (FILL, KNOWN, RX, BAR_Y, TRACK_H, p.WHITE, p.MEDIA))
    out += p.image(RX, BAR_Y, RW, TRACK_H, p.MEDIA + 'pill_6.png', 'D9FF453A', '<visible>%s</visible>' % live, border='3')      # a live link: the whole line red
    seg = 170
    out += ('<control type="group"><visible>!%s + !%s</visible><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
            '<animation effect="slide" start="0,0" end="%d,0" time="1400" tween="sine" easing="inout" pulse="true" condition="true">Conditional</animation>%s</control>'
            % (KNOWN, live, RX, BAR_Y, seg, TRACK_H, RW - seg, p.image(0, 0, seg, TRACK_H, p.MEDIA + 'pill_6.png', 'B3FFFFFF', border='3')))
    ly = BAR_Y + TRACK_H + 12
    out += p.label(RX, ly, 400, 40, prop('pt.at'), 'wd_body', p.GREY, 'left', '<aligny>center</aligny>')
    out += p.label(RX + RW - 520, ly, 520, 40, prop('pt.left'), 'wd_body', p.GREY, 'right', '<aligny>center</aligny><visible>%s</visible>' % KNOWN)
    out += p.label(RX + RW - 520, ly, 520, 40, 'Getting the length…', 'wd_body', p.GREY, 'right', '<aligny>center</aligny><visible>!%s + !%s</visible>' % (KNOWN, live))
    out += p.label(RX, ly, 400, 40, '[B]Live[/B]', 'wd_body', RED, 'left', '<aligny>center</aligny><visible>%s + !%s</visible>' % (live, SPORT))      # a game's red line needs no word under it
    return out


def _remote_line(y):
    """"Control playback with the TV remote" with a small remote icon in a soft tile, and under it the quiet line (round 3). Centred in the column."""
    tile, glyph = 68, 34
    says = p.surface(RX + 150, y, tile, tile, 'pill_56.png', '24FFFFFF', 18) + p.image(RX + 150 + 13, y + 13, 42, 42, p.MEDIA + CC, p.WHITE)      # the same block about the subtitles
    says += p.label(RX + 150 + tile + 18, y - 4, RW - 150 - tile - 18, tile + 8, '[B]%s[/B]' % prop('pt.subhead'), 'wd_body', p.WHITE, 'left', '<wrapmultiline>true</wrapmultiline>')
    says += p.label(RX, y + tile + 8, RW, 34, prop('pt.subline'), 'wd_caption', p.GREY, 'center')
    out = p.surface(RX + 150, y, tile, tile, 'pill_56.png', '24FFFFFF', 18)
    out += p.image(RX + 150 + (tile - glyph) // 2, y + (tile - glyph) // 2, glyph, glyph, p.MEDIA + 'remote.png', p.WHITE, '', '>keep')
    out += p.label(RX + 150 + tile + 18, y, RW - 150 - tile - 18, tile, '[B]Control playback with the TV remote[/B]', 'wd_body', p.WHITE, 'left', '<aligny>center</aligny>')
    out += p.label(RX, y + tile + 8, RW, 34, 'Seek and skip work from the remote', 'wd_caption', p.GREY, 'center', '<aligny>center</aligny>')
    return '<control type="group">%s%s</control><control type="group">%s%s</control>' % (_shown(NOT_SAID), out, _shown(SUBS_SAY), says)


def _sport_head():
    """The game, side by side (docs/design/windows-sports-now-mockups.html round 2): each team's logo with its name under it, its big score beside it, and in the middle a red LIVE with the
    quarter and clock and the league. The scores and the clock are left blank when the live feed has nothing; LIVE stays."""
    out = ''
    chip = ('<control type="group"><visible>%s</visible><width>150</width><height>48</height>%s%s</control>'
            % (PAUSED, p.surface(18, 4, 132, 40, 'pill_56.png', '29FFFFFF', 20), p.label(18, 4, 132, 40, '[B]Paused[/B]', 'wd_caption', p.WHITE, 'center', '<aligny>center</aligny>')))
    out += ('<control type="grouplist"><left>0</left><top>50</top><width>1920</width><height>48</height><orientation>horizontal</orientation><align>center</align><itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords>'
            '<control type="image"><width>36</width><height>36</height><top>6</top><aspectratio>keep</aspectratio><texture colordiffuse="%s">%stv.png</texture></control>'
            '<control type="label"><width>auto</width><height>48</height><font>wd_body</font><textcolor>%s</textcolor><aligny>center</aligny><label>[B]Playing on %s[/B]</label></control>%s</control>'
            % (QUIET, p.ICONS, QUIET, prop('pt.tv'), chip))
    for cx, logo, code, name, score in ((280, 'pt.s.alogo', 'pt.s.acode', 'pt.s.away', 'pt.s.ascore'), (1640, 'pt.s.hlogo', 'pt.s.hcode', 'pt.s.home', 'pt.s.hscore')):
        have = '!String.IsEmpty(Window.Property(%s))' % logo
        out += p.image(cx - 110, 150, 220, 220, '$INFO[Window.Property(%s)]' % logo, p.WHITE, '<visible>%s</visible>' % have, '>keep')
        out += p.label(cx - 110, 150, 220, 220, '[B]%s[/B]' % prop(code), 'wd_page', p.WHITE, 'center', '<aligny>center</aligny><visible>String.IsEmpty(Window.Property(%s))</visible>' % logo)
        out += p.label(cx - 220, 384, 440, 50, '[B]%s[/B]' % prop(name), 'wd_heading', p.WHITE, 'center', '<aligny>center</aligny>')
        sx = 620 if cx < 960 else 1300
        out += p.label(sx - 160, 160, 320, 200, '[B]%s[/B]' % prop(score), 'wd_score', p.WHITE, 'center', '<aligny>center</aligny>')
    out += p.image(795, 196, 18, 18, p.MEDIA + 'dot.png', RED, '', '', '', '9')
    out += p.label(822, 184, 300, 42, '[B]LIVE[/B]', 'wd_body', RED, 'left', '<aligny>center</aligny>')
    out += p.label(760, 236, 400, 72, '[B]%s[/B]' % prop('pt.s.clock'), 'wd_clock', p.WHITE, 'center', '<aligny>center</aligny>')
    out += p.label(760, 312, 400, 40, prop('pt.s.league'), 'wd_body', QUIET, 'center', '<aligny>center</aligny>')
    return '<control type="group"><visible>%s</visible>%s</control>' % (SPORT, out)


def now_window():
    """The Playing on TV page, round 3 (docs/design/windows-airplay-now-v3-mockups.html: display-only bar, round pause button kept, the TV remote seeks and skips), on plain black
    (owner, 2026-12-15) with grey and white accents. A game (pt.sport 1) swaps the poster column for the game head (windows-sports-now-mockups.html) and centres the controls under it."""
    px, py, pw, ph = 170, 150, 540, 780
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', BLACK)
    movie = p.image(px, py, pw, ph, '$INFO[Window.Property(pt.poster)]', p.WHITE, aspect='>scale')
    # "Playing on <TV>" and the Paused chip right after the name (board C): a horizontal grouplist, so the chip follows any name length
    chip = ('<control type="group"><visible>%s</visible><width>150</width><height>48</height>%s%s</control>'
            % (PAUSED, p.surface(18, 4, 132, 40, 'pill_56.png', '29FFFFFF', 20), p.label(18, 4, 132, 40, '[B]Paused[/B]', 'wd_caption', p.WHITE, 'center', '<aligny>center</aligny>')))
    movie += p.icon(RX, 182, 36, 'tv.png', QUIET)
    movie += ('<control type="grouplist"><left>%d</left><top>176</top><width>%d</width><height>48</height><orientation>horizontal</orientation><itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>'
              '<control type="label"><width>auto</width><height>48</height><font>wd_body</font><textcolor>%s</textcolor><aligny>center</aligny><label>[B]Playing on %s[/B]</label></control>%s</control>'
              % (RX + 52, RW - 52, QUIET, prop('pt.tv'), chip))
    movie += p.label(RX, 236, RW, 160, '[B]%s[/B]' % prop('pt.name'), 'wd_title', p.WHITE, 'left', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')
    movie += p.label(RX, 400, RW, 44, prop('pt.facts'), 'wd_body', p.GREY, 'left', '<aligny>center</aligny>')
    body += '<control type="group"><visible>!%s</visible>%s</control>' % (SPORT, movie)
    body += _sport_head()
    cy = 596
    controls = _scrubber()
    down = '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown>' % (NO_SUBS, WATCH, HAS_SUBS, SUBS)
    controls += ('<control type="group">%s<animation effect="fade" start="100" end="35" time="150" condition="%s">Conditional</animation>%s</control>'
                 % (_slide(-16), SUBS_BUSY, _pause(cy, '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup>%s' % (PAUSE, PAUSE, PAUSE, down))))
    controls += _subtitles()
    controls += '<control type="group">%s%s</control>' % (_slide(68), _remote_line(cy + 76))
    # a game: the controls slide to the middle of the page and down under the game head (the same controls and ids, moved by a conditional slide)
    move = '<animation effect="slide" start="0,0" end="%d,%d" time="0" condition="%s">Conditional</animation>' % (SPORT_DX, SPORT_DY, SPORT)
    body += ('<control type="group">%s<animation effect="fade" start="100" end="35" time="150" tween="cubic" easing="out" condition="!%s">Conditional</animation>%s</control>'
             % (move, IDLE, controls))
    body += '<control type="group">%s%s%s</control>' % (move, _slide(42), _buttons(820))
    body += p.label(RX, 918, RW, 76, prop('pt.status'), 'wd_body', p.GREY, 'center', _slide(36) + '<aligny>center</aligny><wrapmultiline>true</wrapmultiline><visible>!%s</visible>' % SPORT)      # also while nothing is pressed: the warnings (the TV could not play it, does not answer) stand here
    body += p.label(260, 1030, 1400, 40, prop('pt.status'), 'wd_body', p.GREY, 'center', '<aligny>center</aligny><visible>%s</visible>' % SPORT)
    hint = '%s · Esc hide'
    body += p.label(RX, 1010, RW, 40, hint % 'Space pause', 'wd_caption', p.GREY, 'center', _slide(12) + '<aligny>center</aligny><visible>%s + !%s + !%s</visible>' % (IDLE, PAUSED, SPORT))
    body += p.label(RX, 1010, RW, 40, hint % 'Space play', 'wd_caption', p.GREY, 'center', _slide(12) + '<aligny>center</aligny><visible>%s + %s + !%s</visible>' % (IDLE, PAUSED, SPORT))
    body += _subtitle_list()
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop Play on TV now-playing page (round 3, black) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation><animation effect="fade" start="100" end="0" time="140">WindowClose</animation>'
            '<controls>%s</controls></window>\n') % (p.MARKER, PAUSE, body)


def install(skin):
    done = []
    for name, text in ((CARD_FILE, card_window()), (NOW_FILE, now_window())):
        target = Path(skin) / '1080i' / name
        if target.is_file() and target.read_text(encoding='utf-8') == text:
            continue
        target.write_text(text, encoding='utf-8')
        done.append(name)
    for name, data in ((BOLT, bolt_png()), (BOLT_LINE, bolt_png(outline=True)), (CC, cc_png()), (SUB_RING, p.outline(92, 92, 46, 5)), (SUB_PILL, p.rounded(72, 72, 36)), (SUB_PANEL, p.rounded(100, 100, 34)),
                       (SUB_ROW, p.rounded(60, 60, 24))):
        target = Path(skin) / 'extras' / 'portrait' / name
        if target.is_file() and target.read_bytes() == data:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        done.append(name)
    return done
