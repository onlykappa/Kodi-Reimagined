"""Windows-only: the app's Library hub (window 1103) and Search page (1105) replace the skin's stock hub screens.

The stock Kodi skin draws a top menu (Search, Home, TV Shows, Movies, Downloaded ...) over its hub windows from two dialogs: 1181 (submenu) and
1182 (top menu overlay). Both stay for the stock windows they list; here windows 1103, 1104 and 1105 are taken out of their conditions so the
app's own pages are not covered. The shared portrait pages are placed through `column.wrap` (centred column, same control ids and scripts) and
`wide` then spreads them. Originals are kept as `windows-original-<name>` in the skin root. The portrait folder is never edited.
"""
from pathlib import Path
import importlib.util
import copy
import re
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from reimagined_wordsui import X, maybe, widest
PAGES = ('Custom_1103_Hub.xml', 'Custom_1105_Search.xml')
OVERLAYS = ('Custom_1181_Dialog_Submenu.xml', 'Custom_1182_Dialog_Topmenu_Overlay.xml')
TAKEN = (1103, 1104, 1105)
W, H = 1920, 1080
M = 72                                         # the page margin; the shared pages use 54
BLACK = 'special://skin/extras/portrait/white.png'
CARD = 'special://skin/extras/portrait/row_only.png'
GEAR = 1920 - M - 108
GEAR_K = 0.67


def _load(name):
    spec = importlib.util.spec_from_file_location('windows_' + name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def free_overlay(text):
    """The dialog's window conditions without the windows the app draws itself."""
    for ident in TAKEN:
        text = re.sub(r'\s*\|\s*Window\.IsVisible\(%d\)' % ident, '', text)
        text = re.sub(r'Window\.IsVisible\(%d\)\s*\|\s*' % ident, '', text)
    return text


def _set(node, tag, value):
    child = node.find(tag)
    if child is None:
        child = ET.SubElement(node, tag)
    child.text = str(value)


def _ctl(root, ident):
    return next(c for c in root.iter('control') if c.get('id') == str(ident))


def _gear(root):
    """The shared settings button with its ring, moved to the right margin; the bell is dropped (the bell belongs to Home only)."""
    parents = {c: q for q in root.iter() for c in q}
    bell = parents[_ctl(root, 9207)]
    parents[bell].remove(bell)
    gear = parents[_ctl(root, 9206)]
    while gear.findtext('left') != '918':
        gear = parents[gear]
    _scale(gear, GEAR_K)                                      # the shared button is 108 wide: too big beside a 72 high search box
    gear.find('left').text = str(1920 - M - round(108 * GEAR_K))
    _set(gear, 'top', 44)
    for node in _ctl(root, 9206).findall('onleft'):
        _ctl(root, 9206).remove(node)
    return gear


def _rings(root, home, down):
    """Library and Search get the Home page's four rings (refresh, bell, settings, exit) in place of the lone settings gear (PC tests 2026-12-12: refresh, bell and power were
    missing here). The shared page's own gear and bell are taken out first. Returns the ring groups, or [] when the portrait Home page is not available."""
    if not home:
        return []
    parents = {c: q for q in root.iter() for c in q}
    for ident in ('9207', '9206'):
        node = _ctl(root, ident)
        while node.findtext('left') not in ('786', '918'):
            node = parents[node]
        parents[node].remove(node)
    header = _load('header')
    last = _load('home').NAV_BASE + len(_load('home').p.ios_tabs.ALL) - 1
    return header.rings(home, down, last)


def _nav(active, down):
    """The Home page's pill of tabs across the top, so a click goes back to Home, Movies, TV Shows or the other page."""
    return list(ET.fromstring('<g>%s</g>' % _load('home').top_nav(active, down)))


def _bar(root):
    """The Kodi-drawn tab bar and its fade, kept as a centred 1080 column (tabbar.place hides it until the mouse reaches the bottom)."""
    parents = {c: q for q in root.iter() for c in q}
    bar = next(c for c in root.iter('control') if c.get('id') == '9200' and 'tab bar' in (c.findtext('description') or ''))
    holder = parents[bar]
    kids = list(holder)
    fade = kids[kids.index(bar) - 1]
    holder.remove(bar)
    holder.remove(fade)
    wrapper = ET.fromstring('<control type="group"><left>420</left><top>0</top><width>1080</width><height>%d</height></control>' % H)
    wrapper.append(fade)
    wrapper.append(bar)
    return wrapper


def focus_later(root, name, ident):
    """`defaultcontrol always` is not applied on these windows (PC tests 2026-12-12): nothing had focus, so the keyboard did nothing and the first typed letter was lost. A
    delayed SetFocus, after the window has finished loading, is what works."""
    node = ET.Element('onload')
    node.text = 'AlarmClock(%s,SetFocus(%d),00:01,silent)' % (name, ident)
    at = max([i for i, c in enumerate(root) if c.tag in ('defaultcontrol', 'onload')] + [-1]) + 1
    root.insert(at, node)


def _page(root, body, bar):
    controls = root.find('controls')
    for child in list(controls):
        controls.remove(child)
    controls.append(ET.fromstring('<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture colordiffuse="FF000000">%s</texture></control>' % (W, H, BLACK)))
    column = ET.fromstring('<control type="group"><left>0</left><top>0</top><width>%d</width><height>%d</height></control>' % (W, H))
    column.extend(body)
    controls.append(column)
    controls.append(bar)
    for node in root.iter('onclick'):                         # the heading of the page a genre tile opens; Kodi fills in $ADDON in a click as it does $INFO
        node.text = re.sub(r'^SetProperty\(Portrait\.Title,([^,$]+),home\)$', lambda m: 'SetProperty(Portrait.Title,%s,home)' % maybe(m[1]), node.text or '')
    return ET.tostring(root, encoding='unicode')


LIBRARY_ROW = 92
SECTIONS = (('YOUR LIBRARY', 5000, ('Movies', 'TV Shows', 'Favourites')), ('WATCH LIVE', 5001, ('Live', 'Sports')))
HUB_ID = {'Movies': 'movies', 'TV Shows': 'shows', 'Favourites': 'favourites', 'Live': 'live', 'Sports': 'sports'}     # the item's property `hub`: what the page compares, whatever language the names are in
ROW_LOOK = {'Movies': ('FF0A84FF', 'Movies', 'Movies from Google Drive and Premiumize cloud'),
            'TV Shows': ('FFBF5AF2', 'TV Shows', 'Shows and their episodes'),
            'Favourites': ('FFFFD60A', 'Favourites', 'Titles you saved'),
            'Live': ('FFFF453A', 'Live TV', 'Channels and the TV guide'),
            'Sports': ('FFFF9F0A', 'Sports', 'Scores, live games and replays')}
HAS_LIVE = 'Skin.HasSetting(Portrait.HasLive)'


def _is(label):
    return 'String.IsEqual(ListItem.Property(hub),%s)' % HUB_ID[label]


def _library_row(ident, focused):
    """One row of a Library card: a coloured icon square with the white glyph, the name, a grey line saying what it opens, a chevron, a hairline under it."""
    xml = ''
    if focused:
        xml += ('<control type="image"><left>8</left><top>6</top><width>%d</width><height>%d</height><texture border="36" colordiffuse="1FFFFFFF">%s</texture><visible>Control.HasFocus(%d)</visible></control>'
                % (W - 2 * M - 16, LIBRARY_ROW - 12, 'special://skin/extras/portrait/pill_72.png', ident))
    for label, (colour, _name, _sub) in ROW_LOOK.items():
        xml += ('<control type="image"><left>32</left><top>20</top><width>52</width><height>52</height><texture colordiffuse="%s">special://skin/extras/portrait/round_s.png</texture>'
                '<visible>%s</visible></control>' % (colour, _is(label)))
    xml += '<control type="image"><left>44</left><top>32</top><width>28</width><height>28</height><aspectratio>keep</aspectratio><texture colordiffuse="FFFFFFFF">$INFO[ListItem.Icon]</texture></control>'
    for label, (_colour, name, sub) in ROW_LOOK.items():
        show = '<visible>%s</visible>' % _is(label)
        xml += _text(110, 12, 1200, 36, X(name), 'wd_s_row', 'FFFFFFFF', show)
        xml += _text(110, 48, 1300, 26, X(sub), 'wd_s_sub', GREY, show)
    xml += _text(W - 2 * M - 70, 0, 38, LIBRARY_ROW, '›', 'wd_heading', '66EBEBF5', '', 'right')
    return xml


def library_xml(portrait, home=None):
    """Library as the approved mockup: the tab pill, the title, two sectioned cards (Your library on top, Watch live under it). Same items, ids and actions as the
    shared page; the list 5000 holds Movies, TV Shows and Favourites, a new list 5001 holds Live (only with a playlist) and Sports."""
    root = ET.fromstring(portrait)
    rings = _rings(root, home, 5000)
    gear = None if rings else _gear(root)
    bar = _bar(root)
    content = _ctl(root, 5000).find('content')
    every = {item.findtext('label'): item for item in content.findall('item')}
    for label, item in every.items():
        if label in HUB_ID:
            item.insert(1, ET.fromstring('<property name="hub">%s</property>' % HUB_ID[label]))
    body = [ET.fromstring(_text(M, 25, 300, 70, X('Library'), 'wd_heading', 'FFFFFFFF'))] + ([gear] if gear is not None else rings)
    top = 150
    lists = []
    for index, (heading, ident, labels) in enumerate(SECTIONS):
        items = ''.join(ET.tostring(every[name], encoding='unicode') for name in labels if name in every)
        count = len(labels)
        card_top = top + 30
        body.append(ET.fromstring(_text(M, top, 600, 18, X(heading), 'wd_s_cap', GREY)))
        slide = ''                                                           # Watch live without a playlist: the list simply has one item and the card image is one row shorter
        card_h = LIBRARY_ROW * count
        short = card_h - LIBRARY_ROW if ident == 5001 else card_h
        card = ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s'
                '<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture border="43" colordiffuse="FF1C1C1E">%s</texture><visible>%s</visible></control>'
                '<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture border="43" colordiffuse="FF1C1C1E">%s</texture><visible>!%s</visible></control>'
                '</control>' % (M, card_top, W - 2 * M, card_h, slide, W - 2 * M, card_h, CARD, HAS_LIVE if ident == 5001 else 'true',
                                W - 2 * M, short, CARD, HAS_LIVE if ident == 5001 else 'false'))
        lines = ''.join('<control type="image"><left>110</left><top>%d</top><width>%d</width><height>1</height><texture colordiffuse="1AFFFFFF">%s</texture>%s</control>'
                        % (LIBRARY_ROW * n - 1, W - 2 * M - 110, BLACK, '<visible>%s</visible>' % HAS_LIVE if ident == 5001 else '')
                        for n in range(1, count) if True)
        card = card.replace('</control></control>', '</control>' + lines + '</control>') if False else card[:-len('</control>')] + lines + '</control>'
        body.append(ET.fromstring(card))
        up = '9305' if index == 0 else '5000'
        down = '5001' if index == 0 else '9200'
        lists.append(ET.fromstring(
            '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><onup>%s</onup><ondown>%s</ondown>%s'
            '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout><content>%s</content></control>'
            % (ident, M, card_top, W - 2 * M, card_h, up, down, slide, W - 2 * M, LIBRARY_ROW, _library_row(ident, False), W - 2 * M, LIBRARY_ROW,
               _library_row(ident, True), items)))
        top = card_top + card_h + 36
    body.extend(reversed(lists))     # Watch live (5001) before Your library (5000): with 5000 first the mouse never moved its highlight off the first row (owner photo 2026-12-17; reordered on screen, hover then followed the pointer on every row)
    focus_later(root, 'KodiLibFocus', 5000)
    return _page(root, body + _nav('library', 5000), bar)


def _scale(node, k):
    for tag in ('left', 'top', 'width', 'height'):
        for child in node.findall(tag):
            if child.text and child.text.lstrip('-').isdigit():
                child.text = str(round(int(child.text) * k))
    for child in node.findall('control'):
        _scale(child, k)


FIELD_W = 920                                       # the Search box: a pill at the left margin, not the whole page width (approved mockup)
TILE_W, TILE_H, TILE_GAP = 336, 190, 24            # genre tiles: landscape, five across 1776 (approved mockup)
RIM = 4                                            # the white focus rim, drawn inside the card


def _scale_xy(node, kx, ky):
    for tags, k in ((('left', 'width'), kx), (('top', 'height'), ky)):
        for tag in tags:
            for child in node.findall(tag):
                if child.text and child.text.lstrip('-').isdigit():
                    child.text = str(round(int(child.text) * k))
    for child in node.findall('control'):
        _scale_xy(child, kx, ky)


WATCH = 'plugin://plugin.video.kodi.ios.watch/?action=search&query='
TMDB = 'plugin://plugin.video.themoviedb.helper/?info=search&tmdb_type=%s&query='
WATCH_KIND = 'plugin://plugin.video.kodi.ios.watch/?action=search&kind=%s&query='   # the same fast search, one kind
TEXT = 'Skin.String(Windows.Search.Text)'
HAS = '!String.IsEmpty(%s)' % TEXT
RESULTS = '!String.IsEmpty(Window(Home).Property(Portrait.Search.Path))'


def _clicks(button, items):
    for old in button.findall('onclick'):
        button.remove(old)
    for condition, action in items:
        node = ET.SubElement(button, 'onclick')
        if condition:
            node.set('condition', condition)
        node.text = action


def _search(kind):
    """What a search runs for the chips: All is the watch add-on's grouped search; Movies and TV are TMDb Helper's own."""
    return WATCH if not kind else WATCH_KIND % kind


def _run(prefix):
    """Set the query and the results path from what was typed. Kodi decides a click's conditions before the keyboard closes, so these carry none:
    $INFO prints the prefix only when the typed text is not empty, so an empty box gives an empty path and the categories come back."""
    return [('', 'SetProperty(Portrait.Search.Query,$INFO[%s],home)' % TEXT),
            ('', 'SetProperty(Portrait.Search.Path,$INFO[%s,%s,],home)' % (TEXT, prefix))]


SEARCH_BOX, SEARCH_COVER = 5101, 5102
HINT = 'Shows, Movies, and More'


def _field(holder):
    """The Search box is a real text box: you type in it, no popup (owner, 2026-12-11: "why can't it just type in the box like iOS, we do not need a popup"). The shared page
    draws a button that ran Kodi's Skin.SetString, whose popup is always titled "Enter the new label". An `edit` control takes typing from the PC keyboard in place and
    draws its own hint and text; the service (`startup_loader.SearchWatch`) reads it, waits for a pause in typing and sets the query and results path, as the phone's
    native field does, and keeps Skin.String(Windows.Search.Text) the All / Movies / TV chips read. A transparent button over it sends a mouse click to the box as focus,
    because a click on an edit control itself would open Kodi's keyboard popup."""
    box = _ctl(holder, SEARCH_BOX)
    box.set('type', 'edit')
    for tag in ('onclick', 'label'):
        for old in box.findall(tag):
            box.remove(old)
    ET.SubElement(box, 'label')
    for tag, value in (('hinttext', HINT), ('heading', 'Search'), ('font', 'p_body'), ('textcolor', 'FFFFFFFF'), ('focusedcolor', 'FFFFFFFF'),
                       ('align', 'left'), ('aligny', 'center'), ('textoffsetx', 110)):
        _set(box, tag, value)
    placeholder = next(c for c in holder.iter('control') if c.findtext('label') == HINT)     # the grey words the old button needed drawn over it
    next(q for q in holder.iter() if placeholder in list(q)).remove(placeholder)
    cover = ET.fromstring('<control type="button" id="%d"><texturefocus /><texturenofocus /><label /></control>' % SEARCH_COVER)
    for tag in ('left', 'top', 'width', 'height'):
        _set(cover, tag, box.findtext(tag))
    ET.SubElement(cover, 'onclick').text = 'SetFocus(%d)' % SEARCH_BOX
    group = parent_of(holder, box)
    for node in (box, cover, group):
        _set(node, 'width', FIELD_W)
        _set(node, 'height', FIELD_H)
    _set(group, 'top', FIELD_TOP)
    _set(group, 'left', M)
    for tag, colour in (('texturefocus', 'FF2C2C2E'), ('texturenofocus', 'FF2C2C2E')):     # a 920 x 68 pill, #2C2C2E
        tex = box.find(tag)
        if tex is not None:
            tex.set('border', str(FIELD_H // 2))
            tex.set('colordiffuse', colour)
            tex.text = tex.text.replace('pill_124', 'pill_72')
    for node in group.findall('control'):                   # the magnifier: 26 wide at 28, centred
        if node is not box and node.get('type') == 'image':
            for tag, value in (('left', 28), ('width', 26), ('height', 26), ('top', (FIELD_H - 26) // 2)):
                _set(node, tag, value)
    _set(box, 'textoffsetx', 70)
    for old in box.findall('hinttext'):                     # the grey words are drawn by hand (below): they show while the box is empty, focused or not
        box.remove(old)
    parent = group
    parent.insert(list(parent).index(box) + 1, cover)
    ring = ET.fromstring('<control type="image"><left>-3</left><top>-3</top><width>%d</width><height>%d</height><texture border="37" colordiffuse="FF0A84FF">special://skin/extras/portrait/pill_72.png</texture>'
                         '<visible>Control.HasFocus(%d)</visible></control>' % (FIELD_W + 6, FIELD_H + 6, SEARCH_BOX))
    parent.insert(list(parent).index(box), ring)             # the blue focus ring of the mockup, behind the box
    parent.append(ET.fromstring(_text(70, 0, FIELD_W - 100, FIELD_H, X('Search movies and shows'), 'wd_body', '73EBEBF5',
                                      '<visible>String.IsEmpty(Control.GetLabel(%d).index(1))</visible>' % SEARCH_BOX)))


def parent_of(holder, node):
    return next(q for q in holder.iter() if node in list(q))



CHIP_TOP = 240
FIELD_TOP, FIELD_H = 148, 68
GRID = 5201                                                  # Movies / TV Shows results: a poster grid
MOVIES_ROW, SHOWS_ROW = 5200, 5202                           # All: two horizontal poster rows
ALL = 'String.IsEmpty(Window(Home).Property(Portrait.Search.Type))'
QUERY = 'Window(Home).Property(Portrait.Search.Query)'
EMPTY = 'String.IsEmpty(Control.GetLabel(%d))' % SEARCH_BOX if False else None
POSTER_W, POSTER_H = 168, 252
CELL_W, CELL_H = 192, 320                                    # 168 + 24 gap across, 296 + 24 gap down (the mockup)
MASK = 'special://skin/extras/portrait/poster_mask.png'
GREY = '99EBEBF5'                                            # rgba(235,235,245,.6)
EXTRA_GENRES = (('Western', 37, 10768), ('Romance', 10749, 10764), ('Thriller', 53, 80))   # name, TMDb genre, an existing tile picture to borrow


def _art(left, top, width, height, texture, colour='', extra=''):
    attr = ' colordiffuse="%s"' % colour if colour else ''
    return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s'
            '<aspectratio>scale</aspectratio><texture background="true" diffuse="%s"%s>%s</texture></control>' % (left, top, width, height, extra, MASK, attr, texture))


def _text(left, top, width, height, text, font, colour, extra='', align='left'):
    return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
            '<align>%s</align><aligny>center</aligny><scroll>false</scroll>%s<label>%s</label></control>' % (left, top, width, height, font, colour, align, extra, text))


def _poster_cell(focused, ident):
    """A poster as in the mockup: 168 x 252, name in one line (17 pt bold) and the year (15 pt grey) under it; the white 4 pt rim sits outside the poster
    (the cell leaves 4 pt for it) and shows only while this container has focus."""
    has = '<visible>Control.HasFocus(%d)</visible>' % ident
    lost = '<visible>!Control.HasFocus(%d)</visible>' % ident
    xml = _art(RIM, RIM, POSTER_W, POSTER_H, BLACK, 'FF1C1C1E')
    if focused:
        xml += _art(0, 0, POSTER_W + 2 * RIM, POSTER_H + 2 * RIM, BLACK, 'FFFFFFFF', has)
        xml += _art(RIM, RIM, POSTER_W, POSTER_H, '$INFO[ListItem.Art(poster)]', '', has)
        xml += _art(RIM, RIM, POSTER_W, POSTER_H, '$INFO[ListItem.Art(poster)]', '', lost)
    else:
        xml += _art(RIM, RIM, POSTER_W, POSTER_H, '$INFO[ListItem.Art(poster)]')
    xml += _text(RIM, RIM + POSTER_H + 6, POSTER_W, 20, '$INFO[ListItem.Label]', 'wd_s_name', 'FFFFFFFF')
    xml += _text(RIM, RIM + POSTER_H + 22, POSTER_W, 18, '$INFO[ListItem.Year]', 'wd_s_year', GREY)
    return xml


def _poster_container(kind, ident, left, top, width, height, content, up, down, visible):
    """A container of posters (`list` = a horizontal row, `panel` = the grid). Clicks stay the container's own (a TMDb Helper item opens its page)."""
    layouts = '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>' % (
        CELL_W, CELL_H, _poster_cell(False, ident), CELL_W, CELL_H, _poster_cell(True, ident))
    orientation = 'horizontal' if kind == 'list' else 'vertical'
    return ET.fromstring(
        '<control type="%s" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>%s</orientation>'
        '<scrolltime tween="cubic" easing="out">300</scrolltime><preloaditems>2</preloaditems><onup>%s</onup><ondown>%s</ondown><visible>%s</visible>%s'
        '<content target="videos">%s</content></control>' % (kind, ident, left, top, width, height, orientation, up, down, visible, layouts, content.replace('&', '&amp;')))


def _tiles(holder):
    """The genre tiles as the mockup draws them: landscape 336 x 190, five across with 24 between, the name bottom-left on a darkening scrim, a 4 pt white rim
    on the focused one. The shared grid is three portrait tiles across (308 x 462); its pictures and tint are scaled to the card. The mockup's last three genres
    (Western, Romance, Thriller) are added as tiles of their own."""
    panel = _ctl(holder, 5100)
    kx, ky = TILE_W / 308.0, TILE_H / 462.0
    for layout in panel.findall('itemlayout') + panel.findall('focusedlayout'):
        layout.set('width', str(TILE_W + TILE_GAP))
        layout.set('height', str(TILE_H + TILE_GAP))
        group = layout.find('control')
        for anim in group.findall('animation'):
            group.remove(anim)
        for child in group.findall('control'):
            _scale_xy(child, kx, ky)
        for text in group.iter('control'):
            if text.get('type') == 'textbox':
                _set(text, 'left', 22)
                _set(text, 'top', TILE_H - 56)
                _set(text, 'width', TILE_W - 44)
                _set(text, 'height', 40)
                _set(text, 'font', 'wd_button')            # one line: "Sci-Fi & Fantasy" and "Documentary" fit whole (PC: "Documentar / y")
        if layout.tag == 'focusedlayout':
            rim = ET.fromstring(ET.tostring(group, encoding='unicode'))
            sx, sy = (TILE_W - 2 * RIM) / float(TILE_W), (TILE_H - 2 * RIM) / float(TILE_H)
            for child in rim.findall('control'):
                _scale_xy(child, sx, sy)
                _set(child, 'left', int(child.findtext('left')) + RIM)
                _set(child, 'top', int(child.findtext('top')) + RIM)
            rim.insert(0, ET.fromstring('<visible>Control.HasFocus(5100)</visible>'))
            rim.insert(1, ET.fromstring('<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture diffuse="%s">%s</texture></control>' % (
                TILE_W, TILE_H, MASK, BLACK.replace('white', 'white'))))
            plain = group
            plain.insert(0, ET.fromstring('<visible>!Control.HasFocus(5100)</visible>'))
            layout.insert(list(layout).index(plain) + 1, rim)
    _set(panel, 'top', 318)
    _set(panel, 'width', 5 * (TILE_W + TILE_GAP))            # five whole cells (the last one's gap is only room)
    items = panel.find('content')
    if items is None or not items.findall('item'):
        return
    last = items.findall('item')[-1]
    for name, genre, borrow in EXTRA_GENRES:
        item = ET.fromstring(
            '<item><label>%s</label><property name="tile">special://skin/extras/portrait/tile_%d.png</property>'
            '<property name="photo">$INFO[Window(Home).Property(Portrait.GenrePhoto.%d)]</property><property name="tint">F2%s</property>'
            '<onclick>SetProperty(Portrait.Title,%s,home)</onclick>'
            '<onclick>ActivateWindow(Videos,plugin://plugin.video.themoviedb.helper/?info=discover&amp;tmdb_type=movie&amp;with_id=True&amp;with_genres=%d&amp;sort_by=popularity.desc,return)</onclick></item>'
            % (name, borrow, genre, {'Western': 'A6702A', 'Romance': 'B0486A', 'Thriller': '2A4A6A'}[name], name, genre))
        items.insert(list(items).index(last) + 1, item)
        last = item


def _chips(holder):
    """All / Movies / TV Shows under the box: 44 high, 20 pt, the chosen one white with black words, the others #2C2C2E (the mockup)."""
    group = next(g for g in holder.iter('control') if g.get('type') == 'group' and g.find('control') is not None and g.find('control').get('id') == '5210')
    _set(group, 'top', CHIP_TOP)
    group.find('visible').text = RESULTS
    x = M
    widths = {'All': 76, 'Movies': 114, 'TV Shows': 128}                 # the word plus 24 each side
    extras = []
    for node in list(group.findall('control')):
        if node.get('type') == 'button':
            word = node.findtext('label')
            width = max(widths[word], widest(word, 20) + 40)
            node.find('label').text = ''
            tex_pair = (node.find('texturefocus'), node.find('texturenofocus'))
            for tex, colour in zip(tex_pair, ('FF3A3A3C', 'FF2C2C2E')):
                tex.set('border', '22')
                tex.set('colordiffuse', colour)
                tex.text = tex.text.replace('pill_96', 'pill_56')
            _set(node, 'left', x)
            _set(node, 'width', width)
            _set(node, 'height', 44)
            _set(node, 'top', 0)
        else:                                                              # the "chosen" overlay image, drawn white
            tex = node.find('texture')
            tex.set('border', '22')
            tex.set('colordiffuse', 'FFFFFFFF')
            tex.text = tex.text.replace('pill_96', 'pill_56')
            _set(node, 'left', x)
            _set(node, 'width', width)
            _set(node, 'height', 44)
            _set(node, 'top', 0)
            chosen = node.findtext('visible')
            extras.append(_text(x, 0, width, 44, X(word), 'wd_s_chip', 'FF000000', '<visible>%s</visible>' % chosen.replace('&', '&amp;'), 'center'))
            extras.append(_text(x, 0, width, 44, X(word), 'wd_s_chip', 'FFFFFFFF', '<visible>!%s</visible>' % chosen.replace('&', '&amp;').join('[]'), 'center'))
            x += width + 12
    for xml in extras:
        group.append(ET.fromstring(xml))
    for ident, kind in (('5210', ''), ('5211', 'movie'), ('5212', 'tv')):
        chip = _ctl(holder, ident)
        old = [n.text for n in chip.findall('onclick')]
        _clicks(chip, [('', old[0])] + _run(_search(kind))[1:])
        for node in chip.findall('ondown'):
            chip.remove(node)
        for condition, target in ((ALL + ' + Integer.IsGreater(Container(%d).NumItems,0)' % MOVIES_ROW, MOVIES_ROW), (ALL, SHOWS_ROW), ('', GRID)):
            node = ET.SubElement(chip, 'ondown')
            if condition:
                node.set('condition', condition)
            node.text = str(target)
        _set(chip, 'onup', SEARCH_BOX)
    box = _ctl(holder, SEARCH_BOX)                           # owner 2026-12-20: Down out of the box did nothing once results showed (it pointed at the hidden genre grid, 5100)
    old = [n for n in box.findall('ondown')]
    for node in old:
        box.remove(node)
    typed = ET.SubElement(box, 'ondown')
    typed.set('condition', '!String.IsEmpty(%s)' % QUERY)
    typed.text = '5210'
    for node in old:
        box.append(node)


def _results(holder):
    """What shows under the chips. All: two poster rows, Movies and TV Shows, each under its own heading (from TMDb Helper's own search, as the filters use);
    Movies / TV Shows: one grid of posters nine across. All of it is drawn as the mockup's boards."""
    lst = _ctl(holder, 5200)
    parent = parent_of(holder, lst)
    position = list(parent).index(lst)
    parent.remove(lst)
    tmdb = lambda kind: '$INFO[%s,%s,]' % (QUERY, WATCH_KIND % kind)
    movies = _poster_container('list', MOVIES_ROW, M - RIM, 360 - RIM, W - M + RIM, CELL_H - 8, tmdb('movie'), 5210, SHOWS_ROW, ALL)
    shows = _poster_container('list', SHOWS_ROW, M - RIM, 732 - RIM, W - M + RIM, CELL_H - 8, tmdb('tv'), MOVIES_ROW, SHOWS_ROW, ALL)
    grid = _poster_container('panel', GRID, M - RIM, 312 - RIM, W - 2 * M + 2 * RIM, H - 312, '$INFO[Window(Home).Property(Portrait.Search.Path)]', 5210, GRID, '!' + ALL)
    ET.SubElement(grid, 'pagecontrol').text = '9911'
    new = [movies, shows, grid, ET.fromstring(_load('home').scrollbar(9911, 312, 740, '!' + ALL))]
    new.append(ET.fromstring(_text(M, 312, 600, 34, X('Movies'), 'wd_s_label', 'FFFFFFFF', '<visible>%s + Integer.IsGreater(Container(%d).NumItems,0)</visible>' % (ALL, MOVIES_ROW))))
    new.append(ET.fromstring(_text(M, 684, 600, 34, X('TV Shows'), 'wd_s_label', 'FFFFFFFF', '<visible>%s + Integer.IsGreater(Container(%d).NumItems,0)</visible>' % (ALL, SHOWS_ROW))))
    for offset, node in enumerate(new):
        parent.insert(position + offset, node)
    for node in holder.iter('visible'):                       # "Searching" and "No results" follow whichever results show
        text = node.text or ''
        if 'Container(5200)' not in text or node.getparent_is_container if False else False:
            continue
    for node in holder.iter('visible'):
        text = node.text or ''
        if text.startswith('Container(5200).IsUpdating'):
            node.text = ('[%s + [Container(%d).IsUpdating | Container(%d).IsUpdating]] | [!%s + Container(%d).IsUpdating]'
                         % (ALL, MOVIES_ROW, SHOWS_ROW, ALL, GRID))
        elif 'Container(5200).NumItems' in text and 'IsGreater' not in text:
            node.text = ('[%s + Integer.IsEqual(Container(%d).NumItems,0) + Integer.IsEqual(Container(%d).NumItems,0) + !Container(%d).IsUpdating + !Container(%d).IsUpdating] | '
                         '[!%s + Integer.IsEqual(Container(%d).NumItems,0) + !Container(%d).IsUpdating]'
                         % (ALL, MOVIES_ROW, SHOWS_ROW, MOVIES_ROW, SHOWS_ROW, ALL, GRID, GRID))
    for label in holder.iter('control'):
        if label.get('type') == 'label' and label.findtext('label') == 'Results':
            label.find('visible').text = 'false'


def search_xml(portrait, home=None):
    """Search: the shared page with the margin at 72, every content width stretched to the screen, no bell, tile grid five across."""
    root = ET.fromstring(portrait)
    rings = _rings(root, home, SEARCH_BOX)
    gear = None if rings else _gear(root)
    bar = _bar(root)
    column = root.find('controls').findall('control')[-1]
    body = [c for c in column if not (c.tag == 'control' and c.get('type') == 'image' and c.findtext('texture', '').endswith('white.png') and c.findtext('height') == '2090')]
    holder = ET.fromstring('<control type="group"><left>0</left><top>0</top><width>%d</width><height>%d</height></control>' % (W, H))
    holder.extend(body)
    for node in holder.iter('control'):
        if node is gear or node.get('type') == 'image' and node.findtext('width') in ('108', '128'):
            continue
        if node.findtext('left') == '54':
            node.find('left').text = str(M)
        if node.findtext('width') in ('972', '1026'):
            node.find('width').text = str(W - 2 * M)
    _tiles(holder)
    _field(holder)
    _results(holder)
    _chips(holder)
    for node in holder.iter('control'):                      # the page title at the mockup's size
        if node.get('type') == 'label' and node.findtext('font') == 'p_large':
            _set(node, 'font', 'wd_heading')      # every page title the same size, clear of the menu (board pages-03)
            _set(node, 'top', 25)
            _set(node, 'left', 156)      # clear of the back arrow, which ends at 144 (the title sat under it in every language)
            _set(node, 'height', 70)
    holder.append(ET.fromstring(_text(M, 262, 700, 34, X('Browse by genre'), 'wd_s_label', 'FFFFFFFF', '<visible>String.IsEmpty(Window(Home).Property(Portrait.Search.Path))</visible>')))
    focus = root.find('defaultcontrol')
    if focus is not None:
        focus.text = str(SEARCH_BOX)
    holder.extend(rings)
    holder.extend(_nav('search', SEARCH_BOX))
    home_ui = _load('home')
    own_tab = home_ui.NAV_BASE + next(place for place, key, _, _ in home_ui.TABS if key == 'search')
    for ident in (SEARCH_BOX, SEARCH_COVER):      # up to this page's own tab; with no way named the arrow keys' step (dpad.py) took the first one, Home (PC, 2026-12-31)
        _set(_ctl(holder, ident), 'onup', own_tab)
    focus_later(root, 'KodiSearchFocus', SEARCH_BOX)
    return _page(root, [holder], bar)


def _keep(skin, name):
    target = Path(skin) / '1080i' / name
    backup = Path(skin) / ('windows-original-' + name)
    if target.is_file() and not backup.is_file():
        backup.write_bytes(target.read_bytes())


def install(skin):
    skin = Path(skin)
    done = []
    for name in PAGES:
        source = skin / 'portrait' / name
        if not source.is_file():
            continue
        _keep(skin, name)
        build = library_xml if name == PAGES[0] else search_xml
        home = skin / 'portrait' / 'Home.xml'
        (skin / '1080i' / name).write_text(build(source.read_text(encoding='utf-8'), home.read_text(encoding='utf-8') if home.is_file() else None), encoding='utf-8')
        done.append(name)
    for name in OVERLAYS:
        target = skin / '1080i' / name
        if target.is_file():
            _keep(skin, name)
            original = (skin / ('windows-original-' + name)).read_text(encoding='utf-8')   # always start from the stock file
            target.write_text(free_overlay(original), encoding='utf-8')
            done.append(name)
    return done
