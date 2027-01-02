"""Inside an outside add-on on a phone (board v1.5/mobile-23 screens 1, 2 and 7, approved by Sir): two more views and their words for portrait/MyVideoNav.xml.

  54 rows      the add-on's front page (under a card with its icon, name and one line) and every folder that holds no films or shows
  55 posters   films and shows, three across, the name and the year under each

Both show only for an add-on the app does not ship: phone_addon_pages.py (the PC's own addon_browse.py and addon_meta.py) puts AB.Id, AB.Root and AB.Line on the Videos window, and TMDb's
poster and year for a title whose add-on gives none (AB.P<n>, AB.Y<n>; a row finds its place by its label and year). Without it the pages stay what they were."""
import addons_phone_page as look

ROWS, POSTERS = 54, 55
WIN = lambda key: 'Window(videos).Property(%s)' % key
PATH = 'Container.FolderPath'
OUT = '!String.IsEmpty(%s) + String.IsEqual(%s,Container.PluginName)' % (WIN('AB.Id'), WIN('AB.Id'))
FILMS = '[Container.Content(movies) | Container.Content(tvshows)]'
SHOW = '[Container.Content(seasons) | Container.Content(episodes)]'
FRONT = '%s + [String.IsEqual(%s,%s) | [String.StartsWith(%s,%s) + String.EndsWith(%s,/?content_type=video)]]' % (OUT, PATH, WIN('AB.Root'), PATH, WIN('AB.Root'), PATH)
IN_ROWS = '%s + !%s + !%s' % (OUT, FILMS, SHOW)
IN_POSTERS = '%s + %s' % (OUT, FILMS)
SLOTS = 40                              # addon_meta.SLOTS
CARD = 170

# What a row is, by the words in its name: (drawing, colour, words). Everything else is something to open and look through: the blue play tile of Films and Series.
KINDS = (('search', look.GREY_TILE, ('search',)), ('gear', look.GREY_TILE, ('setting', 'tools', 'options', 'preference')),
         ('box', look.GREY_TILE, ('my list', 'watchlist', 'watch list', 'favourite', 'favorite', 'bookmark', 'history')))


def _from_tmdb(letter):
    return ''.join('<value condition="String.IsEqual(ListItem.Label,%s) + String.IsEqual(ListItem.Year,%s) + !String.IsEmpty(%s)">$INFO[%s]</value>' % (
        WIN('AB.N%d' % n), WIN('AB.L%d' % n), WIN('AB.%s%d' % (letter, n)), WIN('AB.%s%d' % (letter, n))) for n in range(SLOTS))


VARIABLES = ('<variable name="Portrait_AB_Poster"><value condition="!String.IsEmpty(ListItem.Art(poster))">$INFO[ListItem.Art(poster)]</value>'
             '<value condition="!String.IsEmpty(ListItem.Art(tvshow.poster))">$INFO[ListItem.Art(tvshow.poster)]</value>%s</variable>'
             '<variable name="Portrait_AB_Year"><value condition="!String.IsEmpty(ListItem.Year)">$INFO[ListItem.Year]</value>%s</variable>') % (_from_tmdb('P'), _from_tmdb('Y'))


def _has(names):
    return '[%s]' % ' | '.join('String.Contains(ListItem.Label,%s)' % name for name in names)


def _tiles(p):
    """The coloured tile of a row. A picture the add-on gives a row in a deeper folder is shown instead."""
    top = (look.ROW - look.TILE) // 2
    own = '![%s] + !String.IsEmpty(ListItem.Art(thumb)) + !String.StartsWith(ListItem.Art(thumb),Default)' % FRONT
    out, before = '', []
    plays = 'String.IsEqual(ListItem.Property(IsPlayable),true)'      # a title is never a tool, whatever words are in its name
    for name, color, names in KINDS:
        shown = ' + '.join(before + [_has(names), '!' + plays, '![%s]' % own])
        out += '<control type="group">%s%s</control>' % (look.see(shown), look.tile(p, look.glyph(p, name), color))
        before.append('!' + _has(names))
    rest = '[%s | [%s]] + ![%s]' % (plays, ' + '.join(before), own)
    out += '<control type="group">%s%s</control>' % (look.see(rest), look.tile(p, look.glyph(p, 'play'), look.BLUE))
    return out + p.image(look.PAD, top, look.TILE, look.TILE, '$INFO[ListItem.Art(thumb)]', p.WHITE, look.see(own), '>scale', p.MEDIA + 'tile100.png', background=True)


def _row(p, focused):
    w = p.WIDTH - 2 * p.SIDE
    ends = ('Integer.IsEqual(ListItem.CurrentItem,1)', 'Integer.IsEqual(ListItem.CurrentItem,Container(%d).NumItems)' % ROWS)
    room = w - look.TX - 90
    year = '!String.IsEmpty(ListItem.Year)'
    name = lambda y, h, shown: p.label(look.TX, y, room, h, '[B]$INFO[ListItem.Label][/B]', 'p_sub', p.WHITE, 'left', '<scroll>true</scroll>' + look.see(shown))
    out = (look.rounded_back(p, w, look.ROW, p.SURFACE2 if focused else p.SURFACE, ends) + p.image(look.TX, look.ROW - 2, w - look.TX, 2, p.MEDIA + 'white.png', p.SEP, look.see('!' + ends[1])) +
           _tiles(p) + name(0, look.ROW, 'String.IsEmpty(ListItem.Year)') + name(26, 58, year) + p.label(look.TX, 84, room, 48, '$INFO[ListItem.Year]', 'p_foot', p.GREY, 'left', look.see(year)) +
           p.icon(w - look.PAD - 34, (look.ROW - 34) // 2, 34, 'chevron-right.png', p.DIM))
    return '<control type="group"><visible>!String.IsEqual(ListItem.Label,..)</visible>%s</control>' % out      # Kodi's own way-back row: Back is on the page


def _poster(p, focused, w, h):
    zoom = '<animation effect="zoom" start="100" end="104" time="160" center="auto">Focus</animation>' if focused else ''
    small = lambda y, high, text, font, color: p.label(4, y, w - 8, high, text, font, color, 'left', '<scroll>true</scroll>')
    return ('<control type="group"><visible>!String.IsEqual(ListItem.Label,..)</visible><control type="group">%s' % zoom + p.image(0, 0, w, h, p.MEDIA + 'white.png', p.SURFACE, diffuse=p.MEDIA + 'poster_mask.png') +
            p.icon((w - 90) // 2, (h - 90) // 2, 90, look.glyph(p, 'play'), p.DIM) + p.image(0, 0, w, h, '$VAR[Portrait_AB_Poster]', p.WHITE, '', '>scale', p.MEDIA + 'poster_mask.png', background=True) +
            '</control>' + small(h + 10, 46, '$INFO[ListItem.Label]', 'p_foot_b', p.WHITE) + small(h + 54, 42, '$VAR[Portrait_AB_Year]', 'p_cap', p.GREY) + '</control>')


def views(p):
    """The two views and the front page's card."""
    w, gap = p.WIDTH - 2 * p.SIDE, 24
    pw = (w - 2 * gap) // 3
    ph, cell = pw * 3 // 2, pw * 3 // 2 + 120
    slide = '<animation effect="slide" end="0,%d" time="0" condition="%s">Conditional</animation>' % (CARD + 30, FRONT)
    ready = '!Container.IsUpdating + '
    rows = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><scrolltime tween="cubic" easing="out">260</scrolltime>'
            '<onup>9001</onup>%s%s<itemlayout height="%d">%s</itemlayout><focusedlayout height="%d">%s</focusedlayout></control>') % (
        ROWS, p.SIDE, look.TOP + 10, w, look.see(ready + IN_ROWS), slide, look.ROW, _row(p, False), look.ROW, _row(p, True))
    size = 'width="%d" height="%d"' % (pw + gap, cell)
    posters = ('<control type="panel" id="%d"><left>%d</left><top>%d</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><onup>9001</onup>'
               '<scrolltime tween="cubic" easing="out">300</scrolltime>%s<itemlayout %s>%s</itemlayout><focusedlayout %s>%s</focusedlayout></control>') % (
        POSTERS, p.SIDE, look.TOP + 10, w + gap, look.see(IN_POSTERS), size, _poster(p, False, pw, ph), size, _poster(p, True, pw, ph))
    y = (CARD - look.TILE) // 2
    room = w - look.TX - look.PAD
    line = '!String.IsEmpty(%s)' % WIN('AB.Line')
    name = lambda top, h, shown: p.label(look.TX, top, room, h, '[B]$INFO[System.AddonTitle(Container.PluginName)][/B]', 'p_sub', p.WHITE, 'left', '<scroll>true</scroll>' + look.see(shown))
    card = ('<control type="group">%s<left>%d</left><top>%d</top>' % (look.see(ready + FRONT + ' + !%s + !%s' % (FILMS, SHOW)), p.SIDE, look.TOP + 10) + p.surface(0, 0, w, CARD, 'card43.png', p.SURFACE, 43) +
            p.surface(look.PAD, y, look.TILE, look.TILE, 'tile100.png', 'FF0F0F10', 28) +
            p.image(look.PAD, y, look.TILE, look.TILE, '$INFO[System.AddonIcon(Container.PluginName)]', p.WHITE, '', '>keep', p.MEDIA + 'tile100.png') +
            name(31, 58, line) + name(0, CARD, 'String.IsEmpty(%s)' % WIN('AB.Line')) +
            p.label(look.TX, 89, room, 48, '$INFO[%s]' % WIN('AB.Line'), 'p_foot', p.GREY, 'left', '<scroll>true</scroll>') + '</control>')
    return rows + posters + card


def join(p, body):
    """portrait.video_nav's finished page (Windows builds its own from the same one, so nothing of this is in it) with the two views; its own list and grid step aside inside an outside add-on, and its small title stays over the posters there."""
    away = '![%s]' % OUT
    generic = '<visible>!Container.IsUpdating + !Container.Content(seasons) + !Container.Content(episodes) + !Container.Content(movies) + !Container.Content(tvshows)'
    if body.count(generic) != 2:
        raise ValueError('the generic list and its title were not found')
    first, second, third = body.split(generic)
    body = first + generic + ' + ' + away + second + '<visible>[%s] | [%s]' % (generic[len('<visible>'):], IN_POSTERS) + third
    grid = '<visible>%s</visible>' % p.GRID
    if body.count(grid) != 2:
        raise ValueError('the poster grid and its title were not found')
    body = body.replace(grid, '<visible>[%s] + %s</visible>' % (p.GRID, away))
    mark = '<control type="panel" id="53">'
    return body.replace(mark, views(p) + mark, 1).replace('<views>50,51,52,53</views>', '<views>50,51,52,53,%d,%d</views>' % (ROWS, POSTERS), 1)
