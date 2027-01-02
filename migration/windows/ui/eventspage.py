"""Windows-only: What happened lately, the event log in plain words (Version 1.2 Set 2 board 10 screens 3-7, 40 Design/Boards/v1.2/settings-10-info-mockups.html,
approved by the owner 2026-12-22). Opened from System > Help and logs; it replaces Kodi's plain Event log window for that row.

IOSEvents.xml, opened by events_page.py (Windows bootstrap), which reads the app's own message history (notices.json) and sets:
  ev.mode    list | entry | clear | empty             which of the boards' four screens shows
  ev.only    1 while "Only problems" is on (the button then reads Show all)
  ev.title   the open entry's title
  ev.sub     the grey line under the title; ev.fix the fix text (ev.lines: how many lines it needs), ev.fixlabel the white button's words (no button when empty)
Rows (list 9200): label = the title, label2 = the time at the right, properties line (grey line under the title), dot (red | yellow | green | grey), pos (first |
mid | last | only: the rows are one rounded card with thin inset lines, as the Set 2 pages draw theirs).
Ids: Back 9001; list 9200; Only problems 9210, Clear the list 9211; the entry's fix 9230 and Close 9231; Clear 9240 and Cancel 9241 (focus starts on Cancel,
the safe choice); Back on the empty screen 9250. Up from the first row reaches Back; Down past the last reaches Only problems and Clear the list.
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
import setpage as sp

NAME = 'IOSEvents.xml'
W, H, M = home.W, home.H, home.M
BACK, BLUE, CARD_R, RING, FOCUS_FILL = home.BACK, home.BLUE, home.CARD_R, home.RING, home.FOCUS_FILL
LIST, ONLY, CLEAR_ALL, FIX, CLOSE, CLEAR, CANCEL, EMPTY_BACK = 9200, 9210, 9211, 9230, 9231, 9240, 9241, 9250
RED, YELLOW, GREEN, GREY_DOT = 'FFFF453A', 'FFFFD60A', 'FF30D158', 'FF8E8E93'
CARD = 'FF1C1C1E'
MODE = 'Window().Property(ev.mode)'
IS = lambda mode: 'String.IsEqual(%s,%s)' % (MODE, mode)
PROP = lambda key: '$INFO[Window().Property(%s)]' % key
ROW_H = 120                              # the board's 60 px rows (two lines)
LIST_Y = 144
BUTTONS_H = capsule.BT_H
BUTTONS_Y = H - 60 - BUTTONS_H           # the buttons sit at the foot; a long list scrolls above them
LIST_H = BUTTONS_Y - 36 - LIST_Y
LIST_W = W - 2 * M
DOT = 18
EDGE, DOT_X, TEXT_X = 36, 38, 102       # board .o: padding 12, the 12 px dot column, gap 10 (x 3)
FEW = 5                                  # up to this many rows the buttons sit right under them, as on the board
CW, CX, POP_R = 900, (W - 900) // 2, 48    # the entry and clear cards: board .pop 300 wide, 16 px corners (x 3)
TIP_LINE, MAX_LINES = 45, 5              # the fix text: 1.5 lines of 30 px, five lines at most


def _row(focused):
    here = 'Control.HasFocus(%d)' % LIST
    body = ''
    if focused:
        body += (sp.ring(0, 0, LIST_W, ROW_H, here) +      # by the row's place, as on every page (Advisor 2026-12-23)
                 sp.card_edge(LIST_W, ROW_H, p.SURFACE, '!' + here) + sp.hairline(EDGE, LIST_W - 2 * EDGE, 0, '!' + here))
    else:
        body += sp.card_edge(LIST_W, ROW_H, p.SURFACE) + sp.hairline(EDGE, LIST_W - 2 * EDGE)
    for colour, name in ((RED, 'red'), (YELLOW, 'yellow'), (GREEN, 'green'), (GREY_DOT, 'grey')):
        body += p.surface(DOT_X, (ROW_H - DOT) // 2 + 3, DOT, DOT, 'dot.png', colour, 0, '<visible>String.IsEqual(ListItem.Property(dot),%s)</visible>' % name)
    wide = LIST_W - TEXT_X - 300
    body += (p.label(TEXT_X, 17, wide, 50, '[B]$INFO[ListItem.Label][/B]', 'wd_v12_opt', p.WHITE, 'left', '<scroll>false</scroll>') +
             p.label(TEXT_X, 63, wide, 46, '$INFO[ListItem.Property(line)]', 'wd_v12_tip', p.GREY, 'left', '<scroll>false</scroll>') +
             p.label(LIST_W - EDGE - 260, 0, 260, ROW_H, '$INFO[ListItem.Label2]', 'wd_v12_tip', p.GREY, 'right', '<scroll>false</scroll>'))
    return body


def _button(ident, x, y, w, text, fill, ink, moves, visible, ring=True):
    v = '<visible>%s</visible>' % visible
    return (capsule.button(ident, x, y, w, capsule.BT_H, fill, v) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s%s</control>' % (ident, x, y, w, capsule.BT_H, moves, v) +
            capsule.words(x, y, w, capsule.BT_H, text, ink, v))


def _list():
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">200</scrolltime><onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><visible>%s</visible>'
            '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
            % (LIST, M, LIST_Y, LIST_W, LIST_H, BACK, ONLY, LIST, LIST, IS('list'), LIST_W, ROW_H, _row(False), LIST_W, ROW_H, _row(True)))


def _list_buttons():
    """Only problems and Clear the list: under the rows when there are few (the board's 5), at the foot of the screen when the list is longer."""
    (l1, l2), w2 = capsule.split(LIST_W, 2)
    v = IS('list')
    buttons = (_button(ONLY, M + l1, BUTTONS_Y, w2, '$INFO[Window().Property(ev.onlylabel)]', capsule.GREY, p.WHITE,
                       '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (LIST, ONLY, ONLY, CLEAR_ALL), v) +
               _button(CLEAR_ALL, M + l2, BUTTONS_Y, w2, 'Clear the list', capsule.GREY, RED,
                       '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (LIST, CLEAR_ALL, ONLY, CLEAR_ALL), v))
    slides = ''.join('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="String.IsEqual(Window().Property(ev.count),%d)">Conditional</animation>'
                     % (LIST_Y + n * ROW_H + 24 - BUTTONS_Y, n) for n in range(1, FEW + 1))
    return '<control type="group">%s%s</control>' % (slides, buttons)


def _slide(dy, cond):
    return '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (dy, cond)


def _card(y, h, cond=''):
    return p.surface(CX, y, CW, h, 'ev_card.png', CARD, POP_R, '<visible>%s</visible>' % cond if cond else '')


def _pop_words(y, title, line):
    return (p.label(CX + 48, y + 42, CW - 96, 51, '[B]%s[/B]' % title, 'wd_v12_title', p.WHITE, 'center', '<scroll>false</scroll>') +
            p.label(CX + 48, y + 102, CW - 96, 46, line, capsule.BODY_FONT, p.GREY, 'center', '<scroll>false</scroll>'))


def _entry():
    """Screen 4: the title, when and what, the fix lines, the white fix button and Close. One set of controls: the card grows with the fix text (ev.lines, 0 to
    MAX_LINES) and shrinks when there is no fix button, and Kodi slides the buttons to match, so no control id is there twice."""
    h, y = 493, (H - 493) // 2
    has_fix, no_fix = '!String.IsEmpty(Window().Property(ev.fixlabel))', 'String.IsEmpty(Window().Property(ev.fixlabel))'
    lines = lambda n: 'String.IsEqual(Window().Property(ev.lines),%d)' % n
    grow = lambda n: (n - 1) * TIP_LINE if n else -(TIP_LINE + 24)
    cards, centre, buttons = '', '', ''
    for n in range(MAX_LINES + 1):
        buttons += _slide(grow(n), lines(n)) if grow(n) else ''
        for shown, less in ((has_fix, 0), (no_fix, capsule.BT_H + capsule.STACK)):
            cond, more = '%s + %s' % (lines(n), shown), grow(n) - less
            cards += _card(y, h + more, cond)
            centre += _slide(-more // 2, cond) if more else ''
    x, w, fy = CX + 48, CW - 96, y + 247
    cy = fy + capsule.BT_H + capsule.STACK
    tip = ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_v12_tip</font><textcolor>%s</textcolor><align>left</align>'
           '<label>%s</label></control>' % (x + 12, y + 178, w - 24, MAX_LINES * TIP_LINE, p.GREY, PROP('ev.fix')))
    fix = _button(FIX, x, fy, w, PROP('ev.fixlabel'), p.WHITE, 'FF000000',
                  '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (BACK, CLOSE, FIX, FIX), has_fix)
    close = _button(CLOSE, x, cy, w, 'Close', capsule.GREY, p.WHITE,
                    '<onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (has_fix, FIX, BACK, CLOSE, CLOSE, CLOSE), 'true')
    return ('<control type="group"><visible>%s</visible>%s%s%s%s<control type="group">%s%s<control type="group">%s%s</control></control></control>'
            % (IS('entry'), centre, cards, _pop_words(y, PROP('ev.title'), PROP('ev.sub')), tip, buttons, fix, _slide(-(capsule.BT_H + capsule.STACK), no_fix), close))


def _clear():
    """Screen 5: "Clear the list?", the words, Clear (red) and Cancel; focus starts on Cancel."""
    h, y = 424, (H - 424) // 2
    x, w, by = CX + 48, CW - 96, y + 178
    moves = '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>'
    return ('<control type="group"><visible>%s</visible>%s%s%s%s</control>' % (
        IS('clear'), _card(y, h), _pop_words(y, 'Clear the list?', 'All entries are removed. This cannot be undone.'),
        _button(CLEAR, x, by, w, 'Clear', capsule.GREY, RED, moves % (BACK, CANCEL, CLEAR, CLEAR), 'true'),
        _button(CANCEL, x, by + capsule.BT_H + capsule.STACK, w, 'Cancel', capsule.GREY, p.WHITE, moves % (CLEAR, CANCEL, CANCEL, CANCEL), 'true')))


def _empty():
    """Screen 7: Nothing to show, and a white Back."""
    cond = IS('empty')
    bw = 660
    return (p.label(0, 337, W, 80, '[B]Nothing to show[/B]', 'wd_v12_head', p.WHITE, 'center', '<scroll>false</scroll><visible>%s</visible>' % cond) +
            _button(EMPTY_BACK, (W - bw) // 2, 455, bw, 'Back', p.WHITE, 'FF000000',
                    '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (BACK, EMPTY_BACK, EMPTY_BACK, EMPTY_BACK), cond))


def page():
    dim = '<animation effect="fade" start="100" end="38" time="0" condition="%s | %s">Conditional</animation>' % (IS('entry'), IS('clear'))
    down = ''.join('<ondown condition="%s">%d</ondown>' % (IS(m), t) for m, t in (('list', LIST), ('entry', CLOSE), ('clear', CANCEL), ('empty', EMPTY_BACK)))
    title = ('<control type="group">%s' % dim + p.label(M + 78 + 30, 36, 1300, 78, '[B]What happened lately[/B]', 'wd_s_title', p.WHITE, 'left', '<aligny>center</aligny>') + sp.back_button(down, BACK, '', M) + '</control>')
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + title + _list() + _list_buttons() + _entry() + _clear() + _empty())
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows What happened lately (Version 1.2 board settings-10 screens 3-7) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>2</zorder>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><controls>%s</controls></window>\n' % (LIST, body))


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    done = []
    for name, draw in dict(sp.TEXTURES, **{'ev_card.png': lambda: p.rounded(104, 104, POP_R)}).items():
        target = media / name
        if not target.is_file() or target.read_bytes() != draw():
            media.mkdir(parents=True, exist_ok=True)
            target.write_bytes(draw())
            done.append(name)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return done
    target.write_text(text, encoding='utf-8')
    return done + [NAME]
