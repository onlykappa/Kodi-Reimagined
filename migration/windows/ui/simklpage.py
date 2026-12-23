"""Windows-only Simkl page (IOSSimkl.xml) at desktop size, built like the Premiumize cloud page (owner-approved board docs/design/simkl-mockups.html, screen 3, 2026-12-22).

Same ids (9001 back, 9611-9616 a row, one button per row) and window properties (card.name / line; row.N.name / sub / kind / on / tint / icon) as the shared page
(settings_page.simkl_page), so simkl_page.py fills it unchanged: an account card (light tile with a black S, the account, "Signed in . last sync N min ago"), a SYNC group of four
switches, then Sync now and Sign out. Rows are 100 high from margin to margin. A row's kind decides its right side: switch = the toggle, chevron = a chevron, danger = the name in red.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import portrait as p
import settings_page as sp

NAME = 'IOSSimkl.xml'
BASE = 9610
ROWS = 7
MARGIN = 90
W = 1740
ROW = 100
TILE = 64
PAD = 28
RED = 'FFFF453A'
GREEN = 'FF30D158'
TEXTURES = {1: 'row_only.png', 2: 'row_first.png', 5: 'row_last.png', 6: 'row_first.png', 7: 'row_last.png'}


def _P(n, key):
    return '$INFO[Window().Property(row.%d.%s)]' % (n, key)


def _kind(n, value):
    return 'String.IsEqual(Window().Property(row.%d.kind),%s)' % (n, value)


def _shape(n):
    tex = TEXTURES.get(n)
    if tex:
        return p.image(0, 0, W, ROW, p.MEDIA + tex, p.SURFACE, border=43)
    return p.image(0, 0, W, ROW, p.MEDIA + 'white.png', p.SURFACE)


def _row(n, moves):
    x = PAD + TILE + 28
    on = lambda v: '%s + String.IsEqual(Window().Property(row.%d.on),%s)' % (_kind(n, 'switch'), n, v)
    xml = ('<control type="group"><width>%d</width><height>%d</height>' % (W, ROW) + _shape(n))
    if n not in (1, 2, 6):
        xml += p.image(x, 0, W - x, 2, p.MEDIA + 'white.png', p.SEP)
    xml += ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'
            % (BASE + n, W, ROW, sp.highlight(p, W, ROW), sp.nav_xml(p, moves[BASE + n])))
    dim = '<animation effect="fade" start="100" end="38" time="0" condition="!String.IsEmpty(Window().Property(row.%d.dim))">Conditional</animation>' % n
    xml += ('<control type="group">' + dim + p.surface(PAD, (ROW - TILE) // 2, TILE, TILE, 'tile84.png', _P(n, 'tint'), 18) + p.icon(PAD + 9, (ROW - TILE) // 2 + 9, TILE - 18, sp.icon_path(p, _P(n, 'icon')), p.WHITE) +
            p.label(x, 12, W - x - 520, 46, _P(n, 'name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll><visible>!%s</visible>' % _kind(n, 'danger')) +
            p.label(x, 12, W - x - 520, 46, _P(n, 'name'), 'wd_button', RED, 'left', '<scroll>false</scroll><visible>%s</visible>' % _kind(n, 'danger')) +
            p.label(x, 56, W - x - 520, 36, _P(n, 'sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
            p.icon(W - PAD - 34, (ROW - 34) // 2, 34, 'chevron-right.png', p.DIM, '<visible>%s</visible>' % _kind(n, 'chevron')) +
            p.image(W - PAD - 90, (ROW - 40) // 2, 90, 40, p.MEDIA + 'toggle_on.png', p.WHITE, '<visible>%s</visible>' % on('on')) +
            p.image(W - PAD - 90, (ROW - 40) // 2, 90, 40, p.MEDIA + 'toggle_off.png', p.WHITE, '<visible>%s</visible>' % on('off')) + '</control>')
    return xml + '</control>'


def _card():
    tile = 96
    h = tile + 2 * PAD
    x = PAD + tile + 28
    C = lambda k: '$INFO[Window().Property(card.%s)]' % k
    return ('<control type="group"><width>%d</width><height>%d</height>' % (W, h) +
            p.surface(0, 0, W, h, 'round_s.png', p.SURFACE, 26) +
            p.surface(PAD, PAD, tile, tile, 'tile84.png', 'FFD1D1D6', 18) +
            p.label(PAD, PAD, tile, tile, '[B]S[/B]', 'wd_title', 'FF000000', 'center', '<aligny>center</aligny><scroll>false</scroll>') +
            p.label(x, PAD + 6, W - x - PAD, 42, C('name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(x, PAD + 50, W - x - PAD, 30, C('line'), 'wd_caption', GREEN, 'left', '<scroll>false</scroll>') +
            '</control>')


def page():
    ids = [BASE + n for n in range(1, ROWS + 1)]
    moves = sp.nav([(i, '') for i in ids])
    gap = '<control type="group"><width>%d</width><height>%d</height></control>'
    head = lambda text: ('<control type="group"><width>%d</width><height>56</height>' % W +
                         p.label(PAD, 0, 600, 52, text, 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>') + '</control>')
    body = (_card() + gap % (W, 20) + head('WATCH HISTORY') + _row(1, moves) + gap % (W, 20) + head('SYNC') + ''.join(_row(n, moves) for n in range(2, 6)) + gap % (W, 36) +
            ''.join(_row(n, moves) for n in (6, 7)) + gap % (W, 120))
    shell = ('<control type="grouplist" id="9300"><left>%d</left><top>180</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords><onup>9001</onup>%s</control>' % (MARGIN, W, body))
    arrow = p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [('', 'Close')], '<ondown>%d</ondown>' % ids[0])
    title = p.label(MARGIN + 100, 40, 900, 108, 'Simkl', 'wd_page', p.WHITE, 'left')
    body_xml = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + shell + title + arrow
    root = ET.fromstring('<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % (ids[0], body_xml))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Simkl page, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
