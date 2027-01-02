"""Windows-only desktop Library (1080i/IOSLibraryFiles.xml) for the 1920x1080 canvas.

Owner-approved mockup of 2026-12-13 (docs/design/windows-library-transfers-mockups.html, Board C): a poster grid that fills the window instead of the phone's
list column. One toolbar row (TV Shows / Movies switch, the storage card as one slim bar, Sort, Search) over six posters across. Under each poster: the
whole title (it wraps, never cut), one grey line and one state chip. Only the grid is drawn here (the phone's list view and its switch are not): the page
script (library_manager.py) draws the grid on Windows. Same ids and properties as the phone page. Nothing in the shared sources is edited.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import status_ui as u
import library_files_page as lp

W, H = 1920, 1080
M = 72
FULL = W - 2 * M
COLS = 6
GAP = 24
CELL_W = (FULL - (COLS - 1) * GAP) // COLS          # 276
POSTER_H = int(CELL_W * 1.5)                        # 2:3
TEXT_H = 150                                        # title (two lines), the grey line, the state chip
CELL_H = POSTER_H + TEXT_H
TOOL_Y, TOOL_H = 150, 80
LIST_TOP = TOOL_Y + TOOL_H + 24
TABS_W = 400
SEARCH_W, SORT_W = 230, 250
STORE_X = M + TABS_W + GAP
STORE_W = FULL - TABS_W - SEARCH_W - SORT_W - 3 * GAP
CHIP_COLORS = lp.CHIP_COLORS


def tab(ident, x, w, label, key):
    on = 'String.IsEqual(Window().Property(tab),%s)' % key
    return (p.image(x, 4, w, TOOL_H - 8, p.MEDIA + 'r27.png', u.SEG_GREY, '<visible>%s</visible>' % on, border=27) +
            '<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><label>%s</label>'
            '<font>wd_button</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus colordiffuse="22FFFFFF" border="27">%sr27.png</texturefocus><texturenofocus /></control>' % (
                ident, x, w, TOOL_H, p.e(label), p.WHITE, p.WHITE, p.MEDIA))


def drawn_again(filled):
    """A short fade once a button's words are there. Kodi gives a button that is as wide as its words the width of the words before, so a word that came later stood as "..." until something
    else made it draw again (HOME PC, 2027-01-01: the "All ready" chip)."""
    return '<animation effect="fade" start="0" end="100" time="200" condition="%s">Conditional</animation>' % filled


def chip(k, x, y, w):
    """One small state pill, coloured by its state (the same properties as the phone's poster badge)."""
    out = ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>40</height><orientation>horizontal</orientation>'
           '<usecontrolcoords>true</usecontrolcoords>%s' % (x, y, w, drawn_again(u.has(k + 'badge'))))
    for name, tint in CHIP_COLORS:
        out += ('<control type="button"><width min="60" max="%d">auto</width><height>40</height><label>%s</label><font>wd_s_chip</font>'
                '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><textoffsetx>14</textoffsetx><aligny>center</aligny>'
                '<texturenofocus border="21" colordiffuse="2E%s">%sr21.png</texturenofocus><texturefocus border="21" colordiffuse="2E%s">%sr21.png</texturefocus>'
                '<enable>false</enable><disabledcolor>%s</disabledcolor><visible>String.IsEqual(Window().Property(%sbadgec),%s)</visible></control>') % (
            w, u.P(k + 'badge'), tint, tint, tint[2:], p.MEDIA, tint[2:], p.MEDIA, tint, k, name)
    return out + '</control>'


def cell(n, x):
    k = 'mov.%d.' % n
    out = p.image(x, 0, CELL_W, POSTER_H, p.MEDIA + 'poster16.png', 'FF2C2C2E')
    out += p.image(x, 0, CELL_W, POSTER_H, u.P(k + 'art'), 'FFFFFFFF', aspect='>scale', diffuse=p.MEDIA + 'poster16.png')
    out += p.textbox(x + 12, POSTER_H // 2 - 50, CELL_W - 24, 100, u.P(k + 'title'), 'wd_caption', p.GREY).replace(
        '<control type="textbox">', '<control type="textbox"><visible>String.IsEmpty(Window().Property(%sart))</visible>' % k, 1).replace('<aligny>top</aligny>', '<aligny>center</aligny>')
    out += p.textbox(x, POSTER_H + 10, CELL_W, 66, u.P(k + 'title'), 'wd_button', p.WHITE)
    out += u.text(p, x, POSTER_H + 76, CELL_W, 32, u.P(k + 'sub'), 'wd_s_sub', p.GREY)
    out += chip(k, x, POSTER_H + 108, CELL_W)
    out += ('<control type="button" id="%d"><left>%d</left><top>-6</top><width>%d</width><height>%d</height><label></label>'
            '<texturefocus colordiffuse="2EFFFFFF" border="21">%sr21.png</texturefocus><texturenofocus />%s</control>') % (
        lp.MOVIE + n, x - 6, CELL_W + 12, CELL_H + 6, p.MEDIA, '')
    return '<control type="group"><visible>%s</visible>%s</control>' % (u.has(k + 'title'), out)


def grid():
    out = ''
    for r in range((lp.SLOTS + COLS - 1) // COLS):
        body = ''.join(cell(r * COLS + c, M + c * (CELL_W + GAP)) for c in range(COLS) if r * COLS + c < lp.SLOTS)
        out += '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (W, CELL_H + 40, u.has('mov.%d.title' % (r * COLS)), body)
    return out


def toolbar():
    out = '<control type="group"><left>0</left><top>%d</top>' % TOOL_Y
    out += u.card(p, M, 0, TABS_W, TOOL_H, u.SURF2) + tab(lp.TAB_SHOWS, M, TABS_W // 2, 'TV Shows', 'tv') + tab(lp.TAB_MOVIES, M + TABS_W // 2, TABS_W // 2, 'Movies', 'movie')
    # The storage card: one slim bar (the library of the quota, or Kodi over everything used), its line at the left and the free space at the right.
    quota = u.has('store.quota')
    bar_x, bar_w = STORE_X + 330, STORE_W - 330 - 280
    out += u.card(p, STORE_X, 0, STORE_W, TOOL_H) + u.tap(p, lp.STORE, STORE_X, 0, STORE_W, TOOL_H)
    out += u.text(p, STORE_X + 24, 0, 300, TOOL_H, u.P('store.line'), 'wd_body', p.WHITE)
    out += u.group(p, 14, u.id_bar(p, lp.STORE_BAR, bar_x, TOOL_H // 2 - 7, bar_w, 14, u.BLUE, texture='pill21.png', border=10), u.neg(quota))
    out += u.group(p, 14, u.id_bar(p, lp.STORE_USED, bar_x, TOOL_H // 2 - 7, bar_w, 14, 'FF8E8E93', texture='pill21.png', border=10) +
                   u.id_bar(p, lp.STORE_OURS, bar_x, TOOL_H // 2 - 7, bar_w, 14, u.BLUE, track='01000000', texture='pill21.png', border=10), quota)
    low = u.has('store.low')
    out += u.group(p, TOOL_H, u.text(p, STORE_X + STORE_W - 24 - 260, 0, 260, TOOL_H, u.P('store.free'), 'wd_caption', p.GREY, 'right'), u.neg(low) + ' + ' + quota)
    # without figures it is a sentence ("Space left is not available right now."), cut on one line: two lines
    out += u.group(p, TOOL_H, p.textbox(STORE_X + STORE_W - 24 - 260, 0, 260, TOOL_H, u.P('store.free'), 'wd_caption', p.GREY).replace('<label>', '<align>right</align><aligny>center</aligny><label>', 1), u.neg(quota))
    out += u.group(p, TOOL_H, u.text(p, STORE_X + STORE_W - 24 - 260, 0, 260, TOOL_H, u.P('store.free'), 'wd_caption', 'FFFF9F0A', 'right'), low)
    sort_x = STORE_X + STORE_W + GAP
    out += u.card(p, sort_x, 0, SORT_W, TOOL_H, u.SURF2) + u.tap(p, lp.SORT, sort_x, 0, SORT_W, TOOL_H)
    out += u.text(p, sort_x + 20, 0, SORT_W - 40, TOOL_H, u.P('sort.label'), 'wd_body', p.WHITE, 'center')
    search_x = sort_x + SORT_W + GAP
    out += u.card(p, search_x, 0, SEARCH_W, TOOL_H, u.SURF2) + u.tap(p, lp.SEARCH, search_x, 0, SEARCH_W, TOOL_H)
    out += u.group(p, TOOL_H, u.text(p, search_x + 20, 0, SEARCH_W - 40, TOOL_H, u.P('search'), 'wd_body', p.WHITE, 'center'), u.has('search'))
    out += u.group(p, TOOL_H, u.text(p, search_x + 20, 0, SEARCH_W - 40, TOOL_H, 'Search', 'wd_body', p.WHITE, 'center'), u.neg(u.has('search')))
    return out + '</control>'


def xml():
    head = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    head += p.nav_button(lp.BACK, M - 10 + 18, 16, 'chevron-left.png', [('true', 'Close')])
    head += u.text(p, M + 118, 32, 800, 76, 'Library', 'wd_page') + u.text(p, M + 118, 100, 800, 40, u.P('title'), 'wd_caption', p.GREY)
    items = grid()
    items += u.group(p, 160, u.text(p, M, 30, FULL, 100, u.P('empty'), 'wd_body', p.GREY, 'center'), u.has('empty'))
    items += '<control type="group"><width>%d</width><height>160</height></control>' % W
    lst = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>' % (
               lp.LIST, LIST_TOP, W, H - LIST_TOP, items))
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Library, Windows desktop (mockup of 2026-12-13, Board C) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>' % (lp.TAB_SHOWS, head + toolbar() + lst))
    root = ET.fromstring(text)
    tools = [lp.TAB_SHOWS, lp.TAB_MOVIES, lp.STORE, lp.SORT, lp.SEARCH]
    first_row = [lp.TAB_SHOWS, lp.TAB_MOVIES, lp.STORE, lp.STORE, lp.SORT, lp.SEARCH]
    for node in root.iter('control'):
        ident = node.get('id')
        if not ident or not ident.isdigit():
            continue
        ident = int(ident)
        if ident == lp.BACK:
            ET.SubElement(node, 'ondown').text = str(lp.TAB_SHOWS)
        elif ident in tools:
            i = tools.index(ident)
            ET.SubElement(node, 'onup').text = str(lp.BACK)
            ET.SubElement(node, 'ondown').text = str(lp.MOVIE + min(i if i < 3 else i + 1, COLS - 1))
            if i > 0:
                ET.SubElement(node, 'onleft').text = str(tools[i - 1])
            if i < len(tools) - 1:
                ET.SubElement(node, 'onright').text = str(tools[i + 1])
        elif lp.MOVIE <= ident < lp.MOVIE + lp.SLOTS:
            # PC #127: Left, Right and Down did nothing from a poster (rows sit in separate groups of a list); every move is linked by hand.
            n = ident - lp.MOVIE
            column = n % COLS
            ET.SubElement(node, 'onup').text = str(first_row[column] if n < COLS else lp.MOVIE + n - COLS)
            if n + COLS < lp.SLOTS:
                ET.SubElement(node, 'ondown').text = str(lp.MOVIE + n + COLS)
            if column > 0:
                ET.SubElement(node, 'onleft').text = str(lp.MOVIE + n - 1)
            if column < COLS - 1 and n + 1 < lp.SLOTS:
                ET.SubElement(node, 'onright').text = str(lp.MOVIE + n + 1)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode')


def install(skin):
    (Path(skin) / '1080i' / lp.WINDOW).write_text(xml(), encoding='utf-8')
    return [lp.WINDOW]
