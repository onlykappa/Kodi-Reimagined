"""Windows-only desktop Sports > Live Now (1080i/IOSSportsLive.xml) for the 1920x1080 canvas.

Owner-approved mockup of 2026-12-13 (docs/design/windows-sports-live-now-mockups.html, Board 1): one wide column. The leagues stack, each under its
name and game count, and every game is a full-width row: the away team (name and record, crest on the inside) at the left, a red LIVE tag, the score,
the clock and a thin bar for how much of the game is played in the middle, the home team at the right and a chevron. The focused row is lightly
lit. The page script (sports_live.py) fills it unchanged: same properties, same ids (back, the list, a tap area per row, a progress bar per row).
The mockup's "N sources" is not drawn: the page has no sources count to show (they are listed on the game page).
Nothing in the shared sources is edited.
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
import sports_page as sp
import sports_live_page as sl

W, H = 1920, 1080
M = 72
FULL = W - 2 * M                              # 1776
CX = W // 2
TOP = 170
ROW_H = 180
HEAD_H = 96
MID_W = 380                                   # the score column
CREST = 88
NAME_W = 500
RED = sl.RED
GAMES = sl.GAMES


def tap(ident, x, y, w, h):
    """The row's tap area: a lit card when it has the focus (keyboard and remote), nothing when it has not."""
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
            '<texturefocus colordiffuse="22FFFFFF" border="43">%srow_only.png</texturefocus><texturenofocus /></control>') % (ident, x, y, w, h, p.MEDIA)


def league_header(g, prefix='g.'):
    key = prefix + '%d.' % g
    body = u.text(p, M + 16, 34, 900, 56, u.P(key + 'gn'), 'wd_heading', p.WHITE)
    body += u.text(p, M + FULL - 16 - 400, 40, 400, 44, u.P(key + 'gc'), 'wd_caption', p.GREY, 'right')
    return grp(HEAD_H, body, u.has(key + 'gn'))


def grp(height, body, cond='true'):
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (W, height, cond, body)


def live_tag(key, y, extra=''):
    return sl._live_tag(p, key, CX - MID_W // 2, y, MID_W, extra)


def team(key, t):
    """One side: the crest next to the middle block, the name and record beyond it (right-aligned on the away side, left-aligned on the home side)."""
    k = key + t + '.'
    away = t == 'a'
    cx = CX - MID_W // 2 - 30 - CREST if away else CX + MID_W // 2 + 30
    nx = cx - 24 - NAME_W if away else cx + CREST + 24
    align = 'right' if away else 'left'
    out = p.image(cx, 46, CREST, CREST, u.P(k + 'crest'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has(k + 'crest'))
    # No logo (missing or not loaded yet): a round badge with the team's letters, never an empty box or ring (owner 2026-12-17)
    gone = u.neg(u.has(k + 'crest'))
    out += p.image(cx, 46, CREST, CREST, p.MEDIA + 'avatar_s.png', '33EBEBF5', '<aspectratio>stretch</aspectratio><visible>%s</visible>' % gone)
    out += u.text(p, cx, 46, CREST, CREST, u.P(k + 'code'), 'wd_caption', p.WHITE, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % gone, 1)
    out += u.text(p, nx, 38, NAME_W, 54, u.P(k + 'short'), 'wd_action', p.WHITE, align)
    out += u.text(p, nx, 92, NAME_W, 40, u.P(k + 'rec'), 'wd_caption', p.GREY, align)
    return out


def row(g, prefix='g.'):
    """One live game row. prefix: the property family ('g.' on Live Now, 'l.' on a league page, which reuses the row as it is)."""
    key = prefix + '%d.' % g
    P = u.P
    mid = sl.row_back(p, key, FULL, ROW_H, M)
    mid += team(key, 'a') + team(key, 'h')
    half = 'String.IsEqual(Window().Property(%shalf),true)' % key
    mid += u.text(p, CX - MID_W // 2, 14, MID_W, 40, 'HALFTIME', 'p_cap', p.GREY, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % half, 1)
    wide = 'String.IsEqual(Window().Property(%swide),true)' % key
    gap = 30                                                   # the score is two numbers round a short bar: the condensed font has digits only (no dash)
    mid += p.image(CX - 11, 40 + 40 - 2, 22, 6, p.MEDIA + 'white.png', p.WHITE)
    for font, cond in (('p_score_m', u.neg(wide)), ('p_score_s', wide)):
        extra = '<scroll>false</scroll><visible>%s</visible>' % cond
        mid += u.text(p, CX - MID_W // 2, 40, MID_W // 2 - gap, 80, P(key + 'a.score'), font, p.WHITE, 'right').replace('<scroll>false</scroll>', extra, 1)
        mid += u.text(p, CX + gap, 40, MID_W // 2 - gap, 80, P(key + 'h.score'), font, p.WHITE, 'left').replace('<scroll>false</scroll>', extra, 1)
    mid += u.text(p, CX - MID_W // 2, 110, MID_W, 40, P(key + 'clock'), 'wd_caption', p.GREY, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % u.neg(half), 1)
    mid += '<control type="group"><visible>%s</visible>%s</control>' % (u.has(key + 'pg'), u.id_bar(p, sl.PG0 + g, CX - 110, 156, 220, 10, 'FF0A84FF', '33EBEBF5', 'white.png'))
    ok = 'String.IsEqual(Window().Property(%ssrcok),true)' % key
    for color, cond in (('FF30D158', ok), (p.GREY, u.neg(ok))):   # "3 sources" in green, "No sources yet" in grey
        mid += u.text(p, M + FULL - 90 - 300, 0, 290, ROW_H, P(key + 'src'), 'wd_caption', color, 'right').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % cond, 1)
    mid += u.text(p, M + FULL - 90, 0, 60, ROW_H, '›', 'wd_heading', '66EBEBF5', 'right')
    both = u.has(key + 'h.name')
    # A race or tournament: one centred stack (its picture, name and "LIVE · Qualifying").
    event = sl.row_back(p, key, FULL, ROW_H, M)
    event += p.image(CX - CREST // 2, 16, CREST, CREST, P(key + 'el'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has(key + 'el'))
    event += u.text(p, M + 40, 104, FULL - 80, 40, P(key + 'et'), 'wd_action', p.WHITE, 'center')
    event += u.text(p, M + 40, 144, FULL - 80, 36, u.P(key + 'clock'), 'wd_caption', p.GREY, 'center')   # no LIVE tag (owner 2026-12-17)
    body = grp(ROW_H, mid, both) + grp(ROW_H, event, u.neg(both)) + tap(sl.CARD0 + g - 1, M, 0, FULL, ROW_H)
    return league_header(g, prefix) + grp(ROW_H, body, u.has(key + 'a.name'))


def soon():
    """Nothing live: the next games, one wide row each."""
    out = u.text(p, M + 16, 330, 600, 44, 'STARTING SOON', 'wd_s_label', p.GREY)
    for n in range(1, sl.SOON + 1):
        key, top = 'u.%d.' % n, 380 + (n - 1) * 120
        back = p.image(M, top, FULL, 108, p.MEDIA + 'row_only.png', p.SURFACE, border=43)
        crest = p.image(M + 24, top + 14, 80, 80, u.P(key + 'crest'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has(key + 'crest'))
        crest += u.text(p, M + 128, top + 12, 1100, 50, u.P(key + 'title'), 'wd_action', p.WHITE)
        crest += u.text(p, M + 128, top + 60, 1100, 36, u.P(key + 'sub'), 'wd_caption', p.GREY)
        crest += u.text(p, M + FULL - 24 - 360, top, 360, 108, u.P(key + 'time'), 'wd_body', p.GREY, 'right')
        out += '<control type="group"><visible>%s</visible>%s%s</control>' % (u.has(key + 'title'), back, crest)
    return out


def xml():
    ok, none, bad = ('String.IsEqual(Window().Property(state),%s)' % s for s in ('ok', 'none', 'error'))
    head = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    head += p.nav_button(sl.BACK, M - 10 + 18, 16, 'chevron-left.png', 'Close')
    head += p.nav_button(sl.REFRESH, W - M - 150, 16, p.MEDIA + 'hdr_refresh.png', 'noop', glyph_size=52)   # the manual Refresh (owner 2026-12-17): the page script already handles it
    head += u.text(p, M + 90, 32, 800, 76, 'Live Now', 'wd_page') + u.text(p, M + 90, 100, 800, 40, u.P('sub'), 'wd_caption', p.GREY)
    items = ''.join(row(g) for g in range(1, GAMES + 1))
    items += grp(110, u.text(p, M, 0, FULL, 110, u.P('more'), 'wd_body', p.GREY, 'center'), u.has('more'))
    items += grp(160, '')
    lst = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><visible>%s</visible><scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>'
           % (sl.LIST, TOP, W, H - TOP, ok, items))
    empty = p.icon((W - 100) // 2, 130, 100, 'basketball.png', p.GREY)
    empty += u.text(p, M, 250, FULL, 60, u.P('none.title'), 'wd_heading', p.WHITE, 'center')
    empty += p.label(M + 300, 290, FULL - 600, 50, u.P('none.text'), 'wd_body', p.GREY, 'center', '<wrapmultiline>false</wrapmultiline><scroll>false</scroll>')
    empty += '<control type="group"><visible>%s</visible>%s</control>' % (u.has('u.1.title'), soon())
    err = p.icon((W - 80) // 2, 380, 80, 'triangle-exclamation.png', 'FFFF9F0A')
    err += u.text(p, M, 480, FULL, 80, u.P('err.title'), 'wd_heading', p.WHITE, 'center')
    err += p.label(M + 200, 570, FULL - 400, 130, u.P('err.text'), 'wd_body', p.GREY, 'center', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')
    err += p.pill_button(sl.RETRY, (W - 340) // 2, 720, 340, 96, u.P('err.button'), [('', 'noop')], 'primary')
    body = head + lst + '<control type="group"><visible>%s</visible>%s</control>' % (none, empty) + '<control type="group"><visible>%s</visible>%s</control>' % (bad, err)
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Sports Live Now, Windows desktop (mockup of 2026-12-13, Board 1) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>' % (sl.BACK, body))
    root = ET.fromstring(text)
    for node in root.iter('control'):
        if node.get('id') == str(sl.BACK):
            ET.SubElement(node, 'ondown').text = str(sl.CARD0)
            ET.SubElement(node, 'onright').text = str(sl.REFRESH)
        elif node.get('id', '').isdigit() and sl.CARD0 <= int(node.get('id')) < sl.CARD0 + GAMES:
            # PC #139: Down and the wheel stayed on the first cards (a button inside a group of a grouplist does not find the next one by itself): each card names the next
            # and the one before; past the last game the scroll bar takes over (wide.wheel_to_bar).
            g = int(node.get('id')) - sl.CARD0 + 1
            if g < GAMES:
                down = ET.SubElement(node, 'ondown')
                down.set('condition', u.has('g.%d.a.name' % (g + 1)))
                down.text = 'SetFocus(%d)' % (sl.CARD0 + g)
            ET.SubElement(node, 'onup').text = 'SetFocus(%d)' % (sl.CARD0 + g - 2) if g > 1 else str(sl.BACK)
    import wide
    return wide.add_scrollbar('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode'))


def install(skin):
    (Path(skin) / '1080i' / sl.WINDOW).write_text(xml(), encoding='utf-8')
    return [sl.WINDOW]
