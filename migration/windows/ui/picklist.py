"""Windows-only: the pick list, one card for every "choose one" question (Version 1.2 board 40 Design/Boards/v1.2/popups-02-pick-list-mockups.html,
approved by the owner 2026-12-23). It replaces Kodi's plain select box on the Windows paths.

IOSPickList.xml, opened by pick_list.select (shared bootstrap lib), which fills the list and reads the press:
  pl.title          the question (Sort by, Subtitle language ...)
  pl.shape          "<lines>_<shown>": lines 1 when each choice has a grey line under it (screen 2), shown = the rows the card shows (1-6, 1-5 with lines);
                    the card is as tall as its rows and stays in the middle of the screen
  pl.long           1 when there are more choices than rows (screen 3): the list scrolls, with a bar on the right
List items: the label, label2 the grey line, property ticked = 1 for the one in use (a tick on the right).
Ids: the list 9741 (one line) / 9742 (two lines), their bars 9743 / 9744, Close 9760 + the shape's index in SHAPES (one Close per card height,
so it always sits under the rows). Focus starts on the ticked row; Down from the last row and Up from the first reach Close; Back closes.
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
import holdmenu as hm

NAME = 'IOSPickList.xml'
W, H = hm.W, hm.H
LIST, LIST2, BAR, BAR2, CLOSE0 = 9741, 9742, 9743, 9744, 9760
MAX_ROWS = {0: 6, 1: 5}
ROW_H = {0: 88, 1: 122}                 # the board's 44 and 61 px rows
PITCH = {k: v + hm.GAP for k, v in ROW_H.items()}
SHAPES = [(lines, n) for lines in (0, 1) for n in range(1, MAX_ROWS[lines] + 1)]
CW, PAD, CX, RW, RING, V = hm.CW, hm.PAD, hm.CX, hm.RW, hm.RING, hm.V
ROWS_Y = 125                            # the title, 14 px under it on the board
CLOSE_H = hm.CLOSE_H
SHAPE = 'Window().Property(pl.shape)'
IS_SHAPE = lambda lines, n: 'String.IsEqual(%s,%d_%d)' % (SHAPE, lines, n)
IS_LINES = lambda lines: 'String.StartsWith(%s,%d_)' % (SHAPE, lines)
LONG = 'String.IsEqual(Window().Property(pl.long),1)'
TICKED = 'String.IsEqual(ListItem.Property(ticked),1)'


def card_h(lines, n):
    return ROWS_Y + n * PITCH[lines] + hm.CLOSE_GAP + CLOSE_H + PAD


TALLEST = max(card_h(lines, n) for lines, n in SHAPES)
TOP = (H - TALLEST) // 2


def slide(lines, n):
    return (TALLEST - card_h(lines, n)) // 2


def close_id(lines, n):
    return CLOSE0 + SHAPES.index((lines, n))


def _layout(lines, focused):
    """A list draws its focused layout on its current row even while Close has the focus (beta 2: two blue rings at once), so the blue and the ring show only
    while the list itself has the focus; otherwise the row is the plain grey one and the tick is blue."""
    h = ROW_H[lines]
    ident = LIST2 if lines else LIST
    here, away = V('Control.HasFocus(%d)' % ident), V('!Control.HasFocus(%d)' % ident)
    if focused:
        out = hm.row_fill(0, 0, RW, h, True, here) + hm.row_fill(0, 0, RW, h, False, away)
    else:
        out = hm.row_fill(0, 0, RW, h, False)
    words = '<aligny>center</aligny><scroll>%s</scroll>' % ('true' if focused else 'false')     # a choice too long for its row runs along while it is the current one
    if lines:
        out += p.label(32, 21, RW - 120, 46, '[B]$INFO[ListItem.Label][/B]', hm.ROW_FONT, p.WHITE, 'left', words)
        if focused:
            out += (p.label(32, 65, RW - 120, 36, '$INFO[ListItem.Label2]', hm.SMALL_FONT, p.WHITE, 'left', words + here) +
                    p.label(32, 65, RW - 120, 36, '$INFO[ListItem.Label2]', hm.SMALL_FONT, hm.SUB, 'left', words + away))
        else:
            out += p.label(32, 65, RW - 120, 36, '$INFO[ListItem.Label2]', hm.SMALL_FONT, hm.SUB, 'left', words)
    else:
        out += p.label(32, 0, RW - 120, h, '[B]$INFO[ListItem.Label][/B]', hm.ROW_FONT, p.WHITE, 'left', words)
    tick = lambda colour, shown: p.label(RW - 92, 0, 60, h, '[B]\u2713[/B]', 'wd_v12_opt', colour, 'right', '<scroll>false</scroll>' + shown)   # the board's 18 px tick, 16 px in
    if focused:
        out += tick(p.WHITE, V(TICKED + ' + Control.HasFocus(%d)' % ident)) + tick(hm.BLUE, V(TICKED + ' + !Control.HasFocus(%d)' % ident))
    else:
        out += tick(hm.BLUE, V(TICKED))
    tag = 'focusedlayout' if focused else 'itemlayout'
    # The list cuts off what lies outside it, so the row sits RING inside its item: the white ring keeps all four sides.
    return '<%s width="%d" height="%d"><control type="group"><left>%d</left><top>%d</top>%s</control></%s>' % (tag, RW + 2 * RING, PITCH[lines], RING, RING, out, tag)


def _list(lines):
    ident, bar = (LIST2, BAR2) if lines else (LIST, BAR)
    moves = ''.join('<onup condition="%s">%d</onup><ondown condition="%s">%d</ondown>' % (IS_SHAPE(lines, n), close_id(lines, n), IS_SHAPE(lines, n), close_id(lines, n))
                    for n in range(1, MAX_ROWS[lines] + 1))
    v = '<visible>%s</visible>' % IS_LINES(lines)
    height = MAX_ROWS[lines] * PITCH[lines]     # whole rows: Kodi counts the rows of a page by this, and a shorter list scrolled before its last row
    out = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<scrolltime tween="cubic" easing="out">160</scrolltime><pagecontrol>%d</pagecontrol><onright>%d</onright>%s%s%s%s</control>'
           % (ident, CX + PAD - RING, TOP + ROWS_Y - RING, RW + 2 * RING, height, bar, bar, moves, v, _layout(lines, False), _layout(lines, True)))
    out += ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height>'
            '<texturesliderbackground border="5" colordiffuse="%s">%spop_bar.png</texturesliderbackground>'
            '<texturesliderbar border="5" colordiffuse="FF8E8E93">%spop_bar.png</texturesliderbar><texturesliderbarfocus border="5" colordiffuse="%s">%spop_bar.png</texturesliderbarfocus>'
            '<orientation>vertical</orientation><showonepage>false</showonepage><onleft>%d</onleft><visible>%s + %s</visible></control>'
            % (bar, CX + CW - 28, TOP + ROWS_Y, height - hm.GAP, hm.GREY, p.MEDIA, p.MEDIA, hm.BLUE, p.MEDIA, ident,
               IS_LINES(lines), LONG))
    return out


def _close(lines, n):
    target = LIST2 if lines else LIST
    y = TOP + ROWS_Y + n * PITCH[lines] + hm.CLOSE_GAP
    return hm.close_button(close_id(lines, n), CX + PAD, y, RW, '<onup>%d</onup><ondown>%d</ondown>' % (target, target), IS_SHAPE(lines, n))


def page():
    cards = ''.join(hm.card(CX, TOP, CW, card_h(lines, n), V(IS_SHAPE(lines, n))) for lines, n in SHAPES)
    title = p.label(CX + PAD, TOP + hm.TITLE_Y, RW, hm.TITLE_H, '[B]$INFO[Window().Property(pl.title)][/B]', hm.TITLE_FONT, p.WHITE, 'center',
                    '<aligny>center</aligny><scroll>false</scroll>')
    body = cards + title + _list(0) + _list(1) + ''.join(_close(lines, n) for lines, n in SHAPES)
    moves = ''.join('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (slide(*s), IS_SHAPE(*s))
                    for s in SHAPES if slide(*s))
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', hm.DIM)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows pick list (Version 1.2 board popups-02) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>3</zorder>'
            '<animation effect="fade" start="0" end="100" time="120">WindowOpen</animation><controls>%s<control type="group">%s%s</control></controls></window>\n'
            % (LIST, dim, moves, body))


def install(skin):
    done = hm.install_textures(skin)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return done
    target.write_text(text, encoding='utf-8')
    return done + [NAME]
