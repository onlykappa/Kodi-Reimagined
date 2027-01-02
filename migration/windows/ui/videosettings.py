"""Windows-only Video settings sheet (owner approved board 2 of migration/windows/mockups/video-settings-proposed.html, 2026-12-12).

A centred card over the video: "Video settings" with the X, a "Picture" caption over one rounded card holding Saturation, a "View" caption over a rounded card of rows (Video stream,
View mode, Zoom amount, Vertical shift, Pixel ratio), the white focus pill on whatever has focus. The window is IOSVideoSettings.xml; video_page.py in the Windows bootstrap add-on
opens it and fills the Window properties vs.sat, vs.stream, vs.mode, vs.zoom, vs.shift, vs.par.
Kodi itself keeps Deinterlace, Scaling, Orientation, Set as default and Calibration to its own window (scripts cannot change them), so they are not here (owner chose the exact look, 2026-12-12).
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import player

FILE = 'IOSVideoSettings.xml'
CARD_W, PAD = 800, 40
INNER = CARD_W - 2 * PAD
ROW = 60
SAT_H = 96
CLOSE = 9900
SAT, SAT_MINUS, SAT_PLUS = 9910, 9911, 9912          # SAT is the slider; the other two ids are kept free
STREAM, MODE = 9920, 9930
ZOOM, SHIFT, PAR = 9940, 9950, 9960          # each: row, then - and + (id + 1, id + 2)
ORDER = (CLOSE, SAT, STREAM, MODE, ZOOM, SHIFT, PAR)
STEPPERS = {ZOOM: 'zoom', SHIFT: 'shift', PAR: 'par'}
INK = 'FF000000'
BTN = 52


def _prop(name):
    return '$INFO[Window.Property(%s)]' % name


def _focus(*ids):
    return ' | '.join('Control.HasFocus(%d)' % i for i in ids)


def _label(x, w, y, h, text, font, color, align, visible=''):
    return p.label(x, y, w, h, text, font, color, align, '<scroll>false</scroll>' + ('<visible>%s</visible>' % visible if visible else ''))


def _nav(above, below, left='', right=''):
    out = '<onup>%d</onup><ondown>%d</ondown>' % (above, below)
    if left:
        out += '<onleft>%d</onleft>' % left
    if right:
        out += '<onright>%d</onright>' % right
    return out


def _button(ident, x, y, w, h, nav):
    return '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus />%s</control>' % (ident, x, y, w, h, nav)


def _line(y):
    return p.image(PAD + 28, y, INNER - 56, 2, p.MEDIA + 'white.png', p.SEP)


def _row(ident, y, label, above, below, value, stepper, first):
    """One 60 tall row inside a group: the label (bold), then the value on the right, or - value + for a stepper. The white pill sits behind the row while it or its - and + has focus."""
    ids = (ident, ident + 1, ident + 2) if stepper else (ident,)
    hot = _focus(*ids)
    cold = '![%s]' % hot
    x, w = PAD, INNER
    body = p.surface(x, y, w, ROW, 'pill_72.png', p.WHITE, 30, '<visible>%s</visible>' % hot)
    if not first:
        body += _line(y)
    body += _label(x + 28, 400, y, ROW, '[B]%s[/B]' % label, 'wd_body', INK, 'left', hot)
    body += _label(x + 28, 400, y, ROW, '[B]%s[/B]' % label, 'wd_body', p.WHITE, 'left', cold)
    if stepper:
        plus_x = x + w - 20 - BTN
        val_x, val_w = plus_x - 100, 100
        minus_x = val_x - BTN
        body += _label(val_x, val_w, y, ROW, _prop(value), 'wd_body', INK, 'center', hot)
        body += _label(val_x, val_w, y, ROW, _prop(value), 'wd_body', p.GREY, 'center', cold)
        for k, glyph, bx in ((1, '–', minus_x), (2, '+', plus_x)):
            body += p.surface(bx, y + 4, BTN, ROW - 8, 'pill_72.png', '1F000000', 26, '<visible>%s</visible>' % _focus(ident + k))
            body += _label(bx, BTN, y, ROW, glyph, 'wd_body', INK, 'center', hot)
            body += _label(bx, BTN, y, ROW, glyph, 'wd_body', p.GREY, 'center', cold)
        body += _button(ident, x, y, minus_x - x, ROW, _nav(above, below, '', ident + 1))
        body += _button(ident + 1, minus_x, y, BTN, ROW, _nav(above, below, ident, ident + 2))
        body += _button(ident + 2, plus_x, y, BTN + 20, ROW, _nav(above, below, ident + 1, ''))
    else:
        body += _label(x + w - 28 - 420, 420, y, ROW, _prop(value), 'wd_body', INK, 'right', hot)
        body += _label(x + w - 28 - 420, 420, y, ROW, _prop(value), 'wd_body', p.GREY, 'right', cold)
        body += _button(ident, x, y, w, ROW, _nav(above, below))
    return body


def _saturation(y, above, below):
    """Board 2's Saturation card: the name and the value on one line, the slider under it. Left/Right (or a click on the bar) change it; the white pill shows while it has focus."""
    hot, cold = _focus(SAT), '!Control.HasFocus(%d)' % SAT
    body = p.surface(PAD, y, INNER, SAT_H, 'pill_72.png', p.WHITE, 30, '<visible>%s</visible>' % hot)
    body += _label(PAD + 28, 400, y + 8, 52, '[B]Saturation[/B]', 'wd_body', INK, 'left', hot)
    body += _label(PAD + 28, 400, y + 8, 52, '[B]Saturation[/B]', 'wd_body', p.WHITE, 'left', cold)
    body += _label(PAD + INNER - 28 - 200, 200, y + 8, 52, _prop('vs.sat'), 'wd_body', INK, 'right', hot)
    body += _label(PAD + INNER - 28 - 200, 200, y + 8, 52, _prop('vs.sat'), 'wd_body', p.GREY, 'right', cold)
    bx, bw, by = PAD + 28, INNER - 56, y + 66
    body += p.image(bx, by, bw, 8, p.MEDIA + 'white.png', '33FFFFFF', '<visible>%s</visible>' % cold)
    body += p.image(bx, by, bw, 8, p.MEDIA + 'white.png', '33000000', '<visible>%s</visible>' % hot)
    # Kodi's slider draws no filled part and its knob texture is too large, so the fill and the knob are drawn for each of the 21 stops (every 5 from -50 to +50); video_page.py sets vs.step.
    for k in range(21):
        at = 'String.IsEqual(Window.Property(vs.step),%d)' % k
        x = bx + bw * k // 20
        if k:
            body += p.image(bx, by, x - bx, 8, p.MEDIA + 'white.png', 'FFFFFFFF', '<visible>%s + %s</visible>' % (at, cold))
            body += p.image(bx, by, x - bx, 8, p.MEDIA + 'white.png', 'FF000000', '<visible>%s + %s</visible>' % (at, hot))
        body += p.image(x - 14, by - 10, 28, 28, p.MEDIA + 'dot.png', 'FFFFFFFF', '<visible>%s + %s</visible>' % (at, cold), border=14)
        body += p.image(x - 14, by - 10, 28, 28, p.MEDIA + 'dot.png', 'FF000000', '<visible>%s + %s</visible>' % (at, hot), border=14)
    body += ('<control type="slider" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>40</height><orientation>horizontal</orientation>'
             '<texturesliderbar /><textureslidernib /><textureslidernibfocus />'
             '<onup>%d</onup><ondown>%d</ondown></control>' % (SAT, bx, by - 16, bw, above, below))
    return body


def _caption(y, text):
    return p.label(PAD + 12, y, 400, 32, text, 'wd_caption', p.GREY, 'left', '<aligny>center</aligny>')


def window():
    cap1, card1 = 118, 148
    cap2 = card1 + SAT_H + 24
    card2 = cap2 + 32
    cap3 = card2 + 3 * ROW + 24
    card3 = cap3 + 32
    height = card3 + 2 * ROW + 40
    body = p.label(PAD + 12, 34, 500, 60, '[B]Video settings[/B]', 'wd_page', p.WHITE, 'left', '<aligny>center</aligny>')
    cx = CARD_W - PAD - 56
    body += p.surface(cx, 38, 56, 56, 'pill_56.png', '2EFFFFFF', 28)
    body += p.surface(cx, 38, 56, 56, 'pill_56.png', p.WHITE, 28, '<visible>Control.HasFocus(%d)</visible>' % CLOSE)
    body += p.label(cx, 38, 56, 56, '×', 'wd_body', p.WHITE, 'center', '<aligny>center</aligny><visible>!Control.HasFocus(%d)</visible>' % CLOSE)
    body += p.label(cx, 38, 56, 56, '×', 'wd_body', INK, 'center', '<aligny>center</aligny><visible>Control.HasFocus(%d)</visible>' % CLOSE)
    body += _button(CLOSE, cx, 38, 56, 56, _nav(PAR, SAT))
    body += _caption(cap1, 'PICTURE')
    body += p.surface(PAD, card1, INNER, SAT_H, 'round_s.png', p.SURFACE2, 26)
    body += _saturation(card1, CLOSE, STREAM)
    body += _caption(cap2, 'VIEW')
    body += p.surface(PAD, card2, INNER, 3 * ROW, 'round_s.png', p.SURFACE2, 26)
    body += _row(STREAM, card2, 'Video stream', SAT, MODE, 'vs.stream', False, True)
    body += _row(MODE, card2 + ROW, 'Aspect / view mode', STREAM, ZOOM, 'vs.mode', False, False)
    body += _row(ZOOM, card2 + 2 * ROW, 'Zoom amount', MODE, SHIFT, 'vs.zoom', True, False)
    body += _caption(cap3, 'MORE')
    body += p.surface(PAD, card3, INNER, 2 * ROW, 'round_s.png', p.SURFACE2, 26)
    body += _row(SHIFT, card3, 'Vertical shift', ZOOM, PAR, 'vs.shift', True, True)
    body += _row(PAR, card3 + ROW, 'Pixel ratio', SHIFT, CLOSE, 'vs.par', True, False)
    card = ('<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s</control>'
            % (CARD_W, height, p.surface(0, 0, CARD_W, height, 'group.png', p.SURFACE, 72), body))
    dim = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '73000000')
    return player.holds('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop video settings sheet -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n' % (p.MARKER, SAT, dim, card))


def install(skin):
    target = Path(skin) / '1080i' / FILE
    text = window()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [FILE]
