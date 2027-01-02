"""Windows-only desktop Sports > one league (1080i/IOSSportsLeague.xml) for the 1920x1080 canvas.

Approved board 2026-12-17 (windows-sports-league-page-round-3.html): the title is the league's logo (a round letter badge when it has none) and name, the second line
counts what is on, and one full-width list holds LIVE NOW (the desktop Live Now row, sportslive.row, properties l.N.*) then every game of the next 7 days under day
headers (the desktop Upcoming row, sportsupcoming.slot, properties row.N.*). Round Refresh button (9002), no League selection button, no pills, no side panel. The page
script is sports_league_desk.py.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(shared_files.BOOT))
sys.path.insert(0, str(HERE))
import importlib.util
import portrait as p
import status_ui as u
import sports_league_desk as ld


def _load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name.replace('windows_', '') + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


live = _load('sportslive')
up = _load('sportsupcoming')

W, H = 1920, 1080
M = 72
FULL = W - 2 * M
TOP = 170
LOGO = 84
SEC_H = 80


def grp(height, body, cond='true'):
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (W, height, cond, body)


def title():
    """The league's logo (or its letters on a round badge) left of its name; the count line under it."""
    gone = u.neg(u.has('lg.logo'))
    out = p.image(M + 90, 24, LOGO, LOGO, u.P('lg.logo'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has('lg.logo'))
    out += p.image(M + 90, 24, LOGO, LOGO, p.MEDIA + 'avatar_s.png', '33EBEBF5', '<aspectratio>stretch</aspectratio><visible>%s</visible>' % gone)
    out += u.text(p, M + 90, 24, LOGO, LOGO, u.P('lg.code'), 'wd_caption', p.WHITE, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % gone, 1)
    out += u.text(p, M + 90 + LOGO + 24, 20, 1000, 64, u.P('title'), 'wd_page')
    out += u.text(p, M + 90 + LOGO + 24, 88, 1100, 40, u.P('sub'), 'wd_caption', p.GREY)
    return out


def section(text_prop, cond):
    return grp(SEC_H, u.text(p, M + 16, 24, 900, 48, u.P(text_prop), 'wd_action', p.GREY), cond)


def message(first, second, cond):
    body = u.text(p, M, 30, FULL, 50, u.P(first), 'wd_heading', p.WHITE, 'center')
    if second:
        body += u.text(p, M, 86, FULL, 40, u.P(second), 'wd_body', p.GREY, 'center')
    return grp(150, body, cond)


def page():
    ok = 'String.IsEqual(Window().Property(state),ok) | String.IsEqual(Window().Property(state),loading)'
    head = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    head += p.nav_button(ld.BACK, M - 10 + 18, 16, 'chevron-left.png', 'Close')
    head += title()
    head += p.nav_button(ld.REFRESH, W - M - 150, 16, p.MEDIA + 'hdr_refresh.png', 'noop', glyph_size=52)
    items = section('sec.live', u.has('sec.live'))
    items += ''.join(live.row(n, 'l.') for n in range(1, ld.LIVE_SLOTS + 1))
    items += message('none.live', 'none.live.text', u.has('none.live'))
    items += message('none.up', '', u.has('none.up'))
    items += ''.join(up.slot(n) for n in range(ld.UP_SLOTS)) + grp(160, '')
    lst = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><visible>%s</visible><scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>'
           % (ld.LIST, TOP, W, H - TOP, ok, items))
    err = p.icon((W - 80) // 2, 380, 80, 'triangle-exclamation.png', 'FFFF9F0A')
    err += u.text(p, M, 480, FULL, 80, 'Can’t load this league right now', 'wd_heading', p.WHITE, 'center')
    err += p.pill_button(ld.RETRY, (W - 340) // 2, 600, 340, 96, 'Try again', [('', 'noop')], 'primary')
    body = head + lst + '<control type="group"><visible>String.IsEqual(Window().Property(state),error)</visible>%s</control>' % err
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Sports league page, Windows desktop (approved board 2026-12-17, round 3) -->\n'
            '<window><defaultcontrol always="false">%d</defaultcontrol><controls>%s</controls></window>' % (ld.BACK, body))
    root = ET.fromstring(text)
    chain(root)
    import wide
    return wide.add_scrollbar('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode'))


def chain(root):
    """Down / Up through the live rows then the day rows (a button inside a group of a grouplist does not find the next one by itself). A tap area's neighbours are
    named with a condition each: the next live row if it has a game, else the first day row; and back."""
    nodes = {}
    for node in root.iter('control'):
        ident = node.get('id', '')
        if ident.isdigit():
            nodes.setdefault(int(ident), []).append(node)
    has_live = lambda n: u.has('l.%d.a.name' % n) + ' | ' + u.has('l.%d.el' % n)
    lines = lambda n, *v: ' | '.join('String.IsEqual(Window().Property(row.%d.lines),%s)' % (n, x) for x in v)

    def add(node, tag, target, cond=''):
        extra = ET.SubElement(node, tag)
        if cond:
            extra.set('condition', cond)
        extra.text = str(target)

    first_live = lambda: [(ld.LIVE_TAP + n - 1, has_live(n)) for n in range(1, ld.LIVE_SLOTS + 1)]
    for ident in (ld.BACK, ld.REFRESH):   # the header row: Down into the first game on the page, Left / Right along it
        for target, cond in first_live():
            add_node = nodes.get(ident, [])
            for node in add_node:
                add(node, 'ondown', target, cond)
        for node in nodes.get(ident, []):
            add(node, 'ondown', ld.UP_TAP)
    for node in nodes.get(ld.BACK, []):
        add(node, 'onright', ld.REFRESH)
    for node in nodes.get(ld.REFRESH, []):
        add(node, 'onleft', ld.BACK)
    first_up = ld.UP_TAP
    for n in range(1, ld.LIVE_SLOTS + 1):
        for node in nodes.get(ld.LIVE_TAP + n - 1, []):
            if n < ld.LIVE_SLOTS:
                add(node, 'ondown', ld.LIVE_TAP + n, has_live(n + 1))
            add(node, 'ondown', first_up)
            if n > 1:
                add(node, 'onup', ld.LIVE_TAP + n - 2)
            else:
                add(node, 'onup', ld.BACK)
    for n in range(ld.UP_SLOTS):
        for node in nodes.get(ld.UP_TAP + 2 * n, []):
            if n + 1 < ld.UP_SLOTS:
                add(node, 'ondown', ld.UP_TAP + 2 * n + 2, lines(n + 1, 1, 2))
            if n:
                add(node, 'onup', ld.UP_TAP + 2 * n - 2)
            else:
                for g in range(ld.LIVE_SLOTS, 0, -1):
                    add(node, 'onup', ld.LIVE_TAP + g - 1, has_live(g))
                add(node, 'onup', ld.BACK)


def install(skin):
    (Path(skin) / '1080i' / ld.WINDOW).write_text(page(), encoding='utf-8')
    return [ld.WINDOW]
