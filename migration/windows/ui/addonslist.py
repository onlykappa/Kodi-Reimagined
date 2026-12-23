"""Windows-only My add-ons page (IOSAddonsList.xml), Version 1.2 Set 1 board 2 (40 Design/Boards/v1.2/addons-02-category-list-mockups.html, approved by the owner 2026-12-22:
"Ensure all addons use their proper logos, otherwise i approve").

Screen 1 and 2: Back, the title and a Search pill on one line; the categories on the left (All, Video, Music, Programs, Services, Skins, Subtitles, Film and show info,
Repositories, Other, each with its count) and the add-ons of the chosen category on the right. Each add-on row has the add-on's own icon, its name, "Version x", "Update
ready" when Kodi has an update for it, and On (green) or Off (grey); an add-on that is off has a dimmed icon and name. Screen 3: search results, one wide list, each
result saying its category, "N RESULTS" above it and the typed words in the pill.

addons_list.py (Windows bootstrap) fills the lists: 9100 the categories (label, label2 = count, the chosen one selected), 9200 the add-ons of a category, 9300 the search
results (label = name, property line, property state = on | off, property update = true, art icon). Window properties: al.mode (list | search), al.query, al.results,
al.empty. 9201 and 9301 are the cards behind the lists (their height is set to the rows shown). The arrows: Left/Right between the categories and the list, Up from
the top reaches Back (from the categories) and Search (from the list); Back and Search sit side by side.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import capsule
import addonshome as home

NAME = 'IOSAddonsList.xml'
W, H = home.W, home.H
M = home.M
TOP = 150                               # the lists start under the title line
CAT_W, GAP = 470, 42                    # board: the categories are 189 of the 704 wide page, 17 between
LIST_X = M + CAT_W + GAP
LIST_W = W - M - LIST_X                 # 1252
CAT_H = 85                              # board: 33 at its scale
ROW_H = 126                             # board: 50
ICON = 86                               # board: 34
PAD = 26
CARD_R = home.CARD_R
RING = home.RING
BLUE, FOCUS_FILL = home.BLUE, home.FOCUS_FILL
SELECTED_FILL = '2B0A84FF'              # the chosen category while the list has focus: blue at 17 % (board)
GREEN = 'FF30D158'
BACK, SEARCH, CATS, ADDONS, RESULTS = 9001, 9002, 9100, 9200, 9300
LIST_EMPTY, RESULTS_EMPTY = 9210, 9310    # board 8 screen 5: the one button an empty list offers
SEARCH_W, SEARCH_H = 236, 70
SEARCH_X = W - M - SEARCH_W
SEARCHING = 'String.IsEqual(Window().Property(al.mode),search)'
LISTING = '!' + SEARCHING
DIM = '66FFFFFF'


def _ring(w, h, cond):
    v = '<visible>%s</visible>' % cond
    return (p.surface(0, 0, w, h, 'round_s.png', BLUE, CARD_R, v) + p.surface(RING, RING, w - 2 * RING, h - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING, v))


def _cat_layout(focused):
    out = ''
    if focused:
        out += _ring(CAT_W, CAT_H, 'Control.HasFocus(%d)' % CATS)
    out += p.surface(0, 0, CAT_W, CAT_H, 'round_s.png', SELECTED_FILL, CARD_R, '<visible>ListItem.IsSelected%s</visible>' % (' + !Control.HasFocus(%d)' % CATS if focused else ''))
    out += p.image(28, 0, CAT_W - 56, 2, p.MEDIA + 'white.png', p.SEP, '<visible>!Integer.IsEqual(ListItem.CurrentItem,1)</visible>')
    chosen = 'ListItem.IsSelected' + (' + !Control.HasFocus(%d)' % CATS if focused else '')
    for colour, cond in ((p.ACCENT, chosen), (p.WHITE, '!' + chosen if not focused else '![%s]' % chosen)):
        out += p.label(PAD, 0, CAT_W - 2 * PAD - 70, CAT_H, '$INFO[ListItem.Label]', capsule.BODY_FONT, colour, 'left', '<scroll>false</scroll><visible>%s</visible>' % cond)
        out += p.label(CAT_W - PAD - 70, 0, 70, CAT_H, '$INFO[ListItem.Label2]', capsule.BODY_FONT, p.ACCENT if colour == p.ACCENT else p.GREY, 'right',
                       '<scroll>false</scroll><visible>%s</visible>' % cond)
    return out


def _addon_layout(width, focused, owner):
    on = '!String.IsEqual(ListItem.Property(state),off)'      # on, or not installed yet (search results from the repositories): full colour
    off = 'String.IsEqual(ListItem.Property(state),off)'
    on_pill = 'String.IsEqual(ListItem.Property(state),on)'
    new_pill = 'String.IsEqual(ListItem.Property(state),new)'
    out = ''
    if focused:
        out += _ring(width, ROW_H, 'Control.HasFocus(%d)' % owner)
    out += p.image(28, 0, width - 56, 2, p.MEDIA + 'white.png', p.SEP, '<visible>!Integer.IsEqual(ListItem.CurrentItem,1)</visible>')
    iy = (ROW_H - ICON) // 2
    has_icon = '!String.IsEmpty(ListItem.Art(icon))'
    no_icon = 'String.IsEmpty(ListItem.Art(icon))'      # written out: '!' + has_icon gave Kodi a double "not"
    # the add-on's own icon, rounded like the board's; a puzzle tile only when the add-on has no icon at all
    for colour, cond in ((p.WHITE, on), (DIM, off)):
        out += p.image(PAD, iy, ICON, ICON, '$INFO[ListItem.Art(icon)]', colour, '<visible>%s + %s</visible>' % (has_icon, cond), '>keep', diffuse=p.MEDIA + 'tile_mask.png')
    out += p.surface(PAD, iy, ICON, ICON, 'tile84.png', 'FF3A3A3C', 21, '<visible>%s</visible>' % no_icon) + p.icon(PAD + 21, iy + 21, ICON - 42, 'puzzle-piece.png', p.WHITE, '<visible>%s</visible>' % no_icon)
    tx = PAD + ICON + 28
    right = width - PAD - 30
    text_w = right - tx - 420
    for colour, cond in ((p.WHITE, on), (p.GREY, off)):
        out += p.label(tx, 20, text_w, 46, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, colour, 'left', '<scroll>false</scroll><visible>%s</visible>' % cond)
    out += p.label(tx, 66, text_w, 40, '$INFO[ListItem.Property(line)]', capsule.BODY_FONT, p.GREY, 'left', '<scroll>false</scroll>')
    out += p.label(right - 30 - 90, 0, 90, ROW_H, '[B]On[/B]', 'wd_button', GREEN, 'right', '<visible>%s</visible>' % on_pill)
    out += p.label(right - 30 - 230, 0, 230, ROW_H, 'Not installed', 'wd_button', p.GREY, 'right', '<visible>%s</visible>' % new_pill)
    out += p.label(right - 30 - 90, 0, 90, ROW_H, '[B]Off[/B]', 'wd_button', p.GREY, 'right', '<visible>%s</visible>' % off)
    out += p.label(right - 30 - 90 - 30 - 230, 0, 230, ROW_H, '[B]Update ready[/B]', 'wd_button', p.ACCENT, 'right',
                   '<visible>String.IsEqual(ListItem.Property(update),true)</visible>')
    out += p.icon(right, (ROW_H - 30) // 2, 30, 'chevron-right.png', p.GREY)
    return out


def _list(ident, x, y, w, h, height, layout, moves, visible):
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">200</scrolltime>%s<visible>%s</visible>'
            '<itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout></control>'
            % (ident, x, y, w, h, moves, visible, height, w, layout(False), height, w, layout(True)))


def _search_pill():
    """The Search pill at the top right: a magnifier and "Search", or the typed words on the results page. Left is Back; Down goes into the list."""
    x, y, w, h = SEARCH_X, 40, SEARCH_W, SEARCH_H
    focus = '<visible>Control.HasFocus(%d)</visible>' % SEARCH
    blur = '<visible>!Control.HasFocus(%d)</visible>' % SEARCH
    return (capsule.pill(x, y, w, h, BLUE, focus) + capsule.pill(x + RING, y + RING, w - 2 * RING, h - 2 * RING, FOCUS_FILL, focus) +
            capsule.pill(x, y, w, h, home.p.SURFACE2, blur) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown condition="%s + Integer.IsEqual(Container(%d).NumItems,0)">%d</ondown>'
            '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown></control>'
            % (SEARCH, x, y, w, h, BACK, SEARCH, SEARCH, SEARCHING, RESULTS, RESULTS_EMPTY, LISTING, ADDONS, SEARCHING, RESULTS) +
            p.icon(x + 30, y + (h - 30) // 2, 30, 'magnifying-glass.png', p.WHITE) +
            p.label(x + 76, y, w - 96, h, 'Search', capsule.BODY_FONT, p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % LISTING) +
            p.label(x + 76, y, w - 96, h, '$INFO[Window().Property(al.query)]', capsule.BODY_FONT, p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % SEARCHING))


def _empty(x, w, y, ident, cond, left):
    """Board 8 screen 5: never a blank list. One line (al.empty), why (al.empty.line) and one button (al.empty.button) that does the obvious next thing."""
    bw, by = 600, y + 170                                # board 8 .empty .bt: 200 x 30 px
    bx = x + (w - bw) // 2
    return ('<control type="group"><visible>%s</visible>' % cond +
            p.label(x, y, w, 70, '[B]$INFO[Window().Property(al.empty)][/B]', 'wd_action', p.WHITE, 'center') +
            p.label(x, y + 70, w, 50, '$INFO[Window().Property(al.empty.line)]', capsule.BODY_FONT, p.GREY, 'center') +
            capsule.button(ident, bx, by, bw, capsule.BT_H, p.WHITE) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control>' % (ident, bx, by, bw, capsule.BT_H, SEARCH, ident, left, ident) +
            capsule.words(bx, by, bw, capsule.BT_H, '$INFO[Window().Property(al.empty.button)]', 'FF000000') + '</control>')


def page():
    cards = (p.surface(M, TOP, CAT_W, CAT_H * 10, 'round_s.png', p.SURFACE, CARD_R, '<visible>%s</visible>' % LISTING) +
             '<control type="image" id="9201"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture border="%d" colordiffuse="%s">%sround_s.png</texture>'
             '<visible>%s + Integer.IsGreater(Container(%d).NumItems,0)</visible></control>' % (LIST_X, TOP, LIST_W, ROW_H, CARD_R, p.SURFACE, p.MEDIA, LISTING, ADDONS) +
             '<control type="image" id="9301"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture border="%d" colordiffuse="%s">%sround_s.png</texture>'
             '<visible>%s + Integer.IsGreater(Container(%d).NumItems,0)</visible></control>' % (M, TOP + 54, W - 2 * M, ROW_H, CARD_R, p.SURFACE, p.MEDIA, SEARCHING, RESULTS))
    lists = (_list(CATS, M, TOP, CAT_W, CAT_H * 10, CAT_H, _cat_layout, '<onup>%d</onup><onright condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</onright><onright>%d</onright><onleft>%d</onleft>' % (BACK, ADDONS, ADDONS, LIST_EMPTY, CATS), LISTING) +
             _list(ADDONS, LIST_X, TOP, LIST_W, H - TOP - 40, ROW_H, lambda f: _addon_layout(LIST_W, f, ADDONS),
                   '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright>' % (SEARCH, CATS, ADDONS), LISTING) +
             _list(RESULTS, M, TOP + 54, W - 2 * M, H - TOP - 54 - 40, ROW_H, lambda f: _addon_layout(W - 2 * M, f, RESULTS),
                   '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright>' % (SEARCH, RESULTS, RESULTS), SEARCHING))
    words = (p.label(M + PAD, TOP, 800, 54, '$INFO[Window().Property(al.results)]', 'wd_button', p.GREY, 'left', '<aligny>center</aligny><visible>%s</visible>' % SEARCHING) +
             _empty(LIST_X, LIST_W, TOP + 60, LIST_EMPTY, '%s + Integer.IsEqual(Container(%d).NumItems,0)' % (LISTING, ADDONS), CATS) +
             _empty(M, W - 2 * M, TOP + 120, RESULTS_EMPTY, '%s + Integer.IsEqual(Container(%d).NumItems,0)' % (SEARCHING, RESULTS), RESULTS_EMPTY))
    down = '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown>' % (LISTING, CATS, SEARCHING, RESULTS)
    head = (home.back(down, SEARCH) +
            '<control type="group"><visible>%s</visible>%s</control>' % (LISTING, home.title('My add-ons')) +
            '<control type="group"><visible>%s</visible>%s</control>' % (SEARCHING, home.title('Search add-ons')) + _search_pill())
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + cards + lists + words + head
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: My add-ons, by category, and add-on search, desktop (Version 1.2 board 2) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (CATS, body))   # addons_list.py then moves focus into the list (board screen 1)


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
