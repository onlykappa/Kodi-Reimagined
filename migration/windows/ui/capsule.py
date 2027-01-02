"""Windows-only: the boards' capsule buttons, drawn the way Kodi keeps them round (Version 1.2, Advisor 2026-12-23 after Sir's beta 1 check).

A pill drawn with a texture of another size and border 0 was stretched into an oval (Sir: "a pale blue oval"). Here every pill uses pill_<height>.png, a capsule
exactly as tall as the pill, with a border of half its height, so its ends are half circles at any width. install() writes the pill_<height>.png files the
Windows windows ask for and the shared skin does not already have (the shared portrait.CAPSULES list is left alone, so the phone is unchanged).

focus_ring() is the boards' focus on a button: a black gap, then the blue ring (box-shadow 0 0 0 2px #000, 0 0 0 4px blue; 2 px on the boards is 6 here).
"""
from pathlib import Path
import re
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p

BLUE = 'FF0A84FF'
GAP = 6                     # the black gap, then the same again of blue
GREY = 'FF2C2C2E'           # the boards' grey button (.g, .bt, .act2)
# Button sweep (Advisor 2026-12-23, after beta 1). The boards are 640 x 360 windows, three times smaller than the screen:
BT_H = 90                   # .bt and .wbtn: 30 px tall, radius 15
ACT_H = 72                  # .act2 (add-on settings): 24 px, radius 12
WP_H = 84                   # .wp and the small .bt of board 7: 28 px
FONT = 'wd_heading'         # Inter Bold 34: the boards' 11.5 px bold labels (wd_button, 26, read small and thin beside them)
NAME_FONT = 'wd_v12_name'      # Advisor (b): the boards' text is 11 px x 3: row names Inter Bold 33
BODY_FONT = 'wd_v12_body'      # and body text, descriptions and values Inter Regular 33 (wd_body 26 and wd_button 26 read small beside the boards)
STACK = 24                  # .wbtn margin-top 8 and the .btns gap 8
PAD = 48                    # .pop padding 16


def texture(h):
    return 'pill_%d.png' % h


def pill(x, y, w, h, fill, extra=''):
    """A capsule h tall: texture pill_<h>.png, border h/2."""
    return p.surface(x, y, w, h, texture(h), fill, h // 2, extra)


def focus_ring(ident, x, y, w, h):
    """Black gap and blue ring around the button at (x, y, w, h), shown while it has focus."""
    v = '<visible>Control.HasFocus(%d)</visible>' % ident
    return (pill(x - 2 * GAP, y - 2 * GAP, w + 4 * GAP, h + 4 * GAP, BLUE, v) +
            pill(x - GAP, y - GAP, w + 2 * GAP, h + 2 * GAP, 'FF000000', v))


def button(ident, x, y, w, h, fill, extra=''):
    """The ring and the capsule of a button (the caller adds the button control and its label)."""
    return focus_ring(ident, x, y, w, h) + pill(x, y, w, h, fill, extra)


def words(x, y, w, h, text, ink, extra=''):
    """A button's label: bold, centred both ways, never scrolled."""
    return p.label(x, y, w, h, '[B]%s[/B]' % text, FONT, ink, 'center', '<scroll>false</scroll>' + extra)


def split(width, count, gap=STACK):
    """Lefts and width of count equal buttons across width (the boards' flex:1 rows)."""
    w = (width - gap * (count - 1)) // count
    return [i * (w + gap) for i in range(count)], w


PILL = re.compile(r'pill_(\d+)\.png')


def install(skin):
    """Write every pill_<height>.png the skin's windows name and the skin does not have yet."""
    media = Path(skin) / 'extras' / 'portrait'
    wanted = set()
    for page in (Path(skin) / '1080i').glob('*.xml'):
        wanted.update(int(n) for n in PILL.findall(page.read_text(encoding='utf-8', errors='ignore')))
    done = []
    for h in sorted(wanted):
        target = media / texture(h)
        if target.is_file() or h < 2:
            continue
        media.mkdir(parents=True, exist_ok=True)
        target.write_bytes(p.rounded(h, h, h / 2))
        done.append(target.name)
    return done
