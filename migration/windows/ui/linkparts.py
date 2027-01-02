"""Pieces the three link pages of Version 1.5 share (savedlinkspage.py, hostedpage.py, linkhistorypage.py): their boards are 960x540 and drawn here at twice that size.
The pictures are made from the boards' CSS (cards, pills, the left card's fade); conditions and labels are p2ppage.py's."""
import math
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import focusring
from p2ppage import _empty, _eq, _pic, _set, _text, _v, own      # noqa: F401 - the pages use them through this module

BG, CARD, RAISED, LINE = 'FF000000', 'FF1C1C1E', 'FF2C2C2E', 'FF2A2A2C'
WHITE, BLACK = 'FFFFFFFF', 'FF000000'
GREY, SOFT, PALE, DIM = 'FF8E8E93', 'FFA1A1A6', 'FFC7C7CC', 'FF636366'
GREEN, AMBER, RED, BLUE, SKY = 'FF30D158', 'FFFF9F0A', 'FFFF453A', 'FF0A84FF', 'FF4FA8FF'
# name, file, size: the sizes are the boards' at twice their size
FONTS = (('wd_l_num', 'Inter-Bold.ttf', '80'), ('wd_v12_page', 'Inter-Bold.ttf', '56'), ('wd_tab', 'Inter-Bold.ttf', '38'), ('wd_action', 'Inter-Bold.ttf', '32'),
         ('wd_v12_row', 'Inter-Bold.ttf', '30'), ('wd_v12_text', 'Inter-Regular.ttf', '28'), ('wd_s_label', 'Inter-Bold.ttf', '28'), ('wd_pe_bio', 'Inter-Regular.ttf', '27'),
         ('wd_body', 'Inter-Regular.ttf', '26'), ('wd_button', 'Inter-Bold.ttf', '26'), ('wd_v12_small', 'Inter-Regular.ttf', '24'))


def white(alpha):
    return 255, 255, 255, int(round(255 * min(max(alpha, 0), 1)))


def rounded(w, h, r):
    return lambda: p._draw_png(w, h, lambda x, y: white(p.coverage(x, y, w, h, r)))


def bordered(w, h, r, stroke):
    """Only the edge of a rounded rectangle."""
    return lambda: p._draw_png(w, h, lambda x, y: white(p.coverage(x, y, w, h, r) - p.coverage(x, y, w, h, r, stroke)))


def circle(size):
    return rounded(size, size, size / 2.0)


def hero(tint, width, height):
    """The boards' .hero: linear-gradient(170deg, tint, #1c1c1e 60%), corner 48. Drawn at half size (a smooth fade, scaled up without loss)."""
    top = tuple(int(tint[i:i + 2], 16) for i in (0, 2, 4))
    base, w, h, r = (0x1C, 0x1C, 0x1E), width // 2, height // 2, 24
    sin, cos = math.sin(math.radians(170)), math.cos(math.radians(170))
    length = abs(w * sin) + abs(h * cos)

    def pixel(x, y):
        along = ((x + .5 - w / 2.0) * sin - (y + .5 - h / 2.0) * cos) / length + .5
        mix = min(max(along / .60, 0), 1)
        return tuple(int(round(a + (b - a) * mix)) for a, b in zip(top, base)) + (int(round(255 * p.coverage(x, y, w, h, r))),)
    return lambda: p._draw_png(w, h, pixel)


def line_icon(paths, stroke=2.0):
    def draw():
        import addonbrowse as ab
        return ab.line_icon(paths, 96, stroke)
    return draw


def box(x, y, w, h, name, color, radius, condition=''):
    """A card or pill: the picture `name` (a rounded rectangle of this corner) stretched without bending its corners."""
    return p.surface(x, y, w, h, name, color, radius, _v(condition))


def button(ident, x, y, w, h, radius, condition='', up=0, down=0, left=0, right=0, moves=()):
    """An unseen button over what is drawn, with the white ring outside it. `moves`: (direction, target, condition) tried before the plain ones."""
    arrows = ''.join('<on%s condition="%s">%d</on%s>' % (way, when, target, way) for way, target, when in moves)
    arrows += ''.join('<on%s>%d</on%s>' % (way, target or ident, way) for way, target in (('up', up), ('down', down), ('left', left), ('right', right)))
    out = ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s%s</control>'
           % (ident, x, y, w, h, arrows, _v(condition)))
    ring = focusring.image(x, y, w, h, radius, ident, True)
    if condition:
        ring = ring.replace('</visible>', '</visible><visible>%s</visible>' % condition, 1)
    return out + ring


def page(name, default, body, back_down):
    """The window: black, the content, the Back arrow."""
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', BG) + body
    body += p.nav_button(9001, 60, 30, 'chevron-left.png', [('', 'Close')], back_down)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, %s, desktop -->\n<window type="dialog"><defaultcontrol always="false">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><controls>%s</controls></window>\n') % (p.MARKER, name, default, body)


def place(skin, pages, pictures, fonts=FONTS):
    """Write the pages, the pictures they name and any font that is not there yet. -> the names of what was written."""
    target = Path(skin) / '1080i'
    if not target.is_dir():
        raise ValueError('Stage the generated application skin first')
    media = Path(skin) / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    done = []
    font_file = target / 'Font.xml'
    missing = [font for font in fonts if '<name>%s</name>' % font[0] not in font_file.read_text(encoding='utf-8')] if font_file.is_file() else []
    if missing:
        import column
        column.add_fonts(font_file, missing)
        done.append('Font.xml')
    for name, draw in pictures.items():
        data = draw()
        if not (media / name).is_file() or (media / name).read_bytes() != data:
            (media / name).write_bytes(data)
    for name, xml in pages.items():
        (target / name).write_text(xml, encoding='utf-8', newline='\n')
        done.append(name)
    return done
