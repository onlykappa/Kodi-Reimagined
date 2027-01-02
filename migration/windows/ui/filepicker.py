"""Windows-only: the file and folder picker (Version 1.2 board 40 Design/Boards/v1.2/popups-05-picker-mockups.html, approved by the owner 2026-12-23).
It replaces Kodi's browse box on the Windows paths and matches the approved File manager: a page, not a card.

IOSFilePicker.xml, filled by file_picker.browse (shared bootstrap lib):
  pk.title / pk.path   the heading ("Choose a folder") and where you are ("This PC > Videos"), or what it is for on the first screen
  pk.rows              0-5: how tall the list's card is (a longer list scrolls inside 5 rows)
  pk.foot              one (Close) | folder (Use this folder, New folder, Close) | empty (Go back a folder, Close)
  pk.empty             the line shown when there is nothing to pick ("No text files here.")
  list items           Label, Label2 (the grey line), Property(sep) (a line above it), Property(edge) top / bottom / both (the card's round
                       corners on the focused row), Property(dim) (a file of the wrong kind: grey, cannot be picked), Property(more) (a chevron)
Focus starts on the first row (or the first button); Up from the list reaches Back, Down reaches the buttons.
Sizes are the board's CSS x 2: 30 px in from the sides, the title 28 px, the path 13 px, rows 65 px, the card corner 14 px, the buttons
12 px in with 12 px between.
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

NAME = 'IOSFilePicker.xml'
W, H = hm.W, hm.H
BACK, LIST = 9840, 9841
ONE, FOLDER, EMPTY = (9861,), (9871, 9872, 9873), (9881, 9882)
FEET = {'one': (ONE, ('Close',)), 'folder': (FOLDER, ('Use this folder', 'New folder', 'Close')), 'empty': (EMPTY, ('Go back a folder', 'Close'))}
SIDE, TITLE_Y, TITLE_H, PATH_Y, PATH_H, LIST_Y = 60, 58, 56, 136, 32, 196
ROW, MAX_ROWS, CARD_R, PAD = 130, 5, 28, 36
FOOT_Y, FOOT_H, FOOT_GAP = 944, 92, 24
LW = W - 2 * SIDE
BACK_X, BACK_Y, TITLE_X = 44, 58, 112
CARD, SEP, CHEVRON = 'FF1C1C1E', 'FF2C2C2E', 'FF48484A'
TITLE_FONT = 'wd_v12_page'
FOOT = 'Window().Property(pk.foot)'
IS_FOOT = lambda shape: 'String.IsEqual(%s,%s)' % (FOOT, shape)
ROWS = 'Window().Property(pk.rows)'
HAS_ROWS = '[!String.IsEqual(%s,0)]' % ROWS          # bracketed: '!' + this is used below, and Kodi misreads a double "not"
# Where the focused row sits in the visible card: a long folder scrolls, so the place on screen counts, not the item's own edge.
AT_TOP = 'Integer.IsEqual(Container(%d).Position,0)' % LIST
AT_FOOT = '[%s]' % ' | '.join('String.IsEqual(%s,%d) + Integer.IsEqual(Container(%d).Position,%d)' % (ROWS, n, LIST, n - 1) for n in range(1, MAX_ROWS + 1))
PLACES = {'top': '%s + !%s' % (AT_TOP, AT_FOOT), 'bottom': '!%s + %s' % (AT_TOP, AT_FOOT), 'both': '%s + %s' % (AT_TOP, AT_FOOT), 'mid': '!%s + !%s' % (AT_TOP, AT_FOOT)}
V = hm.V


def _corners(w, h, r, top, bottom, stroke=0):
    """A box with round corners only at the top and / or bottom: the focused row at the card's edge (stroke: its white ring)."""
    def cover(x, y, inset=0):
        # The shape is a taller rounded box cut at the square edge; inset shrinks it on all four sides (the ring's inside).
        if inset and not (inset <= x < w - inset and inset <= y < h - inset):
            return 0.0
        if top and bottom:
            return p.coverage(x, y, w, h, r, inset)
        if top:
            return p.coverage(x, y, w, h * 2, r, inset)
        if bottom:
            return p.coverage(x, y + h, w, h * 2, r, inset)
        return 1.0

    def pixel(x, y):
        if stroke:
            return (255, 255, 255, int(255 * max(cover(x, y) - cover(x, y, stroke), 0)))
        return (255, 255, 255, int(255 * cover(x, y)))
    return p.png(w, h, pixel)


TEXTURES = {'pk_card.png': lambda: p.rounded(64, 64, CARD_R)}
for _edge, (_t, _b) in {'top': (True, False), 'bottom': (False, True), 'both': (True, True), 'mid': (False, False)}.items():
    TEXTURES['pk_%s.png' % _edge] = (lambda t=_t, b=_b: _corners(64, 64, CARD_R, t, b))
    TEXTURES['pk_%s_ring.png' % _edge] = (lambda t=_t, b=_b: _corners(64, 64, CARD_R, t, b, hm.RING))


def _layout(focused):
    """Kodi draws a list's focused layout on its current row even while a button or Back has the focus: the blue shows only while the list itself has it."""
    here = 'Control.HasFocus(%d)' % LIST
    out = p.image(PAD, 0, LW - 2 * PAD, 2, p.MEDIA + 'white.png', SEP, V('String.IsEqual(ListItem.Property(sep),1)' + (' + !' + here if focused else '')))
    if focused:
        for edge in ('top', 'bottom', 'both', 'mid'):
            cond = PLACES[edge] + ' + ' + here
            out += (hm.tex('pk_%s.png' % edge, 0, 0, LW, ROW, hm.BLUE, CARD_R, V(cond)) +
                    hm.tex('pk_%s_ring.png' % edge, 0, 0, LW, ROW, 'FFFFFFFF', CARD_R, V(cond)))
    dim = 'String.IsEqual(ListItem.Property(dim),1)'
    looks = [('!' + dim, 'FFFFFFFF', hm.SUB), (dim, '59FFFFFF', '598E8E93')]
    if focused:
        looks = [('!' + dim + ' + ' + here, 'FFFFFFFF', 'FFFFFFFF'), ('!' + dim + ' + !' + here, 'FFFFFFFF', hm.SUB), (dim, '59FFFFFF', '598E8E93')]
    for shown, n_col, g_col in looks:
        two = shown + ' + !String.IsEmpty(ListItem.Label2)'
        one = shown + ' + String.IsEmpty(ListItem.Label2)'
        out += (p.label(PAD, 28, LW - 2 * PAD - 60, 40, '[B]$INFO[ListItem.Label][/B]', hm.ROW_FONT, n_col, 'left', '<scroll>false</scroll>' + V(two)) +
                p.label(PAD, 70, LW - 2 * PAD - 60, 32, '$INFO[ListItem.Label2]', hm.SMALL_FONT, g_col, 'left', '<scroll>false</scroll>' + V(two)) +
                p.label(PAD, 0, LW - 2 * PAD - 60, ROW, '[B]$INFO[ListItem.Label][/B]', hm.ROW_FONT, n_col, 'left', '<scroll>false</scroll>' + V(one)))
    more = 'String.IsEqual(ListItem.Property(more),1)'
    for ink, cond in ((('FFFFFFFF', more + ' + ' + here), (CHEVRON, more + ' + !' + here)) if focused else ((CHEVRON, more),)):     # the board's bold ›, 18 px in
        out += p.label(LW - PAD - 60, 0, 60, ROW, '[B]\u203a[/B]', hm.ROW_FONT, ink, 'right', '<scroll>false</scroll>' + V(cond))
    return out


def _foot(shape):
    ids, words = FEET[shape]
    n = len(ids)
    bw = (LW - (n - 1) * FOOT_GAP) // n
    out = ''
    for k, (ident, word) in enumerate(zip(ids, words)):
        x = SIDE + k * (bw + FOOT_GAP)
        shown = IS_FOOT(shape)
        moves = ('<onup condition="%s">%d</onup><onup condition="!%s">%d</onup>' % (HAS_ROWS, LIST, HAS_ROWS, BACK) +
                 '<onleft>%d</onleft><onright>%d</onright>' % (ids[k - 1] if k else ident, ids[k + 1] if k + 1 < n else ident))
        out += (hm.row_fill(x, FOOT_Y, bw, FOOT_H, True, V(shown + ' + Control.HasFocus(%d)' % ident)) +
                hm.row_fill(x, FOOT_Y, bw, FOOT_H, False, V(shown + ' + !Control.HasFocus(%d)' % ident)) +
                '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
                '%s%s</control>' % (ident, x, FOOT_Y, bw, FOOT_H, moves, V(shown)) +
                p.label(x, FOOT_Y, bw, FOOT_H, '[B]%s[/B]' % word, hm.ROW_FONT, 'FFFFFFFF', 'center', '<scroll>false</scroll>' + V(shown)))
    return out


def page():
    first = ''.join('<ondown condition="%s + %s">%d</ondown>' % ('!' + HAS_ROWS, IS_FOOT(s), FEET[s][0][0]) for s in FEET)
    # The board's Back is a bold blue chevron with its middle 72 px in, the title 112 px in; the focused box around it is ours.
    bx, by = BACK_X, BACK_Y
    back = (hm.tex('pop_ring.png', bx - hm.RING, by - hm.RING, 56 + 2 * hm.RING, 56 + 2 * hm.RING, 'FFFFFFFF', hm.ROW_R + hm.RING, V('Control.HasFocus(%d)' % BACK)) +
            hm.tex('pop_row.png', bx, by, 56, 56, hm.BLUE, hm.ROW_R, V('Control.HasFocus(%d)' % BACK)) +
            p.label(bx, TITLE_Y - 6, 56, TITLE_H + 12, '[B]\u2039[/B]', TITLE_FONT, hm.BLUE, 'center', '<scroll>false</scroll>' + V('!Control.HasFocus(%d)' % BACK)) +
            p.label(bx, TITLE_Y - 6, 56, TITLE_H + 12, '[B]\u2039[/B]', TITLE_FONT, 'FFFFFFFF', 'center', '<scroll>false</scroll>' + V('Control.HasFocus(%d)' % BACK)) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>56</width><height>56</height><label></label><texturefocus /><texturenofocus />'
            '<ondown condition="%s">%d</ondown>%s<onright>%d</onright></control>' % (BACK, bx, by, HAS_ROWS, LIST, first, BACK))
    title = (p.label(TITLE_X, TITLE_Y - 6, LW - 52, TITLE_H + 12, '[B]$INFO[Window().Property(pk.title)][/B]', TITLE_FONT, 'FFFFFFFF', 'left', '<scroll>false</scroll>') +
             p.label(SIDE, PATH_Y, LW, PATH_H, '$INFO[Window().Property(pk.path)]', 'wd_body', hm.SUB, 'left', '<scroll>false</scroll>'))
    cards = ''.join(hm.tex('pk_card.png', SIDE, LIST_Y, LW, n * ROW, CARD, CARD_R, V('String.IsEqual(%s,%d)' % (ROWS, n))) for n in range(1, MAX_ROWS + 1))
    empty = p.label(SIDE, LIST_Y + 138, LW, 48, '$INFO[Window().Property(pk.empty)]', 'wd_v12_tip', hm.SUB, 'center', '<scroll>false</scroll>' + V('!' + HAS_ROWS))
    downs = ''.join('<ondown condition="%s">%d</ondown>' % (IS_FOOT(s), FEET[s][0][0]) for s in FEET)
    listing = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
               '<scrolltime>120</scrolltime><onup>%d</onup>%s<itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout>%s</control>'
               % (LIST, SIDE, LIST_Y, LW, MAX_ROWS * ROW, BACK, downs, ROW, LW, _layout(False), ROW, LW, _layout(True), V(HAS_ROWS)))
    feet = ''.join(_foot(s) for s in FEET)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows file and folder picker (Version 1.2 board popups-05) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>3</zorder>'
            '<animation effect="fade" start="0" end="100" time="120">WindowOpen</animation><controls>%s%s%s%s%s%s%s</controls></window>\n'
            % (LIST, p.image(0, 0, W, H, p.MEDIA + 'white.png', 'FF000000'), back, title, cards, empty, listing, feet))


def install(skin):
    done = hm.install_textures(skin)
    media = Path(skin) / 'extras' / 'portrait'
    for name, draw in TEXTURES.items():
        target = media / name
        if not target.is_file():
            media.mkdir(parents=True, exist_ok=True)
            target.write_bytes(draw())
            done.append(name)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return done
    target.write_text(text, encoding='utf-8')
    return done + [NAME]
