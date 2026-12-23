"""Windows-only settings page (IOSSetPage.xml), the one layout of Version 1.2 Set 2 boards 1-8 (40 Design/Boards/v1.2/settings-0*-mockups.html, approved by the
owner 2026-12-22): the approved add-on settings page (Set 1 board 4) joined with our own settings.

Back and the page's name on the top line; its sections down the left (list 9100, the open one lighter); Level (9150: Basic, Standard, Advanced, Expert, one press
each, no pop-up) and Reset to defaults (9160) under them; the open section's settings as rows on the right (list 9200), a grey help line under them for the
focused row. A section that has nothing yet shows "Coming soon", one grey line and a Back button (9170) that returns to the sections.
set_page.py (Windows bootstrap) fills everything. Window properties: sp.title, sp.level (empty: no Level button, as on Live TV), sp.soon, sp.soon.line; sp.levelname and sp.resetname rename the two
buttons (the file manager's Choose several and New folder).
Rows carry ListItem properties: kind (heading | switch | value | action | info), on (true), dim (true: waits for a switch, drawn faded), help.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import addonshome as home
import addonsettings as layout

NAME = 'IOSSetPage.xml'
W, H, M = home.W, home.H, layout.M
BLUE, FOCUS_FILL, RING, CARD_R = home.BLUE, home.FOCUS_FILL, home.RING, home.CARD_R
CAT_X, CAT_Y, CAT_W, CAT_H = layout.CAT_X, layout.CAT_Y, layout.CAT_W, layout.CAT_H
LIST_X, LIST_Y, LIST_W = layout.LIST_X, layout.LIST_Y, layout.LIST_W
ROW_H = layout.ROW_H
PAD = layout.PAD
LEVEL_Y, RESET_Y = 892, 975
HELP_H = 70
BACK, SECTIONS, LEVEL, RESET, SETTINGS, SOON_BACK = 9001, 9100, 9150, 9160, 9200, 9170
PROP = lambda key: 'Window().Property(%s)' % key
HAS_LEVEL = '!String.IsEmpty(%s)' % PROP('sp.level')
SOON = '!String.IsEmpty(%s)' % PROP('sp.soon')
KIND = lambda k: 'String.IsEqual(ListItem.Property(kind),%s)' % k


def _section(focused):
    selected = 'ListItem.IsSelected'
    out = p.image(0, 0, CAT_W, CAT_H, p.MEDIA + 'white.png', p.SURFACE)
    out += p.image(0, 0, CAT_W, CAT_H, p.MEDIA + 'white.png', layout.SELECTED, '<visible>%s</visible>' % selected)
    if focused:
        out += p.surface(0, 0, CAT_W, CAT_H, 'round_s.png', BLUE, CARD_R) + p.surface(RING, RING, CAT_W - 2 * RING, CAT_H - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING)
    out += p.image(28, 0, CAT_W - 28, 2, p.MEDIA + 'white.png', p.SEP)
    return (out + p.label(28, 0, CAT_W - 56, CAT_H, '$INFO[ListItem.Label]', 'wd_body', p.ACCENT, 'left', '<scroll>false</scroll><visible>%s</visible>' % selected) +
            p.label(28, 0, CAT_W - 56, CAT_H, '$INFO[ListItem.Label]', 'wd_body', p.WHITE, 'left', '<scroll>false</scroll><visible>!%s</visible>' % selected))


def _row(focused):
    heading = KIND('heading')
    dim = '<animation effect="fade" start="100" end="40" time="0" condition="String.IsEqual(ListItem.Property(dim),true)">Conditional</animation>'
    out = ('<control type="group"><visible>%s</visible>' % heading +
           p.label(PAD, ROW_H - 52, LIST_W - 2 * PAD, 44, '$INFO[ListItem.Label]', 'wd_button', p.GREY, 'left', '<scroll>false</scroll>') + '</control>')
    body = ''
    if focused:
        body += p.surface(0, 0, LIST_W, ROW_H, 'round_s.png', BLUE, CARD_R) + p.surface(RING, RING, LIST_W - 2 * RING, ROW_H - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING)
    else:
        body += p.image(0, 0, LIST_W, ROW_H, p.MEDIA + 'white.png', p.SURFACE) + p.image(PAD, 0, LIST_W - PAD, 2, p.MEDIA + 'white.png', p.SEP)
    switch = KIND('switch')
    on = 'String.IsEqual(ListItem.Property(on),true)'
    chevron = '[%s | %s]' % (KIND('value'), KIND('action'))
    wide = '%s + String.IsEmpty(ListItem.Label2)' % KIND('info')     # the remote's steps: one line across the row
    body += (p.label(PAD, 0, LIST_W - 2 * PAD - 520, ROW_H, '$INFO[ListItem.Label]', 'wd_button', p.WHITE, 'left',
                     '<scroll>%s</scroll><visible>!%s</visible>' % ('true' if focused else 'false', wide)) +
             p.label(PAD, 0, LIST_W - 2 * PAD, ROW_H, '$INFO[ListItem.Label]', 'wd_body', p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % wide) +
             p.label(LIST_W - PAD - 30 - 20 - 500, 0, 500, ROW_H, '$INFO[ListItem.Label2]', 'wd_body', p.GREY, 'right',
                     '<scroll>false</scroll><visible>!%s</visible>' % switch) +
             p.icon(LIST_W - PAD - 30, (ROW_H - 30) // 2, 30, 'chevron-right.png', p.GREY, '<visible>%s</visible>' % chevron) +
             p.image(LIST_W - PAD - 128, (ROW_H - 58) // 2, 128, 58, p.MEDIA + 'toggle_on.png', p.WHITE, '<visible>%s + %s</visible>' % (switch, on)) +
             p.image(LIST_W - PAD - 128, (ROW_H - 58) // 2, 128, 58, p.MEDIA + 'toggle_off.png', p.WHITE, '<visible>%s + !%s</visible>' % (switch, on)))
    return out + '<control type="group"><visible>!%s</visible>%s%s</control>' % (heading, dim, body)


def _pill(ident, y, inner, moves, visible='true'):
    v = '<visible>Control.HasFocus(%d)</visible>' % ident
    return ('<control type="group"><visible>%s</visible>' % visible +
            p.surface(CAT_X, y, CAT_W, 71, 'pill_72.png', BLUE, 35, v) + p.surface(CAT_X + RING, y + RING, CAT_W - 2 * RING, 71 - 2 * RING, 'pill_72.png', 'FF2C2C2E', 30) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>71</height><label></label><texturefocus /><texturenofocus />%s</control>'
            % (ident, CAT_X, y, CAT_W, moves) + inner + '</control>')


def page():
    title = p.label(M + 78 + 24, 28, 1500, 81, '[B]$INFO[%s][/B]' % PROP('sp.title'), 'wd_page', p.WHITE, 'left', '<scroll>false</scroll>')
    back_down = '<ondown condition="%s">%d</ondown><ondown>%d</ondown>' % (SOON, SOON_BACK, SETTINGS)
    back = home.back(back_down, '<onright condition="%s">%d</onright><onright>%d</onright>' % (SOON, SOON_BACK, SETTINGS), '', M)
    right = '<onright condition="%s">%d</onright><onright>%d</onright>' % (SOON, SOON_BACK, SETTINGS)
    sections = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
                '<onup>%d</onup><ondown condition="%s">%d</ondown><ondown>%d</ondown><onleft>%d</onleft>%s'
                '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
                % (SECTIONS, CAT_X, CAT_Y, CAT_W, LEVEL_Y - CAT_Y - 30, BACK, HAS_LEVEL, LEVEL, RESET, SECTIONS, right,
                   CAT_W, CAT_H, _section(False), CAT_W, CAT_H, _section(True)))
    level = _pill(LEVEL, LEVEL_Y,
                  p.label(CAT_X + 30, LEVEL_Y, 200, 71, '[B]Level[/B]', 'wd_button', p.WHITE, 'left', '<visible>String.IsEmpty(%s)</visible>' % PROP('sp.levelname')) +
                  p.label(CAT_X + 30, LEVEL_Y, CAT_W - 60, 71, '[B]$INFO[%s][/B]' % PROP('sp.levelname'), 'wd_button', p.WHITE, 'left') +
                  p.label(CAT_X + 200, LEVEL_Y, CAT_W - 230, 71, '$INFO[%s]' % PROP('sp.level'), 'wd_body', p.GREY, 'right'),
                  '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft>%s' % (SECTIONS, RESET, LEVEL, right), HAS_LEVEL)
    reset = _pill(RESET, RESET_Y, p.label(CAT_X, RESET_Y, CAT_W, 71, '[B]Reset to defaults[/B]', 'wd_button', p.WHITE, 'center', '<visible>String.IsEmpty(%s)</visible>' % PROP('sp.resetname')) +
                  p.label(CAT_X, RESET_Y, CAT_W, 71, '[B]$INFO[%s][/B]' % PROP('sp.resetname'), 'wd_button', p.WHITE, 'center'),
                  '<onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft>%s' % (HAS_LEVEL, LEVEL, SECTIONS, RESET, RESET, right))
    settings = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
                '<scrolltime tween="cubic" easing="out">200</scrolltime><onup>%d</onup><onleft>%d</onleft><onright>%d</onright><visible>!%s</visible>'
                '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
                % (SETTINGS, LIST_X, LIST_Y, LIST_W, H - LIST_Y - HELP_H - 30, BACK, SECTIONS, SETTINGS, SOON, LIST_W, ROW_H, _row(False), LIST_W, ROW_H, _row(True)))
    help_line = p.label(LIST_X + PAD, H - HELP_H - 20, LIST_W - 2 * PAD, HELP_H, '$INFO[Container(%d).ListItem.Property(help)]' % SETTINGS, 'wd_caption', p.GREY, 'left',
                        '<visible>!%s + Control.HasFocus(%d)</visible>' % (SOON, SETTINGS))
    soon_back_v = '<visible>Control.HasFocus(%d)</visible>' % SOON_BACK
    bx, by = LIST_X + (LIST_W - 300) // 2, 560
    soon = ('<control type="group"><visible>%s</visible>' % SOON +
            p.surface(LIST_X, LIST_Y, LIST_W, 560, 'round_s.png', p.SURFACE, CARD_R) +
            p.label(LIST_X, 300, LIST_W, 70, '[B]Coming soon[/B]', 'wd_page', p.WHITE, 'center') +
            p.label(LIST_X, 380, LIST_W, 50, '$INFO[%s]' % PROP('sp.soon.line'), 'wd_body', p.GREY, 'center') +
            p.surface(bx - RING, by - RING, 300 + 2 * RING, 78 + 2 * RING, 'pill_96.png', BLUE, 0, soon_back_v) +
            p.surface(bx, by, 300, 78, 'pill_96.png', p.WHITE, 0) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>300</width><height>78</height><label></label><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><onclick>SetFocus(%d)</onclick></control>'
            % (SOON_BACK, bx, by, BACK, SOON_BACK, SECTIONS, SOON_BACK, SECTIONS) +
            p.label(bx, by, 300, 78, '[B]Back[/B]', 'wd_button', 'FF000000', 'center') + '</control>')
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + back + title + sections + level + reset + settings + help_line + soon)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: settings page, desktop (Version 1.2 Set 2) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (SETTINGS, body))


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
