"""Windows-only: the one number pad (Version 1.2 board addon-windows-05-number-entry, 40 Design/Boards/v1.2, approved by the owner 2026-12-23). It draws Kodi's own
number window, DialogNumeric.xml, for a number, a date, a time, an IP address and a hidden code. Text and hidden passwords stay on the keyboard (keyboard12.py).

Kodi's ids, as in the base skin: 1 the heading, 4 what is typed (it must be a label: Kodi writes it every frame), 10-19 the digits, 20 the part before, 21 Done,
22 the next part, 23 Delete (the last digit). 99 is the base skin's Close (PreviousMenu, so the field stays as it was).
Kodi has no "mode" a skin can read, but its text tells: a date holds /, a time :, an address . and a hidden code is all *. In a date, time or address Kodi itself
marks the part being typed: that part takes the label's text colour (white), the rest its disabled colour (grey).
The key at the bottom left: the dot of an address is Kodi's "next part" (22); a date and a time have the part before and the next part (20 and 22) there.
Not possible in this window, so left out: Clear, Show, dots instead of stars, the text cursor, a box, caption and blue or red line per part, a Done that waits.
Digit labels are $NUMBER[n]: a bare number in a skin label is read as the id of one of Kodi's own texts.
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
import capsule

FILE = 'DialogNumeric.xml'
W, H, BLUE, RING = home.W, home.H, home.BLUE, home.RING
HEADING, TYPED, PREVIOUS, DONE, NEXT, DELETE, CLOSE = 1, 4, 20, 21, 22, 23, 99
FIRST = 11                                      # the board's focus order: "starts on 1"
# This board's window is 960 px wide (not 640), so its numbers are x 2 here.
CW, CH, PAD = 900, 948, 50                      # .sheet: 400 + 2 x 24 + 2 x 1 wide, 474 high
INNER = CW - 2 * PAD                            # 800
CX, CY = (W - CW) // 2, (H - CH) // 2
KX = CX + PAD
TITLE_Y, SUB_Y, FIELD_Y, FIELD_H = CY + 46, CY + 106, CY + 174, 168
KEYS_Y, KEY_W, KEY_H, GAP = CY + 370, 256, 92, 16
ACT_Y, ACT_W = CY + 810, 392
TYPED_DROP = 24                                 # .fld align-items flex-end: the typed text sits a little under the middle of its box
CARD_R, FIELD_R, KEY_R = 48, 28, 24
GREY, KEY_FILL, WORD = 'FF8E8E93', 'FF2C2C2E', 'FFC7C7CC'
TITLE_FONT, SUB_FONT, TYPED_FONT, KEY_FONT, WORD_FONT = 'wd_v12_title', 'wd_body', 'wd_title', 'wd_v12_opt', 'wd_s_label'     # .sheet h4 20, .sub 13, .big 34, .k 19, .k.s 14
ARROW_FONT = 'wd_v12_head'                      # as the settings pages' Back
TEXTURES = {'num_card.png': lambda: p.rounded(112, 112, CARD_R), 'num_edge.png': lambda: p.outline(112, 112, CARD_R, 2), 'num_field.png': lambda: p.rounded(64, 64, FIELD_R),
            'num_key.png': lambda: p.rounded(56, 56, KEY_R), 'num_ring.png': lambda: p.rounded(72, 72, KEY_R + RING)}

HAS = lambda mark: 'String.Contains(Control.GetLabel(%d),%s)' % (TYPED, mark)
DATE, TIME, ADDRESS, HIDDEN = HAS('/'), HAS(':'), HAS('.'), HAS('*')
WHEN = '[%s | %s]' % (DATE, TIME)               # a date or a time
PARTS = '[%s | %s | %s]' % (DATE, TIME, ADDRESS)
WORDS = ((DATE, 'Day, month, year'), (TIME, 'Hours and minutes'), (ADDRESS, 'Four numbers'), (HIDDEN, 'Type the number'),
         ('![%s | %s | %s | %s]' % (DATE, TIME, ADDRESS, HIDDEN), 'Type the number'))


def _moves(up, down, left, right):
    """The four arrows; a target is an id, or (condition, id, otherwise)."""
    out = ''
    for tag, to in (('onup', up), ('ondown', down), ('onleft', left), ('onright', right)):
        if isinstance(to, tuple):
            for condition, ident in to[:-1]:
                out += '<%s condition="%s">%d</%s>' % (tag, condition, ident, tag)
            to = to[-1]
        out += '<%s>%d</%s>' % (tag, to, tag)
    return out


def _button(ident, x, y, w, h, label, font, ink, moves, extra=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>%s</label><font>%s</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />%s%s</control>'
            % (ident, x, y, w, h, label, font, ink, ink, moves, extra))


def _key(ident, x, y, w, label, moves, font=KEY_FONT, ink=p.WHITE):
    return (p.surface(x - RING, y - RING, w + 2 * RING, KEY_H + 2 * RING, 'num_ring.png', BLUE, KEY_R + RING, '<visible>Control.HasFocus(%d)</visible>' % ident) +
            p.surface(x, y, w, KEY_H, 'num_key.png', KEY_FILL, KEY_R) + _button(ident, x, y, w, KEY_H, label, font, ink, moves))


def _pill(ident, x, label, fill, ink, moves, extra=''):
    return capsule.button(ident, x, ACT_Y, ACT_W, KEY_H, fill) + _button(ident, x, ACT_Y, ACT_W, KEY_H, '[B]%s[/B]' % label, WORD_FONT, ink, moves, extra)


def _only(condition, inner):
    return '<control type="group"><visible>%s</visible>%s</control>' % (condition, inner)


def _pad():
    col = lambda c: KX + c * (KEY_W + GAP)
    row = lambda r: KEYS_Y + r * (KEY_H + GAP)
    out = ''
    for digit in range(1, 10):
        r, c = divmod(digit - 1, 3)
        ident = 10 + digit
        below = ident + 3 if r < 2 else (((WHEN, PREVIOUS), (ADDRESS, NEXT), DONE), 10, DELETE)[c]
        out += _key(ident, col(c), row(r), KEY_W, '$NUMBER[%d]' % digit,
                    _moves(ident - 3 if r else ident, below, ident - 1 if c else ident, ident + 1 if c < 2 else ident))
    out += _key(10, col(1), row(3), KEY_W, '$NUMBER[0]', _moves(18, DONE, ((PARTS, NEXT), 10), DELETE))
    out += _key(DELETE, col(2), row(3), KEY_W, 'Delete', _moves(19, CLOSE, 10, DELETE), WORD_FONT, WORD)
    half = (KEY_W - GAP) // 2
    out += _only(WHEN, _key(PREVIOUS, col(0), row(3), half, '[B]\u2039[/B]', _moves(17, DONE, PREVIOUS, NEXT), ARROW_FONT) +
                 _key(NEXT, col(0) + half + GAP, row(3), half, '[B]\u203a[/B]', _moves(17, DONE, PREVIOUS, 10), ARROW_FONT))
    # The same Kodi id again, for the address only: the two are never on screen together, and Kodi gives an id to the control that is visible.
    out += _only(ADDRESS, _key(NEXT, col(0), row(3), KEY_W, '[B].[/B]', _moves(17, DONE, NEXT, 10)))
    out += _pill(DONE, KX, 'Done', p.WHITE, 'FF000000', _moves(((WHEN, PREVIOUS), (ADDRESS, NEXT), 10), DONE, DONE, CLOSE))
    out += _pill(CLOSE, KX + ACT_W + GAP, 'Close', KEY_FILL, p.WHITE, _moves(DELETE, CLOSE, DONE, CLOSE), '<onclick>PreviousMenu</onclick>')
    return out


def window():
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', 'C7000000')        # .behind: 22 % of the page shows
    card = p.surface(CX, CY, CW, CH, 'num_card.png', 'FF1C1C1E', CARD_R) + p.surface(CX, CY, CW, CH, 'num_edge.png', KEY_FILL, CARD_R)
    heading = ('<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>58</height><font>%s</font><textcolor>%s</textcolor>'
               '<align>center</align><aligny>center</aligny><scroll>true</scroll><label></label></control>' % (HEADING, KX, TITLE_Y, INNER, TITLE_FONT, p.WHITE))   # a long add-on heading moves
    sub = ''.join(p.label(KX, SUB_Y, INNER, 38, text, SUB_FONT, GREY, 'center', '<visible>%s</visible>' % condition) for condition, text in WORDS)
    field = (p.surface(KX, FIELD_Y, INNER, FIELD_H, 'num_field.png', KEY_FILL, FIELD_R) +
             '<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
             '<disabledcolor>%s</disabledcolor><align>center</align><aligny>center</aligny><label></label></control>'
             % (TYPED, KX + 20, FIELD_Y + 2 * TYPED_DROP, INNER - 40, FIELD_H - 2 * TYPED_DROP, TYPED_FONT, p.WHITE, GREY))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: the one number pad, desktop (Version 1.2 board addon-windows-05) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="140">WindowOpen</animation><animation effect="fade" start="100" end="0" time="100">WindowClose</animation>'
            '<controls>%s<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s%s%s%s</control></controls></window>\n'
            % (FIRST, dim, W, H, card, heading, sub, field, _pad()))        # the card in the middle of a taller screen (16:10, 3:2)


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    for name, draw in TEXTURES.items():
        if not (media / name).is_file():
            media.mkdir(parents=True, exist_ok=True)
            (media / name).write_bytes(draw())
    target, data = Path(skin) / '1080i' / FILE, window().encode('utf-8')
    if target.is_file() and target.read_bytes() == data:
        return []
    target.write_bytes(data)
    return [FILE]
