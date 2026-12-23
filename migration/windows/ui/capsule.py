"""Windows-only: the boards' capsule buttons, drawn the way Kodi keeps them round (Version 1.2, Advisor 2026-12-23 after Sir's beta 1 check).

A pill drawn with a texture of another size and border 0 was stretched into an oval (Sir: "a pale blue oval"). Here every pill uses pill_<height>.png, a capsule
exactly as tall as the pill, with a border of half its height, so its ends are half circles at any width. install() writes the pill_<height>.png files the
Windows windows ask for and the shared skin does not already have (the shared portrait.CAPSULES list is left alone, so the phone is unchanged).

focus_ring() is the boards' focus on a button: a black gap, then the blue ring (box-shadow 0 0 0 2px #000, 0 0 0 4px blue; 2 px on the boards is 6 here).
"""
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import portrait as p

BLUE = 'FF0A84FF'
GAP = 6                     # the black gap, then the same again of blue
GREY = 'FF2C2C2E'           # the boards' grey button (.g, .bt, .act2)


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
