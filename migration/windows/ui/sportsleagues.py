"""Windows-only desktop Sports > Leagues (1080i/IOSSportsLeagues.xml) and League selection (1080i/IOSSportsEdit.xml) for the 1920x1080 canvas.

Owner-approved boards of 2026-12-17 (40 Design/Windows proposals/windows-sports-leagues-round-3.html): the leagues in three columns under their sport,
each tile the league's real logo (a round badge with its letters when there is none, never an empty ring), its name and its next game, and the
button at the top right now says "League selection". That button opens the same sport-by-sport list with a green switch on every tile, All on, All off and Done
(a full-screen window over the page; the choice is saved at once by sports_edit exactly as on the phone).
The page scripts (sports_leagues.py, sports_edit.py) fill both unchanged: same ids, the row.N.* / item.N.* properties plus col/lf/rt/up/dn (sports_filter.grid_nav).
Nothing in the shared page generators is edited.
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
import focusring
import portrait as p
import status_ui as u
import sports_leagues_page as lp
import sports_edit_page as ep
import sports_edit_button as eb

W, H = 1920, 1080
M = 72
FULL = W - 2 * M
COLS, GAP = 3, 20
TW = (FULL - GAP * (COLS - 1)) // COLS          # 578
TILE_H, LINE_H, HEAD_H = 96, 110, 74
TOP = 170
LOGO = 64


def grp(height, body, cond='true'):
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (W, height, cond, body)


def badge(x, y, size, code_prop):
    """No logo yet: a round badge with the league's letters (owner 2026-12-17: logos everywhere, never an empty box or ring)."""
    return p.image(x, y, size, size, p.MEDIA + 'avatar_s.png', 'FF3A3A3C') + u.text(p, x, y, size, size, code_prop, 'wd_caption', p.WHITE, 'center')


def tile(key, c, kind):
    """One tile at column c of its line: the logo tile, the name and the second line; a chevron (Leagues) or a switch (League selection)."""
    x = M + c * (TW + GAP)
    out = '<control type="group"><left>%d</left><top>0</top><width>%d</width><height>%d</height><visible>%s</visible>' % (x, TW, TILE_H, u.has(key + 'title'))
    body = p.image(0, 0, TW, TILE_H, p.MEDIA + 'row_only.png', p.SURFACE, border=43)   # every tile is a fully rounded card (the phone's row_back squares the top or bottom of stacked rows: owner 2026-12-17, flat tops and bottoms)
    body += p.image(16, 16, LOGO, LOGO, p.MEDIA + 'round.png', 'FFF2F2F7', border=32)
    body += p.image(16 + 8, 16 + 8, LOGO - 16, LOGO - 16, u.P(key + 'logo'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has(key + 'logo'))
    body += ('<control type="group"><visible>%s</visible>%s</control>' % (u.neg(u.has(key + 'logo')), badge(16, 16, LOGO, u.P(key + 'code'))))
    right = 84 if kind == 'edit' else 56
    body += u.text(p, 16 + LOGO + 18, 12, TW - LOGO - 52 - right, 40, u.P(key + 'title'), 'wd_action', p.WHITE)
    body += u.text(p, 16 + LOGO + 18, 54, TW - LOGO - 52 - right, 34, u.P(key + 'detail'), 'wd_caption', p.GREY)
    if kind == 'leagues':
        body += u.text(p, TW - 56, 0, 40, TILE_H, '›', 'wd_heading', '66EBEBF5', 'right')
    else:
        on, off = ('String.IsEqual(Window().Property(%son),%s)' % (key, s) for s in ('on', 'off'))
        sx, sy, sw, sh, knob = TW - 16 - 76, (TILE_H - 40) // 2, 76, 40, 32
        body += p.image(sx, sy, sw, sh, p.MEDIA + 'pill_56.png', p.GREEN, '<visible>%s</visible>' % on, border=20)
        body += p.image(sx, sy, sw, sh, p.MEDIA + 'pill_56.png', 'FF39393D', '<visible>%s</visible>' % off, border=20)
        body += p.image(sx + sw - 4 - knob, sy + 4, knob, knob, p.MEDIA + 'avatar_s.png', p.WHITE, '<visible>%s</visible>' % on)
        body += p.image(sx + 4, sy + 4, knob, knob, p.MEDIA + 'avatar_s.png', p.WHITE, '<visible>%s</visible>' % off)
        body = '<control type="group"><animation effect="fade" start="100" end="45" time="0" condition="%s">Conditional</animation>%s</control>' % (off, body)
    return out + body + '</control>'


def tap(ident, c):
    return ('<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><label></label>'
            '<texturefocus colordiffuse="22FFFFFF" border="43">%srow_only.png</texturefocus><texturenofocus /></control>') % (
                ident, M + c * (TW + GAP), TW, TILE_H, p.MEDIA)


def heading(key, kind, cond):
    """The sport's name (and, on the Leagues page, its league count) over the line that starts with this slot."""
    body = u.text(p, M + 16, 18, 1000, 44, u.P(key + ('sport' if kind == 'leagues' else 'head')), 'wd_heading', p.WHITE)
    if kind == 'leagues':
        body += u.text(p, M + FULL - 16 - 400, 24, 400, 36, u.P(key + 'sport.count'), 'wd_caption', p.GREY, 'right')
    return grp(HEAD_H, body, cond)


def line(key_of, id_of, n, kind):
    """The visual line that starts at slot n (n is a multiple of 3): its three tiles side by side."""
    row = ''.join(tile(key_of(n + c), c, kind) for c in range(COLS))
    row += ''.join(tap(id_of(n + c), c) for c in range(COLS))
    return '<control type="group"><width>%d</width><height>%d</height>%s</control>' % (W, TILE_H, row)


def navigate(root, id_of, key_of, slots, first_up, scroll_ids=()):
    """Left, Right, Up and Down between tiles from the col/lf/rt/up/dn properties (Kodi takes the first navigation whose condition is true)."""
    by_id = {id_of(n): n for n in range(slots)}
    for node in root.iter('control'):
        ident = node.get('id', '')
        if not ident.isdigit() or int(ident) not in by_id:
            continue
        n = by_id[int(ident)]
        key = key_of(n)
        for tag, prop, span in (('onleft', 'lf', (-1, 0)), ('onright', 'rt', (1, 2)), ('onup', 'up', (-12, 0)), ('ondown', 'dn', (1, 13))):
            for m in range(n + span[0], n + span[1]):
                if 0 <= m < slots and m != n:
                    e = ET.SubElement(node, tag)
                    e.set('condition', 'String.IsEqual(Window().Property(%s%s),%d)' % (key, prop, m))
                    e.text = 'SetFocus(%d)' % id_of(m)
        if first_up:
            e = ET.SubElement(node, 'onup')
            e.set('condition', 'String.IsEmpty(Window().Property(%sup))' % key)
            e.text = str(first_up)


def header(title, sub, right=''):
    h = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    h += u.text(p, M + 90, 32, 1000, 76, title, 'wd_page') + u.text(p, M + 90, 100, 1300, 40, sub, 'wd_caption', p.GREY)
    return h


def pill(ident, x, y, w, label_xml, vis_off, vis_on):
    off = p.image(x, y, w, 72, p.MEDIA + 'pill_72.png', '2A0A84FF', '<visible>%s</visible>' % vis_off, border=36)
    on = p.image(x, y, w, 72, p.MEDIA + 'pill_72.png', p.WHITE, '<visible>%s</visible>' % vis_on, border=36)
    return off + on + label_xml + ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>72</height><label></label>'
                                   '<texturefocus /><texturenofocus /></control>') % (ident, x, y, w) + focusring.image(x, y, w, 72, 36, ident, True)      # white or not


def leagues_xml():
    ok = 'String.IsEqual(Window().Property(state),error)'
    key_of = lambda n: 'row.%d.' % n
    id_of = lambda n: lp.ROW + n * len(lp.FORMS)
    items = ''
    for n in range(0, lp.SLOTS, COLS):
        key = key_of(n)
        items += heading(key, 'leagues', u.has(key + 'sport')) + grp(LINE_H, line(key_of, id_of, n, 'leagues'), u.has(key + 'title'))
    items += grp(160, '')
    lst = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><visible>!%s</visible><scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>'
           % (lp.LIST, TOP, W, H - TOP, bad_cond(), items))
    head = header('Leagues', '') + u.text(p, M + 90, 100, 1300, 40, u.P('subtitle'), 'wd_caption', p.GREY)
    head += p.nav_button(lp.BACK, M - 10 + 18, 16, 'chevron-left.png', 'Close')
    label = (u.text(p, W - M - 360, 40, 360, 72, 'League selection', 'wd_action', p.ACCENT, 'center').replace('</control>', '<visible>String.IsEmpty(Window().Property(edit.on))</visible></control>', 1)
             + u.text(p, W - M - 360, 40, 360, 72, 'League selection · $INFO[Window().Property(edit.count)]', 'wd_action', 'FF000000', 'center').replace('</control>', '<visible>!String.IsEmpty(Window().Property(edit.on))</visible></control>', 1))
    head += pill(eb.ID, W - M - 360, 40, 360, label, 'String.IsEmpty(Window().Property(edit.on))', '!String.IsEmpty(Window().Property(edit.on))')
    err = p.icon((W - 80) // 2, 380, 80, 'triangle-exclamation.png', 'FFFF9F0A')
    err += u.text(p, M, 480, FULL, 80, u.P('error.title'), 'wd_heading', p.WHITE, 'center')
    err += u.text(p, M, 570, FULL, 50, u.P('error.text.0'), 'wd_body', p.GREY, 'center') + u.text(p, M, 620, FULL, 50, u.P('error.text.1'), 'wd_body', p.GREY, 'center')
    err += p.pill_button(lp.RETRY, (W - 340) // 2, 720, 340, 96, 'Try again', [('', 'noop')], 'primary')
    empty = u.text(p, M, 400, FULL, 60, u.P('empty.text'), 'wd_body', p.GREY, 'center')
    body = head + lst + '<control type="group"><visible>%s</visible>%s</control>' % (ok, err) + '<control type="group"><visible>%s</visible>%s</control>' % (u.has('empty.text'), empty)
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Sports Leagues, Windows desktop (board of 2026-12-17) -->\n'
            '<window><defaultcontrol always="false">%d</defaultcontrol><controls>%s</controls></window>' % (lp.BACK, body))
    root = ET.fromstring(text)
    navigate(root, id_of, key_of, lp.SLOTS, lp.BACK)
    for node in root.iter('control'):
        if node.get('id') == str(lp.BACK):
            ET.SubElement(node, 'ondown').text = str(id_of(0))
            ET.SubElement(node, 'onright').text = str(eb.ID)
        elif node.get('id') == str(eb.ID):
            ET.SubElement(node, 'onleft').text = str(lp.BACK)
            ET.SubElement(node, 'ondown').text = str(id_of(0))
    import wide
    return wide.add_scrollbar('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode'))


def bad_cond():
    return 'String.IsEqual(Window().Property(state),error)'


def edit_xml():
    key_of = lambda n: 'item.%d.' % n
    id_of = lambda n: ep.ROW0 + n
    items = ''
    for n in range(0, ep.SLOTS, COLS):
        key = key_of(n)
        items += heading(key, 'edit', u.has(key + 'head')) + grp(LINE_H, line(key_of, id_of, n, 'edit'), u.has(key + 'title'))
    items += grp(160, '')
    lst = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>' % (ep.LIST, TOP, W, H - TOP, items))
    head = header('League selection', '') + u.text(p, M + 90, 100, 1400, 40, u.P('edit.sub'), 'wd_caption', p.GREY)
    btn = lambda ident, x, w, label, solid: (p.image(x, 26, w, 64, p.MEDIA + 'pill_72.png', p.WHITE if solid else 'FF2C2C2E', border=32)
                                             + u.text(p, x, 26, w, 64, label, 'wd_action', 'FF000000' if solid else p.WHITE, 'center')
                                             + ('<control type="button" id="%d"><left>%d</left><top>26</top><width>%d</width><height>64</height><label></label>'
                                                '%s<texturenofocus /></control>')
                                             % (ident, x, w, '<texturefocus />' if solid else '<texturefocus colordiffuse="33FFFFFF" border="32">%spill_72.png</texturefocus>' % p.MEDIA)
                                             + (focusring.image(x, 26, w, 64, 32, ident, True) if solid else ''))      # a veil on a white button is not seen: the ring outside it
    head += btn(ep.DONE, W - M - 160, 160, 'Done', True) + btn(ep.ALL_OFF, W - M - 160 - 16 - 170, 170, 'All off', False) + btn(ep.ALL_ON, W - M - 160 - 16 - 170 - 16 - 160, 160, 'All on', False)
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Sports League selection, Windows desktop (board of 2026-12-17) -->\n'
            '<window><defaultcontrol always="false">%d</defaultcontrol><controls>%s</controls></window>' % (ep.DONE, head + lst))
    root = ET.fromstring(text)
    navigate(root, id_of, key_of, ep.SLOTS, ep.DONE)
    first = None
    for node in root.iter('control'):
        i = node.get('id', '')
        if i == str(ep.DONE):
            ET.SubElement(node, 'onleft').text = str(ep.ALL_OFF)
            ET.SubElement(node, 'ondown').text = str(ep.ROW0 + 1)
        elif i == str(ep.ALL_OFF):
            ET.SubElement(node, 'onleft').text = str(ep.ALL_ON)
            ET.SubElement(node, 'onright').text = str(ep.DONE)
            ET.SubElement(node, 'ondown').text = str(ep.ROW0 + 1)
        elif i == str(ep.ALL_ON):
            ET.SubElement(node, 'onright').text = str(ep.ALL_OFF)
            ET.SubElement(node, 'ondown').text = str(ep.ROW0 + 1)
    import wide
    return wide.add_scrollbar('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode'))


def install(skin):
    (Path(skin) / '1080i' / lp.WINDOW).write_text(leagues_xml(), encoding='utf-8')
    (Path(skin) / '1080i' / ep.WINDOW).write_text(edit_xml(), encoding='utf-8')
    return [lp.WINDOW, ep.WINDOW]
