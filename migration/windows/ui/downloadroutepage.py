"""Windows-only Where downloads go page (IOSDownloadRoute.xml), the approved board docs/design/where-downloads-go-page-mockups.html (2026-12-22), at desktop size.

Same ids and window properties as the shared page (settings_page.download_route_page, window properties: resources/lib/download_route_ui.py) plus the This PC row: 9611 This PC,
9612 Google Drive, 9613 Premiumize cloud, 9651 Change folder (on the This PC row), 9620 Advanced: per type, 9621 Films and 9622 TV shows (with the switch on), 9001 back. Each place row is
a radio button, a tile (Google Drive's own logo), the name over its folder and free space, and on the right its sign-in state (Signed in, Sign in) or Change folder; a place that is not
signed in is greyed. The radio buttons step back while Advanced: per type is on.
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
import settings_page as sp

NAME = 'IOSDownloadRoute.xml'
MARGIN = 90
W = 1740
ROW = 100
TILE = 64
PAD = 28
RADIO = 34
BLUE, GREEN = 'FF0A84FF', 'FF30D158'
PC, DRIVE, PM, SWITCH, FILMS, SHOWS, CHANGE = sp.ROUTE_PC, sp.ROUTE_DRIVE, sp.ROUTE_PM, sp.ROUTE_SWITCH, sp.ROUTE_FILMS, sp.ROUTE_SHOWS, sp.ROUTE_CHANGE
MORE = 'String.IsEqual(Window().Property(pt.on),on)'


def _P(n, key):
    return '$INFO[Window().Property(rt.%d.%s)]' % (n, key)


def _toggle(value):
    return 'String.IsEqual(Window().Property(pt.on),%s)' % value


def _shape(tex):
    return p.image(0, 0, W, ROW, p.MEDIA + tex, p.SURFACE, border=43) if tex != 'white.png' else p.image(0, 0, W, ROW, p.MEDIA + tex, p.SURFACE)


def _radio(n):
    radio = lambda v: 'String.IsEqual(Window().Property(rt.%d.radio),%s)' % (n, v)
    dim = '<animation effect="fade" start="100" end="35" time="0" condition="!String.IsEmpty(Window().Property(pt.dim))">Conditional</animation>'
    inner, dot = RADIO * 38 // 48, RADIO * 18 // 48
    return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s' % (PAD, (ROW - RADIO) // 2, RADIO, RADIO, dim) +
            '<control type="group"><visible>%s</visible>' % radio('on') + p.surface(0, 0, RADIO, RADIO, 'avatar_s.png', BLUE) + p.surface((RADIO - dot) // 2, (RADIO - dot) // 2, dot, dot, 'avatar_s.png', p.WHITE) + '</control>' +
            '<control type="group"><visible>%s</visible>' % radio('off') + p.surface(0, 0, RADIO, RADIO, 'avatar_s.png', 'FF636366') +
            p.surface((RADIO - inner) // 2, (RADIO - inner) // 2, inner, inner, 'avatar_s.png', p.SURFACE) + '</control></control>')


def _tile(n, x):
    logo = '!String.IsEmpty(Window().Property(rt.%d.logo))' % n
    y = (ROW - TILE) // 2
    return (p.surface(x, y, TILE, TILE, 'tile84.png', _P(n, 'tint'), 18, '<visible>!%s</visible>' % logo) +
            p.icon(x + 9, y + 9, TILE - 18, sp.icon_path(p, _P(n, 'icon')), p.WHITE, '<visible>!%s</visible>' % logo) +
            p.image(x, y, TILE, TILE, p.MEDIA + _P(n, 'logo'), p.WHITE, '<visible>%s</visible>' % logo))


def _button(rid, moves, extra='', width=W):
    return ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s%s</control>'
            % (rid, width, ROW, sp.highlight(p, W, ROW), sp.nav_xml(p, moves[rid]), extra))


def _place(n, rid, tex, moves):
    tx = PAD + RADIO + 24
    x = tx + TILE + 28
    dim = '<animation effect="fade" start="100" end="45" time="0" condition="!String.IsEmpty(Window().Property(rt.%d.dim))">Conditional</animation>' % n
    shown = '!String.IsEmpty(Window().Property(rt.%d.name))' % n
    change = n == 1
    ok = lambda tone: 'String.IsEqual(Window().Property(rt.%d.tone),%s)' % (n, tone)
    right = (p.label(W - PAD - 320, 0, 320, ROW, _P(n, 'right'), 'wd_caption', GREEN, 'right', '<aligny>center</aligny><scroll>false</scroll><visible>%s</visible>' % ok('ok')) +
             p.label(W - PAD - 320, 0, 320, ROW, _P(n, 'right'), 'wd_caption', p.ACCENT, 'right', '<aligny>center</aligny><scroll>false</scroll><visible>%s</visible>' % ok('link')))
    xml = ('<control type="group"><visible>%s</visible><width>%d</width><height>%d</height>' % (shown, W, ROW) + _shape(tex))
    if n > 1:
        xml += p.image(tx, 0, W - tx - 28, 2, p.MEDIA + 'white.png', p.SEP)
    xml += '<control type="group">'
    xml += _button(rid, moves, ('<onright>%d</onright><onup>9001</onup>' % CHANGE) if change else '')      # the first row says Up goes to Back itself; the list's own onup was not enough on the PC (owner 2026-12-22)  # the row and its Sign in stay at full strength; only the tile, the words and the radio step back
    xml += '<control type="group">' + dim + _radio(n) + _tile(n, tx)
    xml += (p.label(x, 12, W - x - 360, 46, _P(n, 'name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(x, 56, W - x - 360, 36, _P(n, 'sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')) + '</control>'
    if change:
        xml += ('<control type="button" id="%d"><left>%d</left><top>0</top><width>260</width><height>%d</height><label>Change folder</label><font>wd_caption</font><textcolor>%s</textcolor>'
                '<focusedcolor>%s</focusedcolor><align>right</align><aligny>center</aligny><textoffsetx>%d</textoffsetx><texturefocus border="44" colordiffuse="1FFFFFFF">%shl.png</texturefocus>'
                '<texturenofocus /><onleft>%d</onleft><onup>9001</onup>%s</control>' % (CHANGE, W - 260, ROW, p.ACCENT, p.ACCENT, PAD, p.MEDIA, rid, sp.nav_xml(p, moves[rid])))
    else:
        xml += right
    return xml + '</control></control>'


def _kind(rid, tex, name, prop, moves):
    x = PAD + RADIO + 24
    return ('<control type="group"><visible>%s</visible><width>%d</width><height>%d</height>' % (MORE, W, ROW) + _shape(tex) + p.image(x, 0, W - x - 28, 2, p.MEDIA + 'white.png', p.SEP) +
            _button(rid, moves) + p.label(x + TILE + 28, 0, 600, ROW, name, 'wd_button', p.WHITE, 'left', '<aligny>center</aligny><scroll>false</scroll>') +
            p.label(W - PAD - 34 - 520, 0, 500, ROW, '$INFO[Window().Property(%s)]' % prop, 'wd_caption', p.GREY, 'right', '<aligny>center</aligny><scroll>false</scroll>') +
            p.icon(W - PAD - 22, (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY) + '</control>')


def _per_type(moves):
    shape = (p.image(0, 0, W, ROW, p.MEDIA + 'row_first.png', p.SURFACE, '<visible>%s</visible>' % _toggle('on'), border=43) +
             p.image(0, 0, W, ROW, p.MEDIA + 'row_only.png', p.SURFACE, '<visible>%s</visible>' % _toggle('off'), border=43))
    tx = PAD + RADIO + 24
    x = tx + TILE + 28
    y = (ROW - TILE) // 2
    return ('<control type="group"><width>%d</width><height>%d</height>' % (W, ROW) + shape + _button(SWITCH, moves) +
            p.surface(tx, y, TILE, TILE, 'tile84.png', 'FF636366', 18) + p.icon(tx + 9, y + 9, TILE - 18, sp.icon_path(p, 'sliders.png'), p.WHITE) +
            p.label(x, 12, W - x - 260, 46, 'Advanced: per type', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(x, 56, W - x - 260, 36, '$INFO[Window().Property(pt.sub)]', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
            p.image(W - PAD - 90, (ROW - 40) // 2, 90, 40, p.MEDIA + 'toggle_on.png', p.WHITE, '<visible>%s</visible>' % _toggle('on')) +
            p.image(W - PAD - 90, (ROW - 40) // 2, 90, 40, p.MEDIA + 'toggle_off.png', p.WHITE, '<visible>%s</visible>' % _toggle('off')) + '</control>')


def _heading(text):
    return '<control type="group"><width>%d</width><height>64</height>%s</control>' % (W, p.label(PAD, 0, W, 56, text, 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>'))


def page():
    ids = [(PC, ''), (DRIVE, ''), (PM, ''), (SWITCH, ''), (FILMS, MORE), (SHOWS, MORE)]
    moves = sp.nav(ids)
    foot = ('<control type="group"><width>%d</width><height>90</height>' % W +
            p.label(PAD, 10, W - 2 * PAD, 70, '$INFO[Window().Property(foot)]', 'wd_caption', p.GREY, 'left', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>') + '</control>')
    gap = '<control type="group"><width>%d</width><height>24</height></control>' % W
    body = (_heading('NEW DOWNLOADS GO TO') + _place(1, PC, 'row_first.png', moves) + _place(2, DRIVE, 'white.png', moves) + _place(3, PM, 'row_last.png', moves) +
            gap + _heading('MORE') + _per_type(moves) + _kind(FILMS, 'white.png', 'Films', 'pt.films', moves) + _kind(SHOWS, 'row_last.png', 'TV shows', 'pt.shows', moves) + gap + foot +
            '<control type="group"><width>%d</width><height>120</height></control>' % W)
    shell = ('<control type="grouplist" id="9300"><left>%d</left><top>180</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords><onup>9001</onup>%s</control>' % (MARGIN, W, body))
    arrow = p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [('', 'Close')], '<ondown>%d</ondown>' % DRIVE)
    title = p.label(MARGIN + 100, 40, 900, 108, 'Where downloads go', 'wd_page', p.WHITE, 'left')
    body_xml = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + shell + title + arrow
    root = ET.fromstring('<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % (DRIVE, body_xml))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Where downloads go page, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
