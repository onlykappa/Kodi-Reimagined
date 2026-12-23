"""Windows-only confirm and notice card (board docs: Boards/download-4-confirm-notice-mockups.html, approved by the owner 2026-12-22).

One centred card over the dimmed page that replaces Kodi's yes/no and OK boxes on the download path. IOSWinConfirm.xml reads window properties:
Confirm.title, Confirm.body, Confirm.b1 (the upper pill, white), Confirm.b2 (the lower pill,
grey; empty for a notice), Confirm.size = s | m | l (how much text the body holds, so the card is as tall as it needs and nothing is cut off).
Ids: 9801 the upper pill, 9802 the lower one. The Python side is resources/lib/win_dialogs.py. A blue outline on the focused pill comes from dpad.py.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import portrait as p

FILE = 'IOSWinConfirm.xml'
CARD_W, PAD = 800, 56
INNER = CARD_W - 2 * PAD
BUTTON_H, GAP = 80, 16
UPPER, LOWER = 9801, 9802
BODY_H = {'s': 72, 'm': 144, 'l': 252}      # two, four and seven lines of wd_body


def _pill(ident, y, fill, text, ink, onup, ondown, visible=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>'
            '<onup>%d</onup><ondown>%d</ondown>%s</control>' % (ident, PAD, y, INNER, BUTTON_H, text, ink, ink, fill, p.MEDIA, fill, p.MEDIA, onup, ondown,
                                                              '<visible>%s</visible>' % visible if visible else ''))


def _text(y, h, text, font, color, extra=''):
    return p.label(PAD, y, INNER, h, text, font, color, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>' + extra)


def _card(size, buttons):
    body_h = BODY_H[size]
    y_buttons = 128 + body_h + 40
    height = y_buttons + BUTTON_H + ((GAP + BUTTON_H) if buttons == 2 else 0) + 52
    cond = 'String.IsEqual(Window.Property(Confirm.size),%s) + %sString.IsEmpty(Window.Property(Confirm.b2))' % (size, '' if buttons == 1 else '!')
    body = _text(48, 56, '[B]$INFO[Window.Property(Confirm.title)][/B]', 'wd_page', p.WHITE)
    body += _text(128, body_h, '$INFO[Window.Property(Confirm.body)]', 'wd_body', p.GREY, '<height>%d</height>' % body_h)
    if buttons == 1:
        body += _pill(UPPER, y_buttons, p.WHITE, '$INFO[Window.Property(Confirm.b1)]', 'FF000000', UPPER, UPPER)
    else:
        body += _pill(UPPER, y_buttons, p.WHITE, '$INFO[Window.Property(Confirm.b1)]', 'FF000000', LOWER, LOWER)
        body += _pill(LOWER, y_buttons + BUTTON_H + GAP, p.SURFACE2, '$INFO[Window.Property(Confirm.b2)]', p.WHITE, UPPER, UPPER)
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s</control>'
            % (cond, CARD_W, height, p.surface(0, 0, CARD_W, height, 'group.png', p.SURFACE, 72), body))


def window():
    dim = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '99000000')
    cards = ''.join(_card(size, n) for size in ('s', 'm', 'l') for n in (1, 2))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, confirm and notice card (download path) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n') % (p.MARKER, LOWER, dim, cards)


def install(skin):
    target = Path(skin) / '1080i' / FILE
    text = window()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [FILE]
