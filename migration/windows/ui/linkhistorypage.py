"""Windows-only Link history pages, built to the approved board 40 Design/Boards/v1.2/settings-36-link-history-mockups.html at twice its size: Link history with the
newest five (IOSWinLinks.xml), All links and its filters (IOSWinAllLinks.xml) and one link (IOSWinLink.xml). link_history_page.py fills them; the words are
resources/lib/link_history_view.py.
Ids: 9001 back, 9851-9854 the card's rows (All, Working, Broken, Not checked; on one link Open the film page, Remove from history), 71 Check links / Check this link /
Stop, 70 View all, 63 the newest five, 61 all links, 62 who found it, 80 the scroll bar."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import linkparts as k
import portrait as p
import focusring
from savedlinkspage import _link_paths, _words

HOME_PAGE, ALL_PAGE, LINK_PAGE = 'IOSWinLinks.xml', 'IOSWinAllLinks.xml', 'IOSWinLink.xml'
FIVE, LIST, PROVIDERS, BAR, MAIN, VIEW, BACK = 63, 61, 62, 80, 71, 70, 9001
MENU = (9851, 9852, 9853, 9854)
HX, HY, HW, HH = 60, 152, 640, 880             # the card on the left
CX, CW = HX + 36, HW - 72                      # what stands inside it
MX, MW = 732, 1128
NARROW = MW - 36                               # a list beside its scroll bar
ROW, PITCH = 110, 112                          # a row and the line under it
WHITE_Y = HY + HH - 36 - 92
YELLOW = 'FFFFD60A'
TONES = {'gy': ('26262A', 'FF3A3A3C', 'FFA1A1A6'), 'r': ('3D1614', 'FF4D1C19', 'FFFF453A'), 'g': ('0F3320', 'FF12421F', k.GREEN),
         'y': ('332E07', 'FF453D06', YELLOW), 'bl': ('0D2B4D', 'FF0A3A70', 'FF64B5FF')}
DOTS = {'g': k.GREEN, 'r': 'FFFF453A', 'y': YELLOW}
TAGS = {'2': 48, '4': 72, '5': 86}
MENU_ROWS = (('all', '', 'All'), ('g', 'g', 'Working'), ('r', 'r', 'Broken'), ('y', 'y', 'Not checked'))
FONTS = k.FONTS + (('wd_l_cap', 'Inter-Bold.ttf', '23'), ('wd_lh_head', 'Inter-Bold.ttf', '48'), ('wd_lh_count', 'Inter-Bold.ttf', '34'),
                   ('wd_lh_name', 'Inter-Bold.ttf', '31'), ('wd_lh_file', 'Inter-Bold.ttf', '29'), ('wd_lh_tag', 'Inter-Bold.ttf', '21'))
_set, _empty, _eq, _v, _pic, _text, own = k._set, k._empty, k._eq, k._v, k._pic, k._text, k.own


def _paths():
    import addonbrowse as ab
    circle = ab._arc(12, 12, 9, 9, steps=40)
    return {'clock': [circle, [(12, 7), (12, 12), (15.5, 14)]], 'broken': [circle, [(6, 6), (18, 18)]], 'link': _link_paths(), 'spin': [ab._arc(12, 12, 9, 9, 0, 270, 32)]}


ICON_NAMES = ('clock', 'broken', 'link', 'spin')


def _icon(name):
    return lambda: k.line_icon(_paths()[name])()


PICTURES = {'lh_hero_%s.png' % tone: k.hero(colours[0], HW, HH) for tone, colours in TONES.items()}
PICTURES.update({'lh_i_%s.png' % name: _icon(name) for name in ICON_NAMES})
PICTURES.update({'lh_tile.png': k.rounded(144, 144, 42), 'lh_r32.png': k.rounded(96, 96, 32), 'lh_r36.png': k.rounded(104, 104, 36),
                 'lh_edge32.png': k.bordered(96, 96, 32, 2), 'lh_dot.png': k.circle(20)})
PICTURES.update({'lh_tag_%s.png' % n: k.bordered(w, 30, 10, 2) for n, w in TAGS.items()})


def _line(x, y, w, color, condition=''):
    return _pic(x, y, w, 2, 'white.png', color, condition)


def _capsule(y, x, w, h, fill, ink, label, condition='', edge=False):
    out = k.box(x, y, w, h, 'lh_r32.png', fill, 32, condition)
    if edge:
        out += k.box(x, y, w, h, 'lh_edge32.png', 'FF48484A', 32, condition)
    return out + _text(x, y, w, h, '[B]%s[/B]' % label, 'wd_v12_row', ink, condition, align='center')


def _hero():
    """The card's fade, the icon tile and the two lines, by lh.tone and lh.icon."""
    out = ''
    for tone, (_, tile, ink) in TONES.items():
        shown = _eq('lh.tone', tone)
        out += _pic(HX, HY, HW, HH, 'lh_hero_%s.png' % tone, k.WHITE, shown)
        out += _pic(HX + 248, 200, 144, 144, 'lh_tile.png', tile, shown)
        out += p.image(HX + 280, 232, 80, 80, p.MEDIA + 'lh_i_$INFO[Window.Property(lh.icon)].png', ink, _v(shown))
    out += _text(HX + 20, 372, HW - 40, 58, '[B]%s[/B]' % own('lh.head'), 'wd_lh_head', k.WHITE, align='center')
    out += _words(HX + 30, 436, HW - 60, 74, own('lh.sub'), 'wd_pe_bio', k.SOFT, align='center')
    return out


def _button(right):
    """Check links / Check this link, and Stop while it runs; -> (what is drawn, the control)."""
    out = _capsule(WHITE_Y, CX, CW, 92, k.WHITE, k.BLACK, own('lh.button'), _eq('lh.button.k', 'white'))
    out += _capsule(WHITE_Y, CX, CW, 92, k.RAISED, k.WHITE, own('lh.button'), _eq('lh.button.k', 'stop'), edge=True)
    return out


def _menu_row(y, n, count, height, ident, up, down, right, first, last, shown=''):
    """One row of the card: the dot, the words, the count and the chevron; `shown`: the condition of the chosen row."""
    out = ''
    if shown:
        if first or last:
            out += k.box(CX, y, CW, height, 'lh_r32.png', 'FF48484A', 32, shown)
            out += _pic(CX, y + (height // 2 if first else 0), CW, height // 2, 'white.png', 'FF48484A', shown)
        else:
            out += _pic(CX, y, CW, height, 'white.png', 'FF48484A', shown)
    if not last:
        out += _line(CX, y + height, CW, 'FF3A3A3C')
    return out + k.button(ident, CX, y, CW, height, 28, up=up, down=down, right=right)


def _filters(list_id):
    """All, Working, Broken and Not checked with their counts; the chosen one lit."""
    top = WHITE_Y - 20 - (4 * 90 - 2)
    out = k.box(CX, top, CW, 4 * 90 - 2, 'lh_r32.png', k.RAISED, 32)
    for n, (key, tone, word) in enumerate(MENU_ROWS):
        y = top + n * 90
        out += _menu_row(y, n, key, 88, MENU[n], MENU[n - 1] if n else BACK, MENU[n + 1] if n < 3 else MAIN, list_id, not n, n == 3, _eq('lh.sel', key))
        x = CX + 32
        if tone:
            out += _pic(x, y + 34, 20, 20, 'lh_dot.png', DOTS[tone])
            x += 42
        out += _text(x, y, 320, 88, '[B]%s[/B]' % word, 'wd_v12_row', k.WHITE)
        out += _text(CX + CW - 250, y, 184, 88, '[B]%s[/B]' % own('lh.n.%s' % key), 'wd_lh_count', k.WHITE, align='right')
        out += _text(CX + CW - 50, y, 26, 84, '\u203a', 'wd_tab', 'FF636366')
    return out


def _row(w, ident, focused, provider=False):
    """One link: the dot, the file name, the quality pill, the site, size and film, the state."""
    out = ''
    for tone, color in DOTS.items():
        shown = 'String.IsEqual(ListItem.Property(tone),%s)' % tone
        out += _pic(36, 45, 20, 20, 'lh_dot.png', color, shown)
        out += _text(w - 312, 0, 230, ROW, '[B]$INFO[ListItem.Property(word)][/B]', 'wd_s_label', color, shown, align='right')
    out += _text(82, 14, w - 410, 46, '$INFO[ListItem.Label]', 'wd_lh_name' if provider else 'wd_lh_file', k.WHITE)
    if provider:
        out += _text(82, 62, w - 410, 38, '$INFO[ListItem.Label2]', 'wd_body', 'FF8E8E93')       # one line: a long film name is cut short, never wrapped
    else:
        out += _text(82, 64, w - 410, 36, '$INFO[ListItem.Label2]', 'wd_body', 'FF8E8E93', 'String.IsEmpty(ListItem.Property(tagw))')
        for n, width in TAGS.items():
            shown = 'String.IsEqual(ListItem.Property(tagw),%s)' % n
            out += _pic(82, 65, width, 30, 'lh_tag_%s.png' % n, 'FF55555A', shown)
            out += _text(82, 65, width, 30, '$INFO[ListItem.Property(tag)]', 'wd_lh_tag', 'FFD1D1D6', shown, align='center')
            out += _text(94 + width, 64, w - 422 - width, 36, '$INFO[ListItem.Label2]', 'wd_body', 'FF8E8E93', shown)
    out += _text(w - 58, 12, 32, 80, '\u203a', 'wd_tab', 'FF636366')
    if focused:
        out += focusring.image(0, 0, w, ROW, 32, ident)
    return out


def _layouts(ident, focused, widths, provider=False):
    """`widths`: ((condition, width), ...): the same row beside a scroll bar and without one."""
    if len(widths) == 1:
        return _row(widths[0][1], ident, focused, provider)
    return ''.join('<control type="group">%s%s</control>' % (_v(shown), _row(w, ident, focused, provider)) for shown, w in widths)


def _list(ident, y, rows, widths, moves, provider=False, bar=None):
    arrows = ''.join('<on%s>%d</on%s>' % (way, target, way) for way, target in moves)
    wide = max(w for _, w in widths)
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><scrolltime>200</scrolltime>'
            '%s%s<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
            % (ident, MX, y, wide, rows * PITCH, arrows, '<pagecontrol>%d</pagecontrol>' % bar if bar else '', wide, PITCH,
               _layouts(ident, False, widths, provider), wide, PITCH, _layouts(ident, True, widths, provider)))


def _card(y, rows, scrolls=True):
    """The rounded card behind a list, as tall as the rows it shows, with the lines between them."""
    out = ''
    sizes = [(n, MW, ' + ' + _empty('lh.scroll') if scrolls else '') for n in range(1, rows + 1)]
    if scrolls:
        sizes.append((rows, NARROW, ' + ' + _set('lh.scroll')))
    for n, w, extra in sizes:
        shown = _eq('lh.rows', str(n)) + extra
        inner = k.box(MX, y, w, n * PITCH - 2, 'lh_r36.png', k.CARD, 36)
        inner += ''.join(_line(MX, y + i * PITCH - 2, w, 'FF2A2A2C') for i in range(1, n))
        out += '<control type="group">%s%s</control>' % (_v(shown), inner)
    return out


def _bar(y, h, list_id):
    return ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>12</width><height>%d</height><orientation>vertical</orientation>'
            '<texturesliderbackground colordiffuse="FF1C1C1E">%swhite.png</texturesliderbackground><texturesliderbar colordiffuse="FF8E8E93">%swhite.png</texturesliderbar>'
            '<texturesliderbarfocus colordiffuse="FFFFFFFF">%swhite.png</texturesliderbarfocus><textureslidernib /><textureslidernibfocus /><showonepage>false</showonepage>'
            '<onleft>%d</onleft><visible>%s</visible></control>' % (BAR, MX + MW - 12, y, h, p.MEDIA, p.MEDIA, p.MEDIA, list_id, _set('lh.scroll')))


def _up(n, shown):
    """What stands under a list moves up when the list has fewer rows than it could."""
    return '<animation effect="slide" end="0,-%d" time="0" condition="%s">Conditional</animation>' % (n, shown)


def _header():
    return _text(172, 30, 1500, 108, own('lh.title'), 'wd_v12_page', k.WHITE)


def _caption(name):
    return _text(MX + 8, 154, MW, 36, '[B]%s[/B]' % own(name), 'wd_l_cap', k.GREY)


def _note():
    return _words(MX, 420, MW, 120, own('lh.note'), 'wd_pe_bio', k.SOFT, _set('lh.note'), align='center')


def home_xml():
    body = _header() + _hero()
    body += _filters(FIVE)
    body += _button(MAIN)
    body += k.button(MAIN, CX, WHITE_Y, CW, 92, 32, _set('lh.button'), up=MENU[3], right=VIEW, moves=[('right', FIVE, _empty('lh.view'))])
    body += _caption('lh.cap') + _card(200, 5, scrolls=False)
    body += _list(FIVE, 200, 5, ((None, MW),), (('up', BACK), ('down', VIEW), ('left', MENU[0])))
    y = 200 + 5 * PITCH + 18
    slides = ''.join(_up((5 - n) * PITCH, _eq('lh.rows', str(n))) for n in range(1, 5))
    view = _capsule(y, MX, MW, 96, k.RAISED, k.WHITE, own('lh.view'), _set('lh.view'))
    view += k.button(VIEW, MX, y, MW, 96, 32, _set('lh.view'), up=FIVE, left=MAIN)
    body += '<control type="group">%s%s</control>' % (slides, view) + _note()
    back = '<ondown>%d</ondown><ondown>%d</ondown><onright>%d</onright>' % (FIVE, MENU[0], FIVE)
    return k.page('Link history, the newest five', FIVE, body, back)


def all_xml():
    body = _header() + _hero()
    body += _filters(LIST)
    body += _button(MAIN)
    body += k.button(MAIN, CX, WHITE_Y, CW, 92, 32, _set('lh.button'), up=MENU[3], right=LIST)
    widths = ((_empty('lh.scroll'), MW), (_set('lh.scroll'), NARROW))
    rows = _card(200, 7) + _list(LIST, 200, 7, widths, (('up', BACK), ('down', LIST), ('left', MENU[0]), ('right', BAR)), bar=BAR) + _bar(200, 7 * PITCH - 2, LIST)
    body += _caption('lh.cap')
    body += '<control type="group">%s%s</control>' % (_up(48, _empty('lh.cap')), rows) + _note()
    back = '<ondown>%d</ondown><ondown>%d</ondown><onright>%d</onright>' % (LIST, MENU[0], LIST)
    return k.page('Link history, all links', LIST, body, back)


def _facts(y, rows):
    out = ''
    for label, value, at, condition in rows:
        out += _text(MX + 36, y + at, 290, 40, label, 'wd_v12_text', 'FF8E8E93', condition)
        out += _text(MX + 336, y + at, MW - 372, 40, '[B]%s[/B]' % value, 'wd_v12_text', k.WHITE, condition)
    return out


def link_xml():
    body = _header() + _hero()
    top = WHITE_Y - 20 - (2 * 90 - 2)
    card = k.box(CX, top, CW, 2 * 90 - 2, 'lh_r32.png', k.RAISED, 32)
    for n, label in enumerate((own('lh.open'), 'Remove from history')):
        y = top + n * 90
        card += _menu_row(y, n, '', 88, MENU[n], MENU[0] if n else BACK, MAIN if n else MENU[1], PROVIDERS, not n, bool(n))
        card += _text(CX + 32, y, CW - 100, 88, '[B]%s[/B]' % label, 'wd_v12_row', k.WHITE)
        card += _text(CX + CW - 50, y, 26, 84, '\u203a', 'wd_tab', 'FF636366')
    body += card
    body += _button(MAIN)
    body += k.button(MAIN, CX, WHITE_Y, CW, 92, 32, up=MENU[1], right=PROVIDERS)
    # the file and the film; a long file name is written smaller, on two lines
    body += k.box(MX, HY, MW, 146, 'lh_r36.png', k.CARD, 36)
    body += _facts(HY, (('File', own('lh.file'), 28, _empty('lh.long')), (own('lh.what'), own('lh.film'), 78, _empty('lh.long'))))
    body += _text(MX + 36, HY + 30, 290, 40, 'File', 'wd_v12_text', 'FF8E8E93', _set('lh.long'))
    body += _words(MX + 336, HY + 18, MW - 372, 68, '[B]%s[/B]' % own('lh.file'), 'wd_v12_small', k.WHITE, _set('lh.long'))
    body += _facts(HY, ((own('lh.what'), own('lh.film'), 94, _set('lh.long')),))
    body += _caption_at(322, 'lh.found')
    widths = ((_empty('lh.scroll'), MW), (_set('lh.scroll'), NARROW))
    body += _card(368, 4)
    body += _list(PROVIDERS, 368, 4, widths, (('up', BACK), ('down', PROVIDERS), ('left', MENU[0]), ('right', BAR)), provider=True, bar=BAR)
    body += _bar(368, 4 * PITCH - 2, PROVIDERS)
    y = 834
    facts = k.box(MX, y, MW, 196, 'lh_r36.png', k.CARD, 36)
    facts += _facts(y, (('First found', own('lh.first'), 28, ''), ('Last seen', own('lh.seen'), 78, ''), ('Times seen', own('lh.times'), 128, '')))
    body += '<control type="group">%s%s</control>' % (''.join(_up((4 - n) * PITCH, _eq('lh.rows', str(n))) for n in range(1, 4)), facts)
    back = '<ondown>%d</ondown><ondown>%d</ondown><onright>%d</onright>' % (PROVIDERS, MENU[0], PROVIDERS)
    return k.page('Link history, one link', PROVIDERS, body, back)


def _caption_at(y, name):
    return _text(MX + 8, y, MW, 36, '[B]%s[/B]' % own(name), 'wd_l_cap', k.GREY)


def install(skin):
    return k.place(skin, {HOME_PAGE: home_xml(), ALL_PAGE: all_xml(), LINK_PAGE: link_xml()}, PICTURES, FONTS)
