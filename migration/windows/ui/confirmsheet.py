"""Windows-only confirm and notice card (board docs: Boards/download-4-confirm-notice-mockups.html, approved by the owner 2026-12-22).

One centred card over the dimmed page that replaces Kodi's yes/no and OK boxes on the download path. IOSWinConfirm.xml reads window properties:
Confirm.title, Confirm.body, Confirm.b1 (the upper pill, white), Confirm.b2 (the lower pill,
grey; empty for a notice), Confirm.b3 (a third grey pill, board popups-06's Close; usually empty), Confirm.size = s | m | l (how much text the body holds, so the card is as tall as it needs and nothing is cut off).
The two stream messages (board Boards/v1.2/popups-06-stream-failed-mockups.html) have their own look, _stream_card.
Ids: 9801 the upper pill, 9802 the lower one, 9803 the third. The Python side is resources/lib/win_dialogs.py. A blue outline on the focused pill comes from dpad.py.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p

FILE = 'IOSWinConfirm.xml'
CARD_W, PAD = 800, 56
INNER = CARD_W - 2 * PAD
BUTTON_H, GAP = 80, 16
UPPER, LOWER, THIRD = 9801, 9802, 9803
# Board popups-06 (CSS x 2): the two stream messages, wider, with taller capsules that keep their fill and take a blue ring. Told apart by the third pill (only
# "Stream failed" has one) or by Confirm.kind.
S_W, S_PAD, S_R, S_BT, S_GAP, S_RING = 996, 48, 48, 100, 20, 6
S_INNER = S_W - 2 * S_PAD
NOTHING = 'String.IsEqual(Window.Property(Confirm.kind),none)'      # win_dialogs.card: never the title's words, they change with the language
THREE = '!String.IsEmpty(Window.Property(Confirm.b3))'
# Board popups-08 (CSS x 2): the VPN off card. A shield tile, the title, the words, a small grey note, a yellow line, two capsules. resources/lib/hosted_vpn.py asks
# for it and win_dialogs.shape() says how many lines each text takes: title-body-note-yellow.
VPN = 'String.IsEqual(Window.Property(Confirm.kind),vpn)'
V_W, V_PAD, V_R = 900, 48, 48
V_INNER = V_W - 2 * V_PAD
SHAPES = [(title, body, note, status) for title in (1, 2) for body in (2, 3) for note in (0, 2, 3) for status in (0, 1)]
def _shield():
    """The board's icon (a 24 px box, stroke 1.8): a shield with a cross in it."""
    import addonbrowse as ab
    curve = lambda a, b, c, d: [tuple((1 - t) ** 3 * a[i] + 3 * (1 - t) ** 2 * t * b[i] + 3 * (1 - t) * t * t * c[i] + t ** 3 * d[i] for i in (0, 1))
                                for t in (n / 16.0 for n in range(17))]
    outline = [(12, 3), (5, 6), (5, 12)] + curve((5, 12), (5, 16.5), (8, 19.5), (12, 21)) + curve((12, 21), (16, 19.5), (19, 16.5), (19, 12)) + [(19, 6), (12, 3)]
    return ab.line_icon([outline, [(9.5, 9.5), (14.5, 14.5)], [(14.5, 9.5), (9.5, 14.5)]], 96, 1.8)


TEXTURES = {'confirm_vpn_tile.png': lambda: p.rounded(104, 104, 28), 'confirm_vpn_shield.png': _shield, 'confirm_stream.png': lambda: p.rounded(112, 112, S_R), 'pill_%d.png' % S_BT: lambda: p.rounded(S_BT, S_BT, S_BT / 2),
            'pill_%d.png' % (S_BT + 2 * S_RING): lambda: p.rounded(S_BT + 2 * S_RING, S_BT + 2 * S_RING, S_BT / 2 + S_RING)}
BODY_H = {'s': 72, 'm': 144, 'l': 252}      # two, four and seven lines of wd_body


def _pill(ident, y, text, onup, ondown):
    """White with black text while it has focus (the board's focused button), grey with white text otherwise."""
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>FF000000</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>'
            '<onup>%d</onup><ondown>%d</ondown></control>' % (ident, PAD, y, INNER, BUTTON_H, text, p.WHITE, p.WHITE, p.MEDIA, p.SURFACE2, p.MEDIA, onup, ondown))


def _text(y, h, text, font, color, extra=''):
    return p.label(PAD, y, INNER, h, text, font, color, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>' + extra)


def _card(size, buttons):
    """The approved download card (board download-4): one or two pills."""
    body_h = BODY_H[size]
    y_buttons = 128 + body_h + 40
    height = y_buttons + BUTTON_H + (GAP + BUTTON_H) * (buttons - 1) + 52
    cond = 'String.IsEqual(Window.Property(Confirm.size),%s) + %sString.IsEmpty(Window.Property(Confirm.b2))' % (size, '' if buttons == 1 else '!')
    cond += ' + !' + VPN + {1: '', 2: ' + String.IsEmpty(Window.Property(Confirm.b3)) + !' + NOTHING}[buttons]
    body = _text(48, 56, '[B]$INFO[Window.Property(Confirm.title)][/B]', 'wd_page', p.WHITE)
    body += _text(128, body_h, '$INFO[Window.Property(Confirm.body)]', 'wd_body', p.GREY, '<height>%d</height>' % body_h)
    if buttons == 1:
        body += _pill(UPPER, y_buttons, '$INFO[Window.Property(Confirm.b1)]', UPPER, UPPER)
    else:
        body += _pill(UPPER, y_buttons, '$INFO[Window.Property(Confirm.b1)]', LOWER, LOWER)
        body += _pill(LOWER, y_buttons + BUTTON_H + GAP, '$INFO[Window.Property(Confirm.b2)]', UPPER, UPPER)
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s</control>'
            % (cond, CARD_W, height, p.surface(0, 0, CARD_W, height, 'group.png', p.SURFACE, 72), body))


def _stream_pill(ident, y, text, white, onup, ondown, inner=S_INNER):
    ring, ink = '<visible>Control.HasFocus(%d)</visible>' % ident, 'FF000000' if white else p.WHITE
    return (p.surface(S_PAD - S_RING, y - S_RING, inner + 2 * S_RING, S_BT + 2 * S_RING, 'pill_%d.png' % (S_BT + 2 * S_RING), 'FF0A84FF', S_BT // 2 + S_RING, ring) +
            p.surface(S_PAD, y, inner, S_BT, 'pill_%d.png' % S_BT, p.WHITE if white else p.SURFACE2, S_BT // 2) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>wd_v12_row</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown>%d</ondown></control>' % (ident, S_PAD, y, inner, S_BT, text, ink, ink, onup, ondown))


def _stream_card(size, buttons):
    """Board popups-06: "Stream failed" (three pills) and "No sources found" (two)."""
    body_h = {'s': 43, 'm': 129, 'l': 215}[size]
    first = 156 + body_h
    ids = (UPPER, LOWER, THIRD)[:buttons]
    height = first + buttons * S_BT + (buttons - 1) * S_GAP + 48
    pills = ''.join(_stream_pill(ident, first + k * (S_BT + S_GAP), '$INFO[Window.Property(Confirm.b%d)]' % (k + 1), k == 0, ids[k - 1], ids[(k + 1) % buttons])
                    for k, ident in enumerate(ids))
    cond = '%s + %s' % (THREE, 'String.IsEqual(Window.Property(Confirm.size),%s)' % size) if buttons == 3 else NOTHING
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s%s%s</control>'
            % (cond, S_W, height, p.surface(0, 0, S_W, height, 'confirm_stream.png', p.SURFACE, S_R),
               p.label(S_PAD, 48, S_INNER, 58, '[B]$INFO[Window.Property(Confirm.title)][/B]', 'wd_v12_title', p.WHITE, 'center', '<scroll>false</scroll>'),
               '<control type="textbox"><left>%d</left><top>122</top><width>%d</width><height>%d</height><font>wd_v12_text</font><textcolor>FFA1A1A6</textcolor><align>center</align>'
               '<label>$INFO[Window.Property(Confirm.body)]</label></control>' % (S_PAD, S_INNER, body_h), pills))


def _words(y, h, text, font, color):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>center</align>'
            '<label>%s</label></control>' % (V_PAD, y, V_INNER, h, font, color, text))


def _vpn_card(title, body, note, status):
    out = p.image((V_W - 104) // 2, 48, 104, 104, p.MEDIA + 'confirm_vpn_tile.png', 'FF3A2D05')
    out += p.image((V_W - 60) // 2, 70, 60, 60, p.MEDIA + 'confirm_vpn_shield.png', 'FFFFD60A')
    y = 176
    out += _words(y, 52 * title, '[B]$INFO[Window.Property(Confirm.title)][/B]', 'wd_v12_title', p.WHITE)
    y += 52 * title + 16
    out += _words(y, 40 * body, '$INFO[Window.Property(Confirm.body)]', 'wd_v12_text', 'FFA1A1A6')
    y += 40 * body + 12
    if note:
        out += _words(y, 34 * note, '$INFO[Window.Property(Confirm.note)]', 'wd_v12_small', 'FF8E8E93')
        y += 34 * note + 12
    if status:
        out += _words(y, 34, '$INFO[Window.Property(Confirm.status)]', 'wd_v12_small', 'FFFFD60A')
        y += 34 + 12
    y += 20
    out += _stream_pill(UPPER, y, '$INFO[Window.Property(Confirm.b1)]', True, LOWER, LOWER, V_INNER)
    out += _stream_pill(LOWER, y + S_BT + S_GAP, '$INFO[Window.Property(Confirm.b2)]', False, UPPER, UPPER, V_INNER)
    height = y + 2 * S_BT + S_GAP + 48
    return ('<control type="group"><visible>%s + String.IsEqual(Window.Property(Confirm.shape),%d-%d-%d-%d)</visible><centerleft>50%%</centerleft><centertop>50%%</centertop>'
            '<width>%d</width><height>%d</height>%s%s</control>'
            % (VPN, title, body, note, status, V_W, height, p.surface(0, 0, V_W, height, 'confirm_stream.png', p.SURFACE, V_R), out))


def window():
    stream = '[%s | %s | %s]' % (THREE, NOTHING, VPN)
    dim = (p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '99000000', '<visible>!%s</visible>' % stream) +
           p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', 'C7000000', '<visible>%s</visible>' % stream))
    cards = ''.join(_card(size, n) for size in ('s', 'm', 'l') for n in (1, 2)) + ''.join(_stream_card(size, 3) for size in ('s', 'm', 'l')) + _stream_card('s', 2) + ''.join(_vpn_card(*shape) for shape in SHAPES)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, confirm and notice card (download path) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n') % (p.MARKER, LOWER, dim, cards)


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    for name, draw in TEXTURES.items():
        if not (media / name).is_file():
            media.mkdir(parents=True, exist_ok=True)
            (media / name).write_bytes(draw())
    target = Path(skin) / '1080i' / FILE
    text = window()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [FILE]
