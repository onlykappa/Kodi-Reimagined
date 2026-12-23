"""Windows-only shared pop-ups for the settings pages, Version 1.2 Set 2 board 11 (40 Design/Boards/v1.2/settings-11-controls-mockups.html, approved by the owner
2026-12-22). Every one closes with the arrows and Enter or Select; anything risky starts on Cancel (the caller decides the focus).

  IOSChoice.xml   pick one (a tick on the current choice, Close under the list) or tick several (Save and Cancel). List 9300; 9310 Close; 9311 Save; 9312 Cancel.
                  Window properties sc.title, sc.sub, sc.mode (one | several). Rows: label, label2 (grey line), property ticked (true).
  IOSNumber.xml   minus and plus for every number, no sliders: 9401 minus, 9402 plus, 9403 Done, 9404 Close; sn.title, sn.sub, sn.value.
  IOSAsk.xml      a question, a risky question, a message or a problem: sa.title, sa.text, two buttons 9501 and 9502 (labels sa.b1, sa.b2; 9502 hidden while sa.b2 is empty;
                  sa.danger = true draws 9502 red).
  The keyboard is Kodi's own dialog drawn as the board's (keyboard12.py), so it is the same one everywhere.
set_controls.py (Windows bootstrap) opens them and handles the presses.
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

W, H = home.W, home.H
BLUE, FOCUS_FILL, RING, CARD_R = home.BLUE, home.FOCUS_FILL, home.RING, home.CARD_R
RED = 'FFFF453A'
CARD = 'FF1C1C1E'
LIST, CLOSE, SAVE, CANCEL = 9300, 9310, 9311, 9312
MINUS, PLUS, DONE_N, CLOSE_N = 9401, 9402, 9403, 9404
B1, B2 = 9501, 9502
PROP = lambda key: 'Window().Property(%s)' % key
FILES = ('IOSChoice.xml', 'IOSNumber.xml', 'IOSAsk.xml')
DIM = p.image(0, 0, W, H, p.MEDIA + 'white.png', 'B3000000')


def button(ident, x, y, w, h, text, fill, ink, moves, extra=''):
    """A capsule (board 11 .wbtn): the label drawn over a full-size button. Focused: a black gap, then the blue ring."""
    return (capsule.button(ident, x, y, w, h, fill) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s%s</control>' % (ident, x, y, w, h, moves, extra) +
            capsule.words(x, y, w, h, text, ink))


def moves(up, down, left, right):
    return '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (up, down, left, right)


def card(x, y, w, h, title_key, sub_key):
    return (DIM + p.surface(x, y, w, h, 'round_s.png', CARD, CARD_R) +
            p.label(x, y + 30, w, 60, '[B]$INFO[%s][/B]' % PROP(title_key), 'wd_action', p.WHITE, 'center', '<scroll>false</scroll>') +
            p.label(x + 40, y + 90, w - 80, 44, '$INFO[%s]' % PROP(sub_key), capsule.BODY_FONT, p.GREY, 'center', '<scroll>false</scroll>'))


def window(body, default):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: shared pop-ups, desktop (Version 1.2 Set 2 board 11) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="140">WindowOpen</animation>'
            '<controls>%s%s</controls></window>\n' % (default, DIM, middle(body.replace(DIM, '', 1))))


def middle(inner):
    """16:10 and 3:2 (beta 1): the card stays in the middle of a taller screen; the dim (drawn first, outside) covers all of it."""
    return '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control>' % (W, H, inner)


def surface(x, y, w, h, cond):
    return p.surface(x, y, w, h, 'round_s.png', CARD, CARD_R, '<visible>%s</visible>' % cond)


def choice():
    """Board 11 screens 1 and 2: the rows, then Close (pick one), or Save and Cancel one under the other (tick several), each the card's full width."""
    cw, rows, row_h = 900, 7, 96
    cx = (W - cw) // 2
    inner = cw - 2 * capsule.PAD
    bx = cx + capsule.PAD
    list_h = rows * row_h
    several = 'String.IsEqual(%s,several)' % PROP('sc.mode')
    one_mode = '!String.IsEqual(%s,several)' % PROP('sc.mode')
    by = 150 + list_h + capsule.STACK
    ch_one = by + capsule.BT_H + 42
    ch_many = ch_one + capsule.STACK + capsule.BT_H
    cy = (H - ch_many) // 2
    ly = cy + 150
    by += cy

    def row(focused):
        out = ''
        if focused:
            out += p.surface(0, 0, inner, row_h, 'round_s.png', BLUE, CARD_R) + p.surface(RING, RING, inner - 2 * RING, row_h - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING)
        else:
            out += p.image(0, 0, inner, row_h, p.MEDIA + 'white.png', capsule.GREY) + p.image(30, 0, inner - 30 - 28, 2, p.MEDIA + 'white.png', p.SEP)
        tick = 'String.IsEqual(ListItem.Property(ticked),true)'
        return (out + p.icon(30, (row_h - 34) // 2, 34, 'check.png', p.ACCENT, '<visible>%s</visible>' % tick) +
                p.label(86, 12, inner - 116, 44, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left',
                        '<scroll>%s</scroll><visible>!String.IsEmpty(ListItem.Label2)</visible>' % ('true' if focused else 'false')) +
                p.label(86, 0, inner - 116, row_h, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left',
                        '<scroll>%s</scroll><visible>String.IsEmpty(ListItem.Label2)</visible>' % ('true' if focused else 'false')) +
                p.label(86, 52, inner - 116, 36, '$INFO[ListItem.Label2]', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))
    lst = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<scrolltime tween="cubic" easing="out">160</scrolltime><onup>%d</onup><onleft>%d</onleft><onright>%d</onright>'
           '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown>'
           '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
           % (LIST, bx, ly, inner, list_h, LIST, LIST, LIST, one_mode, CLOSE, several, SAVE, inner, row_h, row(False), inner, row_h, row(True)))
    one = '<control type="group"><visible>%s</visible>%s</control>' % (
        one_mode, button(CLOSE, bx, by, inner, capsule.BT_H, 'Close', capsule.GREY, p.WHITE, moves(LIST, CLOSE, CLOSE, CLOSE)))
    many = '<control type="group"><visible>%s</visible>%s%s</control>' % (
        several, button(SAVE, bx, by, inner, capsule.BT_H, 'Save', p.WHITE, 'FF000000', moves(LIST, CANCEL, SAVE, SAVE)),
        button(CANCEL, bx, by + capsule.BT_H + capsule.STACK, inner, capsule.BT_H, 'Cancel', capsule.GREY, p.WHITE, moves(SAVE, CANCEL, CANCEL, CANCEL)))
    return window(DIM + surface(cx, cy, cw, ch_one, one_mode) + surface(cx, cy, cw, ch_many, several) + heading(cx, cy, cw, 'sc.title', 'sc.sub') +
                  lst + one + many, LIST)


def heading(x, y, w, title_key, sub_key):
    return (p.label(x, y + 30, w, 60, '[B]$INFO[%s][/B]' % PROP(title_key), 'wd_action', p.WHITE, 'center', '<scroll>false</scroll>') +
            p.label(x + 40, y + 90, w - 80, 44, '$INFO[%s]' % PROP(sub_key), capsule.BODY_FONT, p.GREY, 'center', '<scroll>false</scroll>'))


def number():
    """Board 11 screen 2 (click volume): minus, the number and plus in one row, then Save and Cancel one under the other."""
    cw = 780
    inner = cw - 2 * capsule.PAD
    value_w = 210
    side = (inner - value_w - 2 * capsule.STACK) // 2
    row_y = 150
    save_y = row_y + capsule.BT_H + 30
    cancel_y = save_y + capsule.BT_H + capsule.STACK
    ch = cancel_y + capsule.BT_H + 42
    cx, cy = (W - cw) // 2, (H - ch) // 2
    bx = cx + capsule.PAD
    body = (card(cx, cy, cw, ch, 'sn.title', 'sn.sub') +
            button(MINUS, bx, cy + row_y, side, capsule.BT_H, '−', capsule.GREY, p.WHITE, moves(MINUS, DONE_N, MINUS, PLUS)) +
            p.label(bx + side + capsule.STACK, cy + row_y - 15, value_w, capsule.BT_H + 30, '[B]$INFO[%s][/B]' % PROP('sn.value'), 'wd_title', p.WHITE, 'center',
                    '<scroll>false</scroll>') +
            button(PLUS, bx + inner - side, cy + row_y, side, capsule.BT_H, '+', capsule.GREY, p.WHITE, moves(PLUS, DONE_N, MINUS, PLUS)) +
            button(DONE_N, bx, cy + save_y, inner, capsule.BT_H, 'Save', p.WHITE, 'FF000000', moves(MINUS, CLOSE_N, DONE_N, DONE_N)) +
            button(CLOSE_N, bx, cy + cancel_y, inner, capsule.BT_H, 'Cancel', capsule.GREY, p.WHITE, moves(DONE_N, CLOSE_N, CLOSE_N, CLOSE_N)))
    return window(body, MINUS)


def ask():
    """Board 11 screen 4: one button (9501, white), or two one under the other: the other answer on top (9502 white, or 9512 grey with red words when
    sa.danger) and the first label (9511, the safe one, grey) under it. The caller's focus starts on the safe one."""
    cw = 900
    inner = cw - 2 * capsule.PAD
    two = '!String.IsEmpty(%s)' % PROP('sa.b2')
    one = 'String.IsEmpty(%s)' % PROP('sa.b2')          # written out: '!' + two gave Kodi a double "not"
    danger = 'String.IsEqual(%s,true)' % PROP('sa.danger')
    top = 280
    ch_one = top + capsule.BT_H + 42
    ch_two = ch_one + capsule.STACK + capsule.BT_H
    cx, cy = (W - cw) // 2, (H - ch_two) // 2
    bx, by = cx + capsule.PAD, cy + top
    low = by + capsule.BT_H + capsule.STACK
    b1, b2 = '$INFO[%s]' % PROP('sa.b1'), '$INFO[%s]' % PROP('sa.b2')
    up_to_other = '<onup condition="%s">%d</onup><onup>%d</onup>' % (danger, B2 + 10, B2)
    group = lambda cond, inner_xml: '<control type="group"><visible>%s</visible>%s</control>' % (cond, inner_xml)
    body = (DIM + surface(cx, cy, cw, ch_one, one) + surface(cx, cy, cw, ch_two, two) +
            p.label(cx, cy + 40, cw, 60, '[B]$INFO[%s][/B]' % PROP('sa.title'), 'wd_action', p.WHITE, 'center', '<scroll>false</scroll>') +
            '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>130</height><font>wd_v12_body</font><textcolor>%s</textcolor><align>center</align>'
            '<label>$INFO[%s]</label></control>' % (bx, cy + 120, inner, p.GREY, PROP('sa.text')) +
            group(one, button(B1, bx, by, inner, capsule.BT_H, b1, p.WHITE, 'FF000000', moves(B1, B1, B1, B1))) +
            group('%s + !%s' % (two, danger), button(B2, bx, by, inner, capsule.BT_H, b2, p.WHITE, 'FF000000', moves(B2, B1 + 10, B2, B2))) +
            group('%s + %s' % (two, danger), button(B2 + 10, bx, by, inner, capsule.BT_H, b2, capsule.GREY, RED,   # board 11 .wbtn.r: grey, red words
                                                   moves(B2 + 10, B1 + 10, B2 + 10, B2 + 10))) +
            group(two, button(B1 + 10, bx, low, inner, capsule.BT_H, b1, capsule.GREY, p.WHITE,
                              up_to_other + '<ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (B1 + 10, B1 + 10, B1 + 10))))
    return window(body, B1)


def install(skin):
    done = []
    for name, text in zip(FILES, (choice(), number(), ask())):
        target = Path(skin) / '1080i' / name
        if not (target.is_file() and target.read_text(encoding='utf-8') == text):
            target.write_text(text, encoding='utf-8')
            done.append(name)
    return done
