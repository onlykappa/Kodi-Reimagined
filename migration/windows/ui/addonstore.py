"""Windows-only Add-ons browser (1080i/AddonBrowser.xml) for Version 1.2 Set 1: board 5 (install from repository), the lists of board 7 (Available updates)
and board 8 (Running, list states, empty lists). 40 Design/Boards/v1.2/addons-05-install-repo-mockups.html, addons-07-updates-mockups.html and
addons-08-states-mockups.html, approved by the owner 2026-12-22. Replaces the 1.1 drawing (addonbrowser.py), which windows_apply_ui.py still installs first.

Kodi's own window does the work, so every repository, category and add-on is Kodi's answer: list 50 shows whatever addons:// folder is open.
  addons://repos/              "Install from repository": Search repositories, REPOSITORIES ON THIS PC, a footer pointing at Install from zip file.
  addons://repos/<repo>/       the repository's categories (Kodi's names); Search repositories stays at the top.
  addons://repos/<repo>/<type> its add-ons: own logo, name, "creator · Version", Installed (green) / Update / Install / Installing on the right.
  addons://outdated/           "Available updates": Check now (UpdateAddonRepos), the updates, Automatic updates, RECENTLY UPDATED (a second list on
                               addons://recently_updated/). Kodi's own "Update all" item is the first row, drawn as the board's blue action.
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

TITLES = ((REPOS, 'Install from repository'), (OUTDATED, 'Available updates'), (RUNNING, 'Running'))
HEADINGS = ((REPOS, 'Repositories on this PC'), (RUNNING, 'Working in the background'))
EMPTIES = (  # (when, line, grey line, button, action) board 8 screen 5
    (RUNNING, 'Nothing is running', 'Add-ons that work in the background show up here.', 'Go to My add-ons', WIN % 'addons_list'),
    (REPOS, 'No repositories yet', 'Add one with Install from zip file.', 'Install from zip file', 'RunScript(service.kodi.windows.bootstrap,addons_zip)'),
    ('[%s] + ![%s]' % (IN_REPOS, REPOS), 'No add-ons here yet', 'This repository has none of this kind.', 'Back', 'Action(Back)'),
)


def list_top():
    return 270


def _state(text, colour, cond):
    return p.label(LIST_W - PAD - 30 - 20 - 300, 0, 300, ROW_H, '[B]%s[/B]' % text, 'wd_button', colour, 'right', '<scroll>false</scroll><visible>%s</visible>' % cond)


def _row(focused):
    """One row of list 50. Focused: the board's blue ring and lighter fill."""
    sub_addon = ('$INFO[ListItem.AddonCreator,, · ]Version $INFO[ListItem.AddonVersion]')
    sub_repo = '$INFO[ListItem.AddonSummary,, · ]Version $INFO[ListItem.AddonVersion]'
    sub_running = '$INFO[ListItem.AddonType]'
    ty = (ROW_H - TILE) // 2
    dim = '<animation effect="fade" start="100" end="40" time="0" condition="%s">Conditional</animation>' % OFF
    out = '<control type="group"><visible>!%s</visible>' % HIDDEN
    if focused:
        out += (p.surface(0, 0, LIST_W, ROW_H, 'round_s.png', BLUE, CARD_R) +
                p.surface(RING, RING, LIST_W - 2 * RING, ROW_H - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING))
    else:
        out += (p.image(0, 0, LIST_W, ROW_H, p.MEDIA + 'white.png', p.SURFACE) +
                p.image(TEXT_X, 0, LIST_W - TEXT_X - 28, 2, p.MEDIA + 'white.png', p.SEP))
    # Kodi's Update all item: a blue action row
    out += ('<control type="group"><visible>%s</visible>' % UPDATE_ALL +
            p.surface(PAD, ty, TILE, TILE, 'tile84.png', BLUE, 21) + p.icon(PAD + 18, ty + 18, TILE - 36, 'arrows-rotate.png', p.WHITE) +
            p.label(TEXT_X, 0, LIST_W - TEXT_X - 200, ROW_H, '[B]Update all ($INFO[System.AddonUpdateCount])[/B]', 'wd_action', p.ACCENT, 'left', '<scroll>false</scroll>') +
            '</control>')
    out += ('<control type="group"><visible>!%s</visible>%s' % (UPDATE_ALL, dim) +
            p.surface(PAD, ty, TILE, TILE, 'tile84.png', 'FF3A3A3C', 21) +
            p.image(PAD, ty, TILE, TILE, '$INFO[ListItem.Icon]', p.WHITE, '', '>keep', diffuse=p.MEDIA + 'tile_mask.png') +
            p.label(TEXT_X, 22, LIST_W - TEXT_X - 400, 48, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left',
                    '<scroll>%s</scroll><visible>%s</visible>' % ('true' if focused else 'false', IS_ADDON)) +
            p.label(TEXT_X, 0, LIST_W - TEXT_X - 400, ROW_H, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left',
                    '<scroll>false</scroll><visible>%s</visible>' % NOT_ADDON) +
            p.label(TEXT_X, 72, LIST_W - TEXT_X - 400, 40, sub_repo, capsule.BODY_FONT, p.GREY, 'left', '<scroll>false</scroll><visible>%s + %s</visible>' % (IS_ADDON, REPOS)) +
            p.label(TEXT_X, 72, LIST_W - TEXT_X - 400, 40, sub_running, capsule.BODY_FONT, p.GREY, 'left', '<scroll>false</scroll><visible>%s + %s</visible>' % (IS_ADDON, RUNNING)) +
            p.label(TEXT_X, 72, LIST_W - TEXT_X - 400, 40, sub_addon, capsule.BODY_FONT, p.GREY, 'left',
                    '<scroll>false</scroll><visible>%s + ![%s] + ![%s]</visible>' % (IS_ADDON, REPOS, RUNNING)) +
            _state('Running', GREEN, '%s + %s' % (RUNNING, IS_ADDON)) +
            _state('Installing $INFO[ListItem.Label2]', p.ACCENT, DOWNLOADING) +
            _state('Update', p.ACCENT, '%s + !%s + ![%s]' % (HAS_UPDATE, DOWNLOADING, RUNNING)) +
            _state('Off', p.GREY, '%s + !%s + !%s + ![%s]' % (OFF, HAS_UPDATE, DOWNLOADING, RUNNING)) +
            _state('Installed', GREEN, '%s + %s + ![%s] + !%s + !%s + ![%s] + ![%s]' % (IN_REPOS, INSTALLED, OFF, HAS_UPDATE, DOWNLOADING, RUNNING, REPOS)) +
            '</control>')
    out += p.icon(LIST_W - PAD - 30, (ROW_H - 30) // 2, 30, 'chevron-right.png', p.GREY)
    return out + '</control>'


def _recent_row(focused):
    out = (p.image(0, 0, LIST_W, 104, p.MEDIA + 'white.png', FOCUS_FILL if focused else p.SURFACE) +
           p.image(TEXT_X, 0, LIST_W - TEXT_X - 28, 2, p.MEDIA + 'white.png', p.SEP))
    ty = (104 - 64) // 2
    return (out + p.image(PAD + 10, ty, 64, 64, '$INFO[ListItem.Icon]', p.WHITE, '', '>keep', diffuse=p.MEDIA + 'tile_mask.png') +
            p.label(TEXT_X, 0, 700, 104, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(TEXT_X + 700, 0, LIST_W - TEXT_X - 700 - PAD, 104, 'Version $INFO[ListItem.AddonVersion]$INFO[ListItem.Label2, · ,]', capsule.BODY_FONT, p.GREY, 'right',
                    '<scroll>false</scroll>'))


def _list(ident, top, height, up, down, extra=''):
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">200</scrolltime>%s%s<onleft>%d</onleft><onright>%d</onright>%s'
            '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>' % (
                ident, M, top, LIST_W, height, up, down, ident, ident, extra, LIST_W, ROW_H, _row(False), LIST_W, ROW_H, _row(True)))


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
            p.icon(x + 33, y + (h - 36) // 2, 36, 'magnifying-glass.png', p.GREY) +
            p.label(x + 33 + 36 + 24, y, w - 120, h, 'Search repositories', capsule.BODY_FONT, p.GREY, 'left', '<scroll>false</scroll>') + '</control>')


def page():
    top = list_top()
    title = ''.join(p.label(M + 78 + 30, 36, 1300, 78, '[B]%s[/B]' % text, 'wd_s_title', p.WHITE, 'left', '<aligny>center</aligny><visible>%s</visible>' % cond)
                    for cond, text in TITLES)
    named = ' + '.join('![%s]' % cond for cond, _ in TITLES)
    title += p.label(M + 78 + 30, 36, 1300, 78, '[B]$INFO[Container.FolderName][/B]', 'wd_s_title', p.WHITE, 'left', '<aligny>center</aligny><visible>%s</visible>' % named)
    # header: Search repositories (board 5) or Check now (board 7)
    search = _search_box(SEARCH, M, 130, LIST_W,
                   '<onup>%d</onup><ondown>50</ondown><onleft>%d</onleft><onright>%d</onright>' % (BACK, SEARCH, SEARCH),
                   'RunScript(service.kodi.windows.bootstrap,addons_repo_search)', HAS_SEARCH)
    check = _pill(CHECK, M, 126, 450, 'Check now', 'FF2C2C2E', p.WHITE,     # board 7 .bt: 150 x 28 px, above the UPDATES heading
                  '<onup>%d</onup><ondown condition="!%s">%d</ondown><ondown condition="%s">%d</ondown><onleft>%d</onleft><onright>%d</onright>'
                  % (BACK, EMPTY, UPDATES_VIEW, EMPTY, AUTO, CHECK, CHECK), 'UpdateAddonRepos', OUTDATED, h=capsule.WP_H)
    headings = ''.join(p.label(M + PAD, top - 50, LIST_W, 44, text.upper(), 'wd_button', p.GREY, 'left', '<visible>%s</visible>' % cond) for cond, text in HEADINGS)
    headings += p.label(M + PAD, top - 50, LIST_W, 44, '$INFO[System.AddonUpdateCount] UPDATES', 'wd_button', p.GREY, 'left', '<visible>%s + !%s</visible>' % (OUTDATED, EMPTY))
    # Two views of Kodi's one list: 50 fills the page; 51 (the Updates page, picked when the window opens on addons://outdated/) is four rows high so
    # Automatic updates and Recently updated fit under it. Kodi lists cannot change height, and a media window shows one view at a time.
    updates_h = ROW_H * 4
    up50 = '<onup condition="%s">%d</onup><onup condition="!%s">%d</onup>' % (HAS_SEARCH, SEARCH, HAS_SEARCH, BACK)
    # Sir after beta 1, "its still not filling the page for video addons": an add-on list starts right under the title, as on board 5 screen 4 (.wl top 48 px).
    # Only a screen with something between the title and the list (Search repositories, a heading) moves it down, by a conditional slide (Kodi lists
    # cannot change their top): there the window shows view 52, the same list starting at `top` with its foot on the screen's. The window picks the view
    # when it opens, and the skin timers (timers()) switch it as Kodi moves between folders. If a timer does not run, 50 slides down to `top` instead.
    drop = '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (top - LIST_TOP, ABOVE)
    lst = (_list(50, LIST_TOP, H - LIST_TOP - 40, up50, '', drop) +
           _list(ABOVE_VIEW, top, H - top - 40, up50, '') +
           _list(UPDATES_VIEW, top, updates_h, '<onup>%d</onup>' % CHECK, '<ondown>%d</ondown>' % AUTO))
    # board 7: Automatic updates and Recently updated under the updates
    ay = top + updates_h + 30
    auto_v = '<visible>Control.HasFocus(%d)</visible>' % AUTO
    updates_more = ('<control type="group"><visible>%s</visible>' % OUTDATED +
                    p.surface(M, ay, LIST_W, ROW_H - 20, 'round_s.png', p.SURFACE, CARD_R) +
                    p.surface(M, ay, LIST_W, ROW_H - 20, 'round_s.png', BLUE, CARD_R, auto_v) +
                    p.surface(M + RING, ay + RING, LIST_W - 2 * RING, ROW_H - 20 - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING, auto_v) +
                    '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
                    '<onup condition="!%s">%d</onup><onup condition="%s">%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>'
                    '<onclick>RunScript(service.kodi.windows.bootstrap,addons_auto)</onclick></control>' % (AUTO, M, ay, LIST_W, ROW_H - 20, EMPTY, UPDATES_VIEW, EMPTY, CHECK, RECENT, AUTO, AUTO) +
                    p.label(M + PAD, ay, 600, ROW_H - 20, '[B]Automatic updates[/B]', capsule.NAME_FONT, p.WHITE, 'left') +
                    p.label(M + LIST_W - PAD - 30 - 20 - 700, ay, 700, ROW_H - 20, '$INFO[Window(Home).Property(kw.addons.auto)]', capsule.BODY_FONT, p.GREY, 'right') +
                    p.icon(M + LIST_W - PAD - 30, ay + (ROW_H - 20 - 30) // 2, 30, 'chevron-right.png', p.GREY) +
                    p.label(M + PAD, ay + ROW_H, LIST_W, 44, 'RECENTLY UPDATED', 'wd_button', p.GREY, 'left') +
                    '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><bottom>30</bottom><orientation>vertical</orientation>'
                    '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright><content>addons://recently_updated/</content>'
                    '<itemlayout width="%d" height="104">%s</itemlayout><focusedlayout width="%d" height="104">%s</focusedlayout></control>'
                    % (RECENT, M, ay + ROW_H + 50, LIST_W, AUTO, RECENT, RECENT, LIST_W, _recent_row(False), LIST_W, _recent_row(True)) + '</control>')
    up_to_date = ('<control type="group"><visible>%s + %s</visible>' % (OUTDATED, EMPTY) +
                  p.label(M, top, LIST_W, 70, '[B]Everything is up to date[/B]', 'wd_action', p.WHITE, 'center') +
                  p.label(M, top + 70, LIST_W, 50, 'Check now looks again.', capsule.BODY_FONT, p.GREY, 'center') + '</control>')
    # board 8 screen 5: never a blank page
    empties = ''
    for i, (cond, line, grey, button, action) in enumerate(EMPTIES):
        empties += ('<control type="group"><visible>[%s] + %s</visible>' % (cond, EMPTY) +
                    p.label(M, 380, LIST_W, 70, '[B]%s[/B]' % line, 'wd_action', p.WHITE, 'center') +
                    p.label(M, 450, LIST_W, 50, grey, capsule.BODY_FONT, p.GREY, 'center') + '</control>' +
                    _pill(EMPTY_BUTTON + i, (W - 600) // 2, 540, 600, button, p.WHITE, 'FF000000',      # board 8 .empty .bt: 200 px wide
                          '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (BACK, EMPTY_BUTTON + i, EMPTY_BUTTON + i, EMPTY_BUTTON + i),
                          action, '[%s] + %s' % (cond, EMPTY)))
    footer = p.label(M, H - 80, LIST_W, 50, 'To add another repository, use Install from zip file.', capsule.BODY_FONT, p.GREY, 'center', '<visible>%s + !%s</visible>' % (REPOS, EMPTY))
    # Back: down to the header button, the list, or the empty page's button
    down = ''.join('<ondown condition="[%s] + %s">%d</ondown>' % (cond, EMPTY, EMPTY_BUTTON + i) for i, (cond, *_x) in enumerate(EMPTIES))
    down += '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown><ondown>50</ondown>' % (HAS_SEARCH, SEARCH, OUTDATED, CHECK)
    back = home.back(down, BACK, '<onclick>Action(Back)</onclick>', M)
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + lst + updates_more + up_to_date + empties + footer +
            p.image(0, 0, W, top - 56, p.MEDIA + 'white.png', p.BG, '<visible>%s</visible>' % ABOVE) + headings + search + check + back + title)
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
