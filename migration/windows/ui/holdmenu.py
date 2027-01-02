"""Windows-only: the hold menu, our own card in place of Kodi's plain context menu (Version 1.2 board 40 Design/Boards/v1.2/popups-01-hold-menu-mockups.html,
approved by the owner 2026-12-23).

IOSHoldMenu.xml, opened by hold_menu.pick (shared bootstrap lib), which sets the window properties and reads the press:
  hm.title, hm.sub          the card's two lines (Show name S1 E3 / Downloading · 42%)
  hm.count                  how many choices (1-5); the card is as tall as its rows and stays in the middle of the screen
  hm.label.N, hm.glyph.N    choice N (0-4): its words and its glyph (a path); hm.red.N = 1 draws it red (Cancel ...)
Choices are 9711-9715, top to bottom; Close is 9720 + count (one Close per card height, so it always sits under the last choice).
Focus order: the choices top to bottom, then Close, then round again. Back closes, like Close.

Sizes are the board's CSS x 2 (its frame is 960 px for 1920): the card 480 wide, corner 22, a 1 px edge, 20 in; rows 44 tall, corner 12, 8 apart,
glyphs 22 wide in blue, words 15 px; the focused row blue with a 2 px white ring; Close an outline, 46 tall with its edge and the same 8 px down (the
board's 8 and 6 px margins collapse into one). The pick list (picklist.py)
uses the same parts. The corners are their own textures (TEXTURES), so no corner is stretched.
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
import addonshome as home

NAME = 'IOSHoldMenu.xml'
W, H = home.W, home.H
MAX = 5
ROW0, CLOSE0 = 9711, 9720
CARD, GREY, BLUE, RED, LINE, EDGE, SUB = 'FF1C1C1E', 'FF2C2C2E', 'FF0A84FF', 'FFFF453A', 'FF3A3A3C', 'FF2C2C2E', 'FF8E8E93'
CW, PAD, ROW_H, GAP, CLOSE_GAP = 964, 42, 88, 16, 0     # PAD: 20 px in and the 1 px edge
CLOSE_H = 92                          # Close: the row and its own 1 px edge
CX = (W - CW) // 2
RW = CW - 2 * PAD
CARD_R, ROW_R, RING = 44, 24, 4
GLYPH, TICK = 72, 88                  # icon boxes: the glyph ~28 px and the tick ~36 px tall (the board's 15 and 18 px)
TITLE_FONT, ROW_FONT, SUB_FONT, SMALL_FONT = 'wd_v12_title', 'wd_v12_row', 'wd_body', 'wd_v12_small'
TITLE_Y, TITLE_H, SUB_Y, SUB_H, ROWS_Y = 42, 56, 101, 38, 166
DIM = 'C7000000'                      # the boards draw the page behind a card at 22 %
TEXTURES = {'pop_card.png': lambda: p.rounded(120, 120, CARD_R), 'pop_edge.png': lambda: p.outline(120, 120, CARD_R, 2),
            'pop_row.png': lambda: p.rounded(64, 64, ROW_R), 'pop_ring.png': lambda: p.outline(72, 72, ROW_R + RING, RING),
            'pop_close.png': lambda: p.outline(64, 64, ROW_R, 2), 'pop_bar.png': lambda: p.rounded(10, 10, 5)}
PROP = lambda key: '$INFO[Window().Property(%s)]' % key
COUNT = 'Window().Property(hm.count)'
IS_COUNT = lambda n: 'String.IsEqual(%s,%d)' % (COUNT, n)
V = lambda cond: '<visible>%s</visible>' % cond


def tex(name, x, y, w, h, colour, radius, extra=''):
    return p.surface(x, y, w, h, name, colour, radius, extra)


def card(x, y, w, h, extra=''):
    """The card: the fill and its 1 px edge."""
    return tex('pop_card.png', x, y, w, h, CARD, CARD_R, extra) + tex('pop_edge.png', x, y, w, h, EDGE, CARD_R, extra)


def row_fill(x, y, w, h, focused, extra=''):
    """A choice's box: grey, or blue with the white ring when focused."""
    if focused:
        return (tex('pop_ring.png', x - RING, y - RING, w + 2 * RING, h + 2 * RING, 'FFFFFFFF', ROW_R + RING, extra) +
                tex('pop_row.png', x, y, w, h, BLUE, ROW_R, extra))
    return tex('pop_row.png', x, y, w, h, GREY, ROW_R, extra)


def close_button(ident, x, y, w, moves, shown):
    focus = 'Control.HasFocus(%d)' % ident
    return (row_fill(x, y, w, CLOSE_H, True, V(shown + ' + ' + focus)) +
            tex('pop_close.png', x, y, w, CLOSE_H, LINE, ROW_R, V(shown + ' + !' + focus)) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s%s</control>' % (ident, x, y, w, CLOSE_H, moves, V(shown)) +
            p.label(x, y, w, CLOSE_H, '[B]Close[/B]', ROW_FONT, 'FFFFFFFF', 'center', '<aligny>center</aligny><scroll>false</scroll>' + V(shown)))


def card_h(count):
    return ROWS_Y + count * (ROW_H + GAP) + CLOSE_GAP + CLOSE_H + PAD


TOP = (H - card_h(MAX)) // 2            # the tallest card's top; a shorter card slides down to stay in the middle


def slide(count):
    return (card_h(MAX) - card_h(count)) // 2


def row_y(n):
    return TOP + ROWS_Y + n * (ROW_H + GAP)


def close_id(count):
    return CLOSE0 + count


def _row(n):
    ident, y, x = ROW0 + n, row_y(n), CX + PAD
    shown = '!String.IsEmpty(Window().Property(hm.label.%d))' % n
    red = 'String.IsEqual(Window().Property(hm.red.%d),1)' % n
    focus = 'Control.HasFocus(%d)' % ident
    down = '<ondown condition="%s">%d</ondown>' % (IS_COUNT(n + 1), close_id(n + 1)) + ('<ondown>%d</ondown>' % (ident + 1) if n + 1 < MAX else '')
    up = ('<onup>%d</onup>' % (ident - 1) if n else ''.join('<onup condition="%s">%d</onup>' % (IS_COUNT(c), close_id(c)) for c in range(1, MAX + 1)))
    out = row_fill(x, y, RW, ROW_H, True, V(shown + ' + ' + focus)) + row_fill(x, y, RW, ROW_H, False, V(shown + ' + !' + focus))
    out += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s%s%s</control>' % (ident, x, y, RW, ROW_H, up, down, V(shown)))
    # The board's glyph: 15 px, centred in a 22 px column 16 in (x 2). The skin's icon images are 128 px with the glyph ~50 px in the middle,
    # so a GLYPH box shows it ~28 px tall.
    gx, gy, g = x + 54 - GLYPH // 2, y + (ROW_H - GLYPH) // 2, GLYPH
    for ink, cond in (('FFFFFFFF', focus), (BLUE, '!%s + !%s' % (focus, red)), (RED, '!%s + %s' % (focus, red))):
        out += p.icon(gx, gy, g, PROP('hm.glyph.%d' % n), ink, V('%s + %s' % (shown, cond)))
    for ink, cond in (('FFFFFFFF', '[%s | !%s]' % (focus, red)), (RED, '!%s + %s' % (focus, red))):
        out += p.label(x + 102, y, RW - 130, ROW_H, '[B]%s[/B]' % PROP('hm.label.%d' % n), ROW_FONT, ink, 'left',
                       '<aligny>center</aligny><scroll>false</scroll>' + V(shown + ' + ' + cond))
    return out


def _close(count):
    ident = close_id(count)
    y = row_y(count) + CLOSE_GAP
    return close_button(ident, CX + PAD, y, RW, '<onup>%d</onup><ondown>%d</ondown>' % (ROW0 + count - 1, ROW0), IS_COUNT(count))


def page():
    cards = ''.join(card(CX, TOP, CW, card_h(c), V(IS_COUNT(c))) for c in range(1, MAX + 1))
    head = (p.label(CX + PAD, TOP + TITLE_Y, RW, TITLE_H, '[B]%s[/B]' % PROP('hm.title'), TITLE_FONT, p.WHITE, 'center', '<aligny>center</aligny><scroll>false</scroll>') +
            p.label(CX + PAD, TOP + SUB_Y, RW, SUB_H, PROP('hm.sub'), SUB_FONT, SUB, 'center', '<aligny>center</aligny><scroll>false</scroll>'))
    body = cards + head + ''.join(_row(n) for n in range(MAX)) + ''.join(_close(c) for c in range(1, MAX + 1))
    moves = ''.join('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (slide(c), IS_COUNT(c))
                    for c in range(1, MAX) if slide(c))
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', DIM)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows hold menu (Version 1.2 board popups-01) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>3</zorder>'
            '<animation effect="fade" start="0" end="100" time="120">WindowOpen</animation><controls>%s<control type="group">%s%s</control></controls></window>\n'
            % (ROW0, dim, moves, body))


def install_textures(skin):
    """The cards' corner textures, written once into the skin's media folder."""
    media = Path(skin) / 'extras' / 'portrait'
    done = []
    for name, draw in TEXTURES.items():
        target = media / name
        if not target.is_file():
            media.mkdir(parents=True, exist_ok=True)
            target.write_bytes(draw())
            done.append(name)
    return done


def install(skin):
    done = install_textures(skin)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return done
    target.write_text(text, encoding='utf-8')
    return done + [NAME]
