"""Windows-only Saved links page (IOSWinSavedLinks.xml), built to the approved board 40 Design/Boards/v1.2/settings-34-saved-links-mockups.html (every state and both sheets),
at twice the board's size. saved_links_page.py fills it with Window.Property(sl.*); the words for every state are resources/lib/saved_links_view.py.
Ids: 9001 back, 9811 the big button, 9801 This device, 9802 This device and Google Drive, 9803 Save automatically, 9804 Import, 9805 Export, 9820 the sheet's OK, 9821 / 9822 Keep it / Replace."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import linkparts as k
import portrait as p

NAME = 'IOSWinSavedLinks.xml'
BACK, MAIN, DEVICE, DRIVE, AUTO, IMPORT, EXPORT, LEFT, RIGHT, OK = 9001, 9811, 9801, 9802, 9803, 9804, 9805, 9821, 9822, 9820
SCRIM = 9098
HX, HY, HW, HH = 68, 168, 580, 872          # the left card
MX, MW = 684, 1168                          # the right column
ERROR_H = 170                               # the red card and its gap push the two cards under it down
TONES = {'blue': ('0B3A78', '330A84FF', 'FF4FA8FF'), 'green': ('14532D', '2230D158', 'FF30D158'), 'amber': ('4A2F05', '22FF9F0A', 'FFFF9F0A')}
# the board's svg paths (a 24 px box, stroke 2)
MONITOR = [[(3, 5), (21, 5), (21, 16), (3, 16), (3, 5)], [(8, 20), (16, 20)], [(12, 16), (12, 20)]]


def _link_paths():
    """The board's link icon: two half links."""
    def bezier(a, b, c, d):
        return [tuple((1 - s) ** 3 * a[i] + 3 * (1 - s) ** 2 * s * b[i] + 3 * (1 - s) * s * s * c[i] + s ** 3 * d[i] for i in (0, 1)) for s in (n / 12.0 for n in range(13))]
    one = ([(10, 14)] + bezier((10, 14), (11.6, 15.6), (14.1, 15.6), (15.7, 14))[1:] + [(18.7, 11)] + bezier((18.7, 11), (20.3, 9.4), (20.3, 6.9), (18.7, 5.3))[1:]
           + bezier((18.7, 5.3), (17.1, 3.7), (14.6, 3.7), (13, 5.3))[1:] + [(12, 6.3)])
    return [one, [(24 - x, 24 - y) for x, y in one]]


def drive_mark():
    """Google Drive's own mark, the six-piece triangle, from the shapes brand_icons.py keeps, on nothing (the board shows it bare)."""
    import brand_icons
    wide, high, samples = 88, 80, 3

    def pixel(x, y):
        found = []
        for i in range(samples):
            for j in range(samples):
                px, py = (x + (i + .5) / samples) * 87.3 / wide, (y + (j + .5) / samples) * 78.0 / high
                found += [colour for colour, polygon in brand_icons.DRIVE if brand_icons.inside(px, py, polygon)][:1]
        if not found:
            return 0, 0, 0, 0
        return tuple(int(sum(c[n] for c in found) / len(found)) for n in range(3)) + (int(255 * len(found) / samples ** 2),)
    return p._draw_png(wide, high, pixel)


PICTURES = {'sl_hero_%s.png' % tone: k.hero(colours[0], HW, HH) for tone, colours in TONES.items()}
PICTURES.update({
    'sl_tile.png': k.rounded(152, 152, 44), 'sl_link.png': lambda: k.line_icon(_link_paths())(), 'sl_monitor.png': k.line_icon(MONITOR), 'sl_drive.png': drive_mark,
    'sl_r32.png': k.rounded(96, 96, 32), 'sl_r28.png': k.rounded(96, 96, 28), 'sl_r44.png': k.rounded(120, 120, 44), 'sl_edge32.png': k.bordered(96, 96, 32, 2),
    'sl_pill.png': k.rounded(100, 72, 36), 'sl_sheet_pill.png': k.rounded(120, 84, 42), 'sl_sign.png': k.rounded(150, 56, 28),
    'sl_radio.png': k.bordered(40, 40, 20, 4), 'sl_dot.png': k.circle(20), 'sl_bar.png': k.rounded(500, 16, 8),
    'sl_track.png': k.rounded(80, 46, 23), 'sl_knob.png': k.circle(38)})

_set, _empty, _eq, _v, _pic, _text, own = k._set, k._empty, k._eq, k._v, k._pic, k._text, k.own


def _words(x, y, w, h, text, font, color, condition='', align='left'):
    """Text that wraps (a textbox always does; a label shows one line)."""
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>%s</align>'
            '<label>%s</label>%s</control>' % (x, y, w, h, font, color, align, text, _v(condition)))


def _nav_main(way):
    """The moves to the big button, only while it can be pressed."""
    return ((way, MAIN, _set('sl.main')),)


def _hero():
    out = ''
    for tone, (_, tile, ink) in TONES.items():
        shown = _eq('sl.tone', tone)
        out += _pic(HX, HY, HW, HH, 'sl_hero_%s.png' % tone, k.WHITE, shown)
        out += _pic(282, 220, 152, 152, 'sl_tile.png', tile, shown) + _pic(328, 266, 60, 60, 'sl_link.png', ink, shown)
    cx, cw = HX + 40, HW - 80
    out += _text(cx, 392, cw, 96, '[B]%s[/B]' % own('sl.count'), 'wd_l_num', k.WHITE, align='center')
    out += _text(cx, 488, cw, 40, 'saved links', 'wd_v12_text', k.SOFT, align='center')
    out += _words(cx, 548, cw, 140, own('sl.status'), 'wd_body', k.PALE, align='center')
    bar = _set('sl.bar')
    out += p.image(108, 610, 500, 16, p.MEDIA + 'sl_bar.png', k.RAISED, _v(bar))
    for step in range(5, 101, 5):
        out += p.surface(108, 610, 5 * step, 16, 'sl_bar.png', k.BLUE, 8, _v(_eq('sl.bar', str(step))))
    y = HY + HH - 144
    white, stop, off = _eq('sl.button.k', 'white'), _eq('sl.button.k', 'stop'), _eq('sl.button.k', 'off')
    out += k.box(108, y, 500, 100, 'sl_r32.png', k.WHITE, 32, white) + k.box(108, y, 500, 100, 'sl_r32.png', 'FF3A3A3C', 32, off)
    out += k.box(108, y, 500, 100, 'sl_r32.png', k.RAISED, 32, stop) + k.box(108, y, 500, 100, 'sl_edge32.png', 'FF48484A', 32, stop)
    for condition, color in ((white, k.BLACK), (stop, k.WHITE), (off, 'FF8E8E93')):
        out += _text(108, y, 500, 100, '[B]%s[/B]' % own('sl.button'), 'wd_action', color, condition, align='center')
    out += k.button(MAIN, 108, y, 500, 100, 32, _set('sl.main'), up=BACK, down=DEVICE, right=DEVICE)
    return out


def _option(ident, y, icon, title, sub, sub_font_color, shown, chosen):
    """One "Where to save" row: the radio, its icon, the words. `shown` limits a faded or a full-strength copy."""
    faded = shown
    alpha = lambda color: ('8C' + color[2:]) if faded == _eq('sl.account', 'no') else color
    x, w = MX + 32, MW - 64
    out = k.box(x, y, w, 108, 'sl_r28.png', k.RAISED, 28, shown)
    out += _pic(x + 24, y + 34, 40, 40, 'sl_radio.png', alpha('FF636366'), '%s + !%s' % (shown, chosen))
    out += _pic(x + 24, y + 34, 40, 40, 'sl_radio.png', k.BLUE, '%s + %s' % (shown, chosen)) + _pic(x + 34, y + 44, 20, 20, 'sl_dot.png', k.BLUE, '%s + %s' % (shown, chosen))
    if icon == 'sl_drive.png':
        out += _pic(x + 89, y + 32, 46, 42, icon, alpha(k.WHITE), shown)
    else:
        out += _pic(x + 90, y + 32, 44, 44, icon, alpha(k.PALE), shown)
    room = w - 160 - (200 if faded == _eq('sl.account', 'no') else 24)
    out += _text(x + 160, y + 16, room, 40, '[B]%s[/B]' % title, 'wd_v12_row', alpha(k.WHITE), shown)
    out += _words(x + 160, y + 60, room, 36, sub, 'wd_v12_small', sub_font_color, shown)
    return out


def _where():
    out = k.box(MX, HY, MW, 328, 'sl_r32.png', k.CARD, 32)
    out += _text(MX + 32, HY + 20, MW - 64, 40, '[B]Where to save[/B]', 'wd_v12_row', k.WHITE)
    first, second = HY + 74, HY + 196
    out += _option(DEVICE, first, 'sl_monitor.png', 'This device', 'Always. Your saved links stay on this PC.', k.SOFT,
                   _set('sl.where'), _eq('sl.where', 'device'))
    yes, no = _eq('sl.account', 'yes'), _eq('sl.account', 'no')
    out += _option(DRIVE, second, 'sl_drive.png', 'This device and Google Drive', own('sl.drive.sub'), k.SOFT, yes, _eq('sl.where', 'drive'))
    out += _option(DRIVE, second, 'sl_drive.png', 'This device and Google Drive', own('sl.drive.sub'), '8CFFCC66', no, _eq('sl.where', 'drive'))
    x, w = MX + 32, MW - 64
    out += k.box(x + w - 174, second + 26, 150, 56, 'sl_sign.png', k.WHITE, 28, no)
    out += _text(x + w - 174, second + 26, 150, 56, '[B]Sign in[/B]', 'wd_v12_small', k.BLACK, no, align='center')
    out += k.button(DEVICE, x, first, w, 108, 28, up=BACK, down=DRIVE, right=DEVICE, moves=_nav_main('up') + _nav_main('left'))
    out += k.button(DRIVE, x, second, w, 108, 28, up=DEVICE, down=IMPORT, right=DRIVE, moves=_nav_main('left') + (('down', AUTO, _set('sl.auto.on')),))
    return out


def _error(y):
    shown = _set('sl.error')
    out = k.box(MX, y, MW, 152, 'sl_r32.png', 'FF2A1212', 32, shown) + k.box(MX, y, MW, 152, 'sl_edge32.png', '44FF453A', 32, shown)
    out += _text(MX + 32, y + 18, MW - 64, 40, '[B]Could not save to Google Drive[/B]', 'wd_v12_row', 'FFFF6961', shown)
    out += _words(MX + 32, y + 66, MW - 64, 74, own('sl.error'), 'wd_v12_small', k.PALE, shown)
    return out


def _below(y):
    """Save automatically and Add to the list; they move down while the red card is there."""
    out = k.box(MX, y, MW, 118, 'sl_r32.png', k.CARD, 32)
    greyed, live = _empty('sl.auto.on'), _set('sl.auto.on')
    out += _text(MX + 32, y + 18, MW - 180, 42, '[B]Save automatically[/B]', 'wd_v12_row', k.WHITE, live)
    out += _text(MX + 32, y + 18, MW - 180, 42, '[B]Save automatically[/B]', 'wd_v12_row', 'FF8E8E93', greyed)
    out += _text(MX + 32, y + 62, MW - 180, 38, own('sl.auto.sub'), 'wd_v12_small', k.SOFT)
    sx, sy = MX + MW - 112, y + 36
    for condition, track, knob, alpha in ((_eq('sl.auto', 'on') + ' + ' + live, 'FF30D158', 38, 'FF'), (_eq('sl.auto', 'off') + ' + ' + live, 'FF48484A', 4, 'FF'),
                                          (greyed, 'FF48484A', 4, '66')):
        out += _pic(sx, sy, 80, 46, 'sl_track.png', alpha + track[2:], condition) + _pic(sx + knob, sy + 4, 38, 38, 'sl_knob.png', alpha + 'FFFFFF', condition)
    out += k.button(AUTO, MX, y, MW, 118, 32, _set('sl.auto.on'), up=DRIVE, down=IMPORT, moves=_nav_main('left'))
    y += 136
    out += k.box(MX, y, MW, 210, 'sl_r32.png', k.CARD, 32)
    out += _text(MX + 32, y + 18, MW - 64, 40, '[B]Add to the list[/B]', 'wd_v12_row', k.WHITE)
    for ident, x, word, others in ((IMPORT, MX + 32, 'Import\u2026', dict(right=EXPORT, left=0)), (EXPORT, MX + 248, 'Export\u2026', dict(left=IMPORT, right=0))):
        out += k.box(x, y + 72, 200, 72, 'sl_pill.png', k.RAISED, 36)
        out += _text(x, y + 72, 200, 72, '[B]%s[/B]' % word, 'wd_s_label', k.WHITE, align='center')
        out += k.button(ident, x, y + 72, 200, 72, 36, up=DRIVE, down=ident, moves=(('up', AUTO, _set('sl.auto.on')),) + (_nav_main('left') if ident == IMPORT else ()), **others)
    out += _words(MX + 32, y + 160, MW - 64, 36, own('sl.import'), 'wd_v12_small', k.SOFT)
    return out


def _sheet():
    """The board's .dim and .shc: "Import finished" (one button) and "Replace the exported file?" (Keep it first)."""
    shown = _set('sl.sheet')
    done, replace = _eq('sl.sheet', 'done'), _eq('sl.sheet', 'replace')
    w, h, x, y = 800, 340, 560, 370
    out = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', 'B8000000', _v(shown))
    out += ('<control type="button" id="%d"><left>0</left><top>0</top><width>1920</width><height>1080</height><label></label><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>%s</control>' % (SCRIM, OK, OK, LEFT, RIGHT, _v(shown)))
    out += k.box(x, y, w, h, 'sl_r44.png', k.RAISED, 44, shown)
    out += _text(x + 44, y + 40, w - 88, 50, '[B]%s[/B]' % own('sl.sheet.title'), 'wd_tab', k.WHITE, shown)
    out += _words(x + 44, y + 104, w - 88, 92, own('sl.sheet.body'), 'wd_pe_bio', k.PALE, shown)
    by, half = y + h - 124, (w - 88 - 20) // 2
    out += k.box(x + 44, by, w - 88, 84, 'sl_sheet_pill.png', 'FF48484A', 42, done)
    out += _text(x + 44, by, w - 88, 84, '[B]OK[/B]', 'wd_s_label', k.WHITE, done, align='center')
    out += k.box(x + 44, by, half, 84, 'sl_sheet_pill.png', 'FF48484A', 42, replace) + k.box(x + 64 + half, by, half, 84, 'sl_sheet_pill.png', k.WHITE, 42, replace)
    out += _text(x + 44, by, half, 84, '[B]Keep it[/B]', 'wd_s_label', k.WHITE, replace, align='center')
    out += _text(x + 64 + half, by, half, 84, '[B]Replace[/B]', 'wd_s_label', k.BLACK, replace, align='center')
    out += k.button(OK, x + 44, by, w - 88, 84, 42, done)
    out += k.button(LEFT, x + 44, by, half, 84, 42, replace, right=RIGHT)
    out += k.button(RIGHT, x + 64 + half, by, half, 84, 42, replace, left=LEFT)
    return out


def xml():
    body = _text(172, 30, 1500, 108, 'Saved links', 'wd_v12_page', k.WHITE)
    body += _hero() + _where() + _error(514)
    body += ('<control type="group"><animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>%s</control>'
             % (ERROR_H, _set('sl.error'), _below(514)))
    body += _sheet()
    down = '<ondown condition="%s">%d</ondown><ondown>%d</ondown><onright>%d</onright>' % (_set('sl.main'), MAIN, DEVICE, DEVICE)
    return k.page('Saved links page', DEVICE, body, down)


def install(skin):
    return k.place(skin, {NAME: xml()}, PICTURES)
