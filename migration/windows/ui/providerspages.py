"""Windows-only Providers window (IOSProvidersPage.xml), boards 40 Design/Boards/v1.2/settings-27 and settings-29 (approved by Sir, 2026-12-27). Every number here is the
board's own at twice its size (the board is 960x540): the fading card with its tinted icon square, the rounded menu with dividers, one grouped list on the right,
the two link tiles. The pictures (card fades, round shapes, line icons) are drawn here from the board's CSS and SVG paths, as the P2P page does.
providers_clean.py fills it: properties shape (home | full | three | five), title, tone (g y r bl gy), icon (a name), head, sub, bar, button, cap, factcap, note, view,
tile.N.n / tile.N.label, facts, fact.N.label/value, items, menu; list items carry tone, word, at (first | mid | last | only) and tint. Ids: 9001 back, 50 menu,
71 the card's button, 60 home rows, 72/73 link tiles, 61 long list (80 its scroll bar), 62 three rows + 70 View all + facts, 63 five rows + 74 View all."""
from pathlib import Path
import math
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import focusring

NAME = 'IOSProvidersPage.xml'
CARD_X, TOP, CARD_W, CARD_H = 60, 152, 640, 880
X, W = 732, 1128
ROW, HOME_ROW, MENU_ROW = 110, 172, 88
FIVE_ROW = 78      # the board's rows are lower when there are five: the line above the menu stays in sight
IN_X, IN_W, BUTTON_Y, MENU_END = CARD_X + 36, CARD_W - 72, 904, 884     # inside the card
COLOUR = {'g': 'FF30D158', 'y': 'FFFFD60A', 'r': 'FFFF453A', 'bl': 'FF64B5FF', 'gy': 'FFA1A1A6'}
FADE = {'g': '0F3320', 'y': '332E07', 'r': '3D1614', 'bl': '0D2B4D', 'gy': '26262A'}            # the card's fade, the board's --t
TILE = {'g': 'FF12421F', 'y': 'FF453D06', 'r': 'FF4D1C19', 'bl': 'FF0A3A70', 'gy': 'FF3A3A3C'}  # the icon's square, the board's --f
CARD, RAISED, PICKED, LINE, SOFTLINE = 'FF1C1C1E', 'FF2C2C2E', 'FF48484A', 'FF3A3A3C', 'FF2A2A2C'
GREY, SOFT, FAINT, WHITE, BLACK = 'FF8E8E93', 'FFA1A1A6', 'FF636366', 'FFFFFFFF', 'FF000000'
FONTS = tuple(('pv_%s' % name, 'Inter-%s.ttf' % weight, size) for name, weight, size in (
    ('title', 'Bold', '56'), ('head', 'Bold', '46'), ('text', 'Regular', '27'), ('row', 'Bold', '34'), ('sub', 'Regular', '27'), ('subb', 'Bold', '27'),
    ('menu', 'Bold', '30'), ('num', 'Bold', '34'), ('name', 'Bold', '31'), ('small', 'Regular', '26'), ('state', 'Bold', '28'), ('cap', 'Bold', '23'),
    ('fact', 'Regular', '28'), ('factb', 'Bold', '28'), ('btn', 'Bold', '30')))


# --- pictures (the board's svg paths, a 24 px box, stroke 2) ------------------------------------------------------------------------------------------------------------

def _svg_arc(a, b, r, large, sweep, steps=20):
    """SVG's 'a' command for a circle: from a to b."""
    mx, my = (a[0] - b[0]) / 2.0, (a[1] - b[1]) / 2.0
    half = math.hypot(mx, my)
    r = max(r, half)
    k = math.sqrt(max(r * r - half * half, 0)) / half * (-1 if large == sweep else 1)
    cx, cy = (a[0] + b[0]) / 2.0 + k * my, (a[1] + b[1]) / 2.0 - k * mx
    start, end = math.atan2(a[1] - cy, a[0] - cx), math.atan2(b[1] - cy, b[0] - cx)
    turn = (end - start) % (2 * math.pi) if sweep else -((start - end) % (2 * math.pi))
    return [(cx + r * math.cos(start + turn * n / steps), cy + r * math.sin(start + turn * n / steps)) for n in range(steps + 1)]


def _paths():
    import addonbrowse as ab
    circle = ab._arc(12, 12, 9, 9, steps=40)
    curve = lambda a, b, c, d: [tuple((1 - t) ** 3 * a[i] + 3 * (1 - t) ** 2 * t * b[i] + 3 * (1 - t) * t * t * c[i] + t ** 3 * d[i] for i in (0, 1))
                                for t in (n / 16.0 for n in range(17))]
    shield = [(12, 3), (5, 6), (5, 12)] + curve((5, 12), (5, 16.5), (8, 19.5), (12, 21)) + curve((12, 21), (16, 19.5), (19, 16.5), (19, 12)) + [(19, 6), (12, 3)]
    return {'shield': [shield, [(9, 12), (11.2, 14.2), (15.5, 10)]],
            'no': [circle, [(6, 6), (18, 18)]],
            'spin': [_svg_arc((20, 12), (17.5, 6.2), 8, 1, 1, 40), [(18, 2.5), (18, 7), (13.5, 7)]],
            'arrows': [[(8, 4), (8, 19)], [(4, 15), (8, 19), (12, 15)], [(16, 20), (16, 5)], [(12, 9), (16, 5), (20, 9)]],
            'film': [ab._box(3, 5, 18, 14, 2.5), [(10, 9.5), (10, 14.5), (14.5, 12), (10, 9.5)]],
            'ball': [circle, curve((5.6, 5.6), (9.6, 9.6), (9.6, 14.4), (5.6, 18.4)), curve((18.4, 5.6), (14.4, 9.6), (14.4, 14.4), (18.4, 18.4))],
            'tv': [ab._box(3, 7, 18, 13, 2.5), [(8, 3), (12, 7), (16, 3)]],
            'link': [_svg_arc((10, 14), (16, 14.5), 4, 0, 0) + _svg_arc((19, 11.5), (13.3, 5.8), 4, 0, 0) + [(12, 7)],
                     _svg_arc((14, 10), (8, 9.5), 4, 0, 0) + _svg_arc((5, 12.5), (10.7, 18.2), 4, 0, 0) + [(12, 17)]],
            'clock': [circle, [(12, 7), (12, 12), (15.5, 14)]],
            'wrench': [_svg_arc((14.5, 6.5), (19.5, 11.5), 4, 0, 0) + _svg_arc((10.5, 20.5), (7.5, 17.5), 2.1, 0, 1) + _svg_arc((16.5, 8.5), (14.5, 6.5), 4, 0, 1)]}


ICON_NAMES = ('shield', 'no', 'spin', 'arrows', 'film', 'ball', 'tv', 'link', 'clock', 'wrench')


def _white(alpha):
    return 255, 255, 255, int(round(255 * min(max(alpha, 0), 1)))


def _shape_png(w, h, cover):
    return lambda: p._draw_png(w, h, lambda x, y: _white(cover(x, y)))


def _round(w, h, r, top=True, bottom=True):
    """A rounded box; or with only its top or bottom corners rounded."""
    def cover(x, y):
        square = (not top and y < h / 2.0) or (not bottom and y >= h / 2.0)
        return 1.0 if square else p.coverage(x, y, w, h, r)
    return _shape_png(w, h, cover)


def _hero(tint):
    """The board's .hero: linear-gradient(170deg, tint, #1c1c1e 60%), corner 48. Drawn at half size (a smooth fade, scaled up without loss)."""
    top = tuple(int(tint[i:i + 2], 16) for i in (0, 2, 4))
    base, w, h, r = (0x1C, 0x1C, 0x1E), 320, 440, 24
    sin, cos = math.sin(math.radians(170)), math.cos(math.radians(170))
    length = abs(w * sin) + abs(h * cos)

    def pixel(x, y):
        mix = min(max((((x + .5 - w / 2.0) * sin - (y + .5 - h / 2.0) * cos) / length + .5) / .6, 0), 1)
        return tuple(int(round(a + (b - a) * mix)) for a, b in zip(top, base)) + (int(round(255 * p.coverage(x, y, w, h, r))),)
    return lambda: p._draw_png(w, h, pixel)


def _icon(name):
    def draw():
        import addonbrowse as ab
        return ab.line_icon(_paths()[name], 96, 2.0)
    return draw


PICTURES = {'pv_hero_%s.png' % tone: _hero(tint) for tone, tint in FADE.items()}
PICTURES.update({'pv_i_%s.png' % name: _icon(name) for name in ICON_NAMES})
PICTURES.update({'pv_tile_big.png': _round(144, 144, 42), 'pv_tile.png': _round(88, 88, 26), 'pv_row.png': _round(554, 152, 36), 'pv_wide.png': _round(1128, 152, 36),
                 'pv_button.png': _round(568, 92, 32), 'pv_view.png': _round(1128, 96, 32), 'pv_group.png': _round(96, 96, 36), 'pv_menu.png': _round(80, 80, 32),
                 'pv_first.png': _round(568, 88, 32, bottom=False), 'pv_last.png': _round(568, 88, 32, top=False), 'pv_only.png': _round(568, 88, 32)})


# --- parts --------------------------------------------------------------------------------------------------------------------------------------------------------------

def _p(name):
    return '$INFO[Window().Property(%s)]' % name


def _has(name):
    return '!String.IsEmpty(Window().Property(%s))' % name


def _visible(condition):
    return '<visible>%s</visible>' % condition if condition else ''


def _shape(name):
    return 'String.IsEqual(Window().Property(shape),%s)' % name


def _tone(value, of='Window().Property(tone)'):
    return 'String.IsEqual(%s,%s)' % (of, value)


def _at(value):
    return 'String.IsEqual(ListItem.Property(at),%s)' % value


def _button(ident, x, y, w, h, extra=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
            '<texturefocus /><texturenofocus />%s</control>' % (ident, x, y, w, h, extra))


def _pic(x, y, w, h, name, colour, condition='', border=0):
    return p.image(x, y, w, h, p.MEDIA + name, colour, _visible(condition), border=border or '')


def _text(x, y, w, h, text, font, colour, align='left', condition=''):
    return p.label(x, y, w, h, text, font, colour, align, '<scroll>false</scroll>' + _visible(condition))


def _box(x, y, w, h, text, font, colour):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
            '<align>center</align><label>%s</label></control>' % (x, y, w, h, font, colour, text))


def _dot(x, y):
    return ''.join(_pic(x, y, 20, 20, 'avatar.png', colour, _tone(tone, 'ListItem.Property(tone)')) for tone, colour in COLOUR.items() if tone != 'gy')


def _chevron(x, y, size=30):
    return p.icon(x, y, size, 'chevron-right.png', FAINT)


def _icon_at(x, y, size, name, colour, condition=''):
    """`name`: the picture's name as a label ($INFO[...] or a plain name)."""
    return p.image(x, y, size, size, p.MEDIA + 'pv_i_%s.png' % name, colour, _visible(condition), aspect='>keep')


def _list(ident, x, y, w, rows, height, layout, visible, extra=''):
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">200</scrolltime>%s<visible>%s</visible>'
            '<itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout></control>'
            % (ident, x, y, w, rows * height, extra, visible, height, w, layout(False), height, w, layout(True)))


def _ring(focused, owner, w, h, radius=32):
    return focusring.image(0, 0, w, h, radius, owner) if focused else ''


def _group_of(ident, x, y, w, rows, visible):
    """The one grey card behind a list's rows, as tall as the rows on screen."""
    out = '<control type="group">%s' % _visible(visible)
    for n in range(1, rows + 1):
        count = 'Integer.IsGreaterOrEqual(Container(%d).NumItems,%d)' % (ident, n) if n == rows else 'Integer.IsEqual(Container(%d).NumItems,%d)' % (ident, n)
        out += _pic(x, y, w, n * ROW, 'pv_group.png', CARD, count, 36)
    return out + '</control>'


def _item(owner, w):
    def layout(focused):
        out = (_dot(36, ROW // 2 - 10) +
               _text(82, 12, w - 420, 48, '$INFO[ListItem.Label]', 'pv_name', WHITE) +
               _text(82, 58, w - 420, 40, '$INFO[ListItem.Label2]', 'pv_small', GREY) +
               _pic(36, ROW - 2, w - 36, 2, 'white.png', SOFTLINE, '!%s + !%s' % (_at('last'), _at('only'))))
        for tone, colour in COLOUR.items():
            out += _text(w - 380, 0, 300, ROW, '$INFO[ListItem.Property(word)]', 'pv_state', colour, 'right', _tone(tone, 'ListItem.Property(tone)'))
        return out + _chevron(w - 60, ROW // 2 - 15) + _ring(focused, owner, w, ROW)
    return layout


def _home_row(focused):
    h = HOME_ROW - 20
    blue = 'String.IsEqual(ListItem.Property(tint),bl)'
    out = (_pic(0, 0, W, h, 'pv_wide.png', CARD) +
           _pic(36, 32, 88, 88, 'pv_tile.png', TILE['bl'], blue) + _pic(36, 32, 88, 88, 'pv_tile.png', TILE['gy'], '!' + blue) +
           _icon_at(56, 52, 48, '$INFO[ListItem.Property(icon)]', COLOUR['bl'], blue) + _icon_at(56, 52, 48, '$INFO[ListItem.Property(icon)]', COLOUR['gy'], '!' + blue) +
           _text(154, 24, W - 240, 56, '$INFO[ListItem.Label]', 'pv_row', WHITE) +
           _text(154, 80, W - 240, 48, '$INFO[ListItem.Label2]', 'pv_subb', GREY, condition='!String.IsEqual(ListItem.Property(icon),tv)') +
           _text(154, 80, W - 240, 48, '$INFO[ListItem.Label2]', 'pv_sub', GREY, condition='String.IsEqual(ListItem.Property(icon),tv)') +
           _chevron(W - 60, h // 2 - 15))
    return out + _ring(focused, 60, W, h, 36)


def _menu_row(focused, h=MENU_ROW):
    w = IN_W
    picked = 'String.IsEqual(ListItem.Property(word),1)'
    out = ''
    for at in ('first', 'last', 'only'):
        out += _pic(0, 0, w, h, 'pv_%s.png' % at, PICKED, '%s + %s' % (picked, _at(at)))
    out += (_pic(0, 0, w, h, 'white.png', PICKED, '%s + %s' % (picked, _at('mid'))) +
            _pic(0, h - 2, w, 2, 'white.png', LINE, '!%s + !%s' % (_at('last'), _at('only'))) +
            _dot(32, h // 2 - 10) +
            _text(74, 0, w - 250, h, '$INFO[ListItem.Label]', 'pv_menu', WHITE, condition='!String.IsEqual(ListItem.Property(tone),)') +
            _text(32, 0, w - 200, h, '$INFO[ListItem.Label]', 'pv_menu', WHITE, condition='String.IsEqual(ListItem.Property(tone),)') +
            _text(w - 236, 0, 170, h, '$INFO[ListItem.Label2]', 'pv_num', WHITE, 'right') +
            _chevron(w - 50, h // 2 - 13, 26))
    return out + (focusring.image(0, 0, w, h, 32, 50) if focused else '')


def _menu():
    """The rounded menu, sitting just above the button however many rows it has."""
    out = '<control type="group">%s' % _visible(_has('menu'))
    for n in range(1, 6):
        h = FIVE_ROW if n == 5 else MENU_ROW
        out += _pic(IN_X, MENU_END - n * h, IN_W, n * h, 'pv_menu.png', RAISED, 'Integer.IsEqual(Container(50).NumItems,%d)' % n, 32)
    moves = ''.join('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="Integer.IsEqual(Container(50).NumItems,%d)">Conditional</animation>'
                    % ((5 - n) * MENU_ROW, n) for n in range(1, 5))
    moves += ('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="Integer.IsEqual(Container(50).NumItems,5)">Conditional</animation>'
              % (5 * (MENU_ROW - FIVE_ROW)))
    rows = _list(50, IN_X, MENU_END - 5 * MENU_ROW, IN_W, 5, MENU_ROW, _menu_row, 'true', moves)
    five = ''.join('<%s height="%d" width="%d" condition="Integer.IsEqual(Container(50).NumItems,5)">%s</%s>' % (tag, FIVE_ROW, IN_W, _menu_row(focused, FIVE_ROW), tag)
                   for tag, focused in (('itemlayout', False), ('focusedlayout', True)))
    return out + rows.replace('<itemlayout ', five + '<itemlayout ', 1) + '</control>'


def _card():
    out = ''.join(_pic(CARD_X, TOP, CARD_W, CARD_H, 'pv_hero_%s.png' % tone, WHITE, _tone(tone)) for tone in FADE)
    mid = CARD_X + CARD_W // 2
    for tone, colour in COLOUR.items():
        out += _pic(mid - 72, TOP + 48, 144, 144, 'pv_tile_big.png', TILE[tone], _tone(tone))
        out += _icon_at(mid - 40, TOP + 80, 80, _p('icon'), colour, _tone(tone))
    tall = _has('tall')      # a long headline takes two lines, as the board's does, and the line under it moves down
    out += (_text(CARD_X + 24, TOP + 220, CARD_W - 48, 60, _p('head'), 'pv_head', WHITE, 'center', '!' + tall) +
            '<control type="group">%s' % _visible(tall) + _box(IN_X, TOP + 214, IN_W, 122, _p('head'), 'pv_head', WHITE) +
            _box(IN_X, TOP + 340, IN_W, 36, _p('sub'), 'pv_text', SOFT) + '</control>' +
            '<control type="group">%s' % _visible('!' + tall) + _box(IN_X, TOP + 282, IN_W, 72, _p('sub'), 'pv_text', SOFT) + '</control>')
    bar = TOP + 356
    out += _pic(IN_X, bar, IN_W, 16, 'pill_16.png', RAISED, _has('bar'), 8)
    for n in range(1, 11):
        out += _pic(IN_X, bar, IN_W * n // 10, 16, 'pill_16.png', 'FF4EA1FF', 'String.IsEqual(Window().Property(bar),%d)' % n, 8)
    return out


def _facts(y):
    out = '<control type="group">%s' % _visible('%s + %s' % (_shape('three'), _has('facts')))
    out += _text(X + 8, y, W, 36, _p('factcap'), 'pv_cap', GREY)
    y += 48
    for n in range(1, 5):      # as tall as the facts there are
        last = _has('fact.%d.label' % n) + ('' if n == 4 else ' + String.IsEmpty(Window().Property(fact.%d.label))' % (n + 1))
        out += _pic(X, y, W, n * 48 + 40, 'pv_group.png', CARD, last, 36)
    for n in range(1, 5):
        top = y + 20 + (n - 1) * 48
        out += (_text(X + 36, top, 300, 48, _p('fact.%d.label' % n), 'pv_fact', GREY) +
                _text(X + 340, top, W - 376, 48, _p('fact.%d.value' % n), 'pv_factb', WHITE))
    return out + '</control>'


def _view(ident, y, condition):
    """View all."""
    return ('<control type="group">%s' % _visible(condition) + _pic(X, y, W, 96, 'pv_view.png', RAISED) +
            _text(X, y, W, 96, _p('view'), 'pv_btn', WHITE, 'center') + _button(ident, X, y, W, 96) + focusring.image(X, y, W, 96, 32, ident) + '</control>')


def _tiles():
    """The link tiles: the icon square, the number, what it counts. Two as before; with a third one filled in (Saved links, board v1.2/settings-34: flex 1, 1, 1.25)
    the three stand in one row without chevrons, as that board draws them."""
    three = _has('tile.3.n')
    looks = (('link', 'g'), ('clock', 'gy'), ('link', 'bl'))
    out = ''
    for i, (icon, tone) in enumerate(looks[:2]):
        x, y = X + i * 574, 880
        out += ('<control type="group">%s' % _visible(_shape('home') + ' + !' + three) + _pic(x, y, 554, 152, 'pv_row.png', CARD) +
                _pic(x + 36, y + 32, 88, 88, 'pv_tile.png', TILE[tone]) + _icon_at(x + 56, y + 52, 48, icon, COLOUR[tone]) +
                _text(x + 154, y + 24, 330, 56, _p('tile.%d.n' % (i + 1)), 'pv_row', WHITE) +
                _text(x + 154, y + 80, 340, 48, _p('tile.%d.label' % (i + 1)), 'pv_sub', GREY) +
                _chevron(x + 494, y + 61) + _button(72 + i, x, y, 554, 152) + focusring.image(x, y, 554, 152, 36, 72 + i) + '</control>')
    # the same ids 72 and 73 stay the two buttons; only where they stand differs, so they slide and narrow with the layout
    for i, (icon, tone) in enumerate(looks):
        x, w, y = X + (0, 354, 708)[i], (334, 334, 420)[i], 880
        out += ('<control type="group">%s' % _visible(_shape('home') + ' + ' + three) + _pic(x, y, w, 152, 'pv_row.png', CARD) +
                _pic(x + 24, y + 32, 88, 88, 'pv_tile.png', TILE[tone]) + _icon_at(x + 44, y + 52, 48, icon, COLOUR[tone]) +
                _text(x + 128, y + 14, w - 140, 56, _p('tile.%d.n' % (i + 1)), 'pv_row', WHITE) +
                # the narrower cards take the words on two lines, as the board's own page does
                '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>70</height><font>pv_sub</font><textcolor>%s</textcolor><label>%s</label></control>'
                % (x + 128, y + 74, w - 130, GREY, _p('tile.%d.label' % (i + 1))) +
                _button(75 + i, x, y, w, 152) + focusring.image(x, y, w, 152, 36, 75 + i) + '</control>')
    return out


def navigate(root):
    """The arrows: card (menu, button) on the left, the list and what is under it on the right."""
    def add(control, way, ident, condition=''):
        node = ET.SubElement(control, 'on' + way)
        node.text = str(ident)
        if condition:
            node.set('condition', condition)

    menu = _has('menu')
    button = _has('button')
    items = _has('items')
    # [right-hand target, condition], first match wins: the lists by shape
    lists = ((60, _shape('home')), (61, _shape('full')), (62, _shape('three')), (63, _shape('five')))
    for control in root.iter('control'):
        ident = int(control.get('id') or 0)
        if ident == 9001:
            add(control, 'down', 50, menu)
            add(control, 'down', 71, '!%s + %s' % (menu, button))
            add(control, 'right', 50, menu)
        elif ident == 50:
            add(control, 'up', 9001)
            add(control, 'left', 9001)
            add(control, 'down', 71, button)
            for target, condition in lists:
                add(control, 'right', target, '%s + %s' % (condition, items))
        elif ident == 71:
            add(control, 'up', 50, menu)
            add(control, 'up', 9001, '!%s' % menu)
            add(control, 'left', 71)
            add(control, 'down', 71)
            for target, condition in lists:
                add(control, 'right', target, '%s + %s' % (condition, items))
        elif ident in (60, 61, 62, 63):
            add(control, 'left', 50, menu)
            add(control, 'left', 71, '!%s + %s' % (menu, button))
            add(control, 'left', 9001, '!%s + !%s' % (menu, button))
            add(control, 'right', 80 if ident == 61 else ident)
            add(control, 'up', 9001)
            if ident == 60:
                add(control, 'down', 75, _has('tile.3.n'))
            add(control, 'down', {60: 72, 61: 61, 62: 70, 63: 74}[ident])
        elif ident == 80:
            add(control, 'left', 61)
        elif ident in (70, 74):
            add(control, 'up', 62 if ident == 70 else 63)
            add(control, 'down', ident)
            add(control, 'left', 50, menu)
        elif ident in (72, 73):
            add(control, 'up', 60)
            add(control, 'down', ident)
            add(control, 'left', 72 if ident == 73 else 50)
            add(control, 'right', 73)
        elif ident in (75, 76, 77):      # the three tiles
            add(control, 'up', 60)
            add(control, 'down', ident)
            add(control, 'left', 50 if ident == 75 else ident - 1)
            add(control, 'right', min(ident + 1, 77))


def page():
    bar = ('<control type="scrollbar" id="80"><left>%d</left><top>196</top><width>12</width><height>%d</height><orientation>vertical</orientation>'
           '<texturesliderbackground colordiffuse="FF1C1C1E">%swhite.png</texturesliderbackground><texturesliderbar colordiffuse="FF8E8E93">%swhite.png</texturesliderbar>'
           '<texturesliderbarfocus colordiffuse="FFFFFFFF">%swhite.png</texturesliderbarfocus><textureslidernib /><textureslidernibfocus /><showonepage>false</showonepage>%s</control>'
           % (X + W - 12, 7 * ROW, p.MEDIA, p.MEDIA, p.MEDIA, _visible(_shape('full'))))
    body = (p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG).replace('<height>1080</height>', '<bottom>0</bottom>') +      # to the bottom of any screen shape
            _text(172, 30, 1600, 108, _p('title'), 'pv_title', WHITE) +
            _card() + _menu() +
            '<control type="group">%s' % _visible(_has('button')) + _pic(IN_X, BUTTON_Y, IN_W, 92, 'pv_button.png', WHITE) +
            _text(IN_X, BUTTON_Y, IN_W, 92, _p('button'), 'pv_btn', BLACK, 'center') +
            _button(71, IN_X, BUTTON_Y, IN_W, 92) + focusring.image(IN_X, BUTTON_Y, IN_W, 92, 32, 71, True) + '</control>' +
            _list(60, X, TOP, W, 4, HOME_ROW, _home_row, _shape('home')) + _tiles() +
            _text(X + 8, TOP, W, 36, _p('cap'), 'pv_cap', GREY, condition='!' + _shape('home')) +
            _group_of(61, X, 196, W - 36, 7, _shape('full')) + _group_of(62, X, 196, W, 3, _shape('three')) + _group_of(63, X, 196, W, 5, _shape('five')) +
            _list(61, X, 196, W - 36, 7, ROW, _item(61, W - 36), _shape('full'), '<pagecontrol>80</pagecontrol>') + bar +
            _list(62, X, 196, W, 3, ROW, _item(62, W), _shape('three')) +
            _list(63, X, 196, W, 5, ROW, _item(63, W), _shape('five')) +
            _view(70, 196 + 3 * ROW + 20, '%s + %s' % (_shape('three'), _has('view'))) +
            _view(74, 196 + 5 * ROW + 20, '%s + %s' % (_shape('five'), _has('view'))) +
            _facts(196 + 3 * ROW + 136) +
            '<control type="textbox"><left>%d</left><top>220</top><width>%d</width><height>200</height><font>pv_sub</font><textcolor>%s</textcolor><label>%s</label>%s</control>'
            % (X + 16, W - 32, GREY, _p('note'), _visible('!%s' % _has('items'))) +
            p.nav_button(9001, 60, 30, 'chevron-left.png', [('', 'noop')]))
    root = ET.fromstring('<window><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>' % body)
    for node in root.iter('control'):
        if node.get('id') == '9001':
            for click in node.findall('onclick'):
                node.remove(click)
    navigate(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Providers, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    media = Path(skin) / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    done = []
    fonts = target.parent / 'Font.xml'
    missing = [font for font in FONTS if '<name>%s</name>' % font[0] not in fonts.read_text(encoding='utf-8')] if fonts.is_file() else []
    if missing:
        import column
        column.add_fonts(fonts, missing)
        done.append('Font.xml')
    for name, draw in PICTURES.items():
        picture = media / name
        data = draw()
        if not picture.is_file() or picture.read_bytes() != data:
            picture.write_bytes(data)
    text = page()
    if not target.is_file() or target.read_text(encoding='utf-8') != text:
        target.write_text(text, encoding='utf-8')
        done.append(NAME)
    return done
