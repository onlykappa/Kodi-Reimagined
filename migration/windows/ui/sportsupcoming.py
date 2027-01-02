"""Windows-only desktop Sports > Upcoming (1080i/IOSSportsUpcoming.xml and IOSSportsUpcomingLong.xml) for the 1920x1080 canvas.

Approved board 2026-12-17 (windows-sports-upcoming-round-3.html and the View all board): the next 7 days, a day at a time, each day split by league. A league's
header names it; its first 3 games are full-width rows (away team and record, crest, the start time, crest, home team and record); a blue "View all N games" row
opens that league for that day in place. No sources anywhere, no day totals, no pills, no side panel. A game leaves the page at its start time (it is in Live
Now from then, sports_espn.parse). A missing crest is a round badge with the team's letters, never an empty box. Back, Refresh (9002) and "League selection" at
the top; the wheel and the scroll bar come from wide.add_scrollbar. The page script is the shared sports_upcoming.py (desktop rows: model(desk=True)).
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import status_ui as u
import sports_upcoming_page as up
import sports_edit_button as edit_button

W, H = 1920, 1080
M = 72
FULL = W - 2 * M
CX = W // 2
TOP = 170
DAY_H, LG_H, ROW_H, MORE_H = 100, 76, 150, 110
CREST = 84
NAME_W = 480
TIME_W = 300
TAP0 = 47000               # sports_upcoming.DESK_TAP
BLUE = 'FF0A84FF'


def edit_width():
    """360 for "League selection" once sports_edit_button.xml takes a width (the leagues branch), else the 250 of "Edit"."""
    import inspect
    return 360 if 'w' in inspect.signature(edit_button.xml).parameters else edit_button.W


def edit_xml(x, y):
    return edit_button.xml(p, x, y, w=edit_width()) if edit_width() != edit_button.W else edit_button.xml(p, x, y)


def grp(height, body, cond='true'):
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (W, height, cond, body)


def side(key, t, top=0):
    """A team: crest next to the time, name and record beyond it. No crest: a round badge with the team's letters."""
    k = key + t + '.'
    away = t == 'away'
    cx = CX - TIME_W // 2 - 30 - CREST if away else CX + TIME_W // 2 + 30
    nx = cx - 24 - NAME_W if away else cx + CREST + 24
    align = 'right' if away else 'left'
    gone = u.neg(u.has(k + 'logo'))
    out = p.image(cx, 33, CREST, CREST, u.P(k + 'logo'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has(k + 'logo'))
    out += p.image(cx, 33, CREST, CREST, p.MEDIA + 'avatar_s.png', '33EBEBF5', '<aspectratio>stretch</aspectratio><visible>%s</visible>' % gone)
    out += u.text(p, cx, 33, CREST, CREST, u.P(k + 'code'), 'wd_caption', p.WHITE, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % gone, 1)
    out += u.text(p, nx, 32, NAME_W, 54, u.P(k + 'name'), 'wd_action', p.WHITE, align)
    out += u.text(p, nx, 86, NAME_W, 40, u.P(k + 'rec'), 'wd_caption', p.GREY, align)
    return out


def game_row(key):
    body = p.image(M, 8, FULL, ROW_H - 16, p.MEDIA + 'row_only.png', p.SURFACE, border=43)
    two = 'String.IsEqual(Window().Property(%slines),1)' % key
    teams = side(key, 'away') + side(key, 'home')
    teams += u.text(p, CX - TIME_W // 2, 38, TIME_W, 44, u.P(key + 'clock'), 'wd_action', p.WHITE, 'center')
    teams += u.text(p, CX - TIME_W // 2, 84, TIME_W, 36, u.P(key + 'tag'), 'wd_caption', p.GREY, 'center')
    event = p.image(CX - CREST // 2, 12, CREST - 20, CREST - 20, u.P(key + 'event.logo'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has(key + 'event.logo'))
    event += u.text(p, M + 40, 70, FULL - 80, 40, u.P(key + 'title'), 'wd_action', p.WHITE, 'center')
    event += u.text(p, M + 40, 108, FULL - 80, 34, u.P(key + 'evline'), 'wd_caption', p.GREY, 'center')
    return grp(ROW_H, body + grp(ROW_H, teams, two) + grp(ROW_H, event, 'String.IsEqual(Window().Property(%slines),2)' % key),
               'String.IsEqual(Window().Property(%slines),1) | String.IsEqual(Window().Property(%slines),2)' % (key, key))


def more_row(key):
    body = p.image(M, 8, FULL, MORE_H - 16, p.MEDIA + 'row_only.png', '260A84FF', border=43)
    body += u.text(p, M + 40, 8, FULL - 160, MORE_H - 16, u.P(key + 'vtext'), 'wd_action', BLUE)
    body += u.text(p, M + FULL - 90, 8, 60, MORE_H - 16, '›', 'wd_heading', BLUE, 'right')
    return grp(MORE_H, body, 'String.IsEqual(Window().Property(%slines),3)' % key)


def tap(ident, height, w=FULL):
    button = ('<control type="button" id="%d"><left>%d</left><top>8</top><width>%d</width><height>%d</height><label></label>'
              '<texturefocus colordiffuse="22FFFFFF" border="43">%srow_only.png</texturefocus><texturenofocus /></control>') % (ident, M, w, height - 16, p.MEDIA)
    if height == MORE_H:   # "View all N games" is a text link: while focused a thin accent bar under it makes clear Enter opens it
        button += p.image(M + 40, MORE_H // 2 + 24, 320, 4, p.MEDIA + 'white.png', 'FF4EA1FF', '<visible>Control.HasFocus(%d)</visible>' % ident)
    return button


def slot(n):
    key = 'row.%d.' % n
    day = grp(DAY_H, u.text(p, M + 16, 36, 900, 56, u.P(key + 'day'), 'wd_heading', p.WHITE), u.has(key + 'day'))
    league = grp(LG_H, u.text(p, M + 16, 20, 1200, 46, u.P(key + 'lg'), 'wd_action', p.GREY), u.has(key + 'lg'))
    games = 'String.IsEqual(Window().Property(%slines),1) | String.IsEqual(Window().Property(%slines),2)' % (key, key)
    more = 'String.IsEqual(Window().Property(%slines),3)' % key
    # the row drawing and its tap area share one group per height, so the one tap id is on screen once
    row = '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s%s</control>' % (W, ROW_H, games, _inner(game_row(key)), tap(TAP0 + 2 * n, ROW_H))
    row += '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s%s</control>' % (W, MORE_H, more, _inner(more_row(key)), tap(TAP0 + 2 * n + 1, MORE_H))
    return day + league + row


def _inner(text):
    """The body of a grp(...) group, so a row can share one group with its tap area."""
    root = ET.fromstring(text)
    return ''.join(ET.tostring(c, encoding='unicode') for c in root.findall('control'))


def page(slots):
    ok = 'String.IsEqual(Window().Property(state),ready) | String.IsEqual(Window().Property(state),loading)'
    head = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    head += p.nav_button(up.BACK, M - 10 + 18, 16, 'chevron-left.png', 'Close')
    head += u.text(p, M + 90, 32, 800, 76, 'Upcoming', 'wd_page') + u.text(p, M + 90, 100, 1000, 40, u.P('subtitle'), 'wd_caption', p.GREY)
    head += ('<control type="button" id="%d"><left>%d</left><top>40</top><width>190</width><height>78</height><label>Refresh</label><font>wd_action</font>'
             '<textcolor>FF0A84FF</textcolor><focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny>'
             '<texturefocus colordiffuse="33FFFFFF" border="39">%spill_72.png</texturefocus><texturenofocus colordiffuse="2A0A84FF" border="39">%spill_72.png</texturenofocus></control>'
             % (up.REFRESH, W - M - edit_width() - 20 - 190, p.MEDIA, p.MEDIA))
    head += edit_xml(W - M - edit_width(), 40)
    items = ''.join(slot(n) for n in range(slots)) + grp(160, '')
    lst = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><visible>%s</visible><scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>'
           % (up.LIST, TOP, W, H - TOP, ok, items))
    empty = p.icon((W - 100) // 2, 330, 100, 'basketball.png', p.GREY)
    empty += u.text(p, M, 450, FULL, 60, u.P('empty.title'), 'wd_heading', p.WHITE, 'center')
    empty += p.label(M + 300, 510, FULL - 600, 50, u.P('empty.text'), 'wd_body', p.GREY, 'center', '<wrapmultiline>false</wrapmultiline><scroll>false</scroll>')
    empty += ('<control type="button" id="%d"><left>%d</left><top>600</top><width>340</width><height>96</height><label>Try again</label><font>wd_action</font>'
              '<textcolor>FF000000</textcolor><focusedcolor>FF000000</focusedcolor><align>center</align><aligny>center</aligny>'
              '<texturefocus border="48">%spill_96.png</texturefocus><texturenofocus colordiffuse="CCFFFFFF" border="48">%spill_96.png</texturenofocus></control>'
              % (up.RETRY, (W - 340) // 2, p.MEDIA, p.MEDIA))
    stat = lambda s: 'String.IsEqual(Window().Property(state),%s)' % s
    body = head + lst + '<control type="group"><visible>%s | %s</visible>%s</control>' % (stat('empty'), stat('error'), empty)
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Sports Upcoming, Windows desktop (approved board 2026-12-17, round 3) -->\n'
            '<window><defaultcontrol always="false">%d</defaultcontrol><controls>%s</controls></window>' % (up.BACK, body))
    root = ET.fromstring(text)
    # Down / Up between the rows (a button inside a group of a grouplist does not find the next one by itself; see sportslive.xml()). A row's Down goes to the next
    # slot that has a row; the first row's Up goes back to the Back arrow.
    seen = {}
    for node in root.iter('control'):
        ident = node.get('id', '')
        if ident.isdigit() and TAP0 <= int(ident) < TAP0 + 2 * slots:
            seen[int(ident)] = node
    lines = lambda n, *values: ' | '.join('String.IsEqual(Window().Property(row.%d.lines),%s)' % (n, v) for v in values)
    for n in range(slots):
        for ident, node in ((TAP0 + 2 * n, seen.get(TAP0 + 2 * n)), (TAP0 + 2 * n + 1, seen.get(TAP0 + 2 * n + 1))):
            if node is None:
                continue
            if n + 1 < slots:
                for values, target in (((1, 2), TAP0 + 2 * n + 2), ((3,), TAP0 + 2 * n + 3)):
                    down = ET.SubElement(node, 'ondown')
                    down.set('condition', lines(n + 1, *values))
                    down.text = 'SetFocus(%d)' % target
            if n:
                for values, target in (((1, 2), TAP0 + 2 * n - 2), ((3,), TAP0 + 2 * n - 1)):
                    prev = ET.SubElement(node, 'onup')
                    prev.set('condition', lines(n - 1, *values))
                    prev.text = 'SetFocus(%d)' % target
            else:
                ET.SubElement(node, 'onup').text = str(up.BACK)
    # The header row (Back, Refresh, League selection): Left / Right along it, Down into the first game (nothing else named a way down, so the keys did nothing: PC test 2026-12-17)
    by_id = {int(n.get('id')): n for n in root.iter('control') if n.get('id', '').isdigit()}
    header = [i for i in (up.BACK, up.REFRESH, edit_button.ID) if i in by_id]
    for k, ident in enumerate(header):
        if k:
            ET.SubElement(by_id[ident], 'onleft').text = str(header[k - 1])
        if k + 1 < len(header):
            ET.SubElement(by_id[ident], 'onright').text = str(header[k + 1])
        if TAP0 in by_id:
            ET.SubElement(by_id[ident], 'ondown').text = str(TAP0)
    import wide
    return wide.add_scrollbar('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode'))


def install(skin):
    (Path(skin) / '1080i' / up.WINDOW).write_text(page(up.SLOTS_SHORT), encoding='utf-8')
    (Path(skin) / '1080i' / up.WINDOW_LONG).write_text(page(up.SLOTS), encoding='utf-8')
    return [up.WINDOW, up.WINDOW_LONG]
