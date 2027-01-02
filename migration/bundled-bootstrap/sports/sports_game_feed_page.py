"""The tabs and the rows under them on the game page (owner mockups 2026-11-28; the rows are sports_game_feed.py's slots).

Three plain text tabs (Stats, Play-By-Play, Standings: no pills, the shown one white and underlined), then SLOTS slots, each a group of one fixed height per form. A slot
draws by its `feed.N.form` property; the page's script fills the properties (sports_game.py). A player's picture is a circle cut from the photo, a team's a logo, and
a picture the phone does not have yet draws nothing. Coordinates are portrait units (1080 wide), as the rest of the game page."""
import status_ui as u
import sports_game_feed as feed

TAB_IDS = {'stats': 9021, 'plays': 9022, 'standings': 9023}
QTR_IDS = {'Q1': 9031, 'Q2': 9032, 'Q3': 9033, 'Q4': 9034, 'OT': 9035}   # the Play-By-Play's quarter pills
QTR_H = 130
BAR_BASE = 52000
SLOTS = feed.SLOTS
HEIGHTS = {'title': 118, 'head': 84, 'ohead': 84, 'row': 112, 'status': 112, 'leader': 126, 'sched': 126, 'driver': 126, 'cond': 140, 'stat': 150, 'odds': 140, 'play': 126, 'plays': 172, 'drive': 124, 'note': 90, 'ginfo': 126, 'info': 112,
           'empty': 300, 'gap': 40}
CARDED = ('title', 'head', 'ohead', 'row', 'status', 'leader', 'sched', 'driver', 'cond', 'stat', 'odds', 'play', 'plays', 'drive', 'note', 'empty')
ICON = {'clock': 'clock-regular.png', 'tv': 'desktop.png', 'weather': 'cloud-sun.png', 'person': 'flag.png', 'pin': 'location-dot.png'}
PHOTO = 66
COL = 72     # width of one figure column (seven fit right of the name)


MAP_H = 880
MAP_CARS, MAP_CAR_ID = 24, 53000     # the cars are controls the script moves (sports_game.update_map)
SIDE = 54                            # portrait.SIDE: the card's left edge (the script cannot import the skin generator)
MAP_X, MAP_Y, DOT = 46, 112, 36      # the picture's place in the card (skin units) and a car's dot


def map_card(p):
    """The live map of the cars (sports_f1_map): a card above the tabs while a session is on. `map.image` is the track, drawn once; each car is a dot in its team colour with
    its letters over it, a control the page's script moves."""
    assert p.SIDE == SIDE
    S, W = p.SIDE, 972
    out = u.card(p, S, 0, W, MAP_H - 30)
    out += u.text(p, S, 8, W, 100, 'Live Map  [COLOR FFFF453A]LIVE[/COLOR]', 'p_h3', p.WHITE, 'center')
    out += p.image(S + MAP_X, MAP_Y, 880, 660, u.P('map.image'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has('map.image'))
    for n in range(MAP_CARS):
        key = 'map.%d.' % n
        dot = p.image(0, 0, DOT, DOT, p.MEDIA + 'avatar_s.png', 'FF000000') + p.image(3, 3, DOT - 6, DOT - 6, p.MEDIA + 'avatar_s.png', u.P(key + 'color'))
        dot += u.text(p, -30, -34, DOT + 60, 34, u.P(key + 'code'), 'p_cap', p.WHITE, 'center')
        out += ('<control type="group" id="%d"><left>-200</left><top>-200</top><width>%d</width><height>%d</height><visible>%s</visible>%s</control>'
                % (MAP_CAR_ID + n, DOT, DOT, u.has(key + 'code'), dot))
    out += u.text(p, S + 40, 770, 600, 70, u.P('map.sub'), 'p_cap', p.GREY)
    out += u.text(p, S + W - 440, 770, 400, 70, u.P('map.count'), 'p_cap', p.GREY, 'right')
    return u.group(p, MAP_H, out, u.has('map.on'))


def tabs(p):
    """The tab row: three equal buttons, the shown one white with an underline, the others grey."""
    w, out = p.WIDTH // 3, ''
    for n, (key, ident) in enumerate(TAB_IDS.items()):
        x = n * w
        on = 'String.IsEqual(Window().Property(tab),%s)' % key
        out += u.text(p, x, 0, w, 112, u.P('tablabel.' + key), 'p_foot_b', p.WHITE, 'center').replace('</control>', '<visible>%s</visible></control>' % on)
        out += u.text(p, x, 0, w, 112, u.P('tablabel.' + key), 'p_foot_b', p.GREY, 'center').replace('</control>', '<visible>!%s</visible></control>' % on)
        out += p.image(x + w // 2 - 80, 106, 160, 6, p.MEDIA + 'white.png', p.WHITE, '<visible>%s</visible>' % on, border='')
        tap = u.tap(p, ident, x, 0, w, 118)
        tap = tap.replace('<texturefocus colordiffuse="14FFFFFF">%swhite.png</texturefocus>' % p.MEDIA, '<texturefocus />')   # no grey box behind a tapped tab (owner, build 810)
        out += tap.replace('<texturenofocus />', '<texturenofocus /><onclick>SetProperty(tab,%s)</onclick>' % key)   # the skin sets the tab; the script follows (sports_game.draw_feed)
    out += p.image(0, 116, p.WIDTH, 2, p.MEDIA + 'white.png', p.SEP)
    return out


def quarters(p):
    """The Play-By-Play's quarter pills (owner, 2026-11-29: "a way to select a quarter"): Q1 to Q4 and OT, the ones with plays, the chosen one filled white.
    The script writes qtr.N.label (N is the pill's position) and qtr.N.sel; a pill is a button the script follows on focus as well as on click, as the tabs are."""
    n_pills, gap = len(QTR_IDS), 16
    w = (972 - gap * (n_pills - 1)) // n_pills
    out = ''
    for n, (key, ident) in enumerate(QTR_IDS.items()):
        x = p.SIDE + n * (w + gap)
        label = 'qtr.%d.' % n
        have = u.has(label + 'label')
        sel = 'String.IsEqual(Window().Property(%ssel),1)' % label
        out += p.image(x, 26, w, 78, p.MEDIA + 'pill_96.png', p.WHITE, '<visible>%s + %s</visible>' % (have, sel), border=39)
        out += p.image(x, 26, w, 78, p.MEDIA + 'pill_96.png', 'FF2C2C2E', '<visible>%s + !%s</visible>' % (have, sel), border=39)
        out += u.text(p, x, 26, w, 78, u.P(label + 'label'), 'p_foot_b', 'FF000000', 'center').replace('</control>', '<visible>%s</visible></control>' % sel)
        out += u.text(p, x, 26, w, 78, u.P(label + 'label'), 'p_foot_b', p.WHITE, 'center').replace('</control>', '<visible>!%s</visible></control>' % sel)
        tap = u.tap(p, ident, x, 6, w, 118).replace('<texturefocus colordiffuse="14FFFFFF">%swhite.png</texturefocus>' % p.MEDIA, '<texturefocus />')
        out += tap.replace('</control>', '<visible>%s</visible></control>' % have)
    return out


def slot(p, n):
    key = 'feed.%d.' % n
    prop = lambda name: u.P(key + name)
    S, W = p.SIDE, 972
    L, R = S + 30, S + W - 30
    out = ''
    form_prop = lambda f: 'String.IsEqual(Window().Property(%sform),%s)' % (key, f)

    def figures(h, font='p_cap', color=None, y=0, height=None):
        b = ''
        for i in range(1, feed.CELLS + 1):
            x = R - (feed.CELLS - i + 1) * COL
            b += u.text(p, x, y, COL, height or h, prop('c%d' % i), font, color or p.WHITE, 'right')
        return b

    def picture(h, x=None):
        x = L if x is None else x
        has_img, photo = u.has(key + 'img'), 'String.IsEqual(Window().Property(%sik),photo)' % key
        b = p.image(x, (h - PHOTO) // 2, PHOTO, PHOTO, prop('img'), p.WHITE, '<visible>%s + %s</visible>' % (has_img, photo), ' aligny="top">scale', p.MEDIA + 'avatar_s.png', background=True)
        b += p.image(x, (h - PHOTO) // 2, PHOTO, PHOTO, prop('img'), p.WHITE, '<visible>%s + !%s</visible>' % (has_img, photo), '>keep', background=True)
        return b

    def name(h, width_with_img, width_plain, font='p_foot_b'):
        left = L + PHOTO + 22
        a = u.text(p, left, 0, width_with_img, h, prop('t1'), font, p.WHITE).replace('</control>', '<visible>%s</visible></control>' % u.has(key + 'img'))
        b = u.text(p, L, 0, width_plain, h, prop('t1'), font, p.WHITE).replace('</control>', '<visible>%s</visible></control>' % u.neg(u.has(key + 'img')))
        return a + b

    for f, h in HEIGHTS.items():
        b = u.row_back(p, key, W, h) if f in CARDED else ''
        if f == 'title':
            b += u.text(p, S, 0, W, h, prop('t1'), 'p_h3', p.WHITE, 'center')
            b += p.image(L, (h - 56) // 2, 56, 56, prop('img'), p.WHITE, '<visible>%s</visible>' % u.has(key + 'img'), '>keep', background=True)
        elif f in ('head', 'ohead'):
            b += u.text(p, L, 0, 360, h, prop('t1'), 'p_cap', p.GREY)
            if f == 'head':
                b += figures(h, 'p_cap', p.GREY)
                b += u.text(p, R - 360, 0, 360, h, prop('r'), 'p_cap', p.GREY, 'right')   # a legend's second team (the figures are narrow columns)
            else:
                for cx, c in ((330, 'c5'), (610, 'c6'), (860, 'c7')):
                    b += u.text(p, cx - 110, 0, 220, h, prop(c), 'p_cap', p.GREY, 'center')
        elif f == 'row':
            b += p.image(S, 0, W, h, p.MEDIA + 'white.png', '14FFFFFF', '<visible>%s</visible>' % u.has(key + 'hi'))
            b += picture(h)
            avail = R - feed.CELLS * COL
            b += name(h, avail - (L + PHOTO + 22) - 8, avail - L - 8, 'p_foot')
            b += figures(h, 'p_cap')
        elif f == 'status':
            b += picture(h)
            b += name(h, 520, 520, 'p_foot')
            x = L + PHOTO + 22 + 520 + 14      # where the name's box ends: the two never share a place
            b += u.text(p, x, 0, R - x, h, prop('r'), 'p_foot', p.WHITE, 'right')
        elif f == 'leader':
            b += picture(h)
            x = L + PHOTO + 22
            b += u.text(p, x, 14, R - x, 50, prop('t1'), 'p_foot', p.WHITE)
            b += u.text(p, x, 66, R - x, 44, prop('t2'), 'p_cap', p.WHITE)
        elif f == 'sched':
            b += u.text(p, L, 20, 420, 50, prop('t1'), 'p_foot_b', p.WHITE)
            b += u.text(p, L, 70, 420, 44, prop('t2'), 'p_cap', p.GREY)
            b += u.text(p, R - 420, 20, 420, 50, prop('r'), 'p_foot_b', p.WHITE, 'right')
            b += u.text(p, R - 420, 70, 420, 44, prop('c1'), 'p_cap', p.GREY, 'right')
        elif f == 'driver':
            b += u.text(p, L, 0, 56, h, prop('c1'), 'p_foot', p.GREY)
            b += p.image(L + 60, (h - PHOTO) // 2, PHOTO, PHOTO, prop('img'), p.WHITE, '<visible>%s</visible>' % u.has(key + 'img'), ' aligny="top">scale', p.MEDIA + 'avatar_s.png', background=True)
            left = L + 60 + PHOTO + 22
            nm = lambda x: u.text(p, x, 14, 400, 50, prop('t1'), 'p_foot_b', p.WHITE)
            b += nm(left).replace('</control>', '<visible>%s</visible></control>' % u.has(key + 'img'))
            b += nm(L + 60).replace('</control>', '<visible>%s</visible></control>' % u.neg(u.has(key + 'img')))
            b += u.text(p, left, 64, 400, 44, prop('t2'), 'p_cap', p.GREY).replace('</control>', '<visible>%s</visible></control>' % u.has(key + 'img'))
            b += u.text(p, L + 60, 64, 400, 44, prop('t2'), 'p_cap', p.GREY).replace('</control>', '<visible>%s</visible></control>' % u.neg(u.has(key + 'img')))
            b += u.text(p, R - 270, 0, 70, h, prop('c2'), 'p_foot_b', p.WHITE, 'center')
            b += u.text(p, R - 190, 0, 190, h, prop('c3'), 'p_foot', p.WHITE, 'right')
        elif f == 'cond':
            for i, cx in enumerate((L + 110, (L + R) // 2, R - 110)):
                b += u.text(p, cx - 150, 14, 300, 50, prop('c%d' % (i + 1)), 'p_cap', p.GREY, 'center')
                b += u.text(p, cx - 150, 66, 300, 54, prop('c%d' % (i + 4)), 'p_foot', p.WHITE, 'center')
        elif f == 'stat':
            b += u.text(p, L, 18, 300, 62, prop('c1'), 'p_h2', p.WHITE)
            b += u.text(p, R - 300, 18, 300, 62, prop('c2'), 'p_h2', p.WHITE, 'right')
            b += u.text(p, S + 200, 18, W - 400, 62, prop('t1'), 'p_foot', p.GREY, 'center')
            b += ('<control type="progress" id="%d"><left>%d</left><top>98</top><width>%d</width><height>14</height>'
                  '<texturebg border="7" colordiffuse="%s">%swhite.png</texturebg><lefttexture /><midtexture border="7" colordiffuse="%s">%swhite.png</midtexture>'
                  '<righttexture /><overlaytexture /></control>') % (BAR_BASE + n, L, W - 60, prop('cb'), p.MEDIA, prop('ca'), p.MEDIA)
        elif f == 'odds':
            b += u.text(p, L, 0, 200, h, prop('t1'), 'p_foot_b', p.WHITE)
            for cx, c, font in ((330, 'c5', 'p_foot'), (610, 'c6', 'p_foot'), (860, 'c7', 'p_foot_b')):
                b += p.label(cx - 110, 0, 220, h, prop(c), font, p.WHITE, 'center', '<scroll>false</scroll>')
        elif f in ('play', 'plays'):
            b += u.text(p, L, 18, 200, 46, prop('c1'), 'p_foot_b', p.ACCENT)
            b += u.text(p, L, 64, 200, 44, prop('c2'), 'p_cap', p.GREY)
            b += p.textbox(S + 260, 16, W - 290, 92, prop('t1'), 'p_foot', p.WHITE)
            if f == 'plays':
                b += u.text(p, S + 260, 114, W - 290, 44, prop('t2'), 'p_cap', p.GREY)
        elif f == 'drive':
            b += p.image(S, 0, W, h, p.MEDIA + 'white.png', '14FFFFFF', '<visible>%s</visible>' % u.has(key + 'hi'))
            b += picture(h)
            b += u.text(p, L + PHOTO + 22, 14, 420, 52, prop('t1'), 'p_foot_b', p.WHITE)
            b += u.text(p, L + PHOTO + 22, 64, 420, 44, prop('t2'), 'p_cap', p.GREY)
            b += u.text(p, S + 400, 0, W - 430, h, prop('c1'), 'p_cap', p.GREY, 'right')
        elif f == 'note':
            b += u.text(p, L, 0, W - 60, h, prop('t1'), 'p_cap', p.GREY)
        elif f == 'ginfo':
            b += u.text(p, S, 20, W, 84, prop('t1'), 'p_h3', p.WHITE, 'center')
        elif f == 'info':
            for glyph, icon in ICON.items():
                b += p.icon(S + 6, (h - 44) // 2, 44, icon, p.WHITE, '<visible>String.IsEqual(Window().Property(%sglyph),%s)</visible>' % (key, glyph))
            b += p.label(S + 80, 0, W - 90, h, prop('t1'), 'p_foot', p.WHITE, 'left', '<wrapmultiline>true</wrapmultiline><scroll>false</scroll>')
        elif f == 'empty':
            b += u.text(p, S, 70, W, 70, prop('t1'), 'p_h3', p.WHITE, 'center')
            b += p.textbox(S + 80, 150, W - 160, 130, prop('t2'), 'p_foot', p.GREY).replace('<autoscroll>', '<align>center</align><autoscroll>')
        out += u.group(p, h, b, form_prop(f))
    return out


def feed_slots(p):
    return ''.join(slot(p, n) for n in range(SLOTS))
