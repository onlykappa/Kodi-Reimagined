"""Windows-only shared pop-ups for the settings pages, Version 1.2 Set 2 board 11 (40 Design/Boards/v1.2/settings-11-controls-mockups.html, approved by the owner
2026-12-22). Every one closes with the arrows and Enter or Select; anything risky starts on Cancel (the caller decides the focus).

  IOSChoice.xml   pick one (a tick on the current choice, Close under the list) or tick several (Save and Cancel). List 9300; 9310 Close; 9311 Save; 9312 Cancel.
                  Window properties sc.title, sc.sub, sc.mode (one | several), sc.side (1: the grey line at the right of its row, else under the name).
                  Rows: label, label2 (grey line), property ticked (true). IOSChoiceWide.xml is the same card 300 px wide on the board, for longer grey lines.
  IOSNumber.xml   minus and plus for every number, no sliders: 9401 minus, 9402 plus, 9403 Done, 9404 Close; sn.title, sn.sub, sn.value.
  IOSAsk.xml      a question, a risky question, a message or a problem: sa.title, sa.text, sa.lines (how many lines the text takes), two buttons 9501 and 9502 (labels sa.b1, sa.b2; 9502 hidden while sa.b2 is empty;
                  sa.danger = true draws 9502 red).
  The keyboard is Kodi's own dialog drawn as the board's (keyboard12.py), so it is the same one everywhere.
set_controls.py (Windows bootstrap) opens them and handles the presses.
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
import filepicker as fp
import holdmenu as hm
from reimagined_wordsui import X

W, H = home.W, home.H
BLUE, FOCUS_FILL, RING = home.BLUE, home.FOCUS_FILL, home.RING
RED = 'FFFF453A'
CARD = 'FF1C1C1E'
LIST, BAR, CLOSE, SAVE, CANCEL = 9300, 9301, 9310, 9311, 9312
MINUS, PLUS, DONE_N, CLOSE_N = 9401, 9402, 9403, 9404
B1, B2 = 9501, 9502
PROP = lambda key: 'Window().Property(%s)' % key
FILES = ('IOSChoice.xml', 'IOSNumber.xml', 'IOSAsk.xml', 'IOSChoiceWide.xml')
DIM = p.image(0, 0, W, H, p.MEDIA + 'white.png', '9E000000')     # .wdim: 62 %
# The board's .pop: corner 16, 14 px above the title (21 line), the grey line 3 px under it (15.2 a line), its rows' card 10 px further, corner 11.
POP_R, WC_R, PAD_Y = 48, 33, 42
TITLE_Y, TITLE_H, SUB_Y, SUB_H, BODY_Y = 42, 51, 102, 46, 178
TITLE_FONT, SUB_FONT, ROW_FONT = 'wd_v12_title', 'wd_v12_tip', 'wd_v12_opt'      # Inter Bold 40, Regular 30, Bold 36 (the boards' 14, 10.5 and 12 px)
SEP = 'FF4B4B4E'                         # the boards' hairline, 16 % white on the grey card
SHAPES = {'top': (True, False), 'bottom': (False, True), 'both': (True, True), 'mid': (False, False)}
TEXTURES = {'sc_pop.png': lambda: p.rounded(112, 112, POP_R), 'sc_wc.png': lambda: p.rounded(80, 80, WC_R)}
TEXTURES.update({'sc_%s.png' % n: (lambda t=_t, b=_b: fp._corners(80, 80, WC_R, t, b)) for n, (_t, _b) in SHAPES.items()})
TEXTURES.update({'sci_%s.png' % n: (lambda t=_t, b=_b: fp._corners(80, 80, WC_R - RING, t, b)) for n, (_t, _b) in SHAPES.items()})


def button(ident, x, y, w, h, text, fill, ink, moves, extra=''):
    """A capsule (board 11 .wbtn): the label drawn over a full-size button. Focused: a black gap, then the blue ring."""
    return (capsule.button(ident, x, y, w, h, fill) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s%s</control>' % (ident, x, y, w, h, moves, extra) +
            capsule.words(x, y, w, h, text, ink))


def moves(up, down, left, right):
    return '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (up, down, left, right)


def card(x, y, w, h, title_key, sub_key):
    return DIM + p.surface(x, y, w, h, 'sc_pop.png', CARD, POP_R) + heading(x, y, w, title_key, sub_key)


def window(body, default):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: shared pop-ups, desktop (Version 1.2 Set 2 board 11) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="140">WindowOpen</animation>'
            '<controls>%s%s</controls></window>\n' % (default, DIM, middle(body.replace(DIM, '', 1))))


def middle(inner):
    """16:10 and 3:2 (beta 1): the card stays in the middle of a taller screen; the dim (drawn first, outside) covers all of it."""
    return '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control>' % (W, H, inner)


def surface(x, y, w, h, cond):
    return p.surface(x, y, w, h, 'sc_pop.png', CARD, POP_R, '<visible>%s</visible>' % cond)


def move_to(steps):
    """A group's place for each (condition, down by): the shorter cards slide to the middle of the screen, the buttons up to the last row.
    It starts at 0,0: when the condition ends Kodi plays a slide backwards and leaves the group at its start."""
    return ''.join('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (dy, cond) for cond, dy in steps if dy)


ROW_H, MAX_ROWS = 90, 6
COUNT = 'Container(%d).NumItems' % LIST
POSITION = 'Container(%d).Position' % LIST
ROWS_SHOWN = lambda n: ('!Integer.IsGreater(%s,1)' % COUNT if n == 1 else 'Integer.IsGreater(%s,%d)' % (COUNT, MAX_ROWS - 1) if n == MAX_ROWS else 'Integer.IsEqual(%s,%d)' % (COUNT, n))
AT_TOP = 'Integer.IsEqual(%s,0)' % POSITION
AT_FOOT = '[%s]' % ' | '.join('%s + Integer.IsEqual(%s,%d)' % (ROWS_SHOWN(n), POSITION, n - 1) for n in range(1, MAX_ROWS + 1))
PLACES = {'both': '%s + %s' % (AT_TOP, AT_FOOT), 'top': '%s + !%s' % (AT_TOP, AT_FOOT), 'bottom': '!%s + %s' % (AT_TOP, AT_FOOT), 'mid': '!%s + !%s' % (AT_TOP, AT_FOOT)}


def choice_h(rows, several):
    return BODY_Y + rows * ROW_H + capsule.STACK + capsule.BT_H + (capsule.STACK + capsule.BT_H if several else 0) + PAD_Y


def choice(cw=750):
    """Board 11 screens 1 and 2 (settings-07's rate list, settings-04's memory list): the card is as tall as its rows, six at most (more scroll, with a thin bar), then
    Close (pick one), or Save and Cancel one under the other (tick several). 250 px wide on the boards, 300 in the file for rows with a longer grey line.
    sc.side = 1: the grey line stands at the right of its row, as the boards draw it; otherwise (it is too long for that) under the name."""
    cx = (W - cw) // 2
    inner = cw - 2 * capsule.PAD
    bx = cx + capsule.PAD
    several = 'String.IsEqual(%s,several)' % PROP('sc.mode')
    one_mode = '!String.IsEqual(%s,several)' % PROP('sc.mode')
    side = 'String.IsEqual(%s,1)' % PROP('sc.side')
    tallest = choice_h(MAX_ROWS, True)
    cy = (H - tallest) // 2
    ly = cy + BODY_Y
    shapes = [(mode, many, n) for mode, many in ((one_mode, False), (several, True)) for n in range(1, MAX_ROWS + 1)]

    def row(focused):
        # Kodi draws the focused layout on the current row even while a button has the focus: the ring shows only while the list has it.
        out = ''
        if focused:
            here = ' + Control.HasFocus(%d)' % LIST
            for place, cond in PLACES.items():
                v = '<visible>%s</visible>' % (cond + here)
                out += (p.surface(0, 0, inner, ROW_H, 'sc_%s.png' % place, BLUE, WC_R, v) +
                        p.surface(RING, RING, inner - 2 * RING, ROW_H - 2 * RING, 'sci_%s.png' % place, FOCUS_FILL, WC_R - RING, v))
        tick = 'String.IsEqual(ListItem.Property(ticked),true)'
        words = '<scroll>%s</scroll><visible>%%s</visible>' % ('true' if focused else 'false')
        x, wide = 102, inner - 102 - 36
        line_w = 260 if cw < 900 else 356
        bare, lined = 'String.IsEmpty(ListItem.Label2)', '!String.IsEmpty(ListItem.Label2)'
        name = lambda y, w, h, cond: p.label(x, y, w, h, '[B]$INFO[ListItem.Label][/B]', ROW_FONT, p.WHITE, 'left', words % cond)
        return (out + p.label(36, 0, 50, ROW_H, '[B]\u2713[/B]', ROW_FONT, BLUE, 'left', '<scroll>false</scroll><visible>%s</visible>' % tick) +
                name(0, wide, ROW_H, bare) + name(0, wide - line_w - 14, ROW_H, '%s + %s' % (lined, side)) + name(8, wide, 44, '%s + !%s' % (lined, side)) +
                p.label(inner - 36 - line_w, 0, line_w, ROW_H, '$INFO[ListItem.Label2]', SUB_FONT, p.GREY, 'right', '<scroll>false</scroll><visible>%s</visible>' % side) +
                p.label(x, 50, wide, 32, '$INFO[ListItem.Label2]', 'wd_v12_small', p.GREY, 'left', '<scroll>false</scroll><visible>!%s</visible>' % side))
    lst = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<scrolltime tween="cubic" easing="out">160</scrolltime><pagecontrol>%d</pagecontrol><onup>%d</onup><onleft>%d</onleft><onright>%d</onright>'
           '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown>'
           '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
           % (LIST, bx, ly, inner, MAX_ROWS * ROW_H, BAR, LIST, LIST, LIST, one_mode, CLOSE, several, SAVE, inner, ROW_H, row(False), inner, ROW_H, row(True)))
    bar = ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height>'
           '<texturesliderbackground border="5" colordiffuse="%s">%spop_bar.png</texturesliderbackground><texturesliderbar border="5" colordiffuse="FF8E8E93">%spop_bar.png</texturesliderbar>'
           '<texturesliderbarfocus border="5" colordiffuse="FF8E8E93">%spop_bar.png</texturesliderbarfocus><orientation>vertical</orientation><showonepage>false</showonepage>'
           '<onleft>%d</onleft><visible>Integer.IsGreater(%s,%d)</visible></control>'
           % (BAR, cx + cw - 29, ly, MAX_ROWS * ROW_H, capsule.GREY, p.MEDIA, p.MEDIA, p.MEDIA, LIST, COUNT, MAX_ROWS))
    boxes = ''.join(p.surface(bx, ly, inner, n * ROW_H, 'sc_wc.png', capsule.GREY, WC_R, '<visible>%s</visible>' % ROWS_SHOWN(n)) for n in range(1, MAX_ROWS + 1))
    lines = ''.join(p.image(bx + 36, ly + n * ROW_H, inner - 72, 3, p.MEDIA + 'white.png', SEP, '<visible>Integer.IsGreater(%s,%d)</visible>' % (COUNT, n)) for n in range(1, MAX_ROWS))
    by = ly + MAX_ROWS * ROW_H + capsule.STACK
    one = '<control type="group"><visible>%s</visible>%s</control>' % (
        one_mode, button(CLOSE, bx, by, inner, capsule.BT_H, X('Close'), capsule.GREY, p.WHITE, moves(LIST, CLOSE, CLOSE, CLOSE)))
    many = '<control type="group"><visible>%s</visible>%s%s</control>' % (
        several, button(SAVE, bx, by, inner, capsule.BT_H, X('Save'), p.WHITE, 'FF000000', moves(LIST, CANCEL, SAVE, SAVE)),
        button(CANCEL, bx, by + capsule.BT_H + capsule.STACK, inner, capsule.BT_H, X('Cancel'), capsule.GREY, p.WHITE, moves(SAVE, CANCEL, CANCEL, CANCEL)))
    foot = '<control type="group">%s%s%s</control>' % (move_to([(ROWS_SHOWN(n), (n - MAX_ROWS) * ROW_H) for n in range(1, MAX_ROWS)]), one, many)
    cards = ''.join(surface(cx, cy, cw, choice_h(n, m), '%s + %s' % (mode, ROWS_SHOWN(n))) for mode, m, n in shapes)
    place = move_to([('%s + %s' % (mode, ROWS_SHOWN(n)), (tallest - choice_h(n, m)) // 2) for mode, m, n in shapes])
    return window(DIM + '<control type="group">%s%s</control>' % (place, cards + heading(cx, cy, cw, 'sc.title', 'sc.sub') + boxes + lines + lst + bar + foot), LIST)


def heading(x, y, w, title_key, sub_key):
    return (p.label(x + 40, y + TITLE_Y, w - 80, TITLE_H, '[B]$INFO[%s][/B]' % PROP(title_key), TITLE_FONT, p.WHITE, 'center', '<scroll>false</scroll>') +
            p.label(x + 40, y + SUB_Y, w - 80, SUB_H, '$INFO[%s]' % PROP(sub_key), SUB_FONT, p.GREY, 'center', '<scroll>false</scroll>'))


def number():
    """Board 11 screen 2 (click volume): minus, the number and plus in one row, then Save and Cancel one under the other."""
    cw = 780
    inner = cw - 2 * capsule.PAD
    value_w = 210
    side = (inner - value_w - 2 * capsule.STACK) // 2
    row_y = BODY_Y
    save_y = row_y + capsule.BT_H + 30
    cancel_y = save_y + capsule.BT_H + capsule.STACK
    ch = cancel_y + capsule.BT_H + PAD_Y
    cx, cy = (W - cw) // 2, (H - ch) // 2
    bx = cx + capsule.PAD
    unit = "[String.Contains(%s,sec) | String.Contains(%s,min) | String.IsEqual(%s,No limit)]" % ((PROP("sn.value"),) * 3)     # "30 sec", "120 min": too wide for the 70 px of the board in the large letters
    speed = 'String.Contains(%s,KB/s)' % PROP('sn.value')     # "10240 KB/s"
    value = lambda font, cond: p.label(bx + side + capsule.STACK, cy + row_y - 15, value_w, capsule.BT_H + 30, '[B]$INFO[%s][/B]' % PROP('sn.value'), font, p.WHITE, 'center',
                                       '<scroll>false</scroll><visible>%s</visible>' % cond)
    body = (card(cx, cy, cw, ch, 'sn.title', 'sn.sub') +
            button(MINUS, bx, cy + row_y, side, capsule.BT_H, '−', capsule.GREY, p.WHITE, moves(MINUS, DONE_N, MINUS, PLUS)) +
            value('wd_title', '!%s + !%s' % (unit, speed)) + value('wd_page', unit) + value('wd_v12_body', speed) +
            button(PLUS, bx + inner - side, cy + row_y, side, capsule.BT_H, '+', capsule.GREY, p.WHITE, moves(PLUS, DONE_N, MINUS, PLUS)) +
            button(DONE_N, bx, cy + save_y, inner, capsule.BT_H, X('Save'), p.WHITE, 'FF000000', moves(PLUS, CLOSE_N, DONE_N, DONE_N)) +
            button(CLOSE_N, bx, cy + cancel_y, inner, capsule.BT_H, X('Cancel'), capsule.GREY, p.WHITE, moves(DONE_N, CLOSE_N, CLOSE_N, CLOSE_N)))
    return window(body, PLUS)         # the board starts on plus


MAX_LINES, LINE = 7, 45
LINES = PROP('sa.lines')
HAS_LINES = lambda n: 'String.IsEqual(%s,%d)' % (LINES, n) if n != 3 else '[String.IsEqual(%s,3) | String.IsEmpty(%s)]' % (LINES, LINES)     # a caller that does not say: three


def ask_h(lines, two):
    return ask_top(lines) + capsule.BT_H + (capsule.STACK + capsule.BT_H if two else 0) + PAD_Y


def ask_top(lines):
    return SUB_Y + lines * LINE + 31      # the first button: 10 px under the text on the boards


def ask():
    """Board 11 screen 4: one button (9501, white), or two one under the other: the other answer on top (9502 white, or 9512 grey with red words when
    sa.danger) and the first label (9511, the safe one, grey) under it. The card is as tall as its text: sa.lines (1-7) says how many lines."""
    cw = 900
    inner = cw - 2 * capsule.PAD
    two = '!String.IsEmpty(%s)' % PROP('sa.b2')
    one = 'String.IsEmpty(%s)' % PROP('sa.b2')          # written out: '!' + two gave Kodi a double "not"
    danger = 'String.IsEqual(%s,true)' % PROP('sa.danger')
    tallest = ask_h(MAX_LINES, True)
    cx, cy = (W - cw) // 2, (H - tallest) // 2
    bx, by = cx + capsule.PAD, cy + ask_top(MAX_LINES)
    low = by + capsule.BT_H + capsule.STACK
    b1, b2 = '$INFO[%s]' % PROP('sa.b1'), '$INFO[%s]' % PROP('sa.b2')
    up_to_other = '<onup condition="%s">%d</onup><onup>%d</onup>' % (danger, B2 + 10, B2)
    group = lambda cond, inner_xml: '<control type="group"><visible>%s</visible>%s</control>' % (cond, inner_xml)
    shapes = [(mode, m, n) for mode, m in ((one, False), (two, True)) for n in range(1, MAX_LINES + 1)]
    cards = ''.join(surface(cx, cy, cw, ask_h(n, m), '%s + %s' % (mode, HAS_LINES(n))) for mode, m, n in shapes)
    text = ''.join('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>center</align>'
                   '<label>$INFO[%s]</label><visible>%s</visible></control>' % (bx, cy + SUB_Y, inner, n * LINE, SUB_FONT, p.GREY, PROP('sa.text'), HAS_LINES(n)) for n in range(1, MAX_LINES + 1))
    buttons = (group(one, button(B1, bx, by, inner, capsule.BT_H, b1, p.WHITE, 'FF000000', moves(B1, B1, B1, B1))) +
               group('%s + !%s' % (two, danger), button(B2, bx, by, inner, capsule.BT_H, b2, p.WHITE, 'FF000000', moves(B2, B1 + 10, B2, B2))) +
               group('%s + %s' % (two, danger), button(B2 + 10, bx, by, inner, capsule.BT_H, b2, capsule.GREY, RED,   # board 11 .wbtn.r: grey, red words
                                                      moves(B2 + 10, B1 + 10, B2 + 10, B2 + 10))) +
               group(two, button(B1 + 10, bx, low, inner, capsule.BT_H, b1, capsule.GREY, p.WHITE,
                                 up_to_other + '<ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (B1 + 10, B1 + 10, B1 + 10))))
    foot = '<control type="group">%s%s</control>' % (move_to([(HAS_LINES(n), (n - MAX_LINES) * LINE) for n in range(1, MAX_LINES)]), buttons)
    title = p.label(cx + 40, cy + TITLE_Y, cw - 80, TITLE_H, '[B]$INFO[%s][/B]' % PROP('sa.title'), TITLE_FONT, p.WHITE, 'center', '<scroll>false</scroll>')
    place = move_to([('%s + %s' % (mode, HAS_LINES(n)), (tallest - ask_h(n, m)) // 2) for mode, m, n in shapes])
    return window(DIM + '<control type="group">%s%s</control>' % (place, cards + title + text + foot), B1)


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    done = []
    for name, draw in dict(TEXTURES, **{'pop_bar.png': hm.TEXTURES['pop_bar.png']}).items():
        if not (media / name).is_file():
            media.mkdir(parents=True, exist_ok=True)
            (media / name).write_bytes(draw())
            done.append(name)
    for name, text in zip(FILES, (choice(), number(), ask(), choice(900))):
        target = Path(skin) / '1080i' / name
        if not (target.is_file() and target.read_text(encoding='utf-8') == text):
            target.write_text(text, encoding='utf-8')
            done.append(name)
    return done
