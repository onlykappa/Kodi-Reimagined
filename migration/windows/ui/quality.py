"""Windows-only landscape quality picker (after Stream or Download of a movie or an episode).

The shared card (pages.stream_quality_sheet, boards G, J, K, DEC-102) is a phone card at the foot of a poster page.
Here it is the same card as the wide Stream / Download page (watch.py): poster at the left, the four quality boxes
in two rows at the right, Cancel, and the footer note. Keeps the shared contract: boxes 9801-9804 (4K, 1080p, 720p, SD),
Cancel 9811 (9813 while one is opening), outside tap 9812, and every window property stream_quality.props fills
(title, sub, poster, glow, head, hint, note, busy, busy_word, q.N.label/off/tag/kind/size/on; no seeders, board p2p-ask-01).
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
import watch

W, H = watch.W, watch.H
CARD_W, CARD_H, CARD_X, CARD_Y, PAD, POSTER = watch.CARD_W, watch.CARD_H, watch.CARD_X, watch.CARD_Y, watch.PAD, watch.POSTER
GREEN, DIM_OFF, DIM_BUSY, BLUE = 'FF30D158', 'A62C2C2E', 'B32C2C2E', 'FF0A84FF'
GAP, BOX_H = 20, 124
LOADER_DELAY = 1500
# Board v1.2/settings-19: the card's message and service list. Numbers are the board's at twice its size.
LOGO = 60      # a debrid service's own logo beside the heading (board windows-17: 30 of the board's points)
RIGHT, INNER = CARD_X + 2 * PAD + POSTER[0], CARD_W - POSTER[0] - 3 * PAD
MESSAGE_FONTS = (('wd_card_head', 'Inter-Bold.ttf', '30'), ('wd_card_body', 'Inter-Regular.ttf', '25'), ('wd_card_btn', 'Inter-Bold.ttf', '28'),
                 ('wd_card_ready', 'Inter-Bold.ttf', '25'))
BOX_SIZES = {'s': 168, 'm': 211, 'l': 236}
# Board v1.2/p2p-ask-01, msg.size 'p': its box and the tops of its buttons, by how many there are.
ASK_TOP, ASK_H, ASK_BUTTONS = 154, 158, {4: (330, 416, 502, 588), 3: (344, 434, 524)}
SWAP = [[(8, 19), (8, 5)], [(4, 9), (8, 5), (12, 9)], [(16, 5), (16, 19)], [(12, 15), (16, 19), (20, 15)]]      # the board's green arrows


def _pill(width, height, radius, inset, color, ring=None):
    """A rounded rectangle inset in a transparent picture, with the board's focus ring around it when `ring` is given."""
    def pixel(x, y):
        face = p.coverage(x - inset, y - inset, width - 2 * inset, height - 2 * inset, radius) if inset <= x < width - inset and inset <= y < height - inset else 0.0
        if ring is None:
            return color + (int(round(255 * face)),)
        outer = p.coverage(x, y, width, height, radius + inset)
        mix = face / outer if outer else 0
        return tuple(int(round(r + (c - r) * mix)) for c, r in zip(color, ring)) + (int(round(255 * outer)),)
    return lambda: p._draw_png(width, height, pixel)


BLUE_RGB = (0x0A, 0x84, 0xFF)
def _swap():
    import addonbrowse as ab
    return ab.line_icon(SWAP, 84, 2.8)


PICTURES = {'qc_ready.png': _swap, 'qc_msg.png': _pill(96, 96, 32, 0, (0x1C, 0x1C, 0x1E)),
            'qc_mbtn_on.png': _pill(632, 88, 38, 6, (0xFF, 0xFF, 0xFF), BLUE_RGB), 'qc_mbtn_off.png': _pill(632, 88, 38, 6, (0x48, 0x48, 0x4A)),
            'qc_pl_on.png': _pill(632, 92, 24, 6, (0x23, 0x23, 0x27), BLUE_RGB), 'qc_pl_off.png': _pill(632, 92, 24, 6, (0x1C, 0x1C, 0x1E))}


def prop(key):
    return '$INFO[Window().Property(%s)]' % key


def has(key):
    return '!String.IsEmpty(Window().Property(%s))' % key


def empty(key):
    return 'String.IsEmpty(Window().Property(%s))' % key


def is_(key, value):
    return 'String.IsEqual(Window().Property(%s),%s)' % (key, value)


def vis(cond):
    return '<visible>%s</visible>' % cond


def box(n, x, y, w, busy):
    q = 'q.%d.' % n
    best, on, off = is_(q + 'kind', 'best'), has(q + 'on'), has(q + 'off')
    out = p.image(x, y, w, BOX_H, p.MEDIA + 'qc_box.png', p.SURFACE, border=62)
    out += p.image(x, y, w, BOX_H, p.MEDIA + 'qc_box.png', '2930D158', vis(best), border=62)
    out += p.image(x, y, w, BOX_H, p.MEDIA + 'qc_box_line.png', GREEN, vis(best), border=62)
    label = lambda top, text, font, color, cond: p.label(x, y + top, w, 44, text, font, color, 'center', '<scroll>false</scroll>' + (vis(cond) if cond else ''))
    if busy:
        out += label(12, '[B]%s[/B]' % prop(q + 'label'), 'wd_heading', p.WHITE, empty(q + 'on'))
        # The spinner and the name are one centred row, so the pair sits in the middle of the box whatever the name's width
        # (4K, 1080p, 720p, SD). The spinner takes its place at once and fades in after LOADER_DELAY, so the name never slides.
        out += ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>44</height><orientation>horizontal</orientation>'
                '<align>center</align><itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords>%s' % (x, y + 12, w, vis(on)) +
                '<control type="group"><width>40</width><height>44</height>'
                '<animation type="Visible" effect="fade" start="0" end="100" delay="%d" time="250">Visible</animation>' % LOADER_DELAY +
                '<control type="image"><left>0</left><top>2</top><width>40</width><height>40</height><texture colordiffuse="40FFFFFF">%sqc_track.png</texture></control>' % p.MEDIA +
                '<control type="image"><left>0</left><top>2</top><width>40</width><height>40</height><texture colordiffuse="%s">%sqc_arc.png</texture>'
                '<animation effect="rotate" end="-360" center="auto" time="900" tween="linear" loop="true" reversible="false" condition="true">Conditional</animation></control></control>' % (BLUE, p.MEDIA) +
                '<control type="label"><width>auto</width><height>44</height><font>wd_heading</font><textcolor>FFFFFFFF</textcolor><aligny>center</aligny><scroll>false</scroll>'
                '<label>[B]%s[/B]</label></control></control>' % prop(q + 'label'))
        out += label(66, prop(q + 'size'), 'wd_caption', p.GREY, empty(q + 'on'))
        out += label(66, prop('busy_word'), 'wd_caption', p.WHITE, on)
        out += p.image(x, y, w, BOX_H, p.MEDIA + 'qc_box.png', DIM_BUSY, vis(empty(q + 'on')), border=62)
    else:
        out += label(16, '[B]%s[/B]' % prop(q + 'label'), 'wd_heading', p.WHITE, '')
        out += label(68, prop(q + 'size'), 'wd_caption', p.GREY, '')
        out += p.image(x, y, w, BOX_H, p.MEDIA + 'qc_box.png', DIM_OFF, vis(off), border=62)
        nav = {1: '<onright>9802</onright><ondown>9803</ondown><onup>9811</onup>', 2: '<onleft>9801</onleft><ondown>9804</ondown><onup>9811</onup>',
               3: '<onright>9804</onright><onup>9801</onup><ondown>9811</ondown>', 4: '<onleft>9803</onleft><onup>9802</onup><ondown>9811</ondown>'}[n]
        out += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
                '<texturefocus border="62" colordiffuse="3AFFFFFF">%sqc_box.png</texturefocus><texturenofocus />%s</control>' % (9800 + n, x, y, w, BOX_H, p.MEDIA, nav))
    pill = has(q + 'tag') + ' + ' + best
    out += (p.image(x + (w - 170) // 2, y - 20, 170, 40, p.MEDIA + 'qc_tag.png', GREEN, vis(pill), border=20) +
            p.label(x + (w - 170) // 2, y - 20, 170, 40, '[B]%s[/B]' % prop(q + 'tag'), 'wd_caption', 'FF000000', 'center', '<scroll>false</scroll>' + vis(pill)))
    return out


def _button(ident, y, label, shown, nav, move=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>88</height><font>wd_card_btn</font><align>center</align><aligny>center</aligny>'
            '<textcolor>FFFFFFFF</textcolor><focusedcolor>FF000000</focusedcolor><label>%s</label><texturefocus>%sqc_mbtn_on.png</texturefocus><texturenofocus>%sqc_mbtn_off.png</texturenofocus>%s%s%s</control>'
            % (ident, RIGHT - 6, y - 6, INNER + 12, label, p.MEDIA, p.MEDIA, nav, move, vis(shown)))


def _nav(**ways):
    """All four directions of a card button, so the keyboard pass (dpad.py) adds none of its own: a list of (condition, id) per direction, none = stay ('noop')."""
    out = ''
    for way in ('up', 'down', 'left', 'right'):
        for condition, target in ways.get(way) or [('', 'noop')]:
            out += '<on%s%s>%s</on%s>' % (way, ' condition="%s"' % condition if condition else '', target, way)
    return out


def _wrapped(x, y, w, h, text, font, color):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><label>%s</label></control>'
            % (x, y, w, h, font, color, text))


def message_state():
    """The card's message (heading, line, up to four buttons), at the board's places in the card."""
    top = CARD_Y + 158
    out = ''
    for size, height in BOX_SIZES.items():
        out += p.image(RIGHT, top, INNER, height, p.MEDIA + 'qc_msg.png', 'FFFFFFFF', vis(is_('msg.size', size)), border=32)
    asked = is_('msg.size', 'p')
    out += p.image(RIGHT, CARD_Y + ASK_TOP, INNER, ASK_H, p.MEDIA + 'qc_msg.png', 'FFFFFFFF', vis(asked), border=32)
    out += '<control type="group">%s%s%s%s</control>' % (
        vis(asked), _wrapped(RIGHT + 28, CARD_Y + ASK_TOP + 14, INNER - 56, 44, '[B]%s[/B]' % prop('msg.h'), 'wd_card_head', p.WHITE),
        _wrapped(RIGHT + 28, CARD_Y + ASK_TOP + 58, INNER - 56, 84, prop('msg.b'), 'wd_card_body', 'FFA1A1A6'),
        '<control type="group">%s%s%s</control>' % (vis(has('msg.ready')), p.image(RIGHT + 28, CARD_Y + ASK_TOP + 99, 28, 28, p.MEDIA + 'qc_ready.png', GREEN),
                                                      p.label(RIGHT + 66, CARD_Y + ASK_TOP + 96, INNER - 94, 34, prop('msg.ready'), 'wd_card_ready', GREEN, 'left', '<scroll>false</scroll>')))
    one, two = is_('msg.size', 's'), '!' + is_('msg.size', 's') + ' + !' + asked
    for shown, head_h, body_y, body_h in ((one, 44, 74, 90), (two, 88, 118, 112)):
        for logo, in_x, head_y, line_y in ((empty('msg.logo'), 0, 22, body_y), (has('msg.logo'), LOGO + 20, 31 if shown is one else 22, 88 if shown is one else body_y)):      # board windows-17: a service's own logo beside the heading
            picture = p.image(RIGHT + 28, top + (20 if shown is one else 32), LOGO, LOGO, prop('msg.logo'), 'FFFFFFFF', aspect='>keep') if in_x else ''
            out += '<control type="group">%s%s%s%s</control>' % (
                vis(shown + ' + ' + logo), picture, _wrapped(RIGHT + 28 + in_x, top + head_y, INNER - 56 - in_x, head_h, '[B]%s[/B]' % prop('msg.h'), 'wd_card_head', p.WHITE),
                _wrapped(RIGHT + 28, top + line_y, INNER - 56, body_h, prop('msg.b'), 'wd_card_body', 'FFA1A1A6'))
    pair = is_('msg.n', '2')
    slide = lambda by, shown: '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (by, shown)
    down = lambda by: slide(by, pair)
    places = lambda n, y: ''.join(slide(tops[n] - y, asked + ' + ' + is_('msg.n', str(count))) for count, tops in ASK_BUTTONS.items())
    out += _button(9821, CARD_Y + 402, prop('msg.b1'), has('msg.b1'), _nav(down=[('', 9822)]), down(16) + places(0, 402))
    out += _button(9822, CARD_Y + 494, prop('msg.b2'), has('msg.b2'), _nav(up=[('', 9821)], down=[(has('msg.b3'), 9823), (empty('msg.b3'), 'noop')]), down(20) + places(1, 494))
    out += _button(9823, CARD_Y + 586, prop('msg.b3'), has('msg.b3'), _nav(up=[('', 9822)], down=[(has('msg.b4'), 9824), (empty('msg.b4'), 'noop')]), places(2, 586))
    out += _button(9824, CARD_Y + ASK_BUTTONS[4][3], prop('msg.b4'), has('msg.b4'), _nav(up=[('', 9823)]))
    return '<control type="group">%s%s</control>' % (vis(is_('msg', 'text')), out)


def list_state():
    """The card's list of debrid services (board settings-19, screen 3E)."""
    out = p.label(RIGHT, CARD_Y + 155, INNER, 44, '[B]%s[/B]' % prop('msg.h'), 'wd_card_head', p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(RIGHT, CARD_Y + 199, INNER, 36, prop('msg.b'), 'wd_card_body', p.GREY, 'left', '<scroll>false</scroll>')
    for n, ident in enumerate((9831, 9832, 9833), 1):
        y, key = CARD_Y + 250 + (n - 1) * 92, 'msg.r%d' % n
        up = [('', ident - 1)] if n > 1 else []
        after = 'msg.r%d' % (n + 1)
        down = [('', 9835)] if n == 3 else [(has(after), ident + 1), (empty(after), 9835)]
        out += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>92</height><label></label><texturefocus>%sqc_pl_on.png</texturefocus>'
                '<texturenofocus>%sqc_pl_off.png</texturenofocus>%s%s</control>' % (ident, RIGHT - 6, y - 6, INNER + 12, p.MEDIA, p.MEDIA, _nav(up=up, down=down), vis(has(key))))
        out += p.image(RIGHT + 18, y + 16, 48, 48, prop(key + '.logo'), 'FFFFFFFF', vis(has(key)), '>keep')
        out += p.label(RIGHT + 80, y, 340, 80, '[B]%s[/B]' % prop(key), 'wd_card_btn', p.WHITE, 'left', '<scroll>false</scroll>' + vis(has(key)))
        out += p.label(RIGHT + INNER - 244, y, 220, 80, prop(key + '.sub'), 'wd_caption', p.GREY, 'right', '<scroll>false</scroll>' + vis(has(key)))
    last = [(has('msg.r3'), 9833), (empty('msg.r3') + ' + ' + has('msg.r2'), 9832), (empty('msg.r2'), 9831)]      # Up from Cancel: the last row shown
    out += _button(9835, CARD_Y + 542, prop('msg.b1'), has('msg.b1'), _nav(up=last))
    return '<control type="group">%s%s</control>' % (vis(is_('msg', 'list')), out)


def card_state(busy):
    right = CARD_X + 2 * PAD + POSTER[0]
    inner_w = CARD_W - POSTER[0] - 3 * PAD
    bw = (inner_w - GAP) // 2
    grid_y = CARD_Y + PAD + 190
    boxes = ''.join(box(n, right + (n - 1) % 2 * (bw + GAP), grid_y + (n - 1) // 2 * (BOX_H + GAP), bw, busy) for n in (1, 2, 3, 4))
    cancel_y = grid_y + 2 * BOX_H + GAP + 22
    cancel_id = 9813 if busy else 9811
    cancel = p.pill_button(cancel_id, right, cancel_y, inner_w, 72, 'Cancel', [], 'glass', '', '<onup>9803</onup><ondown>9814</ondown>').replace('p_btn', 'wd_button')
    if busy:
        cancel = cancel.replace('FFFFFFFF', 'FFFF453A')
    note = '' if busy else p.label(right, CARD_Y + CARD_H - 78, inner_w, 30, prop('note'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    change = '' if busy else ('<control type="button" id="9814"><left>%d</left><top>%d</top><width>%d</width><height>36</height><texturefocus border="18" colordiffuse="1AFFFFFF">%sqc_btn.png</texturefocus><texturenofocus /><onup>9811</onup><visible>%s</visible></control>'
                             % (right, CARD_Y + CARD_H - 81, inner_w, p.MEDIA, has('save')))
    shown = (has('busy') if busy else empty('busy')) + ' + ' + empty('msg')
    return '<control type="group">%s%s%s%s%s</control>' % (vis(shown), boxes, cancel, note, change)


# Owner 2026-12-21 (3:2, 1280 canvas): the card sat near the top. screenshape.centre_dialog wraps a flat card, but this one holds groups placed by their children (no top of
# their own), so it was skipped. The card goes in a group centred on the canvas, as watch.hold_xml does; the backdrop, glow and outside tap stay full-canvas. No change on 16:9.
CENTRED = '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>' % (W, H)


def centred(body):
    return CENTRED + body + '</control>'


def quality_xml():
    right = CARD_X + 2 * PAD + POSTER[0]
    inner_w = CARD_W - POSTER[0] - 3 * PAD
    glow = p.image(-300, -500, 2400, 2000, prop('glow'), 'FFFFFFFF', vis(has('glow')), '>stretch')
    poster = (p.image(CARD_X + PAD, CARD_Y + PAD, POSTER[0], POSTER[1], p.MEDIA + 'white.png', p.SURFACE2, diffuse=p.MEDIA + 'poster_mask.png') +
              p.image(CARD_X + PAD, CARD_Y + PAD, POSTER[0], POSTER[1], prop('poster'), 'FFFFFFFF', vis(has('poster')), '>scale', p.MEDIA + 'poster_mask.png', background=True))
    text = (p.label(right, CARD_Y + PAD - 6, inner_w, 50, '[B]%s[/B]' % prop('title'), 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(right, CARD_Y + PAD + 40, inner_w, 34, prop('sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
            p.label(right, CARD_Y + PAD + 84, inner_w, 40, '[B]%s[/B]' % prop('head'), 'wd_body', p.WHITE, 'left', '<scroll>false</scroll>' + vis(empty('msg'))) +
            p.label(right, CARD_Y + PAD + 120, inner_w, 34, prop('hint'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>' + vis(empty('msg'))))
    # The pointer can leave the focus on the outside tap: any arrow goes back to the first button of what the card shows.
    back = [(empty('msg'), 9801), (is_('msg', 'text'), 9821), (is_('msg', 'list'), 9831)]
    outside = ('<control type="button" id="9812"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus />%s</control>'
               % (W, H, _nav(up=back, down=back, left=back, right=back)))
    anim = '<animation effect="fade" start="100" end="0" time="160">WindowClose</animation>'
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', 'FF000000') + glow + p.image(0, 0, W, H, p.MEDIA + 'white.png', '66000000') + outside +
            centred(p.image(CARD_X, CARD_Y, CARD_W, CARD_H, p.MEDIA + 'qc_card.png', 'F52C2C2E', border=96) + poster + text + card_state(False) + card_state(True) + message_state() + list_state()))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<window type="dialog"><defaultcontrol always="true">9801</defaultcontrol><controls>'
            '<control type="group">%s%s</control></controls></window>\n') % (anim, body)


def install(skin):
    skin = Path(skin)
    target = skin / '1080i'
    if not target.is_dir():
        raise ValueError('Stage the generated application skin first')
    fonts = target / 'Font.xml'
    missing = [font for font in MESSAGE_FONTS if '<name>%s</name>' % font[0] not in fonts.read_text(encoding='utf-8')] if fonts.is_file() else []
    if missing:
        import column
        column.add_fonts(fonts, missing)
    media = skin / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, draw in PICTURES.items():
        data = draw()
        if not (media / name).is_file() or (media / name).read_bytes() != data:
            (media / name).write_bytes(data)
    (target / 'IOSStreamQuality.xml').write_text(quality_xml(), encoding='utf-8')
    return ['IOSStreamQuality.xml']
