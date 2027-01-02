"""Windows-only Free hosted files pages, built to the approved board 40 Design/Boards/v1.2/settings-35-hosted-sources-mockups.html at twice its size: the list of 14
(IOSWinHosted.xml) and the page of Sootio or of one source (IOSWinHostedSource.xml). hosted_page.py fills them; the words are resources/lib/hosted_view.py.
No real logos exist for these sites, so each shows its name, as the board does. Ids: 9001 back, 61 the list of 14, 62 Sootio's scrolling list, 80 / 81 their bars,
9811 Check all / Check again / Stop, 9812 Repair, 9813 Stop on a page, 9850 Use for streaming."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import linkparts as k
import portrait as p
import focusring
from savedlinkspage import _link_paths, _words

LIST_PAGE, SOURCE_PAGE = 'IOSWinHosted.xml', 'IOSWinHostedSource.xml'
ROWS, SITES, BAR, SITE_BAR, MAIN, REPAIR, STOP, SWITCH, BACK = 61, 62, 80, 81, 9811, 9812, 9813, 9850, 9001
HX, HY, HW, HH = 68, 168, 580, 872
MX, MW = 684, 1168
LW = MW - 28                                   # a list beside its scroll bar
ROW, SITE_ROW = 132, 156                       # a card and the gap under it
TONES = {'green': ('0F3320', '5514532D', k.GREEN), 'amber': ('3D2A0C', '22FF9F0A', k.AMBER), 'grey': ('1E2A3A', '14FFFFFF', k.PALE), 'blue': ('0D2B4D', '330A84FF', k.SKY)}
TILES = {'g': ('FF14532D', k.GREEN), 'a': ('FF4A2F05', k.AMBER), 'gy': ('FF3A3A3C', k.PALE), 'bl': ('FF0B3A78', k.SKY)}
WORD = {'working': k.GREEN, 'nostream': k.AMBER, 'blocked': k.AMBER, 'look': k.AMBER, 'resting': 'FF8E8E93', 'notchecked': 'FF8E8E93', 'off': 'FF8E8E93', 'checking': 'FF6CB4FF'}
CARDS = {'cd': ('FF1C1C1E', ''), 'bx': ('FF0F2238', '440A84FF'), 'am': ('FF2A1F0C', '44FF9F0A'), 'gr': ('FF0F3320', '4430D158')}
PAIRS = ('cd-bl', 'cd-gy', 'bx-bl', 'bx-gy', 'am-a', 'gr-g')
_set, _empty, _eq, _v, _pic, _text, own = k._set, k._empty, k._eq, k._v, k._pic, k._text, k.own


def _paths():
    """The board's svg paths (a 24 px box, stroke 2)."""
    import addonbrowse as ab
    shield = [(12, 3), (19, 6), (19, 12), (18.4, 14.9), (16.6, 17.6), (14.3, 19.6), (12, 21), (9.7, 20), (7.4, 18.2), (5.6, 15.4), (5, 12), (5, 6), (12, 3)]
    return {'play': [ab._box(3, 5, 18, 14, 3), [(10, 9), (15, 12), (10, 15), (10, 9)]],
            'alert': [[(12, 4), (21, 20), (3, 20), (12, 4)], [(12, 10), (12, 14)], [(12, 17), (12, 17.5)]],
            'shield': [shield, [(9, 12), (11, 14), (15, 10)]], 'guard': [shield],
            'clock': [ab._arc(12, 12, 9, 9, steps=40), [(12, 7), (12, 12), (15, 14)]],
            'minus': [ab._arc(12, 12, 8, 8, steps=40), [(9, 12), (15, 12)]],
            'power': [[(12, 3), (12, 11)], ab._arc(12, 12.24, 8, 8, -51.3, 231.3, 36)],
            'swap': [[(8, 4), (8, 18)], [(4, 14), (8, 18), (12, 14)], [(16, 20), (16, 6)], [(12, 10), (16, 6), (20, 10)]],
            'link': _link_paths(),
            'spin': [ab._arc(12, 12, 9, 9, 0, 270, 32)],
            'wrench': [[(14.5, 6), (14.8, 8), (15.8, 9.8), (17.1, 10.9), (18.9, 11.5), (11, 19.4), (9.8, 20), (8.7, 19.8), (8, 18.8), (7.9, 17.6), (8.2, 16.6), (16, 8.8), (14.5, 6)]]}


ICON_NAMES = ('play', 'alert', 'shield', 'guard', 'clock', 'minus', 'power', 'swap', 'link', 'spin', 'wrench')


def _icon(name):
    return lambda: k.line_icon(_paths()[name])()


PICTURES = {'hs_hero_%s.png' % tone: k.hero(colours[0], HW, HH) for tone, colours in TONES.items()}
PICTURES.update({'hs_i_%s.png' % name: _icon(name) for name in ICON_NAMES})
PICTURES.update({'hs_tile.png': k.rounded(152, 152, 44), 'hs_mini.png': k.rounded(84, 84, 26), 'hs_r32.png': k.rounded(96, 96, 32), 'hs_r36.png': k.rounded(104, 104, 36),
                 'hs_edge36.png': k.bordered(104, 104, 36, 2), 'hs_pill.png': k.rounded(110, 100, 50), 'hs_edge50.png': k.bordered(110, 100, 50, 2),
                 'hs_edge32.png': k.bordered(96, 96, 32, 2), 'hs_track.png': k.rounded(80, 46, 23), 'hs_knob.png': k.circle(38), 'hs_bar.png': k.rounded(160, 16, 8)})


def _hero_back(icon):
    """The left card's fade and icon tile by hs.tone."""
    out = ''
    for tone, (_, tile, ink) in TONES.items():
        shown = _eq('hs.tone', tone)
        out += _pic(HX, HY, HW, HH, 'hs_hero_%s.png' % tone, k.WHITE, shown)
        out += _pic(282, 220, 152, 152, 'hs_tile.png', tile, shown) + p.image(320, 258, 76, 76, p.MEDIA + icon, ink, _v(shown))
    return out


def _capsule(y, h, x, w, fill, ink, label, condition='', edge=False, radius=32, name='hs_r32.png', font='wd_action'):
    out = k.box(x, y, w, h, name, fill, radius, condition)
    if edge:
        out += k.box(x, y, w, h, 'hs_edge%d.png' % radius, 'FF48484A', radius, condition)
    return out + _text(x, y, w, h, '[B]%s[/B]' % label, font, ink, condition, align='center')


def _switch(x, y, on, off, alpha='FF'):
    out = ''
    for condition, track, knob in ((on, k.GREEN, 38), (off, 'FF48484A', 4)):
        out += _pic(x, y, 80, 46, 'hs_track.png', alpha + track[2:], condition) + _pic(x + knob, y + 4, 38, 38, 'hs_knob.png', alpha + 'FFFFFF', condition)
    return out


def _bar(ident, y, h, list_id):
    return ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height><orientation>vertical</orientation>'
            '<texturesliderbackground colordiffuse="FF1C1C1E">%swhite.png</texturesliderbackground><texturesliderbar colordiffuse="FF8E8E93">%swhite.png</texturesliderbar>'
            '<texturesliderbarfocus colordiffuse="FFFFFFFF">%swhite.png</texturesliderbarfocus><textureslidernib /><textureslidernibfocus /><showonepage>false</showonepage>'
            '<onleft>%d</onleft></control>' % (ident, MX + MW - 10, y, h, p.MEDIA, p.MEDIA, p.MEDIA, list_id))


def _item_text(x, y, w, h, text, font, color, condition=''):
    return _words(x, y, w, h, text, font, color, condition)


def _row(focused):
    """One of the 14: the tile, the name, the small line, the state word, a chevron."""
    out = k.box(0, 0, LW, 116, 'hs_r36.png', k.CARD, 36)
    for tone, (tile, ink) in TILES.items():
        shown = 'String.IsEqual(ListItem.Property(tone),%s)' % tone
        out += _pic(32, 16, 84, 84, 'hs_mini.png', tile, shown) + p.image(52, 36, 44, 44, p.MEDIA + 'hs_i_$INFO[ListItem.Property(icon)].png', ink, _v(shown))
    out += _text(140, 16, 700, 44, '[B]$INFO[ListItem.Label][/B]', 'wd_action', k.WHITE)
    out += _item_text(140, 62, LW - 420, 52, '$INFO[ListItem.Label2]', 'wd_v12_small', k.SOFT)
    for state, color in WORD.items():
        out += _text(LW - 290, 16, 216, 84, '[B]$INFO[ListItem.Property(word)][/B]', 'wd_button', color, 'String.IsEqual(ListItem.Property(state),%s)' % state, align='right')
    out += _text(LW - 56, 16, 32, 80, '\u203a', 'wd_tab', 'FF48484A')
    if focused:
        out += focusring.image(0, 0, LW, 116, 36, ROWS)
    return out


def _site_content(dim):
    """What one card of Sootio's list holds; `dim`: the faded copy (Sootio is off)."""
    a = lambda color: ('73' if dim else color[:2]) + color[2:]
    out = k.box(0, 0, LW, 140, 'hs_r36.png', a(k.CARD), 36, '!String.IsEqual(ListItem.Property(kind),info)')
    out += k.box(0, 0, LW, 140, 'hs_r36.png', a('FF0F2238'), 36, 'String.IsEqual(ListItem.Property(kind),info)')
    out += k.box(0, 0, LW, 140, 'hs_edge36.png', a('440A84FF') if not dim else '330A84FF', 36, 'String.IsEqual(ListItem.Property(kind),info)')
    for tone, (tile, ink) in TILES.items():
        shown = 'String.IsEqual(ListItem.Property(tone),%s)' % tone
        out += _pic(32, 28, 84, 84, 'hs_mini.png', a(tile), shown) + p.image(52, 48, 44, 44, p.MEDIA + 'hs_i_$INFO[ListItem.Property(icon)].png', a(ink), _v(shown))
    site = 'String.IsEqual(ListItem.Property(kind),site)'
    out += _text(140, 14, 600, 44, '[B]$INFO[ListItem.Label][/B]', 'wd_action', a(k.WHITE))
    out += _item_text(140, 62, LW - 480, 66, '$INFO[ListItem.Label2]', 'wd_v12_small', a(k.SOFT), site)
    out += _item_text(140, 62, LW - 172, 74, '$INFO[ListItem.Label2]', 'wd_v12_small', a(k.SOFT), '!' + site)
    for state, color in WORD.items():
        out += _text(LW - 372, 28, 228, 84, '[B]$INFO[ListItem.Property(word)][/B]', 'wd_button', a(color), '%s + String.IsEqual(ListItem.Property(state),%s)' % (site, state), align='right')
    out += _switch(LW - 112, 47, site + ' + String.IsEqual(ListItem.Property(sw),on)', site + ' + String.IsEqual(ListItem.Property(sw),off)', '73' if dim else 'FF')
    return out


def _site(focused):
    out = ''
    for dim, shown in ((False, 'String.IsEmpty(ListItem.Property(dim))'), (True, '!String.IsEmpty(ListItem.Property(dim))')):
        out += '<control type="group"><visible>%s</visible>%s</control>' % (shown, _site_content(dim))
    if focused:
        out += focusring.image(0, 0, LW, 140, 36, SITES)
    return out


def _list(ident, y, h, row, layout, bar, moves, shown=''):
    arrows = ''.join('<on%s>%d</on%s>' % (way, target, way) for way, target in moves)
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><scrolltime>200</scrolltime>'
            '%s<pagecontrol>%d</pagecontrol><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>%s</control>'
            % (ident, MX, y, LW, h, arrows, bar, LW, row, layout(False), LW, row, layout(True), _v(shown)))


def list_xml():
    body = _text(172, 30, 1500, 108, 'Free hosted files', 'wd_v12_page', k.WHITE)
    body += _hero_back('hs_i_play.png')
    body += _text(HX + 20, 392, HW - 40, 70, '[B]%s[/B]' % own('hs.head'), 'wd_v12_head', k.WHITE, align='center')
    body += _words(HX + 30, 478, HW - 60, 140, own('hs.lines'), 'wd_pe_bio', k.PALE, align='center')
    y = HY + HH - 144
    body += _capsule(y, 100, 108, 500, k.WHITE, k.BLACK, own('hs.button'), _eq('hs.button.k', 'white'))
    body += _capsule(y, 100, 108, 500, k.RAISED, k.WHITE, own('hs.button'), _eq('hs.button.k', 'stop'), edge=True)
    body += k.button(MAIN, 108, y, 500, 100, 32, up=BACK, right=ROWS)
    body += _text(MX + 8, HY - 2, MW, 36, '[B]%s[/B]' % own('hs.caption'), 'wd_l_cap', k.GREY)
    body += _list(ROWS, 212, 828, ROW, lambda focused: _row(focused), BAR, (('up', BACK), ('down', ROWS), ('left', MAIN), ('right', BAR)))
    body += _bar(BAR, 212, 816, ROWS)
    back = '<ondown>%d</ondown><onright>%d</onright>' % (ROWS, ROWS)
    return k.page('Free hosted files, the list', ROWS, body, back)


def _card(n):
    """One card on the right, in two heights (the board's one or two lines, or a long explanation)."""
    out = ''
    for tall, height, shown in (('', 140, _empty('hs.c%d.tall' % n)), ('tall', 204, _set('hs.c%d.tall' % n))):
        inner = ''
        for pair in PAIRS:
            card, tile = pair.split('-')
            here = _eq('hs.c%d.tone' % n, pair)
            fill, edge = CARDS[card]
            inner += k.box(0, 0, MW, height, 'hs_r36.png', fill, 36, here)
            if edge:
                inner += k.box(0, 0, MW, height, 'hs_edge36.png', edge, 36, here)
            back, ink = TILES[tile]
            inner += _pic(32, (height - 84) // 2, 84, 84, 'hs_mini.png', back, here)
            inner += p.image(52, (height - 84) // 2 + 20, 44, 44, p.MEDIA + 'hs_i_$INFO[Window.Property(hs.c%d.icon)].png' % n, ink, _v(here))
        inner += _text(140, 16, MW - 170, 44, '[B]%s[/B]' % own('hs.c%d.title' % n), 'wd_action', k.WHITE)
        inner += _words(140, 62, MW - 172, height - 72, own('hs.c%d.text' % n), 'wd_v12_small', k.SOFT)
        out += ('<control type="group"><width>%d</width><height>%d</height><visible>%s + %s</visible>%s</control>' % (MW, height, _set('hs.c%d' % n), shown, inner))
    return out


def _progress():
    """The board's bar on the Checking and Repairing card. The backend says no step count, so a piece of the bar travels along it while the work runs."""
    y = HY + 168
    out = p.surface(MX + 140, y, MW - 180, 16, 'hs_bar.png', k.RAISED, 8, _v(_set('hs.busy')))
    out += ('<control type="group"><animation effect="slide" start="0,0" end="%d,0" time="1400" loop="true" condition="true">Conditional</animation>%s</control>'
            % (MW - 340, p.surface(MX + 140, y, 160, 16, 'hs_bar.png', k.BLUE, 8, _v(_set('hs.busy')))))
    return out


def source_xml():
    body = _text(172, 30, 1500, 108, own('hs.title'), 'wd_v12_page', k.WHITE)
    body += _hero_back('hs_i_$INFO[Window.Property(hs.icon)].png')
    body += _text(HX + 20, 392, HW - 40, 70, '[B]%s[/B]' % own('hs.name'), 'wd_v12_head', k.WHITE, align='center')
    body += _text(HX + 20, 472, HW - 40, 40, own('hs.kind'), 'wd_pe_bio', k.PALE, align='center')
    for tone, color in (('green', k.GREEN), ('amber', k.AMBER), ('grey', 'FF8E8E93'), ('blue', 'FF6CB4FF')):
        body += _text(HX + 20, 516, HW - 40, 40, '[B]%s[/B]' % own('hs.word'), 'wd_pe_bio', color, _eq('hs.tone', tone), align='center')
    y = HY + HH - 144
    for shown, alpha in ((_empty('hs.dim'), 'FF'), (_set('hs.dim'), '73')):
        body += k.box(108, y, 500, 100, 'hs_r32.png', alpha + '2C2C2E', 32, shown)
        body += _text(140, y, 340, 100, '[B]Use for streaming[/B]', 'wd_s_label', alpha + 'FFFFFF', shown)
        body += _switch(496, y + 27, '%s + %s' % (shown, _eq('hs.on', 'on')), '%s + %s' % (shown, _eq('hs.on', 'off')), alpha)
    white, stop, sootio = _eq('hs.button.k', 'white'), _eq('hs.button.k', 'stop'), _eq('hs.shape', 'sootio')
    main_or_stop = (('right', STOP, stop), ('down', STOP, stop))
    body += k.button(SWITCH, 108, y, 500, 100, 32, up=BACK, right=MAIN, down=MAIN, moves=main_or_stop)
    # the cards (a source, or Sootio while it is repaired), else Sootio's scrolling list of its ten sites
    cards = ''.join(_card(n) for n in (1, 2, 3))
    body += ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>740</height><orientation>vertical</orientation><itemgap>20</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords>%s<visible>!%s</visible></control>' % (MX, HY, MW, cards, sootio))
    body += '<control type="group">%s%s</control>' % (_v(_set('hs.busy') + ' + !' + sootio), _progress())
    body += _text(MX + 8, HY - 2, MW, 36, '[B]%s[/B]' % own('hs.caption'), 'wd_l_cap', k.GREY, sootio)
    body += _list(SITES, 212, 708, SITE_ROW, lambda focused: _site(focused), SITE_BAR,
                  (('up', BACK), ('down', MAIN), ('left', SWITCH), ('right', SITE_BAR)), sootio)
    body += '<control type="group">%s%s</control>' % (_v(sootio), _bar(SITE_BAR, 212, 696, SITES))
    by, half = HY + HH - 100, (MW - 20) // 2
    body += _capsule(by, 100, MX, half, k.WHITE, k.BLACK, own('hs.button'), white, radius=50, name='hs_pill.png')
    body += _capsule(by, 100, MX + half + 20, half, k.RAISED, k.WHITE, 'Repair', white, radius=50, name='hs_pill.png')
    body += _capsule(by, 100, MX, MW, k.RAISED, k.WHITE, own('hs.button'), stop, edge=True, radius=50, name='hs_pill.png')
    up = (('up', SITES, sootio),)
    body += k.button(MAIN, MX, by, half, 100, 50, white, up=SWITCH, down=SWITCH, left=SWITCH, right=REPAIR, moves=up)
    body += k.button(REPAIR, MX + half + 20, by, half, 100, 50, white, up=SWITCH, down=SWITCH, left=MAIN, moves=up)
    body += k.button(STOP, MX, by, MW, 100, 50, stop, up=SWITCH, down=SWITCH, left=SWITCH, moves=up)
    back = ('<ondown condition="%s">%d</ondown><ondown>%d</ondown><onright condition="%s">%d</onright><onright>%d</onright>'
            % (stop, STOP, MAIN, stop, STOP, MAIN))
    return k.page('Free hosted files, one source', MAIN, body, back)


def install(skin):
    return k.place(skin, {LIST_PAGE: list_xml(), SOURCE_PAGE: source_xml()}, PICTURES, k.FONTS + (('wd_l_cap', 'Inter-Bold.ttf', '23'), ('wd_v12_head', 'Inter-Bold.ttf', '52')))
