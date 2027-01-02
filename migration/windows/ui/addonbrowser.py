"""Windows-only Add-ons window (AddonBrowser.xml), drawn for a wide window: the approved mockup, board 7 of migration/windows/mockups/status-pages-proposed.html.

Back arrow and title on one line, four chips under it (My add-ons, Install from repository, Install from zip file, Search) and one wide column of rows below: Kodi's own list 50,
whatever addons:// folder it shows (the shared page's logic: one list for every folder, Kodi's Search and ".." rows hidden, Install / Installed / Update on the right of an add-on
in a repository). Control ids are Kodi's and the shared page's: 50 the list, 9001 back, 9030 the search action (here the Search chip), 9041-9044 the chips.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import pages

NAME = 'AddonBrowser.xml'
MARGIN = 90
W = 1740
ROW = 112
TILE = 76
SEARCH_PAGE = pages.ADDON_SEARCH_PAGE
ONUSER = 'String.StartsWith(Container.FolderPath,addons://user)'   # the first folder the window opens on: Back leaves the window
HIDDEN = '![String.IsEqual(ListItem.FolderPath,addons://search/)] + ![String.IsEqual(ListItem.Label,..)]'
LISTING = ' + '.join('![String.StartsWith(Container.FolderPath,addons://%s)]' % f for f in ('user', 'outdated', 'recently_updated', 'downloading'))
CHIPS = (('My add-ons', 'Container.Update(addons://user/,replace)', 'String.StartsWith(Container.FolderPath,addons://user)', 330),
         ('Install from repository', 'Container.Update(addons://repos/,replace)', 'String.StartsWith(Container.FolderPath,addons://repos)', 440),
         ('Install from zip file', 'RunScript(service.kodi.windows.bootstrap,addons_zip)', '', 400),   # the approved board-6 page (Advisor 2026-12-23), not the shared plain boxes
         ('Search', 'RunScript(service.kodi.ios.bootstrap,addon_search)', SEARCH_PAGE, 220))


def _layout(focused):
    state = lambda text, colour, cond: p.label(W - 70 - 250, 0, 250, ROW, text, 'wd_caption', colour, 'right', '<scroll>false</scroll><visible>%s + %s</visible>' % (LISTING, cond))
    sub = '$INFO[ListItem.AddonVersion]$INFO[ListItem.Label2, · ,]'
    x = 28 + TILE + 24
    return ('<control type="group"><visible>%s</visible>' % HIDDEN +
            p.image(0, 0, W, ROW, p.MEDIA + 'white.png', p.SURFACE2 if focused else p.SURFACE) +
            p.image(x, ROW - 2, W - x - 28, 2, p.MEDIA + 'white.png', p.SEP) +
            p.surface(28, (ROW - TILE) // 2, TILE, TILE, 'tile100.png', 'FF0F0F10', 24) +
            p.image(28 + 6, (ROW - TILE) // 2 + 6, TILE - 12, TILE - 12, '$INFO[ListItem.Icon]', p.WHITE, '', '>keep') +
            p.label(x, 14, W - x - 330, 48, '$INFO[ListItem.Label]', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(x, 60, W - x - 330, 38, sub, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
            p.surface(W - 190, (ROW - 48) // 2, 48, 48, 'tile84.png', 'FFFF453A', 16, '<visible>String.StartsWith(ListItem.FolderPath,addons://outdated) + %s</visible>' % pages.UPDATES) +
            p.label(W - 190, (ROW - 48) // 2, 48, 48, '$INFO[System.AddonUpdateCount]', 'wd_caption', p.WHITE, 'center', '<scroll>false</scroll><visible>String.StartsWith(ListItem.FolderPath,addons://outdated) + %s</visible>' % pages.UPDATES) +
            state('Update', p.ACCENT, 'String.IsEqual(ListItem.Property(Addon.HasUpdate),true)') +
            state('Installed', 'FF30D158', 'String.IsEqual(ListItem.Property(Addon.IsInstalled),true) + !String.IsEqual(ListItem.Property(Addon.HasUpdate),true)') +
            state('Install', p.ACCENT, 'String.IsEqual(ListItem.Property(Addon.IsInstalled),false)') +
            p.label(W - 70 - 250, 0, 250, ROW, 'Installing', 'wd_caption', p.ACCENT, 'right', '<scroll>false</scroll><visible>String.StartsWith(Container.FolderPath,addons://downloading)</visible>') +
            p.icon(W - 62, (ROW - 28) // 2, 28, 'chevron-right.png', p.DIM) + '</control>')


def root_cover():
    """The browser's start page (My add-ons, updates, repository, Kodi's own zip install) is never seen: black until back_guard has gone to our Add-ons page."""
    return p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', 'FF000000', '<visible>String.IsEqual(Container.FolderPath,addons://)</visible>')


def page():
    none = 'Integer.IsEqual(Container(50).NumItems,0)'
    chips = ''
    x = 0
    for i, (text, action, on, width) in enumerate(CHIPS):
        sel = '[%s]' % on if on else 'false'
        chips += (p.image(x, 0, width, 64, p.MEDIA + 'round_s.png', 'FFFFFFFF', '<visible>%s</visible>' % sel, border=26) +
                  p.image(x, 0, width, 64, p.MEDIA + 'round_s.png', p.SURFACE2, '<visible>![%s]</visible>' % sel, border=26) +
                  '<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>64</height><label></label>'
                  '<texturefocus border="26" colordiffuse="55FFFFFF">%sround_s.png</texturefocus><texturenofocus />%s'
                  '<onclick>%s</onclick><onup>9001</onup><ondown>50</ondown></control>' % (
                      9041 + i, x, width, p.MEDIA, ('<onleft>%d</onleft>' % (9040 + i)) if i else '', action) +
                  p.label(x, 0, width, 64, text, 'wd_button', 'FF000000', 'center', '<scroll>false</scroll><visible>%s</visible>' % sel) +
                  p.label(x, 0, width, 64, text, 'wd_button', p.WHITE, 'center', '<scroll>false</scroll><visible>![%s]</visible>' % sel))
        x += width + 16
    chips = '<control type="group"><left>%d</left><top>170</top><width>%d</width><height>64</height>%s</control>' % (MARGIN, W, chips)
    lst = ('<control type="list" id="50"><left>%d</left><top>270</top><width>%d</width><bottom>40</bottom><orientation>vertical</orientation>'
           '<scrolltime tween="cubic" easing="out">200</scrolltime><onup>9041</onup>'
           '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>' % (
               MARGIN, W, W, ROW, _layout(False), W, ROW, _layout(True)))
    empty = (p.label(MARGIN, 520, W, 60, 'Everything is up to date', 'wd_heading', p.GREY, 'center', '<visible>%s + %s</visible>' % (pages.ADDON_UPDATES_PAGE, none)) +
             p.label(MARGIN, 520, W, 60, 'Nothing here yet', 'wd_heading', p.GREY, 'center',
                     '<visible>![%s] + ![%s] + %s</visible>' % (pages.ADDON_UPDATES_PAGE, SEARCH_PAGE, none)))
    title = ('$INFO[Container.FolderName]')
    head = (p.label(MARGIN + 100, 40, 1200, 108, '[B]Add-ons[/B]', 'wd_page', p.WHITE, 'left', '<scroll>false</scroll><visible>String.IsEmpty(Container.FolderName) | String.StartsWith(Container.FolderPath,addons://user) | String.IsEqual(Container.FolderPath,addons://)</visible>') +
            p.label(MARGIN + 100, 40, 1200, 108, title, 'wd_page', p.WHITE, 'left', '<scroll>false</scroll><visible>!String.IsEmpty(Container.FolderName) + ![String.StartsWith(Container.FolderPath,addons://user)] + ![String.IsEqual(Container.FolderPath,addons://)]</visible>'))
    arrow = p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [(ONUSER, 'Close'), ('!' + ONUSER, 'Action(Back)')], '<ondown>9041</ondown>')
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + lst + empty + p.image(0, 0, 1920, 262, p.MEDIA + 'white.png', p.BG) + chips + head + arrow + root_cover()
    root = ET.fromstring('<window><defaultcontrol always="true">50</defaultcontrol><views>50</views>'
                         '<onload condition="String.IsEmpty(Container.FolderPath) | String.IsEqual(Container.FolderPath,addons://)">Container.Update(addons://user/,replace)</onload>'
                         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>' % body)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS desktop: Add-ons, board 7 -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
