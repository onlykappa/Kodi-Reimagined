"""Windows-only: the one keyboard of the app (Version 1.2 Set 2 board 11 screen 3, 40 Design/Boards/v1.2/settings-11-controls-mockups.html, approved 2026-12-22;
Sir: "i love that keyboard ensure thats the only one that shows everywhere"). It replaces the 1.1 text box without keys (keyboard.py, installed first; its search
headings stay) by drawing Kodi's own keyboard dialog, DialogKeyboard.xml, in the board's look, so every text box in Kodi and in our pages (set_controls.type_text and
the add-on search use Kodi's input) shows this keyboard and Kodi's own never does.

Kodi's ids for this dialog: 311 the heading, 312 the text (a real edit box: a PC keyboard types straight in and Ctrl+V pastes), the keys 100-109, 120-129, 140-149,
160-169 (Kodi writes the letters of the chosen layout into them; Kodi's English layout gives 1-0, q-p, a-l ;, z-m , . /), 302 Shift (capitals, and ! @ # $ % ^ & * ( ) _ +
on the top row), 304 symbols (Kodi's accented letters and signs), 32 Space, 8 Delete, 300 Done ("Search" when the heading says Search), 301 Close, 310 Show (Kodi
shows it for hidden text). Paste presses Kodi's paste action on the text box.
Two faces, one dialog (Sir, 2026-12-23: "id like the on page keyboard to appear only when the system has registered they are using a remote or controller then otherwise it
will use normal system keyboard"). With a PC keyboard or mouse it opens as a plain text box: the same card without the keys, the cursor in the box, Enter is Done. When the
last thing used was a controller (last_input.py keeps LIVE) it opens with the keys. Up or Down in the plain box also brings them, because many remotes look like a PC
keyboard to Kodi, and so does Show keys. SHOWN_NOW holds the choice for as long as the dialog is open, so it never changes under someone's hands.
Kodi's keys 110-112, 130-132 and 150 (the rest of its wider rows: - = ` [ ] \\ ') are left out, as on the board.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import addonshome as home
import capsule

FILE = 'DialogKeyboard.xml'
W, H = home.W, home.H
BLUE, FOCUS_FILL, RING = home.BLUE, home.FOCUS_FILL, home.RING
HEADING, EDIT, DONE, CLOSE, SHIFT, SYMBOLS, SPACE, DELETE, SHOW = 311, 312, 300, 301, 302, 304, 32, 8, 310
PASTE = 9624
PLAIN_PASTE, PLAIN_KEYS, PLAIN_DONE, PLAIN_CLOSE = 9625, 9626, 9627, 9628     # the plain box's own buttons
ROWS = (100, 120, 140, 160)
# board 11 screen 3 (x3): the card 400 px wide with 16 px sides; keys 24 px tall in ten columns 4 px apart; the entry 30 px; the buttons .wbtn 30 px, 8 px apart
CW = 1200
INNER = CW - 2 * capsule.PAD                    # 1104
KEY_H, GAP = 72, 12
KEY_W = (INNER - 9 * GAP) // 10                 # 99
ENTRY_H = capsule.BT_H
CX = (W - CW) // 2
KX = CX + capsule.PAD
KEYS_X = KX + (INNER - (10 * KEY_W + 9 * GAP)) // 2
EY_OFF = 178                                    # .pop: 14 + the title 17 + 3 + the grey line 15 + 10
KY_OFF = EY_OFF + ENTRY_H + capsule.STACK
R1_OFF = KY_OFF + 4 * KEY_H + 3 * GAP + capsule.STACK
R2_OFF = R1_OFF + capsule.BT_H + capsule.STACK
CH = R2_OFF + capsule.BT_H + 42                 # .pop padding 14 at the foot
CY = (H - CH) // 2
POP_R, KEY_R, ENTRY_R = 48, 18, 24              # .pop 16, .keys i 6, .entry 8 (1 px #48484a edge)
EDGE = 'FF48484A'
EY, KY = CY + EY_OFF, CY + KY_OFF
# a search keyboard is known by its heading, in every language the app and Kodi write it
SEARCHING = ' | '.join('String.Contains(Control.GetLabel(%d),%s)' % (HEADING, word) for word in ('Search', 'Buscar', 'Chercher', 'Recherche', 'Suche', 'Cerca', 'Procurar', 'Pesquisa'))
SEARCHING = '[%s]' % SEARCHING
FIRST_LETTER = 120                      # q: the keyboard always opens here (beta 1: it opened on Paste one time and on q another)
LIVE = 'KodiWindows.Controller'         # last_input.py: a controller was the last thing used
SHOWN_NOW = 'KodiWindows.KeysShown'     # this dialog shows the keys
KEYS = '!String.IsEmpty(Window(home).Property(%s))' % SHOWN_NOW
PLAIN = 'String.IsEmpty(Window(home).Property(%s))' % SHOWN_NOW
BRING = ('SetProperty(%s,1,home)' % SHOWN_NOW, 'SetFocus(%d)' % FIRST_LETTER)
PLAIN_H = KY_OFF + capsule.BT_H + 42            # the card without the keys
PLAIN_DROP = (CH - PLAIN_H) // 2                # and how far down it sits, to be in the middle too
SHOWN = 'Control.IsVisible(%d)' % 310   # Kodi hides 310 unless the text is hidden; it stays enabled, so IsEnabled drew an empty oval (beta 1)


def _key_on():
    """A focused key: the boards' inset 2 px blue ring and its lighter fill, in one picture (a button has one focus texture)."""
    blue, fill = [tuple(int(c[i:i + 2], 16) for i in (2, 4, 6)) for c in (BLUE, FOCUS_FILL)]

    def pixel(x, y):
        inside = p.coverage(x, y, 48, 48, KEY_R, RING)
        return tuple(int(f * inside + b * (1 - inside)) for f, b in zip(fill, blue)) + (int(255 * p.coverage(x, y, 48, 48, KEY_R)),)
    return p.png(48, 48, pixel)


TEXTURES = {'kb_pop.png': lambda: p.rounded(112, 112, POP_R), 'kb_key.png': lambda: p.rounded(48, 48, KEY_R), 'kb_key_on.png': _key_on,
            'kb_entry.png': lambda: p.rounded(64, 64, ENTRY_R), 'kb_entry_edge.png': lambda: p.outline(64, 64, ENTRY_R, 3),
            'kb_entry_on.png': lambda: p.outline(64, 64, ENTRY_R, RING)}


def key_id(r, c):
    return ROWS[r] + c


def _key(r, c):
    ident = key_id(r, c)
    x, y = KEYS_X + c * (KEY_W + GAP), KY + r * (KEY_H + GAP)
    up = key_id(r - 1, c) if r else ident     # the text box takes no focus (beta 1: it glowed blue); Show is above the right-hand keys when shown
    down = key_id(r + 1, c) if r < 3 else (SHIFT if c < 3 else SYMBOLS if c < 7 else SPACE)   # the key above each button
    left = key_id(r, c - 1) if c else ident
    right = key_id(r, c + 1) if c < 9 else ident
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_v12_body</font><textcolor>%s</textcolor>'
            '<focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="%d">%skb_key_on.png</texturefocus><texturenofocus border="%d" colordiffuse="FF2C2C2E">%skb_key.png</texturenofocus>'
            '<visible%s>%s</visible>%s<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control>'
            % (ident, x, y, KEY_W, KEY_H, p.WHITE, p.WHITE, KEY_R, p.MEDIA, KEY_R, p.MEDIA,
               ' allowhiddenfocus="true"' if ident == FIRST_LETTER else '', KEYS,      # the focus goes there in the same moment as the keys appear
               '<onup condition="%s">%d</onup>' % (SHOWN, SHOW) if r == 0 and c >= 7 else '', up, down, left, right))


def _moves(tag, targets):
    return ''.join('<%s>%s</%s>' % (tag, t, tag) for t in (targets if isinstance(targets, tuple) else (targets,)))


def _pill(ident, x, y, w, text, fill, ink, up, down, left, right, kind='button', clicks=(), when=KEYS):
    seen = '<visible>%s</visible>' % when
    # Shift and the symbols key stay blue while they are on (board 11, screens CAPITALS and SYMBOLS): Kodi marks them on, so the "on" picture is the whole button.
    lit = ('<radioposx>0</radioposx><radioposy>0</radioposy><radiowidth>%d</radiowidth><radioheight>%d</radioheight>' % (w, capsule.BT_H) +
           ''.join('<textureradio%s border="%d" colordiffuse="%s">%s%s</textureradio%s>' % (s, capsule.BT_H // 2, BLUE, p.MEDIA, capsule.texture(capsule.BT_H), s) for s in ('onfocus', 'onnofocus')) +
           '<textureradioofffocus /><textureradiooffnofocus />')
    return (capsule.button(ident, x, y, w, capsule.BT_H, fill, seen) +      # a true capsule, black gap and blue ring on focus (board 11 .wbtn)
            '<control type="%s" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>%s</label><font>%s</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />%s'
            '%s%s%s<onleft>%d</onleft><onright>%d</onright>%s</control>'
            % (kind, ident, x, y, w, capsule.BT_H, '[B]%s[/B]' % text if text else '', capsule.FONT, ink, ink,
               lit if kind == 'radiobutton' else '',
               seen, _moves('onup', up), _moves('ondown', down), left, right, ''.join('<onclick>%s</onclick>' % c for c in clicks)) +
            (capsule.words(x, y, w, capsule.BT_H, text, ink, seen) if kind == 'radiobutton' else ''))      # over the lit blue, which Kodi draws on top of the button's own words


def window():
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', '9E000000')     # .wdim: 62 %
    card = (p.surface(CX, CY, CW, CH, 'kb_pop.png', 'FF1C1C1E', POP_R, '<visible>%s</visible>' % KEYS) +
            p.surface(CX, CY, CW, PLAIN_H, 'kb_pop.png', 'FF1C1C1E', POP_R, '<visible>%s</visible>' % PLAIN))
    heading = ('<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>51</height><font>wd_v12_title</font><textcolor>%s</textcolor>'
               '<align>center</align><aligny>center</aligny><label></label></control>' % (HEADING, CX, CY + 42, CW, p.WHITE))
    sub = p.label(CX + 40, CY + 102, CW - 80, 46, 'Type it, or paste what you copied.', 'wd_v12_tip', p.GREY, 'center', '<visible>!%s + %s</visible>' % (SEARCHING, KEYS))
    sub += p.label(CX + 40, CY + 102, CW - 80, 46, 'Type it and press Enter. Up or Down shows the keys.', 'wd_v12_tip', p.GREY, 'center', '<visible>%s</visible>' % PLAIN)
    show_w = 150
    field_w = INNER - show_w - 20
    # With the keys on, the text box shows what is typed and never keeps the focus: Kodi's keyboard hands a PC keyboard's typing and Paste to it whatever has the focus, and
    # if Kodi puts the focus there it goes straight on to q. No ring then (beta 1: the box glowed bright blue).
    # Plain, the box has the focus: the cursor shows, Left and Right move it, Enter is Done, and the one blue ring is round the box.
    edit = (p.surface(KX, EY, INNER, ENTRY_H, 'kb_entry.png', 'FF2C2C2E', ENTRY_R) + p.surface(KX, EY, INNER, ENTRY_H, 'kb_entry_edge.png', EDGE, ENTRY_R) +
            '<control type="edit" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_v12_body</font><textcolor>%s</textcolor>'
            '<focusedcolor>%s</focusedcolor><textoffsetx>30</textoffsetx><align>left</align><aligny>center</aligny><texturefocus /><texturenofocus />'
            '<onfocus condition="%s">SetFocus(%d)</onfocus>%s%s<onleft>%d</onleft><onright>%d</onright></control>'
            % (EDIT, KX, EY, field_w, ENTRY_H, p.WHITE, p.WHITE, KEYS, FIRST_LETTER, _moves('ondown', BRING), _moves('onup', BRING), EDIT, EDIT) +
            # Show, for hidden text only: its capsule is drawn while Kodi shows 310, and the button itself stays outside any group so Kodi can show it
            capsule.button(SHOW, KX + INNER - show_w, EY, show_w, capsule.BT_H, capsule.GREY, '<visible>%s</visible>' % SHOWN) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>[B]Show[/B]</label><font>%s</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown><onleft>%d</onleft><onright>%d</onright></control>'
            % (SHOW, KX + INNER - show_w, EY, show_w, capsule.BT_H, capsule.FONT, p.WHITE, p.WHITE, SHOW, KEYS, key_id(0, 9), PLAIN, PLAIN_CLOSE, SHOW, SHOW) +
            p.surface(KX, EY, INNER, ENTRY_H, 'kb_entry_on.png', BLUE, ENTRY_R, '<visible>%s + Control.HasFocus(%d)</visible>' % (PLAIN, EDIT)))
    keys = ''.join(_key(r, c) for r in range(4) for c in range(10))
    r1, r2 = CY + R1_OFF, CY + R2_OFF
    (a, b, c), w3 = capsule.split(INNER, 3)          # board: Shift, @ _ #, Space in one row of equal buttons
    (d, e, f, g), w4 = capsule.split(INNER, 4)       # then Paste, Delete, Done, Close
    tools = (_pill(SHIFT, KX + a, r1, w3, '⇧ Shift', capsule.GREY, p.WHITE, key_id(3, 1), PASTE, SHIFT, SYMBOLS, 'radiobutton') +
             _pill(SYMBOLS, KX + b, r1, w3, '@ _ #', capsule.GREY, p.WHITE, key_id(3, 5), DELETE, SHIFT, SPACE, 'radiobutton') +
             _pill(SPACE, KX + c, r1, w3, 'Space', capsule.GREY, p.WHITE, key_id(3, 8), DONE, SYMBOLS, SPACE) +
             _pill(PASTE, KX + d, r2, w4, 'Paste', capsule.GREY, p.WHITE, SHIFT, PASTE, PASTE, DELETE, clicks=('Action(Paste)',)) +
             _pill(DELETE, KX + e, r2, w4, 'Delete', capsule.GREY, p.WHITE, SYMBOLS, DELETE, PASTE, DONE) +
             _pill(DONE, KX + f, r2, w4, '', p.WHITE, 'FF000000', SPACE, DONE, DELETE, CLOSE) +
             capsule.words(KX + f, r2, w4, capsule.BT_H, 'Search', 'FF000000', '<visible>%s + %s</visible>' % (SEARCHING, KEYS)) +
             capsule.words(KX + f, r2, w4, capsule.BT_H, 'Done', 'FF000000', '<visible>!%s + %s</visible>' % (SEARCHING, KEYS)) +
             _pill(CLOSE, KX + g, r2, w4, 'Close', capsule.GREY, p.WHITE, SPACE, CLOSE, DONE, CLOSE))
    y = CY + KY_OFF
    plain = (_pill(PLAIN_PASTE, KX + d, y, w4, 'Paste', capsule.GREY, p.WHITE, EDIT, BRING, PLAIN_PASTE, PLAIN_KEYS, clicks=('Action(Paste)',), when=PLAIN) +
             _pill(PLAIN_KEYS, KX + e, y, w4, 'Show keys', capsule.GREY, p.WHITE, EDIT, BRING, PLAIN_PASTE, PLAIN_DONE, clicks=BRING, when=PLAIN) +
             _pill(PLAIN_DONE, KX + f, y, w4, '', p.WHITE, 'FF000000', EDIT, BRING, PLAIN_KEYS, PLAIN_CLOSE, clicks=('Action(Enter)',), when=PLAIN) +
             capsule.words(KX + f, y, w4, capsule.BT_H, 'Search', 'FF000000', '<visible>%s + %s</visible>' % (SEARCHING, PLAIN)) +
             capsule.words(KX + f, y, w4, capsule.BT_H, 'Done', 'FF000000', '<visible>!%s + %s</visible>' % (SEARCHING, PLAIN)) +
             _pill(PLAIN_CLOSE, KX + g, y, w4, 'Close', capsule.GREY, p.WHITE, EDIT, BRING, PLAIN_DONE, PLAIN_CLOSE, clicks=('Action(Back)',), when=PLAIN))
    live = '!String.IsEmpty(Window(home).Property(%s))' % LIVE
    opens = ''.join('<onload condition="%s">%s</onload>' % (live, action) for action in BRING) + '<onunload>ClearProperty(%s,home)</onunload>' % SHOWN_NOW
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: the one keyboard, desktop (Version 1.2 Set 2 board 11) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>%s'
            '<animation effect="fade" start="0" end="100" time="140">WindowOpen</animation><animation effect="fade" start="100" end="0" time="100">WindowClose</animation>'
            '<controls>%s<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>'
            '<animation effect="slide" end="0,%d" time="0" condition="%s">Conditional</animation>%s%s%s%s%s%s%s</control></controls></window>\n'
            % (EDIT, opens, dim, W, H, PLAIN_DROP, PLAIN, card, heading, sub, edit, keys, tools, plain))   # the card in the middle of a taller screen (16:10, 3:2)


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
