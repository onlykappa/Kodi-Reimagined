"""Windows-only pieces the Version 1.2 add-on pages share (boards addons-01, 02, 03, 05, 06, 07 and 08, 40 Design/Boards/v1.2/): Back and the title, the chevron,
the board's text sizes and a list row's card. Board numbers are times three; the settings page (setpage.py) owns the row, ring and hairline drawing.

A list Kodi fills itself (the add-ons browser) or another script fills has no "pos" property on its rows, so place() works out a row's place in its card from Kodi's
own numbers: ListItem.CurrentItem and the container's NumItems. addonshome.py imports this inside its functions: setpage.py imports addonshome.py.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import capsule
import setpage as sp

M = 78                          # .wtop, .wl: 26
TITLE_X = 186                   # .wtop: 26 + the 26 px Back + 10
SUB_FONT = 'wd_v12_tip'         # .wr b small: 9.5 to 10 px
STATE_FONT = 'wd_v12_row'       # .st2, .upt, .up: 10.5 px bold
EMPTY_FONT = 'wd_page'          # .empty b: 16 px bold
PAD = 30                        # .wr padding 10
TILE = 84                       # .wt 28
TEXT_X = PAD + TILE + PAD
CHEVRON = 46                    # the icon has a wide clear margin: at this size its ink is as tall as the board's 15 px one
CHEVRON_X = 60                  # from the row's right edge to the icon's left: the ink's middle sits 37 from the edge
STATE_RIGHT = 74                # a row's words on the right end here (.wr padding 10, the chevron 4.7, gap 10)
GLYPH = 68                      # a tile's glyph (.wt svg: 14 px, and the icons' clear margin)


def back(down, right, extra='', x=M, y=36):
    """The board's Back (a bold blue chevron, the ring round it when focused) in the 78 x 78 box at (x, y)."""
    down = down if not isinstance(down, int) else '<ondown>%d</ondown>' % down
    right = right if not isinstance(right, int) else '<onright>%d</onright>' % right
    return '<control type="group"><top>%d</top>%s</control>' % (y - sp.BACK_Y, sp.back_button(down, right, extra, x))


def title(text, visible=''):
    return p.label(TITLE_X, 36, 1500, 78, '[B]%s[/B]' % text, 'wd_v12_head', p.WHITE, 'left', '<scroll>false</scroll>' + ('<visible>%s</visible>' % visible if visible else ''))


def heading(x, y, w, text, visible=''):
    """.hd: the small grey capitals over a card, 54 tall."""
    return p.label(x + PAD, y, w - PAD, 54, text, 'wd_button', p.GREY, 'left', '<scroll>false</scroll>' + ('<visible>%s</visible>' % visible if visible else ''))


def chevron(w, h, visible='', y=0):
    return p.icon(w - CHEVRON_X, y + (h - CHEVRON) // 2, CHEVRON, 'chevron-right.png', p.GREY, '<visible>%s</visible>' % visible if visible else '')


def tile(x, y, glyph, tint, extra=''):
    gap = (TILE - GLYPH) // 2
    return p.surface(x, y, TILE, TILE, 'tile84.png', tint, 21, extra) + p.icon(x + gap, y + gap, GLYPH, glyph, p.WHITE, extra)


def has_art(info):
    """The add-on has a picture of its own. Kodi names its own DefaultAddon...png for one that has none."""
    return '!String.IsEmpty(%s) + !String.Contains(%s,DefaultAddon)' % (info, info)


def no_art(info):
    return '[String.IsEmpty(%s) | String.Contains(%s,DefaultAddon)]' % (info, info)


def puzzle(x, y, size, info):
    """What stands in for a missing add-on picture: the puzzle piece alone, no square behind it (Sir, 2026-12-23), and nothing while a picture loads."""
    return p.icon(x, y, size, 'puzzle-piece.png', p.WHITE, '<visible>%s</visible>' % no_art(info))


def card(x, y, w, h, extra=''):
    return p.surface(x, y, w, h, 'sp_both.png', p.SURFACE, sp.CARD_R, extra)


def ring(edge, x, y, w, h, cond):
    """The focus of a row that is not in a list: `edge` is its place in the card (first, mid, last, only)."""
    v, png = '<visible>%s</visible>' % cond, sp.EDGE_PNG[edge]
    return (p.surface(x, y, w, h, 'sp_%s.png' % png, sp.BLUE, sp.CARD_R, v) +
            p.surface(x + sp.RING, y + sp.RING, w - 2 * sp.RING, h - 2 * sp.RING, 'spi_%s.png' % png, sp.FOCUS_FILL, sp.CARD_R - sp.RING, v))


def line(x, y, w, cond=''):
    return p.image(x, y, w, sp.HAIR, p.MEDIA + 'white.png', sp.SEP_W, '<visible>%s</visible>' % cond if cond else '')


def place(xml, container, first='Integer.IsEqual(ListItem.CurrentItem,1)', ends=''):
    """Rows without a pos property: the same drawing, told by Kodi's own row number and count."""
    last = 'Integer.IsEqual(ListItem.CurrentItem,Container(%d).NumItems)' % container
    if ends:                                     # the row at the foot of a scrolled card is its end too
        last = '[%s | %s]' % (last, ends)
    for edge, cond in (('first', '[[%s] + !%s]' % (first, last)), ('last', '[%s + ![%s]]' % (last, first)), ('only', '[[%s] + %s]' % (first, last)),
                       ('mid', '![[%s] | %s]' % (first, last))):
        xml = xml.replace(sp.POS(edge), cond)
    return xml


def row(w, h, focused, ident):
    """A list row's own share of the card, the line above it and, only while its list has the focus, the ring (Kodi draws focusedlayout without focus too)."""
    if not focused:
        return sp.card_edge(w, h, p.SURFACE) + sp.hairline(PAD, w - 2 * PAD)
    here = 'Control.HasFocus(%d)' % ident
    return sp.ring(0, 0, w, h, here) + sp.card_edge(w, h, p.SURFACE, '!' + here) + sp.hairline(PAD, w - 2 * PAD, 0, '!' + here)
