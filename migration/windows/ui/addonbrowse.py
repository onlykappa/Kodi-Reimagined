"""Windows-only: inside an outside (third-party) video add-on (board 40 Design/Boards/v1.2/addon-windows-01-browsing-mockups.html, approved by the owner 2026-12-23).
Adds one group and five views to the finished 1080i/MyVideoNav.xml; the board's frame is 960 px, so its CSS x 2.

Which folders: OUT, i.e. Container.PluginName is set and is not one of addon_browse.OWN (every add-on the app ships). Seasons and episodes keep the approved show page (SHOW_PAGE).
Library, favourites, files, Live and our own add-ons never meet OUT, so their controls, views and focus are what they were.

Views (Kodi picks the first one of type "list" that is visible for a folder nobody changed, and remembers a changed one per folder by itself):
  54 cards       the add-on's front page                     default there
  55 posters     films and shows                             default there
  57 list        every other folder                          default there
  56 tiles, 58 posters for a folder that does not say it holds films    only when chosen in View and sort
Front page or not: the address is plugin://<id>/ (FRONT); addon_browse.py sets AB.Root for folders whose own address also ends in "/".

View and sort is a panel in the same window (property AB.Panel). Views go through Container.SetViewMode. Sorting is Kodi's own two controls of a media window: 3 opens Kodi's list
of the sort methods this add-on allows, 4 turns the order round. Kodi enables them only when the folder can be sorted; the page shows them only then.

An empty folder: Kodi always puts its ".." row there and gives it the focus, and opening it goes back. That row is drawn as the board's Go back button.
Loading: Kodi's own busy box (the white circle, untouched) lies over the page; after 0.4 s the page under it shows only the heading and "Loading...".
"""
from pathlib import Path
import importlib.util
import math
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for _path in (shared_files.LIB, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import portrait as p
import addonparts as ap
import capsule
import grid

_spec = importlib.util.spec_from_file_location('windows_addon_browse', str(HERE.parent / 'service.kodi.windows.bootstrap/addon_browse.py'))
_watcher = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_watcher)
OWN = _watcher.OWN

PAGE, INCLUDE = 'MyVideoNav.xml', 'Includes_WindowsAddonBrowse.xml'
MARK = 'windows-addon-browse'
W, H = 1920, 1080
CARDS, POSTERS, TILES, LIST, POSTERS2 = _watcher.CARDS, 55, 56, _watcher.LIST, 58
VIEWS = (CARDS, POSTERS, LIST, TILES, POSTERS2)            # Kodi's order for the default: cards, posters, list
BACK_F, SORT_F, BACK, SORT = 9601, 9602, 9603, 9604        # the front page's two buttons, the other pages' two
SCRIM, ROW_VIEW, ROW_TILES, ROW_LIST, HOLD, CLOSE = 9610, 9611, 9612, 9613, 9615, 9619
SORT_BY, SORT_ORDER = 3, 4                                 # Kodi's own ids in a media window (CONTROL_BTNSORTBY, CONTROL_BTNSORTASC)
BAR = lambda view: 9600 + view                             # each view's scroll bar
BLUE, DARK, BUTTON, NOTE, FAINT = 'FF0A84FF', 'FF1C1C1E', 'FF2C2C2E', 'FF8E8E93', 'FF48484A'
RING = 6                                                   # box-shadow 0 0 0 3px

WIN = lambda key: 'Window(videos).Property(%s)' % key
PATH = 'Container.FolderPath'
OUT = '!String.IsEmpty(Container.PluginName) + ![%s]' % ' | '.join('String.IsEqual(Container.PluginName,%s)' % name for name in OWN)
SHOW_PAGE = '[Container.Content(seasons) | Container.Content(episodes)]'
MINE = OUT + ' + !' + SHOW_PAGE
FILMS = '[Container.Content(movies) | Container.Content(tvshows) | Container.Content(sets)]'
DEEPER = '[!String.IsEmpty(%s) + String.StartsWith(%s,%s) + !String.IsEqual(%s,%s) + !String.Contains(%s,?)]' % (WIN('AB.Root'), PATH, WIN('AB.Root'), PATH, WIN('AB.Root'), PATH)
FRONT = '!%s + [[String.EndsWith(%s,/) + !String.Contains(%s,?)] | String.EndsWith(%s,/?content_type=video)] + !%s' % (FILMS, PATH, PATH, PATH, DEEPER)
NONE = 'Integer.IsEqual(Container.NumItems,0)'
IS_BUSY = 'Window.IsVisible(busydialog)'
# Kodi's plain busy circle, and only that: DialogBusy.xml's own condition for it.
BUSY = (IS_BUSY + ' + String.IsEmpty(Window(home).Property(IOSOpen.Title)) + String.IsEmpty(Window(home).Property(KodiIOS.SheetHolds)) + '
        '[String.IsEmpty(Window(home).Property(KodiIOS.WatchHold)) | String.IsEmpty(Window(home).Property(KodiIOS.BusyHold))]')
SEEN = lambda ident: 'Control.IsVisible(%d)' % ident
FOCUS = lambda ident: 'Control.HasFocus(%d)' % ident
FRONT_LOOK = '%s + !%s' % (SEEN(CARDS), NONE)
OTHER_LOOK = '![%s]' % FRONT_LOOK
PANEL = '!String.IsEmpty(%s)' % WIN('AB.Panel')
FACTS = 'String.IsEqual(%s,Container.PluginName)' % WIN('AB.Id')
ADDON = '$INFO[System.AddonTitle(Container.PluginName)]'
PARENT = 'String.IsEqual(ListItem.Label,..)'
NAME, GLYPH = '$VAR[Windows_AB_Name]', '$VAR[Windows_AB_Icon]'
V = lambda condition: '<visible>%s</visible>' % condition if condition else ''
WAIT = 400                                                 # a folder that answers sooner changes nothing on screen: no flicker
HIDE_BUSY = '<animation effect="fade" start="100" end="0" delay="%d" time="150" reversible="false" condition="%s">Conditional</animation>' % (WAIT, BUSY)
SHOW_LATE = '<animation effect="fade" start="0" end="100" delay="%d" time="150" reversible="false">Visible</animation>'
FONT = ('wd_ab_name', 'Inter-Bold.ttf', '80')              # the add-on's name on its front page: 40 px

# --- pictures -------------------------------------------------------------------------------------------------------------------------------------------------


def _arc(cx, cy, rx, ry, start=0, end=360, steps=24):
    turn = lambda i: math.radians(start + (end - start) * i / float(steps))
    return [(cx + rx * math.cos(turn(i)), cy + ry * math.sin(turn(i))) for i in range(steps + 1)]


def _box(x, y, w, h, r=2):
    out = []
    for cx, cy, a in ((x + w - r, y + r, 270), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        out += _arc(cx, cy, r, r, a, a + 90, 5)
    return out + out[:1]


# The board's line icons (its svg paths in a 24 px box, stroke 1.6), and the few more that a menu word can ask for, drawn the same way.
ICONS = {
    'films': [_box(3, 5, 18, 14), [(7, 5), (7, 19)], [(17, 5), (17, 19)], [(3, 9), (7, 9)], [(3, 15), (7, 15)], [(17, 9), (21, 9)], [(17, 15), (21, 15)]],
    'series': [_box(3, 7, 18, 12), [(8, 3), (12, 7), (16, 3)]],
    'anime': [[(12, 3), (14.2, 9.8), (21, 12), (14.2, 14.2), (12, 21), (9.8, 14.2), (3, 12), (9.8, 9.8), (12, 3)]],
    'sports': [_arc(12, 12, 9, 9, steps=36), _arc(12, 12, 3, 9), [(3, 12), (21, 12)]],
    'search': [_arc(11, 11, 7, 7), [(16.5, 16.5), (21, 21)]],
    'mylist': [[(6, 4), (18, 4), (18, 21), (12, 17), (6, 21), (6, 4)]],
    'recent': [_arc(12, 12, 9, 9, steps=36), [(12, 7), (12, 12), (15.5, 14)]],
    'settings': [[(4, 7), (13, 7)], [(19, 7), (20, 7)], [(4, 17), (5, 17)], [(11, 17), (20, 17)], _arc(16, 7, 2.6, 2.6), _arc(8, 17, 2.6, 2.6)],
    'folder': [[(3, 7), (3, 18), (4, 19), (20, 19), (21, 18), (21, 8.5), (20, 7.5), (12, 7.5), (10, 5), (4, 5), (3, 6), (3, 7)]],
    'play': [[(7, 4.5), (19, 12), (7, 19.5), (7, 4.5)]],
    'live': [_arc(12, 12, 1.6, 1.6, steps=12), _arc(12, 12, 5, 5, -50, 50, 10), _arc(12, 12, 5, 5, 130, 230, 10), _arc(12, 12, 9, 9, -50, 50, 14), _arc(12, 12, 9, 9, 130, 230, 14)],
    'music': [[(9, 17), (9, 5), (19, 3), (19, 15)], _arc(6.6, 17, 2.4, 2.4, steps=16), _arc(16.6, 15, 2.4, 2.4, steps=16)],
    'next': [[(5, 12), (19, 12)], [(13, 6), (19, 12), (13, 18)]],
    'back': [[(19, 12), (5, 12)], [(11, 6), (5, 12), (11, 18)]],
}


def line_icon(paths, size=96, stroke=1.6):
    scale, half = size / 24.0, stroke * size / 48.0
    alpha = [0.0] * (size * size)
    for path in paths:
        for (ax, ay), (bx, by) in zip(path, path[1:]):
            ax, ay, bx, by = ax * scale, ay * scale, bx * scale, by * scale
            dx, dy = bx - ax, by - ay
            length = dx * dx + dy * dy or 1.0
            for y in range(max(int(min(ay, by) - half - 1), 0), min(int(max(ay, by) + half + 2), size)):
                for x in range(max(int(min(ax, bx) - half - 1), 0), min(int(max(ax, bx) + half + 2), size)):
                    t = min(max(((x + .5 - ax) * dx + (y + .5 - ay) * dy) / length, 0), 1)
                    cover = half + .5 - math.hypot(x + .5 - ax - t * dx, y + .5 - ay - t * dy)
                    if cover > alpha[y * size + x]:
                        alpha[y * size + x] = min(cover, 1.0)
    return p._draw_png(size, size, lambda x, y: (255, 255, 255, int(255 * alpha[y * size + x])))       # not p.png: its cache knows a picture by a few sampled points


def fade():
    """The board's .fade over the background art: to black from a quarter down to 82 %, and dark at the left (#000c) to clear at 60 %."""
    w, h = 96, 54

    def pixel(x, y):
        down = min(max(((y + .5) / h - .25) / .57, 0), 1)
        left = .8 * min(max(1 - (x + .5) / w / .6, 0), 1)
        return 255, 255, 255, int(round(255 * (1 - (1 - down) * (1 - left))))
    return p._draw_png(w, h, pixel)


CW, CH, CR = 418, 152, 36                                  # a front page card: .mi (four in 872 px, 12 apart; 76 tall, corner 18)
PW, PH, PR = 269, 352, 28                                  # a poster: .po (six in 888 px, 16 apart; 176 tall, corner 14)
TW, TH = 420, 236                                          # a tile: four across, 16:9
SHAPES = {'ab_card': (80, 80, CR), 'ab_poster': (PW, PH, PR), 'ab_tile': (TW, TH, PR), 'ab_row': (72, 72, 32), 'ab_logo': (128, 128, 32), 'ab_mini': (64, 64, 18),
          'ab_panel': (112, 112, 52), 'ab_op': (64, 64, 28)}
RINGS = {'ab_card_ring': CR, 'ab_poster_ring': PR, 'ab_row_ring': 32, 'ab_op_ring': 28}
TEXTURES = {name + '.png': (lambda s=shape: p.rounded(*s)) for name, shape in SHAPES.items()}
TEXTURES.update({name + '.png': (lambda r=radius: p.outline(2 * r + 28, 2 * r + 28, r + RING, RING)) for name, radius in RINGS.items()})
TEXTURES.update({'ab_card_line.png': lambda: p.outline(80, 80, CR, 2), 'ab_fade.png': fade})
TEXTURES.update({'ab_i_%s.png' % name: (lambda q=paths: line_icon(q)) for name, paths in ICONS.items()})
TEXTURES['ab_i_tick.png'] = lambda: line_icon([[(5, 12.5), (10, 18), (19, 6)]], 80, 2.6)

# --- words --------------------------------------------------------------------------------------------------------------------------------------------------

NEXT_PAGE = ('next page', 'more...')
TOOL_WORDS = (('search', ('search',)), ('settings', ('setting', 'tools', 'options', 'preference', 'configur')),
              ('recent', ('recent', 'history', 'watched', 'continue', 'resume', 'in progress')), ('mylist', ('my list', 'watchlist', 'watch list', 'favourite', 'favorite', 'bookmark')))
KIND_WORDS = (('anime', ('anime', 'cartoon')), ('sports', ('sport', 'football', 'soccer', 'basketball', 'hockey')), ('live', ('live', 'channel', 'iptv', 'radio')),
              ('music', ('music', 'concert')), ('series', ('series', 'show', 'season', 'episode', 'television', 'tv')), ('films', ('film', 'movie', 'cinema')))

# The small grey line of a tile or a row: the year and the length, whichever the add-on gives; nothing when it gives neither.
_YEAR, _LENGTH = '!String.IsEmpty(ListItem.Year)', '!String.IsEmpty(ListItem.Duration(mins)) + !String.IsEqual(ListItem.Duration(mins),0)'
DETAILS = (('%s + %s' % (_YEAR, _LENGTH), '$INFO[ListItem.Year]  ·  $INFO[ListItem.Duration(mins)] min'), (_YEAR, '$INFO[ListItem.Year]'), (_LENGTH, '$INFO[ListItem.Duration(mins)] min'))

# TMDb's facts for a row (addon_meta.py): the row finds its place by its own label and year.
SLOTS = 40


def from_tmdb(letter):
    return ''.join('<value condition="String.IsEqual(ListItem.Label,%s) + String.IsEqual(ListItem.Year,%s) + !String.IsEmpty(%s)">$INFO[%s]</value>'
                   % (WIN('AB.N%d' % n), WIN('AB.L%d' % n), WIN('AB.%s%d' % (letter, n)), WIN('AB.%s%d' % (letter, n))) for n in range(SLOTS))


def variables():
    picture = lambda name: '%sab_i_%s.png' % (p.MEDIA, name)
    value = lambda condition, text: '<value condition="%s">%s</value>' % (condition, text)
    has = lambda words: ' | '.join('String.Contains(ListItem.Label,%s)' % word for word in words)
    art = lambda *names: ''.join(value('!String.IsEmpty(ListItem.Art(%s))' % a, '$INFO[ListItem.Art(%s)]' % a) for a in names)
    # A title that plays is a play sign whatever words are in its name; everything else goes by the words, else a folder.
    icon = (value(PARENT, picture('back')) + value(has(NEXT_PAGE), picture('next')) + value('String.IsEqual(ListItem.Property(IsPlayable),true)', picture('play')) +
            ''.join(value(has(words), picture(name)) for name, words in TOOL_WORDS + KIND_WORDS) + '<value>%s</value>' % picture('folder'))
    page_art = (value('!String.IsEmpty(Container.Art(fanart))', '$INFO[Container.Art(fanart)]') +
                value('!String.IsEmpty(Container.Property(fanart_image))', '$INFO[Container.Property(fanart_image)]') + value(FACTS, '$INFO[%s]' % WIN('AB.Fanart')))
    var = lambda name, values: '<variable name="Windows_AB_%s">%s</variable>' % (name, values)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<includes>%s</includes>\n' % (
        var('Facts', ''.join(value('![%s] + %s' % (PARENT, when), words) for when, words in DETAILS)) + var('Icon', icon) + var('Name', value(PARENT, 'Back') + '<value>$INFO[ListItem.Label]</value>') + var('Poster', art('poster', 'tvshow.poster', 'thumb')) +
        var('Thumb', art('thumb', 'landscape', 'fanart', 'poster')) + var('Art', page_art) + var('Tmdb', from_tmdb('P')) + var('TmdbWide', from_tmdb('F')) +
        var('Year', value('!String.IsEmpty(ListItem.Year)', '$INFO[ListItem.Year]') + from_tmdb('Y'))))


HAS_ART = lambda *names: '[%s]' % ' | '.join('!String.IsEmpty(ListItem.Art(%s))' % a for a in names)
HAS_POSTER, HAS_THUMB = HAS_ART('poster', 'tvshow.poster', 'thumb'), HAS_ART('thumb', 'landscape', 'fanart', 'poster')

# --- parts --------------------------------------------------------------------------------------------------------------------------------------------------


def span(inner, visible='', extra=''):
    """A group as large as its parent, on any screen shape."""
    return '<control type="group"><left>0</left><top>0</top><width>%d</width><bottom>0</bottom>%s%s%s</control>' % (W, V(visible), extra, inner)


def foot(inner, bottom=0, height=H):
    """A frame pinned to the bottom of the screen: on 16:10 and 3:2 it moves down with it."""
    return '<control type="group"><left>0</left><bottom>%d</bottom><width>%d</width><height>%d</height>%s</control>' % (bottom, W, height, inner)


def full(control, bottom=0):
    """The control's height given as the distance to the screen's bottom."""
    return control.replace('<height>%d</height>' % H, '<bottom>%d</bottom>' % bottom, 1)


def text(x, y, w, h, words, font, colour, align='left', focused=False, middle=True):
    """Text in a row or card: whole words over several lines; on the focused row a text that is still longer moves, so all of it can be read."""
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>%s</align><aligny>%s</aligny>'
            '<label>%s</label><autoscroll%s</autoscroll></control>'
            % (x, y, w, h, font, colour, align, 'center' if middle else 'top', words, ' delay="1500" time="1200" repeat="3000">true' if focused else '>false'))


def still(x, y, w, h, words, font, colour, align='left', visible=''):
    return p.label(x, y, w, h, words, font, colour, align, '<scroll>false</scroll>' + V(visible))


def moving(x, y, w, h, words, font, colour, visible=''):
    """One line that slides when it is longer than its place (never "...")."""
    return p.label(x, y, w, h, words, font, colour, 'left', '<scroll>true</scroll>' + V(visible))


def button(ident, x, y, w, h, clicks, moves, visible='', back=''):
    """A press area; what it looks like is drawn beside it. clicks: (condition or '', action). moves: (direction, condition or '', target)."""
    when = lambda c: ' condition="%s"' % c if c else ''
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s%s%s%s</control>'
            % (ident, x, y, w, h, ''.join('<onclick%s>%s</onclick>' % (when(c), a) for c, a in clicks), ''.join('<%s%s>%s</%s>' % (d, when(c), t, d) for d, c, t in moves),
               back, V(visible)))


def down_to_view():
    """From the top buttons to whichever view Kodi is showing."""
    return [('ondown', SEEN(v), v) for v in (CARDS, POSTERS, TILES, POSTERS2)] + [('ondown', '', LIST)]


SORT_W, SORT_H = 268, 72
SORT_X = W - 60 - SORT_W


def sort_button(ident, back_id, fill, y, visible):
    x, w, h = SORT_X, SORT_W, SORT_H
    return (capsule.pill(x - RING, y - RING, w + 2 * RING, h + 2 * RING, BLUE, V(FOCUS(ident))) + capsule.pill(x, y, w, h, fill) +
            still(x, y, w, h, 'View and sort', 'wd_s_label', p.WHITE, 'center') +
            button(ident, x, y, w, h, [('', 'SetProperty(AB.Panel,1,videos)'), ('', 'SetFocus(%d)' % ROW_VIEW)],
                   [('onleft', '', back_id), ('onup', '', ident), ('onright', '', ident)] + down_to_view(), visible))


def go_back(x, y, lit):
    """The board's Go back button in the middle of the page: 200 x 72 at (x, y); `lit` is the condition of its blue ring."""
    return ((capsule.pill(x - RING, y - RING, 200 + 2 * RING, 72 + 2 * RING, BLUE, V(lit)) if lit else '') + capsule.pill(x, y, 200, 72, BUTTON) +
            still(x, y, 200, 72, 'Go back', 'wd_s_label', p.WHITE, 'center'))


def view(ident, kind, view_type, name, x, y, w, item, visible, up, height=None):
    """One of Kodi's own views. In an empty folder its only row is ".." and it is drawn as the Go back button in the middle of the page."""
    drop = 508 - y                                         # the button's top at 520: .mid top 170 + 90
    iw, ih, plain, lit = item
    layout = lambda tag, lw, lh, condition, inner: '<%s width="%d" height="%d" condition="%s">%s</%s>' % (tag, lw, lh, condition, inner, tag)
    layouts = (layout('itemlayout', w, 96, NONE, go_back(W // 2 - x - 100, 12, '')) + layout('itemlayout', iw, ih, '!' + NONE, plain) +
               layout('focusedlayout', w, 96, NONE, go_back(W // 2 - x - 100, 12, FOCUS(ident))) + layout('focusedlayout', iw, ih, '!' + NONE, lit))
    return ('<control type="%s" id="%d"><left>%d</left><top>%d</top><width>%d</width>%s<orientation>vertical</orientation><viewtype label="%s">%s</viewtype>'
            '<pagecontrol>%d</pagecontrol><scrolltime tween="cubic" easing="out">250</scrolltime><preloaditems>1</preloaditems><onup condition="%s">%d</onup><onup>%d</onup>%s'
            '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>%s</control>'
            % (kind, ident, x, y, w, '<height>%d</height>' % height if height else '<bottom>0</bottom>', name, view_type, BAR(ident), NONE, SORT, up, V(visible), drop, NONE, layouts))


def bar(ident, y, size):
    """The board's .sb: 5 px wide, 22 from the right edge. The mouse can drag it; it shows only when there is more than a screenful."""
    tex = lambda tag, colour: '<%s colordiffuse="%s">%swhite.png</%s>' % (tag, colour, p.MEDIA, tag)
    return ('<control type="scrollbar" id="%d"><left>1866</left><top>%d</top><width>10</width>%s%s%s%s<textureslidernib /><textureslidernibfocus />'
            '<orientation>vertical</orientation><showonepage>false</showonepage>%s</control>'
            % (BAR(ident), y, size, tex('texturesliderbackground', BUTTON), tex('texturesliderbar', NOTE), tex('texturesliderbarfocus', NOTE), V('%s + !%s' % (SEEN(ident), NONE))))


# --- the views ----------------------------------------------------------------------------------------------------------------------------------------------


def card(focused):
    x, y, here = 16, 12, FOCUS(CARDS)                      # room round it for the ring and the 1.04 zoom

    def draw(fill, ink, glyph, extra=''):
        return (p.surface(x, y, CW, CH, 'ab_card.png', fill, CR) + extra + p.image(x + 36, y + (CH - 48) // 2, 48, 48, GLYPH, glyph) +
                text(x + 112, y + 8, CW - 132, CH - 16, NAME, 'wd_v12_row', ink, focused=focused))
    plain = draw(DARK, p.WHITE, 'FFA1A1A6', p.surface(x, y, CW, CH, 'ab_card_line.png', '12FFFFFF', CR))
    if not focused:
        return plain
    ring = p.surface(x - RING, y - RING, CW + 2 * RING, CH + 2 * RING, 'ab_card_ring.png', BLUE, CR + RING)
    zoom = '<animation effect="zoom" start="100" end="104" center="auto" time="140" condition="%s">Conditional</animation>' % here
    box = '<control type="group"><left>0</left><top>0</top><width>%d</width><height>%d</height>%s%s</control>'
    size = (CW + 2 * x, CH + 2 * y)
    return box % (size + (zoom, box % (size + (V('!' + here), plain)) + box % (size + (V(here), ring + draw(p.WHITE, 'FF000000', 'FF000000')))))


def _badges(w, h):
    """The ticks, counts and progress every poster in the app has (portrait.poster_badges), at the desktop's 3/4 size."""
    node = ET.fromstring('<control>%s</control>' % p.poster_badges(int(round(w / grid.SCALE)), int(round(h / grid.SCALE))))
    grid.scaled(node)
    for font in node.iter('font'):
        font.text = 'wd_caption'
    return ('<control type="group"><left>8</left><top>8</top><width>%d</width><height>%d</height>%s</control>'
            % (w, h, ''.join(ET.tostring(child, encoding='unicode') for child in node)))


def poster(ident, focused):
    x = y = 8
    ring = p.surface(x - RING, y - RING, PW + 2 * RING, PH + 2 * RING, 'ab_poster_ring.png', BLUE, PR + RING, V(FOCUS(ident))) if focused else ''
    mask = p.MEDIA + 'ab_poster.png'
    # No picture: only the symbol, the name is under it. No square, also not while one loads (Sir, 2026-12-23).
    no_art = p.image(x + (PW - 80) // 2, y + (PH - 80) // 2, 80, 80, GLYPH, 'FFA1A1A6', V('!' + HAS_POSTER))
    # Name and year in one box: a long name takes the year's line too.
    words = text(x, y + PH + 10, PW, 66, NAME + '[CR][COLOR %s]$VAR[Windows_AB_Year][/COLOR]' % NOTE, 'wd_body', p.WHITE, 'center', focused, False)
    return (ring + no_art +
            p.image(x, y, PW, PH, '$VAR[Windows_AB_Poster]', p.WHITE, V(HAS_POSTER), '>scale', mask, background=True) +
            p.image(x, y, PW, PH, '$VAR[Windows_AB_Tmdb]', p.WHITE, V('!' + HAS_ART('poster', 'tvshow.poster')), '>scale', mask, background=True) + _badges(PW, PH) + words)


def tile(focused):
    x = y = 8
    ring = p.surface(x - RING, y - RING, TW + 2 * RING, TH + 2 * RING, 'ab_poster_ring.png', BLUE, PR + RING, V(FOCUS(TILES))) if focused else ''
    mask = p.MEDIA + 'ab_tile.png'
    return (ring + p.image(x + (TW - 80) // 2, y + (TH - 80) // 2, 80, 80, GLYPH, 'FFA1A1A6', V('!' + HAS_THUMB)) +
            p.image(x, y, TW, TH, '$VAR[Windows_AB_Thumb]', p.WHITE, V(HAS_THUMB), '>scale', mask, background=True) +
            p.image(x, y, TW, TH, '$VAR[Windows_AB_TmdbWide]', p.WHITE, V('!' + HAS_THUMB), '>scale', mask, background=True) + _badges(TW, TH) +
            text(x, y + TH + 10, TW, 66, NAME + '[CR][COLOR %s]$VAR[Windows_AB_Facts][/COLOR]' % NOTE, 'wd_body', p.WHITE, 'center', focused, False))


ROW_W, ROW_H, ROW_PITCH = 1776, 96, 112                    # .list .row: 48 tall, 8 apart, corner 16


def row(focused):
    x = y = 8
    ring = p.surface(x - RING, y - RING, ROW_W + 2 * RING, ROW_H + 2 * RING, 'ab_row_ring.png', BLUE, 32 + RING, V(FOCUS(LIST))) if focused else ''
    second = 'String.IsEmpty(ListItem.Label2) + String.IsEmpty(ListItem.Year) + String.IsEmpty(ListItem.Duration(mins))'
    name = lambda w, when: (moving if focused else still)(x + 128, y, w, ROW_H, NAME, 'wd_v12_row', p.WHITE, visible=when)
    return (ring + p.surface(x, y, ROW_W, ROW_H, 'ab_row.png', DARK, 32) + p.surface(x + 36, y + 16, 64, 64, 'ab_mini.png', 'FF0A3A70', 18) +
            p.image(x + 50, y + 30, 36, 36, GLYPH, 'FF64B5FF') + name(ROW_W - 200, second) + name(ROW_W - 620, '![%s]' % second) +
            still(x + ROW_W - 476, y, 400, ROW_H, '$INFO[ListItem.Label2]', 'wd_v12_tip', NOTE, 'right') +
            still(x + ROW_W - 476, y, 400, ROW_H, '$VAR[Windows_AB_Facts]', 'wd_v12_tip', NOTE, 'right', visible='String.IsEmpty(ListItem.Label2)') +
            still(x + ROW_W - 66, y, 30, ROW_H, '[B]\u203a[/B]', 'wd_heading', FAINT, 'right'))


def views():
    top, tall = 176, '<bottom>48</bottom>'                 # .wall and .list top 92, less the room for the ring
    posters = lambda i: (PW + 32, 448, poster(i, False), poster(i, True))      # 448: two whole rows on a 1080 screen
    # Two rows of cards end 32 px above the screen's foot (.menu bottom 32).
    front = foot(view(CARDS, 'panel', 'list', 'Cards', 72, 676, 4 * (CW + 24) + 8, (CW + 24, CH + 24, card(False), card(True)), '%s + %s' % (MINE, FRONT), BACK_F, 352) +
                 bar(CARDS, 688, '<height>328</height>'))
    return (front + view(POSTERS, 'panel', 'list', 'Posters', 52, top, 6 * (PW + 32) + 8, posters(POSTERS), '%s + %s' % (MINE, FILMS), BACK) + bar(POSTERS, 184, tall) +
            view(LIST, 'list', 'list', 'List', 52, top, ROW_W + 16, (ROW_W + 16, ROW_PITCH, row(False), row(True)), MINE, BACK) + bar(LIST, 184, tall) +
            view(TILES, 'panel', 'icon', 'Tiles', 52, top, 4 * (TW + 32) + 8, (TW + 32, 340, tile(False), tile(True)), MINE, BACK) + bar(TILES, 184, tall) +
            view(POSTERS2, 'panel', 'bigicon', 'Posters', 52, top, 6 * (PW + 32) + 8, posters(POSTERS2), '%s + !%s' % (MINE, FILMS), BACK) + bar(POSTERS2, 184, tall))


# --- the page around them -----------------------------------------------------------------------------------------------------------------------------------

HEAD = 'wd_v12_head'
CHEVRON = '[B]\u2039[/B]'


def black():
    return full(p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG))


def title(words, y=40):
    return moving(111, y, SORT_X - 151, 78, words, HEAD, p.WHITE)


def front():
    """Screen 1: the add-on's art, logo, name and summary over its cards."""
    art = full(p.image(0, 0, W, H, '$VAR[Windows_AB_Art]', p.WHITE, '', '>scale', background=True)) + full(p.image(0, 0, W, H, p.MEDIA + 'ab_fade.png', p.BG))
    back = (capsule.pill(54, 42, 92, 92, BLUE, V(FOCUS(BACK_F))) + capsule.pill(60, 48, 80, 80, 'E61C1C1E') + still(60, 44, 80, 80, CHEVRON, HEAD, p.WHITE, 'center') +
            button(BACK_F, 60, 48, 80, 80, [('', 'Back')], [('onright', '', SORT_F), ('onup', '', BACK_F), ('onleft', '', BACK_F)] + down_to_view(), FRONT_LOOK))
    logo = 'System.AddonIcon(Container.PluginName)'
    who = (ap.puzzle(88, 300, 128, logo) +
           p.image(88, 300, 128, 128, '$INFO[%s]' % logo, p.WHITE, V(ap.has_art(logo)), '>keep', p.MEDIA + 'ab_logo.png', background=True) +
           moving(86, 456, 1746, 116, ADDON, FONT[0], p.WHITE) +
           moving(88, 576, 1744, 42, '$INFO[%s]' % WIN('AB.Line'), 'wd_v12_text', 'FFA1A1A6', FACTS))
    return span(art + foot(who) + back + sort_button(SORT_F, BACK_F, 'E61C1C1E', 48, FRONT_LOOK), FRONT_LOOK)


def heading():
    """Screens 2 to 5: Back, the folder's name, the add-on's name and the count."""
    one = 'Integer.IsEqual(Container.NumItems,1)'
    line = lambda tail, when: still(112, 114, 1410, 42, ADDON + tail, 'wd_body', NOTE, visible=when)
    words = span(title('$VAR[Portrait_Page_Title]') + line('', NONE) + line('  \u00b7  1 item', one) + line('  \u00b7  $INFO[Container.NumItems] items', '!%s + !%s' % (NONE, one)),
                 extra=HIDE_BUSY)
    # While a folder loads Kodi still holds the old folder and says nothing about the new one, so the heading is the add-on's name.
    loading = span(title(ADDON, 58), BUSY, SHOW_LATE % WAIT)
    here = FOCUS(BACK)
    back = (capsule.pill(34, 60, 78, 78, BLUE, V(here)) + capsule.pill(34 + RING, 60 + RING, 78 - 2 * RING, 78 - 2 * RING, BUTTON, V(here)) +
            still(34, 57, 78, 78, CHEVRON, HEAD, BLUE, 'center') +
            button(BACK, 34, 60, 78, 78, [('', 'Back')], [('onright', '', SORT), ('onup', '', BACK), ('onleft', '', BACK)] + down_to_view(), OTHER_LOOK))
    return span(words + loading + back + span(sort_button(SORT, BACK, BUTTON, 62, OTHER_LOOK), extra=HIDE_BUSY), OTHER_LOOK)


def nothing():
    return still(0, 368, W, 64, 'Nothing here yet', 'wd_v12_title', p.WHITE, 'center') + still(0, 436, W, 48, 'This folder is empty.', 'wd_v12_tip', NOTE, 'center')


def middle():
    """Screen 4's words (its button is the view's own row) and screen 5's, under the busy circle (96 wide in the middle of the screen, DialogBusy.xml)."""
    wait = ('<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control>'
            % (W, H, still(0, 618, W, 48, 'Loading...', 'wd_v12_tip', NOTE, 'center')))
    return span(nothing(), '%s + !%s' % (NONE, IS_BUSY), SHOW_LATE % 250) + span(wait, BUSY, SHOW_LATE % WAIT)


PX, PY, PANEL_W, PAD = 1148, 32, 740, 40                   # .panel: 330 wide plus padding 20 each side, 16 from the edges
OX, OW, OH = PX + PAD, PANEL_W - 2 * PAD, 84               # .op
HAS_SORT, HAS_ORDER = 'Control.IsEnabled(%d)' % SORT_BY, 'Control.IsEnabled(%d)' % SORT_ORDER
CLOSE_PANEL = [('', 'ClearProperty(AB.Panel,videos)')] + [(SEEN(v), 'SetFocus(%d)' % v) for v in VIEWS]


def panel():
    """Screen 3. Back or Left on any row closes it, and so does a click beside it."""
    when = lambda c: ' condition="%s"' % c if c else ''
    leave = ''.join('<%s%s>%s</%s>' % (tag, when(c), action, tag) for tag in ('onback', 'onleft') for c, action in CLOSE_PANEL)

    def option(ident, y, words, clicks, up, down, on='', extra=''):
        nav = [('onup', c, t) for c, t in up] + [('ondown', c, t) for c, t in down] + [('onright', '', ident)]
        press = button(ident, OX, y, OW, OH, clicks, nav, back=leave)
        if ident in (SORT_BY, SORT_ORDER):                 # Kodi writes its own words on these two ("Sort by: Name"); the page draws them, so the button's are clear
            press = press.replace('<label></label>', '<label></label><textcolor>00000000</textcolor><focusedcolor>00000000</focusedcolor><disabledcolor>00000000</disabledcolor>')
        return span(p.surface(OX - RING, y - RING, OW + 2 * RING, OH + 2 * RING, 'ab_op_ring.png', BLUE, 28 + RING, V(FOCUS(ident))) + p.surface(OX, y, OW, OH, 'ab_op.png', BUTTON, 28) +
                    words + (p.image(OX + OW - 72, y + 22, 40, 40, p.MEDIA + 'ab_i_tick.png', BLUE, V(on)) if on else '') + press, extra=extra)
    name = lambda y, words, only='': still(OX + 32, y, OW - 116, OH, words, 'wd_v12_row', p.WHITE, visible=only)
    small = lambda y, words: still(OX, y, OW, 36, words, 'wd_button', NOTE)
    view_mode = lambda v: 'Container.SetViewMode(%d)' % v
    a, b, c, by, order = 224, 324, 424, 591, 691
    rows = option(ROW_VIEW, a, name(a, 'Cards', FRONT) + name(a, 'Posters', '![%s]' % FRONT),
                  [(FRONT, view_mode(CARDS)), (FILMS, view_mode(POSTERS)), ('!%s + ![%s]' % (FILMS, FRONT), view_mode(POSTERS2))],
                  [('', CLOSE)], [('', ROW_TILES)], ' | '.join(SEEN(v) for v in (CARDS, POSTERS, POSTERS2)))
    rows += option(ROW_TILES, b, name(b, 'Tiles'), [('', view_mode(TILES))], [('', ROW_VIEW)], [('', ROW_LIST)], SEEN(TILES))
    rows += option(ROW_LIST, c, name(c, 'List'), [('', view_mode(LIST))], [('', ROW_TILES)], [(HAS_SORT, SORT_BY), (HAS_ORDER, SORT_ORDER), ('', CLOSE)], SEEN(LIST))
    # No onclick on these two: the window itself acts on their ids.
    rows += option(SORT_BY, by, name(by, '$INFO[Container.SortMethod]') + still(OX + OW - 72, by, 40, OH, '[B]\u203a[/B]', 'wd_heading', NOTE, 'right'), [],
                   [('', ROW_LIST)], [(HAS_ORDER, SORT_ORDER), ('', CLOSE)], extra=V(HAS_SORT))
    ascending = 'Container.SortDirection(ascending)'
    lift = '<animation effect="slide" start="0,0" end="0,-100" time="0" condition="!%s">Conditional</animation>' % HAS_SORT
    rows += option(SORT_ORDER, order, name(order, 'Order: A to Z, low to high', ascending) + name(order, 'Order: Z to A, high to low', '!' + ascending), [],
                   [(HAS_SORT, SORT_BY), ('', ROW_LIST)], [('', CLOSE)], extra=V(HAS_ORDER) + lift)
    head = (still(OX, 72, OW, 60, 'View and sort', 'wd_v12_title', p.WHITE) + small(172, 'VIEW') + small(540, 'SORT BY') +
            still(OX, by, OW, 48, 'The add-on sets the order here.', 'wd_body', NOTE, visible='!%s + !%s' % (HAS_SORT, HAS_ORDER)))
    ch = 88
    close = foot(capsule.pill(OX - RING, -RING, OW + 2 * RING, ch + 2 * RING, BLUE, V(FOCUS(CLOSE))) + capsule.pill(OX, 0, OW, ch, BUTTON) +
                 still(OX, 0, OW, ch, 'Close', 'wd_v12_row', p.WHITE, 'center') +
                 button(CLOSE, OX, 0, OW, ch, CLOSE_PANEL, [('onup', HAS_ORDER, SORT_ORDER), ('onup', HAS_SORT, SORT_BY), ('onup', '', ROW_LIST), ('ondown', '', ROW_VIEW), ('onright', '', CLOSE)],
                        back=leave), 72, ch)
    # Beside the panel a click closes it; between its rows a click does nothing. So the pointer always has something under it and the panel never loses the focus.
    into = [(d, '', ROW_VIEW) for d in ('onup', 'ondown', 'onright')]
    beside = full(p.image(0, 0, W, H, p.MEDIA + 'white.png', 'C7000000')) + full(button(SCRIM, 0, 0, W, H, CLOSE_PANEL, into, back=leave))
    sheet = full(p.surface(PX, PY, PANEL_W, H, 'ab_panel.png', DARK, 52), PY) + full(button(HOLD, PX, PY, PANEL_W, H, [('', 'SetFocus(%d)' % ROW_VIEW)], into, back=leave), PY)
    return span(beside + sheet + head + rows + close, extra='<visible allowhiddenfocus="true">%s</visible>' % PANEL)


def body():
    return span(black() + front() + heading() + span(views(), extra=HIDE_BUSY) + middle() + panel(), MINE)


def empty_show():
    """An outside add-on's seasons or episodes folder with nothing in it: the same words over the show page, inside its column (which starts at x 420), under its Back."""
    inner = (black() + moving(162, 30, 1600, 80, '$VAR[Portrait_Page_Title]', 'wd_page', p.WHITE) + nothing() + go_back(860, 520, FOCUS(52) + ' | ' + FOCUS(50)))
    return span(inner, '%s + %s + %s + !%s' % (OUT, SHOW_PAGE, NONE, IS_BUSY), SHOW_LATE % 250).replace('<left>0</left>', '<left>-420</left>', 1)


# --- into the finished page ----------------------------------------------------------------------------------------------------------------------------------


def _and(node, condition):
    """The control also needs `condition`; what it already asked stays as written."""
    seen = node.find('visible')
    if seen is None:
        ET.SubElement(node, 'visible').text = condition
    else:
        seen.text = '[%s] + %s' % (seen.text, condition)


def _first(node, tag, condition, target):
    """A direction that is asked before the ones already there."""
    edge = ET.Element(tag, {'condition': condition})
    edge.text = target
    node.insert(next((i for i, child in enumerate(list(node)) if child.tag == tag), len(node)), edge)


IDS = VIEWS + tuple(BAR(v) for v in VIEWS) + (BACK_F, SORT_F, BACK, SORT, SCRIM, ROW_VIEW, ROW_TILES, ROW_LIST, HOLD, CLOSE, SORT_BY, SORT_ORDER)


def place(page_xml):
    root = ET.fromstring(page_xml)
    controls, listed = root.find('controls'), root.find('views')
    if listed is None:
        raise ValueError('MyVideoNav.xml changed: it names no views')
    if str(CARDS) in listed.text.split(','):
        return page_xml                                    # already placed
    nodes = {}
    for node in root.iter('control'):
        nodes.setdefault(node.get('id'), node)
    taken, missing = [i for i in IDS if str(i) in nodes], [i for i in ('9001', '51', '52', '53') if i not in nodes]
    if taken or missing:
        raise ValueError('MyVideoNav.xml changed: ids already used %s, controls missing %s' % (taken, missing))
    parents = {child: parent for parent in root.iter() for child in parent}
    listed.text = listed.text.strip() + ',' + ','.join(str(v) for v in VIEWS)
    for ident in ('51', '53', '9001', '9991', '9992'):       # the plain list, the grid, their bars, and Back (its timed SetFocus calls then do nothing here)
        if ident in nodes:
            _and(nodes[ident], '![%s]' % MINE)
    no_play = '%s + !%s' % (OUT, SEEN(9002))                 # an outside show page may have no Play button: Up and Down pass it by
    _first(nodes['52'], 'onup', no_play, '9001')
    _first(nodes['9001'], 'ondown', no_play + ' + Container.Content(episodes)', '52')
    back_group = parents[nodes['9001']]
    column = parents[back_group]
    column.insert(list(column).index(back_group), ET.fromstring(empty_show()))
    controls.append(ET.Comment(MARK))
    controls.append(ET.fromstring(body()))
    controls.append(ET.fromstring(root_cover()))
    for tag in ('onload', 'onunload'):
        ET.SubElement(root, tag).text = 'ClearProperty(AB.Panel,videos)'
    return ET.tostring(root, encoding='unicode')


def root_cover():
    """Kodi's own root of the Videos window (Files, Playlists, Video add-ons) is never seen (Sir, 2026-12-24): black over it until back_guard has gone Home."""
    return ('<control type="image"><left>0</left><top>0</top><width>1920</width><height>1080</height><texture colordiffuse="FF000000">special://skin/extras/portrait/white.png</texture>'
            '<visible>Window.IsActive(videos) + [String.IsEmpty(Container.FolderPath) | String.IsEqual(Container.FolderPath,library://video/) | String.IsEqual(Container.FolderPath,library://video)]</visible></control>')


def _write(path, text):
    if path.is_file() and path.read_text(encoding='utf-8') == text:
        return False
    with open(str(path), 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)
    return True


def install(skin):
    folder, media = Path(skin) / '1080i', Path(skin) / 'extras' / 'portrait'
    done = []
    target = folder / PAGE
    if not target.is_file():
        raise FileNotFoundError(str(target))
    if _write(target, place(target.read_text(encoding='utf-8'))):
        done.append(PAGE)
    if _write(folder / INCLUDE, variables()):
        done.append(INCLUDE)
    includes = ET.parse(str(folder / 'Includes.xml'))
    if not any(n.tag == 'include' and n.get('file') == INCLUDE for n in includes.getroot()):
        includes.getroot().insert(0, ET.Element('include', {'file': INCLUDE}))
        includes.write(str(folder / 'Includes.xml'), encoding='utf-8', xml_declaration=True)
        done.append('Includes.xml')
    if FONT[0] not in (folder / 'Font.xml').read_text(encoding='utf-8'):
        import column
        column.add_fonts(folder / 'Font.xml', [FONT])
        done.append('Font.xml')
    media.mkdir(parents=True, exist_ok=True)
    for name, draw in TEXTURES.items():
        if not (media / name).is_file():
            (media / name).write_bytes(draw())
            done.append(name)
    return done
