"""Settings > Player > Test subtitles (owner-approved docs/design/settings-redesign-mockups.html, board J): portrait/IOSSubtitleTest.xml, a transparent window over the sample
video (so Kodi's own subtitle drawing shows through) with a Cancel at the top and, at the bottom, a sheet: one row of three tabs (Text: size, font, position, style; Colour: colour, opacity, border; Background), the
chosen tab's rows (a label, its value, a minus and a plus) and "Apply to all videos". subtitle_test.py fills it. Sizes in portrait units (2.687 per pt); every control at least 118."""
import status_ui as u

SHEET = 'IOSSubtitleTest.xml'
CANCEL, APPLY, PREVIEW = 9801, 9802, 9803
TAB, MINUS, PLUS = 9810, 9830, 9840        # + the tab or row number
TABS_MAX, ROWS_MAX = 3, 4
TAB_W = (313, 313, 314)                     # three equal tabs that exactly fill the row (972 units less two gaps of 16)
ROW_H = 150
HIT = 118
CIRCLE, GLYPH = 92, 52       # the round button and the symbol inside it


def page(p):
    W, S, M = p.WIDTH, p.SIDE, p.MEDIA
    w = W - 2 * S
    P = lambda k: '$INFO[Window().Property(%s)]' % k
    has = lambda k: u.has(k)
    hidden = has('hide')
    # The sheet is at the TOP and the video (Kodi draws the sample at the bottom of the screen, where subtitles are) fills the rest. "Preview" slides the sheet away
    # to see the whole screen (a Top of screen position is then visible); "Controls" brings it back.
    chips_y, rows_y = 190, 330
    sheet_h = rows_y + ROWS_MAX * ROW_H + 40 + 128 + 60
    bar = ('<control type="button" id="%d"><left>%d</left><top>36</top><width>300</width><height>118</height><label>Cancel</label><font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
           '<align>left</align><aligny>center</aligny><textoffsetx>0</textoffsetx><texturefocus /><texturenofocus /><ondown>%d</ondown><onright>%d</onright></control>' % (CANCEL, S, p.ACCENT, p.ACCENT, TAB, PREVIEW) +
           '<control type="group"><visible>%s</visible>%s</control>' % (u.neg(hidden), p.label(300, 36, W - 600, 118, 'Test subtitles', 'p_h3', p.WHITE, 'center', '<scroll>false</scroll>')) +
           '<control type="button" id="%d"><left>%d</left><top>36</top><width>300</width><height>118</height><label>$INFO[Window().Property(preview.label)]</label><font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
           '<align>right</align><aligny>center</aligny><textoffsetx>0</textoffsetx><texturefocus /><texturenofocus /><ondown>%d</ondown><onleft>%d</onleft></control>' % (PREVIEW, W - S - 300, p.ACCENT, p.ACCENT, TAB, CANCEL))
    chips = ''
    for n in range(TABS_MAX):
        k = 'tab.%d.' % n
        sel = has(k + 'on')   # subtitle_test.py sets tab.N.on on the chosen tab
        chips += ('<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>' % (TAB_W[n], HIT, has(k + 'label')) +
                  p.image(0, 11, TAB_W[n], 96, M + 'pill_96.png', p.SURFACE2, '<visible>!%s</visible>' % sel, border=48) +
                  p.image(0, 11, TAB_W[n], 96, M + 'pill_96.png', 'FFFFFFFF', '<visible>%s</visible>' % sel, border=48) +
                  p.label(0, 11, TAB_W[n], 96, P(k + 'label'), 'p_foot_b', 'FFE5E5EA', 'center', '<scroll>false</scroll><visible>!%s</visible>' % sel) +
                  p.label(0, 11, TAB_W[n], 96, P(k + 'label'), 'p_foot_b', 'FF000000', 'center', '<scroll>false</scroll><visible>%s</visible>' % sel) +
                  '<control type="button" id="%d"><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus /><onup>%d</onup><ondown>%d</ondown></control>' % (
                      TAB + n, TAB_W[n], HIT, CANCEL, MINUS) + '</control>')
    tabs = ('<control type="grouplist" id="9809"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>horizontal</orientation><itemgap>16</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords>%s</control>' % (S, chips_y, w, HIT, chips))
    card = ''
    for k in range(1, ROWS_MAX + 1):
        card += '<control type="group"><visible>String.IsEqual(Window().Property(rows),%d)</visible>%s</control>' % (k, p.surface(S, rows_y, w, k * ROW_H, 'group.png', p.SURFACE2, 70))
    rows = ''
    for n in range(ROWS_MAX):
        k = 'row.%d.' % n
        y = rows_y + n * ROW_H
        off = 'String.IsEqual(Window().Property(%soff),true)' % k
        minus_x, plus_x = S + w - 30 - 118 - 92, S + w - 30 - 92
        rows += ('<control type="group"><left>0</left><top>%d</top><visible>%s</visible>' % (y, has(k + 'label')) +
                 (p.image(S + 30, 0, w - 30, 2, M + 'white.png', p.SEP) if n else '') +
                 p.label(S + 30, 0, 330, ROW_H, P(k + 'label'), 'p_body', p.WHITE, 'left', '<scroll>false</scroll><visible>!%s</visible>' % off) +
                 p.label(S + 30, 0, 330, ROW_H, P(k + 'label'), 'p_body', 'A6EBEBF5', 'left', '<scroll>false</scroll><visible>%s</visible>' % off) +
                 p.image(S + 340, (ROW_H - 52) // 2, 52, 52, M + 'dot.png', P(k + 'swatch'), '<visible>%s</visible>' % has(k + 'swatch')) +
                 p.label(S + 340 + 70, 0, 250, ROW_H, P(k + 'value'), 'p_body', p.GREY, 'left', '<scroll>false</scroll><visible>%s</visible>' % has(k + 'swatch')) +
                 p.label(S + 340, 0, 320, ROW_H, P(k + 'value'), 'p_body', p.GREY, 'left', '<scroll>false</scroll><visible>%s</visible>' % u.neg(has(k + 'swatch'))) +
                 # every button is the same dark grey circle with its symbol drawn as an icon, exactly centred (a text glyph sat off-centre); an end of the range only dims the symbol.
                 # Numbers step with minus and plus; choices and colours (font, position, style, colour, background) switch with arrows.
                 ''.join(
                     p.image(x, (ROW_H - CIRCLE) // 2, CIRCLE, CIRCLE, M + 'pill_96.png', p.SURFACE, '', border=CIRCLE // 2) +
                     ''.join(p.icon(x + (CIRCLE - GLYPH) // 2, (ROW_H - GLYPH) // 2, GLYPH, icon, color, '<visible>%s + %s</visible>' % (on, shape))
                             for shape, icons in ((has(k + 'arrows'), ('chevron-left.png', 'chevron-right.png')), (u.neg(has(k + 'arrows')), ('minus.png', 'plus.png')))
                             for icon in (icons[0 if flag == 'dec' else 1],)
                             for on, color in ((has(k + flag), p.WHITE), (u.neg(has(k + flag)), p.DIM))) +
                     ''
                     for x, flag in ((minus_x, 'dec'), (plus_x, 'inc'))) +
                 '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus /><onup>%d</onup><onright>%d</onright></control>' % (
                     MINUS + n, minus_x - 13, (ROW_H - HIT) // 2, HIT, HIT, TAB if n == 0 else MINUS + n - 1, PLUS + n) +
                 '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus /><onup>%d</onup><onleft>%d</onleft></control>' % (
                     PLUS + n, plus_x - 13, (ROW_H - HIT) // 2, HIT, HIT, TAB if n == 0 else PLUS + n - 1, MINUS + n) + '</control>')
    apply_ = p.pill_button(APPLY, (W - 640) // 2, rows_y + ROWS_MAX * ROW_H + 40, 640, 128, 'Apply to all videos', [('', 'noop')], 'primary', '', '<onup>%d</onup>' % MINUS)
    sheet = ('<control type="group">'
             '<animation effect="slide" start="0,-%d" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>'
             '<animation effect="slide" start="0,0" end="0,-%d" time="240" tween="cubic" easing="out" condition="%s">Conditional</animation>' % (sheet_h, sheet_h + 80, hidden) +
             p.image(0, -240, W, sheet_h + 240, M + 'round.png', p.SURFACE, border=32) + tabs + card + rows + apply_ + '</control>')
    body = sheet + bar
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s subtitle test -->\n<window><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>\n') % (p.MARKER, TAB, body)


# --- the window the phone actually shows -------------------------------------------------------------------------------------------------
# The sample video turns the phone to landscape, and Kodi lays a window out from the folder of the moment it loads it: a portrait window was stretched across the wide screen (ovals for
# circles, rows spread out; owner log 0f810a5e, build 846). Like the other windows that sit over landscape playback (pages.play_on_tv) this one is written for Fuse's landscape 1920 x 1080
# canvas, in 1080i, with no portrait copy (portrait.VIDEO_ONLY, portrait.OWN_1080I). 1 unit is about 0.37 pt, so every control is at least 118 units. The panel is centred (<centerleft>)
# because the phone's landscape canvas is wider than 1920. Same control ids and properties as the portrait sketch above, so subtitle_test.py is unchanged.
PANEL_W = 1700
LROW = 118        # a tab, a button and a row of controls: 118 units is the 44 pt a finger needs
LCIRCLE, LGLYPH = 68, 38
COLS = 4
LONG = 9      # a value longer than this many letters is drawn one size smaller so it is never cut ("Screen bottom")


def landscape(p):
    """A wide, short panel (owner, 2026-11-30: "more side to side instead of down"): Cancel, the title and Preview on top; the three tabs with Apply on the right; then the chosen tab's
    settings side by side, each in its own card with its name above a minus (or left arrow), the value and a plus (or right arrow). About 45 % of the screen's height, so the video
    and its subtitles keep the rest."""
    M, ICONS = p.MEDIA, p.ICONS
    P = lambda k: '$INFO[Window().Property(%s)]' % k
    has = lambda k: '!String.IsEmpty(Window().Property(%s))' % k
    none = lambda k: 'String.IsEmpty(Window().Property(%s))' % k
    hidden = has('hide')
    WHITE, GREY, DIM, ACCENT, SURF, SURF2 = 'FFFFFFFF', 'FF8E8E93', '66EBEBF5', 'FF0A84FF', 'FF1C1C1E', 'FF2C2C2E'

    def img(x, y, w, h, tex, color=WHITE, extra='', border=''):
        return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s colordiffuse="%s">%s</texture>%s</control>'
                % (x, y, w, h, ' border="%s"' % border if border else '', color, tex, extra))

    def lab(x, y, w, h, text, font, color=WHITE, align='left', extra=''):
        return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
                '<align>%s</align><aligny>center</aligny><scroll>false</scroll><label>%s</label>%s</control>' % (x, y, w, h, font, color, align, text, extra))

    def btn(ident, x, y, w, h, nav='', label='', font='', color='', align='center'):
        style = ('<font>%s</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>%s</align><aligny>center</aligny><textoffsetx>20</textoffsetx>' % (font, color, color, align)) if font else ''
        return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>%s</label>%s<texturefocus /><texturenofocus />%s</control>'
                % (ident, x, y, w, h, label, style, nav))

    bar_y, tabs_y, strip_y = 20, 150, 292
    panel_h = strip_y + 44 + LROW + 34
    tab_w, apply_w = 300, 420
    # tabs (left) and Apply (right)
    top_row = ''
    for n in range(TABS_MAX):
        k = 'tab.%d.' % n
        sel = has(k + 'on')
        x = 40 + n * (tab_w + 14)
        nav = '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (CANCEL, MINUS, TAB + n - 1 if n else TAB, TAB + n + 1 if n < TABS_MAX - 1 else APPLY)
        top_row += ('<control type="group"><visible>%s</visible>' % has(k + 'label') +
                    img(x, tabs_y, tab_w, LROW, M + 'pill_96.png', SURF2, '<visible>!%s</visible>' % sel, border=48) +
                    img(x, tabs_y, tab_w, LROW, M + 'pill_96.png', WHITE, '<visible>%s</visible>' % sel, border=48) +
                    lab(x, tabs_y, tab_w, LROW, P(k + 'label'), 'font_head_bold', 'FFE5E5EA', 'center', '<visible>!%s</visible>' % sel) +
                    lab(x, tabs_y, tab_w, LROW, P(k + 'label'), 'font_head_bold', 'FF000000', 'center', '<visible>%s</visible>' % sel) +
                    btn(TAB + n, x, tabs_y, tab_w, LROW, nav) + '</control>')
    apply_x = PANEL_W - 40 - apply_w
    top_row += (img(apply_x, tabs_y, apply_w, LROW, M + 'pill_96.png', WHITE, '', border=48) + lab(apply_x, tabs_y, apply_w, LROW, 'Apply to all videos', 'font_head_bold', 'FF000000', 'center') +
                btn(APPLY, apply_x, tabs_y, apply_w, LROW, '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft>' % (PREVIEW, PLUS + COLS - 1, TAB + TABS_MAX - 1)))
    # the settings of the chosen tab, side by side
    cw = (PANEL_W - 80 - (COLS - 1) * 20) // COLS
    strip = ''
    for n in range(COLS):
        k = 'row.%d.' % n
        x0 = 40 + n * (cw + 20)
        off = 'String.IsEqual(Window().Property(%soff),true)' % k
        minus_x, plus_x = x0 + 12, x0 + cw - 12 - LCIRCLE
        cy = strip_y + 44
        circles = ''
        for x, flag in ((minus_x, 'dec'), (plus_x, 'inc')):
            circles += img(x, cy + (LROW - LCIRCLE) // 2, LCIRCLE, LCIRCLE, M + 'pill_96.png', SURF, '', border=LCIRCLE // 2)
            for shape, icons in ((has(k + 'arrows'), ('chevron-left.png', 'chevron-right.png')), (none(k + 'arrows'), ('minus.png', 'plus.png'))):
                icon = icons[0 if flag == 'dec' else 1]
                for on, color in ((has(k + flag), WHITE), (none(k + flag), DIM)):
                    circles += img(x + (LCIRCLE - LGLYPH) // 2, cy + (LROW - LGLYPH) // 2, LGLYPH, LGLYPH, ICONS + icon, color, '<visible>%s + %s</visible>' % (on, shape))
        left_n = (PLUS + n - 1) if n else TAB
        right_n = (MINUS + n + 1) if n < COLS - 1 else APPLY
        strip += ('<control type="group"><visible>%s</visible>' % has(k + 'label') +
                  img(x0, strip_y, cw, 44 + LROW + 14, M + 'row_only.png', SURF2, '', border=43) +
                  lab(x0 + 24, strip_y + 2, cw - 48, 44, P(k + 'label'), 'font_main', GREY, 'left', '<visible>!%s</visible>' % off) +
                  lab(x0 + 24, strip_y + 2, cw - 48, 44, P(k + 'label'), 'font_main', 'A68E8E93', 'left', '<visible>%s</visible>' % off) +
                  img(x0 + 24 + LCIRCLE + 8, cy + (LROW - 30) // 2, 30, 30, M + 'dot.png', P(k + 'swatch'), '<visible>%s</visible>' % has(k + 'swatch')) +
                  lab(x0 + 24 + LCIRCLE + 8 + 40, cy, cw - 2 * (LCIRCLE + 32) - 40, LROW, P(k + 'value'), 'font_head_bold', WHITE, 'left', '<visible>%s</visible>' % has(k + 'swatch')) +
                  lab(x0 + LCIRCLE + 16, cy, cw - 2 * (LCIRCLE + 16), LROW, P(k + 'value'), 'font_head_bold', WHITE, 'center', '<visible>%s + %s</visible>' % (none(k + 'swatch'), none(k + 'long'))) +
                  lab(x0 + LCIRCLE + 16, cy, cw - 2 * (LCIRCLE + 16), LROW, P(k + 'value'), 'font_main_bold', WHITE, 'center', '<visible>%s + %s</visible>' % (none(k + 'swatch'), has(k + 'long'))) + circles +
                  btn(MINUS + n, minus_x - (LROW - LCIRCLE) // 2, cy, LROW, LROW, '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright>' % (TAB, left_n if n else TAB, PLUS + n)) +
                  btn(PLUS + n, plus_x - (LROW - LCIRCLE) // 2, cy, LROW, LROW, '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright>' % (APPLY if n == COLS - 1 else TAB, MINUS + n, right_n)) + '</control>')
    bar = (btn(CANCEL, 20, bar_y, 260, LROW, '<ondown>%d</ondown><onright>%d</onright>' % (TAB, PREVIEW), 'Cancel', 'font_huge', ACCENT, 'left') +
           '<control type="group"><visible>%s</visible>%s</control>' % (none('hide'), lab(300, bar_y, PANEL_W - 600, LROW, 'Test subtitles', 'font_huge_bold', WHITE, 'center')) +
           btn(PREVIEW, PANEL_W - 280, bar_y, 260, LROW, '<ondown>%d</ondown><onleft>%d</onleft>' % (APPLY, CANCEL), P('preview.label'), 'font_huge', ACCENT, 'right'))
    slide = ('<animation effect="slide" start="0,-%d" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>'
             '<animation effect="slide" start="0,0" end="0,-%d" time="240" tween="cubic" easing="out" condition="%s">Conditional</animation>') % (panel_h, panel_h + 80, hidden)
    sheet = '<control type="group">' + slide + img(0, -80, PANEL_W, panel_h + 80, M + 'round.png', SURF, border=32) + top_row + strip + '</control>'
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: subtitle test sheet (navigation.patch_skin leaves this marker alone) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>'
            '<control type="group"><centerleft>50%%</centerleft><top>0</top><width>%d</width><height>%d</height>%s%s</control></controls></window>\n') % (TAB, PANEL_W, panel_h, sheet, bar)


def files(p):
    return {'1080i/' + SHEET: landscape(p).encode()}
