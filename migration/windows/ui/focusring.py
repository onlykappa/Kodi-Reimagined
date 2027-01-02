"""Windows-only: the white ring round what the arrows, a remote or the mouse is on (board pages-02-focus-ring, choice A; Sir, 2026-12-27: "lets do white rings, Great work!",
and the Back arrow turns blue inside it).

Two pictures, one per corner radius, so a corner is never stretched: focus_<r>.png is the ring on the inside of the edge (menu tabs, rows, buttons in a list), and
focusout_<r>.png the ring just outside a round button, with the board's thin black gap (4 white, 2 black). install() writes the ones the finished pages name.
"""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import portrait as p

LINE, GAP = 4, 2
OUT = LINE + GAP                    # how far the outside ring stands off the button
WHITE = 'FFFFFFFF'
NAMED = re.compile(r'(focus(?:out)?)_(\d+)\.png')


def picture(radius, outside=False):
    side = 2 * radius + 8           # a middle to stretch between the corners
    half = side / 2.0

    def dot(x, y):
        dx, dy = max(abs(x + .5 - half) - (half - radius), 0), max(abs(y + .5 - half) - (half - radius), 0)
        deep = radius - (dx * dx + dy * dy) ** .5 if dx and dy else radius - max(dx, dy)      # how far inside the edge
        part = lambda edge: min(max(deep - edge + .5, 0), 1)
        white = part(0) - part(LINE)
        black = part(LINE) - part(LINE + GAP) if outside else 0
        return (0, 0, 0, 0) if white + black <= 0 else (int(255 * white / (white + black)),) * 3 + (int(255 * min(white + black, 1)),)
    return p.png(side, side, dot)


def image(x, y, w, h, radius, ident, outside=False, extra=''):
    """The ring of the control `ident`, whose place is x, y, w, h."""
    x, y, w, h = (int(v) for v in (x, y, w, h))
    if outside:
        x, y, w, h, radius = x - OUT, y - OUT, w + 2 * OUT, h + 2 * OUT, radius + OUT
    radius = int(min(radius, w // 2, h // 2))
    return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture border="%d" colordiffuse="%s">%s%s_%d.png</texture>'
            '<visible>Control.HasFocus(%s)</visible>%s</control>' % (x, y, w, h, radius, WHITE, p.MEDIA, 'focusout' if outside else 'focus', radius, ident, extra))


def back(root):
    """The Back arrow of every page: the ring round the arrow, which is blue already while it is chosen (portrait.nav_button). Returns how many it changed."""
    parents, count = {c: q for q in root.iter() for c in q}, 0
    for node in list(root.iter('control')):
        look = (node.findtext('texture') or '')
        only = re.fullmatch(r'Control\.HasFocus\((\d+)\)', (node.findtext('visible') or '').strip())
        if node.get('type') != 'image' or not look.endswith('chevron-left.png') or not only:
            continue
        holder = parents[node]
        button = next((c for c in holder.findall('control') if c.get('id') == only[1] and c.get('type') == 'button'), None)
        if button is None or any('focusout_' in (c.findtext('texture') or '') for c in holder.findall('control')):
            continue
        try:
            x, y, w, h = (float(button.findtext(k)) for k in ('left', 'top', 'width', 'height'))
        except (TypeError, ValueError):
            continue
        holder.insert(0, ET.fromstring(image(x + (w - 84) / 2, y + (h - 84) / 2, 84, 84, 42, only[1], True)))
        count += 1
    return count


def install(skin):
    """Writes the ring pictures the pages name."""
    skin, wanted = Path(skin), set()
    for page in (skin / '1080i').glob('*.xml'):
        wanted.update(NAMED.findall(page.read_text(encoding='utf-8', errors='ignore')))
    for kind, radius in wanted:
        (skin / 'extras/portrait' / ('%s_%s.png' % (kind, radius))).write_bytes(picture(int(radius), kind == 'focusout'))
    return sorted('%s_%s.png' % k for k in wanted)
