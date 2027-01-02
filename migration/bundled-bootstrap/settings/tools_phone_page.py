"""portrait/IOSPhoneTools.xml: What happened lately, System information and the File manager on a phone, iPhone and Android (board v1.5/mobile-24, approved by Sir). One layout for all
three: a title, a card of rows (list 50), one or two buttons under it, and a card at the foot (pages.foot_card). tools_phone.py fills it; the words and rules are tools_phone_rules.py.

Window properties: tp.small (1 or 2: two buttons with long words, both smaller), tp.title, tp.count (rows shown), tp.b1 / tp.b2 (the buttons' words; b1 alone is full width), tp.b2red, tp.empty, tp.caps (the first row is a small heading), tp.credit1 / tp.credit2 (More details: the credits at the foot), sheet.* (foot_card).
A row: label, label2 (the value on the right), line, pos (first | mid | last | only), kind (cap | dot | tile | plain), look (red yellow green grey | blue grey teal), icon or logo, more
(a chevron), tick (on | off)."""
import addons_phone_page as look
import tools_phone_rules as rules

WINDOW = 'IOSPhoneTools.xml'
BACK, LIST, B1, B2, WIDE, B2_RED, SHEET = 9001, 50, 9210, 9211, 9212, 9213, 9301
TOP, ROW, ROWS, BUTTON, GAP = 200, 150, 10, 128, 27      # a row is 56 px and a button 46 px on the board; ten rows and the buttons fit a home-button phone too
VALUE = 54 + 170 + 20      # a chevron, and the longest time: "Yesterday"
DOTS = {'red': 'FFFF453A', 'yellow': 'FFFFD60A', 'green': 'FF30D158', 'grey': 'FF8E8E93'}
TILES = {'blue': 'FF0A84FF', 'grey': 'FF636366', 'teal': 'FF40A9C9'}


def half(p):
    """The width of one of two buttons side by side."""
    return (p.WIDTH - 2 * p.SIDE - 22) // 2


CREDITS_H, CREDITS_FOOT = 184, 40


def credits(p):
    """The credits at the foot of More details (board v1.5/credits-01, A): two logos and plain words, nothing to press."""
    x, room, still = 11 + 97, p.WIDTH - 2 * p.SIDE - 11 - 97 - 11, '<scroll>false</scroll>'
    said = lambda y, n: p.label(x, y, room, 40, '$INFO[Window().Property(tp.credit%d)] \u00b7 [COLOR %s]%s[/COLOR]' % (n, p.ACCENT, rules.LINKS[n - 1]), 'p_cap', p.GREY, 'left', still)
    return ('<control type="group"><left>%d</left><top>%d</top><visible>!String.IsEmpty(Window().Property(tp.credit1))</visible>' % (p.SIDE, p.HEIGHT - CREDITS_FOOT - CREDITS_H) +
            p.image(11, 24, 75, 32, p.MEDIA + 'brand_tmdb.png', aspect='>keep') +
            p.label(x, 0, room, 84, rules.TMDB, 'p_cap', p.GREY, 'left', still + '<wrapmultiline>true</wrapmultiline>') +
            p.image(28, 98, 42, 42, p.MEDIA + 'tile100.png', p.SURFACE2) + p.image(30, 100, 38, 38, p.MEDIA + 'brand_simkl.png') + said(99, 1) + said(144, 2) + '</control>')


def page(p, foot_card):
    S, W, w, M = p.SIDE, p.WIDTH, p.WIDTH - 2 * p.SIDE, p.MEDIA
    P = lambda k: '$INFO[Window().Property(%s)]' % k
    has = lambda k: '!String.IsEmpty(Window().Property(%s))' % k
    no = lambda k: 'String.IsEmpty(Window().Property(%s))' % k
    L = lambda k: '$INFO[ListItem.Property(%s)]' % k
    lis = lambda k, v: 'String.IsEqual(ListItem.Property(%s),%s)' % (k, v)
    lhas = lambda k: '!String.IsEmpty(ListItem.Property(%s))' % k
    see = lambda c: '<visible>%s</visible>' % c if c else ''
    still = '<scroll>false</scroll>'
    size = lambda n: 'String.IsEqual(Window().Property(tp.small),%s)' % n

    def row(focused):
        cap = lis('kind', 'cap')      # no line runs along, also not the one with the focus: a list opened by touch showed its first row cut off on both sides
        out = p.label(14, ROW - 62, w - 28, 50, '[UPPERCASE]$INFO[ListItem.Label][/UPPERCASE]', 'p_foot_b', p.GREY, 'left', still + see(cap))
        out += '<control type="group"><visible>!%s</visible>' % cap
        for pos, texture in (('only', 'row_only.png'), ('first', 'row_first.png'), ('last', 'row_last.png'), ('mid', 'white.png')):
            out += p.image(0, 0, w, ROW, M + texture, p.SURFACE2 if focused else p.SURFACE, see(lis('pos', pos)), border=43 if texture != 'white.png' else '')
        for kind, x in (('dot', 88), ('tile', 158), ('plain', 34)):
            here = lis('kind', kind)
            line = '<control type="group"><visible>%s</visible>' % here
            line += p.image(x, ROW - 2, w - x, 2, M + 'white.png', p.SEP, see('!%s + !%s' % (lis('pos', 'last'), lis('pos', 'only'))))
            room = w - x - 34
            for value, width in ((True, room - VALUE), (False, room - 60)):
                shown = ('' if value else '!') + '[!String.IsEmpty(ListItem.Label2)]'
                if kind == 'plain' and value:      # a fact: a short name, and all the room for its value
                    line += p.label(x, 0, 600, ROW, '[B]$INFO[ListItem.Label][/B]', 'p_sub', p.WHITE, 'left', still + see(shown))
                    continue
                line += p.label(x, 24, width, 58, '[B]$INFO[ListItem.Label][/B]', 'p_sub', p.WHITE, 'left', still + see(shown + ' + ' + lhas('line')))
                line += p.label(x, 82, width, 48, L('line'), 'p_foot', p.GREY, 'left', still + see(shown + ' + ' + lhas('line')))
                line += p.label(x, 0, width, ROW, '[B]$INFO[ListItem.Label][/B]', 'p_sub', p.WHITE, 'left', still + see(shown + ' + !' + lhas('line')))
            out += line + '</control>'
        for look, colour in DOTS.items():
            out += p.image(40, (ROW - 24) // 2, 24, 24, M + 'dot.png', colour, see(lis('kind', 'dot') + ' + ' + lis('look', look)))
        out += '<control type="group"><visible>%s</visible>' % lis('kind', 'tile')
        for look, colour in TILES.items():
            out += p.surface(34, 28, 94, 94, 'tile100.png', colour, 26, see(lis('look', look) + ' + !' + lhas('logo')))
        out += p.icon(56, 50, 50, p.ICONS + L('icon'), p.WHITE, see('!' + lhas('logo'))) + p.icon(34, 28, 94, L('logo'), p.WHITE, see(lhas('logo'))) + '</control>'
        out += p.label(w - 34 - 54 - 170, 0, 170, ROW, '$INFO[ListItem.Label2]', 'p_foot', p.GREY, 'right', still + see(lhas('more')))
        out += p.label(w - 34 - 560, 0, 560, ROW, '$INFO[ListItem.Label2]', 'p_foot', p.GREY, 'right', still + see('!' + lhas('more')))
        out += p.icon(w - 34 - 34, (ROW - 34) // 2, 34, 'chevron-right.png', p.DIM, see(lhas('more') + ' + !' + lhas('tick')))
        out += p.icon(w - 34 - 56 - 22, (ROW - 100) // 2, 100, 'circle-check.png', 'FF0A84FF', see(lis('tick', 'on')))
        out += p.image(w - 34 - 56, (ROW - 56) // 2, 56, 56, M + 'circle_line.png', p.DIM, see(lis('tick', 'off')))
        return out + '</control>'

    rows = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">260</scrolltime><onup>%d</onup><ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown>'
            '<itemlayout height="%d">%s</itemlayout><focusedlayout height="%d">%s</focusedlayout></control>') % (
        LIST, S, TOP, w, ROWS * ROW, BACK, has('tp.b2'), B1, no('tp.b2'), WIDE, ROW, row(False), ROW, row(True))

    def button(ident, x, width, words, ink, cond):
        return ('<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><label></label>'
                '<texturefocus border="43" colordiffuse="FF48484A">%srow_only.png</texturefocus>'
                '<texturenofocus border="43" colordiffuse="%s">%srow_only.png</texturenofocus><onup>%d</onup><onleft>%d</onleft><onright condition="%s">%d</onright><onright condition="%s">%d</onright>'
                '<visible>%s</visible></control>') % (
            ident, x, width, BUTTON, M, p.SURFACE2, M, LIST, B1, no('tp.b2red'), B2, has('tp.b2red'), B2_RED, cond) + ''.join(
            p.label(x + 20, 0, width - 40, BUTTON, words, font, ink, 'center', still + see(cond + ' + ' + when)) for words, font, when in (('[B]%s[/B]' % words, 'p_sub', no('tp.small')), (words, 'p_foot_b', size('1')), (words, 'p_tab', size('2'))))      # Kodi's [B] is wider than a bold font

    wide, short = half(p), ''.join('<animation effect="slide" end="0,-%d" time="0" condition="String.IsEqual(Window().Property(tp.count),%d)">Conditional</animation>'
                                        % ((ROWS - n) * ROW, n) for n in range(ROWS))
    two = has('tp.b1') + ' + ' + has('tp.b2')
    buttons = ('<control type="group"><left>%d</left><top>%d</top>%s' % (S, TOP + ROWS * ROW + GAP, short) + button(B1, 0, wide, P('tp.b1'), p.WHITE, two) +
               button(B2, wide + 22, wide, P('tp.b2'), p.WHITE, two + ' + ' + no('tp.b2red')) + button(B2_RED, wide + 22, wide, P('tp.b2'), DOTS['red'], two + ' + ' + has('tp.b2red')) +
               button(WIDE, 0, w, P('tp.b1'), p.WHITE, has('tp.b1') + ' + ' + no('tp.b2')) + '</control>')
    # System information begins with a small heading, which stands at the foot of its row: the page moves up by the empty part above it.
    lift = '<animation effect="slide" end="0,-70" time="0" condition="%s">Conditional</animation>' % has('tp.caps')
    empty = p.label(S, TOP, w, 120, P('tp.empty'), 'p_h3', p.GREY, 'center', still + see(has('tp.empty')))
    head = (p.image(0, 0, W, TOP - 14, M + 'white.png', p.BG) +
            look.fitted(p, look.TITLES, S + 116, 36, w - 116, 108, P('tp.title')) + p.nav_button(BACK, S - 20, 36, 'chevron-left.png', [('', 'noop')]))
    # A tap beside the card closes it, as with every card at the foot.
    beside = ('<control type="button" id="9300"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus colordiffuse="B3000000">%swhite.png</texturefocus>'
              '<texturenofocus colordiffuse="B3000000">%swhite.png</texturenofocus></control>' % (W, p.HEIGHT + 400, M, M))
    sheet = '<control type="group"><visible>%s</visible>%s%s</control>' % (has('sheet.n'), beside, p.bottom_anchored(foot_card(p, 'sheet', SHEET, 6, (9341, 9342), True)))
    body = p.backdrop() + '<control type="group">%s%s%s</control>' % (lift, rows, buttons) + p.bottom_anchored(credits(p)) + empty + head + sheet
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- What happened lately, System information, File manager (board v1.5/mobile-24), drawn by tools_phone_page.py -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>' % (BACK, body))
