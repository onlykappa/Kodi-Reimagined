"""Windows-only Google Drive accounts page (IOSDriveAccounts.xml), the approved mockup (board 5 of migration/windows/mockups/status-pages-proposed.html), at desktop size.

Same ids (9001 back, 9611-9616 an account, 9620 Add an account, 9630 Save downloads to) and window properties (acct.N.name / sub / initial / tint, rows, multi, dl.value) as the shared page,
so drive_accounts_page.py fills it unchanged: grouped rows 100 high from margin to margin, a 64 round initial, the name at 26 and the line under it at 20.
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

NAME = 'IOSDriveAccounts.xml'
MARGIN = 90
W = 1740
ROW = 100
AV = 64
PAD = 28


def _P(key):
    return '$INFO[Window().Property(%s)]' % key


def _shape(kind, cond=''):
    tex = {'first': 'row_first.png', 'last': 'row_last.png', 'only': 'row_only.png'}.get(kind)
    extra = '<visible>%s</visible>' % cond if cond else ''
    if tex:
        return p.image(0, 0, W, ROW, p.MEDIA + tex, p.SURFACE, extra, border=43)
    return p.image(0, 0, W, ROW, p.MEDIA + 'white.png', p.SURFACE, extra)


def _button(ident):
    return '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s</control>' % (ident, W, ROW, sp.highlight(p, W, ROW))


def _section(text, gated=False):
    inner = p.label(PAD, 0, W, 56, text.upper(), 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>')
    cond = '<visible>!String.IsEmpty(Window().Property(multi))</visible>' if gated else ''
    return '<control type="group">%s<width>%d</width><height>64</height>%s</control>' % (cond, W, inner)


def _spacer(h):
    return '<control type="group"><width>%d</width><height>%d</height></control>' % (W, h)


def page():
    x = PAD + AV + 28
    def account(n):
        q = lambda k: _P('acct.%d.%s' % (n, k))
        xml = ('<control type="group"><visible>!String.IsEmpty(Window().Property(acct.%d.name))</visible><width>%d</width><height>%d</height>' % (n, W, ROW) + _shape('first' if n == 1 else 'mid'))
        if n > 1:
            xml += p.image(x, 0, W - x - 28, 2, p.MEDIA + 'white.png', p.SEP)
        return (xml + _button(9610 + n) + p.surface(PAD, (ROW - AV) // 2, AV, AV, 'avatar_s.png', q('tint')) + p.label(PAD, (ROW - AV) // 2, AV, AV, q('initial'), 'wd_button', p.WHITE, 'center') +
                p.label(x, 12, W - x - 100, 46, q('name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') + p.label(x, 56, W - x - 100, 36, q('sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
                p.icon(W - PAD - 30, (ROW - 30) // 2, 30, 'chevron-right.png', p.DIM) + '</control>')
    only = 'String.IsEqual(Window().Property(rows),1)'
    add = ('<control type="group"><width>%d</width><height>%d</height>' % (W, ROW) + _shape('only', only) + _shape('last', '!%s' % only) +
           p.image(x, 0, W - x - 28, 2, p.MEDIA + 'white.png', p.SEP, '<visible>!%s</visible>' % only) + _button(9620) +
           p.surface(PAD, (ROW - AV) // 2, AV, AV, 'avatar_s.png', p.SURFACE2) + p.label(PAD, (ROW - AV) // 2, AV, AV, '+', 'wd_heading', p.ACCENT, 'center') +
           p.label(x, 0, W - x - 60, ROW, 'Add an account', 'wd_button', p.ACCENT, 'left') + '</control>')
    dl = ('<control type="group"><visible>!String.IsEmpty(Window().Property(multi))</visible><width>%d</width><height>%d</height>' % (W, ROW) + _shape('only') + _button(9630) +
          p.label(PAD, 12, W - 2 * PAD - 80, 46, 'Save downloads to', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
          p.label(PAD, 56, W - 2 * PAD - 80, 36, _P('dl.value'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') + p.icon(W - PAD - 30, (ROW - 30) // 2, 30, 'chevron-right.png', p.GREY) + '</control>')
    note = ('<control type="group"><visible>!String.IsEmpty(Window().Property(multi))</visible><width>%d</width><height>90</height>' % W +
            p.label(PAD, 10, W - 2 * PAD, 70, "New downloads upload to this account's Drive, and the Library shows its files.", 'wd_caption', p.GREY, 'left',
                    '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>') + '</control>')
    body = (_section('Accounts') + ''.join(account(n) for n in range(1, sp.DRIVE_SLOTS + 1)) + add + _spacer(30) + _section('Downloads', True) + dl + note + _spacer(120))
    shell = ('<control type="grouplist" id="9300"><left>%d</left><top>180</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords><onup>9001</onup>%s</control>' % (MARGIN, W, body))
    arrow = p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [('', 'Close')], '<ondown>9611</ondown>')
    title = p.label(MARGIN + 100, 40, 900, 108, 'Google Drive', 'wd_page', p.WHITE, 'left')
    body_xml = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + shell + title + arrow
    root = ET.fromstring('<window><defaultcontrol always="true">9611</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % body_xml)
    first = root.find(".//control[@id='9611']")      # Up from the first row reaches Back by its own onup too (the list's alone was not enough on the PC)
    if first is not None and first.find('onup') is None:
        ET.SubElement(first, 'onup').text = '9001'
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Google Drive accounts page, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
