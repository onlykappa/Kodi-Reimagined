"""Windows-only: What happened lately, the event log in plain words (Version 1.2 Set 2 board 10 screens 3-7, 40 Design/Boards/v1.2/settings-10-info-mockups.html,
approved by the owner 2026-12-22). Opened from System > Help and logs; it replaces Kodi's plain Event log window for that row.

IOSEvents.xml, opened by events_page.py (Windows bootstrap), which reads the app's own message history (notices.json) and sets:
  ev.mode    list | entry | clear | empty             which of the boards' four screens shows
  ev.only    1 while "Only problems" is on (the button then reads Show all)
  ev.title, ev.when, ev.line   the open entry's title, "Today 18:40" and its grey line
  ev.fix     the one fix line under it, ev.fixlabel the white button's words (no button when empty)
Rows (list 9200): label = the title, label2 = the time at the right, properties line (grey line under the title), dot (red | yellow | green | grey), pos (first |
mid | last | only: the rows are one rounded card with thin inset lines, as the Set 2 pages draw theirs).
Ids: Back 9001; list 9200; Only problems 9210, Clear the list 9211; the entry's fix 9230 and Close 9231; Clear 9240 and Cancel 9241 (focus starts on Cancel,
the safe choice); Back on the empty screen 9250. Up from the first row reaches Back; Down past the last reaches Only problems and Clear the list.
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
FEW = 5                                  # up to this many rows the buttons sit right under them, as on the board
CW = 900                                 # the entry and clear cards (board 300 / 3)


def _row(focused):
    here = 'Control.HasFocus(%d)' % LIST
    body = ''
    if focused:
        body += (p.surface(0, 0, LIST_W, ROW_H, 'round_s.png', BLUE, CARD_R, '<visible>%s</visible>' % here) +
                 p.surface(RING, RING, LIST_W - 2 * RING, ROW_H - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING, '<visible>%s</visible>' % here) +
                 sp.card_edge(LIST_W, ROW_H, p.SURFACE, '!' + here) + sp.hairline(48, LIST_W - 96, 0, '!' + here))
    else:
        body += sp.card_edge(LIST_W, ROW_H, p.SURFACE) + sp.hairline(48, LIST_W - 96)
    for colour, name in ((RED, 'red'), (YELLOW, 'yellow'), (GREEN, 'green'), (GREY_DOT, 'grey')):
        body += p.surface(48, (ROW_H - DOT) // 2, DOT, DOT, 'dot.png', colour, DOT // 2, '<visible>String.IsEqual(ListItem.Property(dot),%s)</visible>' % name)
    body += (p.label(100, 14, LIST_W - 100 - 260, 50, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>') +
             p.label(100, 62, LIST_W - 100 - 260, 44, '$INFO[ListItem.Property(line)]', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
             p.label(LIST_W - 48 - 240, 0, 240, ROW_H, '$INFO[ListItem.Label2]', capsule.BODY_FONT, p.GREY, 'right', '<scroll>false</scroll>'))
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
                     % (LIST_Y + n * ROW_H + 36 - BUTTONS_Y, n) for n in range(1, FEW + 1))
    return '<control type="group">%s%s</control>' % (slides, buttons)


def _card(h, cond):
    x, y = (W - CW) // 2, (H - h) // 2 + 40
    return x, y, p.surface(x, y, CW, h, 'round_s.png', CARD, CARD_R, '<visible>%s</visible>' % cond)


def _entry():
    """Screen 4: the title, when and what, the one fix line, the white fix button and Close."""
    cond = IS('entry')
    inner = CW - 2 * 64
    has_fix = '!String.IsEmpty(Window().Property(ev.fixlabel))'
    no_fix = 'String.IsEmpty(Window().Property(ev.fixlabel))'
    out = ''
    for h, shown in ((560, '%s + %s' % (cond, has_fix)), (440, '%s + %s' % (cond, no_fix))):
        x, y, card = _card(h, shown)
        v = '<visible>%s</visible>' % shown
        out += card
        out += p.label(x + 40, y + 44, CW - 80, 60, '[B]%s[/B]' % PROP('ev.title'), 'wd_v12_title', p.WHITE, 'center', '<scroll>false</scroll>' + v)
        out += p.label(x + 40, y + 108, CW - 80, 46, '$INFO[Window().Property(ev.when)] \u00b7 $INFO[Window().Property(ev.line)]', capsule.BODY_FONT, p.GREY, 'center', '<scroll>false</scroll>' + v)
        out += ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>110</height><font>%s</font><textcolor>%s</textcolor><align>left</align>'
                '<label>%s</label>%s</control>' % (x + 64, y + 176, inner, capsule.BODY_FONT, p.GREY, PROP('ev.fix'), v))
        fy = y + h - 64 - capsule.BT_H * 2 - capsule.STACK if shown.endswith(has_fix) else None
        if fy is not None:
            out += _button(FIX, x + 64, fy, inner, '$INFO[Window().Property(ev.fixlabel)]', p.WHITE, 'FF000000',
                           '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (FIX, CLOSE, FIX, FIX), shown)
            cy = fy + capsule.BT_H + capsule.STACK
            ups = FIX
        else:
            cy = y + h - 64 - capsule.BT_H
            ups = CLOSE
        out += _button(CLOSE, x + 64, cy, inner, 'Close', capsule.GREY, p.WHITE,
                       '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (ups if shown.endswith(has_fix) else BACK, CLOSE, CLOSE, CLOSE), shown)
    return out


def _clear():
    """Screen 5: "Clear the list?", the words, Clear (red) and Cancel; focus starts on Cancel."""
    cond = IS('clear')
    h = 470
    x, y, card = _card(h, cond)
    v = '<visible>%s</visible>' % cond
    inner = CW - 2 * 64
    out = card
    out += p.label(x + 40, y + 48, CW - 80, 60, '[B]Clear the list?[/B]', 'wd_v12_title', p.WHITE, 'center', '<scroll>false</scroll>' + v)
    out += p.label(x + 40, y + 112, CW - 80, 46, 'All entries are removed. This cannot be undone.', capsule.BODY_FONT, p.GREY, 'center', '<scroll>false</scroll>' + v)
    by = y + 200
    out += _button(CLEAR, x + 64, by, inner, 'Clear', capsule.GREY, RED, '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (BACK, CANCEL, CLEAR, CLEAR), cond)
    out += _button(CANCEL, x + 64, by + capsule.BT_H + capsule.STACK, inner, 'Cancel', capsule.GREY, p.WHITE,
                   '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (CLEAR, CANCEL, CANCEL, CANCEL), cond)
    return out


def _empty():
    """Screen 7: Nothing to show, and a white Back."""
    cond = IS('empty')
    v = '<visible>%s</visible>' % cond
    out = p.label(0, 400, W, 80, '[B]Nothing to show[/B]', 'wd_s_title', p.WHITE, 'center', '<scroll>false</scroll>' + v)
    bw = 600
    out += _button(EMPTY_BACK, (W - bw) // 2, 520, bw, 'Back', p.WHITE, 'FF000000', '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (BACK, EMPTY_BACK, EMPTY_BACK, EMPTY_BACK), cond)
    return out


def page():
    dim = '<animation effect="fade" start="100" end="40" time="0" condition="![%s]">Conditional</animation>' % IS('list')
    title = ('<control type="group">%s' % dim + p.label(M + 78 + 30, 36, 1300, 78, '[B]What happened lately[/B]', 'wd_s_title', p.WHITE, 'left', '<aligny>center</aligny>') + '</control>')
    down = ''.join('<ondown condition="%s">%d</ondown>' % (IS(m), t) for m, t in (('list', LIST), ('entry', CLOSE), ('clear', CANCEL), ('empty', EMPTY_BACK)))
    back = home.back(down, BACK, '', M)
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + back + title + _list() + _list_buttons() + _entry() + _clear() + _empty())
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows What happened lately (Version 1.2 board settings-10 screens 3-7) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>2</zorder>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><controls>%s</controls></window>\n' % (LIST, body))


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    done = []
    for name, draw in sp.TEXTURES.items():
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
