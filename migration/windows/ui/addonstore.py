"""Windows-only Add-ons browser (1080i/AddonBrowser.xml) for Version 1.2 Set 1: board 5 (install from repository), the lists of board 7 (Available updates)
and board 8 (Running, list states, empty lists). 40 Design/Boards/v1.2/addons-05-install-repo-mockups.html, addons-07-updates-mockups.html and
addons-08-states-mockups.html, approved by the owner 2026-12-22. Replaces the 1.1 drawing (addonbrowser.py), which windows_apply_ui.py still installs first.

Kodi's own window does the work, so every repository, category and add-on is Kodi's answer: list 50 shows whatever addons:// folder is open.
  addons://repos/              "Install from repository": Search repositories, REPOSITORIES ON THIS PC, a footer pointing at Install from zip file.
  addons://repos/<repo>/       the repository's categories (Kodi's names); Search repositories stays at the top.
  addons://repos/<repo>/<type> its add-ons: own logo, name, "creator · Version", Installed (green) / Update / Install / Installing on the right.
  addons://outdated/           "Available updates": Check now (UpdateAddonRepos), the updates, Automatic updates, RECENTLY UPDATED (a second list on
                               addons://recently_updated/). Kodi's own "Update all" item is the list's first row: it lies hidden under the header and the white
                               Update all pill shows it (see HAS_ALL).
  addons://running/            "Running": WORKING IN THE BACKGROUND, each with its type and Running in green.
Off add-ons are dimmed with Off; an empty folder gets the board 8 line and one button.

Arrows: Up from the first row reaches the header button (Search repositories / Check now / the empty page's button) or Back; Up from those reaches Back.
Back goes up one folder; at the folder the page was opened on (ActivateWindow ...,return) it returns to the Add-ons home.

Not as on the boards (Kodi gives no way): the category page is one card without per-category counts; an update row shows the new version only
(Kodi lists no installed -> new pair here) and has no separate Update button, pressing it opens the add-on page with Update; Installing shows Kodi's
own progress text, not a bar. Opening an add-on, Update all and the install itself are Kodi's.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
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

# Kodi puts its "Update all" item first when more than one add-on can update. It has to stay in the list (only the list can press it), so list 51 moves up by one row
# while it is there: the row, drawn as nothing, lies under the header's cover, and the pill in the header is drawn as pressed-ready while that row has the focus.
HAS_ALL = 'String.IsEqual(Container(%d).ListItemAbsolute(0).FolderPath,addons://update_all/)' % UPDATES_VIEW
ON_ALL = '[Control.HasFocus(%d) + String.IsEqual(Container(%d).ListItem.FolderPath,addons://update_all/)]' % (UPDATES_VIEW, UPDATES_VIEW)
COUNT = lambda n: 'Integer.IsEqual(Container.NumItems,%d)' % n
ROWS = lambda n: '[[%s + !%s] | [%s + %s]]' % (COUNT(n), HAS_ALL, COUNT(n + 1), HAS_ALL)      # n updates to show, without Kodi's own item
ONE = ROWS(1)
# Sir, beta 3: three of eleven updates were shown and nothing said there were more. The list fills the page down to Automatic updates at its foot: five whole rows,
# and six on the taller 16:10 and 3:2 screens (screenshape.py).
SHOWN_UPDATES = 5
TALL = '!String.IsEqual(Skin.AspectRatio,16:9)'
LIST_FOOT = 12                                                               # from the page's foot: six items of Kodi's on 16:9 and seven on the taller screens, whole rows on all
RECENT_FITS = 2                                                               # Recently updated only shows under this many updates (or none)
UPDATES_TOP = 300
UPDATES_BAR = 61
OVER = lambda n: 'Integer.IsGreater(Container.NumItems,%d) + %s' % (n + 1, HAS_ALL)                      # more than n updates
MORE_WIDE, MORE_TALL = '[%s + %s]' % (TALL[1:], OVER(SHOWN_UPDATES)), '[%s + %s]' % (TALL, OVER(SHOWN_UPDATES + 1))
MORE = '[%s | %s]' % (MORE_WIDE, MORE_TALL)
# Kodi lets the focus walk up to the list's first place before it scrolls, and that place lies under the header's cover. While the focus is there on a real
# add-on, the list comes down by one row and shows it.
AT_TOP = '[Control.HasFocus(%d) + Container(%d).Position(0) + !String.IsEqual(Container(%d).ListItem.FolderPath,addons://update_all/)]' % ((UPDATES_VIEW,) * 3)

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
    """One row of list `ident` (50, 51 or 52: the same folder)."""
    ty = (ROW_H - TILE) // 2
    dim = '<animation effect="fade" start="100" end="40" time="0" condition="%s">Conditional</animation>' % OFF
    words = lambda y, h, text, font, ink, cond, moves=False: p.label(TEXT_X, y, LIST_W - TEXT_X - 460, h, text, font, ink, 'left', '<scroll>%s</scroll><visible>%s</visible>'
                                                                     % ('true' if moves else 'false', cond))
    first = 'Integer.IsEqual(ListItem.CurrentItem,1)'
    ends = ''
    if ident == UPDATES_VIEW:
        first = '%s | [Integer.IsEqual(ListItem.CurrentItem,2) + %s]' % (first, HAS_ALL)
        if focused:                              # the ring follows the round corners of the card's visible ends (the other rows are cut by CUT)
            first += ' | [%s + [Container(%d).Position(0) | Container(%d).Position(1)]]' % (MORE, ident, ident)
            ends = '[%s + Container(%d).Position(%d)] | [%s + Container(%d).Position(%d)]' % (MORE_WIDE, ident, SHOWN_UPDATES, MORE_TALL, ident, SHOWN_UPDATES + 1)
    out = '<control type="group"><visible>!%s</visible><visible>!%s</visible>' % (HIDDEN, UPDATE_ALL)
    out += ap.place(ap.row(LIST_W, ROW_H, focused, ident), ident, first, ends)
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
            ap.puzzle(PAD, ty, TILE, 'ListItem.Icon') +
            p.image(PAD, ty, TILE, TILE, '$INFO[ListItem.Icon]', p.WHITE, '<visible>%s</visible>' % ap.has_art('ListItem.Icon'), '>keep', diffuse=p.MEDIA + 'tile_mask.png') + '</control>' +
            words(20, 48, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, IS_ADDON, focused) +
            p.label(PAD, 0, LIST_W - 460, ROW_H, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % NOT_ADDON) +
            words(68, 42, '$INFO[ListItem.AddonSummary,, \u00b7 ]Version $INFO[ListItem.AddonVersion]', ap.SUB_FONT, p.GREY, '%s + %s' % (IS_ADDON, REPOS)) +
            words(68, 42, '$INFO[ListItem.AddonType]', ap.SUB_FONT, p.GREY, '%s + %s' % (IS_ADDON, RUNNING)) +
            words(68, 42, '$INFO[ListItem.AddonCreator,, \u00b7 ]Version $INFO[ListItem.AddonVersion]', ap.SUB_FONT, p.GREY, '%s + ![%s] + ![%s]' % (IS_ADDON, REPOS, RUNNING)) +
            _state('Running', GREEN, '%s + %s' % (RUNNING, IS_ADDON)) +
            _state('Installing $INFO[ListItem.Label2]', p.GREY, DOWNLOADING) +
            _state('Off', p.GREY, '%s + !%s + !%s + ![%s]' % (OFF, HAS_UPDATE, DOWNLOADING, RUNNING)) +
            _state('Installed', GREEN, '%s + %s + ![%s] + !%s + !%s + ![%s] + ![%s]' % (IN_REPOS, INSTALLED, OFF, HAS_UPDATE, DOWNLOADING, RUNNING, REPOS)) +
            '</control>' + pill)
    return out + ap.chevron(LIST_W, ROW_H) + '</control>'


RECENT_H, RECENT_TILE = 102, 66           # .wr of Recently updated: 34 and 22 px


def _recent_row(focused):
    x = PAD + RECENT_TILE + PAD
    out = ap.place(ap.row(LIST_W, RECENT_H, focused, RECENT), RECENT)
    return (out + p.image(PAD, (RECENT_H - RECENT_TILE) // 2, RECENT_TILE, RECENT_TILE, '$INFO[ListItem.Icon]', p.WHITE, '<visible>%s</visible>' % ap.has_art('ListItem.Icon'), '>keep',
                          diffuse=p.MEDIA + 'tile_mask.png') + ap.puzzle(PAD, (RECENT_H - RECENT_TILE) // 2, RECENT_TILE, 'ListItem.Icon') +
            p.label(x, 8, LIST_W - x - 120, 46, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(x, 53, LIST_W - x - 120, 40, 'Version $INFO[ListItem.AddonVersion]$INFO[ListItem.Label2, \u00b7 ,]', ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>') +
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
    # board 7 .wbts: Update all (white) and Check now, 150 x 28 px each. Without Update all's row the pill is dimmed and cannot be reached.
    check = _pill(CHECK, M + 474, LIST_TOP, 450, 'Check now', 'FF2C2C2E', p.WHITE,
                  '<onup>%d</onup><ondown condition="!%s">%d</ondown><ondown condition="%s">%d</ondown><onleft condition="%s">%d</onleft><onleft>%d</onleft><onright>%d</onright>'
                  % (BACK, EMPTY, UPDATES_VIEW, EMPTY, AUTO, HAS_ALL, ALL, CHECK, CHECK), 'UpdateAddonRepos', OUTDATED, h=capsule.WP_H)
    blue = '<visible>[%s | Control.HasFocus(%d)] + %s</visible>' % (ON_ALL, ALL, HAS_ALL)
    gap = capsule.GAP
    check += ('<control type="group"><visible>%s</visible>' % OUTDATED +
              capsule.pill(M - 2 * gap, LIST_TOP - 2 * gap, 450 + 4 * gap, capsule.WP_H + 4 * gap, BLUE, blue) +
              capsule.pill(M - gap, LIST_TOP - gap, 450 + 2 * gap, capsule.WP_H + 2 * gap, p.BG, blue) +
              capsule.pill(M, LIST_TOP, 450, capsule.WP_H, p.WHITE, '<visible>%s</visible>' % HAS_ALL) +
              capsule.words(M, LIST_TOP, 450, capsule.WP_H, 'Update all ($INFO[System.AddonUpdateCount])', 'FF000000', '<visible>%s</visible>' % HAS_ALL) +
              '<control type="group"><left>%d</left><top>%d</top><visible>!%s</visible><animation effect="fade" start="40" end="40" time="0" condition="true">Conditional</animation>%s%s</control>'
              % (M, LIST_TOP, HAS_ALL, capsule.pill(0, 0, 450, capsule.WP_H, 'FF2C2C2E'), capsule.words(0, 0, 450, capsule.WP_H, 'Update all', p.WHITE)) +
              '<control type="button" id="%d"><left>%d</left><top>%d</top><width>450</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
              '<visible>%s</visible><onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>'
              '<onclick>SetFocus(%d,0,absolute)</onclick><onclick>Action(Select)</onclick></control></control>'
              % (ALL, M, LIST_TOP, capsule.WP_H, HAS_ALL, BACK, UPDATES_VIEW, ALL, CHECK, UPDATES_VIEW))
    headings = ''.join(ap.heading(M, (LIST_TOP if cond == RUNNING else top - 54), LIST_W, text.upper(), '%s + !%s' % (cond, EMPTY)) for cond, text in HEADINGS)
    headings += ap.heading(M, UPDATES_TOP - 54, LIST_W, '$INFO[System.AddonUpdateCount] UPDATES', '%s + !%s + !%s' % (OUTDATED, EMPTY, ONE))
    headings += ap.heading(M, UPDATES_TOP - 54, LIST_W, '1 UPDATE', '%s + %s' % (OUTDATED, ONE))
    # Two views of Kodi's one list: 50 fills the page; 51 (the Updates page, picked when the window opens on addons://outdated/) shows five rows with
    # Automatic updates under it at the foot of the page; it moves up under a shorter one, and Recently updated shows when it fits. Kodi lists cannot change height, and a media window shows one view at a time.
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
           _list(UPDATES_VIEW, UPDATES_TOP, updates_h + ROW_H, '<onup condition="%s">%d</onup><onup>%d</onup>' % (HAS_ALL, BACK, CHECK), '<ondown>%d</ondown>' % AUTO,
                 '<pagecontrol>%d</pagecontrol>' % UPDATES_BAR + _slide(-ROW_H, '%s + !%s' % (HAS_ALL, AT_TOP), 120))
           .replace('<height>%d</height><orientation>' % (updates_h + ROW_H), '<bottom>%d</bottom><orientation>' % LIST_FOOT, 1)
           .replace('<onright>%d</onright>' % UPDATES_VIEW, '<onright condition="%s">%d</onright><onright>%d</onright>' % (ON_ALL, CHECK, UPDATES_VIEW)))
    # board 7: Automatic updates and Recently updated under the updates
    foot = UPDATES_TOP + updates_h
    ay, ah = foot + 18, 102
    fits = '[%s]' % ' | '.join([EMPTY] + [ROWS(n) for n in range(1, RECENT_FITS + 1)] + ['[%s + %s]' % (TALL, ROWS(RECENT_FITS + 1))])
    tex = lambda tag, colour: '<%s colordiffuse="%s">%swhite.png</%s>' % (tag, colour, p.MEDIA, tag)
    # under the fifth row: the list is one row taller, for Kodi's own item under the header
    tall = foot + ROW_H
    updates_foot = ('<control type="group"><visible>%s</visible>' % OUTDATED + p.image(0, foot, W, H - foot, p.MEDIA + 'white.png', p.BG, '<visible>%s</visible>' % TALL[1:]) +
                    p.image(0, tall, W, H - tall, p.MEDIA + 'white.png', p.BG, '<visible>%s</visible>' % TALL) +
                    p.surface(M, UPDATES_TOP, LIST_W, updates_h, 'st_cut.png', p.BG, ap.sp.CARD_R, '<visible>%s</visible>' % MORE_WIDE) +
                    p.surface(M, UPDATES_TOP, LIST_W, updates_h + ROW_H, 'st_cut.png', p.BG, ap.sp.CARD_R, '<visible>%s</visible>' % MORE_TALL) +
                    '<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height>%s%s%s<textureslidernib /><textureslidernibfocus />'
                    '<orientation>vertical</orientation><showonepage>false</showonepage><onleft>%d</onleft><onright>%d</onright><visible>%s</visible>'
                    '<animation effect="zoom" start="100,100" end="100,%d" center="0,%d" time="0" condition="%s">Conditional</animation></control></control>'
                    % (UPDATES_BAR, M + LIST_W + 22, UPDATES_TOP, updates_h, tex('texturesliderbackground', 'FF2C2C2E'), tex('texturesliderbar', 'FF8E8E93'),
                       tex('texturesliderbarfocus', 'FF8E8E93'), UPDATES_VIEW, UPDATES_VIEW, MORE,
                       100 * (updates_h + ROW_H) // updates_h, UPDATES_TOP, TALL))
    ry = ay + ah + 72                                  # .hd with its 6 px
    here = 'Control.HasFocus(%d)' % AUTO
    empty_h, empty_y = 210, LIST_TOP + capsule.WP_H + 12
    updates_more = ('<control type="group">%s%s<visible>%s</visible>' % (''.join(_slide((n - SHOWN_UPDATES) * ROW_H, ROWS(n)) for n in range(1, SHOWN_UPDATES)) + _slide(ROW_H, '%s + %s' % (TALL, OVER(SHOWN_UPDATES))), _slide(empty_y + empty_h + 24 - ay, EMPTY), OUTDATED) +
                    ap.card(M, ay, LIST_W, ah) + ap.ring('only', M, ay, LIST_W, ah, here) +
                    '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
                    '<onup condition="!%s">%d</onup><onup condition="%s">%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>'
                    '<onclick>RunScript(service.kodi.windows.bootstrap,addons_auto)</onclick></control>' % (AUTO, M, ay, LIST_W, ah, EMPTY, UPDATES_VIEW, EMPTY, CHECK, RECENT, AUTO, AUTO) +
                    p.label(M + PAD, ay, 600, ah, '[B]Automatic updates[/B]', capsule.NAME_FONT, p.WHITE, 'left') +
                    p.label(M + LIST_W - ap.STATE_RIGHT - 700, ay, 700, ah, '$INFO[Window(Home).Property(kw.addons.auto)]', ap.SUB_FONT, p.GREY, 'right') +
                    '<control type="group"><left>%d</left>%s</control>' % (M, ap.chevron(LIST_W, ah, y=ay)) +
                    '<control type="group"><visible>%s</visible>' % fits + ap.heading(M, ry - 54, LIST_W, 'RECENTLY UPDATED', 'Integer.IsGreater(Container(%d).NumItems,0)' % RECENT) +
                    '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
                    '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright><content>addons://recently_updated/</content>'
                    '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
                    % (RECENT, M, ry, LIST_W, 2 * RECENT_H, AUTO, RECENT, RECENT, LIST_W, RECENT_H, _recent_row(False), LIST_W, RECENT_H, _recent_row(True)) + '</control></control>')
    up_to_date = ('<control type="group"><visible>%s + %s</visible>' % (OUTDATED, EMPTY) + ap.card(M, empty_y, LIST_W, empty_h) +
                  p.label(M, empty_y + 54, LIST_W, 54, '[B]Everything is up to date[/B]', capsule.NAME_FONT, p.WHITE, 'center') +
                  p.label(M, empty_y + 112, LIST_W, 44, 'Check now looks again.', ap.SUB_FONT, p.GREY, 'center') + '</control>')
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
            p.image(0, 0, W, UPDATES_TOP, p.MEDIA + 'white.png', p.BG, '<visible>%s</visible>' % OUTDATED) + up_to_date + headings + search + check + back + title)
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
    changed = []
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
