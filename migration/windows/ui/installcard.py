"""Windows-only install help card (IOSInstallCard.xml), board addon-windows-07-install-help. install_card.py (Windows bootstrap) opens it, fills the window
properties and places the blocks: the card is only as high as what it shows, so every block is a group with its own id that install_card.layout() moves.
Sizes are the board's times two (its page is 960 x 540)."""
import math
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'service.kodi.windows.bootstrap'))
import portrait as p
import capsule
import install_card as ids

NAME = 'IOSInstallCard.xml'
CARD_W, PAD, X, IN = ids.CARD_W, ids.PAD, ids.X, ids.IN
ROWS = 4
PROP = lambda key: 'Window().Property(ic.%s)' % key
SET = lambda key: '!String.IsEmpty(%s)' % PROP(key)
EMPTY = lambda key: 'String.IsEmpty(%s)' % PROP(key)
IS = lambda key, words: 'String.IsEqual(%s,%s)' % (PROP(key), words)
TEXT = lambda key: '$INFO[%s]' % PROP(key)
SHOW = lambda condition: '<visible>%s</visible>' % condition

WHITE, BODY, SOFT, LIGHT = 'FFFFFFFF', 'FFA1A1A6', 'FF8E8E93', 'FFC7C7CC'
BLUE, AMBER, GREEN = 'FF0A84FF', 'FFFF9F0A', 'FF30D158'
GREY_FILL, DIM_FILL, BOX_FILL = 'FF2C2C2E', 'FF232325', 'FF3A3A3C'

# The board's glyphs, on its 24 x 24 grid: polylines, plus ('o', cx, cy, r, from, to) arcs in degrees.
def _box(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]


CUBE = [[(3, 7.5), (12, 3), (21, 7.5), (21, 16.5), (12, 21), (3, 16.5), (3, 7.5)], [(3, 7.5), (12, 12), (21, 7.5)], [(12, 12), (12, 21)]]
GLYPHS = {
    'box': CUBE,
    'plug': [[(9, 3), (9, 8)], [(15, 3), (15, 8)], [(6, 8), (18, 8), (18, 11)], [(6, 8), (6, 11)], ('o', 12, 11, 6, 0, 180), [(12, 17), (12, 21)]],
    'check': [[(5, 12.5), (9.5, 17), (19, 7.5)]],
    'wifi': [('o', 12, 19.5, 14, 227, 313), ('o', 12, 19.5, 9.5, 227, 313), ('o', 12, 19.5, 4.8, 227, 313), [(12, 19.5), (12, 19.6)], [(4, 4), (20, 20)]],
    'drive': [_box(3, 13, 18, 7), [(6, 16.5), (6.1, 16.5)], [(9, 16.5), (9.1, 16.5)], [(5, 13), (7, 6), (17, 6), (19, 13)]],
    'boxoff': [[(12, 3), (3, 8), (3, 16), (12, 21), (21, 16), (21, 8), (12, 3)], [(3, 8), (12, 13), (21, 8)], [(12, 13), (12, 21)], [(4, 4), (20, 20)]],
    'screen': [_box(3, 4, 18, 12), [(9, 20), (15, 20)], [(12, 16), (12, 20)]],
    'filex': [[(6, 3), (14, 3), (18, 7), (18, 21), (6, 21), (6, 3)], [(14, 3), (14, 7), (18, 7)], [(10, 12), (14, 16)], [(14, 12), (10, 16)]],
    'lock': [_box(5, 11, 14, 9), [(8, 11), (8, 8)], ('o', 12, 8, 4, 180, 360), [(16, 8), (16, 11)]],
    'stop': [_box(6, 6, 12, 12)],
    'warn': [[(12, 4), (3, 20), (21, 20), (12, 4)], [(12, 10), (12, 15)], [(12, 17.6), (12, 17.7)]],
    'circle': [('o', 12, 12, 7, 0, 360)],
    # the VPN reminder's shield, with a cross (none seen) and with a tick (board addon-windows-08)
    'shieldx': [[(12, 3), (5, 6), (5, 12), (5.6, 14.7), (7.2, 17.4), (9.4, 19.6), (12, 21), (14.6, 19.6), (16.8, 17.4), (18.4, 14.7), (19, 12), (19, 6), (12, 3)],
                [(9.5, 9.5), (14.5, 14.5)], [(14.5, 9.5), (9.5, 14.5)]],
    'shieldok': [[(12, 3), (5, 6), (5, 12), (5.6, 14.7), (7.2, 17.4), (9.4, 19.6), (12, 21), (14.6, 19.6), (16.8, 17.4), (18.4, 14.7), (19, 12), (19, 6), (12, 3)],
                 [(9, 12), (11.2, 14.2), (15.5, 10)]],
    'dot': [[(12, 12), (12, 12.01)]],
}
STROKE = {'dot': 9.0, 'check': 2.4, 'circle': 2.2}


def glyph(name, size):
    """The glyph drawn white on clear, size x size."""
    lines = []
    for part in GLYPHS[name]:
        if part[0] == 'o':
            _, cx, cy, r, a, b = part
            points = [(cx + r * math.cos(math.radians(a + (b - a) * i / 24.0)), cy + r * math.sin(math.radians(a + (b - a) * i / 24.0))) for i in range(25)]
        else:
            points = part
        lines += list(zip(points, points[1:]))
    half = STROKE.get(name, 1.9) / 2.0
    scale = size / 24.0

    def pixel(x, y):
        px, py = (x + 0.5) / scale, (y + 0.5) / scale
        best = 99.0
        for (ax, ay), (bx, by) in lines:
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy or 1.0)))
            best = min(best, math.hypot(px - ax - t * dx, py - ay - t * dy))
        return (255, 255, 255, int(255 * max(0.0, min(1.0, (half - best) * scale + 0.5))))

    return p._draw_png(size, size, pixel)


def letter_tile():
    """The stand-in for an add-on without a picture: the board's blue tile."""
    def pixel(x, y):
        k = (x + y) / 238.0
        return tuple(int(a + (b - a) * k) for a, b in zip((10, 132, 255), (11, 58, 115))) + (int(255 * p.coverage(x, y, 120, 120, 32)),)
    return p._draw_png(120, 120, pixel)


def _glyph(x, y, size, name, color, extra=''):
    return p.image(x, y, size, size, p.MEDIA + 'ic_%s_%d.png' % (name, size), color, extra)


def _group(ident, x, inner, extra=''):
    return '<control type="group" id="%d"><left>%d</left><top>0</top>%s%s</control>' % (ident, x, extra, inner)


def _text(x, y, w, h, words, font, color, extra=''):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>center</align>'
            '<label>%s</label>%s</control>' % (x, y, w, h, font, color, words, extra))


def _tile():
    x = (IN - 120) // 2
    addon = SHOW(IS('tile', 'addon'))
    out = p.image(x, 0, 120, 120, p.MEDIA + 'ic_letter.png', WHITE, addon)
    out += p.label(x, 0, 120, 120, '[B]%s[/B]' % TEXT('letter'), 'wd_title', WHITE, 'center', '<visible>%s + %s</visible>' % (IS('tile', 'addon'), EMPTY('picture')))
    out += ('<control type="image"><left>%d</left><top>0</top><width>120</width><height>120</height><aspectratio>scale</aspectratio>'
            '<texture diffuse="%sic_mask.png">%s</texture><visible>%s + %s</visible></control>' % (x, p.MEDIA, TEXT('picture'), IS('tile', 'addon'), SET('picture')))
    for name, (glyph_name, ink, fill) in ids.TILES.items():
        v = SHOW(IS('tile', name))
        out += p.surface(x, 0, 120, 120, 'ic_r32.png', fill, 32, v) + _glyph(x + 28, 28, 64, glyph_name, ink, v)
    return _group(ids.TILE, PAD, out)


def _row(i):
    key = lambda name: 'r%d.%s' % (i, name)
    part, step = SHOW(EMPTY(key('mark'))), SHOW(SET(key('mark')))
    have = IS(key('icon'), 'check')
    fill = lambda color, condition: p.surface(0, 0, IN, 108, 'ic_r28.png', color, 28, '<visible>%s + %s</visible>' % (EMPTY(key('mark')), condition))
    out = fill(GREY_FILL, '!' + have) + fill(DIM_FILL, have)
    for icon, ink, box, picture in (('box', 'FF4EA1FF', 'FF1F3A5C', 'box'), ('plug', LIGHT, BOX_FILL, 'plug'), ('check', GREEN, '2E30D158', 'check'), ('vpn', LIGHT, BOX_FILL, 'shieldx')):
        v = SHOW(IS(key('icon'), icon))
        out += p.surface(24, 18, 72, 72, 'ic_r20.png', box, 20, v) + _glyph(40, 34, 40, picture, ink, v)
    for color, condition in ((WHITE, '!' + have), (BODY, have)):
        out += p.label(120, 16, IN - 400, 38, '[B]%s[/B]' % TEXT(key('name')), 'wd_v12_row', color, 'left',
                       '<visible>%s + %s</visible><scroll>false</scroll>' % (EMPTY(key('mark')), condition))
    wide = IS(key('icon'), 'vpn')        # no tag stands at the end of this row, so its line may run on (German and French are long)
    for width, condition in ((IN - 380, '!' + wide), (IN - 150, wide)):
        out += p.label(120, 58, width, 32, TEXT(key('line')), 'wd_v12_small', SOFT, 'left', '<scroll>false</scroll><visible>%s + %s</visible>' % (EMPTY(key('mark')), condition))
    for words, w, ink, fill_color in (('New place', 156, AMBER, '33FF9F0A'), ('Added by itself', 216, 'FF4EA1FF', '330A84FF'), ('Installed', 130, GREEN, None)):
        v = '<visible>%s</visible>' % IS(key('tag'), words)
        left = IN - 24 - w
        if fill_color:
            out += p.surface(left, 32, w, 44, 'pill_44.png', fill_color, 22, v)
        out += p.label(left, 32, w, 44, '[B]%s[/B]' % words, 'wd_caption', ink, 'center' if fill_color else 'right', '<scroll>false</scroll>' + v)
    # while it works (screen 3): a mark and the name, no box
    for mark, name, ink in (('now', 'dot', BLUE), ('next', 'circle', SOFT), ('done', 'check', GREEN)):
        out += _glyph(8, 10, 40, name, ink, SHOW(IS(key('mark'), mark)))
    out += p.label(68, 0, IN - 80, 60, '[B]%s[/B]' % TEXT(key('name')), 'wd_v12_row', WHITE, 'left', '<scroll>false</scroll>' + SHOW(IS(key('mark'), 'now')))
    for mark, ink in (('next', SOFT), ('done', LIGHT)):
        out += p.label(68, 0, IN - 80, 60, TEXT(key('name')), 'wd_v12_text', ink, 'left', '<scroll>false</scroll>' + SHOW(IS(key('mark'), mark)))
    return _group(ids.ROW + i, PAD, out, SHOW(SET(key('name'))))


def _button(ident, x, w, key, white, shown, moves=''):
    """The pill (white for the card's fix, grey otherwise), the blue ring right on it while chosen, its words, and the clear button that takes the press."""
    out = capsule.pill(x - 6, -6, w + 12, 116, BLUE, '<visible>Control.HasFocus(%d) + %s</visible>' % (ident, shown))
    fills = ((WHITE, 'FF000000', white), (GREY_FILL, WHITE, '!' + white)) if white not in ('true', 'false') else \
        (((WHITE, 'FF000000', None),) if white == 'true' else ((GREY_FILL, WHITE, None),))
    for fill, ink, condition in fills:
        v = SHOW('%s + %s' % (shown, condition) if condition else shown)
        out += capsule.pill(x, 0, w, 104, fill, v)
        out += p.label(x, 0, w, 104, '[B]%s[/B]' % TEXT(key), 'wd_v12_row', ink, 'center', '<scroll>false</scroll>' + v)
    clear = '<texturefocus colordiffuse="00FFFFFF">%swhite.png</texturefocus><texturenofocus colordiffuse="00FFFFFF">%swhite.png</texturenofocus>' % (p.MEDIA, p.MEDIA)
    return out + ('<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>104</height>%s<label></label>%s'
                  '<onclick>SetProperty(ic.pressed,%d)</onclick><visible>%s</visible></control>' % (ident, x, w, clear, moves, ident, shown))


def _buttons():
    half = (IN - 20) // 2
    two, one, stop = SET('b2'), EMPTY('b2'), SET('working')
    moves = lambda other: '<onleft>%d</onleft><onright>%d</onright>' % (other, other)
    out = (_button(ids.LEFT, 0, half, 'b1', 'true', two, moves(ids.RIGHT)) + _button(ids.RIGHT, half + 20, half, 'b2', 'false', two, moves(ids.LEFT)))
    out += _button(ids.ONE, 0, IN, 'b1', '!' + stop, '%s + %s' % (one, SET('b1')))
    return _group(ids.BUTTONS, PAD, out)


def _stacked():
    """Board addon-windows-08 screen 1: the white button, the grey one under it and a blue line under both; Down and Up walk them."""
    step = lambda up, down, own: '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (up, down, own, own)
    shown = SET('s1')
    top = _button(ids.TOP, 0, IN, 's1', 'true', shown, step(ids.TOP, ids.LOW, ids.TOP))
    low = '<control type="group"><top>124</top>%s</control>' % _button(ids.LOW, 0, IN, 's2', 'false', shown, step(ids.TOP, ids.LINK, ids.LOW))
    ring = SHOW('Control.HasFocus(%d) + %s' % (ids.LINK, shown))
    link = ('<control type="group"><top>252</top>' + capsule.pill((IN - 812) // 2, -4, 812, 80, BLUE, ring) + capsule.pill((IN - 800) // 2, 2, 800, 68, 'FF1C1C1E', ring) +
            p.label(0, 0, IN, 72, '[B]%s[/B]' % TEXT('link'), 'wd_v12_row', 'FF4EA1FF', 'center', '<scroll>false</scroll>' + SHOW(shown)) +
            '<control type="button" id="%d"><left>%d</left><top>0</top><width>800</width><height>72</height><texturefocus colordiffuse="00FFFFFF">%swhite.png</texturefocus>'
            '<texturenofocus colordiffuse="00FFFFFF">%swhite.png</texturenofocus><label></label>%s<onclick>SetProperty(ic.pressed,%d)</onclick><visible>%s</visible></control></control>'
            % (ids.LINK, (IN - 800) // 2, p.MEDIA, p.MEDIA, step(ids.LOW, ids.LINK, ids.LINK), ids.LINK, shown))
    return _group(ids.STACKED, PAD, top + low + link, SHOW(shown))


def page():
    card = ('<control type="image" id="%d"><left>%d</left><top>200</top><width>%d</width><height>600</height><texture border="48" colordiffuse="FF1C1C1E">%sround_l48.png</texture></control>'
            % (ids.CARD, X, CARD_W, p.MEDIA))
    step = _group(ids.STEP, PAD, p.label(0, 0, IN, 34, '[B]%s[/B]' % TEXT('step'), 'wd_caption', SOFT, 'center'), SHOW(SET('step')))
    title = _group(ids.TITLE, PAD, _text(0, 0, IN, 112, '[B]%s[/B]' % TEXT('title'), 'wd_v12_title', WHITE))
    body = _group(ids.BODY, PAD, _text(0, 0, IN, 160, TEXT('body'), 'wd_v12_text', BODY))
    bar = _group(ids.BAR, PAD + 8, capsule.pill(0, 0, IN - 16, 16, GREY_FILL) +
                 ''.join(capsule.pill(0, 0, (IN - 16) * k // 10, 16, BLUE, SHOW('String.IsEqual(%s,%d)' % (PROP('pct'), k * 10))) for k in range(1, 11)),
                 SHOW(SET('step')))
    header = _group(ids.HEADER, PAD + 8, p.label(0, 0, IN, 32, '[B]ALREADY ON THIS PC[/B]', 'wd_caption', SOFT, 'left'), SHOW(SET('have')))
    foot = _group(ids.FOOT, PAD, _text(0, 0, IN, 72, TEXT('foot'), 'wd_v12_small', SOFT))
    controls = (p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '8C000000') + card + _tile() + step + title + body + bar +
                ''.join(_row(i) for i in range(ROWS)) + header + _buttons() + _stacked() + foot)
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (ids.LEFT, controls))


def textures():
    out = {'round_l48.png': lambda: p.rounded(100, 100, 48), 'ic_r32.png': lambda: p.rounded(72, 72, 32), 'ic_r28.png': lambda: p.rounded(64, 64, 28),
           'ic_r20.png': lambda: p.rounded(48, 48, 20), 'ic_mask.png': lambda: p.rounded(120, 120, 32), 'ic_letter.png': letter_tile}
    for height in (16, 44, 68, 80, 104, 116):
        out[capsule.texture(height)] = lambda h=height: p.rounded(h, h, h / 2)
    for name in {g for g, _, _ in ids.TILES.values()}:
        out['ic_%s_64.png' % name] = lambda n=name: glyph(n, 64)
    for name in ('box', 'plug', 'check', 'dot', 'circle', 'shieldx'):
        out['ic_%s_40.png' % name] = lambda n=name: glyph(n, 40)
    return out


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    for name, draw in textures().items():
        if not (media / name).is_file():
            media.mkdir(parents=True, exist_ok=True)
            (media / name).write_bytes(draw())
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
