"""Windows-only shared pop-ups for the settings pages, Version 1.2 Set 2 board 11 (40 Design/Boards/v1.2/settings-11-controls-mockups.html, approved by the owner
2026-12-22). Every one closes with the arrows and Enter or Select; anything risky starts on Cancel (the caller decides the focus).

  IOSChoice.xml   pick one (a tick on the current choice, Close under the list) or tick several (Save and Cancel). List 9300; 9310 Close; 9311 Save; 9312 Cancel.
                  Window properties sc.title, sc.sub, sc.mode (one | several). Rows: label, label2 (grey line), property ticked (true).
  IOSNumber.xml   minus and plus for every number, no sliders: 9401 minus, 9402 plus, 9403 Done, 9404 Close; sn.title, sn.sub, sn.value.
  IOSAsk.xml      a question, a risky question, a message or a problem: sa.title, sa.text, two buttons 9501 and 9502 (labels sa.b1, sa.b2; 9502 hidden while sa.b2 is empty;
                  sa.danger = true draws 9502 red).
  IOSKeys.xml     the only keyboard in the app: the text (edit 9601, so a real keyboard types straight in and Ctrl+V pastes), the keys (panel 9610, ten across, four rows),
                  then Shift 9621, symbols 9622, Space 9623, Paste 9624, Delete 9625, Done 9626, Close 9627 and Show 9628 (passwords only). sk.title, sk.sub, sk.shift,
                  sk.symbols, sk.password, sk.shown.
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

W, H = home.W, home.H
BLUE, FOCUS_FILL, RING, CARD_R = home.BLUE, home.FOCUS_FILL, home.RING, home.CARD_R
RED = 'FFFF453A'
CARD = 'FF1C1C1E'
LIST, CLOSE, SAVE, CANCEL = 9300, 9310, 9311, 9312
MINUS, PLUS, DONE_N, CLOSE_N = 9401, 9402, 9403, 9404
B1, B2 = 9501, 9502
EDIT, KEYS = 9601, 9610
SHIFT, SYMBOLS, SPACE, PASTE, DELETE, DONE_K, CLOSE_K, SHOW = 9621, 9622, 9623, 9624, 9625, 9626, 9627, 9628
PROP = lambda key: 'Window().Property(%s)' % key
FILES = ('IOSChoice.xml', 'IOSNumber.xml', 'IOSAsk.xml', 'IOSKeys.xml')


def ring(x, y, w, h, ident, texture='pill_96.png', border=0):
    v = '<visible>Control.HasFocus(%d)</visible>' % ident
    return p.surface(x - RING, y - RING, w + 2 * RING, h + 2 * RING, texture, BLUE, border, v)


def button(ident, x, y, w, h, text, fill, ink, moves, extra=''):
    """A pill: the label drawn over a 1x1-free full-size button. Focused: the blue ring outside it."""
    return (ring(x, y, w, h, ident) + p.surface(x, y, w, h, 'pill_96.png', fill, 0) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s%s</control>' % (ident, x, y, w, h, moves, extra) +
            p.label(x, y, w, h, '[B]%s[/B]' % text, 'wd_button', ink, 'center', '<scroll>false</scroll>'))


def moves(up, down, left, right):
    return '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (up, down, left, right)


def card(x, y, w, h, title_key, sub_key):
    return (p.image(0, 0, W, H, p.MEDIA + 'white.png', 'B3000000') + p.surface(x, y, w, h, 'round_s.png', CARD, CARD_R) +
            p.label(x, y + 30, w, 60, '[B]$INFO[%s][/B]' % PROP(title_key), 'wd_action', p.WHITE, 'center', '<scroll>false</scroll>') +
            p.label(x + 40, y + 90, w - 80, 44, '$INFO[%s]' % PROP(sub_key), 'wd_body', p.GREY, 'center', '<scroll>false</scroll>'))


def window(body, default):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: shared pop-ups, desktop (Version 1.2 Set 2 board 11) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="140">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (default, body))


def choice():
    cw, rows, row_h = 900, 7, 96
    cx = (W - cw) // 2
    list_h = rows * row_h
    ch = 150 + list_h + 150
    cy = (H - ch) // 2
    ly = cy + 150
    several = 'String.IsEqual(%s,several)' % PROP('sc.mode')

    def row(focused):
        out = ''
        if focused:
            out += p.surface(0, 0, cw - 80, row_h, 'round_s.png', BLUE, CARD_R) + p.surface(RING, RING, cw - 80 - 2 * RING, row_h - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING)
        else:
            out += p.image(0, 0, cw - 80, row_h, p.MEDIA + 'white.png', 'FF2C2C2E') + p.image(30, 0, cw - 110, 2, p.MEDIA + 'white.png', p.SEP)
        tick = 'String.IsEqual(ListItem.Property(ticked),true)'
        return (out + p.icon(30, (row_h - 34) // 2, 34, 'check.png', p.ACCENT, '<visible>%s</visible>' % tick) +
                p.label(86, 12, cw - 80 - 116, 44, '[B]$INFO[ListItem.Label][/B]', 'wd_button', p.WHITE, 'left',
                        '<scroll>%s</scroll><visible>!String.IsEmpty(ListItem.Label2)</visible>' % ('true' if focused else 'false')) +
                p.label(86, 0, cw - 80 - 116, row_h, '[B]$INFO[ListItem.Label][/B]', 'wd_button', p.WHITE, 'left',
                        '<scroll>%s</scroll><visible>String.IsEmpty(ListItem.Label2)</visible>' % ('true' if focused else 'false')) +
                p.label(86, 52, cw - 80 - 116, 36, '$INFO[ListItem.Label2]', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))
    lst = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<scrolltime tween="cubic" easing="out">160</scrolltime><onup>%d</onup><onleft>%d</onleft><onright>%d</onright>'
           '<ondown condition="!%s">%d</ondown><ondown condition="%s">%d</ondown>'
           '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
           % (LIST, cx + 40, ly, cw - 80, list_h, LIST, LIST, LIST, several, CLOSE, several, SAVE, cw - 80, row_h, row(False), cw - 80, row_h, row(True)))
    by = ly + list_h + 40
    one = '<control type="group"><visible>!%s</visible>%s</control>' % (
        several, button(CLOSE, (W - 300) // 2, by, 300, 78, 'Close', 'FF2C2C2E', p.WHITE, moves(LIST, CLOSE, CLOSE, CLOSE)))
    many = '<control type="group"><visible>%s</visible>%s%s</control>' % (
        several, button(SAVE, W // 2 - 320, by, 300, 78, 'Save', p.WHITE, 'FF000000', moves(LIST, SAVE, SAVE, CANCEL)),
        button(CANCEL, W // 2 + 20, by, 300, 78, 'Cancel', 'FF2C2C2E', p.WHITE, moves(LIST, CANCEL, SAVE, CANCEL)))
    return window(card(cx, cy, cw, ch, 'sc.title', 'sc.sub') + lst + one + many, LIST)


def number():
    cw, ch = 860, 470
    cx, cy = (W - cw) // 2, (H - ch) // 2
    vy = cy + 160
    body = (card(cx, cy, cw, ch, 'sn.title', 'sn.sub') +
            button(MINUS, cx + 120, vy, 120, 120, '−', 'FF2C2C2E', p.WHITE, moves(MINUS, DONE_N, MINUS, PLUS)) +
            p.label(cx + 260, vy, cw - 520, 120, '[B]$INFO[%s][/B]' % PROP('sn.value'), 'wd_title', p.WHITE, 'center', '<scroll>false</scroll>') +
            button(PLUS, cx + cw - 240, vy, 120, 120, '+', 'FF2C2C2E', p.WHITE, moves(PLUS, CLOSE_N, MINUS, PLUS)) +
            button(DONE_N, W // 2 - 320, cy + ch - 120, 300, 78, 'Done', p.WHITE, 'FF000000', moves(MINUS, DONE_N, DONE_N, CLOSE_N)) +
            button(CLOSE_N, W // 2 + 20, cy + ch - 120, 300, 78, 'Close', 'FF2C2C2E', p.WHITE, moves(PLUS, CLOSE_N, DONE_N, CLOSE_N)))
    return window(body, MINUS)


def ask():
    """One button (9501, centred) or a pair: the safe one on the left (9511, the first label) and the other on the right (9502 white, or 9512 red when sa.danger)."""
    cw, ch = 980, 420
    cx, cy = (W - cw) // 2, (H - ch) // 2
    two = '!String.IsEmpty(%s)' % PROP('sa.b2')
    danger = 'String.IsEqual(%s,true)' % PROP('sa.danger')
    by = cy + ch - 120
    b1, b2 = '$INFO[%s]' % PROP('sa.b1'), '$INFO[%s]' % PROP('sa.b2')
    other = '<onright condition="%s">%d</onright><onright>%d</onright>' % (danger, B2 + 10, B2)
    group = lambda cond, inner: '<control type="group"><visible>%s</visible>%s</control>' % (cond, inner)
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', 'B3000000') + p.surface(cx, cy, cw, ch, 'round_s.png', CARD, CARD_R) +
            p.label(cx, cy + 40, cw, 60, '[B]$INFO[%s][/B]' % PROP('sa.title'), 'wd_action', p.WHITE, 'center', '<scroll>false</scroll>') +
            '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>130</height><font>wd_body</font><textcolor>%s</textcolor><align>center</align>'
            '<label>$INFO[%s]</label></control>' % (cx + 60, cy + 120, cw - 120, p.GREY, PROP('sa.text')) +
            group('!' + two, button(B1, (W - 300) // 2, by, 300, 78, b1, p.WHITE, 'FF000000', moves(B1, B1, B1, B1))) +
            group(two, button(B1 + 10, W // 2 - 320, by, 300, 78, b1, 'FF2C2C2E', p.WHITE,
                              '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft>%s' % (B1 + 10, B1 + 10, B1 + 10, other))) +
            group('%s + !%s' % (two, danger), button(B2, W // 2 + 20, by, 300, 78, b2, p.WHITE, 'FF000000', moves(B2, B2, B1 + 10, B2))) +
            group('%s + %s' % (two, danger), button(B2 + 10, W // 2 + 20, by, 300, 78, b2, RED, p.WHITE, moves(B2 + 10, B2 + 10, B1 + 10, B2 + 10))))
    return window(body, B1)


KEY_W, KEY_H, KEY_GAP = 112, 84, 12


def keys():
    cw = 10 * KEY_W + 9 * KEY_GAP + 120     # 1348
    ch = 860
    cx, cy = (W - cw) // 2, (H - ch) // 2
    kx = cx + 60
    ey = cy + 150
    ky = ey + 130
    password = 'String.IsEqual(%s,true)' % PROP('sk.password')

    def key(focused):
        out = (p.surface(0, 0, KEY_W, KEY_H, 'round_s.png', BLUE, CARD_R) +
               p.surface(RING, RING, KEY_W - 2 * RING, KEY_H - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING)) if focused else \
            p.surface(0, 0, KEY_W, KEY_H, 'round_s.png', 'FF3A3A3C', CARD_R)
        return out + p.label(0, 0, KEY_W, KEY_H, '[B]$INFO[ListItem.Label][/B]', 'wd_action', p.WHITE, 'center', '<scroll>false</scroll>')
    panel = ('<control type="panel" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
             '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>'
             '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
             % (KEYS, kx, ky, 10 * (KEY_W + KEY_GAP), 4 * (KEY_H + KEY_GAP), EDIT, SHIFT, KEYS, KEYS,
                KEY_W + KEY_GAP, KEY_H + KEY_GAP, key(False), KEY_W + KEY_GAP, KEY_H + KEY_GAP, key(True)))
    edit = (p.surface(kx, ey, cw - 120, 100, 'round_s.png', 'FF2C2C2E', CARD_R) + ring(kx, ey, cw - 120, 100, EDIT, 'round_s.png', CARD_R) +
            '<control type="edit" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>100</height><font>wd_action</font><textcolor>%s</textcolor>'
            '<focusedcolor>%s</focusedcolor><textoffsetx>30</textoffsetx><aligny>center</aligny><texturefocus /><texturenofocus /><hinttext>$INFO[%s]</hinttext>'
            '<ondown>%d</ondown><onup>%d</onup><onleft>%d</onleft><onright condition="%s">%d</onright><onright>%d</onright></control>'
            % (EDIT, kx, ey, cw - 120 - 190, p.WHITE, p.WHITE, PROP('sk.hint'), KEYS, EDIT, EDIT, password, SHOW, EDIT) +
            '<control type="group"><visible>%s</visible>%s</control>' % (password, button(SHOW, kx + cw - 120 - 170, ey + 15, 150, 70,
                                                                                          '$INFO[%s]' % PROP('sk.showlabel'), 'FF3A3A3C', p.WHITE, moves(SHOW, KEYS, EDIT, SHOW))))
    row1_y = ky + 4 * (KEY_H + KEY_GAP) + 10
    row2_y = row1_y + 96
    small = lambda ident, i, text, mv: button(ident, kx + i * 255, row1_y, 235, 78, text, 'FF3A3A3C', p.WHITE, mv)
    tools = (small(SHIFT, 0, '$INFO[%s]' % PROP('sk.shiftlabel'), moves(KEYS, PASTE, SHIFT, SYMBOLS)) +
             small(SYMBOLS, 1, '$INFO[%s]' % PROP('sk.symbolslabel'), moves(KEYS, DELETE, SHIFT, SPACE)) +
             button(SPACE, kx + 2 * 255, row1_y, cw - 120 - 2 * 255, 78, 'Space', 'FF3A3A3C', p.WHITE, moves(KEYS, DONE_K, SYMBOLS, SPACE)) +
             button(PASTE, kx, row2_y, 300, 78, 'Paste', 'FF3A3A3C', p.WHITE, moves(SHIFT, PASTE, PASTE, DELETE)) +
             button(DELETE, kx + 320, row2_y, 260, 78, 'Delete', 'FF3A3A3C', p.WHITE, moves(SYMBOLS, DELETE, PASTE, DONE_K)) +
             button(DONE_K, kx + cw - 120 - 580, row2_y, 280, 78, 'Done', p.WHITE, 'FF000000', moves(SPACE, DONE_K, DELETE, CLOSE_K)) +
             button(CLOSE_K, kx + cw - 120 - 280, row2_y, 280, 78, 'Close', 'FF2C2C2E', p.WHITE, moves(SPACE, CLOSE_K, DONE_K, CLOSE_K)))
    body = card(cx, cy, cw, ch, 'sk.title', 'sk.sub') + edit + panel + tools
    return window(body, PASTE)


def install(skin):
    done = []
    for name, text in zip(FILES, (choice(), number(), ask(), keys())):
        target = Path(skin) / '1080i' / name
        if not (target.is_file() and target.read_text(encoding='utf-8') == text):
            target.write_text(text, encoding='utf-8')
            done.append(name)
    return done
