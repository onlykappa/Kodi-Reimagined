"""Windows-only Add-ons browser (1080i/AddonBrowser.xml) for Version 1.2 Set 1: board 5 (install from repository), the lists of board 7 (Available updates)
and board 8 (Running, list states, empty lists). 40 Design/Boards/v1.2/addons-05-install-repo-mockups.html, addons-07-updates-mockups.html and
addons-08-states-mockups.html, approved by the owner 2026-12-22. Replaces the 1.1 drawing (addonbrowser.py), which windows_apply_ui.py still installs first.

Kodi's own window does the work, so every repository, category and add-on is Kodi's answer: list 50 shows whatever addons:// folder is open.
  addons://repos/              "Install from repository": Search repositories, REPOSITORIES ON THIS PC, a footer pointing at Install from zip file.
  addons://repos/<repo>/       the repository's categories (Kodi's names); Search repositories stays at the top.
  addons://repos/<repo>/<type> its add-ons: own logo, name, "creator · Version", Installed (green) / Update / Install / Installing on the right.
  addons://outdated/           "Available updates" (also board addon-windows-06 screen 5): Update all, Check now, the updates, Automatic updates, RECENTLY UPDATED (a second
                               list on addons://recently_updated/) and the line to the Pre-integrated add-ons. Only the person's own add-ons: list 53 draws the rows
                               windows_updates.py puts on the Home window; Kodi's own list 51, with our parts in it too, is there but drawn as nothing.
  addons://running/            "Running": WORKING IN THE BACKGROUND, each with its type and Running in green.
Off add-ons are dimmed with Off; an empty folder gets the board 8 line and one button.

Arrows: Up from the first row reaches the header button (Search repositories / Check now / the empty page's button) or Back; Up from those reaches Back.
Back goes up one folder; at the folder the page was opened on (ActivateWindow ...,return) it returns to the Add-ons home.

Not as on the boards (Kodi gives no way): the category page is one card without per-category counts; pressing an update
opens the add-on page with Update; Installing shows Kodi's own progress text, not a bar. Opening an add-on and the install itself are Kodi's.
"""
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
import capsule
import addonshome as home
import addonparts as ap

NAME = 'AddonBrowser.xml'
MARKER = '<!-- Kodi Reimagined: add-ons browser, desktop (Version 1.2 boards 5, 7, 8) -->'
W, H, M = home.W, home.H, home.M
BLUE, FOCUS_FILL, RING, CARD_R = home.BLUE, home.FOCUS_FILL, home.RING, home.CARD_R
LIST_W = W - 2 * M
ROW_H = 126
TILE = 84
PAD = 30
TEXT_X = PAD + TILE + PAD
GREEN = 'FF30D158'
RED = 'FFFF453A'
BACK = 9001
SEARCH = 9002          # Search repositories
CHECK = 9011           # Check now
AUTO = 9012            # Automatic updates
EMPTY_BUTTON = 9020
ALL = 9013             # Update all
RECENT = 60
UPDATES_VIEW = 51
WIN = home.WIN

PATH = 'Container.FolderPath'
REPOS = 'String.IsEqual(%s,addons://repos/)' % PATH
IN_REPOS = 'String.StartsWith(%s,addons://repos/)' % PATH
OUTDATED = 'String.StartsWith(%s,addons://outdated)' % PATH
RUNNING = 'String.StartsWith(%s,addons://running)' % PATH
EMPTY = 'Integer.IsEqual(Container.NumItems,0)'
# An add-on list is a category's folder, named by the kind's id (addons://repos/repository.xbmc.org/xbmc.addon.video/); the repositories and their
# categories are not. Beta 1 render: the search field also showed above the Video add-ons list, where board 5 screen 4 has none.
IN_KIND = 'String.Contains(%s,/xbmc.) | String.Contains(%s,/kodi.)' % (PATH, PATH)
HAS_SEARCH = '%s + ![%s]' % (IN_REPOS, IN_KIND)       # board 5 screens 1 and 2 only
ABOVE = '[%s] | %s | %s | %s' % (HAS_SEARCH, REPOS, RUNNING, OUTDATED)    # something between the title and the list
UNDER_HEADINGS = '[%s] | %s | %s' % (HAS_SEARCH, REPOS, RUNNING)   # the screens that show view 52 (the Updates page has its own, 51)
ABOVE_VIEW = 52                                  # list 50 again, starting under the search field or heading
TIMERS = 'Timers.xml'
LIST_TOP = 144                                   # board 5 screen 4: the list right under the title
HEADER_BUTTON = '[%s] | [%s]' % (HAS_SEARCH, OUTDATED)

# a row: what Kodi says about the item
IS_ADDON = '!String.IsEmpty(ListItem.AddonVersion)'
NOT_ADDON = 'String.IsEmpty(ListItem.AddonVersion)'   # written out: '!' + IS_ADDON gave Kodi a double "not"
UPDATE_ALL = 'String.IsEqual(ListItem.FolderPath,addons://update_all/)'
HIDDEN = '[String.IsEqual(ListItem.FolderPath,addons://search/) | String.IsEqual(ListItem.Label,..)]'
INSTALLED = 'String.IsEqual(ListItem.Property(Addon.IsInstalled),true)'
HAS_UPDATE = 'String.IsEqual(ListItem.Property(Addon.HasUpdate),true)'
OFF = '%s + String.IsEqual(ListItem.Property(Addon.IsEnabled),false)' % INSTALLED
DOWNLOADING = 'String.IsEqual(ListItem.Property(Addon.Downloading),true)'

# Available updates: 53 is ours, filled from Home properties (windows_updates.py); 51 is Kodi's list of the same folder, one pixel, drawn as nothing: Kodi opens an add-on's page from there only.
UPDATES = 53
LINK = 62                                         # "5 add-ons update with Kodi Reimagined"
UP = 'Window(Home).Property(kw.up.%s)'
ANY, NO_UPDATES = '!String.IsEmpty(%s)' % UP % 'count', 'String.IsEmpty(%s)' % UP % 'count'
FREE = 'String.IsEmpty(%s)' % UP % 'press'        # no script is working in Kodi's list
QUIET = 'String.IsEqual(%s,quiet)' % UP % 'press'
NUM = 'Container(%d).NumItems' % UPDATES
ROWS = lambda n: 'Integer.IsEqual(%s,%d)' % (NUM, n)
NONE = '[%s + String.IsEmpty(%s)]' % (ROWS(0), UP % 'count')
ONE = 'String.IsEqual(%s,1)' % UP % 'count'
# Sir, beta 3: three of eleven updates were shown and nothing said there were more. The list fills the page down to Automatic updates: four whole rows above the quiet line at
# the foot, and five on the taller 16:10 and 3:2 screens (screenshape.py), a scroll bar and the count.
SHOWN_UPDATES = 4
SLOTS = 40                                        # windows_updates.SLOTS
TALL = '!String.IsEqual(Skin.AspectRatio,16:9)'
RECENT_FITS = 2                                                               # Recently updated only shows under this many updates (or none)
UPDATES_TOP = 300
LIST_FOOT = H - UPDATES_TOP - SHOWN_UPDATES * ROW_H - 6                       # from the page's foot, so the list grows by a row on the taller screens
UPDATES_BAR = 61
OVER = lambda n: 'Integer.IsGreater(%s,%d)' % (NUM, n)
MORE_WIDE, MORE_TALL = '[%s + %s]' % (TALL[1:], OVER(SHOWN_UPDATES)), '[%s + %s]' % (TALL, OVER(SHOWN_UPDATES + 1))
MORE = '[%s | %s]' % (MORE_WIDE, MORE_TALL)
FITS = '[%s]' % ' | '.join([ROWS(n) for n in range(RECENT_FITS + 1)] + ['[%s + %s]' % (TALL, ROWS(RECENT_FITS + 1))])
HAS_RECENT = '%s + Integer.IsGreater(Container(%d).NumItems,0)' % (FITS, RECENT)

COUNT = lambda n: 'Integer.IsEqual(Container.NumItems,%d)' % n

TITLES = ((REPOS, 'Install from repository'), (OUTDATED, 'Available updates'), (RUNNING, 'Running'))
HEADINGS = ((REPOS, 'Repositories on this PC'), (RUNNING, 'Working in the background'))
EMPTIES = (  # (when, line, grey line, button, action) board 8 screen 5
    (RUNNING, 'Nothing is running', 'Add-ons that work in the background show up here.', 'Go to My add-ons', WIN % 'addons_list'),
    (REPOS, 'No repositories yet', 'Add one with Install from zip file.', 'Install from zip file', 'RunScript(service.kodi.windows.bootstrap,addons_zip)'),
    ('[%s] + ![%s]' % (IN_REPOS, REPOS), 'No add-ons here yet', 'This repository has none of this kind.', 'Back', 'Action(Back)'),
)


def list_top():
    return 306                                   # .sbox or .wbts at 144, then .hd (18 px, 18 under the field)


def _state(text, colour, cond):
    return p.label(LIST_W - ap.STATE_RIGHT - 400, 0, 400, ROW_H, '[B]%s[/B]' % text, ap.STATE_FONT, colour, 'right', '<scroll>false</scroll><visible>%s</visible>' % cond)


UP_W, UP_H = 180, 72                      # a row's Update (.up): 60 x 24 px


def _row(ident, focused):
    """One row of list `ident` (50 or 52: the same folder)."""
    ty = (ROW_H - TILE) // 2
    dim = '<animation effect="fade" start="100" end="40" time="0" condition="%s">Conditional</animation>' % OFF
    words = lambda y, h, text, font, ink, cond, moves=False: p.label(TEXT_X, y, LIST_W - TEXT_X - 460, h, text, font, ink, 'left', '<scroll>%s</scroll><visible>%s</visible>'
                                                                     % ('true' if moves else 'false', cond))
    out = '<control type="group"><visible>!%s</visible><visible>!%s</visible>' % (HIDDEN, UPDATE_ALL)
    out += ap.place(ap.row(LIST_W, ROW_H, focused, ident), ident)
    update = '%s + !%s + ![%s]' % (HAS_UPDATE, DOWNLOADING, RUNNING)
    px, py = LIST_W - ap.STATE_RIGHT - UP_W, (ROW_H - UP_H) // 2
    here = 'Control.HasFocus(%d)' % ident
    pill = capsule.pill(px, py, UP_W, UP_H, 'FF2C2C2E', '<visible>%s</visible>' % (update + (' + !' + here if focused else '')))
    if focused:
        pill += capsule.pill(px, py, UP_W, UP_H, BLUE, '<visible>%s + %s</visible>' % (update, here))
    for ink, when in ((p.ACCENT, ' + !' + here if focused else ''), (p.WHITE, ' + ' + here)):
        if focused or ink == p.ACCENT:
            pill += p.label(px, py, UP_W, UP_H, '[B]Update[/B]', ap.STATE_FONT, ink, 'center', '<visible>%s%s</visible>' % (update, when))
    out += ('<control type="group">%s' % dim +
            # a repository's categories have words only (board 5 screen 2)
            '<control type="group"><visible>%s</visible>' % IS_ADDON +
            ap.picture(PAD, ty, TILE, '$VAR[Windows_Addon_Row_Picture]') + '</control>' +
            words(20, 48, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, IS_ADDON, focused) +
            p.label(PAD, 0, LIST_W - 460, ROW_H, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % NOT_ADDON) +
            words(68, 42, '$INFO[ListItem.AddonSummary,, \u00b7 ]Version $VAR[Windows_Addon_Version]', ap.SUB_FONT, p.GREY, '%s + %s' % (IS_ADDON, REPOS)) +
            words(68, 42, '$INFO[ListItem.AddonType]', ap.SUB_FONT, p.GREY, '%s + %s' % (IS_ADDON, RUNNING)) +
            words(68, 42, '$INFO[ListItem.AddonCreator,, \u00b7 ]Version $VAR[Windows_Addon_Version]', ap.SUB_FONT, p.GREY, '%s + ![%s] + ![%s]' % (IS_ADDON, REPOS, RUNNING)) +
            _state('Running', GREEN, '%s + %s' % (RUNNING, IS_ADDON)) +
            _state('Installing $INFO[ListItem.Label2]', p.GREY, DOWNLOADING) +
            _state('Off', p.GREY, '%s + !%s + !%s + ![%s]' % (OFF, HAS_UPDATE, DOWNLOADING, RUNNING)) +
            _state('Installed', GREEN, '%s + %s + ![%s] + !%s + !%s + ![%s] + ![%s]' % (IN_REPOS, INSTALLED, OFF, HAS_UPDATE, DOWNLOADING, RUNNING, REPOS)) +
            '</control>' + pill)
    return out + ap.chevron(LIST_W, ROW_H) + '</control>'


def _update_row(focused):
    """Board addon-windows-06 screen 5, .ur: the logo, the name, "installed -> new" and Update; while Kodi fetches it, Installing in Update's place."""
    here = 'Control.HasFocus(%d)' % UPDATES
    first, ends = 'Integer.IsEqual(ListItem.CurrentItem,1)', ''
    if focused:                                  # the ring follows the round corners of the card's visible ends (the other rows are cut by CUT)
        first += ' | [%s + Container(%d).Position(0)]' % (MORE, UPDATES)
        ends = '[%s + Container(%d).Position(%d)] | [%s + Container(%d).Position(%d)]' % (MORE_WIDE, UPDATES, SHOWN_UPDATES - 1, MORE_TALL, UPDATES, SHOWN_UPDATES)
    idle, busy = 'String.IsEmpty(ListItem.Property(state))', '!String.IsEmpty(ListItem.Property(state))'
    x, y = LIST_W - PAD - UP_W, (ROW_H - UP_H) // 2
    out = ap.place(ap.row(LIST_W, ROW_H, focused, UPDATES), UPDATES, first, ends)
    out += ap.picture(PAD, (ROW_H - TILE) // 2, TILE, '$VAR[Windows_Addon_Row_Picture]')
    out += p.label(TEXT_X, 20, LIST_W - TEXT_X - 460, 48, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(TEXT_X, 68, LIST_W - TEXT_X - 460, 42, '$INFO[ListItem.Label2]', ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>')
    for fill, ink, when in (('FF2C2C2E', p.ACCENT, ' + !' + here if focused else ''),) + (((BLUE, p.WHITE, ' + ' + here),) if focused else ()):
        out += capsule.pill(x, y, UP_W, UP_H, fill, '<visible>%s%s</visible>' % (idle, when))
        out += p.label(x, y, UP_W, UP_H, '[B]Update[/B]', ap.STATE_FONT, ink, 'center', '<visible>%s%s</visible>' % (idle, when))
    return out + p.label(LIST_W - PAD - 400, 0, 400, ROW_H, '[B]$INFO[ListItem.Property(state)][/B]', ap.STATE_FONT, p.GREY, 'right', '<scroll>false</scroll><visible>%s</visible>' % busy)


def _update_items():
    slot = lambda n, key: UP % ('%d.%s' % (n, key))
    return ''.join('<item><label>$INFO[%s]</label><label2>$INFO[%s]</label2><icon>$INFO[%s]</icon><property name="Addon.ID">$INFO[%s]</property><property name="state">$INFO[%s]</property>'
                   '<visible>!String.IsEmpty(%s)</visible><onclick>RunScript(service.kodi.windows.bootstrap,addons_update,$INFO[%s])</onclick></item>'
                   % (slot(n, 'name'), slot(n, 'line'), slot(n, 'icon'), slot(n, 'id'), slot(n, 'state'), slot(n, 'id'), slot(n, 'id')) for n in range(1, SLOTS + 1))


RECENT_H, RECENT_TILE = 102, 66           # .wr of Recently updated: 34 and 22 px


def _recent_row(focused):
    x = PAD + RECENT_TILE + PAD
    out = ap.place(ap.row(LIST_W, RECENT_H, focused, RECENT), RECENT)
    return (out + ap.picture(PAD, (RECENT_H - RECENT_TILE) // 2, RECENT_TILE, '$VAR[Windows_Addon_Picture]') +
            p.label(x, 8, LIST_W - x - 120, 46, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(x, 53, LIST_W - x - 120, 40, 'Version $VAR[Windows_Addon_Version]$INFO[ListItem.Label2, \u00b7 ,]', ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>') +
            ap.chevron(LIST_W, RECENT_H))


def _slide(dy, cond, time=0):
    return '<animation effect="slide" start="0,0" end="0,%d" time="%d" condition="%s">Conditional</animation>' % (dy, time, cond)


def _cut():
    """The page's black with a round-cornered hole: laid over a scrolled list it gives the card round corners at both ends."""
    size, r = ap.sp.TEX, ap.sp.CARD_R
    return p.png(size, size, lambda x, y: (255, 255, 255, int(255 * (1 - p.coverage(x, y, size, size, r)))))


TEXTURES = {'st_cut.png': _cut}


def _list(ident, top, height, up, down, extra=''):
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">200</scrolltime>%s%s<onleft>%d</onleft><onright>%d</onright>%s'
            '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>' % (
                ident, M, top, LIST_W, height, up, down, ident, ident, extra, LIST_W, ROW_H, _row(ident, False), LIST_W, ROW_H, _row(ident, True)))


def _pill(ident, x, y, w, text, fill, ink, moves, click, visible, h=capsule.BT_H):
    return ('<control type="group"><visible>%s</visible>' % visible +
            capsule.button(ident, x, y, w, h, fill) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s<onclick>%s</onclick></control>' % (ident, x, y, w, h, moves, click) +
            capsule.words(x, y, w, h, text, ink) + '</control>')


def _search_box(ident, x, y, w, moves, click, visible):
    """Board 5 .sbox: a search field, not a button: 30 px tall, radius 10, the grey words after a magnifier; focused, the blue ring inside it (.sbox.focus)."""
    h, focus = capsule.BT_H, '<visible>Control.HasFocus(%d)</visible>' % ident
    return ('<control type="group"><visible>%s</visible>' % visible +
            p.surface(x, y, w, h, 'round_s.png', p.SURFACE, CARD_R) +
            p.surface(x, y, w, h, 'round_s.png', BLUE, CARD_R, focus) + p.surface(x + RING, y + RING, w - 2 * RING, h - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING, focus) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s<onclick>%s</onclick></control>' % (ident, x, y, w, h, moves, click) +
            p.icon(x + 18, y + (h - 64) // 2, 64, 'magnifying-glass.png', p.GREY) +
            p.label(x + 93, y, w - 120, h, 'Search repositories', capsule.BODY_FONT, p.GREY, 'left', '<scroll>false</scroll>') + '</control>')


def page():
    top = list_top()
    title = ''.join(ap.title(text, cond) for cond, text in TITLES)
    named = ' + '.join('![%s]' % cond for cond, _ in TITLES)
    title += ap.title('$INFO[Container.FolderName]', named)
    # header: Search repositories (board 5) or Check now (board 7)
    search = _search_box(SEARCH, M, LIST_TOP, LIST_W,
                   '<onup>%d</onup><ondown>50</ondown><onleft>%d</onleft><onright>%d</onright>' % (BACK, SEARCH, SEARCH),
                   'RunScript(service.kodi.windows.bootstrap,addons_repo_search)', HAS_SEARCH)
    # board 7 .wbts: Update all (white) and Check now, 150 x 28 px each. With nothing to update Update all is dimmed and cannot be reached.
    check = _pill(CHECK, M + 474, LIST_TOP, 450, 'Check now', 'FF2C2C2E', p.WHITE,
                  '<onup>%d</onup><ondown condition="%s">%d</ondown><ondown>%d</ondown><onleft condition="%s">%d</onleft><onleft>%d</onleft><onright>%d</onright>'
                  % (BACK, OVER(0), UPDATES, AUTO, ANY, ALL, CHECK, CHECK), 'UpdateAddonRepos', OUTDATED, h=capsule.WP_H)
    check += _pill(ALL, M, LIST_TOP, 450, 'Update all ($INFO[%s])' % UP % 'count', p.WHITE, 'FF000000',
                   '<onup>%d</onup><ondown condition="%s">%d</ondown><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (BACK, OVER(0), UPDATES, AUTO, ALL, CHECK),
                   'RunScript(service.kodi.windows.bootstrap,addons_update_all)', '%s + %s' % (OUTDATED, ANY), h=capsule.WP_H)
    check += ('<control type="group"><left>%d</left><top>%d</top><visible>%s + %s</visible><animation effect="fade" start="40" end="40" time="0" condition="true">Conditional</animation>%s%s</control>'
              % (M, LIST_TOP, OUTDATED, NO_UPDATES, capsule.pill(0, 0, 450, capsule.WP_H, 'FF2C2C2E'), capsule.words(0, 0, 450, capsule.WP_H, 'Update all', p.WHITE)))
    headings = ''.join(ap.heading(M, (LIST_TOP if cond == RUNNING else top - 54), LIST_W, text.upper(), '%s + !%s' % (cond, EMPTY)) for cond, text in HEADINGS)
    headings += ap.heading(M, UPDATES_TOP - 54, LIST_W, '$INFO[%s] UPDATES' % UP % 'count', '%s + %s + !%s' % (OUTDATED, ANY, ONE))
    headings += ap.heading(M, UPDATES_TOP - 54, LIST_W, '1 UPDATE', '%s + %s' % (OUTDATED, ONE))
    # Two views of Kodi's one list: 50 fills the page; 51 (picked when the window opens on addons://outdated/) is there for Kodi only. Automatic updates sits under our list 53 and
    # moves up under a shorter one, and Recently updated shows when it fits. A media window shows one view at a time.
    updates_h = ROW_H * SHOWN_UPDATES
    up50 = '<onup condition="%s">%d</onup><onup condition="!%s">%d</onup>' % (HAS_SEARCH, SEARCH, HAS_SEARCH, BACK)
    # Sir after beta 1, "its still not filling the page for video addons": an add-on list starts right under the title, as on board 5 screen 4 (.wl top 48 px).
    # Only a screen with something between the title and the list (Search repositories, a heading) moves it down, by a conditional slide (Kodi lists
    # cannot change their top): there the window shows view 52, the same list starting at `top` with its foot on the screen's. The window picks the view
    # when it opens, and the skin timers (timers()) switch it as Kodi moves between folders. If a timer does not run, 50 slides down to `top` instead.
    drop = '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (top - LIST_TOP, ABOVE)
    lst = (_list(50, LIST_TOP, H - LIST_TOP - 40, up50, '', drop) +
           # no heading over a repository's categories, and nothing but the heading over Running: their list moves up into the place
           _list(ABOVE_VIEW, top, H - top - 40, up50, '', _slide(-54, '[%s] + ![%s]' % (HAS_SEARCH, REPOS)) + _slide(LIST_TOP + 54 - top, RUNNING)) +
           # Kodi gives the page's focus to its list; it goes on to the first thing on the page, unless a script put it there (windows_updates.open_page)
           '<control type="list" id="%d"><left>0</left><top>0</top><width>1</width><height>1</height><orientation>vertical</orientation><scrolltime>0</scrolltime>'
           '<onfocus condition="%s + %s + %s">SetFocus(%d)</onfocus><onfocus condition="%s + %s + %s">SetFocus(%d)</onfocus><onup>%d</onup><ondown>%d</ondown>'
           '<itemlayout width="1" height="1" /><focusedlayout width="1" height="1" /></control>' % (UPDATES_VIEW, OUTDATED, FREE, ANY, ALL, OUTDATED, FREE, NO_UPDATES, CHECK, CHECK, CHECK) +
           '<control type="group"><visible>%s</visible>' % OUTDATED +
           '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><bottom>%d</bottom><orientation>vertical</orientation>'
           '<scrolltime tween="cubic" easing="out">200</scrolltime><pagecontrol>%d</pagecontrol><onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>'
           '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout><content>%s</content></control></control>'
           % (UPDATES, M, UPDATES_TOP, LIST_W, LIST_FOOT, UPDATES_BAR, ANY, ALL, CHECK, AUTO, UPDATES, UPDATES, LIST_W, ROW_H, _update_row(False), LIST_W, ROW_H, _update_row(True), _update_items()))
    # board 7: Automatic updates and Recently updated under the updates
    foot = UPDATES_TOP + updates_h
    ay, ah = foot + 18, 102
    tex = lambda tag, colour: '<%s colordiffuse="%s">%swhite.png</%s>' % (tag, colour, p.MEDIA, tag)
    # under the last whole row
    tall = foot + ROW_H
    updates_foot = ('<control type="group"><visible>%s</visible>' % OUTDATED + p.image(0, foot, W, H - foot, p.MEDIA + 'white.png', p.BG, '<visible>%s</visible>' % TALL[1:]) +
                    p.image(0, tall, W, H - tall, p.MEDIA + 'white.png', p.BG, '<visible>%s</visible>' % TALL) +
                    p.surface(M, UPDATES_TOP, LIST_W, updates_h, 'st_cut.png', p.BG, ap.sp.CARD_R, '<visible>%s</visible>' % MORE_WIDE) +
                    p.surface(M, UPDATES_TOP, LIST_W, updates_h + ROW_H, 'st_cut.png', p.BG, ap.sp.CARD_R, '<visible>%s</visible>' % MORE_TALL) +
                    '<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height>%s%s%s<textureslidernib /><textureslidernibfocus />'
                    '<orientation>vertical</orientation><showonepage>false</showonepage><onleft>%d</onleft><onright>%d</onright><visible>%s</visible>'
                    '<animation effect="zoom" start="100,100" end="100,%d" center="0,%d" time="0" condition="%s">Conditional</animation></control></control>'
                    % (UPDATES_BAR, M + LIST_W + 22, UPDATES_TOP, updates_h, tex('texturesliderbackground', 'FF2C2C2E'), tex('texturesliderbar', 'FF8E8E93'),
                       tex('texturesliderbarfocus', 'FF8E8E93'), UPDATES, UPDATES, MORE,
                       100 * (updates_h + ROW_H) // updates_h, UPDATES_TOP, TALL))
    ry = ay + ah + 72                                  # .hd with its 6 px
    here = 'Control.HasFocus(%d)' % AUTO
    empty_h, empty_y = 210, LIST_TOP + capsule.WP_H + 12
    updates_more = ('<control type="group">%s%s<visible>%s</visible>' % (''.join(_slide((n - SHOWN_UPDATES) * ROW_H, ROWS(n)) for n in range(1, SHOWN_UPDATES)) + _slide(ROW_H, '%s + %s' % (TALL, OVER(SHOWN_UPDATES))), _slide(empty_y + empty_h + 24 - ay, ROWS(0)), OUTDATED) +
                    ap.card(M, ay, LIST_W, ah) + ap.ring('only', M, ay, LIST_W, ah, here) +
                    '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
                    '<onup condition="%s">%d</onup><onup>%d</onup><ondown condition="%s">%d</ondown><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>'
                    '<onclick>RunScript(service.kodi.windows.bootstrap,addons_auto)</onclick></control>' % (AUTO, M, ay, LIST_W, ah, OVER(0), UPDATES, CHECK, HAS_RECENT, RECENT, LINK, AUTO, AUTO) +
                    p.label(M + PAD, ay, 600, ah, '[B]Automatic updates[/B]', capsule.NAME_FONT, p.WHITE, 'left') +
                    p.label(M + LIST_W - ap.STATE_RIGHT - 700, ay, 700, ah, '$INFO[Window(Home).Property(kw.addons.auto)]', ap.SUB_FONT, p.GREY, 'right') +
                    '<control type="group"><left>%d</left>%s</control>' % (M, ap.chevron(LIST_W, ah, y=ay)) +
                    '<control type="group"><visible>%s</visible>' % FITS + ap.heading(M, ry - 54, LIST_W, 'RECENTLY UPDATED', 'Integer.IsGreater(Container(%d).NumItems,0)' % RECENT) +
                    '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
                    '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><content>addons://recently_updated/</content>'
                    '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
                    % (RECENT, M, ry, LIST_W, 2 * RECENT_H, AUTO, LINK, RECENT, RECENT, LIST_W, RECENT_H, _recent_row(False), LIST_W, RECENT_H, _recent_row(True)) + '</control></control>')
    up_to_date = ('<control type="group"><visible>%s + %s</visible>' % (OUTDATED, NONE) + ap.card(M, empty_y, LIST_W, empty_h) +
                  p.label(M, empty_y + 54, LIST_W, 54, '[B]Everything is up to date[/B]', capsule.NAME_FONT, p.WHITE, 'center') +
                  p.label(M, empty_y + 112, LIST_W, 44, 'Check now looks again.', ap.SUB_FONT, p.GREY, 'center') + '</control>')
    # board addon-windows-06 screen 5: the quiet line at the foot; and the approved circle while Update all works in pages nobody sees
    lh, on_link = 60, 'Control.HasFocus(%d)' % LINK
    fixed = len(ap.bootstrap('addons_data').INTEGRATED)
    link = ('<control type="group"><left>%d</left><bottom>21</bottom><width>%d</width><height>%d</height><visible>%s</visible>' % (M, LIST_W, lh, OUTDATED) +
            p.surface(0, 0, LIST_W, lh, 'round_s.png', BLUE, CARD_R, '<visible>%s</visible>' % on_link) +
            p.surface(RING, RING, LIST_W - 2 * RING, lh - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING, '<visible>%s</visible>' % on_link) +
            '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><onclick>RunScript(service.kodi.windows.bootstrap,preintegrated)</onclick></control>'
            % (LINK, LIST_W, lh, HAS_RECENT, RECENT, AUTO, LINK, LINK, LINK) +
            p.label(PAD, 0, LIST_W - 200, lh, '%d add-ons update with Kodi Reimagined' % fixed, ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>') +
            '<control type="group"><visible>String.IsEmpty(Window(Home).Property(kw.tv.state))</visible>%s</control></control>' % ap.chevron(LIST_W, lh))      # the TV button (tvpill.py) stands there while a film plays on the TV
    # A page that comes with the app is opened from Kodi's list too (preintegrated.py), which stays unseen behind black
    veil = ('<control type="group"><visible>%s</visible>%s%s</control>'
            % ('[%s + %s] | !String.IsEmpty(Window(Home).Property(kw.kept.open))' % (OUTDATED, QUIET), p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG, '<visible>![%s + %s]</visible>' % (OUTDATED, QUIET)),
               p.image((W - 96) // 2, (H - 96) // 2, 96, 96, p.MEDIA + 'ring.png', p.WHITE,
                       '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation>')))
    # board 8 screen 5: never a blank page
    empties = ''
    for i, (cond, line, grey, button, action) in enumerate(EMPTIES):
        empties += ('<control type="group"><visible>[%s] + %s</visible>' % (cond, EMPTY) +
                    p.label(M, 336, LIST_W, 62, '[B]%s[/B]' % line, ap.EMPTY_FONT, p.WHITE, 'center') +
                    p.label(M, 412, LIST_W, 50, grey, capsule.BODY_FONT, p.GREY, 'center') + '</control>' +
                    _pill(EMPTY_BUTTON + i, (W - 600) // 2, 506, 600, button, p.WHITE, 'FF000000',      # board 8 .empty .bt: 200 px wide
                          '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (BACK, EMPTY_BUTTON + i, EMPTY_BUTTON + i, EMPTY_BUTTON + i),
                          action, '[%s] + %s' % (cond, EMPTY)))
    # .note: right under the last repository; with more of them than fit the note is left out
    footer = ''.join(p.label(M + PAD, top + n * ROW_H + 24, LIST_W - PAD, 44, 'To add another repository, use Install from zip file.', ap.SUB_FONT, p.GREY, 'left',
                             '<visible>%s + %s</visible>' % (REPOS, COUNT(n))) for n in range(1, 6))
    # Back: down to the header button, the list, or the empty page's button
    down = ''.join('<ondown condition="[%s] + %s">%d</ondown>' % (cond, EMPTY, EMPTY_BUTTON + i) for i, (cond, *_x) in enumerate(EMPTIES))
    down += '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown><ondown>50</ondown>' % (HAS_SEARCH, SEARCH, OUTDATED, CHECK)
    back = ap.back(down, BACK, '<onclick>Action(Back)</onclick>')
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + lst + updates_foot + updates_more + empties + footer +
            up_to_date + headings + search + check + link + back + title + veil)
    root = ET.fromstring('<window><defaultcontrol always="true">50</defaultcontrol><views>50,%d,%d</views>'
                         '<onload condition="%s">Container.SetViewMode(%d)</onload><onload condition="%s">Container.SetViewMode(%d)</onload>'
                         '<onload condition="![%s] + ![%s]">Container.SetViewMode(50)</onload>'
                         '<onload condition="%s">RunScript(service.kodi.windows.bootstrap,addons_auto,label)</onload>'
                         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>'
                         % (UPDATES_VIEW, ABOVE_VIEW, OUTDATED, UPDATES_VIEW, UNDER_HEADINGS, ABOVE_VIEW, OUTDATED, UNDER_HEADINGS, OUTDATED, body))
    return '<?xml version="1.0" encoding="UTF-8"?>\n%s\n' % MARKER + ET.tostring(root, encoding='unicode') + '\n'


def timers():
    """Skin timers (Kodi 20+, the skin's Timers.xml) that keep the store on the right view as Kodi moves between folders without reopening the
    window: 52 under a search field or heading, 50 everywhere else. Each fires once when its view is wrong and stops when it is right."""
    store = 'Window.IsActive(addonbrowser) + !%s' % OUTDATED
    pairs = (('kr_store_list_under_headings', '%s + [%s] + Control.IsVisible(50)' % (store, UNDER_HEADINGS), ABOVE_VIEW),
             ('kr_store_list_under_title', '%s + ![%s] + Control.IsVisible(%d)' % (store, UNDER_HEADINGS, ABOVE_VIEW), 50))
    return ''.join('<timer><name>%s</name><description>Kodi Reimagined store: list view</description><start reset="true">%s</start>'
                   '<stop>!%s</stop><onstart>Container.SetViewMode(%d)</onstart></timer>' % (name, cond, cond.join(('[', ']')), view)
                   for name, cond, view in pairs)


def merge_timers(existing):
    """The skin's Timers.xml text with this module's timers in it (replacing an earlier copy of them); other timers are kept as written."""
    begin, end = '<!-- kr store timers -->', '<!-- /kr store timers -->'
    ours = timers()
    if not existing or '<timers' not in existing:
        return '<?xml version="1.0" encoding="UTF-8"?>\n<timers>%s%s%s</timers>\n' % (begin, ours, end)
    if begin in existing and end in existing:
        head, rest = existing.split(begin, 1)
        existing = head + rest.split(end, 1)[1]
    at = existing.rindex('</timers>')
    return existing[:at] + begin + ours + end + existing[at:]


def install(skin):
    changed = ap.install_pictures(skin)
    for name, draw in TEXTURES.items():
        media, data = Path(skin) / 'extras/portrait' / name, draw()
        if not media.is_file() or media.read_bytes() != data:
            media.parent.mkdir(parents=True, exist_ok=True)
            media.write_bytes(data)
            changed.append(name)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if not (target.is_file() and target.read_text(encoding='utf-8') == text):
        target.write_text(text, encoding='utf-8')
        changed.append(NAME)
    clock = Path(skin) / '1080i' / TIMERS
    old = clock.read_text(encoding='utf-8') if clock.is_file() else ''
    new = merge_timers(old)
    if new != old:
        clock.write_text(new, encoding='utf-8')
        changed.append(TIMERS)
    return changed
