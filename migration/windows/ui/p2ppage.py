"""Windows-only P2P page (IOSWinP2P.xml), built to the approved boards 40 Design/Boards/v1.2/settings-14-p2p-mockups.html (screens 1-5) and settings-18 (the buttons: one big
main button, the other actions as a list under it; the arrow at the top is Back). Every number is the board's own at twice its size (the board is 960x540), and the card
fades, round shapes, switch and line icons are drawn here from the board's CSS and SVG paths. p2p_page.py fills it with Window.Property(p.*); the words for every state are
resources/lib/p2p_view.py. The Port box above the switch is board settings-20 (its number pad: portpad.py), Ask before streaming above it is board p2p-ask-01. Ids: 9001 back, 9801 the switch, 9802 the port pill, 9803 Ask before streaming, 9811 the main button, 9812-9815 the list."""
from pathlib import Path
import math
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import p2p_view

NAME = 'IOSWinP2P.xml'
BACK, SWITCH, PORT, ASK, BUTTONS = 9001, 9801, 9802, 9803, (9811, 9812, 9813, 9814, 9815)
FONTS = (('wd_p2p_head', 'Inter-Bold.ttf', '44'), ('wd_p2p_num', 'Inter-Bold.ttf', '50'), ('wd_p2p_port', 'Inter-Bold.ttf', '31'), ('wd_p2p_mark', 'Inter-Bold.ttf', '22'))
MX, MW = 812, 1048                                    # the column on the right
BLUE, CARD, RAISED = 'FF0A84FF', 'FF1C1C1E', 'FF2C2C2E'
GREY, SOFT, WHITE, BLACK = 'FF8E8E93', 'FFA1A1A6', 'FFFFFFFF', 'FF000000'
# tone -> (the card's fade, the icon tile, the icon), the board's .gy .blue .gr .rd .am
TONES = {'grey': ('26262A', 'FF3A3A3C', 'FF8E8E93'), 'blue': ('0D2B4D', 'FF0A3A70', 'FF64B5FF'), 'ok': ('0F3320', 'FF12421F', 'FF30D158'),
         'bad': ('3D1614', 'FF4D1C19', 'FFFF453A'), 'amber': ('3A2A0C', 'FF4A3410', 'FFFF9F0A')}
IP_INK = {'grey': 'FF8E8E93', 'ok': 'FF30D158', 'bad': 'FFFF453A'}


# --- pictures -----------------------------------------------------------------------------------------------------------------------------------------------------------

def _white(alpha):
    return 255, 255, 255, int(round(255 * min(max(alpha, 0), 1)))


def _round(w, h, r):
    return lambda: p._draw_png(w, h, lambda x, y: _white(p.coverage(x, y, w, h, r)))


def _ring(w, h, r, stroke):
    return lambda: p._draw_png(w, h, lambda x, y: _white(p.coverage(x, y, w, h, r) - p.coverage(x, y, w, h, r, stroke)))


def _hero(tint):
    """The board's .hero: linear-gradient(170deg, tint 0%, #1c1c1e 58%), corner 48. Drawn at half size (a smooth fade, scaled up without loss)."""
    top = tuple(int(tint[i:i + 2], 16) for i in (0, 2, 4))
    base, w, h, r = (0x1C, 0x1C, 0x1E), 360, 440, 24
    sin, cos = math.sin(math.radians(170)), math.cos(math.radians(170))
    length = abs(w * sin) + abs(h * cos)

    def pixel(x, y):
        along = ((x + .5 - w / 2.0) * sin - (y + .5 - h / 2.0) * cos) / length + .5
        mix = min(max(along / .58, 0), 1)
        return tuple(int(round(a + (b - a) * mix)) for a, b in zip(top, base)) + (int(round(255 * p.coverage(x, y, w, h, r))),)
    return lambda: p._draw_png(w, h, pixel)


def _ip(edge):
    """An address card: #1c1c1e, corner 36, with the board's coloured top edge that follows the corners."""
    ink = tuple(int(edge[i:i + 2], 16) for i in (2, 4, 6))
    w, h, r = 512, 226, 36

    def pixel(x, y):
        outer = p.coverage(x, y, w, h, r)
        face = min(p.coverage(x, y - 6, w, h - 6, r) if y >= 6 else 0.0, outer)
        mix = face / outer if outer else 0
        return tuple(int(round(c + (f - c) * mix)) for c, f in zip(ink, (0x1C, 0x1C, 0x1E))) + (int(round(255 * outer)),)
    return lambda: p._draw_png(w, h, pixel)


def _switch(on):
    """The board's .tg (108x60) and its white knob."""
    track = (0x30, 0xD1, 0x58) if on else (0x48, 0x48, 0x4A)
    centre = 78 if on else 30

    def pixel(x, y):
        knob = min(max(26.5 - math.hypot(x + .5 - centre, y + .5 - 30), 0), 1)
        return tuple(int(round(c + (255 - c) * knob)) for c in track) + (int(round(255 * p.coverage(x, y, 108, 60, 30))),)
    return lambda: p._draw_png(108, 60, pixel)


def _bezier(a, b, c, d, steps=16):
    return [tuple((1 - t) ** 3 * a[i] + 3 * (1 - t) ** 2 * t * b[i] + 3 * (1 - t) * t * t * c[i] + t ** 3 * d[i] for i in (0, 1))
            for t in (n / float(steps) for n in range(steps + 1))]


def _icon_paths():
    """The board's svg paths (a 24 px box, stroke 2) as lines."""
    import addonbrowse as ab
    globe = [ab._arc(12, 12, 9, 9, steps=40), [(3, 12), (21, 12)], _bezier((12, 3), (15, 6), (15, 18), (12, 21)), _bezier((12, 3), (9, 6), (9, 18), (12, 21))]
    shield = [(12, 3), (20, 6), (20, 12)] + _bezier((20, 12), (20, 17), (16.5, 20), (12, 21)) + _bezier((12, 21), (7.5, 20), (4, 17), (4, 12)) + [(4, 6), (12, 3)]
    return {'swap': [[(7, 4), (7, 18)], [(3, 14), (7, 18), (11, 14)], [(17, 20), (17, 6)], [(13, 10), (17, 6), (21, 10)]],
            'globe': globe,
            'shield': [shield, [(8.5, 12), (11, 14.5), (15.5, 9.5)]],
            'home': [[(3, 11), (12, 4), (21, 11)], [(6, 10), (6, 20), (18, 20), (18, 10)]],
            'alert': [[(12, 4), (21, 20), (3, 20), (12, 4)], [(12, 10), (12, 14)], [(12, 17), (12, 17.5)]],
            'lock': [ab._box(5, 11, 14, 9, 2), [(8, 11), (8, 8)] + ab._arc(12, 8, 4, 4, 180, 360, 16) + [(16, 11)]],
            'bolt': [[(13, 3), (5, 14), (11, 14), (10, 21), (19, 9), (13, 9), (13, 3)]],
            'plus': [[(12, 5), (12, 19)], [(5, 12), (19, 12)]],
            'next': [[(9, 6), (15, 12), (9, 18)]]}


def _icon(name):
    def draw():
        import addonbrowse as ab
        return ab.line_icon(_icon_paths()[name], 96, 2.0)
    return draw


ICON_NAMES = ('swap', 'globe', 'shield', 'home', 'alert', 'lock', 'bolt', 'next', 'plus')
PICTURES = {'p2p_hero_%s.png' % tone: _hero(colours[0]) for tone, colours in TONES.items()}
PICTURES.update({'p2p_ip_%s.png' % kind: _ip(ink) for kind, ink in IP_INK.items()})
PICTURES.update({'p2p_i_%s.png' % name: _icon(name) for name in ICON_NAMES})
PICTURES.update({
    'p2p_tile.png': _round(152, 152, 44), 'p2p_mini.png': _round(84, 84, 24), 'p2p_row.png': _round(1048, 144, 36),
    'p2p_sw.png': _round(632, 108, 32), 'p2p_sw_ring.png': _ring(644, 120, 38, 6),
    'p2p_chip3.png': _round(336, 70, 35), 'p2p_chip2.png': _round(515, 70, 35),
    'p2p_big.png': _round(1048, 129, 32), 'p2p_big_ring.png': _ring(1060, 141, 38, 6),
    'p2p_line_ring.png': _ring(1060, 102, 32, 6),
    'p2p_list1.png': _round(1048, 90, 32), 'p2p_list2.png': _round(1048, 180, 32), 'p2p_list3.png': _round(1048, 270, 32), 'p2p_list4.png': _round(1048, 360, 32),
    'p2p_port2.png': _round(632, 190, 32), 'p2p_port3.png': _round(632, 222, 32), 'p2p_pill.png': _round(76, 68, 34), 'p2p_pill_gap.png': _round(84, 76, 38),
    'p2p_pill_ring.png': _round(98, 90, 45), 'p2p_mark.png': _round(44, 36, 18),
    'p2p_proton.png': (shared_files.BOOT / 'resources/logos/brand_protonvpn.png').read_bytes,
    'p2p_tg_on.png': _switch(True), 'p2p_tg_off.png': _switch(False)})


# --- the page -------------------------------------------------------------------------------------------------------------------------------------------------------------

def own(key):
    return '$INFO[Window.Property(%s)]' % key


def _v(condition):
    return '<visible>%s</visible>' % condition if condition else ''


def _set(key):
    return '!String.IsEmpty(Window.Property(%s))' % key


def _empty(key):
    return 'String.IsEmpty(Window.Property(%s))' % key


def _eq(key, value):
    return 'String.IsEqual(Window.Property(%s),%s)' % (key, value)


def _pic(x, y, w, h, name, color=WHITE, condition=''):
    return p.image(x, y, w, h, p.MEDIA + name, color, _v(condition))


def _text(x, y, w, h, text, font, color, condition='', align='left', lines=False):
    """A label; `lines`: wraps and starts at the top, as the board's centred paragraphs do."""
    out = p.label(x, y, w, h, text, font, color, align, _v(condition) + ('<wrapmultiline>true</wrapmultiline>' if lines else '') + '<scroll>false</scroll>')
    return out.replace('<aligny>center</aligny>', '<aligny>top</aligny>') if lines else out


# The pill's widths and its mark's, in p2p_view's steps: from "+ Add port" and a four-digit number to the longest words of the six languages.
def _arrow(way, *steps):
    """One arrow key: the first step whose condition holds. A hidden or grey control takes no focus, so a step to one names when it is there."""
    return ''.join('<on%s%s>%d</on%s>' % (way, ' condition="%s"' % shown if shown else '', to, way) for shown, to in steps)


PILLS, MARKS = range(180, 401, p2p_view.PILL_STEP), range(72, 157, p2p_view.MARK_STEP)
PORT_X, PORT_END, PILL_Y, PILL_H = 103, 715, 698, 68


def _port():
    """The Port box (settings-20): its foot stays 20 above the switch; a language whose text needs three lines gets the taller one. The pill is the only part that is pressed."""
    line = lambda x, y, w, h, border, name, color, shown: p.surface(x, y, w, h, name, color, border, _v(shown))
    tall = _set('p.port.tall')
    out = _pic(PORT_X, 678, 632, 190, 'p2p_port2.png', RAISED, _empty('p.port.tall')) + _pic(PORT_X, 646, 632, 222, 'p2p_port3.png', RAISED, tall)
    row = _text(135, PILL_Y, 150, PILL_H, '[B]Port[/B]', 'wd_v12_row', WHITE)
    add, number = _eq('p.port.k', 'add'), '!' + _eq('p.port.k', 'add')
    for w in PILLS:
        x = PORT_END - w
        pill = line(x - 11, PILL_Y - 11, w + 22, PILL_H + 22, 45, 'p2p_pill_ring.png', BLUE, 'Control.HasFocus(%d)' % PORT)
        pill += line(x - 4, PILL_Y - 4, w + 8, PILL_H + 8, 38, 'p2p_pill_gap.png', RAISED, 'Control.HasFocus(%d)' % PORT)
        pill += line(x, PILL_Y, w, PILL_H, 34, 'p2p_pill.png', 'FF48484A', number) + line(x, PILL_Y, w, PILL_H, 34, 'p2p_pill.png', 'FF0A3A70', add)
        pill += p.image(x + 22, PILL_Y + 20, 28, 28, p.MEDIA + 'p2p_i_plus.png', 'FF8CC8FF', _v(add))
        pill += _text(x + 60, PILL_Y, w - 60, PILL_H, own('p.port.add'), 'wd_s_label', 'FF8CC8FF', add)
        pill += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
                 '%s<ondown>%d</ondown><onright>%d</onright></control>' % (PORT, x, PILL_Y, w, PILL_H, _arrow('up', (_set('p.ask'), ASK), ('', BACK)), SWITCH, BUTTONS[0]))
        row += '<control type="group">%s%s</control>' % (_v(_eq('p.port.w', w)), pill)
    for w in MARKS:
        x = PORT_END - 62 - w
        mark = _text(x - 146, PILL_Y, 130, PILL_H, own('p.port.num'), 'wd_p2p_port', WHITE, align='right')
        for kind, fill, ink in (('auto', 'FF12421F', 'FF30D158'), ('yours', 'FF0A3A70', 'FF8CC8FF')):
            mark += line(x, PILL_Y + 16, w, 36, 18, 'p2p_mark.png', fill, _eq('p.port.k', kind))
            mark += _text(x, PILL_Y + 16, w, 36, own('p.port.mark'), 'wd_p2p_mark', ink, _eq('p.port.k', kind), align='center')
        row += '<control type="group">%s%s</control>' % (_v(_eq('p.port.mw', w)), mark)
    row += p.image(PORT_END - 46, PILL_Y + 21, 26, 26, p.MEDIA + 'p2p_i_next.png', 'FFAEAEB2', _v(number))
    row += p.image(135, 780, 30, 30, p.MEDIA + 'p2p_proton.png', WHITE, _v(_set('p.port.logo')))
    row += _text(135, 780, 568, 64, own('p.port.line'), 'wd_v12_small', SOFT, _empty('p.port.tall'), lines=True)
    row += _text(135, 780, 568, 96, own('p.port.line'), 'wd_v12_small', SOFT, tall, lines=True)
    row += _text(135, 780, 568, 64, '[B]%s[/B]' % own('p.port.later'), 'wd_v12_small', WHITE, lines=True)
    out += '<control type="group"><animation effect="slide" start="0,0" end="0,-32" time="0" condition="%s">Conditional</animation>%s</control>' % (tall, row)
    return '<control type="group">%s%s</control>' % (_v(_set('p.port')), out)


def _ask():
    """Ask before streaming (p2p-ask-01 screen 3): the P2P switch's own size, shown while P2P is on. It stands above the Port box, or right above the P2P switch while there is none."""
    y = p2p_view.ASK_Y
    out = _pic(97, y - 6, 644, 120, 'p2p_sw_ring.png', BLUE, 'Control.HasFocus(%d)' % ASK)
    out += _pic(103, y, 632, 108, 'p2p_sw.png', RAISED)
    out += _text(135, y, 450, 108, '[B]Ask before streaming[/B]', 'wd_v12_row', WHITE)
    out += _pic(596, y + 24, 108, 60, 'p2p_tg_on.png', WHITE, _eq('p.ask', 'on')) + _pic(596, y + 24, 108, 60, 'p2p_tg_off.png', WHITE, _eq('p.ask', 'off'))
    out += ('<control type="button" id="%d"><left>103</left><top>%d</top><width>632</width><height>108</height><label></label><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown condition="%s">%d</ondown><ondown>%d</ondown><onright>%d</onright></control>' % (ASK, y, BACK, _set('p.port'), PORT, SWITCH, BUTTONS[0]))
    moves = ''.join('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (by, shown)
                    for by, shown in ((888 - 20 - 108 - y, _empty('p.port')), (-32, _set('p.port') + ' + ' + _set('p.port.tall'))))
    return '<control type="group">%s%s%s</control>' % (_v(_set('p.ask')), moves, out)


def _status():
    """The left card: fade and icon by tone, headline and line, the switch at the bottom."""
    out, words, with_icon = '', '', '!' + _eq('p.up', 'all')
    for tone, (_, tile, ink) in TONES.items():
        shown = _eq('p.tone', tone)
        out += _pic(60, 152, 720, 880, 'p2p_hero_%s.png' % tone, WHITE, shown)
        words += _pic(344, 204, 152, 152, 'p2p_tile.png', tile, shown + ' + ' + with_icon)
        words += p.image(382, 242, 76, 76, p.MEDIA + own('p.icon'), ink, _v(shown + ' + ' + with_icon))
    words += _text(92, 392, 656, 58, own('p.headline'), 'wd_p2p_head', WHITE, _empty('p.tall'), align='center')
    words += _text(103, 458, 634, 88, own('p.sub'), 'wd_body', SOFT, _empty('p.tall'), align='center', lines=True)
    words += _text(104, 392, 632, 116, own('p.headline'), 'wd_p2p_head', WHITE, _set('p.tall'), align='center', lines=True)      # settings-19 screen 4: a two-line question
    words += _text(104, 514, 632, 88, own('p.sub'), 'wd_body', SOFT, _set('p.tall'), align='center', lines=True)
    out += '<control type="group">%s%s</control>' % (''.join('<animation effect="slide" start="0,0" end="0,-%d" time="0" condition="%s">Conditional</animation>' % (by, _eq('p.up', up))
                                                              for up, by in (('24', 24), ('all', 150))), words)
    out += _pic(97, 882, 644, 120, 'p2p_sw_ring.png', BLUE, 'Control.HasFocus(%d)' % SWITCH)
    out += _pic(103, 888, 632, 108, 'p2p_sw.png', RAISED)
    out += _text(135, 888, 400, 108, '[B]P2P[/B]', 'wd_v12_row', WHITE)
    out += _pic(596, 912, 108, 60, 'p2p_tg_on.png', WHITE, _eq('p.switch', 'on'))
    out += _pic(596, 912, 108, 60, 'p2p_tg_off.png', WHITE, _eq('p.switch', 'off'))
    out += _pic(596, 912, 108, 60, 'p2p_tg_off.png', '66FFFFFF', _eq('p.switch', 'grey'))
    out += ('<control type="button" id="%d"><left>103</left><top>888</top><width>632</width><height>108</height><label></label><texturefocus /><texturenofocus />'
            '<onup condition="%s">%d</onup><onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown><onright>%d</onright><enable>!String.IsEqual(Window.Property(p.switch),grey)</enable></control>'
            % (SWITCH, _set('p.port'), PORT, _empty('p.port') + ' + ' + _set('p.ask'), ASK, BACK, SWITCH, BUTTONS[0]))      # nothing stands under it
    return out


def _fact(n, y):
    """One row on the right: a tinted tile with its icon, a title and a grey line."""
    shown = _set('p.r%d' % n)
    out = _pic(MX, y, MW, 144, 'p2p_row.png', CARD, shown)
    for tone, (_, tile, ink) in TONES.items():
        tinted = shown + ' + ' + _eq('p.r%d.tint' % n, tone)
        out += _pic(MX + 36, y + 30, 84, 84, 'p2p_mini.png', tile, tinted)
        out += p.image(MX + 57, y + 51, 42, 42, p.MEDIA + own('p.r%d.icon' % n), ink, _v(tinted))
    # A one-line row is the board's. A grey line that needs two (p2p_view.two_lines) moves both texts up and is drawn by a textbox, which always wraps
    # (the label showed one line, ending in dots).
    one, two = _empty('p.r%d.two' % n), _set('p.r%d.two' % n)
    for shown_as, top in ((one, y + 32), (two, y + 20)):
        out += _text(MX + 148, top, MW - 170, 40, '[B]%s[/B]' % own('p.r%d' % n), 'wd_v12_row', WHITE, shown_as)
    out += _text(MX + 148, y + 76, MW - 170, 66, own('p.r%d.sub' % n), 'wd_body', GREY, one, lines=True)
    out += ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>80</height><font>wd_body</font><textcolor>%s</textcolor>'
            '<label>%s</label>%s</control>' % (MX + 148, y + 62, MW - 170, GREY, own('p.r%d.sub' % n), _v(two)))
    return out


def _about():
    out = ''.join(_fact(n, y) for n, y in ((1, 151), (2, 319), (3, 487)))
    out += _text(MX, 990, MW, 44, own('p.note'), 'wd_body', GREY)
    return '<control type="group">%s%s</control>' % (_v(_eq('p.mode', 'about')), out)


def _vpn():
    """The two address cards, the checks under them, and the one fact row of the unscanned state."""
    out = ''
    for x, key, glyph in ((MX, 'home', 'p2p_i_home.png'), (MX + 536, 'now', 'p2p_i_globe.png')):
        for kind, ink in IP_INK.items():
            shown = _empty('p.%s.k' % key) if kind == 'grey' else _eq('p.%s.k' % key, kind)
            out += _pic(x, 151, 512, 226, 'p2p_ip_%s.png' % kind, WHITE, shown)
            value, size = '[B]%s[/B]' % own('p.%s.value' % key), 'p.%s.size' % key      # too long (p2p_view): smaller words, or an address on two lines
            out += _text(x + 36, 243, 470, 60, value, 'wd_p2p_num', ink, '%s + %s' % (shown, _empty(size)))
            out += _text(x + 36, 243, 470, 60, value, 'wd_v12_opt', ink, '%s + %s' % (shown, _eq(size, 'small')))
            out += ('<control type="textbox"><left>%d</left><top>238</top><width>470</width><height>70</height><font>wd_button</font><textcolor>%s</textcolor>'
                    '<label>%s</label>%s</control>' % (x + 36, ink, value, _v('%s + %s' % (shown, _eq(size, 'address')))))
        out += p.image(x + 36, 194, 28, 28, p.MEDIA + glyph, GREY)
        out += _text(x + 78, 189, 420, 38, own('p.%s.label' % key), 'wd_body', GREY)
        for font, condition in (('wd_body', _empty('p.%s.subsize' % key)), ('wd_caption', _set('p.%s.subsize' % key))):
            out += _text(x + 36, 308, 460, 38, own('p.%s.sub' % key), font, GREY, condition)
    three, two = ((812, 336), (1168, 336), (1524, 336)), ((812, 515), (1345, 515))
    for places, picture, count in ((three, 'p2p_chip3.png', _set('p.c3')), (two, 'p2p_chip2.png', _empty('p.c3'))):
        for n, (x, w) in enumerate(places, 1):
            for kind, mark, tone in (('ok', '\u2713', 'ok'), ('bad', '\u00d7', 'bad'), ('unk', '?', 'amber')):
                shown = '%s + %s' % (count, _eq('p.c%d.k' % n, kind))
                out += _pic(x, 402, w, 70, picture, TONES[tone][1], shown)
                for font, size in (('wd_button', _empty('p.c%d.small' % n)), ('wd_v12_small', _set('p.c%d.small' % n))):
                    out += _text(x, 402, w, 70, '[B]%s %s[/B]' % (mark, own('p.c%d' % n)), font, TONES[tone][2], '%s + %s' % (shown, size), align='center')
    out += _fact(1, 401)
    return '<control type="group">%s%s</control>' % (_v(_eq('p.mode', 'vpn')), out)


# Where the buttons sit by the number of list rows: they end at the card's bottom (the board's margin-top:auto).
DOWN = (378, 269, 180, 90, 0)
BIG_Y, LIST_Y, ROW = 525, 674, 90


def _buttons():
    """One big main button, the other actions as one list under it (settings-18). Placed for four list rows and moved down when there are fewer."""
    out = ''
    for rows in (1, 2, 3, 4):
        exact = _set('p.b%d' % (rows + 1)) + ('' if rows == 4 else ' + ' + _empty('p.b%d' % (rows + 2)))
        out += _pic(MX, LIST_Y, MW, rows * ROW, 'p2p_list%d.png' % rows, CARD, exact)
    out += _pic(MX, BIG_Y, MW, 129, 'p2p_big.png', WHITE, _set('p.b1'))
    out += _pic(MX - 6, BIG_Y - 6, MW + 12, 141, 'p2p_big_ring.png', BLUE, '%s + Control.HasFocus(%d)' % (_set('p.b1'), BUTTONS[0]))
    out += _text(MX, BIG_Y, MW, 129, '[B]%s[/B]' % own('p.b1'), 'wd_heading', BLACK, _set('p.b1'), align='center')
    for n, ident in enumerate(BUTTONS):
        y, h = (BIG_Y, 129) if not n else (LIST_Y + (n - 1) * ROW, ROW)
        shown = _set('p.b%d' % (n + 1))
        if n:
            out += _pic(MX - 6, y - 6, MW + 12, h + 12, 'p2p_line_ring.png', BLUE, '%s + Control.HasFocus(%d)' % (shown, ident))
            if n > 1:
                out += _pic(MX, y, MW, 2, 'white.png', RAISED, shown)
            out += _text(MX + 36, y, MW - 120, h, own('p.b%d' % (n + 1)), 'wd_v12_row', WHITE, shown)
            out += p.image(MX + MW - 66, y + (h - 30) // 2, 30, 30, p.MEDIA + 'p2p_i_next.png', GREY, _v(shown))
        up = BUTTONS[n - 1] if n else BACK
        down = BUTTONS[n + 1] if n + 1 < len(BUTTONS) else ident
        out += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
                '<onup>%d</onup><ondown>%d</ondown>%s%s</control>' % (ident, MX, y, MW, h, up, down, _arrow('left', ('!' + _eq('p.switch', 'grey'), SWITCH), ('', BACK)), _v(shown)))
    moves = ''
    for rows, by in enumerate(DOWN):
        if by:
            shown = _set('p.b%d' % (rows + 1)) + ' + ' if rows else ''
            moves += '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s%s">Conditional</animation>' % (by, shown, _empty('p.b%d' % (rows + 2)))
    return '<control type="group">%s%s</control>' % (moves, out)


def xml():
    body = p.image(0, 0, 1920, 1440, p.MEDIA + 'white.png', p.BG)
    body += _text(172, 30, 1500, 108, own('p.title'), 'wd_v12_page', WHITE)
    body += _status() + _ask() + _port() + _about() + _vpn() + _buttons()
    body += p.nav_button(BACK, 60, 30, 'chevron-left.png', [('', 'Close')],
                         _arrow('down', (_set('p.ask'), ASK), (_set('p.port'), PORT), ('!' + _eq('p.switch', 'grey'), SWITCH), ('', BUTTONS[0])))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, P2P page, desktop -->\n<window type="dialog"><defaultcontrol always="false">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><controls>%s</controls></window>\n') % (p.MARKER, SWITCH, body)


def install(skin):
    target = Path(skin) / '1080i'
    if not target.is_dir():
        raise ValueError('Stage the generated application skin first')
    media = Path(skin) / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    done = []
    fonts = target / 'Font.xml'
    missing = [font for font in FONTS if '<name>%s</name>' % font[0] not in fonts.read_text(encoding='utf-8')] if fonts.is_file() else []
    if missing:
        import column
        column.add_fonts(fonts, missing)
        done.append('Font.xml')
    for name, draw in PICTURES.items():
        data = draw()
        if not (media / name).is_file() or (media / name).read_bytes() != data:
            (media / name).write_bytes(data)
    (target / NAME).write_text(xml(), encoding='utf-8', newline='\n')
    import portpad
    return done + [NAME] + portpad.install(skin)
