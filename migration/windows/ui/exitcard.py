"""Windows-only Exit card (owner approved the mockup docs/design/windows-exit-mockups.html, 2026-12-10).

An 800-wide centred pop-up over the dimmed Home: Close (hide the window, transfers keep going), Restart, Quit Kodi, Cancel. When transfers are
running, or a film plays on the TV from this PC, an amber note (Exit.note) says what each choice does to them; Quit and Restart then ask once more ("Keep Kodi open" is the primary action there).
The window is IOSExit.xml; exit_page.py in the Windows bootstrap add-on opens it and sets its state window properties:
Exit.state = ask | confirm | restarting, Exit.busy = true when transfers run, Exit.count, Exit.what = Quit | Restart, Exit.title and Exit.anyway the second question's words.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p

FILE = 'IOSExit.xml'
CARD_W, PAD = 800, 48
INNER = CARD_W - 2 * PAD
BUTTON_H = 80
AMBER = 'FFFF9F0A'
RED = 'FFFF453A'
IDLE = (9801, 9802, 9803, 9804)      # Close, Restart, Quit Kodi, Cancel (nothing running)
BUSY = (9811, 9812, 9813, 9814)      # the same, with the transfers note
CONFIRM = (9821, 9822)               # Keep Kodi open, Quit anyway / Restart anyway
IDS = IDLE + BUSY + CONFIRM
ACTIONS = {9801: 'close', 9811: 'close', 9802: 'restart', 9812: 'restart', 9803: 'quit', 9813: 'quit', 9804: 'cancel', 9814: 'cancel', 9821: 'keep', 9822: 'confirm'}


def _state(*names):
    return ' | '.join('String.IsEqual(Window.Property(Exit.state),%s)' % n for n in names)


def _pill(ident, y, fill, text, onup, ondown, dark=False):
    ink = 'FF000000' if dark else p.WHITE
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>'
            '<onup>%d</onup><ondown>%d</ondown></control>' % (ident, PAD, y, INNER, BUTTON_H, text, ink, ink, fill, p.MEDIA, fill, p.MEDIA, onup, ondown))


def _link(ident, y, text, onup, ondown):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>60</height><label>%s</label><font>wd_body</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown>%d</ondown></control>' % (ident, PAD, y, INNER, text, p.ACCENT, p.WHITE, onup, ondown))


def _text(y, h, text, font, color, extra=''):
    return p.label(PAD, y, INNER, h, text, font, color, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>' + extra)


def _card(height, condition, body):
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s</control>'
            % (condition, CARD_W, height, p.surface(0, 0, CARD_W, height, 'group.png', p.SURFACE, 72), body))


def _ask(ids, busy):
    close, restart, quit_, cancel = ids
    y = 168
    body = _text(44, 52, '[B]Exit Kodi[/B]', 'wd_page', p.WHITE)
    body += _text(104, 40, 'Close hides Kodi to the taskbar. Quit ends it.' if not busy else 'Your accounts, library and settings are kept.', 'wd_body', p.GREY)
    if busy:
        body += p.surface(PAD, y, INNER, 118, 'group.png', 'FF2A1F0A', 12)
        body += _text(y + 14, 92, '$INFO[Window.Property(Exit.note)]', 'wd_caption', AMBER, '<height>92</height>')      # exit_page.words: the transfers, the film on the TV, or both
        y += 142
    body += _pill(close, y, p.WHITE, 'Close', cancel, restart, True)
    body += _pill(restart, y + 96, p.SURFACE2, 'Restart', close, quit_)
    body += _pill(quit_, y + 192, RED, 'Quit Kodi', restart, cancel)
    body += _link(cancel, y + 288, 'Cancel', quit_, close)
    height = y + 288 + 60 + 40
    cond = '[%s] + %sString.IsEmpty(Window.Property(Exit.busy))' % (_state('ask'), '!' if busy else '')
    return _card(height, cond, body)


def _confirm():
    keep, go = CONFIRM
    body = _text(44, 52, '[B]$INFO[Window.Property(Exit.title)][/B]', 'wd_page', p.WHITE)      # exit_page: a whole sentence, so every language words it its own way
    body += _text(104, 80, '$INFO[Window.Property(Exit.question)]', 'wd_body', p.GREY, '<height>108</height>')
    body += _pill(keep, 214, p.WHITE, 'Keep Kodi open', go, go, True)
    body += _pill(go, 310, RED, '$INFO[Window.Property(Exit.anyway)]', keep, keep)
    return _card(430, _state('confirm'), body)


def _restarting():
    body = _text(40, 52, '[B]Restarting Kodi[/B]', 'wd_page', p.WHITE)
    body += _text(100, 40, 'This takes a few seconds.', 'wd_body', p.GREY)
    return _card(190, _state('restarting'), body)


def window():
    dim = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '99000000')
    cards = _ask(IDLE, False) + _ask(BUSY, True) + _confirm() + _restarting()
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop exit card -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n') % (p.MARKER, IDLE[0], dim, cards)


def install(skin):
    target = Path(skin) / '1080i' / FILE
    text = window()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [FILE]
