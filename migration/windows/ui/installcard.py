"""Windows-only install help card (IOSInstallCard.xml), board addon-windows-07-install-help. install_card.py (Windows bootstrap) opens it and fills the window
properties: ic.title, ic.body, ic.step, ic.pct, ic.foot, ic.n (rows 0-4), ic.r<i>.name/line/tag/mark and ic.b1/ic.b2. Two buttons are 9201 (left) and 9202;
a single one is 9203. The card stays centred: everything slides up by half a row for each row shown, and the buttons down by the rows."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import addonshome as home
import home as desk
import capsule
import title

NAME = 'IOSInstallCard.xml'
W, H = home.W, home.H
LEFT_BUTTON, RIGHT_BUTTON, ONE_BUTTON = 9201, 9202, 9203
CARD_W, PAD, RH, ROWS = 960, 48, 100, 4
X = (W - CARD_W) // 2
IN = CARD_W - 2 * PAD
FIXED = 500                              # title, text, step bar, foot and buttons
TOP = (H - FIXED) // 2
PROP = lambda key: 'Window().Property(ic.%s)' % key
SET = lambda key: '!String.IsEmpty(%s)' % PROP(key)
EMPTY = lambda key: 'String.IsEmpty(%s)' % PROP(key)
TEXT = lambda key: '$INFO[%s]' % PROP(key)


def _text(y, h, key, font, color, extra=''):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>center</align>'
            '<label>%s</label>%s</control>' % (X + PAD, y, IN, h, font, color, TEXT(key), extra))


def _slide(condition, by):
    return '<animation effect="slide" end="0,%d" time="0" condition="%s">Conditional</animation>' % (by, condition)


def _rows(y):
    out = ''
    for i in range(ROWS):
        key = lambda name: 'r%d.%s' % (i, name)
        top = y + i * RH
        mark = lambda words: 'String.IsEqual(%s,%s)' % (PROP(key('mark')), words)
        out += ('<control type="group"><visible>%s</visible>' % SET(key('name')) +
                p.surface(X + PAD, top, IN, RH - 8, 'round_s.png', 'FF2C2C2E', 18) +
                p.label(X + PAD + 24, top + 4, IN - 270, 46, '[B]%s[/B]' % TEXT(key('name')), 'wd_v12_row', p.WHITE, 'left', '<visible>%s</visible><scroll>false</scroll>' % SET(key('line'))) +
                p.label(X + PAD + 24, top, IN - 270, RH - 8, '[B]%s[/B]' % TEXT(key('name')), 'wd_v12_row', p.WHITE, 'left', '<visible>%s</visible><aligny>center</aligny><scroll>false</scroll>' % EMPTY(key('line'))) +
                p.label(X + PAD + 24, top + 48, IN - 48, 36, TEXT(key('line')), 'wd_v12_small', p.GREY, 'left', '<scroll>false</scroll>') +
                p.label(X + PAD + IN - 244, top + 4, 220, 46, TEXT(key('tag')), 'wd_v12_small', 'FF64B5FF', 'right', '<aligny>center</aligny><scroll>false</scroll>') +
                p.icon(X + PAD + IN - 60, top + 28, 36, 'circle-check.png', 'FF30D158').replace('</control>', '<visible>%s</visible></control>' % mark('done'), 1) +
                p.label(X + PAD + IN - 244, top, 220, RH - 8, 'Now', 'wd_v12_small', 'FF64B5FF', 'right', '<aligny>center</aligny><visible>%s</visible>' % mark('now')) +
                '</control>')
    return out


def page():
    two, one = SET('b2'), EMPTY('b2')
    background = ''.join(p.surface(X, TOP - n * RH // 2, CARD_W, FIXED + n * RH, 'round_l48.png', 'FF1C1C1E', 48, '<visible>String.IsEqual(%s,%d)</visible>' % (PROP('n'), n))
                         for n in range(ROWS + 1))
    head = (_text(TOP + 40, 100, 'title', 'wd_v12_title', p.WHITE) +
            _text(TOP + 144, 126, 'body', 'wd_v12_text', p.GREY, '<visible>%s</visible>' % EMPTY('step')) +
            p.label(X + PAD, TOP + 144, IN, 34, '[B]%s[/B]' % TEXT('step'), 'wd_caption', p.GREY, 'center', '<visible>%s</visible>' % SET('step')) +
            '<control type="group"><visible>%s</visible>' % SET('step') + capsule.pill(X + PAD, TOP + 196, IN, 12, 'FF3A3A3C') +
            ''.join(capsule.pill(X + PAD, TOP + 196, IN * k // 10, 12, home.BLUE, '<visible>String.IsEqual(%s,%d)</visible>' % (PROP('pct'), k * 10)) for k in range(1, 11)) +
            '</control>')
    foot_y, button_y = TOP + 286, TOP + 384
    button = lambda ident, x, w, key, primary, moves, shown: (
        desk.button(ident, x, button_y, w, TEXT(key), 'SetProperty(ic.pressed,%d)' % ident, primary, '%s<visible>%s</visible>' % (moves, shown)) +
        # the boards' focus: the same blue ring as the title page's buttons
        p.image(x, button_y, w, 72, p.MEDIA + title.RING, p.WHITE, '<visible>Control.HasFocus(%d)</visible>' % ident, border=36))
    half = (IN - 24) // 2
    below = (_text(foot_y, 80, 'foot', 'wd_v12_small', p.GREY) +
             button(LEFT_BUTTON, X + PAD, half, 'b1', True, '<onleft>%d</onleft><onright>%d</onright>' % (RIGHT_BUTTON, RIGHT_BUTTON), two) +
             button(RIGHT_BUTTON, X + PAD + half + 24, half, 'b2', False, '<onleft>%d</onleft><onright>%d</onright>' % (LEFT_BUTTON, LEFT_BUTTON), two) +
             button(ONE_BUTTON, X + PAD, IN, 'b1', True, '', one))
    slides = lambda extra: ''.join(_slide('String.IsEqual(%s,%d)' % (PROP('n'), n), extra(n)) for n in range(1, ROWS + 1))
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', 'B3000000') + background +
            '<control type="group">%s%s%s</control>' % (slides(lambda n: -(n * RH // 2)), head, _rows(TOP + 280)) +
            '<control type="group">%s%s</control>' % (slides(lambda n: n * RH // 2), below))
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (LEFT_BUTTON, body))


TEXTURES = {'round_l48.png': lambda: p.rounded(100, 100, 48)}


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    if not (media / title.RING).is_file():
        media.mkdir(parents=True, exist_ok=True)
        (media / title.RING).write_bytes(title.ring_picture())
    for name, draw in TEXTURES.items():
        if not (media / name).is_file():
            media.mkdir(parents=True, exist_ok=True)
            (media / name).write_bytes(draw())
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
