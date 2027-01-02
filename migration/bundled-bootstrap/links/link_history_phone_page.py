"""portrait/IOSPhoneLinks.xml, IOSPhoneAllLinks.xml, IOSPhoneLink.xml: Link history on a phone, iPhone and Android (board v1.5/mobile-21, approved by Sir): each row is the link itself. What the
pages say and do is link_history_view.py and link_history_page.py, the same as on Windows; here is only the phone's layout.

Properties: lh.* (link_history_view.KEYS) and lh.bare: All links with no filter shows the list alone, as the board has it. Rows: label, label2, word, tone, tag, tagw, action, last."""
from links_phone_parts import BLACK, CARD, COLOUR, FADE, GREY, LINE, PICKED, RAISED, TILE, WHITE, Y0, Kit, both, group, has, is_, no, prop, see

WINDOWS = {'home': 'IOSPhoneLinks.xml', 'all': 'IOSPhoneAllLinks.xml', 'link': 'IOSPhoneLink.xml'}
HOME, LIST, PROVIDERS, BARE = 63, 61, 62, 64      # the Windows page's three lists, and the list alone
MAIN, STOP, VIEW, MENU = 71, 72, 70, (9851, 9852, 9853, 9854)
HEAD, MENU_ROW, BUTTON, ROW = 210, 116, 128, 150
ROWS = {HOME: 5, LIST: 5, PROVIDERS: 5, BARE: 12}      # how many rows each list shows at once
PILL = {'2': 60, '4': 92, '5': 108}                    # how wide a quality's small pill is (link_history_view.tag_of)
ICON = {'clock': 'clock', 'link': 'link', 'broken': 'no', 'spin': 'spin'}
LINE_LETTERS = 34          # of a file name on the page of one link
NOT_LAST = 'String.IsEmpty(ListItem.Property(last))'


def bare(screen, chosen, provider):
    return screen == 'all' and not chosen and not provider


def list_of(screen, chosen, provider):
    """The list a screen fills."""
    return BARE if bare(screen, chosen, provider) else {'home': HOME, 'all': LIST, 'link': PROVIDERS}[screen]


def file_lines(name):
    """A file name has no spaces, so Kodi would not break it: two lines, parted at a dot near the end of the first."""
    if len(name) <= LINE_LETTERS:
        return name
    at = max(name.rfind(mark, LINE_LETTERS // 2, LINE_LETTERS) for mark in '. -_') + 1 or LINE_LETTERS
    rest = name[at:]
    return '%s[CR]%s' % (name[:at], rest if len(rest) <= LINE_LETTERS else rest[:LINE_LETTERS - 1] + '\u2026')


def _row(k, film):
    w = k.w

    def layout(focused):
        p, item = k.p, lambda name: 'String.IsEqual(ListItem.Property(%s),%s)' % name
        out = k.pic(0, 0, w, ROW, 'hl.png', '1FFFFFFF', '', 44) if focused else ''
        out += ''.join(k.pic(36, ROW // 2 - 12, 24, 24, 'avatar.png', colour, item(('tone', tone))) for tone, colour in COLOUR.items() if tone in 'gry')
        more = '!String.IsEmpty(ListItem.Property(action))'
        end = w - 36 if film else w - 84      # a provider's row leads on: its word stands before the arrow
        out += k.text(90, 18, end - 90 - 236, 60, '$INFO[ListItem.Label]', 'p_tile' if film else 'p_row', WHITE)
        if film:
            for size, wide in PILL.items():
                here = item(('tagw', size))
                out += (k.pic(90, 86, wide, 40, 'badge6.png', 'FF636366', here, 6) + k.pic(92, 88, wide - 4, 36, 'badge6.png', CARD, here, 6) +
                        k.text(90, 86, wide, 40, '[B]$INFO[ListItem.Property(tag)][/B]', 'p_cap', 'FFD1D1D6', 'center', here) +
                        k.text(90 + wide + 14, 80, end - 90 - wide - 14 - 236, 50, '$INFO[ListItem.Label2]', 'p_foot', GREY, cond=here))
        out += k.text(90, 80, end - 90 - 250, 50, '$INFO[ListItem.Label2]', 'p_foot', GREY, cond='String.IsEmpty(ListItem.Property(tagw))')
        # Kodi parts two labels that meet at the middle of their boxes, so the word's box is wide and the name's ends before it
        out += ''.join(k.text(end - 240, ROW // 2 - 33, 240, 66, '$INFO[ListItem.Property(word)]', 'p_foot_b', colour, 'right', item(('tone', tone))) for tone, colour in COLOUR.items() if tone in 'gry')
        if not film:
            out += p.icon(w - 56, ROW // 2 - 17, 34, 'chevron-right.png', 'FF636366', see(more))
        return out + k.pic(36, ROW - 2, w - 36, 2, 'white.png', LINE, NOT_LAST)
    return layout


def _listing(k, ident, top, up, down, film=True):
    rows, layout = ROWS[ident], _row(k, film)
    count = lambda n: ('Integer.IsGreaterOrEqual' if n == rows else 'Integer.IsEqual') + '(Container(%d).NumItems,%d)' % (ident, n)
    return (''.join(k.card(k.x, top, k.w, n * ROW, CARD, count(n)) for n in range(1, rows + 1)) +
            '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><onup>%d</onup><ondown>%d</ondown><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">200</scrolltime><itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout></control>'
            % (ident, k.x, top, k.w, rows * ROW, up, down, ROW, k.w, layout(False), ROW, k.w, layout(True)) +
            k.pic(k.x, top + rows * ROW - 2, k.w, 2, 'white.png', k.p.BG))      # a long list's lowest row in view keeps its line inside the card


def _hero(k, menu):
    """The card on top: icon, words, a menu and the button. -> (xml, where it ends)."""
    x, w, ix, iw, p = k.x, k.w, k.ix, k.iw, k.p
    top, by = Y0 + HEAD, Y0 + HEAD + len(menu) * MENU_ROW + 20
    out = ''
    for with_button in (True, False):
        high = HEAD + len(menu) * MENU_ROW + (20 + BUTTON if with_button else 0) + 36
        out += ''.join(k.card(x, Y0, w, high, fade, both(is_('lh.tone', tone), has('lh.button') if with_button else no('lh.button'))) for tone, fade in FADE.items())
    for tone, colour in COLOUR.items():
        out += k.pic(ix, Y0 + 40, 130, 130, 'tile100.png', TILE[tone], is_('lh.tone', tone))
        out += ''.join(p.image(ix + 28, Y0 + 68, 74, 74, p.MEDIA + 'pv_i_%s.png' % picture, colour, see(both(is_('lh.tone', tone), is_('lh.icon', name))), aspect='>keep') for name, picture in ICON.items())
    out += k.text(ix + 160, Y0 + 36, iw - 160, 70, prop('lh.head'), 'p_h2', WHITE) + k.lines(ix + 160, Y0 + 104, iw - 160, 92, prop('lh.sub'), 'p_foot', GREY)
    out += k.card(ix, top, iw, len(menu) * MENU_ROW, RAISED)
    for n, (words, count, tone, sel) in enumerate(menu):
        y = top + n * MENU_ROW
        if sel:
            out += k.card(ix, y, iw, MENU_ROW, PICKED, is_('lh.sel', sel))
        if tone:
            out += k.pic(ix + 32, y + MENU_ROW // 2 - 12, 24, 24, 'avatar.png', COLOUR[tone])
        out += k.text(ix + (82 if tone else 32), y, iw - (320 if count else 110), MENU_ROW, words, 'p_row', WHITE) + (k.text(ix + iw - 250, y, 180, MENU_ROW, count, 'p_row', WHITE, 'right') if count else '')
        out += p.icon(ix + iw - 50, y + MENU_ROW // 2 - 15, 30, 'chevron-right.png', 'FF636366') + k.press(MENU[n], ix, y, iw, MENU_ROW)
        if n < len(menu) - 1:
            out += k.pic(ix, y + MENU_ROW - 2, iw, 2, 'white.png', LINE)
    out += k.wide(MAIN, ix, by, iw, prop('lh.button'), WHITE, BLACK, is_('lh.button.k', 'white')) + k.wide(STOP, ix, by, iw, prop('lh.button'), 'FF3A3A3C', WHITE, is_('lh.button.k', 'stop'))
    return out, by + BUTTON + 36


FILTERS = (('All', prop('lh.n.all'), '', 'all'), ('Working', prop('lh.n.g'), 'g', 'g'), ('Broken', prop('lh.n.r'), 'r', 'r'), ('Not checked', prop('lh.n.y'), 'y', 'y'))


def home(p):
    k = Kit(p)
    out, end = _hero(k, FILTERS)
    out += k.text(k.x + 14, end + 8, k.w - 28, 56, prop('lh.cap'), 'p_foot_b', GREY) + _listing(k, HOME, end + 68, MAIN, VIEW)
    out += k.lines(k.x + 40, end + 40, k.w - 80, 140, prop('lh.note'), 'p_sub', GREY)
    view = lambda n: k.wide(VIEW, k.x, end + 68 + n * ROW + 20, k.w, prop('lh.view'), RAISED, WHITE, both(has('lh.view'), ''), 112)
    # "View all" follows the last row
    out += group(view(ROWS[HOME]), '', ''.join('<animation effect="slide" end="0,%d" time="0" condition="%s">Conditional</animation>' % ((n - ROWS[HOME]) * ROW, is_('lh.rows', n)) for n in range(1, ROWS[HOME])))
    return k.window(k.fit(out) + k.heading(prop('lh.title')), HOME, 'Link history (board v1.5/mobile-21), drawn by link_history_phone_page.py')


def all_links(p):
    k = Kit(p)
    out, end = _hero(k, FILTERS)
    out += _listing(k, LIST, end + 26, MAIN, LIST) + k.lines(k.x + 40, end + 40, k.w - 80, 140, prop('lh.note'), 'p_sub', GREY)
    alone = _listing(k, BARE, Y0, 9001, BARE) + k.lines(k.x + 40, Y0 + 20, k.w - 80, 140, prop('lh.note'), 'p_sub', GREY)
    return k.window(group(k.fit(out), no('lh.bare')) + group(alone, has('lh.bare')) + k.heading(prop('lh.title')), LIST, 'All links (board v1.5/mobile-21), drawn by link_history_phone_page.py')


def one_link(p):
    k = Kit(p)
    out, y = _hero(k, ((prop('lh.open'), '', '', ''), ('Remove from history', '', '', '')))
    y += 26
    out += k.card(k.x, y, k.w, 184, CARD)
    for words, value, top, high in (('File', 'lh.file', 14, 98), (prop('lh.what'), 'lh.film', 116, 54)):
        out += k.text(k.ix, y + top, 200, 54, words, 'p_foot', GREY) + k.p.textbox(k.ix + 210, y + top + 6, k.iw - 210, high, prop(value), 'p_foot_b', WHITE)
    y += 184 + 18
    out += k.text(k.x + 14, y, k.w - 28, 56, prop('lh.found'), 'p_foot_b', GREY) + _listing(k, PROVIDERS, y + 60, MAIN, PROVIDERS, film=False)
    return k.window(k.fit(out) + k.heading(prop('lh.title')), PROVIDERS, 'Link (board v1.5/mobile-21), drawn by link_history_phone_page.py')


def files(p):
    return {WINDOWS['home']: home(p), WINDOWS['all']: all_links(p), WINDOWS['link']: one_link(p)}
