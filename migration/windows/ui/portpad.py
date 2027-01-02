"""Windows-only: the number pad for a VPN's port (IOSWinPort.xml), board v1.2/settings-20: the approved number pad's sizes, keys and pictures (stdnumeric.py), with its own line, a
red one for a wrong number, Clear, a Done that waits for a number, and Automatic when the number is the person's own. port_pad.py fills it with Window.Property(n.*)."""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import capsule
import port_pad as pad
import portrait as p
import stdnumeric as num

FILE = pad.NAME
TITLE, SUB, WRONG = 'Port', 'From your VPN app, 1024 to 65535', 'Use a number from 1024 to 65535'
RED, RED_EDGE, OFF_INK, SOFT = 'FFFF6961', 'FFFF453A', 'FF636366', 'FFA1A1A6'
TEXTURES = dict(num.TEXTURES, **{'num_bad.png': lambda: p.outline(64, 64, num.FIELD_R, 4)})
HAS = lambda key: '!String.IsEmpty(Window.Property(%s))' % key
NOT = lambda key: 'String.IsEmpty(Window.Property(%s))' % key


def _keys():
    col = lambda c: num.KX + c * (num.KEY_W + num.GAP)
    row = lambda r: num.KEYS_Y + r * (num.KEY_H + num.GAP)
    out = ''
    under = (((HAS('n.own'), pad.AUTOMATIC), pad.DONE), pad.DONE, pad.CLOSE)
    for digit in range(1, 10):
        r, c = divmod(digit - 1, 3)
        ident = pad.DIGIT + digit
        below = ident + 3 if r < 2 else (pad.CLEAR, pad.DIGIT, pad.DELETE)[c]
        out += num._key(ident, col(c), row(r), num.KEY_W, '$NUMBER[%d]' % digit, num._moves(ident - 3 if r else ident, below, ident - 1 if c else ident, ident + 1 if c < 2 else ident))
    out += num._key(pad.CLEAR, col(0), row(3), num.KEY_W, 'Clear', num._moves(pad.DIGIT + 7, under[0], pad.CLEAR, pad.DIGIT), num.WORD_FONT, num.WORD)
    out += num._key(pad.DIGIT, col(1), row(3), num.KEY_W, '$NUMBER[0]', num._moves(pad.DIGIT + 8, under[1], pad.CLEAR, pad.DELETE))
    out += num._key(pad.DELETE, col(2), row(3), num.KEY_W, 'Delete', num._moves(pad.DIGIT + 9, under[2], pad.DIGIT, pad.DELETE), num.WORD_FONT, num.WORD)
    return out


def _wide(ident, x, w, label, fill, ink, moves):
    return capsule.button(ident, x, num.ACT_Y, w, num.KEY_H, fill) + num._button(ident, x, num.ACT_Y, w, num.KEY_H, '[B]%s[/B]' % label, num.WORD_FONT, ink, moves)


def _row(condition, places, own):
    """Done and Close, with Automatic before them when the number is the person's own."""
    done = [num._only('%s + %s' % (condition, HAS('n.typed') if typed else NOT('n.typed')),
                      _wide(pad.DONE, places[-2][0], places[-2][1], 'Done', p.WHITE if typed else num.KEY_FILL, 'FF000000' if typed else OFF_INK,
                            num._moves(pad.DIGIT, pad.DONE, pad.AUTOMATIC if own else pad.DONE, pad.CLOSE))) for typed in (True, False)]
    out = _wide(pad.CLOSE, places[-1][0], places[-1][1], 'Close', num.KEY_FILL, p.WHITE, num._moves(pad.DELETE, pad.CLOSE, pad.DONE, pad.CLOSE))
    if own:
        out += _wide(pad.AUTOMATIC, places[0][0], places[0][1], 'Automatic', num.KEY_FILL, p.WHITE, num._moves(pad.CLEAR, pad.AUTOMATIC, pad.AUTOMATIC, pad.DONE))
    return ''.join(done) + num._only(condition, out)


def window():
    dim = p.image(0, 0, num.W, num.H, p.MEDIA + 'white.png', 'BF000000')      # .dim: a quarter of the page shows
    card = p.surface(num.CX, num.CY, num.CW, num.CH, 'num_card.png', 'FF1C1C1E', num.CARD_R) + p.surface(num.CX, num.CY, num.CW, num.CH, 'num_edge.png', num.KEY_FILL, num.CARD_R)
    words = p.label(num.KX, num.TITLE_Y, num.INNER, 58, TITLE, num.TITLE_FONT, p.WHITE, 'center')
    words += p.label(num.KX, num.SUB_Y, num.INNER, 38, SUB, num.SUB_FONT, SOFT, 'center', '<visible>%s</visible>' % NOT('n.bad'))
    words += p.label(num.KX, num.SUB_Y, num.INNER, 38, '[B]%s[/B]' % WRONG, 'wd_button', RED, 'center', '<visible>%s</visible>' % HAS('n.bad'))
    field = p.surface(num.KX, num.FIELD_Y, num.INNER, num.FIELD_H, 'num_field.png', num.KEY_FILL, num.FIELD_R)
    field += p.surface(num.KX, num.FIELD_Y, num.INNER, num.FIELD_H, 'num_bad.png', RED_EDGE, num.FIELD_R, '<visible>%s</visible>' % HAS('n.bad'))
    field += p.label(num.KX + 20, num.FIELD_Y, num.INNER - 40, num.FIELD_H, '$INFO[Window.Property(n.text)]', num.TYPED_FONT, p.WHITE, 'center')
    two = ((num.KX, num.ACT_W), (num.KX + num.ACT_W + num.GAP, num.ACT_W))
    three = tuple((num.KX + c * (num.KEY_W + num.GAP), num.KEY_W) for c in range(3))
    buttons = _row(NOT('n.own'), two, False) + _row(HAS('n.own'), three, True)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, the port of a VPN, desktop (Version 1.2 board settings-20) -->\n'
            '<window type="dialog"><defaultcontrol always="false">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="140">WindowOpen</animation>'
            '<controls>%s<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s%s%s%s</control></controls></window>\n'
            % (p.MARKER, pad.DIGIT + 1, dim, num.W, num.H, card, words, field, _keys(), buttons))


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, draw in TEXTURES.items():
        if not (media / name).is_file():
            (media / name).write_bytes(draw())
    (Path(skin) / '1080i' / FILE).write_text(window(), encoding='utf-8', newline='\n')
    return [FILE]
