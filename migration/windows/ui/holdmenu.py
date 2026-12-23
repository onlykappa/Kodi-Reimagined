"""Windows-only: the hold menu, our own card in place of Kodi's plain context menu (Version 1.2 board 40 Design/Boards/v1.2/popups-01-hold-menu-mockups.html,
approved by the owner 2026-12-23).

IOSHoldMenu.xml, opened by hold_menu.pick (shared bootstrap lib), which sets the window properties and reads the press:
  hm.title, hm.sub          the card's two lines (Show name S1 E3 / Downloading · 42%)
  hm.count                  how many choices (1-5); the card is as tall as its rows and stays in the middle of the screen
  hm.label.N, hm.glyph.N    choice N (0-4): its words and its glyph (a path); hm.red.N = 1 draws it red (Cancel ...)
Choices are 9711-9715, top to bottom; Close is 9720 + count (one Close per card height, so it always sits under the last choice).
Focus order: the choices top to bottom, then Close, then round again. Back closes, like Close.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import addonshome as home
import capsule

NAME = 'IOSHoldMenu.xml'
W, H = home.W, home.H
MAX = 5
ROW0, CLOSE0 = 9711, 9720
CARD, GREY, BLUE, RED, LINE = 'FF1C1C1E', capsule.GREY, 'FF0A84FF', 'FFFF453A', 'FF3A3A3C'
R = home.CARD_R
# The board's card is 480 x 2 wide; 20 x 2 in from its sides; rows 44 x 2 tall, 8 x 2 apart.
CW, PAD, ROW_H, GAP = 960, 40, 88, 16
CX = (W - CW) // 2
RW = CW - 2 * PAD
TITLE_Y, SUB_Y, ROWS_Y = 36, 96, 162
RING = 3
PROP = lambda key: '$INFO[Window().Property(%s)]' % key
COUNT = 'Window().Property(hm.count)'
IS_COUNT = lambda n: 'String.IsEqual(%s,%d)' % (COUNT, n)


def card_h(count):
    return ROWS_Y + (count + 1) * (ROW_H + GAP) - GAP + PAD


TOP = (H - card_h(MAX)) // 2            # the tallest card's top; a shorter card slides down to stay in the middle


def slide(count):
    return (card_h(MAX) - card_h(count)) // 2


def row_y(n):
    return TOP + ROWS_Y + n * (ROW_H + GAP)


def close_id(count):
    return CLOSE0 + count


def _row(n):
    ident, y = ROW0 + n, row_y(n)
    shown = '!String.IsEmpty(Window().Property(hm.label.%d))' % n
    red = 'String.IsEqual(Window().Property(hm.red.%d),1)' % n
    focus = 'Control.HasFocus(%d)' % ident
    v = lambda cond: '<visible>%s</visible>' % cond
    down = '<ondown condition="%s">%d</ondown>' % (IS_COUNT(n + 1), close_id(n + 1)) + ('<ondown>%d</ondown>' % (ident + 1) if n + 1 < MAX else '')
    up = ('<onup>%d</onup>' % (ident - 1) if n else ''.join('<onup condition="%s">%d</onup>' % (IS_COUNT(c), close_id(c)) for c in range(1, MAX + 1)))
    out = p.surface(CX + PAD - RING, y - RING, RW + 2 * RING, ROW_H + 2 * RING, 'round_s.png', 'FFFFFFFF', R // 2 + RING, v(shown + ' + ' + focus))
    out += p.surface(CX + PAD, y, RW, ROW_H, 'round_s.png', BLUE, R // 2, v(shown + ' + ' + focus))
    out += p.surface(CX + PAD, y, RW, ROW_H, 'round_s.png', GREY, R // 2, v(shown + ' + !' + focus))
    out += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s%s%s</control>' % (ident, CX + PAD, y, RW, ROW_H, up, down, v(shown)))
    gy = y + (ROW_H - 32) // 2
    out += p.icon(CX + PAD + 34, gy, 32, PROP('hm.glyph.%d' % n), 'FFFFFFFF', v('%s + [%s | !%s]' % (shown, focus, red)))
    out += p.icon(CX + PAD + 34, gy, 32, PROP('hm.glyph.%d' % n), RED, v('%s + !%s + %s' % (shown, focus, red)))
    for ink, cond in (('FFFFFFFF', '[%s | !%s]' % (focus, red)), (RED, '!%s + %s' % (focus, red))):
        out += p.label(CX + PAD + 100, y, RW - 130, ROW_H, PROP('hm.label.%d' % n), capsule.NAME_FONT, ink, 'left',
                       '<aligny>center</aligny><scroll>false</scroll>' + v(shown + ' + ' + cond))
    return out


def _close(count):
    ident, y = close_id(count), row_y(count)
    v = lambda cond: '<visible>%s</visible>' % cond
    focus = 'Control.HasFocus(%d)' % ident
    shown = IS_COUNT(count)
    out = p.surface(CX + PAD - RING, y - RING, RW + 2 * RING, ROW_H + 2 * RING, 'round_s.png', 'FFFFFFFF', R // 2 + RING, v(shown + ' + ' + focus))
    out += p.surface(CX + PAD, y, RW, ROW_H, 'round_s.png', BLUE, R // 2, v(shown + ' + ' + focus))
    out += p.surface(CX + PAD, y, RW, ROW_H, 'round_s.png', LINE, R // 2, v(shown + ' + !' + focus))          # the board's thin outline
    out += p.surface(CX + PAD + 2, y + 2, RW - 4, ROW_H - 4, 'round_s.png', CARD, R // 2 - 2, v(shown + ' + !' + focus))
    out += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown>%d</ondown>%s</control>' % (ident, CX + PAD, y, RW, ROW_H, ROW0 + count - 1, ROW0, v(shown)))
    out += capsule.words(CX + PAD, y, RW, ROW_H, 'Close', 'FFFFFFFF', v(shown))
    return out


def page():
    cards = ''.join(p.surface(CX, TOP, CW, card_h(c), 'round_s.png', CARD, R, '<visible>%s</visible>' % IS_COUNT(c)) for c in range(1, MAX + 1))
    head = (p.label(CX + PAD, TOP + TITLE_Y, RW, 56, '[B]%s[/B]' % PROP('hm.title'), capsule.NAME_FONT, p.WHITE, 'center', '<aligny>center</aligny><scroll>false</scroll>') +
            p.label(CX + PAD, TOP + SUB_Y, RW, 40, PROP('hm.sub'), 'wd_body', '99EBEBF5', 'center', '<aligny>center</aligny><scroll>false</scroll>'))
    body = cards + head + ''.join(_row(n) for n in range(MAX)) + ''.join(_close(c) for c in range(1, MAX + 1))
    moves = ''.join('<animation effect="slide" start="0,%d" end="0,%d" time="0" condition="%s">Conditional</animation>' % (slide(c), slide(c), IS_COUNT(c))
                    for c in range(1, MAX) if slide(c))
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', 'B3000000')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows hold menu (Version 1.2 board popups-01) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>3</zorder>'
            '<animation effect="fade" start="0" end="100" time="120">WindowOpen</animation><controls>%s<control type="group">%s%s</control></controls></window>\n'
            % (ROW0, dim, moves, body))


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
