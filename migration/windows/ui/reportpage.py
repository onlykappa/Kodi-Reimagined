"""Windows-only Report a problem page (IOSWinReport.xml), built to the approved board 40 Design/Boards/v1.2/settings-31-report-a-problem-mockups.html (screens 2-6) at twice its size. The board
draws the page in a narrow window; here its parts are as wide as the PC's other pages. report_win.py fills it: rp.state says which of the five screens is shown.
Ids: 9001 back, 9811 the white button, 9812 and 9813 the grey ones, 61 the lines of the file. The board's three rows have an arrow at the right, but no page behind them is drawn on it: they are
only read here (as on the phone), so they have no arrow."""
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import focusring
import linkparts as k
import portrait as p
from reimagined_wordsui import X as word      # for words that share a line with a value: the build's own step only knows whole lines

NAME = 'IOSWinReport.xml'
BACK, MAIN, SECOND, THIRD, LIST = 9001, 9811, 9812, 9813, 61
START, MAKING, SAVED, FAILED, INSIDE = 'start', 'making', 'saved', 'failed', 'inside'
X, W, TOP = 60, 1800, 152
BLUE, TEAL, PINK, SKY, GREEN, RED = 'FF0A84FF', 'FF40C8E0', 'FFFF375F', 'FF64B5FF', 'FF30D158', 'FFFF453A'
HERO_H, MAKING_H, ROW, STEP, LINE = 192, 216, 126, 92, 42
TONES = {MAKING: ('0D2B4D', 'FF0A3A70', SKY, HERO_H + 24, 'file-lines-regular.png'), SAVED: ('0F3320', 'FF12421F', GREEN, HERO_H, 'check.png'),
         FAILED: ('3D1614', 'FF4D1C19', RED, HERO_H, 'exclamation.png')}
BTN_H, BTN_GAP = 92, 20
BUTTONS = ((MAIN, 'rp.main', 440), (SECOND, 'rp.second', 460), (THIRD, 'rp.third', 280))
FONTS = k.FONTS + (('wd_rp_head', 'Inter-Bold.ttf', '40'), ('wd_rp_line', 'Inter-Regular.ttf', '25'))
_v, _eq, _set, _pic, _text, own, box = k._v, k._eq, k._set, k._pic, k._text, k.own, k.box


def _fade(tint, width, height):
    """The board's .hero: linear-gradient(160deg, tint, #1c1c1e 70%), corner 40. Drawn at half size (a smooth fade, scaled up without loss)."""
    top, base, w, h = tuple(int(tint[i:i + 2], 16) for i in (0, 2, 4)), (0x1C, 0x1C, 0x1E), width // 2, height // 2
    sin, cos = math.sin(math.radians(160)), math.cos(math.radians(160))
    length = abs(w * sin) + abs(h * cos)

    def pixel(x, y):
        mix = min(max((((x + .5 - w / 2.0) * sin - (y + .5 - h / 2.0) * cos) / length + .5) / .70, 0), 1)
        return tuple(int(round(a + (b - a) * mix)) for a, b in zip(top, base)) + (int(round(255 * p.coverage(x, y, w, h, 20))),)
    return lambda: p._draw_png(w, h, pixel)


def _end(top):
    """The first or last line of a card of lines: rounded at one side only, one line high."""
    return lambda: p._draw_png(96, LINE, lambda x, y: k.white(p.coverage(x, y if top else y + LINE, 96, 2 * LINE, 28)))


PICTURES = {'rp_%s.png' % state: _fade(tone[0], W, tone[3]) for state, tone in TONES.items()}
PICTURES.update({'rp_r32.png': k.rounded(96, 96, 32), 'rp_edge32.png': k.bordered(96, 96, 32, 2), 'rp_r28.png': k.rounded(96, 92, 28), 'rp_tile32.png': k.rounded(112, 112, 32),
                 'rp_tile20.png': k.rounded(68, 68, 20), 'rp_bar.png': k.rounded(64, 16, 8), 'rp_dot.png': k.circle(44), 'rp_wait.png': k.bordered(44, 44, 22, 4),
                 'rp_first.png': _end(True), 'rp_last.png': _end(False)})


def _lines(x, y, w, h, text, font, colour, condition=''):
    """Words that may need more than one line: a textbox always wraps."""
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><label>%s</label><autoscroll>false</autoscroll>%s</control>'
            % (x, y, w, h, font, colour, text, _v(condition)))


def _group(state, body):
    return '<control type="group">%s%s</control>' % (_v(_eq('rp.state', state)), body)


def _heading(text, y):
    return _text(X + 8, y, W - 16, 34, '[B][UPPERCASE]%s[/UPPERCASE][/B]' % text, 'wd_v12_small', k.GREY)


def _start():
    """Screen 2, and 6 when no provider fails: what goes in, what is left out."""
    y = TOP + 50
    out = _heading('In the file', TOP + 4) + box(X, y, W, 3 * ROW, 'rp_r32.png', k.CARD, 32)
    rows = (('list.png', BLUE, 'The log', 'What Kodi noted in the last run'), ('circle-info.png', TEAL, 'The version', own('rp.l1')),
            ('triangle-exclamation.png', PINK, 'Providers that are failing', own('rp.l2')))
    for n, (icon, tint, title, line) in enumerate(rows):
        top = y + n * ROW
        out += p.image(X, top, W, 2, p.MEDIA + 'white.png', k.RAISED) if n else ''
        out += _pic(X + 28, top + 29, 68, 68, 'rp_tile20.png', tint) + p.icon(X + 45, top + 46, 34, icon, k.WHITE)
        out += _text(X + 122, top + 20, W - 160, 46, '[B]%s[/B]' % title, 'wd_v12_row', k.WHITE) + _text(X + 122, top + 66, W - 160, 38, line, 'wd_rp_line', k.GREY)
    y += 3 * ROW + 28
    out += box(X, y, W, 178, 'rp_r32.png', 'FF0F2238', 32) + box(X, y, W, 178, 'rp_edge32.png', '550A84FF', 32)
    out += _pic(X + 32, y + 28, 68, 68, 'rp_tile20.png', '330A84FF') + p.icon(X + 49, y + 45, 34, 'lock.png', SKY)
    out += _text(X + 126, y + 26, W - 160, 46, '[B]Keys, addresses and titles are left out.[/B]', 'wd_v12_row', k.WHITE)
    out += _lines(X + 126, y + 76, W - 170, 80, 'Sign-ins and keys, web addresses, and the titles of films and shows. Nothing is sent from here: you send the file yourself.', 'wd_body', k.PALE)
    return out, y + 178 + 40


def _hero(state):
    _, tile, ink, high, icon = TONES[state]
    out = _pic(X, TOP, W, high, 'rp_%s.png' % state) + _pic(X + 44, TOP + (high - 112) // 2, 112, 112, 'rp_tile32.png', tile) + p.icon(X + 74, TOP + (high - 52) // 2, 52, icon, ink)
    return out + _text(X + 188, TOP + 42, W - 230, 58, '[B]%s[/B]' % own('rp.head'), 'wd_rp_head', k.WHITE) + _text(X + 188, TOP + 100, W - 230, 40, own('rp.line'), 'wd_body', k.SOFT)


def _making():
    """Screen 3: the steps, the one that takes things out named."""
    out, wide = _hero(MAKING), W - 230
    out += box(X + 188, TOP + 160, wide, 16, 'rp_bar.png', k.RAISED, 8)
    for step, part in enumerate((22, 62, 88)):
        out += box(X + 188, TOP + 160, wide * part // 100, 16, 'rp_bar.png', BLUE, 8, _eq('rp.step', step))
    y = TOP + MAKING_H + 28
    out += box(X, y, W, 3 * STEP, 'rp_r32.png', k.CARD, 32)
    for n, title in enumerate(('Log collected', 'Taking out keys, addresses and titles', 'Packing the file')):
        top, dot = y + n * STEP, y + n * STEP + (STEP - 44) // 2
        now = _eq('rp.step', n)
        done = ' | '.join(_eq('rp.step', s) for s in range(n + 1, 3))      # the last step is never done here: the page is then on Saved
        later = ' | '.join(_eq('rp.step', s) for s in range(n))
        out += p.image(X, top, W, 2, p.MEDIA + 'white.png', k.RAISED) if n else ''
        if done:
            out += _pic(X + 32, dot, 44, 44, 'rp_dot.png', 'FF12421F', done) + p.icon(X + 43, dot + 11, 22, 'check.png', GREEN, _v(done))
        out += p.image(X + 32, dot, 44, 44, p.MEDIA + 'ring.png', SKY, _v(now) + '<animation effect="rotate" start="0" end="-360" center="auto" time="1000" loop="true" condition="true">Conditional</animation>')
        out += _pic(X + 32, dot, 44, 44, 'rp_wait.png', 'FF48484A', later) if later else ''
        out += _text(X + 100, top, W - 380, STEP, '[B]%s[/B]' % title, 'wd_v12_row', k.WHITE)
        for word, when in (('done', done), ('now', now), ('next', later)):
            out += _text(X + W - 272, top, 240, STEP, word, 'wd_body', k.GREY, when, align='right') if when else ''
    return out + _lines(X + 8, y + 3 * STEP + 16, W - 16, 80, 'The step that takes things out is shown, so it is clear it happens. You can leave this page; the file is saved either way.', 'wd_rp_line', k.GREY)


def _note(y):
    return _lines(X + 8, y, W - 16, 40, '[COLOR FFFFFFFF][B]%s[/B][/COLOR] ' % word('Nothing was sent.') + own('rp.todo'), 'wd_rp_line', k.GREY)


def _saved():
    y = TOP + HERO_H + 28
    out = _hero(SAVED) + box(X, y, W, ROW, 'rp_r32.png', k.CARD, 32)
    out += _text(X + 28, y + 20, W - 56, 46, '[B]Saved in[/B]', 'wd_v12_row', k.WHITE) + _text(X + 28, y + 66, W - 56, 38, own('rp.place'), 'wd_rp_line', k.GREY)
    return out + _note(y + ROW + 28), y + ROW + 28 + 40 + 24


def _failed():
    y = TOP + HERO_H + 28
    return _hero(FAILED) + _note(y), y + 40 + 24


def _inside():
    """Screen 5: the file's own lines, cut to the page's width by report_rules.wrapped (a list draws one line). A press moves the page by one line, a wheel or Page Down by more."""
    at = lambda name, value: _v('String.IsEqual(ListItem.Property(%s),%s)' % (name, value))
    label = '$INFO[ListItem.Label]'
    row = (p.image(X, 0, W, LINE, p.MEDIA + 'rp_first.png', k.CARD, at('pos', 'first'), border='32,0,32,0') + p.image(X, 0, W, LINE, p.MEDIA + 'white.png', k.CARD, at('pos', 'mid'))
           + p.image(X, 0, W, LINE, p.MEDIA + 'rp_last.png', k.CARD, at('pos', 'last'), border='32,0,32,0'))
    still = '<scroll>false</scroll>'
    row += p.label(X + 8, 0, W - 16, LINE - 4, '[B][UPPERCASE]%s[/UPPERCASE][/B]' % label, 'wd_v12_small', k.GREY, 'left', still + at('kind', 'cap'))
    row += p.label(X + 32, 0, W - 64, LINE, label, 'wd_rp_line', k.PALE, 'left', still + at('kind', 'text')) + p.label(X + 8, 0, W - 16, LINE, label, 'wd_rp_line', k.GREY, 'left', still + at('kind', 'note'))
    return ('<control type="fixedlist" id="%d"><left>0</left><top>%d</top><width>1920</width><bottom>30</bottom><orientation>vertical</orientation><focusposition>0</focusposition><onup>%d</onup>'
            '<ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><scrolltime tween="cubic" easing="out">160</scrolltime><preloaditems>4</preloaditems>'
            '<itemlayout width="1920" height="%d">%s</itemlayout><focusedlayout width="1920" height="%d">%s</focusedlayout></control>' % (LIST, TOP, BACK, LIST, BACK, LIST, LINE, row, LINE, row + focusring.image(X, 0, W, LINE, LINE // 2, LIST)))      # as wide as the card, not as the page


def _press(places):
    """The white button and the grey ones beside it, wherever the page has them: they slide to their place."""
    out, x = '', X
    for n, (ident, word, wide) in enumerate(BUTTONS):
        shown, ink = _set(word), k.BLACK if not n else k.WHITE
        out += box(x, 0, wide, BTN_H, 'rp_r28.png', k.WHITE if not n else k.RAISED, 28, shown)
        out += _text(x + 12, 0, wide - 24, BTN_H, '[B]%s[/B]' % own(word), 'wd_v12_row', ink, shown, align='center')
        nxt = BUTTONS[n + 1] if n + 1 < len(BUTTONS) else None
        out += k.button(ident, x, 0, wide, BTN_H, 28, shown, up=BACK, left=BUTTONS[n - 1][0] if n else BACK, moves=[('right', nxt[0], _set(nxt[1]))] if nxt else ())
        x += wide + BTN_GAP
    top = min(places.values())      # written where it really stands: from 0 the build's check read the buttons' rings as cut by the screen's edge
    slides = ''.join('<animation effect="slide" end="0,%d" time="0" condition="%s">Conditional</animation>' % (y - top, _eq('rp.state', state)) for state, y in places.items())
    return '<control type="group"><top>%d</top>%s%s</control>' % (top, slides, out)


def xml():
    (start, a), (saved, b), (failed, c) = _start(), _saved(), _failed()
    body = _text(172, 30, 1500, 108, own('rp.title'), 'wd_v12_page', k.WHITE)
    body += _group(START, start) + _group(MAKING, _making()) + _group(SAVED, saved) + _group(FAILED, failed) + _group(INSIDE, _inside()) + _press({START: a, SAVED: b, FAILED: c})
    inside = _eq('rp.state', INSIDE)
    return k.page('Report a problem', MAIN, body, '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown><ondown>%d</ondown>' % (inside, LIST, _set('rp.main'), MAIN, BACK))


def install(skin):
    return k.place(skin, {NAME: xml()}, PICTURES, FONTS)
