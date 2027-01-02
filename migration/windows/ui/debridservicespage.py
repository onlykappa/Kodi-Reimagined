"""Windows-only Debrid services page (IOSDebridServices.xml), the approved board docs/design/debrid-services-mockups.html (screen 2, Windows, with the on/off switch of 2026-12-22), at desktop size.

Same ids (9001 back, 9611-9614 a row, 9641-9644 its switch) and window properties (svc.N.name / sub / status / tone / tint / icon / switch / signin, note) as the shared page
(settings_page.debrid_services_page), so debrid_choose_page.py fills it unchanged: full-width grouped rows 100 high from margin to margin, the status word on the right, then the switch
(a signed-in service) or "Sign in" (a service that is not signed in).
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

NAME = 'IOSDebridServices.xml'
MARGIN = 90
W = 1740
ROW = 100
TILE = 64
PAD = 28
TONES = (('ok', 'FF30D158'), ('grey', 'FFEBEBF5'), ('dim', '99EBEBF5'))


def _P(n, key):
    return '$INFO[Window().Property(svc.%d.%s)]' % (n, key)


def _shape(n):
    tex = {1: 'row_first.png', 4: 'row_last.png'}.get(n)
    if tex:
        return p.image(0, 0, W, ROW, p.MEDIA + tex, p.SURFACE, border=43)
    return p.image(0, 0, W, ROW, p.MEDIA + 'white.png', p.SURFACE)


def _row(n, moves):
    has = '!String.IsEmpty(Window().Property(svc.%d.switch))' % n
    sw = lambda v: 'String.IsEqual(Window().Property(svc.%d.switch),%s)' % (n, v)
    x = PAD + TILE + 28
    status = ''.join(p.label(W - PAD - 100 - 220 - 20, 0, 220, ROW, _P(n, 'status'), 'wd_caption', color, 'right',
                             '<aligny>center</aligny><scroll>false</scroll><visible>String.IsEqual(Window().Property(svc.%d.tone),%s)</visible>' % (n, tone)) for tone, color in TONES)
    xml = ('<control type="group"><width>%d</width><height>%d</height>' % (W, ROW) + _shape(n))
    if n > 1:
        xml += p.image(x, 0, W - x - 28, 2, p.MEDIA + 'white.png', p.SEP)
    xml += ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s<onright condition="%s">%d</onright></control>'
            % (sp.DEBRID_BASE + n, W, ROW, sp.highlight(p, W, ROW), sp.nav_xml(p, moves[sp.DEBRID_BASE + n]), has, sp.DEBRID_SWITCH + n))
    xml += (p.surface(PAD, (ROW - TILE) // 2, TILE, TILE, 'tile84.png', _P(n, 'tint'), 18) + p.icon(PAD + 9, (ROW - TILE) // 2 + 9, TILE - 18, sp.icon_path(p, _P(n, 'icon')), p.WHITE) +
            p.image(PAD, (ROW - TILE) // 2, TILE, TILE, p.MEDIA + _P(n, 'logo'), p.WHITE, '<visible>!String.IsEmpty(Window().Property(svc.%d.logo))</visible>' % n) +
            p.label(x, 12, W - x - 520, 46, _P(n, 'name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(x, 56, W - x - 520, 36, _P(n, 'sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') + status +
            p.label(W - PAD - 100, 0, 100, ROW, 'Sign in', 'wd_caption', p.ACCENT, 'right', '<aligny>center</aligny><visible>!%s</visible>' % has) +
            p.image(W - PAD - 90, (ROW - 40) // 2, 90, 40, p.MEDIA + 'toggle_on.png', p.WHITE, '<visible>%s</visible>' % sw('on')) +
            p.image(W - PAD - 90, (ROW - 40) // 2, 90, 40, p.MEDIA + 'toggle_off.png', p.WHITE, '<visible>%s</visible>' % sw('off')) +
            '<control type="button" id="%d"><left>%d</left><top>0</top><width>150</width><height>%d</height><label></label><visible>%s</visible>%s<texturefocus border="44" colordiffuse="1FFFFFFF">%shl.png</texturefocus>'
            '<texturenofocus /><onleft>%d</onleft></control>' % (sp.DEBRID_SWITCH + n, W - 150, ROW, has, sp.nav_xml(p, moves[sp.DEBRID_BASE + n]), p.MEDIA, sp.DEBRID_BASE + n))
    return xml + '</control>'


def page():
    ids = [sp.DEBRID_BASE + n for n in range(1, 5)]
    moves = sp.nav([(i, '') for i in ids])
    caption = p.label(PAD, 0, W, 56, 'SERVICES', 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>')
    head = '<control type="group"><width>%d</width><height>64</height>%s</control>' % (W, caption)
    note = ('<control type="group"><width>%d</width><height>90</height>' % W +
            p.label(PAD, 10, W - 2 * PAD, 70, '$INFO[Window().Property(note)]', 'wd_caption', p.GREY, 'left', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>') + '</control>')
    body = head + ''.join(_row(n, moves) for n in range(1, 5)) + note + '<control type="group"><width>%d</width><height>120</height></control>' % W
    shell = ('<control type="grouplist" id="9300"><left>%d</left><top>180</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords><onup>9001</onup>%s</control>' % (MARGIN, W, body))
    arrow = p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [('', 'Close')], '<ondown>%d</ondown>' % ids[0])
    title = p.label(MARGIN + 100, 40, 900, 108, 'Debrid services', 'wd_page', p.WHITE, 'left')
    body_xml = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + shell + title + arrow
    root = ET.fromstring('<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % (ids[0], body_xml))
    FIRST_ROW = (str(sp.DEBRID_BASE + 1), str(sp.DEBRID_SWITCH + 1))
    for node in root.iter('control'):      # Up from the first row goes to Back by its own onup (the list's was not enough on the PC, owner 2026-12-22)
        if node.get('id') in FIRST_ROW and node.find('onup') is None:
            ET.SubElement(node, 'onup').text = '9001'
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Debrid services page, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
