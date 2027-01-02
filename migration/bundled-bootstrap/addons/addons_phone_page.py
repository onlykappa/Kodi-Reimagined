"""The Add-ons pages on a phone, iPhone and Android (boards v1.5/mobile-22 and mobile-23, approved by Sir): portrait/AddonBrowser.xml (the front page, My add-ons with its chips and
Kodi's other add-on lists), IOSPhoneZip.xml (Install from zip file and its cards), IOSPhoneKept.xml (Pre-integrated add-ons) and DialogAddonSettings.xml (an add-on's own settings).
files() gives them all; pages.files adds them last. One add-on is addon_info_page.py; pages inside an outside add-on are addon_folder_page.py."""
import base64

import addon_outdated
import phone_kept_addons
from addons_phone_icons import ICONS
from reimagined_words import t

BOOT = 'RunScript(service.kodi.ios.bootstrap,%s)'
HOME = '$INFO[Window(Home).Property(%s)]'
TOP = 200                       # where a page starts under its title
ROW, TILE, PAD, TX = 160, 94, 34, 158       # a row: 56 px high on the board, a 34 px tile
BLUE, GREEN, RED, ORANGE, INDIGO, GREY_TILE, ZIP = 'FF0A84FF', 'FF30D158', 'FFFF453A', 'FFFF9F0A', 'FF5E5CE6', 'FF636366', 'FFE08600'
YELLOW = 'FFFFD60A'
BUTTON = 128
MARK = 'KodiIOS.Addons.'

# My add-ons' chips: (key, word, Kodi's own folder)
CHIPS = (('all', 'All', 'all'), ('video', 'Video', 'xbmc.addon.video'), ('music', 'Music', 'xbmc.addon.audio'), ('programs', 'Programs', 'xbmc.addon.executable'),
         ('services', 'Services', 'xbmc.service'))
CHIP_ROW, CHIP_ON, CHIP_OFF = 9049, 9050, 9060

ROOT = 'String.IsEqual(Container.FolderPath,addons://) | String.IsEmpty(Container.FolderPath)'
MINE = 'String.StartsWith(Container.FolderPath,addons://user)'
OUTDATED = 'String.StartsWith(Container.FolderPath,addons://outdated)'
SEARCHING = 'String.StartsWith(Container.FolderPath,addons://search)'
REPOS = 'String.IsEqual(Container.FolderPath,addons://repos/)'
RUNNING = 'String.StartsWith(Container.FolderPath,addons://running)'
DOWNLOADING = 'String.StartsWith(Container.FolderPath,addons://downloading)'
RECENT = 'String.StartsWith(Container.FolderPath,addons://recently_updated)'
UPDATES = addon_outdated.ANY
STILL = '<scroll>false</scroll>'


def see(condition):
    return '<visible>%s</visible>' % condition if condition else ''


def chip_folder(folder):
    return 'addons://user/%s/' % folder


def glyph(p, name):
    return p.MEDIA + 'ao_%s.png' % name


TITLE = (('p_h2', 108), ('p_h3', 80), ('p_sub', 0))      # a title's sizes, and a height in which one line of it fits and two do not
TITLES = 9170      # the first id of the unseen copies that count a title's lines


def fitted(p, ident, x, y, w, h, text, sizes=TITLE, colour='', align='left', visible=''):
    """One line in the first of `sizes` that holds it, so no language is cut off. Unseen copies (ids from `ident`), one line high, count its lines: their number of pages. Only a text too long
    for the smallest size runs along."""
    over = lambda n: 'Integer.IsGreaterOrEqual(Container(%d).NumPages,2)' % (ident + n)
    out = ''.join('<control type="textbox" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><font>%s</font><textcolor>00FFFFFF</textcolor><label>[B]%s[/B]</label></control>'
                  % (ident + n, x, w - 8, high, font, p.e(text)) for n, (font, high) in enumerate(sizes[:-1]))
    for n, (font, _) in enumerate(sizes):
        last = n == len(sizes) - 1
        shown = ([visible] if visible else []) + [over(k) for k in range(n)] + ([] if last else ['!' + over(n)])
        out += p.label(x, y, w, h, '[B]%s[/B]' % text, font, colour or p.WHITE, align, '<scroll>%s</scroll>' % ('true' if last else 'false') + see(' + '.join(shown)))
    return out


def head(p, names, down, back='Action(Back)'):
    """Back on the left and the big title beside it, over a black bar the page scrolls under. names: [(label, condition)]"""
    out = p.image(0, 0, p.WIDTH, TOP - 10, p.MEDIA + 'white.png', p.BG)
    for n, (text, condition) in enumerate(names):
        out += fitted(p, TITLES + 2 * n, p.SIDE + 116, 36, p.WIDTH - 2 * p.SIDE - 116, 108, text, visible='[%s]' % condition if condition else '')
    return out + p.nav_button(9001, p.SIDE - 20, 36, 'chevron-left.png', back, down)


def caps(p, text, visible=''):
    """The small grey capitals over a card."""
    return ('<control type="group"><width>%d</width><height>62</height>%s' % (p.WIDTH, see(visible)) +
            p.label(p.SIDE + 14, 0, p.WIDTH - 2 * p.SIDE - 28, 50, '[UPPERCASE]%s[/UPPERCASE]' % text, 'p_foot_b', p.GREY, 'left', STILL) + '</control>')


def gap(h, visible=''):
    return '<control type="image"><height>%d</height>%s<texture /></control>' % (h, see(visible))


def tile(p, icon, color, y=0, h=ROW):
    """The coloured square with a white line drawing."""
    top = y + (h - TILE) // 2
    return p.surface(PAD, top, TILE, TILE, 'tile100.png', color, 28) + p.icon(PAD + 20, top + 20, TILE - 40, icon, p.WHITE)


def row(p, ident, y, icon, color, title, line, action, first, last, badge='', value='', nav='', width=0):
    """One 56 px row of a card: tile, name, grey line, value, chevron."""
    w = width or p.WIDTH - 2 * p.SIDE
    room = w - TX - 90 - (330 if value else 90 if badge else 0)
    xml = ('<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s%s</control>' %
           (ident, y, w, ROW, p.settings_page.highlight(p, w, ROW), p.settings_page.clicks(p, action), nav))
    if not first:
        xml += p.image(TX, y, w - TX, 2, p.MEDIA + 'white.png', p.SEP)
    xml += tile(p, icon, color, y)
    if line:
        xml += (p.label(TX, y + 26, room, 58, '[B]%s[/B]' % title, 'p_sub', p.WHITE, 'left', '<scroll>true</scroll>') +
                p.label(TX, y + 84, room, 48, line, 'p_foot', p.GREY, 'left', '<scroll>true</scroll>'))
    else:
        xml += p.label(TX, y, room, ROW, '[B]%s[/B]' % title, 'p_sub', p.WHITE, 'left', '<scroll>true</scroll>')
    if value:
        xml += p.label(w - PAD - 34 - 20 - 330, y, 330, ROW, value, 'p_foot', p.GREY, 'right', STILL)
    if badge:
        xml += ('<control type="group"><left>%d</left><top>%d</top>%s' % (w - PAD - 34 - 20 - 62, y + (ROW - 62) // 2, see(badge)) + p.image(0, 0, 62, 62, p.MEDIA + 'close_disc.png', BLUE) +
                p.label(0, 0, 62, 62, addon_outdated.NUMBER, 'p_foot_b', p.WHITE, 'center') + '</control>')
    return xml + p.icon(w - PAD - 34, y + (ROW - 34) // 2, 34, 'chevron-right.png', p.DIM)


def card(p, rows, visible=''):
    """rows: [(xml of the row at 0, condition or '', place)]; two rows that take turns share a place."""
    w, h = p.WIDTH - 2 * p.SIDE, ROW * (max(place for _, _, place in rows) + 1)
    inner = ''.join('<control type="group"><top>%d</top>%s%s</control>' % (place * ROW, see(condition), xml) for xml, condition, place in rows)
    return ('<control type="group"><width>%d</width><height>%d</height>%s' % (p.WIDTH, h, see(visible)) + p.surface(p.SIDE, 0, w, h, 'card43.png', p.SURFACE, 43) +
            '<control type="group"><left>%d</left>%s</control></control>' % (p.SIDE, inner))


def button(p, ident, x, y, w, text, action, look='grey', visible='', nav=''):
    """A full button of the boards: 46 px high, white with black words, grey, or grey with red words."""
    fill, ink = {'white': ('FFFFFFFF', 'FF000000'), 'grey': (p.SURFACE2, p.WHITE), 'red': (p.SURFACE2, RED)}[look]
    pressed = 'FFD1D1D6' if look == 'white' else 'FF48484A'
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>p_sub</font><textcolor>%s</textcolor>'
            '<focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus border="43" colordiffuse="%s">%scard43.png</texturefocus>'
            '<texturenofocus border="43" colordiffuse="%s">%scard43.png</texturenofocus>%s%s%s</control>') % (
        ident, x, y, w, BUTTON, text, ink, ink, pressed, p.MEDIA, fill, p.MEDIA, '<onclick>%s</onclick>' % action if action else '', nav, see(visible))


# --- Add-ons: the front page ---------------------------------------------------------------------------------------------------------------------------------------------
def front(p):
    """Board screen 1. Recently updated keeps its place while nothing waits, and Downloading shows only while Kodi fetches something: both were on the phone's page before."""
    busy = '!String.IsEmpty(Window(Home).Property(Addon.Install.Name))'
    waiting = '[%s]' % UPDATES
    line = lambda key: HOME % (MARK + key)
    nav = p.settings_page.nav([(9001, ''), (9040, ''), (9041, waiting), (9042, '!' + waiting), (9043, ''), (9044, busy), (9045, ''), (9046, ''), (9047, '')])
    r = lambda ident, icon, color, title, text, action, first=False, badge='': row(p, ident, 0, icon, color, title, text, action, first, False, badge,
                                                                                   nav=p.settings_page.nav_xml(p, nav[ident]))
    g = lambda name: glyph(p, name)
    here = card(p, [(r(9040, g('box'), BLUE, 'My add-ons', line('Installed'), 'Container.Update(%s)' % chip_folder('all'), True), '', 0),
                    (r(9041, g('up'), ORANGE, 'Available updates', line('Updates'), BOOT % 'addon_updates', badge=UPDATES), waiting, 1),
                    (r(9042, 'clock-rotate-left.png', ORANGE, 'Recently updated', 'Add-ons that changed lately', 'Container.Update(addons://recently_updated/)'), '!' + waiting, 1),
                    (r(9043, g('play'), GREEN, 'Running', line('Running'), 'Container.Update(addons://running/)'), '', 2)])
    coming = card(p, [(r(9044, 'cloud-arrow-down.png', BLUE, 'Downloading', HOME % 'Addon.Install.Name', 'Container.Update(addons://downloading/)', True), '', 0)], busy)
    more = card(p, [(r(9045, g('box'), INDIGO, 'Install from repository', line('Repos'), 'Container.Update(addons://repos/)', True), '', 0),
                    (r(9046, g('zip'), ZIP, 'Install from zip file', 'Add-ons you downloaded yourself', BOOT % 'addon_zip'), '', 1),
                    (r(9047, g('search'), GREY_TILE, 'Search', 'Find an add-on by name', BOOT % 'addon_search'), '', 2)])
    return ('<control type="grouplist" id="9039"><left>0</left><top>%d</top><width>%d</width><bottom>40</bottom><orientation>vertical</orientation><itemgap>0</itemgap>%s' %
            (TOP + 10, p.WIDTH, see(ROOT)) + caps(p, 'On this device') + here + gap(30, busy) + coming + gap(50) + caps(p, 'Get more') + more + gap(160) + '</control>')


# --- My add-ons and Kodi's other lists -----------------------------------------------------------------------------------------------------------------------------------
def rounded_back(p, w, h, color, ends):
    """A list row's piece of the card: rounded at the first and the last row."""
    first, last = ends
    out = ''
    for texture, condition, border in (('row_only.png', '%s + %s' % (first, last), 43), ('row_first.png', '%s + !%s' % (first, last), 43), ('row_last.png', '!%s + %s' % (first, last), 43),
                                       ('white.png', '!%s + !%s' % (first, last), '')):
        out += p.image(0, 0, w, h, p.MEDIA + texture, color, see(condition), border=border)
    return out


def chips(p):
    """Board screen 2: All, Video, Music, Programs, Services, the open one white. addons_page.py writes the words with their counts."""
    out = ''
    for n, (key, _, folder) in enumerate(CHIPS):
        here = 'String.StartsWith(Container.FolderPath,addons://user/%s)' % folder
        if key == 'all':
            here = '[%s | String.IsEqual(Container.FolderPath,addons://user/)]' % here
        for base, fill, ink, shown in ((CHIP_ON, 'FFFFFFFF', 'FF000000', here), (CHIP_OFF, p.SURFACE2, p.WHITE, '!' + here)):
            texture = 'border="48" colordiffuse="%%s">%spill_96.png' % p.MEDIA
            out += ('<control type="button" id="%d"><width min="120" max="600">auto</width><height>96</height><label>%s</label><font>p_foot_b</font><textcolor>%s</textcolor>'
                    '<focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><textoffsetx>36</textoffsetx><texturefocus %s</texturefocus><texturenofocus %s</texturenofocus>'
                    '%s%s</control>') % (base + n, HOME % (MARK + 'Chip.' + key), ink, ink, texture % (fill if base == CHIP_ON else 'FF48484A'), texture % fill,
                                         '' if base == CHIP_ON else '<onclick>Container.Update(%s,replace)</onclick>' % chip_folder(folder), see(shown))
    return ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>96</height><orientation>horizontal</orientation><itemgap>16</itemgap>'
            '<scrolltime tween="cubic" easing="out">250</scrolltime><onup>9001</onup><ondown>50</ondown>%s%s</control>') % (CHIP_ROW, p.SIDE, TOP + 6, p.WIDTH - p.SIDE, see(MINE), out)


def list_row(p, focused):
    """One add-on or folder in Kodi's own list."""
    w, h = p.WIDTH - 2 * p.SIDE, ROW
    ends = ('Integer.IsEqual(ListItem.CurrentItem,1)', 'Integer.IsEqual(ListItem.CurrentItem,Container(50).NumItems)')
    update = 'String.IsEqual(ListItem.Property(Addon.HasUpdate),true)'
    version, summary = '!String.IsEmpty(ListItem.AddonVersion)', '!String.IsEmpty(ListItem.AddonSummary)'
    store = '![%s] + ![%s] + ![%s] + ![%s] + ![%s] + ![%s]' % (MINE, OUTDATED, RECENT, DOWNLOADING, REPOS, RUNNING)
    has = '[%s] | [%s + %s]' % (version, REPOS, summary)
    tx = PAD + TILE + 30
    room = w - tx - 300
    out = rounded_back(p, w, h, p.SURFACE2 if focused else p.SURFACE, ends) + p.image(tx, h - 2, w - tx, 2, p.MEDIA + 'white.png', p.SEP, see('!' + ends[1]))
    out += p.surface(PAD, (h - TILE) // 2, TILE, TILE, 'tile100.png', 'FF0F0F10', 28)
    out += p.image(PAD, (h - TILE) // 2, TILE, TILE, '$INFO[ListItem.Icon]', p.WHITE, '', '>keep', p.MEDIA + 'tile100.png')
    out += p.label(tx, 26, room, 58, '[B]$INFO[ListItem.Label][/B]', 'p_sub', p.WHITE, 'left', '<scroll>true</scroll>' + see(has))
    out += p.label(tx, 0, room, h, '[B]$INFO[ListItem.Label][/B]', 'p_sub', p.WHITE, 'left', '<scroll>true</scroll>' + see('![%s]' % has))
    under = lambda text, shown: p.label(tx, 84, room, 48, text, 'p_foot', p.GREY, 'left', '<scroll>true</scroll>' + see(shown))
    # Not under one that comes with the app: it is updated with the app, and its own page says so (addon_info_page.KEPT).
    ready = '%s + ![%s]' % (update, ' | '.join('String.IsEqual(ListItem.Property(Addon.ID),%s)' % i for i in phone_kept_addons.LOCKED))
    out += under('Version $INFO[ListItem.AddonVersion] · update ready', '%s + ![%s] + %s' % (version, REPOS, ready))
    out += under('Version $INFO[ListItem.AddonVersion]', '%s + ![%s] + ![%s]' % (version, REPOS, ready))
    out += under('$INFO[ListItem.AddonSummary]', REPOS)
    right = lambda text, color, shown: p.label(w - PAD - 34 - 20 - 240, 0, 240, h, text, 'p_foot', color, 'right', STILL + see(shown))
    on = 'String.IsEqual(ListItem.Property(Addon.IsEnabled),true)'
    out += right('On', GREEN, '%s + %s' % (MINE, on)) + right('Off', p.GREY, '%s + !%s + %s' % (MINE, on, version))
    out += right('Update', p.ACCENT, '%s + %s' % (store, update))
    out += right('Installed', GREEN, '%s + String.IsEqual(ListItem.Property(Addon.IsInstalled),true) + !%s' % (store, update))
    out += right('Install', p.ACCENT, '%s + String.IsEqual(ListItem.Property(Addon.IsInstalled),false)' % store)
    out += right('Installing', p.ACCENT, DOWNLOADING) + right('Running', GREEN, RUNNING)
    out += p.icon(w - PAD - 34, (h - 34) // 2, 34, 'chevron-right.png', p.DIM)
    # Kodi's own Search row (the page has its own) and the ".." row of a search draw nothing.
    return '<control type="group"><visible>![String.IsEqual(ListItem.FolderPath,addons://search/)] + ![String.IsEqual(ListItem.Label,..)]</visible>%s</control>' % out


FIELD_Y, FIELD_H = TOP + 10, 124
LIST_TOP = FIELD_Y + FIELD_H + 30


def lists(p):
    slide = lambda by, condition: '<animation effect="slide" end="0,%d" time="0" condition="%s">Conditional</animation>' % (by, condition)
    return ('<control type="list" id="50"><visible>![%s]</visible><left>%d</left><top>%d</top><width>%d</width><bottom>40</bottom><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">260</scrolltime><onup condition="%s">%d</onup><onup condition="%s">9030</onup><onup>9001</onup>%s'
            '<itemlayout height="%d">%s</itemlayout><focusedlayout height="%d">%s</focusedlayout></control>') % (
        ROOT, p.SIDE, LIST_TOP, p.WIDTH - 2 * p.SIDE, MINE, CHIP_ROW, FIELD, slide(140, SEARCHING) + slide(80, REPOS) + slide(-38, MINE), ROW, list_row(p, False), ROW, list_row(p, True))


FIELD = '![%s] + ![%s] + ![%s]' % (SEARCHING, ROOT, MINE)       # My add-ons has no field: Search is on the Add-ons page (board screen 2)


def field(p):
    w = p.WIDTH - 2 * p.SIDE
    look = 'border="62" colordiffuse="%%s">%spill_124.png' % p.MEDIA
    return (('<control type="button" id="9030"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus %s</texturefocus><texturenofocus %s</texturenofocus>'
             '<onclick condition="![%s]">%s</onclick><onclick condition="%s">%s</onclick><onup>9001</onup><ondown>50</ondown>%s</control>') % (
                p.SIDE, FIELD_Y, w, FIELD_H, look % 'FF3A3A3C', look % p.SURFACE, REPOS, BOOT % 'addon_search', REPOS, BOOT % 'addons_page,repos', see(FIELD)) +
            p.icon(p.SIDE + 36, FIELD_Y + (FIELD_H - 44) // 2, 44, 'magnifying-glass.png', p.GREY, see(FIELD)) +
            p.label(p.SIDE + 100, FIELD_Y, w - 140, FIELD_H, 'Search add-ons', 'p_body', p.GREY, 'left', see('%s + ![%s]' % (FIELD, REPOS))) +
            p.label(p.SIDE + 100, FIELD_Y, w - 140, FIELD_H, 'Search repositories', 'p_body', p.GREY, 'left', see(REPOS)))


def quiet(p):
    """What a list says when it is empty, and the lines around the repositories."""
    w, none = p.WIDTH - 2 * p.SIDE, 'Integer.IsEqual(Container(50).NumItems,0)'
    blank = 'String.Contains(Container.FolderPath,%E2%80%8B)'
    y = LIST_TOP + 300
    wrap = '<wrapmultiline>true</wrapmultiline>'
    middle = lambda top, h, text, font, shown: p.label(p.SIDE + 40, top, w - 80, h, text, font, p.GREY, 'center', wrap + see(shown))
    asked, missed = '%s + %s + %s' % (SEARCHING, blank, none), '%s + ![%s] + %s' % (SEARCHING, blank, none)
    repos = ('<control type="group">%s<control type="group"><top>%d</top>%s</control>' % (see(REPOS), LIST_TOP + 10, caps(p, 'On this device')) +
             ''.join('<control type="group"><top>%d</top><visible>Integer.IsEqual(Container(50).NumItems,%d)</visible>%s</control>' % (
                 LIST_TOP + 80 + n * ROW + 20, n, p.settings_page.footer(p, 'To add another repository, use Install from zip file.')) for n in range(1, 8)) + '</control>')
    return (repos + middle(LIST_TOP + 260, 80, 'Everything is up to date', 'p_h3', '%s + %s' % (OUTDATED, none)) +
            middle(LIST_TOP + 260, 80, 'Nothing here yet', 'p_h3', '![%s] + ![%s] + ![%s] + %s' % (ROOT, OUTDATED, SEARCHING, none)) +
            p.icon((p.WIDTH - 104) // 2, y, 104, 'magnifying-glass.png', p.GREY, see(asked)) + middle(y + 130, 80, 'Search add-ons', 'p_h3', asked) +
            middle(y + 210, 120, 'Type a name in the field above.', 'p_foot', asked) + middle(y + 130, 80, 'No add-ons found', 'p_h3', missed) +
            middle(y + 210, 120, 'Try a shorter word or check the spelling.', 'p_foot', missed))


def addon_browser(p, original):
    """portrait/AddonBrowser.xml: Kodi fills list 50 with its addons:// folders; the front page's rows are our own buttons."""
    down = '<ondown condition="%s">9040</ondown><ondown condition="%s">%d</ondown><ondown condition="%s">9030</ondown><ondown>50</ondown>' % (ROOT, MINE, CHIP_ROW, FIELD)
    names = [('Add-ons', ROOT), ('My add-ons', MINE), ('Install from repository', REPOS), ('Search', SEARCHING), ('Available updates', OUTDATED), ('Running', RUNNING),
             ('$INFO[Container.FolderName]', ' + '.join('![%s]' % c for c in (ROOT, MINE, REPOS, SEARCHING, OUTDATED, RUNNING)))]
    body = '<controls>' + p.backdrop() + lists(p) + front(p) + quiet(p) + head(p, names, down) + chips(p) + field(p) + '</controls>'
    return p.window(original, body, '50', '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><onload>%s</onload>' % (BOOT % 'addons_page'))


# --- Install from zip file -------------------------------------------------------------------------------------------------------------------------------------------------
ZIP_PAGE = 'IOSPhoneZip.xml'
BACK, DOWNLOADS, OTHER, ZIPS, SHEET_WHITE, SHEET_GREY = 9001, 9701, 9702, 9710, 9721, 9722
BAR_STEPS = 10


def window_prop(key):
    return '$INFO[Window().Property(%s)]' % key


def when(key, value):
    return 'String.IsEqual(Window().Property(%s),%s)' % (key, value)


def on(key):
    return '!String.IsEmpty(Window().Property(%s))' % key


def off(key):
    return 'String.IsEmpty(Window().Property(%s))' % key


def item_row(p, focused, list_id, icon, title, line, extra=''):
    """A row of a list our own script fills."""
    w = p.WIDTH - 2 * p.SIDE
    ends = ('Integer.IsEqual(ListItem.CurrentItem,1)', 'Integer.IsEqual(ListItem.CurrentItem,Container(%d).NumItems)' % list_id)
    room = w - TX - 230
    return (rounded_back(p, w, ROW, p.SURFACE2 if focused else p.SURFACE, ends) + p.image(TX, ROW - 2, w - TX, 2, p.MEDIA + 'white.png', p.SEP, see('!' + ends[1])) + icon +
            p.label(TX, 26, room, 58, '[B]%s[/B]' % title, 'p_sub', p.WHITE, 'left', '<scroll>true</scroll>') + p.label(TX, 84, room, 48, line, 'p_foot', p.GREY, 'left', '<scroll>true</scroll>') + extra)


def item_list(p, ident, top, height, layout, shown, up=BACK, bottom=40):
    size = '<height>%d</height>' % height if height else '<bottom>%d</bottom>' % bottom
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width>%s<orientation>vertical</orientation><scrolltime tween="cubic" easing="out">260</scrolltime>'
            '<onup>%d</onup>%s<itemlayout height="%d">%s</itemlayout><focusedlayout height="%d">%s</focusedlayout></control>') % (
        ident, p.SIDE, top, p.WIDTH - 2 * p.SIDE, size, up, see(shown), ROW, layout(False), ROW, layout(True))


def sheet(p):
    """The card at the bottom of the screen (board screens 4 and 8): a title, plain words and one or two buttons. Its words come from the script. zp.sheet: two | one."""
    w, h, pad = p.WIDTH - 44, 690, 44
    prop = window_prop
    inner = p.surface(0, 0, w, h, 'group.png', p.SURFACE, 70)
    inner += p.label(pad, 50, w - 2 * pad, 70, '[B]%s[/B]' % prop('zp.sheet.title'), 'p_h3', p.WHITE, 'center', '<scroll>true</scroll>')
    inner += ('<control type="textbox"><left>%d</left><top>136</top><width>%d</width><height>240</height><font>p_sub</font><textcolor>FFC7C7CC</textcolor><align>center</align>'
              '<label>%s</label><autoscroll delay="4000" time="3000" repeat="6000">true</autoscroll></control>' % (pad, w - 2 * pad, prop('zp.sheet.text')))
    inner += button(p, SHEET_WHITE, pad, 396, w - 2 * pad, prop('zp.sheet.white'), '', 'white', '', '<onup>%d</onup><ondown>%d</ondown>' % (SHEET_WHITE, SHEET_GREY))
    inner += button(p, SHEET_GREY, pad, 396 + BUTTON + 26, w - 2 * pad, prop('zp.sheet.grey'), '', 'grey', on('zp.sheet.grey'), '<onup>%d</onup><ondown>%d</ondown>' % (SHEET_WHITE, SHEET_GREY))
    return ('<control type="group">%s%s<control type="group"><left>22</left><bottom>22</bottom><width>%d</width><height>%d</height>%s</control></control>' % (
        see(on('zp.sheet')), p.image(0, 0, p.WIDTH, p.HEIGHT, p.MEDIA + 'white.png', '9E000000'), w, h, inner))


def zip_page(p):
    """portrait/IOSPhoneZip.xml, filled by zip_phone.py. zp.page: places | files, or nothing when only the card shows over another page (an add-on that did not install)."""
    w, prop = p.WIDTH - 2 * p.SIDE, window_prop
    places, zips = when('zp.page', 'places'), when('zp.page', 'files')
    r = lambda ident, title, line, first, up, down: row(p, ident, 0, glyph(p, 'folder'), BLUE, title, line, '', first, False, nav='<onup>%d</onup><ondown>%d</ondown>' % (up, down))
    two = on('zp.other')
    chooser = ('<control type="group">%s<control type="group"><top>%d</top>%s%s%s</control></control>' % (
        see(places), TOP + 10,
        card(p, [(r(DOWNLOADS, 'Downloads', 'This iPhone', True, BACK, OTHER), '', 0), (r(OTHER, 'Other folder', 'Opens the phone’s own file window', False, DOWNLOADS, OTHER), '', 1)], two),
        card(p, [(row(p, DOWNLOADS + 2, 0, glyph(p, 'folder'), BLUE, 'Downloads', 'This iPhone', '', True, True, nav='<onup>%d</onup>' % BACK), '', 0)], off('zp.other')),
        ''.join(p.label(p.SIDE + 14, y, w - 28, 50, 'Only zip files can be chosen.', 'p_foot', p.GREY, 'left', see(shown)) for y, shown in ((2 * ROW + 24, two), (ROW + 24, off('zp.other'))))))
    bar_w = 150
    step = lambda n: 'String.IsEqual(ListItem.Property(step),%d)' % n
    going = '!String.IsEmpty(ListItem.Property(step))'
    bar = p.image(w - PAD - bar_w, (ROW - 12) // 2, bar_w, 12, p.MEDIA + 'pill_6.png', '33FFFFFF', see(going), border=3)
    bar += ''.join(p.image(w - PAD - bar_w, (ROW - 12) // 2, bar_w * n // BAR_STEPS, 12, p.MEDIA + 'pill_6.png', BLUE, see(step(n)), border=3) for n in range(1, BAR_STEPS + 1))
    layout = lambda focused: item_row(p, focused, ZIPS, tile(p, glyph(p, 'zip'), ZIP), '$INFO[ListItem.Label]', '$INFO[ListItem.Label2]',
                                      bar + p.icon(w - PAD - 34, (ROW - 34) // 2, 34, 'chevron-right.png', p.DIM, see('String.IsEmpty(ListItem.Property(step))')))
    names = ('<control type="group">%s%s</control>' % (see(zips), p.label(p.SIDE + 14, TOP + 6, w - 28, 50, prop('zp.crumb'), 'p_foot', p.GREY, 'left', '<scroll>true</scroll>')) +
             item_list(p, ZIPS, TOP + 76, 0, layout, zips) +
             p.label(p.SIDE + 40, 700, w - 80, 260, prop('zp.none'), 'p_sub', p.GREY, 'center', '<wrapmultiline>true</wrapmultiline>' + see(zips)))
    page = '<control type="group">%s%s%s%s%s</control>' % (
        see(on('zp.page')), p.backdrop(), chooser, names,
        head(p, [('Install from zip file', places), ('Downloads', zips)], '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown><ondown>%d</ondown>' % (
            zips, ZIPS, two, DOWNLOADS, DOWNLOADS + 2), []))
    return p.window('<window type="dialog" />', '<controls>' + page + sheet(p) + '</controls>', str(BACK),
                    '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>')


# --- Pre-integrated add-ons (board mobile-23 screens 5 and 6) -------------------------------------------------------------------------------------------------------------------
KEPT_PAGE = 'IOSPhoneKept.xml'
KEPT, OPEN, CONFIGURE, KEPT_NEEDS, KEPT_NEWS = 9730, 9741, 9742, 9743, 9744


def picture(p, source, y=0, h=ROW):
    """An add-on's own icon, in the size of the coloured tiles."""
    top = y + (h - TILE) // 2
    return p.surface(PAD, top, TILE, TILE, 'tile100.png', 'FF0F0F10', 28) + p.image(PAD, top, TILE, TILE, source, p.WHITE, '', '>keep', p.MEDIA + 'tile100.png')


def plain_row(p, ident, y, title, value, first, nav=''):
    w = p.WIDTH - 2 * p.SIDE
    return (('<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s</control>' % (ident, y, w, ROW, p.settings_page.highlight(p, w, ROW), nav)) +
            ('' if first else p.image(PAD, y, w - PAD, 2, p.MEDIA + 'white.png', p.SEP)) + p.label(PAD, y, w - 2 * PAD - 420, ROW, '[B]%s[/B]' % title, 'p_sub', p.WHITE) +
            p.label(w - PAD - 54 - 380, y, 380, ROW, value, 'p_foot', p.GREY, 'right') + p.icon(w - PAD - 34, y + (ROW - 34) // 2, 34, 'chevron-right.png', p.DIM))


def kept_page(p):
    """portrait/IOSPhoneKept.xml, filled by kept_phone.py. kp.page: list | one; kp.count: how many rows the list has."""
    w, prop, many, one = p.WIDTH - 2 * p.SIDE, window_prop, when('kp.page', 'list'), when('kp.page', 'one')
    note = lambda y, text, shown='': p.label(p.SIDE + 14, y, w - 28, 100, text, 'p_foot', p.GREY, 'left', '<wrapmultiline>true</wrapmultiline>' + see(shown)).replace(
        '<aligny>center</aligny>', '<aligny>top</aligny>')
    layout = lambda focused: item_row(p, focused, KEPT, picture(p, '$INFO[ListItem.Icon]'), '$INFO[ListItem.Label]', '$INFO[ListItem.Label2]',
                                      p.icon(w - PAD - 34, (ROW - 34) // 2, 34, 'chevron-right.png', p.DIM))
    top = TOP + 116
    listing = ('<control type="group">%s%s%s%s</control>' % (
        see(many), note(TOP + 6, 'These come with Kodi Reimagined and update with it.'), item_list(p, KEPT, top, 6 * ROW, layout, ''),
        ''.join(note(top + n * ROW + 24, 'The skin and a few helper parts are kept the same way.', when('kp.count', str(n))) for n in range(1, 7))))
    room = w - TX - PAD
    facts = (p.surface(0, 0, w, 180, 'card43.png', p.SURFACE, 43) + picture(p, prop('kp.icon'), 0, 180) + p.label(TX, 36, room - 410, 58, '[B]%s[/B]' % prop('kp.name'), 'p_sub', p.WHITE, 'left', '<scroll>true</scroll>') +
             p.label(TX, 94, room, 48, prop('kp.facts'), 'p_foot', p.GREY, 'left', '<scroll>true</scroll>') + p.label(w - PAD - 400, 36, 400, 58, 'Comes with the app', 'p_foot', p.GREY, 'right'))
    moves = lambda up, down: '<onup>%d</onup><ondown>%d</ondown>' % (up, down)
    y = 180 + 30
    sets = on('kp.sets')
    buttons = button(p, OPEN, 0, y, w, 'Open', '', 'white', '', '<onup>%d</onup><ondown condition="%s">%d</ondown><ondown>%d</ondown>' % (BACK, sets, CONFIGURE, KEPT_NEEDS))
    buttons += button(p, CONFIGURE, 0, y + BUTTON + 26, w, 'Configure', '', 'grey', sets, moves(OPEN, KEPT_NEEDS))
    lower = ('<control type="group"><animation effect="slide" end="0,-%d" time="0" condition="%s">Conditional</animation>' % (BUTTON + 26, off('kp.sets')))
    y += 2 * (BUTTON + 26)
    lower += p.label(14, y, w - 28, 50, 'Updates with Kodi Reimagined', 'p_foot', p.GREY)
    lower += p.surface(0, y + 80, w, 2 * ROW, 'card43.png', p.SURFACE, 43)
    lower += plain_row(p, KEPT_NEEDS, y + 80, 'Dependencies', prop('kp.needs'), True, '<onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown>' % (sets, CONFIGURE, OPEN, KEPT_NEWS))
    lower += plain_row(p, KEPT_NEWS, y + 80 + ROW, 'Changelog', 'What changed', False, moves(KEPT_NEEDS, KEPT_NEWS)) + '</control>'
    detail = '<control type="group">%s<control type="group"><left>%d</left><top>%d</top>%s%s%s</control></control>' % (see(one), p.SIDE, TOP + 10, facts, buttons, lower)
    body = ('<controls>' + p.backdrop() + listing + detail +
            head(p, [('Pre-integrated add-ons', many), (prop('kp.name'), one)], '<ondown condition="%s">%d</ondown><ondown>%d</ondown>' % (many, KEPT, OPEN), []) + '</controls>')
    return p.window('<window type="dialog" />', body, str(BACK), '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>')


# --- An add-on's own settings (board mobile-23 screen 3) -----------------------------------------------------------------------------------------------------------------------
def addon_settings(p, original):
    """portrait/DialogAddonSettings.xml. Kodi fills the chips (3) and the settings (5) from the templates and writes its own words on 2, 28 (OK), 29 (Cancel) and 30 (Defaults): those are drawn
    clear and the board's words lie over them."""
    sp, w, half = p.settings_page, p.WIDTH - 2 * p.SIDE, (p.WIDTH - 2 * p.SIDE - 26) // 2
    clear = '<textcolor>00FFFFFF</textcolor><focusedcolor>00FFFFFF</focusedcolor><disabledcolor>00FFFFFF</disabledcolor>'

    def press(ident, x, y, wide, word, look, nav):
        fill, pressed, ink = ('FFFFFFFF', 'FFD1D1D6', 'FF000000') if look == 'white' else (p.SURFACE2, 'FF48484A', p.WHITE)
        return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><font>p_sub</font>%s<texturefocus border="43" colordiffuse="%s">%scard43.png'
                '</texturefocus><texturenofocus border="43" colordiffuse="%s">%scard43.png</texturenofocus>%s</control>') % (
            ident, x, y, wide, BUTTON, clear, pressed, p.MEDIA, fill, p.MEDIA, nav) + p.label(x, y, wide, BUTTON, '[B]%s[/B]' % word, 'p_sub', ink, 'center')
    foot, words_h = 2 * BUTTON + 26 + 40, 116
    bar = ('<control type="group"><left>0</left><bottom>0</bottom><width>%d</width><height>%d</height>%s' % (p.WIDTH, foot + words_h, p.image(0, 0, p.WIDTH, foot + words_h, p.MEDIA + 'white.png', p.BG)) +
           '<control type="textbox"><left>%d</left><top>10</top><width>%d</width><height>%d</height><font>p_foot</font><textcolor>%s</textcolor><label>$INFO[Control.GetLabel(6)]</label>'
           '<autoscroll>false</autoscroll></control>' % (p.SIDE + 14, w - 28, words_h - 20, p.GREY) +
           press(28, p.SIDE, words_h, half, 'Done', 'white', '<onup>5</onup><ondown>30</ondown><onright>29</onright>') +
           press(29, p.SIDE + half + 26, words_h, half, 'Cancel', 'grey', '<onup>5</onup><ondown>30</ondown><onleft>28</onleft>') +
           press(30, p.SIDE, words_h + BUTTON + 26, w, 'Reset to defaults', 'grey', '<onup>28</onup>') + '</control>')
    chips_ = ('<control type="grouplist" id="3"><left>%d</left><top>%d</top><width>%d</width><height>96</height><orientation>horizontal</orientation><itemgap>16</itemgap>'
              '<scrolltime tween="cubic" easing="out">250</scrolltime><ondown>5</ondown><onup>9001</onup></control>' % (p.SIDE, TOP + 6, p.WIDTH - p.SIDE))
    settings = ('<control type="grouplist" id="5"><left>%d</left><top>%d</top><width>%d</width><bottom>%d</bottom><orientation>vertical</orientation><itemgap>2</itemgap>'
                '<usecontrolcoords>false</usecontrolcoords><onup>3</onup><ondown>28</ondown><scrolltime tween="cubic" easing="out">250</scrolltime></control>' % (
                    p.SIDE, sp.LIST_TOP - 20, w, foot + words_h))
    hidden = ('<control type="button" id="20"><width>1</width><height>1</height><visible>false</visible><texturefocus /><texturenofocus /></control>'
              '<control type="label" id="2"><width>1</width><height>1</height><visible>false</visible></control><control type="label" id="6"><width>1</width><height>1</height><visible>false</visible></control>')
    name = '$INFO[System.AddonTitle(Window.Property(Addon.ID))]'      # never one $INFO inside another: Kodi reads that as nothing in a page file
    body = ('<controls>' + p.backdrop() + settings + p.image(0, 0, p.WIDTH, sp.LIST_TOP - 30, p.MEDIA + 'white.png', p.BG) + chips_ + bar +
            head(p, [(name, '')], '<ondown>3</ondown>', 'SendClick(29)') + hidden + sp.setting_templates(p, 'togglebutton', small=True) + '</controls>')
    # The arrow back has the focus first: Kodi lets a long value run along in the row that has it, and a chip that has it is not blue.
    return p.window(original, body, '9001', '<animation effect="slide" start="0,300" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>'
                    '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>')


def textures():
    return {'ao_%s.png' % name: base64.b64decode(data) for name, data in ICONS.items()}


def files(p, read):
    """Everything this module draws, for pages.files."""
    out = {p.FOLDER + '/AddonBrowser.xml': addon_browser(p, read('AddonBrowser.xml')).encode(), p.FOLDER + '/' + ZIP_PAGE: zip_page(p).encode(),
           p.FOLDER + '/' + KEPT_PAGE: kept_page(p).encode(),
           p.FOLDER + '/DialogAddonSettings.xml': addon_settings(p, read('DialogAddonSettings.xml')).encode()}
    out.update({'extras/portrait/' + name: data for name, data in textures().items()})
    return out
