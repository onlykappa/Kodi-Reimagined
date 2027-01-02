"""portrait/IOSProvidersPage.xml: the Providers pages on a phone (boards v1.5/mobile-01 and mobile-05). The screens, their words and every press are the Windows window's
(providers_view.py, providers_clean.py); only this layout is the phone's: the card on top, the list under it, "view all links" with the list alone.
Control ids and properties are the Windows page's, with one more list: 64, the list without a card (shape "bare")."""
import base64

from providers_phone_icons import ICONS

WINDOW = 'IOSProvidersPage.xml'
Y0, HEAD, MENU_ROW, BUTTON, ROW, FIVE_ROW = 200, 210, 116, 128, 150, 130
SHORT_ZOOM = 94        # per cent, on a home-button phone: its screen is 170 units shorter, and the two tiles and "view all links" ended below it
FULL_ZOOM = 94         # the same for the first page when its card has five rows and Saved links stands under the tiles
ROWS = {'home': 4, 'full': 5, 'three': 3, 'five': 5, 'bare': 11}
LISTS = {'home': 60, 'full': 61, 'three': 62, 'five': 63, 'bare': 64}
COLOUR = {'g': 'FF30D158', 'y': 'FFFFD60A', 'r': 'FFFF453A', 'bl': 'FF64B5FF', 'gy': 'FFA1A1A6'}
FADE = {'g': 'FF122A1A', 'y': 'FF2C2812', 'r': 'FF341A19', 'bl': 'FF11253C', 'gy': 'FF1C1C1E'}
TILE = {'g': 'FF12421F', 'y': 'FF453D06', 'r': 'FF4D1C19', 'bl': 'FF0A3A70', 'gy': 'FF3A3A3C'}
CARD, RAISED, PICKED, LINE, GREY, WHITE, BLACK = 'FF1C1C1E', 'FF2C2C2E', 'FF48484A', 'FF3A3A3C', 'FF8E8E93', 'FFFFFFFF', 'FF000000'
ICON_NAMES = ('shield', 'no', 'spin', 'arrows', 'film', 'ball', 'tv', 'link', 'clock', 'wrench', 'bolt')


NOT_LAST = 'String.IsEmpty(ListItem.Property(last))'     # no dividing line under a card's last row (providers_clean marks it)


def textures():
    """{file name: bytes} of the line icons (providers_phone_icons.py)."""
    return {'pv_i_%s.png' % name: base64.b64decode(ICONS[name]) for name in ICON_NAMES}


def _prop(name):
    return '$INFO[Window().Property(%s)]' % name


def _has(name):
    return '!String.IsEmpty(Window().Property(%s))' % name


def _is(name, value):
    return 'String.IsEqual(Window().Property(%s),%s)' % (name, value)


def _see(condition):
    return '<visible>%s</visible>' % condition if condition else ''


def page(p):
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    ix, iw = x + 40, w - 80
    menu_top = Y0 + HEAD
    button_y = menu_top + 4 * MENU_ROW + 20
    bottom = button_y + BUTTON + 36      # the card with four menu rows and a button; the rest of the page is placed for this one and slides
    pic = lambda px, py, pw, ph, name, colour, cond='', border=0: p.image(px, py, pw, ph, p.MEDIA + name, colour, _see(cond), border=border or '')
    text = lambda px, py, pw, ph, value, font, colour, align='left', cond='': p.label(px, py, pw, ph, value, font, colour, align, '<scroll>false</scroll>' + _see(cond))
    wrap = lambda px, py, pw, ph, value, font, colour, cond='': ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font>'
                                                                  '<textcolor>%s</textcolor><label>%s</label>%s</control>' % (px, py, pw, ph, font, colour, value, _see(cond)))
    button = lambda ident, px, py, pw, ph: ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
                                            '<texturefocus border="44" colordiffuse="1FFFFFFF">%shl.png</texturefocus><texturenofocus /></control>' % (ident, px, py, pw, ph, p.MEDIA))
    press = lambda focused, pw, ph: pic(0, 0, pw, ph, 'hl.png', '1FFFFFFF', '', 44) if focused else ''

    def listing(ident, top, height, layout):
        rows = ROWS[[k for k, v in LISTS.items() if v == ident][0]]
        return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
                '<scrolltime tween="cubic" easing="out">200</scrolltime><itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout></control>'
                % (ident, x, top, w, rows * height, height, w, layout(False), height, w, layout(True)) +
                pic(x, top + rows * height - 2, w, 2, 'white.png', p.BG))     # a long list's lowest row in view keeps its line inside the card

    def group_behind(ident, top, height, most, cond):
        out = '<control type="group">%s' % _see(cond)
        for n in range(1, most + 1):
            count = 'Integer.IsGreaterOrEqual(Container(%d).NumItems,%d)' % (ident, n) if n == most else 'Integer.IsEqual(Container(%d).NumItems,%d)' % (ident, n)
            out += pic(x, top, w, n * height, 'card43.png', CARD, count, 43)
        return out + '</control>'

    def row(height):
        def layout(focused):
            out = press(focused, w, height)
            out += ''.join(pic(36, height // 2 - 12, 24, 24, 'avatar.png', colour, 'String.IsEqual(ListItem.Property(tone),%s)' % tone)
                           for tone, colour in COLOUR.items() if tone != 'gy')
            out += (text(90, 12, w - 380, 66, '$INFO[ListItem.Label]', 'p_row', WHITE) +
                    text(90, height - 66, w - 190, 50, '$INFO[ListItem.Label2]', 'p_foot', GREY, cond='String.IsEmpty(ListItem.Property(word))') +
                    text(90, height - 66, w - 322, 50, '$INFO[ListItem.Label2]', 'p_foot', GREY, cond='!String.IsEmpty(ListItem.Property(word))') +
                    pic(36, height - 2, w - 36, 2, 'white.png', LINE, NOT_LAST))
            # Kodi parts two labels that meet at the middle of their boxes: the word's box is wide and the grey line's short, so the line is cut there and not the word
            out += ''.join(text(w - 500, height // 2 - 33, 430, 66, '$INFO[ListItem.Property(word)]', 'p_foot_b', colour, 'right', 'String.IsEqual(ListItem.Property(tone),%s)' % tone)
                           for tone, colour in COLOUR.items())
            return out + p.icon(w - 56, height // 2 - 17, 34, 'chevron-right.png', 'FF636366')
        return layout

    def home_row(focused):
        blue = 'String.IsEqual(ListItem.Property(tint),bl)'
        icon = lambda colour, cond: p.image(56, 48, 54, 54, p.MEDIA + 'pv_i_$INFO[ListItem.Property(icon)].png', colour, _see(cond), aspect='>keep')
        return (press(focused, w, ROW) + pic(36, 30, 94, 94, 'tile100.png', TILE['bl'], blue) + pic(36, 30, 94, 94, 'tile100.png', TILE['gy'], '!' + blue) +
                icon(COLOUR['bl'], blue) + icon(COLOUR['gy'], '!' + blue) +
                text(164, 14, w - 250, 66, '$INFO[ListItem.Label]', 'p_row', WHITE) + text(164, ROW - 66, w - 250, 50, '$INFO[ListItem.Label2]', 'p_foot', GREY) +
                pic(36, ROW - 2, w - 36, 2, 'white.png', LINE, NOT_LAST) + p.icon(w - 56, ROW // 2 - 17, 34, 'chevron-right.png', 'FF636366'))

    def menu_row(focused):
        h = MENU_ROW
        return (pic(0, 0, iw, h, 'card43.png', PICKED, 'String.IsEqual(ListItem.Property(word),1)', 43) + press(focused, iw, h) +
                ''.join(pic(32, h // 2 - 12, 24, 24, 'avatar.png', colour, 'String.IsEqual(ListItem.Property(tone),%s)' % tone) for tone, colour in COLOUR.items() if tone != 'gy') +
                text(82, 0, iw - 320, h, '$INFO[ListItem.Label]', 'p_row', WHITE, cond='!String.IsEmpty(ListItem.Property(tone))') +
                text(32, 0, iw - 270, h, '$INFO[ListItem.Label]', 'p_row', WHITE, cond='String.IsEmpty(ListItem.Property(tone))') +
                text(iw - 250, 0, 180, h, '$INFO[ListItem.Label2]', 'p_row', WHITE, 'right') +
                pic(0, h - 2, iw, 2, 'white.png', LINE, NOT_LAST) + p.icon(iw - 50, h // 2 - 15, 30, 'chevron-right.png', 'FF636366'))

    # ---- the card ----
    card = '<control type="group">%s' % _see('!' + _is('shape', 'bare'))
    for n in range(6):
        for with_button in (True, False):
            height = HEAD + n * MENU_ROW + (20 + BUTTON if with_button else 0) + 36
            shown = 'Integer.IsEqual(Container(50).NumItems,%d) + %s%s' % (n, '' if with_button else '!', _has('button'))
            for tone, fade in FADE.items():
                card += pic(x, Y0, w, height, 'card43.png', fade, shown + ' + ' + _is('tone', tone), 43)
    for tone, colour in COLOUR.items():
        card += pic(ix, Y0 + 40, 130, 130, 'tile100.png', TILE[tone], _is('tone', tone))
        card += p.image(ix + 28, Y0 + 68, 74, 74, p.MEDIA + 'pv_i_%s.png' % _prop('icon'), colour, _see(_is('tone', tone)), aspect='>keep')
    card += (text(ix + 160, Y0 + 36, iw - 160, 70, _prop('head'), 'p_h2', WHITE, cond='!' + _has('tall')) +
             wrap(ix + 160, Y0 + 24, iw - 160, 92, _prop('head'), 'p_foot_b', WHITE, _has('tall')) +
             wrap(ix + 160, Y0 + 106, iw - 160, 98, _prop('sub'), 'p_foot', GREY))
    card += pic(ix, Y0 + HEAD - 14, iw, 8, 'white.png', RAISED, _has('bar'))
    for n in range(1, 11):
        card += pic(ix, Y0 + HEAD - 14, iw * n // 10, 8, 'white.png', 'FF4EA1FF', _is('bar', str(n)))
    for n in range(1, 6):
        card += pic(ix, menu_top, iw, n * MENU_ROW, 'card43.png', RAISED, 'Integer.IsEqual(Container(50).NumItems,%d)' % n, 43)
    card += ('<control type="list" id="50"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
             '<itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout></control>'
             % (ix, menu_top, iw, 5 * MENU_ROW, MENU_ROW, iw, menu_row(False), MENU_ROW, iw, menu_row(True)))
    moves = ''.join('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="Integer.IsEqual(Container(50).NumItems,%d)">Conditional</animation>'
                    % ((n - 4) * MENU_ROW, n) for n in (0, 1, 2, 3, 5))
    card += ('<control type="group">%s%s' % (_see(_has('button')), moves) + pic(ix, button_y, iw, BUTTON, 'pill_%d.png' % BUTTON, WHITE, '', BUTTON // 2) +
             text(ix, button_y, iw, BUTTON, _prop('button'), 'p_btn', BLACK, 'center') + button(71, ix, button_y, iw, BUTTON) + '</control>')
    card += '</control>'

    # ---- under the card: placed for four menu rows and a button, moved up or down for the rest ----
    moves += '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="!%s">Conditional</animation>' % (-(BUTTON + 20), _has('button'))
    cap_y = bottom + 20
    top = cap_y + 70
    under = '<control type="group">%s%s' % (_see('!' + _is('shape', 'bare')), moves)
    under += text(x + 40, cap_y, w - 80, 60, _prop('cap'), 'p_foot_b', GREY, cond='!' + _is('shape', 'home'))
    # the home rows, then the two link tiles
    under += '<control type="group">%s' % _see(_is('shape', 'home'))
    under += group_behind(60, cap_y, ROW, 4, '') + listing(60, cap_y, ROW, home_row)
    tile_y, tile_w = cap_y + 4 * ROW + 24, (w - 24) // 2
    for i, icon in enumerate(('link', 'clock')):
        tx = x + i * (tile_w + 24)
        under += (pic(tx, tile_y, tile_w, 160, 'card43.png', CARD, '', 43) +
                  p.image(tx + 36, tile_y + 34, 46, 46, p.MEDIA + 'pv_i_%s.png' % icon, COLOUR['g' if i == 0 else 'gy'], aspect='>keep') +
                  text(tx + 100, tile_y + 20, tile_w - 120, 70, _prop('tile.%d.n' % (i + 1)), 'p_h2', WHITE) +
                  text(tx + 36, tile_y + 98, tile_w - 56, 46, _prop('tile.%d.label' % (i + 1)), 'p_foot', GREY) + button(72 + i, tx, tile_y, tile_w, 160))
    # Saved links, the third card (board v1.5/mobile-19), across the page
    third = tile_y + 160 + 24
    under += ('<control type="group">%s' % _see(_has('tile.3.n')) + pic(x, third, w, 140, 'card43.png', CARD, '', 43) + pic(x + 36, third + 23, 94, 94, 'tile100.png', TILE['bl']) +
              p.image(x + 56, third + 43, 54, 54, p.MEDIA + 'pv_i_link.png', COLOUR['bl'], aspect='>keep') + text(x + 164, third + 10, w - 250, 66, _prop('tile.3.n'), 'p_row', WHITE) +
              text(x + 164, third + 78, w - 250, 50, _prop('tile.3.label'), 'p_foot', GREY) + p.icon(x + w - 56, third + 53, 34, 'chevron-right.png', 'FF636366') +
              button(77, x, third, w, 140) + '</control>')
    under += '</control>'
    for shape, ident, height in (('full', 61, ROW), ('three', 62, ROW), ('five', 63, FIVE_ROW)):
        under += ('<control type="group">%s' % _see(_is('shape', shape)) + group_behind(ident, top, height, ROWS[shape], _has('items')) +
                  listing(ident, top, height, row(height)) + '</control>')
        if shape == 'full':
            continue
        view_y = top + ROWS[shape] * height + 16
        view = 70 if shape == 'three' else 74
        under += ('<control type="group">%s' % _see('%s + %s' % (_is('shape', shape), _has('view'))) +
                  pic(x, view_y, w, 112, 'pill_112.png', RAISED, '', 56) + text(x, view_y, w, 112, _prop('view'), 'p_btn', WHITE, 'center') +
                  button(view, x, view_y, w, 112) + '</control>')
    facts_y = top + 3 * ROW + 136      # three facts end above the foot of a home-button phone's screen (1920); the fourth is never used with the links button
    under += '<control type="group">%s' % _see('%s + %s' % (_is('shape', 'three'), _has('facts')))
    for n in range(1, 5):
        last = _has('fact.%d.label' % n) + ('' if n == 4 else ' + String.IsEmpty(Window().Property(fact.%d.label))' % (n + 1))
        under += pic(x, facts_y, w, n * 56 + 24, 'card43.png', CARD, last, 43)
    for n in range(1, 5):
        fy = facts_y + 12 + (n - 1) * 56
        under += (text(x + 40, fy, 330, 56, _prop('fact.%d.label' % n), 'p_foot', GREY) + text(x + 380, fy, w - 420, 56, _prop('fact.%d.value' % n), 'p_foot_b', WHITE))
    under += '</control>'
    under += wrap(x + 40, top, w - 80, 300, _prop('note'), 'p_sub', GREY, '!' + _has('items'))
    under += '</control>'

    # ---- the list alone ----
    bare = ('<control type="group">%s' % _see(_is('shape', 'bare')) + text(x + 40, Y0, w - 80, 60, _prop('cap'), 'p_foot_b', GREY) +
            group_behind(64, Y0 + 70, ROW, ROWS['bare'], _has('items')) + listing(64, Y0 + 70, ROW, row(ROW)) +
            wrap(x + 40, Y0 + 90, w - 80, 300, _prop('note'), 'p_sub', GREY, '!' + _has('items')) + '</control>')

    head = (p.image(0, 0, p.WIDTH, 190, p.MEDIA + 'white.png', p.BG) + text(x + 120, 36, w - 120, 108, _prop('title'), 'p_title', WHITE) +
            p.nav_button(9001, x, 36, 'chevron-left.png', [('', 'noop')]))
    smaller = '<animation effect="zoom" start="100" end="%d" center="%d,%d" time="0" condition="String.IsEqual(Skin.AspectRatio,9:16)">Conditional</animation>' % (SHORT_ZOOM, p.WIDTH // 2, Y0)
    # five rows in the card and Saved links as a third card under the two tiles: together a little higher than any phone's screen
    smaller += ('<animation effect="zoom" start="100" end="%d" center="%d,%d" time="0" condition="%s + %s + Integer.IsEqual(Container(50).NumItems,5)">Conditional</animation>'
                % (FULL_ZOOM, p.WIDTH // 2, Y0, _is('shape', 'home'), _has('tile.3.n')))
    body = p.backdrop() + '<control type="group">' + smaller + card + under + '</control>' + bare + head
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">50</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>\n') % (p.MARKER, body)
