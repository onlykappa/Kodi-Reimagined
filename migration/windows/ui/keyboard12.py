"""Windows-only: the one keyboard of the app (Version 1.2 Set 2 board 11 screen 3, 40 Design/Boards/v1.2/settings-11-controls-mockups.html, approved 2026-12-22;
Sir: "i love that keyboard ensure thats the only one that shows everywhere"). It replaces the 1.1 text box without keys (keyboard.py, installed first; its search
headings stay) by drawing Kodi's own keyboard dialog, DialogKeyboard.xml, in the board's look, so every text box in Kodi and in our pages (set_controls.type_text and
the add-on search use Kodi's input) shows this keyboard and Kodi's own never does.

Kodi's ids for this dialog: 311 the heading, 312 the text (a real edit box: a PC keyboard types straight in and Ctrl+V pastes), the keys 100-109, 120-129, 140-149,
160-169 (Kodi writes the letters of the chosen layout into them; Kodi's English layout gives 1-0, q-p, a-l ;, z-m , . /), 302 Shift (capitals, and ! @ # $ % ^ & * ( ) _ +
on the top row), 304 symbols (Kodi's accented letters and signs), 32 Space, 8 Delete, 300 Done ("Search" when the heading says Search), 301 Close, 310 Show (Kodi
shows it for hidden text). Paste presses Kodi's paste action on the text box.
Kodi's keys 110-112, 130-132 and 150 (the rest of its wider rows: - = ` [ ] \\ ') are left out, as on the board.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import addonshome as home
import capsule

FILE = 'DialogKeyboard.xml'
W, H = home.W, home.H
BLUE, FOCUS_FILL, RING, CARD_R = home.BLUE, home.FOCUS_FILL, home.RING, home.CARD_R
HEADING, EDIT, DONE, CLOSE, SHIFT, SYMBOLS, SPACE, DELETE, SHOW = 311, 312, 300, 301, 302, 304, 32, 8, 310
PASTE = 9624
ROWS = (100, 120, 140, 160)
KEY_W, KEY_H, GAP = 112, 84, 12
CW = 10 * KEY_W + 9 * GAP + 120
CH = 860
CX, CY = (W - CW) // 2, (H - CH) // 2
KX = CX + 60
EY = CY + 150
KY = EY + 130
SEARCHING = 'String.Contains(Control.GetLabel(%d),Search)' % HEADING


def key_id(r, c):
    return ROWS[r] + c


def _ring(ident, x, y, w, h, texture='round_s.png', border=0):
    return p.surface(x - RING, y - RING, w + 2 * RING, h + 2 * RING, texture, BLUE, border, '<visible>Control.HasFocus(%d)</visible>' % ident)


def _key(r, c):
    ident = key_id(r, c)
    x, y = KX + c * (KEY_W + GAP), KY + r * (KEY_H + GAP)
    up = key_id(r - 1, c) if r else EDIT
    down = key_id(r + 1, c) if r < 3 else (SHIFT if c < 2 else SYMBOLS if c < 4 else SPACE)
    left = key_id(r, c - 1) if c else ident
    right = key_id(r, c + 1) if c < 9 else ident
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_action</font><textcolor>%s</textcolor>'
            '<focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="%d">%sfocus_row.png</texturefocus><texturenofocus border="%d" colordiffuse="FF2C2C2E">%sround_s.png</texturenofocus>'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control>'
            % (ident, x, y, KEY_W, KEY_H, p.WHITE, p.WHITE, CARD_R, p.MEDIA, CARD_R, p.MEDIA, up, down, left, right))


def _pill(ident, x, y, w, text, fill, ink, up, down, left, right, kind='button', clicks=()):
    return (capsule.button(ident, x, y, w, 78, fill) +      # a true capsule, black gap and blue ring on focus (board 11 .wbtn)
            '<control type="%s" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>78</height><label>%s</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />%s'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>%s</control>'
            % (kind, ident, x, y, w, text, ink, ink,
               '<textureradioonfocus /><textureradioonnofocus /><textureradioofffocus /><textureradiooffnofocus />' if kind == 'radiobutton' else '',
               up, down, left, right, ''.join('<onclick>%s</onclick>' % c for c in clicks)))


def window():
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', 'B3000000')
    card = p.surface(CX, CY, CW, CH, 'round_s.png', 'FF1C1C1E', CARD_R)
    heading = ('<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>60</height><font>wd_action</font><textcolor>%s</textcolor>'
               '<align>center</align><aligny>center</aligny><label></label></control>' % (HEADING, CX, CY + 30, CW, p.WHITE))
    sub = p.label(CX + 40, CY + 90, CW - 80, 44, 'Type it, or paste what you copied.', 'wd_body', p.GREY, 'center', '<visible>!%s</visible>' % SEARCHING)
    field_w = CW - 120 - 190
    edit = (p.surface(KX, EY, CW - 120, 100, 'round_s.png', 'FF2C2C2E', CARD_R) + _ring(EDIT, KX, EY, field_w, 100, 'round_s.png', CARD_R) +
            '<control type="edit" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>100</height><font>wd_action</font><textcolor>%s</textcolor>'
            '<focusedcolor>%s</focusedcolor><textoffsetx>30</textoffsetx><aligny>center</aligny><texturefocus /><texturenofocus />'
            '<ondown>%d</ondown><onup>%d</onup><onleft>%d</onleft><onright>%d</onright></control>'
            % (EDIT, KX, EY, field_w, p.WHITE, p.WHITE, key_id(0, 0), EDIT, EDIT, SHOW) +
            # Show, for hidden text: Kodi enables 310 only then
            '<control type="group"><visible>Control.IsEnabled(%d)</visible>%s</control>' % (SHOW, _pill(SHOW, KX + CW - 120 - 170, EY + 11, 150, 'Show', capsule.GREY, p.WHITE,
                                                                                                           SHOW, key_id(0, 9), EDIT, SHOW)))
    keys = ''.join(_key(r, c) for r in range(4) for c in range(10))
    r1 = KY + 4 * (KEY_H + GAP) + 10
    r2 = r1 + 96
    tools = (_pill(SHIFT, KX, r1, 235, '⇧ Shift', capsule.GREY, p.WHITE, key_id(3, 0), PASTE, SHIFT, SYMBOLS, 'radiobutton') +
             _pill(SYMBOLS, KX + 255, r1, 235, '@ _ #', capsule.GREY, p.WHITE, key_id(3, 2), DELETE, SHIFT, SPACE, 'radiobutton') +
             _pill(SPACE, KX + 510, r1, CW - 120 - 510, 'Space', capsule.GREY, p.WHITE, key_id(3, 6), DONE, SYMBOLS, SPACE) +
             _pill(PASTE, KX, r2, 300, 'Paste', capsule.GREY, p.WHITE, SHIFT, PASTE, PASTE, DELETE, clicks=('SetFocus(%d)' % EDIT, 'Action(Paste)')) +
             _pill(DELETE, KX + 320, r2, 260, 'Delete', capsule.GREY, p.WHITE, SYMBOLS, DELETE, PASTE, DONE) +
             _pill(DONE, KX + CW - 120 - 580, r2, 280, '', p.WHITE, 'FF000000', SPACE, DONE, DELETE, CLOSE) +
             p.label(KX + CW - 120 - 580, r2, 280, 78, '[B]Search[/B]', 'wd_button', 'FF000000', 'center', '<visible>%s</visible>' % SEARCHING) +
             p.label(KX + CW - 120 - 580, r2, 280, 78, '[B]Done[/B]', 'wd_button', 'FF000000', 'center', '<visible>!%s</visible>' % SEARCHING) +
             _pill(CLOSE, KX + CW - 120 - 280, r2, 280, 'Close', 'FF2C2C2E', p.WHITE, SPACE, CLOSE, DONE, CLOSE))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: the one keyboard, desktop (Version 1.2 Set 2 board 11) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="140">WindowOpen</animation><animation effect="fade" start="100" end="0" time="100">WindowClose</animation>'
            '<controls>%s<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s%s%s%s%s</control></controls></window>\n'
            % (PASTE, dim, W, H, card, heading, sub, edit, keys, tools))   # the card in the middle of a taller screen (16:10, 3:2)


def install(skin):
    target = Path(skin) / '1080i' / FILE
    text = window()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [FILE]
