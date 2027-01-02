"""Windows-only Add-ons home (IOSAddonsHome.xml), Version 1.2 Set 1 board 1 (40 Design/Boards/v1.2/addons-01-home-mockups.html, approved by the owner 2026-12-22).

The page Settings > Add-ons opens. A Back button and the title on one line, then two cards side by side: ON THIS DEVICE (My add-ons, Available updates, Running) and
GET MORE (Install from repository, Install from zip file, Search). Every row has a coloured tile with a white glyph, its name, one grey line with a count, and a chevron;
Available updates also shows a blue number while something is waiting. Rows never move or disappear, so the remote always finds them.

The board is drawn at one third of 1920 x 1080; every size here is the board's times three. addons_home.py (Windows bootstrap) opens the window and fills its properties:
ah.installed, ah.updates (the count, '' when none), ah.updates.line, ah.running, ah.repos. Focus starts on My add-ons; Up from a top row goes to Back, Left and Right move between
the two cards row by row, Down from Back goes to My add-ons.
"""
from pathlib import Path
import sys
import xml.sax.saxutils as sx
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import capsule

NAME = 'IOSAddonsHome.xml'
W, H = 1920, 1080
M = 78                                  # board: 26 at one third
COL_GAP = 42                            # board: 14
COL_W = (W - 2 * M - COL_GAP) // 2      # 861
TOP = 156                               # board: the cards start at 52
HEAD_H = 54                             # board: the grey heading is 18 high
ROW_H = 138                             # board: tall rows are 46
TILE = 84                               # board: 28, corner 7
PAD = 30                                # board: 10
TEXT_X = PAD + TILE + PAD
CARD_R = 26                             # the corner of round_s.png as the other Windows pages draw it
RING = 6                                # board: a 2 px blue inset ring
BACK = 9001
BLUE = 'FF0A84FF'
FOCUS_FILL = 'FF242426'
BOOT = 'RunScript(service.kodi.ios.bootstrap,%s)'
BROWSE = 'ActivateWindow(addonbrowser,%s,return)'
WIN = 'RunScript(service.kodi.windows.bootstrap,%s)'   # the Windows add-on pages (Version 1.2)


def prop(key):
    return '$INFO[Window().Property(ah.%s)]' % key


# (id, name, grey line, action, glyph, tint) per card, top to bottom. The tints are the board's.
DEVICE = [
    (9711, 'My add-ons', prop('installed'), WIN % 'addons_list', 'puzzle-piece.png', 'FF5E5CE6'),
    (9712, 'Available updates', prop('updates.line'), BROWSE % 'addons://outdated/', 'arrows-rotate.png', 'FF0A84FF'),
    (9713, 'Running', prop('running'), BROWSE % 'addons://running/', 'heart-pulse.png', 'FF30A14E'),
]
MORE = [
    (9721, 'Install from repository', prop('repos'), BROWSE % 'addons://repos/', 'layer-group.png', 'FF40A9C8'),
    (9722, 'Install from zip file', 'Add-ons you downloaded yourself', WIN % 'addons_zip', 'file-zipper.png', 'FFE08A00'),
    (9723, 'Search', 'Find an add-on by name', WIN % 'addons_list,search', 'magnifying-glass.png', 'FF636366'),
]
CARDS = (('On this device', DEVICE), ('Get more', MORE))
IDS = [r[0] for r in DEVICE + MORE]
FIRST = DEVICE[0][0]


def moves():
    """Each row's (up, down, left, right). Up from a top row is Back; Down on a bottom row and the outer sides stay put."""
    out = {}
    for c, (_, rows) in enumerate(CARDS):
        other = CARDS[1 - c][1]
        for i, r in enumerate(rows):
            up = rows[i - 1][0] if i else BACK
            down = rows[i + 1][0] if i + 1 < len(rows) else r[0]
            side = other[min(i, len(other) - 1)][0]
            out[r[0]] = (up, down, side if c == 1 else r[0], side if c == 0 else r[0])
    return out


def _row(spec, y, edge, move):
    import addonparts as ap
    ident, name, line, action, glyph, tint = spec
    up, down, left, right = move
    focus = 'Control.HasFocus(%d)' % ident
    out = ('<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
           '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><onclick>%s</onclick></control>'
           % (ident, y, COL_W, ROW_H, up, down, left, right, sx.escape(action)))
    # the board's focus: a blue ring inside the row, round where the card is, and a lighter fill
    out += ap.ring(edge, 0, y, COL_W, ROW_H, focus)
    if edge != 'first':
        out += ap.line(PAD, y, COL_W - 2 * PAD, '!' + focus)
    out += ap.tile(PAD, y + (ROW_H - TILE) // 2, glyph, tint)
    right_edge = COL_W - ap.STATE_RIGHT
    text_w = right_edge - TEXT_X - (54 + PAD if ident == 9712 else 0)
    out += p.label(TEXT_X, y + 23, text_w, 48, '[B]%s[/B]' % name, capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(TEXT_X, y + 74, text_w, 42, line, ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>')
    if ident == 9712:
        has = '<visible>!String.IsEmpty(Window().Property(ah.updates))</visible>'
        bx, by = right_edge - 54, y + (ROW_H - 54) // 2           # .badge: 18 px, a circle
        out += capsule.pill(bx, by, 54, 54, BLUE, has)
        out += p.label(bx, by, 54, 54, '[B]%s[/B]' % prop('updates'), 'wd_v12_row', p.WHITE, 'center', has)
    return out + ap.chevron(COL_W, ROW_H, y=y)


def _card(x, heading, rows, move):
    import addonparts as ap
    out = ap.heading(x, TOP, COL_W, heading.upper())
    inner = ap.card(0, 0, COL_W, ROW_H * len(rows))
    for i, spec in enumerate(rows):
        inner += _row(spec, i * ROW_H, 'first' if i == 0 else 'last' if i == len(rows) - 1 else 'mid', move[spec[0]])
    return out + '<control type="group"><left>%d</left><top>%d</top>%s</control>' % (x, TOP + HEAD_H, inner)


def back(down=None, right=BACK, extra='', x=M):
    """The board's Back: a chevron at the top left; focused it gets the blue ring and the lighter fill (screen 2). Down goes to My add-ons here; the other add-on
    pages pass their own first control (down and right may be a number or ready-made XML moves)."""
    down = FIRST if down is None else down
    size, y = 78, 36
    focus = '<visible>Control.HasFocus(%d)</visible>' % BACK
    return (capsule.pill(x, y, size, size, BLUE, focus) +
            capsule.pill(x + RING, y + RING, size - 2 * RING, size - 2 * RING, FOCUS_FILL, focus) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<onup>%d</onup>%s<onleft>%d</onleft>%s%s</control>' % (BACK, x, y, size, size, BACK, _move('ondown', down), BACK, _move('onright', right), extra) +
            p.icon(x + 19, y + 19, 40, 'chevron-left.png', p.ACCENT))


def _move(tag, target):
    return '<%s>%d</%s>' % (tag, target, tag) if isinstance(target, int) else target


def title(text):
    return p.label(M + 78 + 30, 36, 1100, 78, '[B]%s[/B]' % text, 'wd_s_title', p.WHITE, 'left', '<aligny>center</aligny>')


def page():
    import addonparts as ap                 # here, not above: setpage.py (which it uses) imports this module
    move = moves()
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    body += ap.back(FIRST, BACK) + ap.title('Add-ons')
    body += _card(M, CARDS[0][0], CARDS[0][1], move) + _card(M + COL_W + COL_GAP, CARDS[1][0], CARDS[1][1], move)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: Add-ons home, desktop (Version 1.2 board 1) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (FIRST, body))


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
