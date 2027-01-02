"""Windows-only landscape Home adapter over the existing Kodi/Fuse skin.

Imports shared palette, glyphs and capsule/image helpers unchanged. Does not run
or modify the iOS generator. Metadata paths remain shared backend contracts.
"""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
sys.path.insert(0, str(Path(__file__).resolve().parent))
import focusring
from reimagined_wordsui import X, maybe

# Desktop coordinates: the portrait typography is about twice as dense in its
# safe-area canvas. These Inter sizes retain hierarchy on a 1920x1080 canvas.
FONTS = [('wd_title', 'Inter-Bold.ttf', 64), ('wd_heading', 'Inter-Bold.ttf', 34),
         ('wd_body', 'Inter-Regular.ttf', 26), ('wd_button', 'Inter-Bold.ttf', 26),
         ('wd_caption', 'Inter-Regular.ttf', 22),
         ('wd_action', 'Inter-Bold.ttf', 32), ('wd_page', 'Inter-Bold.ttf', 46),
         ('wd_s_title', 'Inter-Bold.ttf', 56), ('wd_s_label', 'Inter-Bold.ttf', 28), ('wd_s_chip', 'Inter-Bold.ttf', 20),
         ('wd_s_name', 'Inter-Bold.ttf', 17), ('wd_s_year', 'Inter-Regular.ttf', 15),
         ('wd_score', 'Inter-Bold.ttf', 140), ('wd_clock', 'Inter-Bold.ttf', 54),
         ('wd_s_row', 'Inter-Bold.ttf', 28), ('wd_s_sub', 'Inter-Regular.ttf', 18), ('wd_s_cap', 'Inter-Bold.ttf', 15),
         ('wd_v12_name', 'Inter-Bold.ttf', 33), ('wd_v12_body', 'Inter-Regular.ttf', 33),
         ('wd_v12_title', 'Inter-Bold.ttf', 40), ('wd_v12_row', 'Inter-Bold.ttf', 30), ('wd_v12_small', 'Inter-Regular.ttf', 24), ('wd_v12_text', 'Inter-Regular.ttf', 28),
         ('wd_v12_page', 'Inter-Bold.ttf', 56), ('wd_v12_head', 'Inter-Bold.ttf', 52), ('wd_v12_tip', 'Inter-Regular.ttf', 30), ('wd_v12_opt', 'Inter-Bold.ttf', 36), ('wd_tab', 'Inter-Bold.ttf', 38),
         # the person page (board person-01)
         ('wd_pe_name', 'Inter-Bold.ttf', 66), ('wd_pe_facts', 'Inter-Regular.ttf', 25), ('wd_pe_bio', 'Inter-Regular.ttf', 27), ('wd_pe_more', 'Inter-Bold.ttf', 24),
         ('wd_pe_head', 'Inter-Bold.ttf', 42), ('wd_pe_story', 'Inter-Regular.ttf', 29)]   # the 1.2 boards' 11 px x 3 (capsule.NAME_FONT, BODY_FONT)
# Kodi spaces a text box's lines by the font (Inter: about 1.21 x its size); the text reader's board sets 1.55 x 14 px = 43 px a line at 28 px.
LINESPACING = {'wd_v12_text': '1.27', 'wd_v12_tip': '1.24', 'wd_pe_bio': '1.255', 'wd_pe_story': '1.31'}   # the boards' notes run 1.5 lines: 45 px a line at 30 px


def label(x, y, w, h, text, font='wd_body', color=p.WHITE, extra=''):
    return p.label(x, y, w, h, text, font, color, 'left', extra)


def button(ident, x, y, w, text, action, primary=False, extra='', glyph=''):
    value = p.pill_button(ident, x, y, w, 72, text, [('', action)], 'primary' if primary else 'glass', extra=extra, glyph=glyph, inline=bool(glyph))
    # Same shared capsule; add desktop focus feedback without changing iOS.
    return value.replace('p_btn', 'wd_button').replace('</control></control>',
        '<animation effect="fade" start="100" end="75" time="100" condition="Control.HasFocus(%d)">Conditional</animation></control></control>' % ident)


def content(ident, x, y, width, height, source, item_w, item_h, item, up, down, target='videos', visible=''):
    """A horizontal list. up/down: a control id, or ready-made <onup>/<ondown> elements (several, with conditions)."""
    nav = lambda tag, value: value if isinstance(value, str) else '<%s>%d</%s>' % (tag, value, tag)
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s'
        '<orientation>horizontal</orientation>%s%s'
        '<scrolltime tween="cubic" easing="out">220</scrolltime>'
        '<itemlayout width="%d" height="%d">%s</itemlayout>'
        '<focusedlayout width="%d" height="%d">%s</focusedlayout>'
        '<content target="%s">%s</content></control>') % (
        ident, x, y, width, height, visible, nav('onup', up), nav('ondown', down), item_w, item_h, item(False), item_w, item_h, item(True), target, p.e(source))


def scrollbar(ident, top, height, visible=''):
    """A slim scroll bar at the right edge that the mouse can drag or click (PC test: the wheel did nothing, owner: "a slim bar people can use"). It shows only when
    the page is longer than the screen, is faint until the pointer is over it, and is linked from the scrolling control's `pagecontrol`."""
    tex = lambda tag, colour: '<%s colordiffuse="%s">%swhite.png</%s>' % (tag, colour, p.MEDIA, tag)
    return ('<control type="scrollbar" id="%d"><left>1902</left><top>%d</top><width>10</width>%s%s%s%s%s<textureslidernib /><textureslidernibfocus />'
            '<orientation>vertical</orientation><showonepage>false</showonepage>%s</control>'
            % (ident, top, ('<height>%d</height>' % height) if height else '<bottom>10</bottom>', tex('texturesliderbackground', '12FFFFFF'), tex('texturesliderbar', '55FFFFFF'), tex('texturesliderbarfocus', 'CCFFFFFF'),
               '', ('<visible>%s</visible>' % visible) if visible else ''))


def marked(ident):
    """True while row `ident` is the focused one, and also while the long-press menu is open over it. A dialog takes the focus, so Control.HasFocus(ident) turns false and the
    pressed poster lost its rim (PC test: "no focus rim on the poster when you right click and the menu shows"); the row records itself in a Home property when it gets focus."""
    return 'Control.HasFocus(%d) | [Window.IsVisible(contextmenu) + String.IsEqual(Window(Home).Property(%s),%d)]' % (ident, MENU_ROW, ident)


EDGE_FIRST = 6     # the first shown row is one of the first six (the rows above it are the empty ones)
EDGE_SKIP = 4      # the next shown row is at most four after it
EDGE_TOP = 1060    # where the strip starts: under the last row that lies wholly on screen (rows end at 1050 on a 1080 canvas), over whatever peeks in below it on a taller one


def edge_scroller(ident, visible, rows, tab):
    """Kodi sends the mouse only to a column child that lies wholly inside the column, so the row that peeks in at the bottom of a screen taller than 16:9 (owner, 3:2: "tap Society of
    the Snow and it won't work if you're scrolled at top") never reacted until the page was scrolled. While no row has focus (the page is at the top), an invisible strip over that edge
    takes the pointer and moves focus to the second row that is shown (empty rows are hidden), which scrolls the column until that row is wholly inside; its posters then answer the mouse
    and the strip is gone (a row has focus). Kodi caches a condition within a frame, so each move stands alone instead of counting through earlier ones. Nothing is drawn.

    The strip is there only while one of those moves fits. At a start the rows are still empty, and with the pointer resting on that edge the strip took the focus, moved it nowhere
    and had no arrows, so the keys were dead (1.4 test, 2026-12-27). Its arrows lead somewhere too: up, left and right to the page's tab, down to the first shown row."""
    none_focused = ''.join(' + !Control.HasFocus(%d)' % row for row in rows)
    after, moves = '', []
    for a in range(min(EDGE_FIRST, len(rows))):
        for b in range(a + 1, min(a + 1 + EDGE_SKIP, len(rows))):
            before = ''.join('!%s + ' % seen(earlier) for earlier in rows[:a])
            gap = ''.join(' + !' + seen(between) for between in rows[a + 1:b])
            moves.append('%s%s + %s%s' % (before, seen(rows[a]), seen(rows[b]), gap))
            after += '<onfocus condition="%s">SetFocus(%d)</onfocus>' % (moves[-1], rows[b])
    after += '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright>' % (tab, tab, tab)
    for a in range(min(EDGE_FIRST, len(rows))):
        after += '<ondown condition="%s%s">%d</ondown>' % (''.join('!%s + ' % seen(earlier) for earlier in rows[:a]), seen(rows[a]), rows[a])
    return ('<control type="button" id="%d"><left>0</left><top>%d</top><width>1890</width><bottom>0</bottom><label></label><texturefocus></texturefocus><texturenofocus></texturenofocus>'
            '<visible>%s%s + [%s]</visible>%s</control>' % (ident, EDGE_TOP, visible, none_focused, ' | '.join('[%s]' % move for move in moves), after))


# The rows (board pages-01, approved by Sir 2026-12-26 "yeah thats nice"): whole cards from 72 to 1848, like the rows under the episodes (show.ROW_LOOK), so nothing lies under
# the drag bar. wide: (picture width, height, one card's step, cards in view, the picture's place inside its item, the row's height in the column without the gap).
# Kodi scrolls a list by whole cards and never draws the next one at rest when the list is exactly `in view` steps wide; it starts RING or more before the first picture,
# or the white ring round the picked card is cut off.
LOOK = {False: (234, 351, 257, 7, 11, 470), True: (336, 189, 360, 5, 10, 328)}
ROW_LEFT, ROW_RIGHT, RING = 72, 1848, 10
ROW_LIST, ROW_PIC = 58, 10  # the list's top under the row's title; the picture's top inside its item (68 together)
ARROW = 52


def ring(wide, extra):
    w, h, _, _, pad, _ = LOOK[wide]
    return p.image(pad - RING, ROW_PIC - RING, w + 2 * RING, h + 2 * RING, p.MEDIA + 'show_ring_%s.png' % ('videos' if wide else 'posters'), p.WHITE, extra)


def card(focused=False, ident=None):
    """Continue Watching: the picture with how far it is, the name, and "S1 E4 · 21m left" under it (the watch add-on writes that line)."""
    w, h, _, _, x, _ = LOOK[True]
    y = ROW_PIC
    xml = p.image(x, y, w, h, p.MEDIA + 'white.png', p.SURFACE, diffuse=p.MEDIA + 'thumb_mask.png')
    # The card's picture: the landscape art, else the backdrop, else the poster (a Continue Watching item can arrive with only a poster; it drew blank).
    for key, shown in (('landscape', '!String.IsEmpty(ListItem.Art(landscape))'),
                       ('fanart', 'String.IsEmpty(ListItem.Art(landscape)) + !String.IsEmpty(ListItem.Art(fanart))'),
                       ('poster', 'String.IsEmpty(ListItem.Art(landscape)) + String.IsEmpty(ListItem.Art(fanart))')):
        xml += p.image(x, y, w, h, '$INFO[ListItem.Art(%s)]' % key, extra='<visible>%s</visible>' % shown, aspect='>scale',
                       diffuse=p.MEDIA + 'thumb_mask.png', background=True)
    xml += ('<control type="progress"><left>%d</left><top>%d</top><width>%d</width><height>7</height><visible>Integer.IsGreater(ListItem.PercentPlayed,0)</visible>'
            '<info>ListItem.PercentPlayed</info><texturebg colordiffuse="59FFFFFF">%swhite.png</texturebg>'
            '<midtexture colordiffuse="FFFFFFFF">%swhite.png</midtexture></control>') % (x + 16, y + h - 21, w - 32, p.MEDIA, p.MEDIA)
    if focused:
        xml += ring(True, '<visible>%s</visible>' % marked(ident) if ident else '')
    return xml + names(x, y + h + 12, w, 'ListItem')


def names(x, y, w, item):
    return (label(x, y, w, 33, '$INFO[%s.Label]' % item, 'wd_caption') +
            label(x, y + 33, w, 33, '$INFO[%s.Property(KodiIOS.Left)]' % item, 'wd_caption', p.GREY, '<visible>!String.IsEmpty(%s.Property(KodiIOS.Left))</visible>' % item) +
            label(x, y + 33, w, 33, '$INFO[%s.Year]' % item, 'wd_caption', p.GREY, '<visible>String.IsEmpty(%s.Property(KodiIOS.Left))</visible>' % item))


def poster(focused=False, ident=None):
    """The poster with its name on one line ("..." when it is longer: every row stays the same height). Kodi draws the SELECTED item of a row that has lost focus in the focused
    layout too, so with `ident` (the row's list id) the ring shows only while that row has focus (PC agent: "a stale rim stays on the previous row, two posters show a rim at once")."""
    w, h, _, _, x, _ = LOOK[False]
    xml = p.image(x, ROW_PIC, w, h, '$INFO[ListItem.Art(poster)]', aspect='>scale', diffuse=p.MEDIA + 'poster_mask.png', background=True)
    if focused:
        xml += ring(False, '<visible>%s</visible>' % marked(ident) if ident else '')
    return xml + label(x, ROW_PIC + h + 14, w, 34, '$INFO[ListItem.Label]', 'wd_caption')


def arrows(ident):
    """A row's two round arrows at the end of its title: one full row each, faded at that end, gone when everything fits. Mouse and finger; the keys never go there."""
    nav = '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % ((ident,) * 4)
    out = ''
    for number, ready, x, glyph, command in ((ident + 2000, 'Container(%d).HasPrevious' % ident, ROW_RIGHT - ARROW - 66, 'chevron-left.png', 'pageup'),
                                             (ident + 3000, 'Container(%d).HasNext' % ident, ROW_RIGHT - ARROW, 'chevron-right.png', 'pagedown')):
        out += ('<control type="group"><animation effect="fade" start="100" end="35" time="0" condition="!%s">Conditional</animation>'
                '<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><label></label>'
                '<texturefocus colordiffuse="FF48484A">%savatar_s.png</texturefocus><texturenofocus colordiffuse="FF2C2C2E">%savatar_s.png</texturenofocus>'
                '<enable>%s</enable><onclick>SetFocus(%d)</onclick><onclick>Action(%s)</onclick>%s</control>%s</control>'
                % (ready, number, x, ARROW, ARROW, p.MEDIA, p.MEDIA, ready, ident, command, nav, p.icon(x + 14, 14, 24, p.ICONS + glyph, p.WHITE)))
    return '<control type="group"><visible>%s + [Container(%d).HasNext | Container(%d).HasPrevious]</visible>%s</control>' % (seen(ident), ident, ident, out)


def name_keys(ident):
    """Down from a Continue Watching picture goes to the bar of that same card (the keys only: the wheel and a swipe are Down too, and go on down the page)."""
    count = LOOK[True][3]
    return ''.join('<ondown condition="%s + Integer.IsEqual(Container(%d).Position,%d)">%d</ondown>' % (WHEEL_NOW, ident, slot, ident + 1000 + 100 * slot) for slot in range(count))


def _moves(tag, condition, *builtins):
    return ''.join('<%s condition="%s">%s</%s>' % (tag, condition, b, tag) if condition else '<%s>%s</%s>' % (tag, b, tag) for b in builtins)


def name_buttons(ident, up, down):
    """Continue Watching (Sir, 2026-12-26: "if they click the name of the show or this area it bring them to the show page ... if they tap the video box above it it brings them to
    the video like normal"): the two lines under each picture are a button of their own, over the list. Chosen, they light up with a small arrow and the white ring. A show
    opens its page, a film its own page; never the video (Enter on the picture still plays). The keys reach them too (Sir, 2026-12-27: "THIS part doesnt select via d pad"):
    Down from a picture, Up back to it, Left and Right to the neighbour's (the row moves on by one card at its edge, never onto an empty place), Down again to the next row.
    The wheel and a swipe arrive as Up / Down and never stop here. `up` / `down`: what Up and Down do on the row."""
    w, h, step, count, pad, _ = LOOK[True]
    y = ROW_LIST + ROW_PIC + h + 6
    out = ''
    for slot in range(count):
        number, x = ident + 1000 + 100 * slot, ROW_LEFT + step * slot
        item = 'Container(%d).ListItemPosition(%d)' % (ident, slot)
        path = '%s.Property(KodiIOS.ShowPath)' % item
        on = 'Control.HasFocus(%d)' % number
        # the row's own selection goes with the bar, so Up returns to the same card
        if slot:
            left = _moves('onleft', '', 'SetFocus(%d,%d)' % (ident, slot - 1), 'SetFocus(%d)' % (number - 100))
        else:
            left = _moves('onleft', 'Container(%d).HasPrevious' % ident, 'SetFocus(%d,0)' % ident, 'Action(Left)', 'SetFocus(%d)' % number)
        if slot < count - 1:
            right = _moves('onright', '!String.IsEmpty(Container(%d).ListItemPosition(%d).Label)' % (ident, slot + 1), 'SetFocus(%d,%d)' % (ident, slot + 1), 'SetFocus(%d)' % (number + 100))
        else:
            right = _moves('onright', 'Container(%d).HasNext' % ident, 'SetFocus(%d,%d)' % (ident, slot), 'Action(Right)', 'SetFocus(%d)' % number)
        # Down on the last row stays on the bar; a wheel there goes back to the row
        last = '<ondown>%d</ondown>' % ident
        below = down[:-len(last)] + '<ondown condition="%s">%d</ondown>' % (WHEEL_NOW, number) + last if down.endswith(last) else down
        out += ('<control type="group"><visible>!String.IsEmpty(%s.Label)</visible>'
                '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>80</height><label></label>'
                '<texturefocus border="16" colordiffuse="%s">%sround_s.png</texturefocus><texturenofocus />'
                '<onclick condition="!String.IsEmpty(%s)">ActivateWindow(Videos,$ESCINFO[%s],return)</onclick>'
                '<onclick condition="String.IsEmpty(%s)">SetFocus(%d,%d)</onclick><onclick condition="String.IsEmpty(%s)">Action(Info)</onclick>'
                '<onup condition="%s">%d</onup>%s%s%s%s</control>%s<control type="group"><visible>%s</visible>%s%s</control></control>'
                % (item, number, x - 12, y, step, p.SURFACE2, p.MEDIA, path, path, path, ident, slot, path, WHEEL_NOW, ident, up, below, left, right,
                   focusring.image(x - 12, y, step, 80, 16, number), on, names(x, y + 6, w - 40, item),
                   p.icon(x + w - 28, y + 26, 28, p.ICONS + 'chevron-right.png', p.ACCENT)))
    return out


MENU_ROW = 'Portrait.MenuRow'            # the row that was focused last (the long-press menu's dialog cannot ask the page, so the row says it)
MENU_SHOW = 'Portrait.MenuShow'          # set while the focused item is a show
MENU_WIDE = 'Portrait.MenuWide'          # 1 for a row of cards (360 apart), 0 for posters (257 apart); the service adds Portrait.MenuSlot, the item's place across the row
TAB = 'Window(Home).Property(Portrait.Tab)'
HUB_BAR = 9900              # Each hub owns a bar; hidden columns must not overwrite the visible hub's range.
WHEEL_NOW = 'String.IsEmpty(Window(Home).Property(Windows.WheelNow))'     # set by input_feel for 0.6 s after a wheel notch or a touch swipe: those arrive as Up / Down too


def keyup(tab_id, stay):
    """Up from the top of a page: the arrow key goes to the tab button above (owner 2026-12-22: the arrow keys must work on Home). The wheel and a swipe are Up as well, and they
    must never land on the tab bar (owner 2026-12-11), so for 0.6 s after one of them Up stays where it is (`stay`)."""
    return '<onup condition="%s">%d</onup><onup>%d</onup>' % (WHEEL_NOW, tab_id, stay)


SHOWN = {'home': '![String.IsEqual(%s,movies) | String.IsEqual(%s,tv)]' % (TAB, TAB),
         'movies': 'String.IsEqual(%s,movies)' % TAB, 'tv': 'String.IsEqual(%s,tv)' % TAB}
TMDB = 'plugin://plugin.video.themoviedb.helper/?info=%s&tmdb_type=%s'
HEROES = {'home': 4000, 'movies': 14000, 'tv': 24000}      # the phone's own ids (portrait.HUB_OFFSET): the hero list; Play is +1, Info +2
TAB_IDS = {'home': 101, 'movies': 102, 'tv': 104}          # the tab buttons (Home, Movies, Live, TV, ...)
STYLE_CARD = 'card'
PAGED = re.compile(r'[&?]page=\d+$')
ICON = '[COLOR'


def fallback_hubs():
    """Used when the generated phone Home is not available (the fixture build and unit tests): a few TMDb Helper rows per hub."""
    def rows(kind, titles):
        return [(title, 'videos', TMDB % (info, kind), 'poster') for title, info in titles]
    resume = lambda kind: [('Continue Watching', 'videos', p.CONTINUE + kind + p.CONTINUE_STAMP, STYLE_CARD)]
    return {'home': {'hero': ('videos', TMDB % ('trending_week', 'movie')),
                     'rows': resume('all') + rows('movie', [('Popular Movies', 'popular')]) + rows('tv', [('Popular TV Shows', 'popular')])},
            'movies': {'hero': ('videos', TMDB % ('trending_week', 'movie')),
                       'rows': resume('movie') + rows('movie', [('Popular Movies', 'popular'), ('Top Rated', 'top_rated'), ('Now Playing', 'now_playing'), ('Coming Soon', 'upcoming')])},
            'tv': {'hero': ('videos', TMDB % ('trending_week', 'tv')),
                   'rows': resume('episode') + rows('tv', [('Popular TV Shows', 'popular'), ('Top Rated', 'top_rated'), ('Airing Today', 'airing_today'), ('On The Air', 'on_the_air')])}}


NEEDS_TRAKT = ('info=trakt_becauseyouwatched', 'info=trakt_recommendations')   # empty, and a "401 Unauthorised" pop-up, until Trakt is signed in


def needs_trakt(source, variables=''):
    """True when a row's source (a path, or a $VAR[...] naming one of the skin's cache variables) loads a Trakt-only list. The phone hides these rows until
    Trakt is signed in (trakt_rows.py, run by its service); the Windows page is built once, so it leaves them out."""
    text = source
    if source.startswith('$VAR[') and variables:
        name = source[len('$VAR['):source.index(']')]
        start = variables.find('<variable name="%s"' % name)
        if start >= 0:
            text = variables[start:variables.find('</variable>', start)]
    return any(marker in text for marker in NEEDS_TRAKT)


def parse_hubs(portrait_xml, variables=''):
    """The phone's own hubs (Home, Movies, TV) from its generated Home page: the hero source and every row, in order, with the same title, source and
    shape (poster or wide card). Same data, so every row the iPhone shows is here. Rows that are empty hide themselves, as on the phone."""
    root = ET.fromstring(portrait_xml)
    hubs = {}
    for group in root.iter('control'):
        ident = group.get('id') or ''
        key = {'3900': 'home', '13900': 'movies', '23900': 'tv'}.get(ident)
        if group.get('type') != 'group' or key is None:
            continue
        titles = {}
        for node in group.iter('control'):
            if node.get('type') == 'label' and node.get('id'):
                titles[int(node.get('id')) - 500] = (node.findtext('label') or '').split('  ' + ICON)[0].strip()
        hero, rows = None, []
        for node in group.iter('control'):
            if node.get('type') != 'list' or not node.get('id'):
                continue
            content = node.find('content')
            layout = node.find('itemlayout')
            if content is None or not (content.text or '').strip():
                continue
            number = int(node.get('id'))
            if number % 10000 != 4000 and needs_trakt(content.text.strip(), variables):
                continue
            if number % 10000 == 4000:
                hero = (content.get('target') or 'videos', content.text.strip())
            else:
                wide = layout is not None and int(layout.get('width') or 0) > 500
                rows.append((number, titles.get(number, ''), content.get('target') or 'videos', content.text.strip(), STYLE_CARD if wide else 'poster'))
        rows.sort(key=lambda row: row[0])
        if hero and rows:
            hubs[key] = {'hero': hero, 'rows': [row[1:] for row in rows]}
    return hubs if set(hubs) == {'home', 'movies', 'tv'} else None


def row_item(ident, wide):
    """The row's item layout, told which list it belongs to so the focus look follows that list's focus."""
    return (lambda focused: card(focused, ident)) if wide else (lambda focused: poster(focused, ident))


def movie_click(ident):
    """What a click on a Home row item does, written out instead of left to Kodi's default (PC agent, 2026-12-11: a click on a TV poster did nothing and the UI then
    stopped answering; the hero's Open button, an explicit ActivateWindow, worked).
    A MOVIE goes straight to "How would you like to get it?" (stream or download), the way the hero's Play does and the phone does: no title page for movies (owner).
    A SHOW opens its page with the episodes (the hero's Open). An EPISODE (a Continue Watching card) plays, as on the phone. Anything else keeps Kodi's default."""
    item = 'Container(%d).ListItem' % ident
    return ('<onclick condition="String.IsEqual(%s.DBType,movie)">PlayMedia($ESCINFO[%s.FileNameAndPath])</onclick>'
            '<onclick condition="String.IsEqual(%s.DBType,tvshow)">ActivateWindow(Videos,$ESCINFO[%s.FolderPath],return)</onclick>'
            '<onclick condition="String.IsEqual(%s.DBType,episode)">PlayMedia($ESCINFO[%s.FileNameAndPath])</onclick>'
            # An item with no DBType (a plain folder or file from a plugin) must still answer a click: open the folder, else play it.
            '<onclick condition="!String.IsEqual(%s.DBType,movie) + !String.IsEqual(%s.DBType,tvshow) + !String.IsEqual(%s.DBType,episode) + %s.IsFolder">'
            'ActivateWindow(Videos,$ESCINFO[%s.FolderPath],return)</onclick>'
            '<onclick condition="!String.IsEqual(%s.DBType,movie) + !String.IsEqual(%s.DBType,tvshow) + !String.IsEqual(%s.DBType,episode) + !%s.IsFolder">'
            'PlayMedia($ESCINFO[%s.FileNameAndPath])</onclick>' % ((item,) * 16))


def seen(ident):
    return 'Integer.IsGreater(Container(%d).NumItems,0)' % ident


# Home's own rows get their source when the window starts. The Movies and TV rows got theirs only after a tab click, and a hidden empty row is never fetched, so they were
# empty on first open (owner 2026-12-17: "why doesn't it apply the logic for home rows"). tab_rows.first_tabs marks both tabs seen right after Home's own rows are in, one after the
# other. Home's onload did it at once until 2026-12-31: 21 hidden lists then loaded with Home's 8, and a page opened meanwhile took 5.4 to 6.2 s instead of 2.2 (HOME PC).
ONCE = '!Player.HasVideo + !Window.Previous(fullscreenvideo) + !Window.Previous(videoosd) + String.IsEmpty(Window(Home).Property(Portrait.Warmed))'   # once per start, never after a stream
# Portrait.Warm is set once per start and stays: the Movies and TV columns are processed (drawn transparent, disabled) the whole time Home is shown, as Home's own column is, so
# their rows and pictures are loaded and kept before a tab is opened and switching tabs only shows what is already drawn (owner 2026-12-18: "not instant like home, why cant we
# apply the same logic"). It used to be cleared after WARM_TIME (6 s): Kodi then stopped processing the columns and let their pictures go, so the first tab open loaded them again.
# Home itself is not processed while a video plays, and tab_rows clears the tabs' Seen marks then, so the rows reload nothing behind a video.
SEEN_ON_LOAD = ('<onload condition="%s">SetProperty(Portrait.Warm,1,home)</onload>' % ONCE +
                '<onload condition="%s">SetProperty(Portrait.Warmed,1,home)</onload>' % ONCE)
WARM_TIME = None           # no longer cleared (see above)


def warm(key):
    """A column that is not shown is not processed, so its rows never fetched (a row hiding itself is not the same as its column hiding). For WARM_TIME after Home loads the Movies and
    TV columns count as shown, drawn fully transparent by unseen(), so every row fetches its saved listing before the tab is opened."""
    return '' if key == 'home' else ' | [!String.IsEmpty(Window(Home).Property(Portrait.Warm))]'


def unseen(key):
    if key == 'home':
        return ''
    shown = 'String.IsEqual(Window(Home).Property(Portrait.Tab),%s)' % key
    # Disabled while it only warms up: it takes no click and no focus, Home's own rows and buttons work from the first frame.
    return '<enable>%s</enable><animation effect="fade" start="100" end="0" time="0" condition="!%s">Conditional</animation>' % (shown, shown)


FILL = 'Portrait.Fill'      # = service.FILL
LOAD_WINDOW = '00:03'      # how long a tab's empty rows stay shown after its first open, so each can fetch its source


def wanted(key):
    """The Movies and TV rows take no source until the tab is open and marked seen (lazy_tab_rows). A row hidden for having no items is not processed, so a source that
    arrives after the tab opens was never fetched: the rows loaded only on Home's next init, which is why they were missing until Library and back (owner 2026-12-17).
    Until Portrait.Rows.<tab> is set (LOAD_WINDOW after the first open, or at once if rows are already there) the open tab's rows stay shown, empty or not, so each fetches.
    Empty rows must not keep showing after that: a shown empty row holds its 470 px in the column and pushes the real rows off the screen."""
    if key not in ('movies', 'tv'):
        # Home's own rows have no source while the first-open cover is up. When it goes, only rows with a preview strip were still processed: on a new profile the other five stayed
        # empty until Home was left and opened again (2026-12-31). The service sets FILL as it takes the cover off, for a few seconds.
        return ' | [!String.IsEmpty(Window(Home).Property(%s))]' % FILL
    return (' | [String.IsEqual(Window(Home).Property(Portrait.Tab),%s) + !String.IsEmpty(Window(Home).Property(Portrait.Seen.%s))'
            ' + String.IsEmpty(Window(Home).Property(Portrait.Rows.%s))]'
            ' | [!String.IsEmpty(Window(Home).Property(Portrait.Warm)) + !String.IsEqual(Window(Home).Property(Portrait.Tab),%s)]' % (key, key, key, key))   # warm only while the tab is not the one shown: an empty row on the shown tab would hold its 470 px


def open_rows(key):
    """What a click on the Movies or TV pill does about the rows: start the window when none has loaded yet, otherwise end it now."""
    ids = [HEROES[key] + 1001 + n for n in range(12)]
    none = ' + '.join('!Integer.IsGreater(Container(%d).NumItems,0)' % i for i in ids)
    some = '[%s]' % ' | '.join('Integer.IsGreater(Container(%d).NumItems,0)' % i for i in ids)
    clear = 'ClearProperty(Portrait.Rows.%s,home)' % key
    return [(none, clear), (none, 'AlarmClock(KodiRows%s,SetProperty(Portrait.Rows.%s,1,home),%s,silent)' % (key, key, LOAD_WINDOW)),
            (some, 'SetProperty(Portrait.Rows.%s,1,home)' % key)]


PREVIEW_ROWS = 2            # the first screen: the hero and two poster rows; the rest load behind it
PREVIEW_POSTERS = LOOK[False][3]      # as many as a row shows


def live_path(source, variables=''):
    """The TMDb path a row loads. A row's source is the path itself or `$VAR[name]` (the phone's cache variable: its last, unconditional value is the live path)."""
    if not source.startswith('$VAR['):
        return source
    name = source[len('$VAR['):source.index(']')]
    start = variables.find('<variable name="%s"' % name)
    if start < 0:
        return ''
    block = variables[start:variables.find('</variable>', start)]
    tail = block.rfind('<value>')
    if tail < 0:
        return ''
    from xml.sax.saxutils import unescape
    return unescape(block[tail + len('<value>'):].split('</value>')[0], {'&quot;': '"'})


def row_previews(hubs, variables, seeds):
    """{(hub, row number): [(title, poster)]} for the first poster rows of each hub that have a shipped copy. First launch: Kodi starts one Python plugin per cached row, one
    after another, so rows appear 9 to 14 s in (PC tests 2026-12-12). These are plain pictures drawn from the shipped copy at once, in the row's own place, and hidden
    the moment the real row has items (the same posters). They take no focus and no click."""
    out = {}
    for key, hub in (hubs or {}).items():
        shown = 0
        for number, (title, target, source, style) in enumerate(hub['rows']):
            if style != STYLE_CARD and shown < PREVIEW_ROWS:
                path = live_path(source, variables)
                items = seeds.get(path) or seeds.get(path.replace('&hide_unaired=true', '')) or seeds.get(PAGED.sub('', path))
                posters = [(i.get('label', ''), (i.get('art') or {}).get('poster', '')) for i in (items or [])]
                posters = [(clean(t), u) for t, u in posters if u][:PREVIEW_POSTERS]
                if posters or 'Portrait_Cache_Row_' in source:   # a saved-copy row: the service publishes its pictures (tab_preview.py) even with no shipped copy
                    out[(key, number)] = posters
                    shown += 1
    return out


def clean(text):
    import re
    return re.sub(r'\[/?[A-Z]+[^\]]*\]', '', text or '')


def load_seeds(skin):
    """The shipped row copies (listings.json of the watch add-on), from the staged add-ons or the repository's own overlay."""
    import json
    for base in (Path(skin).parent / 'plugin.video.kodi.ios.watch', ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch'):
        path = base / 'resources/seeds/listings.json'
        if path.is_file():
            try:
                return json.loads(path.read_text(encoding='utf-8')).get('lists') or {}
            except (OSError, ValueError):
                return {}
    return {}


PREVIEW = 'Window(Home).Property(Portrait.Preview.%d.%s)'   # set by the service from the lists' saved copies as it starts (tab_preview.py)


def escape(text):
    return (text or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def preview_strip(ident, posters):
    """The row's pictures and names, drawn while the real row (list `ident`) has nothing in it: the service's copy of what the row will show (PREVIEW, the same
    picture addresses, so cached copies draw at once), else the shipped copy's posters (`posters`, a picture's fallback) on a profile the service has not read yet."""
    empty = 'Integer.IsEqual(Container(%d).NumItems,0)' % ident
    w, h, step, _, _, _ = LOOK[False]
    top, under = ROW_LIST + ROW_PIC, ROW_LIST + ROW_PIC + h + 14
    xml = ''
    for index in range(PREVIEW_POSTERS):
        title, url = posters[index] if index < len(posters) else ('', '')
        x = ROW_LEFT + step * index
        poster, name = PREVIEW % (ident, '%d.poster' % index), PREVIEW % (ident, '%d.label' % index)
        picture = p.image(x, top, w, h, '$INFO[%s]' % poster, extra='<visible>%s</visible>' % empty, aspect='>scale', diffuse=p.MEDIA + 'poster_mask.png', background=True)
        if url:
            picture = picture.replace('<texture background="true"', '<texture background="true" fallback="%s"' % escape(url), 1)
        xml += picture
        xml += p.label(x, under, w, 34, '$INFO[%s]' % name, 'wd_caption', p.WHITE, 'left', '<visible>%s + !String.IsEmpty(%s)</visible>' % (empty, name))
        if title:
            xml += p.label(x, under, w, 34, escape(title), 'wd_caption', p.WHITE, 'left', '<visible>%s + String.IsEmpty(%s)</visible>' % (empty, name))
    return xml


COLLECT = 'Window(Home).Property(Portrait.Collect)'      # = tab_rows.COLLECT


def above_preview(ident, n, first, ids, shown):
    """A row above its tab's first preview strip takes no room while it is empty and that strip is still drawn. PC 2026-12-18 (screenshots 0.5 s apart, Movies tapped 2 s
    after a cold start): the hero's preview was there at once but black below it for 4 s, because Continue Watching and the library row, both still loading, held their
    full height and pushed the Popular Movies preview off the bottom; on a new profile both then turned out empty. Not tied to the strip's own list: when Popular Movies
    arrived first the two empty rows took their room back while still loading and the page went black below the hero again for 2 s. A row with items always shows.
    Kodi hands a list its answer only while the row is processed, so a row hidden here before its answer came stayed empty until Home was left and opened again (Continue Watching
    after a start, 1.2 and 1.3: a race between the row and the previews). While COLLECT is set (tab_rows.collect, a second at a time) a row that is still updating shows and gets it."""
    if first is None or n >= first:
        return shown
    strip = ids[first]
    return '[%s] + ![Integer.IsEqual(Container(%d).NumItems,0) + !String.IsEmpty(%s) + [String.IsEmpty(%s) | !Container(%d).IsUpdating]]' % (
        shown, ident, PREVIEW % (strip, '0.poster'), COLLECT, ident)


def previewing(ident):
    """A row with a preview strip stays in the column while the strip is drawn (its list is still empty and the service has its copy)."""
    return ' | [Integer.IsEqual(Container(%d).NumItems,0) + !String.IsEmpty(%s)]' % (ident, PREVIEW % (ident, '0.poster'))


POINTER_WRAP = '<controls><control type="group"><visible>String.IsEmpty(Window(Home).Property(Windows.TouchScroll))</visible>'


def touch_pointer(text):
    """The skin's Pointer.xml as the skin ships it: its pointer images are the window's own top-level controls.
    Owner 2026-12-20: "the mouse pointer is missing when i use track pad". A group around them (added 2026-12-19 to hide the pointer during a finger drag) hid the pointer for good:
    Kodi's pointer window hides every top-level control when it loads and then shows only controls 1 and 2 by id, so the group stayed hidden. An installed copy is unwrapped."""
    if POINTER_WRAP not in text:
        return text
    return text.replace(POINTER_WRAP, '<controls>').replace('</control></controls>', '</controls>')


HERO_H, HERO_X = 450, 680   # the big picture's height, and where it starts


def home_xml(fixture=False, hubs=None, previews=None):
    preview = 'plugin://plugin.video.kodi.windows.preview/?row='
    hubs = hubs or fallback_hubs()

    def hero(key, kind_movie, down):
        base, tab_id = HEROES[key], TAB_IDS[key]
        target, source = hubs[key]['hero']
        if fixture:
            source = preview + 'hero'
        info = 'Container(%d).ListItem' % base
        ready = '<visible>Integer.IsGreater(Container(%d).NumItems,0)</visible>' % base
        empty = ('<visible>Integer.IsEqual(Container(%d).NumItems,0) + !String.IsEmpty(Window(Home).Property(KodiWindows.Settled)) + String.IsEmpty(%s)</visible>'
                 % (base, PREVIEW % (base, 'label')))   # not while the rows are still on their way (PC build 95: the message flashed 2-3 s on every launch)
        # While the list has no items (a cold start: Kodi starts one Python plugin per list, Movies' and TV's heroes came 4-5 s after Home) the service's copy of its first item is drawn
        # (tab_preview.py): the same picture and words, so nothing changes when the list arrives. Pictures and text only: Play and Info wait for the real list.
        waiting = 'Integer.IsEqual(Container(%d).NumItems,0) + !String.IsEmpty(%s)' % (base, PREVIEW % (base, 'label'))
        # The picture stands on the right and fades to black on the left, under the rows and before the drag bar (board pages-01).
        art = p.image(HERO_X, 0, 1920 - HERO_X, HERO_H, '$INFO[%s]' % (PREVIEW % (base, 'fanart')), aspect='>scale', background=True, extra='<visible>Integer.IsEqual(Container(%d).NumItems,0)</visible>' % base)
        art += p.image(HERO_X, 0, 1920 - HERO_X, HERO_H, '$INFO[%s.Art(fanart)]' % info, aspect='>scale', background=True)
        art += p.image(HERO_X, 0, 510, HERO_H, 'special://skin/extras/windows/hero_left.png')
        art += p.image(1652, 0, 268, HERO_H, 'special://skin/extras/windows/hero_right.png')
        art += p.image(0, HERO_H - 180, 1920, 180, p.MEDIA + 'hero_fade.png')
        play = ('PlayMedia($ESCINFO[%s.FileNameAndPath])' if kind_movie else 'ActivateWindow(Videos,$ESCINFO[%s.FileNameAndPath],return)') % info
        return ('<control type="group"><left>0</left><top>0</top><width>1920</width><height>%d</height>' % HERO_H + art +
            content(base, -4, -4, 1, 1, source, 1, 1, lambda focused: '', tab_id, base + 1, target) +
            label(72, 50, 1500, 90, '$INFO[%s.Label]' % info, 'wd_title', extra=ready) +
            label(72, 144, 800, 42, '$INFO[%s.Genre]$INFO[%s.Year,  ·  ]$INFO[%s.MPAA,  ·  ]' % (info, info, info), color=p.GREY, extra=ready) +
            '<control type="group"><visible>%s</visible>%s</control>' % (ready[len('<visible>'):-len('</visible>')], p.textbox(72, 204, 700, 100, '$INFO[%s.Plot]' % info, 'wd_body', p.GREY)) +
            button(base + 1, 72, 320, 240, X('Play') if kind_movie else X('Open'), play, True, ready + keyup(tab_id, base + 1) + '<onright>%d</onright>' % (base + 2) + down, glyph=p.MEDIA + 'play.png') +
            button(base + 2, 330, 320, 240, X('Info'), 'SetFocus(%d)' % base, extra=ready + '<onclick>Action(Info)</onclick>' + keyup(tab_id, base + 2) + '<onleft>%d</onleft>' % (base + 1) + down, glyph='circle-info.png') +
            # Chosen or not they looked the same (HOME PC, 2026-12-31): the fade alone is not seen, and it kept dpad.show_focus from giving them the ring.
            focusring.image(72, 320, 240, 72, 36, base + 1, True) + focusring.image(330, 320, 240, 72, 36, base + 2, True) +
            label(72, 50, 1500, 90, '$INFO[%s]' % (PREVIEW % (base, 'label')), 'wd_title', extra='<visible>%s</visible>' % waiting) +
            label(72, 144, 800, 42, '$INFO[%s]' % (PREVIEW % (base, 'sub')), color=p.GREY, extra='<visible>%s</visible>' % waiting) +
            '<control type="group"><visible>%s</visible>%s</control>' % (waiting, p.textbox(72, 204, 700, 100, '$INFO[%s]' % (PREVIEW % (base, 'plot')), 'wd_body', p.GREY)) +
            label(72, 90, 820, 90, X('Find something to watch'), 'wd_heading', extra=empty) +
            label(72, 190, 820, 70, X('Browse Movies or TV to explore titles.'), color=p.GREY, extra=empty) + '</control>')

    def hub(key):
        """Hero plus every row of the phone's hub. A row with nothing in it is hidden (no gap) and Up/Down skip it."""
        base, tab_id = HEROES[key], TAB_IDS[key]
        rows = hubs[key]['rows']
        ids = [base + 1001 + n for n in range(len(rows))]
        def toward(tag, order, end):
            return ''.join('<%s condition="%s">%d</%s>' % (tag, seen(i), i, tag) for i in order) + '<%s>%d</%s>' % (tag, end, tag)
        out = hero(key, key != 'tv', toward('ondown', ids, base + 1))   # no rows: Down stays on the hero (it never wraps to the top)
        first_preview = min([n for (k, n) in (previews or {}) if k == key], default=None)
        for n, (title, target, source, style) in enumerate(rows):
            ident = ids[n]
            wide = style == STYLE_CARD
            if fixture:
                source = preview + ('continue' if wide else 'popular')
            # Up from the first row goes to the hero's Play button when the hero has items, else it stays on the row. Up never reaches the tab bar from here: the wheel is mapped to Up and scrolling
            # must never select the pills (owner 2026-12-12); the Home key (keymap) or a click reaches them.
            up = (''.join('<onup condition="%s">%d</onup>' % (seen(i), i) for i in ids[:n][::-1]) +
                  '<onup condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</onup>' % (base, base + 1) + keyup(tab_id, ident))
            down = toward('ondown', ids[n + 1:], ident)   # the last row: Down stays on it (PC #102: three more Downs wrapped back to the hero)
            # Kodi sends the mouse only to a column child that lies WHOLLY inside the column (CGUIControlGroupList::IsControlOnScreen: pos + size <= scroll + height).
            # The column is 960 high; the hero takes 450 + a 20 gap, so a poster row must fit in 490 or the first row never gets a hover, a click or a right-click
            # until the page is scrolled (PC test: "poster clicks, hover rim and right-click do nothing"). A group that sticks out of the TOP gets no mouse either, so two rows and
            # their gap must fit the 960 as well (PC #122: the row above the last one was dead). 470 + 20 + 470 = 960.
            _, _, step, count, pad, room = LOOK[wide]
            height = room - ROW_LIST if not wide else 280          # a card's second line ends 10 under the room its row takes, in the gap
            hide = '<visible allowhiddenfocus="true">%s%s</visible>' % (seen(ident), wanted(key))
            named = wide and ('action=continue' in source or fixture)
            # Title and row are ONE group child of the column. Lists placed straight in a column's grouplist took Left and Right but swallowed Up and
            # Down (rig, review 2026-12-10: focus stuck on Continue Watching); inside a group the explicit onup / ondown targets are followed.
            # The row's GROUP hides with the row. A group keeps its declared height in the column even when everything inside it is hidden, so on a PC with
            # no watch history and no library the empty rows (5001-5003) pushed the first row with items below the bottom of the screen: hero, then black
            # (owner PC 2026-12-11: rows 5001-5003 = 0 items, 5004 = 21, screenshot with nothing under the hero). While a row is loading it counts as shown, as
            # the phone's own rows do (portrait.row), so Kodi keeps loading it.
            out += ('<control type="group"><left>0</left><top>0</top><width>1920</width><height>%d</height>' % room +
                    '<visible allowhiddenfocus="true">%s</visible>' % above_preview(ident, n, first_preview, ids, '%s | Container(%d).IsUpdating%s%s' % (
                        seen(ident), ident, wanted(key), previewing(ident) if previews and (key, n) in previews else '')) +
                    label(72, 0, 1200, 52, maybe(title), 'wd_heading', extra='<visible>%s</visible>' % seen(ident)) +
                    ((label(72, 0, 1200, 52, maybe(title), 'wd_heading', extra='<visible>Integer.IsEqual(Container(%d).NumItems,0)</visible>' % ident) +
                      preview_strip(ident, previews[(key, n)])) if previews and (key, n) in previews else '') +
                    content(ident, ROW_LEFT - pad, ROW_LIST, step * count, height, source, step, height, row_item(ident, wide), up,
                            (name_keys(ident) if named else '') + down, target,
                            hide + '<onfocus>SetProperty(%s,%d,home)</onfocus><onfocus>SetProperty(%s,%d,home)</onfocus>' % (MENU_ROW, ident, MENU_WIDE, 1 if wide else 0) +
                            # The long-press menu is a dialog and cannot read the row, so the row says whether the item is a show (its "Details" row then reads Episodes).
                            # The item's place across the row, for the menu to open right beside it (the service also keeps this up to date as the pointer moves).
                            '<onfocus>SetProperty(Portrait.MenuSlot,$INFO[Container(%d).Position],home)</onfocus>' % ident +
                            '<onfocus condition="String.IsEqual(Container(%d).ListItem.DBType,tvshow)">SetProperty(%s,1,home)</onfocus>'
                            '<onfocus condition="!String.IsEqual(Container(%d).ListItem.DBType,tvshow)">ClearProperty(%s,home)</onfocus>' % (ident, MENU_SHOW, ident, MENU_SHOW) + movie_click(ident)) +
                    arrows(ident) + (name_buttons(ident, up, down) if named else '') +
                    '</control>')
        return out

    def to_hero(tab_id, hero_play, hero_list):
        """A tab click: change the tab, keep focus ON the tab, and hand it to the hero's Play only if that hero has loaded. The old click always asked for the hero's Play,
        which is hidden until its list loads; Kodi then left focus on the previous tab's hidden Play and Enter played that tab's movie (PC test 2026-12-11: Enter on TV
        opened the Avengers stream card while The Simpsons showed)."""
        ready = 'Integer.IsGreater(Container(%d).NumItems,0)' % hero_list
        return [('', 'SetFocus(%d)' % tab_id), (ready, 'AlarmClock(wdtabfocus,SetFocus(%d),00:00,silent)' % hero_play)]
    actions = {
        'home': [('', 'ClearProperty(Portrait.Tab,home)')] + to_hero(101, 4001, 4000),
        'movies': [('', 'SetProperty(Portrait.Seen.movies,1,home)'), ('', 'SetProperty(Portrait.Tab,movies,home)')] + open_rows('movies') + to_hero(102, 14001, 14000),
        'tv': [('', 'SetProperty(Portrait.Seen.tv,1,home)'), ('', 'SetProperty(Portrait.Tab,tv,home)')] + open_rows('tv') + to_hero(104, 24001, 24000),
        'live': [('', 'RunScript(service.kodi.ios.bootstrap,live)')],
        'sports': [('', SPORTS_ACTION)],
        'library': [('', 'ActivateWindow(1103)')],
        'search': [('', 'ActivateWindow(1105)')]}
    on = SWITCHED
    # The tab pill follows the tab switches: Live only with a playlist (Portrait.HasLive), Movies / Live / Sports / TV also off with their Settings > Tabs switch
    # (Portrait.TabOff.<key>). The tabs sit in a horizontal grouplist so hidden ones leave no gap, and the pill is drawn at the width of the tabs that are shown.
    nav = menu_pills(on)
    tabs = ''
    # Right after a start the ring is on the Home tab and the big Play button is hidden until its list arrives, so Down did nothing although rows below were already there
    # (arrow keys "did nothing on Home right after a start", seen once on 1.2). Until then Down goes to the first row that has something.
    early = ''
    for k in ('home', 'movies', 'tv'):
        ahead = '%s + !%s' % (SHOWN[k], seen(HEROES[k]))
        for row in (HEROES[k] + 1001 + n for n in range(len(hubs[k]['rows']))):
            early += '<ondown condition="%s + %s">%d</ondown>' % (ahead, seen(row), row)
            ahead += ' + !%s' % seen(row)
    below = early + ''.join('<ondown condition="%s">%d</ondown>' % (SHOWN[k], HEROES[k] + 1) for k in ('movies', 'tv')) + '<ondown>4001</ondown>'
    sideways = lambda index, step, tag: beside(101, on, index, step, tag)
    for index, (place, key, title, glyph) in enumerate(TABS):
        ident = 101 + place
        group = ET.fromstring(p.pill_button(ident, 0, 0, TAB_W, 72, '', actions[key], 'glass',
            extra=below + sideways(index, 1, 'onright') + sideways(index, -1, 'onleft') + ('<visible>%s</visible>' % on[key] if key in on else '')).replace('p_btn', 'wd_button'))
        for control in group.iter('control'):
            if control.get('type') == 'button':
                tex = control.find('texturenofocus')
                if tex is not None:
                    tex.text = ''
                _tab_ring(control.find('texturefocus'))
        selected = SHOWN.get(key)
        mark = p.surface(0, 0, TAB_W, 72, 'pill_72.png', p.SURFACE2, 36, '<visible>%s</visible>' % selected) if selected else ''
        words = (p.label(0, 0, TAB_W, 72, '[B]%s[/B]' % maybe(title), 'wd_button', p.WHITE, 'center', '<visible>!%s</visible>' % selected if selected else '') +
                 (p.label(0, 0, TAB_W, 72, '[B]%s[/B]' % maybe(title), 'wd_button', p.ACCENT, 'center', '<visible>%s</visible>' % selected) if selected else ''))
        visible = '<visible>%s</visible>' % on[key] if key in on else ''
        tabs += '<control type="group"><width>150</width><height>72</height>%s%s%s%s</control>' % (visible, mark, ET.tostring(group, encoding='unicode'), words)
    nav += '<control type="grouplist"><left>0</left><top>26</top><width>1920</width><height>72</height><orientation>horizontal</orientation><align>center</align><itemgap>4</itemgap>%s</control>' % tabs
    header = label(72, 25, 300, 70, X('Home'), 'wd_heading', extra='<visible>%s</visible>' % SHOWN['home']) + nav
    header += label(72, 25, 300, 70, X('Movies'), 'wd_heading', extra='<visible>%s</visible>' % SHOWN['movies'])
    header += label(72, 25, 300, 70, X('TV'), 'wd_heading', extra='<visible>%s</visible>' % SHOWN['tv'])
    header += p.circle_button(120, 1644, 26, 72, 'bell.png', p.NOTICES, '<onleft>106</onleft><onright>121</onright><ondown>4001</ondown>').replace('p_btn', 'wd_button')
    header += p.circle_button(121, 1740, 26, 72, 'user.png', 'RunScript(service.kodi.ios.bootstrap,accounts_page)', '<onleft>120</onleft><ondown>4001</ondown>').replace('p_btn', 'wd_button')
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG)
    # One scrolling column per hub, as on the phone (portrait.hubs_window): each shown by Portrait.Tab; every row of all three still loads at start
    # because a row hides itself (allowhiddenfocus), not its column.
    for offset, (key, ident) in enumerate((('home', 9000), ('movies', 9010), ('tv', 9020))):
        bar = HUB_BAR + offset
        body += ('<control type="grouplist" id="%d"><left>0</left><top>120</top><width>1920</width><bottom>0</bottom><orientation>vertical</orientation>'
                 '<itemgap>20</itemgap><usecontrolcoords>true</usecontrolcoords><scrolltime tween="cubic" easing="out">220</scrolltime><pagecontrol>%d</pagecontrol><visible>%s</visible>%s%s</control>'
                 % (ident, bar, SHOWN[key] + warm(key), unseen(key), to_home_tab(key, hub(key))))
        body += scrollbar(bar, 130, None, SHOWN[key])
        body += edge_scroller(900 + offset, SHOWN[key], [HEROES[key] + 1001 + n for n in range(len(hubs[key]['rows']))], TAB_IDS[key])
    body += p.image(0, 0, 1920, 120, p.MEDIA + 'white.png', p.BG) + header
    # The hero's Play button (4001) is hidden until the hero list has loaded, so Kodi could not focus it at open ("Control 4001 in window 10000 ... can't", three times in the PC log
    # 2026-12-12) and nothing had focus: clicks and keys on the tabs were then ignored after returning to Home. The Home tab is always there; Down reaches the hero.
    return '<window><defaultcontrol>101</defaultcontrol>' + SEEN_ON_LOAD + '<controls>' + body + '</controls></window>'


NAV_BASE = 9301          # tab buttons of the top bar on other pages (Library, Search): 9301 + the tab's place in the ids
TAB_W, TAB_GAP = 150, 4
# The menu as the PC draws it, left to right: (place in the ids, key, title, glyph). Sports is the PC's own tab (the phone's bar reads ios_tabs, which stays as it is); it takes the
# next free id, so 101-106 and 9301-9306 keep meaning what they did.
TABS = [(place, key, title, glyph) for place, (key, title, glyph) in enumerate(p.ios_tabs.ALL)]
TABS.insert(3, (len(TABS), 'sports', 'Sports', 'trophy.png'))
SWITCHED = {'movies': '!Skin.HasSetting(Portrait.TabOff.movies)', 'tv': '!Skin.HasSetting(Portrait.TabOff.tv)',
            'live': '[Skin.HasSetting(Portrait.HasLive) + !Skin.HasSetting(Portrait.TabOff.live)]', 'sports': '!Skin.HasSetting(Portrait.TabOff.sports)'}


def _tab_ring(look):
    """A menu tab chosen with the arrows: the white ring on its inside, no fill, so it is not taken for the page you are on (board pages-02-focus-ring, Sir 2026-12-27)."""
    look.text = p.MEDIA + 'focus_36.png'
    look.attrib.clear()
    look.attrib.update(border='36', colordiffuse='FFFFFFFF')


def beside(base, on, index, step, tag):
    """Right / Left from the pill drawn at `index` to the next pill that is shown (PC #124: Right on a pill did nothing). The pills sit one per group, so Kodi does not step between
    them itself."""
    out = ''
    for other in range(index + step, len(TABS) if step > 0 else -1, step):
        place, key = TABS[other][0], TABS[other][1]
        if key in on:
            out += '<%s condition="%s">%d</%s>' % (tag, on[key], base + place, tag)
        else:
            return out + '<%s>%d</%s>' % (tag, base + place, tag)
    return out


def menu_pills(on):
    """The glass pill behind the tabs, one for every combination of switched tabs, always in the middle of the screen (board pages-03: tabs 150 wide, 4 between, 36 extra)."""
    nav, switched = '', ('movies', 'tv', 'live', 'sports')
    for flags in range(2 ** len(switched)):
        shown = [key for bit, key in enumerate(switched) if flags >> bit & 1]
        cond = ' + '.join(on[key] if key in shown else ('!' + on[key]).replace('!!', '') for key in switched)
        count = len(TABS) - len(switched) + len(shown)
        width = count * TAB_W + (count - 1) * TAB_GAP + 36
        nav += p.surface((1920 - width) // 2, 18, width, 88, 'glass_96.png', border=44, extra='<visible>%s</visible>' % cond)
    return nav


SPORTS_ACTION = 'RunScript(service.kodi.ios.bootstrap,sports)'


def close_first(nodes):
    """Live and Sports are windows of their own that hold the screen: a click on their menu or rings that opens something else closes them first."""
    for node in nodes:
        for ctl in node.iter('control'):
            first = next((c for c in ctl.findall('onclick') if re.search(r'ActivateWindow\(|bootstrap,(live|sports)\)', c.text or '')), None)
            if first is not None:
                shut = ET.Element('onclick')
                shut.text = 'Dialog.Close(all,true)'            # at once: a plain Close is queued and Kodi refused the next window with a modal dialog still open
                ctl.insert(list(ctl).index(first), shut)


def top_nav(active, down=None):
    """The Home page's pill of tabs for the pages that are not Home (Library, Search), so a click goes back to Home, Movies, TV Shows or the other page
    (owner, 2026-12-11). Same look as Home's; each tab opens its page: Home / Movies / TV Shows set the tab and open Home, Library and Search open their
    own window. Ids are NAV_BASE + place; the one for the current page is marked and does nothing."""
    to_home = lambda tab: [('', ('SetProperty(Portrait.Tab,%s,home)' % tab) if tab else 'ClearProperty(Portrait.Tab,home)'), ('', 'ActivateWindow(Home)')]
    actions = {'home': to_home(''), 'movies': to_home('movies'), 'tv': to_home('tv'),
               'live': [('', 'RunScript(service.kodi.ios.bootstrap,live)')], 'sports': [('', SPORTS_ACTION)],
               'library': [('', 'ActivateWindow(1103)')], 'search': [('', 'ActivateWindow(1105)')]}
    on = SWITCHED
    nav = menu_pills(on)
    tabs = ''
    for index, (place, key, title, glyph) in enumerate(TABS):
        ident = NAV_BASE + place
        group = ET.fromstring(p.pill_button(ident, 0, 0, TAB_W, 72, '', actions[key] if key != active else [('', 'noop')], 'glass',
                                            extra=beside(NAV_BASE, on, index, 1, 'onright') + beside(NAV_BASE, on, index, -1, 'onleft') +
                                                  ('<onright>9207</onright>' if index == len(TABS) - 1 else '') +       # the last tab, then the bell, Settings and Power (header.py)
                                                  ('<visible>%s</visible>' % on[key] if key in on else '')).replace('p_btn', 'wd_button'))
        for control in group.iter('control'):
            if control.get('type') == 'button':
                tex = control.find('texturenofocus')
                if tex is not None:
                    tex.text = ''
                _tab_ring(control.find('texturefocus'))
                if down:
                    ET.SubElement(control, 'ondown').text = str(down)
        mark = p.surface(0, 0, TAB_W, 72, 'pill_72.png', p.SURFACE2, 36) if key == active else ''
        colour = p.ACCENT if key == active else p.WHITE
        words = p.label(0, 0, TAB_W, 72, '[B]%s[/B]' % maybe(title), 'wd_button', colour, 'center', '')
        visible = '<visible>%s</visible>' % on[key] if key in on else ''
        tabs += '<control type="group"><width>150</width><height>72</height>%s%s%s%s</control>' % (visible, mark, ET.tostring(group, encoding='unicode'), words)
    nav += ('<control type="grouplist"><left>0</left><top>26</top><width>1920</width><height>72</height><orientation>horizontal</orientation><align>center</align>'
            '<itemgap>4</itemgap>%s</control>' % tabs)
    return nav


def to_home_tab(key, column):
    """Back on the Movies or TV page goes to the Home tab. The keyboard's Back and Esc do it in keymaps/desktop.xml; a remote's Back does not pass there, and nothing on the page
    answered it (HOME PC, 2026-12-31). Kodi asks the control that is chosen, so each one says it, and where the choice goes: left behind on the page that is gone,
    nothing was lit and the arrows moved unseen. The Home tab is always there; Down from it goes to the big picture's Play."""
    if key == 'home':
        return column
    return re.sub(r'<control type="(?:button|list|fixedlist|wraplist|panel)" id="\d+">', lambda found: found[0] + '<onback>ClearProperty(Portrait.Tab,home)</onback><onback>%d</onback>' % TAB_IDS['home'], column)


LAZY = re.compile(r'(<variable name="Portrait_Cache_(?:Hero|Row)_(movies|tv)(?:_\d+)?">)(?!<value condition="[^"]*Portrait\.Seen)')


def lazy_tab_rows(text):
    """Owner 2026-12-15: after a stream stops Kodi reloads every Home row, 0.4 s each, about 23 of them, and 9 or 10 belong to the Movies and TV tabs that are not showing. Those rows take
    no source (an empty first value, as the first-run cover does) until the tab has been opened once in this session (Portrait.Seen.<tab>, set by the tab's pill)."""
    def first(match):
        tab = match.group(2)
        gate = 'String.IsEmpty(Window(Home).Property(Portrait.Seen.%s))' % tab
        return '%s<value condition="%s"></value>' % (match.group(1), gate)
    return LAZY.sub(first, text)


def install(skin, fixture=False):
    skin = Path(skin)
    if not (skin / 'extras/portrait/white.png').exists():
        raise ValueError('Stage existing generated application assets first')
    target = skin / '1080i'
    pointer = target / 'Pointer.xml'
    if pointer.is_file():
        old = pointer.read_text(encoding='utf-8')
        wrapped = touch_pointer(old)
        if wrapped != old:
            ET.fromstring(wrapped)
            pointer.write_text(wrapped, encoding='utf-8')
    fonts = ET.parse(target / 'Font.xml')
    for fontset in fonts.getroot().findall('fontset'):
        for old in list(fontset.findall('font')):
            if old.findtext('name') in {font[0] for font in FONTS}:      # only its own: written again in a test copy, Home took the fonts of every other page away (2026-12-31)
                fontset.remove(old)
        for name, filename, size in FONTS:
            font = ET.SubElement(fontset, 'font')
            for key, value in [('name', name), ('filename', filename), ('size', str(size))]:
                ET.SubElement(font, key).text = value
            if name in LINESPACING:
                ET.SubElement(font, 'linespacing').text = LINESPACING[name]
    fonts.write(target / 'Font.xml', encoding='utf-8', xml_declaration=True)
    hubs = None
    source = skin / 'portrait/Home.xml'
    if not fixture and source.is_file():
        try:
            variables = skin / '1080i/Includes_Portrait.xml'
            hubs = parse_hubs(source.read_text(encoding='utf-8'), variables.read_text(encoding='utf-8') if variables.is_file() else '')
        except (ET.ParseError, ValueError):
            hubs = None
    previews = None
    if hubs and not fixture:
        variables = skin / '1080i/Includes_Portrait.xml'
        previews = row_previews(hubs, variables.read_text(encoding='utf-8') if variables.is_file() else '', load_seeds(skin))
    xml = home_xml(fixture, hubs, previews)
    ET.fromstring(xml)
    original = skin / 'windows-original-Home.xml'
    if not original.exists():
        original.write_bytes((target / 'Home.xml').read_bytes())
    (target / 'Home.xml').write_text(xml, encoding='utf-8')   # not the system code page: Windows wrote cp1252 ('·') and wheel.py could not read it back
    includes = target / 'Includes_Portrait.xml'
    if includes.is_file() and not fixture:
        old = includes.read_text(encoding='utf-8')
        new = lazy_tab_rows(old)
        if new != old:
            includes.write_text(new, encoding='utf-8')
    # Fuse's separate top-menu overlay otherwise draws a second navigation bar
    # over the Windows Home. Disable only that overlay on Home in this skin copy.
    overlay_path = target / 'Custom_1182_Dialog_Topmenu_Overlay.xml'
    if overlay_path.exists():
        overlay = ET.parse(overlay_path)
        visible = overlay.getroot().find('visible')
        if visible is not None and '!Window.IsVisible(Home)' not in (visible.text or ''):
            visible.text = '[%s] + !Window.IsVisible(Home)' % visible.text
            overlay.write(overlay_path, encoding='utf-8', xml_declaration=True)
    assets = skin / 'extras/windows'
    assets.mkdir(exist_ok=True)
    # Same shared PNG helper, a horizontal form of the hero's existing black fade.
    (assets / 'hero_left.png').write_bytes(p.png(256, 32, lambda x, y: (0, 0, 0, int(255 * (1 - x / 255)))))
    (assets / 'hero_right.png').write_bytes(p.png(268, 32, lambda x, y: (0, 0, 0, int(255 * min(1, x / 220)))))
    import show                 # the same white rings as the rows under the episodes
    for name, data in show.row_pictures().items():
        if name in ('show_ring_posters.png', 'show_ring_videos.png'):
            (skin / 'extras/portrait' / name).write_bytes(data)
