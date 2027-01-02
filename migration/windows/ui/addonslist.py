"""Windows-only My add-ons page (IOSAddonsList.xml), Version 1.2 Set 1 board 2 (40 Design/Boards/v1.2/addons-02-category-list-mockups.html, approved by the owner 2026-12-22:
"Ensure all addons use their proper logos, otherwise i approve").

Screen 1 and 2: Back, the title and a Search pill on one line; the categories on the left (All, Video, Music, Programs, Services, Skins, Subtitles, Film and show info,
Repositories, Other, each with its count) and the add-ons of the chosen category on the right. Each add-on row has the add-on's own icon, its name, "Version x", "Update
ready" when Kodi has an update for it, and On (green) or Off (grey); an add-on that is off has a dimmed icon and name. Screen 3: search results, one wide list, each
result saying its category, "N RESULTS" above it and the typed words in the pill.

addons_list.py (Windows bootstrap) fills the lists: 9100 the categories (label, label2 = count, the chosen one selected), 9200 the add-ons of a category, 9300 the search
results (label = name, property line, property state = on | off, property update = true, art icon). Window properties: al.mode (list | search), al.query, al.results,
al.empty. Each row draws its own share of the card (addonparts.py). The arrows: Left/Right between the categories and the list, Up from
the top reaches Back (from the categories) and Search (from the list); Back and Search sit side by side.
"""
from pathlib import Path
import sys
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

NAME = 'IOSAddonsList.xml'
W, H = home.W, home.H
M = 66                                  # board .cats: left 22
SM = home.M                             # board screen 3, .wl: 26
TOP = 144                               # .cats, .lst, .wl: top 48
CAT_W, GAP = 480, 42                    # .cats 160 wide, the list from 196
LIST_X = M + CAT_W + GAP
LIST_W = W - M - LIST_X                 # 1266
CAT_H = 84                              # .cat 28
ROW_H = 126                             # .ar 42
ICON = ap.TILE                          # .wt 28
PAD = ap.PAD
RING = home.RING
BLUE, FOCUS_FILL = home.BLUE, home.FOCUS_FILL
GREEN = 'FF30D158'
BACK, SEARCH, CATS, ADDONS, RESULTS = 9001, 9002, 9100, 9200, 9300
LIST_EMPTY, RESULTS_EMPTY = 9210, 9310    # board 8 screen 5: the one button an empty list offers
SEARCH_W, SEARCH_H = 246, 72            # .find 24 tall
SEARCH_X = W - M - SEARCH_W
SEARCHING = 'String.IsEqual(Window().Property(al.mode),search)'
LISTING = '!' + SEARCHING
DIM = '66FFFFFF'


def _cat_layout(focused):
    """A category. The open one has blue words and no tint (the owner's wish, as on the settings page); with the focus on the categories it has the ring and white words."""
    here = 'Control.HasFocus(%d)' % CATS
    chosen = 'ListItem.IsSelected' + (' + !' + here if focused else '')
    out = ap.row(CAT_W, CAT_H, focused, CATS)
    for name, count, cond in ((p.ACCENT, p.ACCENT, chosen), (p.WHITE, p.GREY, '![%s]' % chosen)):
        out += p.label(PAD, 0, CAT_W - 2 * PAD - 70, CAT_H, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, name, 'left', '<scroll>false</scroll><visible>%s</visible>' % cond)
        out += p.label(CAT_W - PAD - 70, 0, 70, CAT_H, '$INFO[ListItem.Label2]', capsule.BODY_FONT, count, 'right', '<scroll>false</scroll><visible>%s</visible>' % cond)
    return ap.place(out, CATS)


def _addon_layout(width, focused, owner):
    on = '!String.IsEqual(ListItem.Property(state),off)'      # on, or not installed yet (search results from the repositories): full colour
    off = 'String.IsEqual(ListItem.Property(state),off)'
    on_pill = 'String.IsEqual(ListItem.Property(state),on)'
    new_pill = 'String.IsEqual(ListItem.Property(state),new)'
    out = ap.row(width, ROW_H, focused, owner)
    iy = (ROW_H - ICON) // 2
    # the add-on's own icon, rounded like the board's; the puzzle piece (the script's icon until it finds one) stays until it is loaded
    for colour, cond in ((p.WHITE, on), (DIM, off)):
        out += ap.picture(PAD, iy, ICON, '$INFO[ListItem.Art(icon)]', colour, cond)
    tx = ap.TEXT_X
    right = width - ap.STATE_RIGHT
    text_w = right - tx - 72 - PAD - 240 - PAD                 # up to Update ready; it, On and Off have columns of their own (.upt, .st2 24)
    for colour, cond in ((p.WHITE, on), (p.GREY, off)):
        out += p.label(tx, 20, text_w, 46, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, colour, 'left', '<scroll>false</scroll><visible>%s</visible>' % cond)
    out += p.label(tx, 66, text_w, 42, '$INFO[ListItem.Property(line)]', ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>')
    state = lambda x, w, text, ink, cond: p.label(x, 0, w, ROW_H, '[B]%s[/B]' % text, ap.STATE_FONT, ink, 'right', '<visible>%s</visible>' % cond)
    out += (state(right - 72, 72, 'On', GREEN, on_pill) + state(right - 72, 72, 'Off', p.GREY, off) + state(right - 300, 300, 'Not installed', p.GREY, new_pill) +
            state(right - 72 - PAD - 240, 240, 'Update ready', p.ACCENT, 'String.IsEqual(ListItem.Property(update),true)'))
    return ap.place(out + ap.chevron(width, ROW_H), owner)


def _list(ident, x, y, w, h, height, layout, moves, visible):
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">200</scrolltime>%s<visible>%s</visible>'
            '<itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout></control>'
            % (ident, x, y, w, h, moves, visible, height, w, layout(False), height, w, layout(True)))


def _search_pill():
    """The Search pill at the top right: a magnifier and "Search", or the typed words on the results page. Left is Back; Down goes into the list."""
    x, y, w, h = SEARCH_X, 36, SEARCH_W, SEARCH_H
    focus = '<visible>Control.HasFocus(%d)</visible>' % SEARCH
    blur = '<visible>!Control.HasFocus(%d)</visible>' % SEARCH
    return (capsule.pill(x, y, w, h, BLUE, focus) + capsule.pill(x + RING, y + RING, w - 2 * RING, h - 2 * RING, FOCUS_FILL, focus) +
            capsule.pill(x, y, w, h, p.SURFACE, blur) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown condition="%s + Integer.IsEqual(Container(%d).NumItems,0)">%d</ondown>'
            '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown></control>'
            % (SEARCH, x, y, w, h, BACK, SEARCH, SEARCH, SEARCHING, RESULTS, RESULTS_EMPTY, LISTING, ADDONS, SEARCHING, RESULTS) +
            p.icon(x + 20, y + (h - 64) // 2, 64, 'magnifying-glass.png', p.GREY) +
            p.label(x + 87, y, w - 87 - 24, h, 'Search', capsule.BODY_FONT, p.GREY, 'left', '<scroll>false</scroll><visible>%s</visible>' % LISTING) +
            p.label(x + 87, y, w - 87 - 24, h, '$INFO[Window().Property(al.query)]', capsule.BODY_FONT, p.GREY, 'left', '<scroll>true</scroll><visible>%s</visible>' % SEARCHING))


CARD_H = 330


def _empty_card(x, w, y, ident, cond, left):
    """Board addon-windows-06 screen 6: the same three (al.empty, .line, .button) in a card where the first row would be, the button's focus ring round it."""
    bw, by = 450, y + 186                                # .bpill 150 x 30 px
    bx = x + (w - bw) // 2
    return ('<control type="group"><visible>%s + !String.IsEmpty(Window().Property(al.empty.button))</visible>' % cond +
            p.surface(x, y, w, CARD_H, 'round_s.png', p.SURFACE, home.CARD_R) +
            p.label(x, y + 48, w, 54, '[B]$INFO[Window().Property(al.empty)][/B]', capsule.FONT, p.WHITE, 'center') +
            p.label(x, y + 106, w, 44, '$INFO[Window().Property(al.empty.line)]', ap.SUB_FONT, p.GREY, 'center') +
            capsule.button(ident, bx, by, bw, capsule.BT_H, p.WHITE) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control>' % (ident, bx, by, bw, capsule.BT_H, SEARCH, ident, left, ident) +
            capsule.words(bx, by, bw, capsule.BT_H, '$INFO[Window().Property(al.empty.button)]', 'FF000000') + '</control>')


def _where_ours_are():
    """Screen 6's quiet lines: under a short list, and at the foot of the page under a long one. Words only."""
    out = ''
    few = 'Integer.IsGreater(Container(%d).NumItems,0) + !Integer.IsGreater(Container(%d).NumItems,5)' % (ADDONS, ADDONS)
    for y, cond in ((636, 'Integer.IsEqual(Container(%d).NumItems,0)' % ADDONS), (816, few), (936, 'Integer.IsGreater(Container(%d).NumItems,5)' % ADDONS)):
        lines = ''.join(p.label(6, n * 41, LIST_W - 6, 41, text, ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>') for n, text in
                        enumerate(('Add-ons that come with Kodi Reimagined are in', 'Settings \u203a Reimagined settings \u203a Pre-integrated add-ons.')))
        place = '<bottom>%d</bottom>' % (H - y - 82) if y == 936 else '<top>%d</top>' % y
        out += '<control type="group"><left>%d</left>%s<width>%d</width><height>82</height><visible>%s + %s</visible>%s</control>' % (LIST_X, place, LIST_W, LISTING, cond, lines)
    return out


def _empty(x, w, y, ident, cond, left):
    """Board 8 screen 5: never a blank list. One line (al.empty), why (al.empty.line) and one button (al.empty.button) that does the obvious next thing."""
    bw, by = 600, y + 170                                # board 8 .empty .bt: 200 x 30 px
    bx = x + (w - bw) // 2
    return ('<control type="group"><visible>%s + !String.IsEmpty(Window().Property(al.empty.button))</visible>' % cond +      # never a button without words (Sir, 2026-12-23)
            p.label(x, y, w, 62, '[B]$INFO[Window().Property(al.empty)][/B]', ap.EMPTY_FONT, p.WHITE, 'center') +
            p.label(x, y + 76, w, 50, '$INFO[Window().Property(al.empty.line)]', capsule.BODY_FONT, p.GREY, 'center') +
            capsule.button(ident, bx, by, bw, capsule.BT_H, p.WHITE) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control>' % (ident, bx, by, bw, capsule.BT_H, SEARCH, ident, left, ident) +
            capsule.words(bx, by, bw, capsule.BT_H, '$INFO[Window().Property(al.empty.button)]', 'FF000000') + '</control>')


def _waiting(wide):
    """The approved white circle while the repositories are read: in the middle of an empty page, small at the right of the results' heading once there are rows."""
    turn = '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation><visible>%s</visible>'
    when = '%s + !String.IsEmpty(Window().Property(al.wait)) + Integer.%s(Container(%d).NumItems,0)'
    circle = lambda x, y, size, cond: p.image(x, y, size, size, p.MEDIA + 'ring.png', p.WHITE, turn % cond)
    return (circle((W - 96) // 2, (H - 96) // 2, 96, when % (SEARCHING, 'IsEqual', RESULTS)) +
            circle(SM + wide - PAD - 36, TOP + 9, 36, when % (SEARCHING, 'IsGreater', RESULTS)))


def page():
    # Every row draws its own share of the card, so the card is as long as the rows on any screen. 9201 and 9301, the cards behind the lists that addons_list.py still
    # sizes, stay as hidden controls: a height counted for six rows was cut short on a taller screen.
    cards = ''.join('<control type="image" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture /><visible>false</visible></control>' % (i, LIST_W, ROW_H)
                    for i in (9201, 9301))
    wide = W - 2 * SM
    lists = (_list(CATS, M, TOP, CAT_W, CAT_H * 10, CAT_H, _cat_layout, '<onup>%d</onup><onright condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</onright><onright>%d</onright><onleft>%d</onleft>' % (BACK, ADDONS, ADDONS, LIST_EMPTY, CATS), LISTING) +
             # whole rows (six, seven on a taller screen) above the quiet lines at the foot
             _list(ADDONS, LIST_X, TOP, LIST_W, 0, ROW_H, lambda f: _addon_layout(LIST_W, f, ADDONS),
                   '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright>' % (SEARCH, CATS, ADDONS), LISTING).replace('<height>0</height>', '<bottom>%d</bottom>' % (H - TOP - 6 * ROW_H - 12), 1) +
             _list(RESULTS, SM, TOP + 54, wide, H - TOP - 54, ROW_H, lambda f: _addon_layout(wide, f, RESULTS),
                   '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright>' % (SEARCH, RESULTS, RESULTS), SEARCHING))
    words = (ap.heading(SM, TOP, 800, '$INFO[Window().Property(al.results)]', '%s + Integer.IsGreater(Container(%d).NumItems,0)' % (SEARCHING, RESULTS)) +
             _empty_card(LIST_X, LIST_W, TOP, LIST_EMPTY, '%s + Integer.IsEqual(Container(%d).NumItems,0)' % (LISTING, ADDONS), CATS) +
             _empty(SM, wide, 336, RESULTS_EMPTY, '%s + Integer.IsEqual(Container(%d).NumItems,0)' % (SEARCHING, RESULTS), RESULTS_EMPTY) + _waiting(wide) + _where_ours_are())
    down = '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown>' % (LISTING, CATS, SEARCHING, RESULTS)
    head = ap.back(down, SEARCH) + ap.title('My add-ons', LISTING) + ap.title('Search add-ons', SEARCHING) + _search_pill()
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
