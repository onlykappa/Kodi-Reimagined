"""portrait/IOSSettingsCategory.xml for settings_category.py: a Kodi settings category as in docs/design/settings-redesign-mockups.html board D. A back button with the parent's name in blue, a large
title, then groups: a small grey capital header, one rounded inset card of rows (rounded at the first and last row only, a hairline between rows starting inside the text), each row one line:
the label on the left, the value in grey and a chevron on the right, or a switch. List items carry the properties kind (header | switch | button), pos (only | first | mid | last), label, value, on."""
import status_ui as u
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

WINDOW = 'IOSSettingsCategory.xml'
LIST, BACK = 9310, 9001
ROW, HEAD = 160, 160
CAT_ROW = 184
PAD = 43
VALUE_W = 400            # the room the value (and the chevron) may take on the right of a row
SWITCH_W = 130           # the switch


def page(p):
    w = p.WIDTH - 2 * p.SIDE
    M = p.MEDIA
    L = lambda k: '$INFO[ListItem.Property(%s)]' % k
    kind = lambda k: 'String.IsEqual(ListItem.Property(kind),%s)' % k
    pos = lambda k: 'String.IsEqual(ListItem.Property(pos),%s)' % k
    is_row = '!%s + !%s + !%s' % (kind('header'), kind('category'), kind('link'))

    def row(focused):
        back = ''
        for name, texture in (('only', 'row_only.png'), ('first', 'row_first.png'), ('last', 'row_last.png'), ('mid', 'white.png')):
            vis = '<visible>%s + %s</visible>' % (is_row, pos(name))
            back += p.image(0, 0, w, ROW, M + texture, p.SURFACE2 if focused else p.SURFACE, vis, border=43 if name != 'mid' else '')
        out = back
        # the hairline between rows, starting inside the text (not above the first row)
        out += p.image(PAD, 0, w - PAD, 2, M + 'white.png', p.SEP, '<visible>%s + [%s | %s]</visible>' % (is_row, pos('mid'), pos('last')))
        label_w = w - 2 * PAD - (SWITCH_W + 30 if False else 0)
        # button: label, value (grey, right) and a chevron; switch: the label gets the room, the switch is on the right. Each text has four tiers (catalog.fit_tier): sizes 38, 34, 30 and a
        # scroll for what still does not fit, so nothing is ever cut with "...". A row with a value is split three ways (catalog.SPLITS) so a short value leaves the label the room.
        has = '!String.IsEmpty(ListItem.Property(value))'
        tier = lambda prop, n: 'String.IsEqual(ListItem.Property(%s),%d)' % (prop, n)
        import settings_catalog as cat
        for n, font in enumerate(cat.FONTS):
            scroll = 'true' if n == 3 else 'false'
            for name, room in cat.SPLITS:
                split = 'String.IsEqual(ListItem.Property(split),%s)' % name
                out += p.label(PAD, 0, cat.label_room(room), ROW, L('label'), font, p.WHITE, 'left', '<scroll>%s</scroll><visible>%s + %s + %s + %s</visible>' % (scroll, kind('button'), has, split, tier('lt', n)))
                out += p.label(w - PAD - room - cat.CHEVRON + 20, 0, room, ROW, L('value'), font, p.GREY, 'right', '<scroll>%s</scroll><visible>%s + %s + %s + %s</visible>' % (scroll, kind('button'), has, split, tier('vt', n)))
            out += p.label(PAD, 0, w - 2 * PAD - 60, ROW, L('label'), font, p.WHITE, 'left', '<scroll>%s</scroll><visible>%s + String.IsEmpty(ListItem.Property(value)) + %s</visible>' % (scroll, kind('button'), tier('lt', n)))
            out += p.label(PAD, 0, w - 2 * PAD - SWITCH_W - 30, ROW, L('label'), font, p.WHITE, 'left', '<scroll>%s</scroll><visible>%s + %s</visible>' % (scroll, kind('switch'), tier('lt', n)))
        out += p.icon(w - PAD - 34, (ROW - 34) // 2, 34, 'chevron-right.png', p.DIM, '<visible>%s</visible>' % kind('button'))
        out += p.image(w - PAD - SWITCH_W, (ROW - 58) // 2, SWITCH_W, 58, M + 'toggle_on.png', p.WHITE, '<visible>%s + !String.IsEmpty(ListItem.Property(on))</visible>' % kind('switch'))
        out += p.image(w - PAD - SWITCH_W, (ROW - 58) // 2, SWITCH_W, 58, M + 'toggle_off.png', p.WHITE, '<visible>%s + String.IsEmpty(ListItem.Property(on))</visible>' % kind('switch'))
        return out

    def category_row(focused):
        # an add-on's category (board M1): an icon tile, the name, one grey line of what is inside, a chevron; the tile colour is a property (tint)
        out = ''
        for name, texture in (('only', 'row_only.png'), ('first', 'row_first.png'), ('last', 'row_last.png'), ('mid', 'white.png')):
            out += p.image(0, 0, w, CAT_ROW, M + texture, p.SURFACE2 if focused else p.SURFACE, '<visible>%s</visible>' % pos(name), border=43 if name != 'mid' else '')
        out += p.image(PAD + 128, CAT_ROW - 2, w - PAD - 128, 2, M + 'white.png', p.SEP, '<visible>%s | %s</visible>' % (pos('mid'), pos('first')))
        tile = 96
        out += p.image(PAD, (CAT_ROW - tile) // 2, tile, tile, M + 'tile100.png', '$INFO[ListItem.Property(tint)]', border=26)
        out += p.icon(PAD + (tile - 54) // 2, (CAT_ROW - 54) // 2, 54, '$INFO[ListItem.Property(icon)]', p.WHITE)
        out += p.label(PAD + 128, 26, w - PAD - 128 - 90, 66, L('label'), 'p_row', p.WHITE, 'left', '<scroll>false</scroll>')
        out += p.label(PAD + 128, 96, w - PAD - 128 - 90, 56, L('sub'), 'p_row_sub', p.GREY, 'left', '<scroll>false</scroll>')
        return out + p.icon(w - PAD - 34, (CAT_ROW - 34) // 2, 34, 'chevron-right.png', p.DIM)

    def link_row(focused):
        # Test subtitles (board J): the name in blue, one grey line under it, a chevron; a card of its own at the top of the Subtitles page
        out = p.image(0, 0, w, CAT_ROW, M + 'row_only.png', p.SURFACE2 if focused else p.SURFACE, '', border=43)
        out += p.label(PAD, 26, w - 2 * PAD - 90, 66, L('label'), 'p_row', p.ACCENT, 'left', '<scroll>false</scroll>')
        out += p.label(PAD, 96, w - 2 * PAD - 90, 56, L('sub'), 'p_row_sub', p.GREY, 'left', '<scroll>false</scroll>')
        return out + p.icon(w - PAD - 34, (CAT_ROW - 34) // 2, 34, 'chevron-right.png', p.DIM)

    def header():
        # small grey capitals on the page, sitting just above the card
        return p.label(PAD, 0, w - 2 * PAD, HEAD, L('label'), 'p_cap', p.GREY, 'left', '<aligny>bottom</aligny><scroll>false</scroll>')

    def layouts(focused):
        # ONE layout whose parts show by the item's kind (rig 2026-11-29: Kodi did not pick between several itemlayouts by condition, so the group headers never showed). Every row is ROW high:
        # a header's small capitals sit at the bottom of its row, just above the card that follows.
        tag = 'focusedlayout' if focused else 'itemlayout'
        part = lambda cond, inner: '<control type="group"><visible>%s</visible>%s</control>' % (cond, inner)
        inner = (part(kind('header'), header()) + part(kind('category'), category_row(focused)) + part(kind('link'), link_row(focused)) + part(is_row, row(focused)))
        return '<%s height="%d" width="%d">%s</%s>' % (tag, ROW, w, inner, tag)
    lst = ('<control type="list" id="%d"><left>%d</left><top>330</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
           '<scrolltime tween="cubic" easing="out">200</scrolltime><onup>%d</onup>%s%s</control>') % (LIST, p.SIDE, w, BACK, layouts(False), layouts(True))
    heroed = u.has('heroicon')
    title = p.label(p.SIDE + PAD, 200, w - 2 * PAD, 140, '$INFO[Window().Property(title)]', 'p_large', p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % u.neg(heroed))
    # an add-on's own page (board M1): its icon, name and version in place of the large title
    hero = (p.image(p.SIDE + PAD, 186, 128, 128, '$INFO[Window().Property(heroicon)]', p.WHITE, '<visible>%s</visible>' % heroed, '>keep', background=True) +
            p.label(p.SIDE + PAD + 160, 176, w - 2 * PAD - 160, 90, '$INFO[Window().Property(title)]', 'p_title', p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % heroed) +
            p.label(p.SIDE + PAD + 160, 262, w - 2 * PAD - 160, 56, '$INFO[Window().Property(herosub)]', 'p_foot', p.GREY, 'left', '<scroll>false</scroll><visible>%s</visible>' % heroed))
    nav = (p.image(0, 0, p.WIDTH, 190, M + 'white.png', p.BG) + p.image(0, 190, p.WIDTH, 60, M + 'fade_down.png') +
           p.nav_button(BACK, p.SIDE, 36, 'chevron-left.png', [('', 'Close')], '<ondown>%d</ondown>' % LIST) +
           p.label(p.SIDE + 128, 36, 600, 118, '$INFO[Window().Property(parent)]', 'p_body', p.ACCENT, 'left', '<scroll>false</scroll>'))
    body = p.backdrop() + lst + title + nav + hero
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s settings category -->\n<window><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>\n') % (p.MARKER, LIST, body)


def files(p):
    return {p.FOLDER + '/' + WINDOW: page(p).encode(), p.FOLDER + '/' + STEPPER: stepper_window(p).encode()}


# The number stepper (owner-approved board E2): a bottom sheet with the value large, a minus and a plus (the same dark grey circles as the subtitle test) and the range under them. Each tap
# saves at once; there is no Cancel or Done: tap outside the sheet or press Back to close it.
STEPPER = 'IOSNumberStepper.xml'
S_CLOSE, S_MINUS, S_PLUS = 9905, 9903, 9904
S_H = 640


def stepper_window(p):
    W, M, S = p.WIDTH, p.MEDIA, p.SIDE
    P = lambda k: '$INFO[Window().Property(%s)]' % k
    top = p.HEIGHT - S_H - 70
    circle = 150      # pill_150.png is a 150 x 150 circle
    btn = lambda i, x, icon, left, right: (
        p.image(x, top + 320, circle, circle, M + 'pill_150.png', p.SURFACE, '', border=75) +
        p.icon(x + (circle - 88) // 2, top + 320 + (circle - 88) // 2, 88, icon, p.WHITE) +
        '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus /><onleft>%d</onleft><onright>%d</onright></control>' % (i, x, top + 320, circle, circle, left, right))
    sheet = ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>'
             '<texturefocus colordiffuse="99000000">%swhite.png</texturefocus><texturenofocus colordiffuse="99000000">%swhite.png</texturenofocus></control>' % (S_CLOSE, W, p.HEIGHT, M, M) +
             p.image(S, top, W - 2 * S, S_H, M + 'row_only.png', p.SURFACE2, '', border=43) +
             p.image((W - 108) // 2, top + 18, 108, 10, M + 'pill_56.png', '4DEBEBF5', '', border=5) +
             p.label(S + 43, top + 44, W - 2 * S - 86, 100, P('heading'), 'p_h3', p.WHITE, 'center', '<scroll>false</scroll>') +
             p.label(S + 43, top + 130, W - 2 * S - 86, 170, P('value'), 'p_large', p.WHITE, 'center', '<scroll>false</scroll>') +
             p.label(S + 43, top + 520, W - 2 * S - 86, 60, P('range'), 'p_foot', p.GREY, 'center', '<scroll>false</scroll>') +
             btn(S_MINUS, W // 2 - 200, 'minus.png', S_MINUS, S_PLUS) + btn(S_PLUS, W // 2 + 50, 'plus.png', S_MINUS, S_PLUS))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s number stepper -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="slide" start="0,300" end="0,0" time="240" tween="cubic" easing="out">WindowOpen</animation>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><controls>%s</controls></window>\n') % (p.MARKER, S_PLUS, p.bottom_anchored(sheet))
