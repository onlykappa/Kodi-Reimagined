"""Windows-only: a film and TV provider's own page (IOSStreamProvider.xml), the approved board settings-22, screen 2 (Sir, 2026-12-27).

A card on the left with the name and state, one big white button (Check again) and under it the switch and Repair. On the right: what happened, its sources, the last check.
The Sports providers keep IOSProvider.xml (providerdetailpage.py). providers_page.py fills the window properties: name, covers, head.status / head.tone / head.dot, busy, on,
switch.label, offline, what.title / what.text / what.tone (warn | info), src.title / unknown / name / sub / status / tone / dot, when, facts, fact.N.label / value.
Ids: 9001 back, 9612 Check again, 9611 the switch, 9614 Repair, 9620 the source row. The multi-source screen of the board is not drawn: no provider of ours has several
sources of its own.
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
import settings_page as sp
import focusring

NAME = 'IOSStreamProvider.xml'
MARGIN = 90
TOP = 168
CARD_W, CARD_H = 560, 872
MAIN_X = MARGIN + CARD_W + 40
MAIN_W = 1920 - MARGIN - MAIN_X
PAD = 32
ROW = 88
AMBER_PLATE, AMBER = 'FF2A1F0C', 'FFFFCC66'
ONLINE = 'String.IsEmpty(Window().Property(offline))'
OFFLINE = '!String.IsEmpty(Window().Property(offline))'
IDLE = 'String.IsEmpty(Window().Property(busy))'
BUSY = '!String.IsEmpty(Window().Property(busy))'
SOURCE = 'String.IsEmpty(Window().Property(src.unknown))'
UNKNOWN = '!String.IsEmpty(Window().Property(src.unknown))'


def _P(key):
    return '$INFO[Window().Property(%s)]' % key


def _is(key, value):
    return 'String.IsEqual(Window().Property(%s),%s)' % (key, value)


def _set(key):
    return '!String.IsEmpty(Window().Property(%s))' % key


def _visible(cond):
    return '<visible>%s</visible>' % cond if cond else ''


def _toned(key, x, y, w, h, text, font, align='right'):
    out = ''
    for tone, colour in sp.TONES:
        out += p.label(x, y, w, h, text, font, colour, align, '<scroll>false</scroll>' + _visible(_is(key, tone)))
    return out


def _button(ident, x, y, w, h, moves, extra=''):
    nav = ''.join('<on%s>%d</on%s>' % (way, target, way) for way, target in moves)
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s%s</control>'
            % (ident, x, y, w, h, extra, nav, ''))


def _card():
    inner_w = CARD_W - 2 * PAD
    button_y, list_y = CARD_H - 24 - 2 * ROW - 24 - 92, CARD_H - 24 - 2 * ROW
    out = ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>' % (MARGIN, TOP, CARD_W, CARD_H) +
           p.surface(0, 0, CARD_W, CARD_H, 'group.png', p.SURFACE, 72) +
           p.label(PAD, 56, inner_w, 80, _P('name'), 'wd_page', p.WHITE, 'center', '<scroll>false</scroll>') +
           p.label(PAD, 140, inner_w, 50, _P('covers'), 'wd_body', p.GREY, 'center', '<scroll>false</scroll>') +
           p.surface(CARD_W // 2 - 170, 214, 340, 60, 'round_s.png', p.SURFACE2, 26) +
           p.surface(CARD_W // 2 - 146, 235, 18, 18, 'avatar.png', _P('head.dot')) +
           _toned('head.tone', CARD_W // 2 - 120, 214, 270, 60, _P('head.status'), 'wd_button', 'left'))
    bx = PAD
    # Check again: one button, whose word changes, so the ring stays on it while it checks. Without internet it is greyed and the arrows pass it by.
    out += (p.surface(bx, button_y, inner_w, 92, 'round_s.png', 'FFFFFFFF', 26, _visible(ONLINE)) +
            p.surface(bx, button_y, inner_w, 92, 'round_s.png', 'FF3A3A3C', 26, _visible(OFFLINE)) +
            _button(9612, bx, button_y, inner_w, 92, (('up', 9001), ('down', 9611), ('left', 9612), ('right', 9620)),
                    '<enable>%s</enable><texturefocus /><texturenofocus />' % ONLINE) +
            p.label(bx, button_y, inner_w, 92, 'Check again', 'wd_button', 'FF000000', 'center', _visible('%s + %s' % (ONLINE, IDLE))) +
            p.label(bx, button_y, inner_w, 92, 'Checking', 'wd_button', 'FF000000', 'center', _visible('%s + %s' % (ONLINE, BUSY))) +
            p.label(bx, button_y, inner_w, 92, 'Check again', 'wd_button', 'FF8E8E93', 'center', _visible(OFFLINE)) +
            focusring.image(bx, button_y, inner_w, 92, 30, 9612, True))
    out += (p.surface(bx, list_y, inner_w, 2 * ROW, 'group.png', p.SURFACE2, 72) +
            _button(9611, bx, list_y, inner_w, ROW, (('down', 9614), ('left', 9611), ('right', 9620)), sp.highlight(p, inner_w, ROW)) +
            p.label(bx + 24, list_y, inner_w - 180, ROW, _P('switch.label'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.image(bx + inner_w - 24 - 100, list_y + (ROW - 45) // 2, 100, 45, p.MEDIA + 'toggle_on.png', p.WHITE, _visible(_set('on'))) +
            p.image(bx + inner_w - 24 - 100, list_y + (ROW - 45) // 2, 100, 45, p.MEDIA + 'toggle_off.png', p.WHITE, _visible('String.IsEmpty(Window().Property(on))')) +
            focusring.image(bx, list_y, inner_w, ROW, 26, 9611) +
            p.image(bx + 24, list_y + ROW, inner_w - 48, 2, p.MEDIA + 'white.png', p.SEP) +
            _button(9614, bx, list_y + ROW, inner_w, ROW, (('up', 9611), ('down', 9614), ('left', 9614), ('right', 9620)), sp.highlight(p, inner_w, ROW)) +
            p.label(bx + 24, list_y + ROW, 220, ROW, 'Repair', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(bx + 244, list_y + ROW, inner_w - 268, ROW, 'Try to fix it', 'wd_caption', p.GREY, 'right', '<scroll>false</scroll>') +
            focusring.image(bx, list_y + ROW, inner_w, ROW, 26, 9614))
    # Up from the switch goes to the big button, or past it to Back while it is greyed
    out = out.replace('<control type="button" id="9611">', '<control type="button" id="9611"><onup condition="%s">9612</onup><onup condition="%s">9001</onup>'
                      % (ONLINE, OFFLINE))
    return out + '</control>'


def _block(height, inner, cond=''):
    return '<control type="group">%s<width>%d</width><height>%d</height>%s</control>' % (_visible(cond), MAIN_W, height, inner)


def _what():
    def card(plate, title_colour, cond):
        return (p.surface(0, 0, MAIN_W, 210, 'group.png', plate, 72, _visible(cond)) +
                p.label(PAD, 18, MAIN_W - 2 * PAD, 50, _P('what.title'), 'wd_button', title_colour, 'left', '<scroll>false</scroll>' + _visible(cond)))
    inner = (card(AMBER_PLATE, AMBER, _is('what.tone', 'warn')) + card(p.SURFACE, p.WHITE, _is('what.tone', 'info')) +
             p.label(PAD, 74, MAIN_W - 2 * PAD, 124, _P('what.text'), 'wd_body', p.WHITE, 'left', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>'))
    return _block(230, inner, _set('what.title'))


def _dashes(x, y, w, h):
    """A dashed edge: nobody must read an unknown list as an empty one."""
    colour = 'FF5A5A5E'
    out = ''
    for left in range(x + 12, x + w - 26, 26):
        out += p.image(left, y, 14, 3, p.MEDIA + 'white.png', colour) + p.image(left, y + h - 3, 14, 3, p.MEDIA + 'white.png', colour)
    for top in range(y + 12, y + h - 26, 26):
        out += p.image(x, top, 3, 14, p.MEDIA + 'white.png', colour) + p.image(x + w - 3, top, 3, 14, p.MEDIA + 'white.png', colour)
    return out


def _sources():
    inner_w = MAIN_W - 2 * PAD
    head = p.label(PAD, 14, inner_w, 46, _P('src.title'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    row = (_button(9620, 16, 70, MAIN_W - 32, 104, (('up', 9001), ('down', 9620), ('left', 9612), ('right', 9620)), sp.highlight(p, MAIN_W - 32, 104)) +
           p.surface(PAD + 8, 113, 18, 18, 'avatar.png', _P('src.dot')) +
           p.label(PAD + 52, 78, inner_w - 320, 46, _P('src.name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
           p.label(PAD + 52, 126, inner_w - 320, 40, _P('src.sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
           _toned('src.tone', MAIN_W - PAD - 260, 70, 250, 104, _P('src.status'), 'wd_caption') +
           focusring.image(16, 70, MAIN_W - 32, 104, 26, 9620))
    known = p.surface(0, 0, MAIN_W, 190, 'group.png', p.SURFACE, 72) + head + row
    unknown = (p.surface(0, 0, MAIN_W, 190, 'group.png', p.SURFACE, 72) + head + _dashes(PAD, 68, inner_w, 106) +
               p.label(PAD + 30, 76, inner_w - 60, 46, _P('src.name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
               p.label(PAD + 30, 124, inner_w - 60, 40, _P('src.sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))
    named = _set('src.title') + ' + '      # a sports site and the two open hosted providers have no sources block
    return _block(210, known, named + SOURCE) + _block(210, unknown, named + UNKNOWN)


def _about():
    """Board settings-23, screen 4: what kind a hosted provider is, when it is used, and the VPN."""
    line = 60
    inner = (p.surface(0, 0, MAIN_W, 70 + 3 * line + 12, 'group.png', p.SURFACE, 72) + p.label(PAD, 14, 400, 46, 'ABOUT', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))
    for n in range(1, 4):
        y = 70 + (n - 1) * line
        inner += ((p.image(PAD, y, MAIN_W - 2 * PAD, 2, p.MEDIA + 'white.png', p.SEP) if n > 1 else '') +
                  p.label(PAD, y, 180, line, _P('about.%d.label' % n), 'wd_body', p.GREY, 'left', '<scroll>false</scroll>') +
                  p.label(PAD + 200, y, MAIN_W - 2 * PAD - 200, line, _P('about.%d.value' % n), 'wd_caption', p.WHITE, 'right', '<scroll>true</scroll>'))
    return _block(70 + 3 * line + 32, inner, _set('about'))


def _last_check():
    line = 60
    out = ''
    for count in range(1, 6):
        height = 70 + count * line + 12
        inner = (p.surface(0, 0, MAIN_W, height, 'group.png', p.SURFACE, 72) +
                 p.label(PAD, 14, 400, 46, 'LAST CHECK', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))
        for n in range(1, count + 1):
            y = 70 + (n - 1) * line
            inner += ((p.image(PAD, y, MAIN_W - 2 * PAD, 2, p.MEDIA + 'white.png', p.SEP) if n > 1 else '') +
                      p.label(PAD, y, 360, line, _P('fact.%d.label' % n), 'wd_body', p.GREY, 'left', '<scroll>false</scroll>') +
                      p.label(PAD + 380, y, MAIN_W - 2 * PAD - 380, line, _P('fact.%d.value' % n), 'wd_body', p.WHITE, 'right', '<scroll>false</scroll>'))
        out += _block(height + 20, inner, _is('facts', str(count)))
    return out


def page():
    column = ('<control type="grouplist" id="9300"><left>%d</left><top>%d</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
              '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>' % (MAIN_X, TOP, MAIN_W, _what() + _sources() + _about() + _last_check()))
    arrow = p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [('', 'Close')], '<ondown>9612</ondown><onright>9612</onright>')
    title = p.label(MARGIN + 100, 40, 800, 108, 'Providers', 'wd_page', p.WHITE, 'left', '<scroll>false</scroll>')
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + _card() + column + title + arrow
    root = ET.fromstring('<window><defaultcontrol always="true">9612</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % body)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: film and TV provider page, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
