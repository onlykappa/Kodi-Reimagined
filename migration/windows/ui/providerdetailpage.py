"""Windows-only provider detail page (IOSProvider.xml), drawn for a wide window (PC build 90: it was still the phone page, with its round picture cut off at the top).

One centred column 1160 wide: the round initial and the name with the check result under them, what the provider covers, the last check as rows, the on/off switch, the
Check this provider button and the note. Same ids as the shared page (9001 back, 9611 the switch, 9612 / 9613 Check / Checking, 9300 the scrolling column) and the same window
properties (providers_page.py fills them): name, initial, tint, head.status, head.tone, covers, when, facts, fact.N.label / value, on, switch.label, busy, note.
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

NAME = 'IOSProvider.xml'
COL = 1160
LEFT = (1920 - COL) // 2
PAD = 32
ROW = 88


def _P(key):
    return '$INFO[Window().Property(%s)]' % key


def _plate(w, h, colour):
    """The rounded plate. group.png has a 70 px corner, so a plate under 144 high would draw pointed ends; row_only.png (43 px corner) serves those."""
    if h < 144:
        return p.surface(0, 0, w, h, 'row_only.png', colour, 43)
    return p.surface(0, 0, w, h, 'group.png', colour, 72)


def _card(inner, height, cond=''):
    return ('<control type="group">%s<width>%d</width><height>%d</height>' % ('<visible>%s</visible>' % cond if cond else '', COL, height) +
            _plate(COL, height, p.SURFACE) + inner + '</control>')


def _gap(h):
    return '<control type="image"><width>%d</width><height>%d</height><texture /></control>' % (COL, h)


def _status():
    out = ''
    for tone, colour in sp.TONES:
        out += p.label(0, 0, COL, 50, _P('head.status'), 'wd_body', colour, 'center', '<scroll>false</scroll><visible>String.IsEqual(Window().Property(head.tone),%s)</visible>' % tone)
    return out


def page():
    head = ('<control type="group"><width>%d</width><height>300</height>' % COL +
            p.surface((COL - 140) // 2, 0, 140, 140, 'avatar.png', _P('tint')) + p.label((COL - 140) // 2, 0, 140, 140, _P('initial'), 'wd_title', 'FF000000', 'center',
                                                                                         '<visible>String.IsEqual(Window().Property(tint),FFFFFFFF)</visible>') +
            p.label((COL - 140) // 2, 0, 140, 140, _P('initial'), 'wd_title', p.WHITE, 'center', '<shadowcolor>FF000000</shadowcolor><visible>![String.IsEqual(Window().Property(tint),FFFFFFFF)]</visible>') +
            p.label(0, 156, COL, 70, _P('name'), 'wd_page', p.WHITE, 'center', '<scroll>false</scroll>') +
            '<control type="group"><top>230</top><width>%d</width><height>60</height>%s</control></control>' % (COL, _status()))
    covers = _card(p.label(PAD, 0, 220, 130, 'Covers', 'wd_body', p.GREY, 'left') +
                   p.label(PAD + 240, 0, COL - 2 * PAD - 240, 130, _P('covers'), 'wd_body', p.WHITE, 'right', '<scroll>false</scroll>'), 130, '!String.IsEmpty(Window().Property(covers))')

    def fact(n, y):
        k = 'fact.%d.' % n
        return ('<control type="group"><visible>!String.IsEmpty(Window().Property(%slabel))</visible><top>%d</top><width>%d</width><height>%d</height>' % (k, y, COL, ROW) +
                (p.image(PAD, 0, COL - 2 * PAD, 2, p.MEDIA + 'white.png', p.SEP) if n > 1 else '') +
                p.label(PAD, 0, 380, ROW, _P(k + 'label'), 'wd_body', p.GREY, 'left', '<scroll>false</scroll>') +
                p.label(PAD + 400, 0, COL - 2 * PAD - 400, ROW, _P(k + 'value'), 'wd_body', p.WHITE, 'right', '<scroll>false</scroll>') + '</control>')
    last = ''.join('<control type="group"><visible>String.IsEqual(Window().Property(facts),%d)</visible><width>%d</width><height>%d</height>' % (k, COL, k * ROW + 20) +
                   _plate(COL, k * ROW, p.SURFACE) + ''.join(fact(n, (n - 1) * ROW) for n in range(1, k + 1)) + '</control>' for k in range(1, 6))
    sec = ('<control type="group"><visible>!String.IsEmpty(Window().Property(facts))</visible><width>%d</width><height>64</height>' % COL +
           p.label(PAD, 0, COL, 56, 'LAST CHECK', 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>') +
           p.label(PAD, 0, COL - 2 * PAD, 56, _P('when'), 'wd_caption', p.GREY, 'right', '<aligny>bottom</aligny>') + '</control>')
    switch = ('<control type="group"><width>%d</width><height>%d</height>' % (COL, ROW + 8) + _plate(COL, ROW + 8, p.SURFACE) +
              '<control type="button" id="9611"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s<onup>9001</onup><ondown>9612</ondown></control>' % (
                  COL, ROW + 8, sp.highlight(p, COL, ROW + 8)) +
              p.label(PAD, 0, COL - 2 * PAD - 200, ROW + 8, _P('switch.label'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
              p.image(COL - PAD - 112, (ROW + 8 - 50) // 2, 112, 50, p.MEDIA + 'toggle_on.png', p.WHITE, '<visible>!String.IsEmpty(Window().Property(on))</visible>') +
              p.image(COL - PAD - 112, (ROW + 8 - 50) // 2, 112, 50, p.MEDIA + 'toggle_off.png', p.WHITE, '<visible>String.IsEmpty(Window().Property(on))</visible>') + '</control>')
    button = ('<control type="group"><width>%d</width><height>112</height>' % COL +
              p.pill_button(9612, 0, 20, COL, 72, 'Check this provider', [('', 'noop')], 'primary', extra='<visible>String.IsEmpty(Window().Property(busy))</visible><onup>9611</onup>').replace('p_btn', 'wd_button') +
              p.pill_button(9613, 0, 20, COL, 72, 'Checking', [('', 'noop')], 'glass', extra='<visible>!String.IsEmpty(Window().Property(busy))</visible>').replace('p_btn', 'wd_button') + '</control>')
    note = ('<control type="group"><visible>!String.IsEmpty(Window().Property(note))</visible><width>%d</width><height>130</height>' % COL +
            p.label(PAD, 0, COL - 2 * PAD, 110, _P('note'), 'wd_caption', p.GREY, 'left', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>') + '</control>')
    body = head + covers + _gap(24) + sec + last + _gap(24) + switch + _gap(20) + button + note + _gap(160)
    column = ('<control type="grouplist" id="9300"><left>%d</left><top>150</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
              '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>' % (LEFT, COL, body))
    arrow = p.nav_button(9001, 90 - 18, 40, 'chevron-left.png', [('', 'Close')], '<ondown>9611</ondown>')
    title = p.label(190, 40, 800, 108, 'Provider', 'wd_page', p.WHITE, 'left', '<scroll>false</scroll>')
    body_xml = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + column + p.image(0, 0, 1920, 150, p.MEDIA + 'white.png', p.BG) + title + arrow
    root = ET.fromstring('<window><defaultcontrol always="true">9612</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % body_xml)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: provider detail, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
