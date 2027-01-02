"""Windows-only Providers overview (IOSProvidersHome.xml), board settings-23, screens 1 and 3 (Sir, 2026-12-27): the numbers over every section that has a check, who needs
a look, and one card per section. providers_board.py fills the window properties: title, n.*, sum.note, attn.lead / attn.1-4 / attn.more, running, run.*, offline,
card.N.name / count / line / chip / tone (use | standby | none). Ids: 9001 back, 9690 Check all, 9691 Stop, 9701-9704 names on the amber bar, 9705 "and N more",
9611-9614 the cards."""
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
import providerspage as lp
import focusring

NAME = 'IOSProvidersHome.xml'
MARGIN, W, PAD = lp.MARGIN, lp.W, lp.PAD
CARD_Y, CARD_H, GAP = 496, 134, 10
ATTN = lp.ATTN
NO_ATTN = lp.NO_ATTN
# the dot and words of a card's chip, by tone
CHIP = (('use', 'FF30D158'), ('standby', 'FF8E8E93'), ('none', 'FF8E8E93'))


def _card(n):
    y = CARD_Y + (n - 1) * (CARD_H + GAP)
    key = 'card.%d' % n
    P = lp._P
    out = ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>' % (MARGIN, y, W, CARD_H) +
           p.surface(0, 0, W, CARD_H, 'group.png', p.SURFACE, 72) +
           '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s</control>' % (9610 + n, W, CARD_H, lp.sp.highlight(p, W, CARD_H)) +
           p.label(PAD, 6, 1200, 46, P(key + '.name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
           p.label(PAD, 50, 1300, 36, P(key + '.count'), 'wd_caption', p.WHITE, 'left', '<scroll>false</scroll>') +
           p.label(PAD, 88, 1300, 36, P(key + '.line'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))
    for tone, colour in CHIP:
        out += p.label(W - PAD - 440, 0, 390, CARD_H, P(key + '.chip'), 'wd_caption', colour, 'right',
                       '<scroll>false</scroll><visible>String.IsEqual(Window().Property(%s.tone),%s)</visible>' % (key, tone))
    return out + p.icon(W - PAD - 30, (CARD_H - 30) // 2, 30, 'chevron-right.png', p.DIM) + focusring.image(0, 0, W, CARD_H, 26, 9610 + n) + '</control>'


def _at(y, height, inner, cond=''):
    return ('<control type="group">%s<left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control>'
            % ('<visible>%s</visible>' % cond if cond else '', MARGIN, y, W, height, inner))


def navigate(root):
    """Down: Back, Check all, the amber bar, the four cards. Up goes back the same way."""
    def add(control, element, ident, condition=''):
        node = ET.SubElement(control, element)
        node.text = str(ident)      # a bare id: the keyboard check reads only these
        if condition:
            node.set('condition', condition)

    can = '%s + %s' % (lp.IDLE, lp.ONLINE)
    greyed = '%s + %s' % (lp.IDLE, lp.OFFLINE)
    for control in root.iter('control'):
        ident = int(control.get('id') or 0)
        if ident == 9309:                                          # the amber bar: its buttons take these
            add(control, 'onup', 9691, lp.RUNNING)
            add(control, 'onup', 9690, can)
            add(control, 'onup', 9001, greyed)
            add(control, 'ondown', 9611)
        elif control.get('type') != 'button':
            continue
        elif ident == 9001:
            add(control, 'ondown', 9691, lp.RUNNING)
            add(control, 'ondown', 9690, can)
            add(control, 'ondown', 9701, '%s + %s' % (greyed, ATTN))
            add(control, 'ondown', 9611, '%s + %s' % (greyed, NO_ATTN))
        elif ident in (9690, 9691):
            add(control, 'onup', 9001)
            add(control, 'onleft', 9001)
            add(control, 'ondown', 9701, ATTN)
            add(control, 'ondown', 9611, NO_ATTN)
        elif ident == 9611:
            add(control, 'onup', 9701, ATTN)
            add(control, 'onup', 9691, '%s + %s' % (NO_ATTN, lp.RUNNING))
            add(control, 'onup', 9690, '%s + %s' % (NO_ATTN, can))
            add(control, 'onup', 9001, '%s + %s' % (NO_ATTN, greyed))
            add(control, 'ondown', 9612)
        elif 9612 <= ident <= 9614:
            add(control, 'onup', ident - 1)
            add(control, 'ondown', min(9614, ident + 1))


def page():
    head = (_at(172, 160, lp._summary()) +
            _at(336, 60, lp.wrapped(PAD, W - 2 * PAD, 54, lp._P('sum.note'), p.GREY)) +
            _at(400, 88, lp._attention(), '%s + %s' % (ATTN, lp.IDLE)) +
            _at(328, 160, lp.progress_card(), lp.RUNNING))
    body = (p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + head + ''.join(_card(n) for n in range(1, 5)) +
            lp.top_bar('title').replace(lp.CHECKS, 'true'))
    root = ET.fromstring('<window><defaultcontrol always="true">9611</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % body)
    navigate(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Providers overview, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
