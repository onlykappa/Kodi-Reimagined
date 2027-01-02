"""Windows-only landscape show page (a tap on a show): hero with Play / Download Season, then Episodes.

The shared page (portrait.video_nav, MyVideoNav.xml) is a phone column. Here the same controls and the same
variables sit in a wide layout: art across the top with the logo, rating line, Play Season N and Download Season N
at the left, the plot under them, then the Episodes heading with the season link and one row per episode.
The shared page is read as it is generated (nothing in it is edited): Play 9002 / Download 9003 keep the shared
actions, visibility and navigation (grafted from the generated buttons), the season link 9005 keeps its menu actions,
the lists 50 / 60 / 52 keep their content, ids and navigation and get a wide row. Everything else in the page
(generic list 51, poster grid 53, Back 9001, the bell) stays as column.py placed it.
"""
from copy import deepcopy
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import title
from reimagined_wordsui import X as word, maybe

W, H = 1920, 1080
X = 72                 # left edge of text and rows (approved show page board 1)
HERO = 456
ROW_H = 232
THUMB = (352, 198)
NAV = ('onup', 'ondown', 'onleft', 'onright', 'onclick', 'visible')


def parse(xml):
    return ET.fromstring('<root>%s</root>' % xml)


def find(root, ident):
    for node in root.iter('control'):
        if node.get('id') == str(ident):
            return node
    raise KeyError(ident)


def graft(source, target):
    """Copy navigation, click and visibility children of a generated button onto a new one (replacing its own)."""
    for tag in NAV:
        for old in target.findall(tag):
            target.remove(old)
    for tag in NAV:
        for item in source.findall(tag):
            target.append(deepcopy(item))


def capsule(shared, ident, x, y, w, h, text, style, glyph):
    xml = p.pill_button(ident, x, y, w, h, text, [], style, glyph, '', inline=True).replace('p_btn', 'wd_button')
    group = parse(xml)[0]
    button = find(group, ident)
    graft(find(shared, ident), button)
    visible = find(shared, ident).find('visible')
    if visible is not None:                                     # the whole capsule (glyph and label) follows the shared rule
        for old in group.findall('visible'):
            group.remove(old)
        group.insert(0, deepcopy(visible))
    return group


def either_play(shared, group):
    """The phone has two Play buttons, half a row beside Download (9002) and a whole row when there is none (9008). The PC draws one, so it shows whenever either would: with only the
    first one's rule, a show with no Download (nobody signed in, P2P off) had no Play at all, in 1.3 too (page check, 2026-12-27)."""
    half, full = (find(shared, ident) for ident in (9002, 9008))
    if half is None or full is None or half.find('visible') is None or full.find('visible') is None:
        return
    either = '[%s] | [%s]' % (half.findtext('visible'), full.findtext('visible'))
    for node in [group, find(group, 9002)]:
        for visible in node.findall('visible'):
            if visible.text == half.findtext('visible'):
                visible.text = either


RESUME = (word('Resume') + ' S$INFO[Window(Home).Property(KodiIOS.ShowContinueSeason)] \u00b7 E$INFO[Window(Home).Property(KodiIOS.ShowContinueEpisode)]')
# Only for the show the property was set for (favourites_import_page.mark_show writes KodiIOS.ShowContinueTmdb with it): another show says Play, not Resume.
HAS_RESUME = ('!String.IsEmpty(Window(Home).Property(KodiIOS.ShowContinueEpisode)) + '
              'String.IsEqual(Container(50).ListItem.Property(tvshow.tmdb_id),Window(Home).Property(KodiIOS.ShowContinueTmdb))')


def variables():
    """Windows-only variables for this page (Includes_WindowsShow.xml): the primary button says where you stopped, and the rows under the episodes ask TMDb Helper by the show's id."""
    out = ('<variable name="Windows_Season_Chip"><value condition="String.IsEqual(ListItem.Season,0)">%s</value><value condition="!String.IsEmpty(ListItem.Season)">$INFO[ListItem.Season,%s ,]</value><value>$INFO[ListItem.Label]</value></variable>' % (word('Specials'), word('Season')))
    # Seasons 1, 2, 3... are counted, as on the phone: the list's own number has Specials and Groups in it (Breaking Bad said 7). Only "1 Season" is the PC's own.
    one = 'Container.Content(seasons) + Integer.IsEqual(Container(50).ListItemAbsolute(0).Season,1) + !Integer.IsEqual(Container(50).ListItemAbsolute(1).Season,2)'
    out += ('<variable name="Windows_Show_Seasons"><value condition="%s">  \u00b7  1 %s</value><value>$VAR[Portrait_Show_Seasons,  \u00b7  ]</value></variable>' % (one, word('Season')))
    out += ('<variable name="Windows_Show_Play_Label"><value condition="%s">%s</value><value>$VAR[Portrait_Show_Play_Label]</value></variable>' % (HAS_RESUME, RESUME))
    tmdb = 'plugin://plugin.video.themoviedb.helper/?info=%s&amp;tmdb_type=tv&amp;tmdb_id=$INFO[Container(50).ListItem.Property(tvshow.tmdb_id)]'
    for key, info in SHOW_ROWS:
        out += ('<variable name="Windows_Show_%s"><value condition="!Skin.HasSetting(%s) + !String.IsEmpty(Container(50).ListItem.Property(tvshow.tmdb_id)) + System.HasAddon(plugin.video.themoviedb.helper)">%s</value><value></value></variable>'
                % (key, title_setting(key), tmdb % info))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<includes>%s</includes>\n' % out


# The rows under the episodes, as on the movie page (approved board 4): the shared Info rows, asked for by the show.
SHOW_ROWS = (('cast', 'cast'), ('crew', 'crew'), ('similar', 'recommendations'), ('videos', 'videos'))
SHOW_ID = 5301


def title_setting(key):
    return next(r[3] for r in p.INFO_ROWS if r[0] == key)


# On the last episode. Not String.IsEmpty(Container(60).ListItem(1).Title): ListItem(1) wraps round to the first episode on the last one (PC 2026-12-18, Squid Game
# episode 9 read 'Red Light, Green Light'), so the rows below never showed, Down from the last episode found nothing to focus and Kodi's fallback threw
# focus to the season list 50 and the page back to its top (owner: "scrolling was a little weird").
AWAY_FROM_TOP = '![Control.HasFocus(9001) | Control.HasFocus(9002) | Control.HasFocus(9003) | Control.HasFocus(61)] | !String.IsEmpty(Window(videos).Property(KodiWinSlid))'
LATE = ' | '.join('Control.HasFocus(%d)' % (5301 + n) for n in range(4)) + ' | Integer.IsEqual(Container(60).CurrentItem,Container(60).NumItems)'


FETCH_ID = 9531          # 9531 + n: an off-screen copy of row SHOW_ID + n (row_fetchers)


# Owner 2026-12-20 (#196, Game of Thrones after another show: episodes 5.6 s): list 60 still held the show before's episodes while it loaded, so the fetchers started
# at once and queued ahead of the episodes on TMDb Helper's one interpreter. They wait until list 60 has finished updating too.
FETCH_AFTER = 'Container.Content(seasons) + Integer.IsGreater(Container(60).NumItems,0) + !Container(60).IsUpdating'


def row_fetchers():
    """PC 2026-12-18 (Squid Game, C.I.D.: Starring, Crew, More Like This and Videos held 0 items on every show): a row is shown only when it has items or is
    loading, and Kodi does not process a hidden list, so a row that starts empty (the show's TMDb id arrives after the page opens) never fetched. These 1 x 1
    lists sit off screen outside the page's scroller, always processed while a show page is open, with the same sources; a row is shown once its copy has
    items, and then fetches its own (TMDb Helper answers it from its cache)."""
    # Owner 2026-12-20 (#193, The Office: episodes 13-28 s after opening): TMDb Helper runs one call at a time (reuselanguageinvoker), and these four full builds
    # started together with the episode list, so its quick saved-season call waited behind them; show_watch then fetched the season itself and reloaded the page.
    # They start once the episodes are there.
    out = []
    for n, (key, _) in enumerate(SHOW_ROWS):
        out.append(ET.fromstring(('<control type="list" id="%d"><left>-60</left><top>-60</top><width>1</width><height>1</height><visible>' + FETCH_AFTER + '</visible>'
                                 '<itemlayout width="1" height="1" /><focusedlayout width="1" height="1" /><content target="videos">$VAR[Windows_Show_%s]</content></control>')
                                 % (FETCH_ID + n, key)))
    return out


def late_rows(xml, ident):
    """Owner 2026-12-15 (scrolling 7-14 frames a second on the show page against 47-59 on Home, measured): Kodi's group list draws every child on every frame, also the rows far below the
    screen, and these four rows hold a dozen masked pictures each. A row with items is drawn only while the cursor is on one of them or on the last episode (the way down to them);
    while it loads it is drawn as before, and its items stay in memory. Measured with the rows left out: 47-54 frames a second."""
    # Owner 2026-12-20 (#194, "the drag bar changes size"): hiding the whole row made the page shorter and longer as the cursor moved, so the one page bar changed length.
    # The row keeps its place once it has items; only the list inside it is left out of drawing, while the cursor is up in the title block (the rows are off screen there).
    old = '[Integer.IsGreater(Container(%d).NumItems,0) | Container(%d).IsUpdating]' % (ident, ident)
    # Owner 2026-12-20 (#196, Big Mouth: the bar "sometimes works sometimes dont"): the row only took its place once its fetcher had items, so the page grew after the bar was
    # shown, earlier or later with TMDb's answer. It now holds its place while the fetcher loads as well; it only goes again if the row turns out empty.
    fetch = FETCH_ID + ident - SHOW_ID
    new = ('[Integer.IsGreater(Container(%d).NumItems,0) | Container(%d).IsUpdating | Integer.IsGreater(Container(%d).NumItems,0) | Container(%d).IsUpdating]'
           % (ident, ident, fetch, fetch))
    head = '<control type="list" id="%d">' % ident
    drawn = '<visible>%s | Integer.IsEqual(Container(%d).NumItems,0) | Container(%d).IsUpdating</visible>' % (AWAY_FROM_TOP, ident, ident)
    return xml.replace(old, new, 1).replace(head, head + drawn, 1)


# The rows under the episodes (board show-rows-01, approved by Sir 2026-12-26 "yeah i like that"): whole cards from 72 to 1848, so nothing lies under the page's bar.
# kind: (picture width, height, one card's step, cards in view, row height). The list starts RING or more before the first picture (the ring is cut off otherwise) and is exactly
# `in view` steps wide, so Kodi scrolls by whole cards and never draws the next one at rest.
ROW_LOOK = {'people': (210, 210, 261, 7, 390), 'posters': (234, 351, 257, 7, 514), 'videos': (336, 189, 360, 5, 350)}
ROW_RIGHT, ROW_TITLE, ROW_LIST, ROW_PIC = 1848, 36, 90, 12      # last picture's right edge; space above the title; the list's top; the picture's top in its item
RING = 10
ARROW_ID, ARROW = 9541, 52                                      # 9541 + 2n / 9542 + 2n: row n's left / right arrow (mouse and finger; the keys never go there)
NAME_W = 245


def row_kind(key):
    return 'people' if key in ('cast', 'crew') else 'videos' if key == 'videos' else 'posters'


def row_left(kind):
    """(the list's left edge, the picture's place inside its item)."""
    w, _, step, seen, _ = ROW_LOOK[kind]
    first = ROW_RIGHT - (seen - 1) * step - w          # 72
    pad = max(RING, (step - w) // 2 if kind == 'people' else RING + (kind == 'posters'))
    return first - pad, pad


def show_row(n, key, heading, up, down):
    kind, ident = row_kind(key), SHOW_ID + n
    w, h, step, seen, height = ROW_LOOK[kind]
    left, pad = row_left(kind)
    width, rows_h = step * seen, height - ROW_LIST
    mask = p.MEDIA + {'people': 'avatar_s.png', 'posters': 'poster_mask.png', 'videos': 'thumb_mask.png'}[kind]
    art = 'thumb' if kind == 'videos' else 'poster'
    # scalediffuse="false": the mask fits the square that is shown. Stretched over the whole tall photo it cut the circles flat at the sides.
    fill = ' scalediffuse="false">scale'

    def item(focused):
        xml = p.image(pad, ROW_PIC, w, h, p.MEDIA + 'white.png', p.SURFACE, diffuse=mask)
        if kind == 'people':
            xml += p.image(pad, ROW_PIC, w, h, p.MEDIA + 'show_person.png', p.WHITE)          # no photo: a quiet figure, not an empty circle
        xml += p.image(pad, ROW_PIC, w, h, '$INFO[ListItem.Art(%s)]' % art, p.WHITE, '', fill, mask, background=True)
        if kind != 'videos':
            xml += p.image(pad, ROW_PIC, w, h, '$INFO[ListItem.Art(thumb)]', p.WHITE, '<visible>String.IsEmpty(ListItem.Art(poster))</visible>', fill, mask, background=True)
        if focused:
            xml += p.image(pad - RING, ROW_PIC - RING, w + 2 * RING, h + 2 * RING, p.MEDIA + 'show_ring_%s.png' % kind, p.WHITE,
                           '<visible>Control.HasFocus(%d)</visible>' % ident)
        y = ROW_PIC + h + 8
        if kind == 'people':
            x = pad + (w - NAME_W) // 2
            xml += p.label(x, y, NAME_W, 32, '$INFO[ListItem.Label]', 'wd_caption', p.WHITE, 'center') + p.label(x, y + 34, NAME_W, 32, '$INFO[ListItem.Label2]', 'wd_caption', p.GREY, 'center')
        else:
            xml += p.label(pad, y, w if kind == 'posters' else step - pad - 4, 32, '$INFO[ListItem.Label]', 'wd_caption', p.WHITE)
        return xml

    def arrow(number, ready, x, glyph, command):
        nav = '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (ident, ident, ident, ident)
        more = 'Container(%d).HasNext | Container(%d).HasPrevious' % (ident, ident)       # everyone fits: no arrows
        faded = '<animation effect="fade" start="100" end="30" time="0" condition="!%s">Conditional</animation>' % ready
        return ('<control type="group"><visible>%s</visible>%s' % (more, faded) +
                '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
                '<texturefocus colordiffuse="FF48484A">%savatar_s.png</texturefocus><texturenofocus colordiffuse="FF2C2C2E">%savatar_s.png</texturenofocus>'
                '<enable>%s</enable><onclick>SetFocus(%d)</onclick><onclick>Action(%s)</onclick>%s</control>'
                % (number, x, ROW_TITLE - 3, ARROW, ARROW, p.MEDIA, p.MEDIA, ready, ident, command, nav) +
                p.icon(x + 14, ROW_TITLE + 11, 24, p.ICONS + glyph, p.WHITE) + '</control>')

    shown = '[Integer.IsGreater(Container(%d).NumItems,0) | Container(%d).IsUpdating] + Container.Content(seasons)' % (ident, ident)
    opens = __import__('trailer').opens(ident) if key == 'videos' else __import__('person').opens(ident, key) if key in ('cast', 'crew') else ''     # our own pages on top of this one
    ready = 'Integer.IsGreater(Container(%d).NumItems,0) + !Container(%d).IsUpdating' % (ident, ident)
    right = ROW_RIGHT - ARROW
    return ('<control type="group"><visible>%s</visible><height>%d</height>' % (shown, height) +
            p.label(X, ROW_TITLE, 1200, 46, maybe(heading), 'wd_heading', p.WHITE, 'left', '<visible>%s</visible>' % ready) +
            '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>horizontal</orientation>'
            '<animation effect="fade" start="100" end="0" time="0" condition="Container(%d).IsUpdating">Conditional</animation>'
            '%s%s<scrolltime tween="cubic" easing="out">300</scrolltime>'
            '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>'
            '<content target="videos">$VAR[Windows_Show_%s]</content></control>'
            % (ident, left, ROW_LIST, width, rows_h, ident, up + down, opens, step, rows_h, item(False), step, rows_h, item(True), key) +
            '<control type="group"><visible>%s</visible>' % ready +
            arrow(ARROW_ID + 2 * n, 'Container(%d).HasPrevious' % ident, right - 66, 'chevron-left.png', 'pageup') +
            arrow(ARROW_ID + 2 * n + 1, 'Container(%d).HasNext' % ident, right, 'chevron-right.png', 'pagedown') + '</control></control>')


def ring_picture(w, h, radius):
    """The white ring round a picked picture of w x h with these corners: 4 clear, then 6 white, outside the picture."""
    W2, H2 = w + 2 * RING, h + 2 * RING

    def alpha(x, y):
        r = radius + RING
        dx, dy = max(r - (x + .5), (x + .5) - (W2 - r), 0), max(r - (y + .5), (y + .5) - (H2 - r), 0)
        inside = r - (dx * dx + dy * dy) ** .5 if dx or dy else min(x + .5, y + .5, W2 - x - .5, H2 - y - .5)
        return (255, 255, 255, int(255 * max(0, min(1, inside + .5, 6.5 - inside))))
    return p.png(W2, H2, alpha)


def row_pictures():
    """The white rings round the picked card and the figure for a person with no photo."""
    def person(x, y):
        head = 24 - ((x + .5 - 105) ** 2 + (y + .5 - 84) ** 2) ** .5
        body = min(48 - ((x + .5 - 105) ** 2 + ((y + .5 - 164) * 1.25) ** 2) ** .5, 158 - y)
        edge = max(min(1, 4 - abs(head - 3), 1), min(1, 4 - abs(body - 3), 1), 0)
        return (142, 142, 147, int(200 * edge))
    out = {'show_ring_%s.png' % kind: ring_picture(w, h, w // 2 if kind == 'people' else 20) for kind, (w, h, _, _, _) in ROW_LOOK.items()}
    out['show_person.png'] = p.png(210, 210, person)
    return out


def below():
    """Starring, Crew, More Like This, Videos & Trailers under the episodes: show_row with this page's own ids (5301 +), shown on the show's page only."""
    out = []
    ids = [SHOW_ID + n for n, (k, _) in enumerate(SHOW_ROWS)]
    for n, (key, info) in enumerate(SHOW_ROWS):
        row = next(r for r in p.INFO_ROWS if r[0] == key)
        up = ''.join('<onup condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</onup>' % (i, i) for i in ids[:n][::-1]) + '<onup>60</onup>'
        down = ''.join('<ondown condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</ondown>' % (i, i) for i in ids[n + 1:])
        xml = show_row(n, key, row[1], up, down)
        xml = late_rows(xml, SHOW_ID + n)
        out.append(ET.fromstring(xml))
    return out


# Owner (real mouse, 2026-12-18): a show page showed the PREVIOUS show's picture for a moment. The page is kept in memory (MyVideoNav,
# KEEP_IN_MEMORY) and Kodi keeps drawing the old listing while it fetches the new one (Container.IsUpdating), so the art, the title and the
# plot of the show before are shown until the new show arrives. They are drawn clear until the new listing is there, then fade in: a
# conditional animation, not <visible>, because the plot sits in the page's grouplist and a hidden child would move everything under it.
FRESH = '<animation effect="fade" start="100" end="0" time="150" condition="Container.IsUpdating">Conditional</animation>'


def hero(shared):
    art = '$VAR[Portrait_Show_Art]'
    xml = (p.image(0, 0, W, HERO, art, p.WHITE, FRESH, '>scale', background=True) +
           p.image(0, 0, 1300, HERO, 'special://skin/extras/windows/hero_left.png') +
           p.image(0, 0, 1000, HERO, 'special://skin/extras/windows/hero_left.png') +
           p.image(0, HERO - 260, W, 260, p.MEDIA + 'hero_fade.png') +
           p.label(X, 130, 1200, 150, '$VAR[Portrait_Show_Title]', 'wd_title', p.WHITE, 'left', '<aligny>bottom</aligny><wrapmultiline>false</wrapmultiline><scroll>false</scroll>' + FRESH + ROOM_FOR_BACK) +
           p.label(X, 320, 1100, 40, '[COLOR %s]$VAR[Portrait_Show_Rating,\u2605 ]  [/COLOR]$VAR[Portrait_Show_Year]$VAR[Windows_Show_Seasons]$VAR[Portrait_Show_Genres,  \u00b7  ]' % p.ACCENT,
                   'wd_body', p.GREY, 'left') +
           p.label(X, 452, 900, 32, '$INFO[Window(Home).Property(KodiIOS.ShowContinueLeft)]', 'wd_caption', p.GREY, 'left', '<visible>%s</visible>' % HAS_RESUME))
    group = parse('<control type="group"><width>%d</width><height>%d</height>%s</control>' % (W, HERO, xml))[0]
    play = capsule(shared, 9002, X, 368, 330, 72, '$VAR[Windows_Show_Play_Label]', 'primary', p.MEDIA + 'play.png')
    either_play(shared, play)
    group.append(play)
    download = capsule(shared, 9003, X + 346, 368, 300, 72, word('Download'), 'glass', p.ICONS + 'download.png')
    group.append(download)
    chevron = parse(p.icon(X + 346 + 300 - 52, 368 + 24, 24, p.ICONS + 'chevron-down.png', p.WHITE))[0]
    for visible in download.findall('visible'):                 # no Download, no arrow of it left on the art
        chevron.insert(0, deepcopy(visible))
    group.append(chevron)
    # With Download hidden (p.DOWNLOAD_SHOWN) the round buttons close up to Play.
    closed_up = '<animation effect="slide" end="-316,0" time="0" condition="!%s">Conditional</animation>' % p.DOWNLOAD_SHOWN
    # The round buttons beside Download (board 1): queue, mark watched, favourites / more. They act on the page's focused item through Kodi's own actions.
    for n, (glyph, action, shown) in enumerate(ROUND):
        ident = 9111 + n
        extra = ('<visible>%s</visible>' % shown) if shown else ''
        node = parse(p.circle_button(ident, X + 346 + 300 + 16 + n * 88, 368, 72, glyph, action, extra).replace('p_btn', 'wd_button'))[0]
        if glyph == 'bell.png':      # gold while the show is followed, as the phone's bell
            node.append(parse(p.icon((72 - 46) // 2, (72 - 46) // 2, 46, p.ICONS + glyph, p.BELL_GOLD, '<visible>!String.IsEmpty(Window(Home).Property(KodiIOS.Bell.On))</visible>'))[0])
        node.append(parse(closed_up)[0])
        group.append(node)
    # The title page's blue outline (tester 2026-12-24: nothing showed which button of a show page had the keys).
    for ident, x, width in [(9002, X, 330), (9003, X + 346, 300)] + [(i, X + 662 + n * 88, 72) for n, i in enumerate(ROUND_IDS)]:
        ring = parse(p.image(x, 368, width, 72, p.MEDIA + title.RING, p.WHITE, '<visible>Control.HasFocus(%d)</visible>' % ident, border=36))[0]
        if ident in ROUND_IDS:
            ring.append(parse(closed_up)[0])
        group.append(ring)
    order = [9002, 9003] + ROUND_IDS
    # Owner 2026-12-20 (#193): once a season is opened as the page itself (show_watch's fallback, or a tapped season) the page shows episodes in list 52 and both 61 and
    # 60 are hidden, so Down from Play went nowhere. Kodi takes the first ondown whose condition holds.
    down = ('<ondown condition="Control.IsVisible(%d)">%d</ondown><ondown condition="Control.IsVisible(52)">52</ondown><ondown>60</ondown>'
            % (CHIP_ID, CHIP_ID))
    for i, ident in enumerate(order):
        button = find(group, ident)
        for tag in ('ondown', 'onright', 'onleft'):
            for old in button.findall(tag):
                button.remove(old)
        extra = down + (('<onright>%d</onright>' % order[i + 1]) if i + 1 < len(order) else '') + (('<onleft>%d</onleft>' % order[i - 1]) if i else '')
        # Play and the first round button step over a hidden Download.
        if ident == 9002:
            extra = down + '<onright condition="%s">9003</onright><onright>%d</onright>' % (p.DOWNLOAD_SHOWN, order[2])
        elif ident == order[2]:
            extra = extra.replace('<onleft>9003</onleft>', '<onleft condition="%s">9003</onleft><onleft>9002</onleft>' % p.DOWNLOAD_SHOWN)
        for node in parse(extra):
            button.append(node)
        if ident in ROUND_IDS:
            button.append(ET.fromstring('<onup>9001</onup>'))
    return group


# Owner 2026-12-12: only two round buttons: the star adds the show to Favourites, the bell tracks it for upcoming seasons (the page's own bell, 9004, same script).
FAVOURITE = ('RunScript(service.kodi.windows.bootstrap,favourite,$ESCINFO[ListItem.TVShowTitle,title=],'
             '$ESCINFO[Container.FolderPath,path=],$ESCINFO[ListItem.Art(tvshow.poster),thumb=])')
BELL = ('RunScript(service.kodi.ios.bootstrap,anticipated_bell,tmdb=$INFO[Window(Home).Property(KodiIOS.Bell.Tmdb)],$ESCINFO[ListItem.TVShowTitle,title=])')
ROUND = (('star.png', FAVOURITE, ''), ('bell.png', BELL, p.bell_shown()))
ROUND_IDS = [9111 + n for n in range(len(ROUND))]
CHIP_ID = 61
CHIP_LIMIT = 80      # season chips a show can have (long-running shows have dozens of seasons)
# A chip names its season by its place in the whole row (CurrentItem). Its place on the screen (Position) picked another season once either list had scrolled.
CHIP_PICK = ''.join('<onclick condition="Integer.IsEqual(Container(%d).CurrentItem,%d)">SetFocus(50,%d,absolute)</onclick>' % (CHIP_ID, n + 1, n) for n in range(CHIP_LIMIT))
# PC hot-edit (owner: "put a slider bar under it so people know to slide"): a grey pill track with a white pill thumb under the season chips, for shows with more than 8 seasons;
# dragging it scrolls the chips (list 61's pagecontrol). Skin pill textures: pill21 border 10 for the track, pill16 border 7 for the thumb (a border over half the height gives boxy ends).
MANY = 'Container.Content(seasons) + Integer.IsGreater(Container(50).NumItems,8)'
SLIDER = ('<control type="image"><left>72</left><top>136</top><width>1776</width><height>20</height><texture border="10" colordiffuse="FF3A3A3C">special://skin/extras/portrait/pill21.png</texture>'
          '<visible>%s</visible></control>'
          '<control type="scrollbar" id="6199"><left>75</left><top>139</top><width>1770</width><height>14</height><texturesliderbackground />'
          '<texturesliderbar border="7" colordiffuse="FFE5E5EA">special://skin/extras/portrait/pill16.png</texturesliderbar>'
          '<texturesliderbarfocus border="7" colordiffuse="FFFFFFFF">special://skin/extras/portrait/pill16.png</texturesliderbarfocus>'
          '<textureslidernib /><textureslidernibfocus /><orientation>horizontal</orientation><showonepage>false</showonepage>'
          '<onup>9002</onup><ondown>60</ondown><visible>%s</visible></control>') % (MANY, MANY)
BODY_GROUP = 9561
ROWS_GROUP = 9562    # the rows under the episodes (episode_fit.ROWS_AT)
BODY_HEIGHT = 400000   # never scrolls: taller than any season and every row under it
PLOT_BOX = 132         # four whole lines of 31.5 and room for the tails of the last one (cut at 126); a longer plot scrolls inside them
SEASONS_TOP = HERO + 14 + PLOT_BOX + 10
LIST_TOP = SEASONS_TOP + 150
BACK_X = 4           # Back's ring is 96 wide from 6 right of here: whole on the screen with air (Sir's photo, 2026-12-27: it was cut by the left edge), clear of the titles at 111
# Sir's choice A, 2026-12-31 (40 Design/Boards/v1.5/show-back-arrow-A-B.png): Back stays while the page moves, so the title, "Episodes" and the season chips make room for it
# once the page is scrolled. Only these three: the small line, the buttons and the plot stay where they are. input_feel.PageDraw says when.
ASIDE = 48
ROOM_FOR_BACK = ('<animation effect="slide" start="0,0" end="%d,0" time="150" tween="cubic" easing="out" condition="!String.IsEmpty(Window(videos).Property(KodiWinAside))">Conditional'
                 '</animation>') % ASIDE
CHIP_H = 52
CHIP_RING = 'wd_focus_52.png'     # the title page's blue outline at a season chip's height


def season_row(shared):
    """"Episodes", then one chip per season (approved board 1) instead of the small dropdown. The chips are their own list (61, the show's seasons by the same path the page was opened
    with); a click or Enter on one moves the page's own season list (50, which feeds the episodes) to that season and drops into the episodes. The old dropdown 9005 stays in the page
    (its shared actions are the page's season menu) but is not drawn, so an episodes page that still has it works."""
    original = find(shared, 9005)
    visible = None
    for node in shared.iter('control'):
        if node.get('type') == 'group' and any(c is original for c in node.iter('control')):
            visible = node.find('visible')
    on = '[String.IsEqual(ListItem.Season,Container(50).ListItem.Season) + !String.IsEmpty(ListItem.Season) + !System.HasActiveModalDialog]'
    # Owner 2026-12-20 (#194, Breaking Bad opened after Game of Thrones): the window is kept in memory and this row held GoT's chips for 5 s; drawn only while
    # they name the page's show (the episode rows' SAME_SHOW guard, proven on screen the same day).
    chip = lambda focused: (
        '<control type="group"><left>0</left><top>0</top><visible>String.IsEqual(ListItem.DBType,season) + [' + SAME_SHOW % (CHIP_ID, CHIP_ID) + ']</visible>' +
        p.surface(0, 0, 190, CHIP_H, 'round_s.png', 'FFFFFFFF', 26, '<visible>%s</visible>' % on) +
        p.surface(0, 0, 190, CHIP_H, 'round_s.png', p.SURFACE2, 26, '<visible>!%s</visible>' % on) +
        '<control type="label"><left>0</left><top>0</top><width>190</width><height>%d</height><font>wd_caption</font><align>center</align><aligny>center</aligny>'
        '<textcolor>FF000000</textcolor><label>$VAR[Windows_Season_Chip]</label><visible>%s</visible></control>' % (CHIP_H, on) +
        '<control type="label"><left>0</left><top>0</top><width>190</width><height>%d</height><font>wd_caption</font><align>center</align><aligny>center</aligny>'
        '<textcolor>FFFFFFFF</textcolor><label>$VAR[Windows_Season_Chip]</label><visible>!%s</visible></control>' % (CHIP_H, on) +
        (p.image(0, 0, 190, CHIP_H, p.MEDIA + CHIP_RING, p.WHITE, '<visible>Control.HasFocus(%d)</visible>' % CHIP_ID, border=CHIP_H // 2) if focused else '') + '</control>')
    xml = ('<control type="group"><width>%d</width><height>150</height>' % W +
           p.label(X, 0, 700, 56, word('Episodes'), 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll><visible>!Container.Content(seasons)</visible>' + ROOM_FOR_BACK) +
           p.label(X, 0, 700, 56, word('Episodes'), 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll><visible>Container.Content(seasons)</visible>' + ROOM_FOR_BACK) +
           ('<control type="list" id="%d"><left>%d</left><top>70</top><width>%d</width><height>%d</height><orientation>horizontal</orientation>'
            '<pagecontrol>6199</pagecontrol><onup>9002</onup><ondown>60</ondown><scrolltime tween="cubic" easing="out">250</scrolltime><visible>Container.Content(seasons) + Integer.IsGreater(Container(50).NumItems,1)</visible>'
            '%s<onclick>SetFocus(%d)</onclick>' + ROOM_FOR_BACK +
            '<itemlayout width="202" height="%d">%s</itemlayout><focusedlayout width="202" height="%d">%s</focusedlayout>'
            '<content target="videos">$INFO[Container.FolderPath]</content></control>') % (
                CHIP_ID, X, W - X, CHIP_H + 8, CHIP_PICK, CHIP_ID, CHIP_H + 8, chip(False), CHIP_H + 8, chip(True)) + SLIDER + '</control>')
    group = ET.fromstring(xml)
    if visible is not None:
        group.insert(0, deepcopy(visible))
    button = ET.fromstring('<control type="button" id="9005"><left>%d</left><top>0</top><width>440</width><height>56</height><label></label><texturefocus /><texturenofocus />'
                           '<visible>!Container.Content(seasons)</visible></control>' % (W - X - 440))
    for item in original.findall('onclick'):
        button.append(deepcopy(item))
    group.append(button)
    return group


MARKED = 'Control.HasFocus(60) | Control.HasFocus(52) | [Window.IsVisible(contextmenu) + [String.IsEqual(Window(Home).Property(Portrait.MenuRow),60) | String.IsEqual(Window(Home).Property(Portrait.MenuRow),52)]]'
SEEN = 'Integer.IsGreater(ListItem.PlayCount,0)'
# The shared tick waits for ListItem.IsPlayed, which Kodi does not set on a page's own list: here the play count shows it, as it dims the row.
TICK = '!Skin.HasSetting(Indicator.DisableWatched) + ' + SEEN


def episode(focused):
    """One big row (approved board 2): the number, a 352 x 198 picture with its progress bar and watched tick, then the title, the small line and the plot. The focused row sits on a
    dark card with a white rim, and its picture carries the play button; a row already watched is dimmed. The rim also stays while the right-click menu is open (board 3)."""
    w = W - 2 * X
    num, tx = 66, 66 + THUMB[0] + 32
    glow = ''
    if focused:
        glow = (p.surface(4, 0, w - 4, ROW_H - 4, 'round_s.png', 'FFFFFFFF', 26, '<visible>%s</visible>' % MARKED) +
                p.surface(7, 3, w - 10, ROW_H - 10, 'round_s.png', p.SURFACE, 26, '<visible>%s</visible>' % MARKED))
    dim = '<visible>!%s</visible>' % SEEN
    dimmed = '<visible>%s</visible>' % SEEN
    return ('<control type="group"><left>%d</left><visible>String.IsEqual(ListItem.DBType,episode)</visible>' % X + glow +
            p.label(0, 18, 60, 198, '$INFO[ListItem.Episode]', 'wd_heading', p.GREY, 'center', '<aligny>center</aligny>') +
            p.image(num, 18, THUMB[0], THUMB[1], p.MEDIA + 'white.png', p.SURFACE, diffuse=p.MEDIA + 'thumb_mask.png') +
            p.image(num, 18, THUMB[0], THUMB[1], '$VAR[Portrait_Thumb]', p.WHITE, dim, '>scale', p.MEDIA + 'thumb_mask.png', background=True) +
            p.image(num, 18, THUMB[0], THUMB[1], '$VAR[Portrait_Thumb]', '66FFFFFF', dimmed, '>scale', p.MEDIA + 'thumb_mask.png', background=True) +
            ((p.image(num + THUMB[0] // 2 - 32, 18 + THUMB[1] // 2 - 32, 64, 64, p.MEDIA + 'glass_72.png', p.WHITE, '<visible>%s</visible>' % MARKED) +
              p.icon(num + THUMB[0] // 2 - 12, 18 + THUMB[1] // 2 - 14, 28, p.MEDIA + 'play.png', p.WHITE, '<visible>%s</visible>' % MARKED)) if focused else '') +
            p.episode_badges(num, 18, THUMB[0], THUMB[1]).replace(p.BADGE['watched'], TICK) +
            p.label(tx, 20, w - tx, 40, '$INFO[ListItem.Title]', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>' + dim) +
            p.label(tx, 20, w - tx, 40, '$INFO[ListItem.Title]', 'wd_button', p.GREY, 'left', '<scroll>false</scroll>' + dimmed) +
            p.label(tx, 64, w - tx, 30, '$INFO[ListItem.Duration(mins),,m]$INFO[ListItem.Premiered,  \u00b7  ]$INFO[ListItem.Property(KodiIOS.EpisodeNote),  \u00b7  ]', 'wd_caption', p.GREY) +
            p.label(tx, 94, w - tx, 30, '$INFO[Window(Home).Property(KodiIOS.ShowContinueLeft)]', 'wd_caption', p.ACCENT, 'left', '<visible>%s</visible>' % p.SHOW_CONTINUE) +
            plot(tx, w - tx - 40, focused) + '</control>')


PLOT_TOP, PLOT_H, FADE_H = 112, 96, 30


def plot(x, width, focused):
    """The plot in a box of fixed height (every row the same size). Item D (owner 2026-12-14: "the plot is cut in the middle of a sentence"): a text box shows whole lines only, so a long plot
    ended mid-sentence with nothing to say more was there. Now the last line fades into the row, so the cut reads as an edge, and the focused row scrolls through the whole plot (autoscroll)."""
    box = ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_caption</font><textcolor>%s</textcolor><label>$INFO[ListItem.Plot]</label>'
           '<autoscroll delay="2500" time="2500" repeat="4000">%s</autoscroll></control>' % (x, PLOT_TOP, width, PLOT_H, p.GREY, 'true' if focused else 'false'))
    shade = p.SURFACE if focused else p.BG
    fade = p.image(x, PLOT_TOP + PLOT_H - FADE_H, width, FADE_H, p.MEDIA + 'fade_up.png', shade, '<visible>%s</visible>' % ('!Control.HasFocus(60) + !Control.HasFocus(52)' if focused else 'true'))
    return box + (fade if not focused else '')


def restyle_list(node):
    """A shared episode list keeps its id, content and navigation; the rows become wide."""
    for tag in ('itemlayout', 'focusedlayout'):
        for old in node.findall(tag):
            node.remove(old)
    node.find('left').text = '0'
    node.find('width').text = str(W)
    # The right-click menu is a dialog and cannot read this row: the row says where it is, so the menu opens beside it and the row keeps its rim (board 3).
    ident = node.get('id')
    for text in ('SetProperty(Portrait.MenuRow,%s,home)' % ident, 'SetProperty(Portrait.MenuWide,2,home)', 'ClearProperty(Portrait.MenuShow,home)'):
        ET.SubElement(node, 'onfocus').text = text
    for tag, focused in (('itemlayout', False), ('focusedlayout', True)):
        layout = ET.fromstring('<%s height="%d">%s</%s>' % (tag, ROW_H, episode(focused), tag))
        node.append(layout)


# The episode rows of the show before were drawn for 3 to 5 s under the next show's title (PC 2026-12-12: The Simpsons under Orange Is the New Black): the list is held back while its
# rows name a different show from the seasons row. Empty on either side shows the rows as before.
SAME_SHOW = ('String.IsEmpty(Container(50).ListItem.TVShowTitle) | String.IsEmpty(Container(%d).ListItem.TVShowTitle) | '
             'String.IsEqual(Container(50).ListItem.TVShowTitle,Container(%d).ListItem.TVShowTitle)')


# The episodes' address: the season's folder. show_watch adds a number when the list stayed empty, which makes Kodi ask for it again where it is.
EPISODES_FROM = '$INFO[Container(50).ListItem.FolderPath]$INFO[Window(videos).Property(KodiWinReload),&amp;reload=,]'


def show_list(shared_page):
    """The page that takes the shared vertical scroller's place (same id, same visibility). One group the service moves (page_scroll): hero, plot and season chips at fixed
    heights, then a grouplist too tall ever to scroll that stacks every episode (episode_fit.py sets the height) and the rows below. Its height is also why the mouse reaches
    a row that is partly below the screen: a grouplist only passes the mouse to a child wholly inside its own box."""
    shared = shared_page
    old = find(shared, 9900)
    page = ET.Element('control', {'type': 'group', 'id': '9900'})
    for tag, text in (('left', '-420'), ('top', '0'), ('width', str(W)), ('bottom', '0')):
        ET.SubElement(page, tag).text = text
    page.append(deepcopy(old.find('visible')))
    page.append(hero(shared))
    page.append(ET.fromstring('<control type="textbox"><left>%d</left><top>%d</top><width>1100</width><height>%d</height><font>wd_body</font><textcolor>%s</textcolor>'
                              '<label>$VAR[Portrait_Show_Plot]</label><autoscroll delay="4000" time="2000" repeat="8000">true</autoscroll>%s</control>'
                              % (X, HERO + 14, PLOT_BOX, p.GREY, FRESH)))
    seasons = season_row(shared)
    ET.SubElement(seasons, 'top').text = str(SEASONS_TOP)
    page.append(seasons)
    lists = ET.Element('control', {'type': 'grouplist', 'id': str(BODY_GROUP)})
    for tag, text in (('left', '0'), ('top', str(LIST_TOP)), ('width', str(W)), ('height', str(BODY_HEIGHT)), ('orientation', 'vertical'), ('itemgap', '0'), ('usecontrolcoords', 'true')):
        ET.SubElement(lists, tag).text = text
    for ident in (50, 60, 52):
        node = deepcopy(find(old, ident))
        if ident == 50:
            # The phone's own season list: it feeds the episodes and takes the season chips' clicks, but is never seen on the PC, where its pills lay over Back (page check,
            # 2026-12-27; in 1.3 too). Off the screen rather than hidden: hidden, it would stop being the page's view.
            node.find('left').text = str(-2 * W)
            for tag in ('onup', 'ondown'):     # unseen, so a key pressed while the page still loads must lead to something with a ring
                for o in node.findall(tag):
                    node.remove(o)
            node.append(ET.fromstring('<onup>9002</onup>'))
            node.append(ET.fromstring('<ondown condition="Control.IsVisible(60)">60</ondown>'))
            node.append(ET.fromstring('<ondown>9002</ondown>'))
        if ident != 50:
            restyle_list(node)
            node.find('height').text = str(BODY_HEIGHT)   # so tall it never scrolls by itself: Kodi counts its rows per page once (episode_fit.py)
            # Keep the provider container alive while its old rows belong to
            # another show. Hiding the container also stops its dynamic content
            # from updating, leaving a blank list until show_watch navigates away.
            # Hide only the rendered rows; the container can fetch the new season.
            for layout in (node.find('itemlayout'), node.find('focusedlayout')):
                guard = ET.Element('control', {'type': 'group'})
                ET.SubElement(guard, 'visible').text = SAME_SHOW % (int(ident), int(ident))
                guard.extend(list(layout))
                for child in list(layout):
                    layout.remove(child)
                layout.append(guard)
            if ident == 60:
                # Owner 2026-12-18 (C.I.D. opened with Squid Game's episodes): while the page's listing is still the show before (Container.IsUpdating) the season row
                # names that show too, so SAME_SHOW passes; then the new season's rows take a few seconds (1547 for C.I.D.) while Kodi keeps the old ones
                # (Container(60).IsUpdating). The list is drawn clear for both, not hidden: hiding it would move the page and stop its content updating.
                node.append(ET.fromstring('<animation effect="fade" start="100" end="0" time="150" condition="Container.IsUpdating | Container(60).IsUpdating">Conditional</animation>'))
            if ident == 60:                      # up from the first episode goes to the chips (or the buttons when there are none)
                for tag in ('onup',):
                    for o in node.findall(tag):
                        node.remove(o)
                for t in ('<onup condition="Control.IsVisible(%d)">%d</onup>' % (CHIP_ID, CHIP_ID), '<onup>9002</onup>'):
                    node.append(ET.fromstring(t))
            for o in node.findall('ondown'):
                node.remove(o)
            for n in range(len(SHOW_ROWS)):         # Down from the last episode goes to the first row below that has something in it
                node.append(ET.fromstring('<ondown condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</ondown>' % (SHOW_ID + n, SHOW_ID + n)))
        if ident == 60:
            node.find('content').text = EPISODES_FROM.replace('&amp;', '&')
            # PC 2026-12-18 (Squid Game: Down on the last episode threw the page back to its top): a grouplist rewrites the Up / Down of each DIRECT child to
            # its neighbours when the page loads (Kodi CGUIControlGroupList::AddControl), so list 60's own Up / Down became 50 and 52, two view lists, and
            # Kodi sends focus on a view list to the season list 50 (the 'focus left on the hidden season list' rescues). Inside a group the list keeps them;
            # the grouplist spaces the page by the group's height, which episode_fit sets with the list's.
            group = ET.Element('control', {'type': 'group', 'id': str(EPISODES_GROUP)})
            for tag, text in (('left', '0'), ('top', '0'), ('width', str(W)), ('height', str(TALL_LIST))):
                ET.SubElement(group, tag).text = text
            group.append(deepcopy(node.find('visible')))
            group.append(node)
            node = group
        (page if ident == 50 else lists).append(node)
    page.append(lists)
    # The rows sit in their own group ON TOP of the episodes, moved under the last one by episode_fit. Inside the grouplist the episode list, laid out 400000 high, took every
    # click and hover meant for them (seen in Kodi 2026-12-26: a pointer on a poster or an arrow focused list 60). Until it is placed it waits far below the screen.
    layer = ET.Element('control', {'type': 'group', 'id': str(ROWS_GROUP)})      # a plain group: Kodi's Python getControl does not know grouplists (RuntimeError)
    for tag, text in (('left', '0'), ('top', str(BODY_HEIGHT)), ('width', str(W)), ('height', str(BODY_HEIGHT))):
        ET.SubElement(layer, tag).text = text
    rows = ET.SubElement(layer, 'control', {'type': 'grouplist'})
    for tag, text in (('left', '0'), ('top', '0'), ('width', str(W)), ('height', str(BODY_HEIGHT)), ('orientation', 'vertical'), ('itemgap', '0'), ('usecontrolcoords', 'true')):
        ET.SubElement(rows, tag).text = text
    rows.extend(below())
    page.append(layer)
    return page


def below_heights():
    """How tall each row under the episodes is, from the generated rows themselves."""
    return [int(node.findtext('height')) for node in below()]


BARS = ((9900, 9990), (51, 9991), (53, 9992))     # (scrolling control, its scroll bar)
# Owner 2026-12-20 (#194, "it like has 2 of them", "we need one main bar"): e06479e6 swapped in the episode list's own bar whenever an episode had focus, and with the
# trackpad focus lands on the episodes and leaves them all the time, so two bars of different length traded places. One bar: the page's, sized by the whole page,
# hidden while a show is still loading so it never jumps in sight.
# Owner 2026-12-20 (#196, "the drag bar still changes sizes when i open a show ... not nearly as bad"): the page still grew after the bar appeared, when episode_fit sized
# the episode block (every 0.5 s). The bar waits for episode_fit's mark for this list. Owner 2026-12-20 ("drag bar missing at start"): waiting for the rows below as well
# kept it away for seconds on a slow TMDb answer; the rows keep their place while they load (late_rows), so the bar does not wait for them.
FITTED = '[String.IsEqual(Window(videos).Property(KodiWinFitted),Container(60).FolderPath) | String.IsEqual(Window(videos).Property(KodiWinFitted),Container(52).FolderPath)]'
PAGE_BAR_SETTLED = ' + !Container.IsUpdating + !Container(60).IsUpdating + ' + FITTED
# Owner 2026-12-15 ("one smooth page"): the episodes are one tall list inside the page's scroller, so the page scrolls as a whole (title block, season chips, every episode) and the bar
# follows the page. A list that scrolled inside the page left the title block and the bar separate from the episodes.
EPISODES_GROUP = 9560   # the group round list 60 (episode_fit.WRAP)
TALL_LIST = 928        # four rows (4 x 232): a list taller than the window made Kodi scroll the page to the list's bottom whenever it took focus (mouse or key), hiding the selected first row; at 928 the whole list fits, the first rows show, and longer seasons scroll inside the list (episode_fit.py sets the same cap)


def pin_to_canvas(node):
    """Owner 2026-12-21 (3:2 laptop, "focus the remaining 3:2 stuff"): on the 1280 canvas the show page stopped 200 units above the bottom. The page, its holder, its bar and
    the mouse door end at the canvas bottom instead of a fixed 1080 (ui/screenshape.py: on 16:9 nothing changes)."""
    height = node.find('height')
    if height is not None and height.text == str(H) and (node.findtext('top') or '0') == '0':
        node.remove(height)
        ET.SubElement(node, 'bottom').text = '0'


def scroll_bar(ident, visible, extra=''):
    """A slim vertical bar at the right edge, as on Home and the other wide pages (home.scrollbar): the mouse drags or clicks it, the wheel scrolls the list it is linked to."""
    tex = lambda tag, colour: '<%s colordiffuse="%s">%swhite.png</%s>' % (tag, colour, p.MEDIA, tag)
    return ET.fromstring('<control type="scrollbar" id="%d"><left>1902</left><top>130</top><width>10</width><bottom>10</bottom>%s%s%s<textureslidernib /><textureslidernibfocus />'
                         '<orientation>vertical</orientation><showonepage>false</showonepage><visible>%s</visible>%s</control>'
                         % (ident, tex('texturesliderbackground', '12FFFFFF'), tex('texturesliderbar', '55FFFFFF'), tex('texturesliderbarfocus', 'CCFFFFFF'), visible.replace('&', '&amp;'), extra))


def add_bars(root):
    """Item C (owner 2026-12-14: "a scroll bar for fluid scrolling"): the show page (episodes), the plain list 51 (search results, Library lists) and the poster grid 53 (genre grid,
    results) each get a bar bound to them with `pagecontrol`, shown with the control, and a smooth scroll time. Returns how many were added."""
    holder, added = root.find('controls'), 0
    for target, bar in BARS:
        node = next((n for n in root.iter('control') if n.get('id') == str(target)), None)
        if node is None or holder is None or any(n.get('id') == str(bar) for n in root.iter('control')):
            continue
        visible = node.findtext('visible') or 'true'
        if target == 9900:                    # the show page is not a scroller: its bar is a picture the service sizes and drags (page_scroll)
            # Board settings-21 (ui/scrollbars.py restyle_one): 18 wide with round ends on a faint track; 8 clear on each side of the picture.
            for ident, top, height, colour in ((0, 130, None, '1AFFFFFF'), (bar, 130, 120, '73FFFFFF')):
                size = '<bottom>10</bottom>' if height is None else '<height>%d</height>' % height
                part = ET.fromstring('<control type="image"><left>1886</left><top>%d</top><width>34</width>%s<texture colordiffuse="%s" border="8,9,8,9">special://skin/extras/portrait/bar_18.png</texture>'
                                     '<animation effect="fade" start="0" end="100" time="200">Visible</animation></control>' % (top, size, colour))
                if ident:
                    part.set('id', str(ident))
                ET.SubElement(part, 'visible').text = '[%s]%s + !String.IsEmpty(Window(videos).Property(KodiWinLong))' % (visible, PAGE_BAR_SETTLED)
                holder.append(part)
            added += 1
            continue
        for old in node.findall('pagecontrol'):
            node.remove(old)
        ET.SubElement(node, 'pagecontrol').text = str(bar)
        if node.find('scrolltime') is None:
            ET.SubElement(node, 'scrolltime', {'tween': 'cubic', 'easing': 'out'}).text = '300'
        holder.append(scroll_bar(bar, visible))
        added += 1
    return added


def add_cover(root, scroller):
    """Draws the show scroller transparent while a page left scrolled down settles. Once only: a page that already has the cover is left alone."""
    if any(n.text == 'ClearProperty(KodiWinSettled,videos)' for n in root.findall('onload')):
        return
    # The bounce (owner 2026-12-17, repro with 100 ms screenshots: Naruto opened showing episodes 16-20, then slid up to the title): the page is kept in memory and its scroller keeps the
    # offset it had when the person left it, until the alarms above move focus to Back and Play. When the page was left scrolled down (not on the title block) it is drawn fully transparent
    # until showtop has moved focus and the scroll has finished (KodiWinSettled); a page left on its title block, or coming back from the player, is never covered. A 5 s alarm lifts the cover
    # even if the script never runs.
    title = 'Control.HasFocus(9001) | Control.HasFocus(9002) | Control.HasFocus(9003) | Control.HasFocus(9111) | Control.HasFocus(9112) | Control.HasFocus(61)'
    ET.SubElement(root, 'onload').text = 'ClearProperty(KodiWinSettled,videos)'
    # Back from the player no script runs, so the cover is lifted here. Its own "not from the player" test below is true again by the time the page draws: the page was
    # black for the whole 5 s after every video (photographed, 2026-12-27).
    ET.SubElement(root, 'onload', {'condition': 'Window.Previous(fullscreenvideo) | Window.Previous(videoosd)'}).text = 'SetProperty(KodiWinSettled,1,videos)'
    ET.SubElement(root, 'onload').text = 'AlarmClock(KodiWinSettle,SetProperty(KodiWinSettled,1,videos),00:05,silent)'
    ET.SubElement(root, 'onunload', {'condition': title}).text = 'ClearProperty(KodiWinStale,videos)'
    ET.SubElement(root, 'onunload', {'condition': '![%s]' % title}).text = 'SetProperty(KodiWinStale,1,videos)'
    # A black picture over the scroller, shown by the same condition. (A zero-length fade animation was tried first on the Test Build: it covered the page but never lifted, the page stayed black.)
    cond = '!String.IsEmpty(Window(videos).Property(KodiWinStale)) + String.IsEmpty(Window(videos).Property(KodiWinSettled)) + !Window.Previous(fullscreenvideo) + !Window.Previous(videoosd)'
    cover = ET.Element('control', {'type': 'image'})
    for tag in ('left', 'top', 'width', 'height', 'bottom'):            # the scroller ends at the canvas bottom (pin_to_canvas): the cover does too
        if scroller.find(tag) is not None:
            ET.SubElement(cover, tag).text = scroller.findtext(tag)
    ET.SubElement(cover, 'texture', {'colordiffuse': 'FF000000'}).text = 'special://skin/extras/portrait/white.png'
    ET.SubElement(cover, 'visible').text = cond
    for parent in root.iter():
        if scroller in list(parent):
            parent.insert(list(parent).index(scroller) + 1, cover)
            break


def place(page_xml):
    """The column.py-placed MyVideoNav page with its show scroller replaced by the wide show page."""
    root = ET.fromstring(page_xml)
    column = None
    for node in root.iter('control'):
        for child in list(node):
            if child.tag == 'control' and child.get('id') == '9900':
                column, old = node, child
    if column is None:
        raise ValueError('The show scroller 9900 is missing from the generated page')
    pin_to_canvas(column)
    new = show_list(column)
    # PC hot-edit (round 5): the grouplist only scrolls to Play when focus MOVES INTO it from outside; a SetFocus made while the page loads does not scroll it, and Kodi
    # puts focus on the episode list after the folder has loaded. So at 3 s focus goes to Back (outside the list), at 4 s to Play: the page jumps to its title block.
    for text in ('AlarmClock(KodiWinTopA,RunScript(service.kodi.windows.bootstrap,showfocus,9001),00:03,silent)', 'AlarmClock(KodiWinTopB,RunScript(service.kodi.windows.bootstrap,showfocus,9002),00:04,silent)',
                 'RunScript(service.kodi.windows.bootstrap,showtop)'):   # the script waits for the page to load: from Home it loads after 4 s (PC 2026-12-12)
        # Item E (log 2026-12-14 08:22:04: focus 52, 9002, 52, 9002 in 2.4 s): the window loads again when a video stops, and these ran again 3 and 4 s later over the person's own focus.
        # They are for opening the page only, so they are skipped when the page comes back from the player.
        ET.SubElement(root, 'onload', {'condition': '!Window.Previous(fullscreenvideo) + !Window.Previous(videoosd)'}).text = text
    for name in ('KodiWinSlid', 'KodiWinAside'):
        ET.SubElement(root, 'onload', {'condition': '!Window.Previous(fullscreenvideo) + !Window.Previous(videoosd)'}).text = 'ClearProperty(%s,videos)' % name
    # The window-level fade at the top drew a black bar over the first episode row while an episode list had focus.
    for holder in root.iter():
        for child in list(holder):
            if child.tag == 'control' and child.get('type') == 'image' and 'fade_down.png' in (child.findtext('texture') or '') and child.find('visible') is None:
                ET.SubElement(child, 'visible').text = '!Control.HasFocus(52) + !Control.HasFocus(60)'
    for node in root.iter('control'):                      # Back sits at the page's left edge, not inside the phone column
        if node.get('type') == 'group' and any(c.get('id') == '9001' for c in node.findall('control')):
            node.find('left').text = str(BACK_X - 420)   # in the left margin, clear of the episode numbers when the page is scrolled to them (owner, PC screenshots)
    drop_phone_bell(root)
    column[list(column).index(old)] = new
    add_cover(root, new)
    clear_plain_list(root)
    root.find('controls').extend(row_fetchers())
    add_bars(root)
    return ET.tostring(root, encoding='unicode')


def drop_phone_bell(root):
    """The phone's bell (9004, top right) goes: the PC has its own beside Download, so a show with something to come showed two (HOME PC, 2027-01-01)."""
    for holder in root.iter():
        for group in list(holder):
            if group.tag == 'control' and group.get('type') == 'group' and any(c.get('id') == '9004' for c in group.findall('control')):
                holder.remove(group)


# Sir 2026-12-26: a show's listing that Kodi holds without its kind drew the skin's plain list ("Season 1, Season 2") after Stop. show_watch.py asks for it again; meanwhile the
# plain list is drawn clear (not hidden: it keeps the focus, so Back still works), and it is drawn again if the listing cannot be put right (KodiWinBare).
BARE = ('String.IsEqual(Container.PluginName,plugin.video.themoviedb.helper) + [String.Contains(Container.FolderPath,info=seasons) | String.Contains(Container.FolderPath,info=episodes)]'
        ' + String.IsEmpty(Window(videos).Property(KodiWinBare))')


def clear_plain_list(root):
    ET.SubElement(find(root, 51), 'animation', {'effect': 'fade', 'start': '100', 'end': '0', 'time': '0', 'condition': BARE}).text = 'Conditional'


def install(skin):
    skin = Path(skin)
    target = skin / '1080i' / 'MyVideoNav.xml'
    if not target.is_file():
        raise ValueError('Place the shared MyVideoNav page first (column.install)')
    target.write_text(place(target.read_text(encoding='utf-8')), encoding='utf-8')
    media = skin / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    (media / CHIP_RING).write_bytes(title.ring_picture(CHIP_H))
    (media / title.RING).write_bytes(title.ring_picture())
    for name, data in row_pictures().items():
        (media / name).write_bytes(data)
    (skin / '1080i' / 'Includes_WindowsShow.xml').write_text(variables(), encoding='utf-8')
    includes = ET.parse(skin / '1080i' / 'Includes.xml')
    root = includes.getroot()
    if not any(n.tag == 'include' and n.get('file') == 'Includes_WindowsShow.xml' for n in root):
        root.insert(0, ET.Element('include', {'file': 'Includes_WindowsShow.xml'}))
        includes.write(skin / '1080i' / 'Includes.xml', encoding='utf-8', xml_declaration=True)
    return ['MyVideoNav.xml']
