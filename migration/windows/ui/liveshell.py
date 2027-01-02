"""Windows-only: the Live page wears the same top bar as Home, Movies, TV, Library and Search (stage 1 of the Live tab, owner order 2026-12-17).

The page keeps its own controls and ids (tab list 9210, Edit 9003, the sections, the shared scripts). What changes is the frame: the back arrow's picture is gone (Esc and
Backspace still go back, through the page's own code; the old button 9001 is taken out and every `onup` / `onleft` that named it goes to the Live tab), the title is the big page title at the left like
Library, the Home pill of tabs (Home, Movies, Live in blue, TV, Library, Search) and the three rings (bell, settings, exit) are drawn on top, and Edit sits at the right
end of the tab row. Windows only: it runs in windows_apply_ui, the phone page is not touched.
"""
from pathlib import Path
import reimagined_wordsui
import importlib.util
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
M = 72
TABS = 9210
EDIT = 9003
EDIT_W = 250
NAV_LIVE = 9303        # NAV_BASE + the place of Live in the shared tab list (Home, Movies, Live, ...): home.NAV_BASE + index
TITLE_FONT = 'wd_heading'                      # the page's name: the same size and place as on Home, Movies and TV


def _load(name):
    spec = importlib.util.spec_from_file_location('windows_' + name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ctl(root, ident):
    return next((c for c in root.iter('control') if c.get('id') == str(ident)), None)


def _parent(root, node):
    return next(h for h in root.iter() if node in list(h))


def _set(node, tag, value):
    child = node.find(tag)
    if child is None:
        child = ET.SubElement(node, tag)
    child.text = str(value)


CARD_W, CARD_H = 1100, 340                    # the Continue watching card: 972 x 547 on the phone, 1100 x 340 here (design round 4: a wide card with room beside it for Quick switch, not a full-width banner)
CARD_FONTS = {'p_title': 'p_h3', 'p_h3': 'wd_button', 'p_cap': 'wd_caption', 'p_pill': 'wd_caption'}


def _scaled(node, kx, ky=None):
    ky = kx if ky is None else ky
    for tag, k in (('left', kx), ('top', ky), ('width', kx), ('height', ky)):
        for child in node.findall(tag):
            text = (child.text or '').strip()
            if text.lstrip('-').isdigit():
                child.text = str(round(int(text) * k))


def shrink_card(root, ident=9501, width=CARD_W, height=CARD_H, fonts=CARD_FONTS):
    """Size the list's card layouts to width x height (the phone's card is 972 x 547), the list box and its section's height with them; the big fonts step down."""
    lst = _ctl(root, ident)
    if lst is None:
        return
    layouts = lst.findall('itemlayout') + lst.findall('focusedlayout')
    kx, ky = width / int(layouts[0].get('width')), height / int(layouts[0].get('height'))
    for layout in layouts:
        layout.set('width', str(width))
        layout.set('height', str(height))
        for node in layout.iter('control'):
            font = node.find('font')
            if font is not None and font.text in fonts:
                font.text = fonts[font.text]
            texture = node.findtext('texture') or ''
            if (node.get('type') == 'image' and ('pill_' in texture or 'dot.png' in texture)) or (node.get('type') == 'label' and node.findtext('label') in ('Watch', 'LIVE')):
                _scaled(node, kx, ky)                              # a pill or dot keeps its shape: position follows the card, size follows its height
                for tag in ('width', 'height'):
                    for child in node.findall(tag):
                        child.text = str(round(int(child.text) / kx * ky)) if tag == 'width' else child.text
                if node.get('type') == 'image' and 'pill_' in texture:
                    shape = node.find('texture')                   # the pill_72 capsule with a half-height border: its ends stay round at any size
                    shape.text = 'special://skin/extras/portrait/pill_72.png'
                    shape.set('border', str(int(node.findtext('height')) // 2))
                continue
            if node.get('type') == 'image' and 'Art(thumb)' in texture:
                w, h = round(int(node.findtext('width')) * ky), round(int(node.findtext('height')) * ky)
                for tag, value in (('width', w), ('height', h), ('left', (width - w) // 2), ('top', (height - h) // 2)):
                    _set(node, tag, value)
                continue
            _scaled(node, kx, ky)
    old = int(lst.findtext('height'))
    _set(lst, 'height', height)
    _set(lst, 'width', 1920 - 2 * M)
    section = _parent(root, lst)
    _set(section, 'height', int(section.findtext('height')) - (old - height))


QUICK = 9506
QUICK_X = M + CARD_W + 56
QUICK_W = 1920 - M - QUICK_X
ROW = 113


def _row(focused):
    ring = ('<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture border="28" colordiffuse="%s">special://skin/extras/portrait/pill_72.png</texture></control>'
            % (QUICK_W, ROW - 8, 'FF2C2C2E' if focused else 'FF1C1C1E'))
    logo = ('<control type="image"><left>16</left><top>16</top><width>120</width><height>%d</height><aspectratio>keep</aspectratio><texture>$INFO[ListItem.Art(thumb)]</texture>'
            '<visible>!String.IsEmpty(ListItem.Art(thumb))</visible></control>' % (ROW - 40))
    name = ('<control type="label"><left>156</left><top>14</top><width>%d</width><height>40</height><font>wd_button</font><textcolor>FFFFFFFF</textcolor><label>$INFO[ListItem.Label]</label></control>'
            % (QUICK_W - 190))
    show = ('<control type="label"><left>156</left><top>54</top><width>%d</width><height>36</height><font>wd_caption</font><textcolor>99EBEBF5</textcolor><label>$INFO[ListItem.Label2]</label></control>'
            % (QUICK_W - 190))
    return ring + logo + name + show


def quick_switch(root, ident=QUICK):
    """Quick switch (design round 4): the last three channels as compact rows beside the Continue watching card."""
    card = _ctl(root, 9501)
    if card is None or _ctl(root, ident) is not None:
        return
    section = _parent(root, card)
    lays = ''.join('<%s width="%d" height="%d">%s</%s>' % (tag, QUICK_W, ROW, _row(tag == 'focusedlayout'), tag) for tag in ('itemlayout', 'focusedlayout'))
    xml = ('<control type="group"><control type="label"><left>%d</left><top>26</top><width>%d</width><height>70</height><font>wd_s_title</font><textcolor>FFFFFFFF</textcolor>'
           '<label>Quick switch</label><visible>!String.IsEmpty(Window().Property(sec.quick))</visible></control>'
           '<control type="list" id="%d"><left>%d</left><top>118</top><width>%d</width><height>%d</height><orientation>vertical</orientation><scrolltime>200</scrolltime>%s'
           '<onleft>9501</onleft><onup>9501</onup><visible>!String.IsEmpty(Window().Property(sec.quick))</visible><content/></control></control>'
           % (QUICK_X, QUICK_W, ident, QUICK_X, QUICK_W, ROW * 3, lays))
    section.append(ET.fromstring(xml))
    card.append(ET.fromstring('<onright>%d</onright>' % ident))


# Board pages-01 (approved by Sir 2026-12-26): Your Channels are squares, 234, one every 257, seven in view; channel cards 426 x 240, one every 450, four. A section is its
# title 20 under the section's top and its pictures 68 under the title. Sections: 366 (squares) and 414 (cards) apart.
SQUARE, SQUARE_STEP, SQUARES = 234, 257, 7
CARD, CARD_PIC, CARD_STEP, CARDS = 426, 240, 450, 4
RING, HEAD, PICS = 10, 20, 88
SQUARE_ROW, CARD_ROW = 366, 414
CARD_CELL = 336                                # a card with its two lines, and the room for the ring above it


def _picture(ident, focused, x, w, h, radius, logo_w, logo_h, ring, still=False):
    pic = 'special://skin/extras/portrait/'
    logo, frame = '!String.IsEmpty(ListItem.Art(thumb))', '!String.IsEmpty(ListItem.Art(fanart))'
    y = RING
    out = ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture border="%d" colordiffuse="FF2C2C2E">%sround_s.png</texture></control>'
           % (x, y, w, h, radius, pic))
    out += ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><aspectratio>keep</aspectratio><texture background="true">$INFO[ListItem.Art(thumb)]</texture>'
            '<visible>%s</visible></control>' % (x + (w - logo_w) // 2, y + (h - logo_h) // 2, logo_w, logo_h, logo))
    out += ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><align>center</align><aligny>center</aligny><font>wd_s_title</font><textcolor>FFFFFFFF</textcolor>'
            '<label>$INFO[ListItem.Property(initials)]</label><visible>!%s</visible></control>' % (x, y, w, h, logo))
    if still:                                  # the guide's picture of what is on, when there is one
        out += ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><aspectratio>scale</aspectratio>'
                '<texture background="true" diffuse="%sthumb_mask.png">$INFO[ListItem.Art(fanart)]</texture><visible>%s</visible></control>' % (x, y, w, h, pic, frame))
    if focused:
        out += ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture>%s%s</texture><visible>Control.HasFocus(%d)</visible></control>'
                % (x - RING, y - RING, w + 2 * RING, h + 2 * RING, pic, ring, ident))
    return out


def _words(x, y, w, h, text, colour='FFFFFFFF', align='left', font='wd_v12_small'):
    return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>%s</align><aligny>center</aligny>'
            '<scroll>false</scroll><label>%s</label></control>' % (x, y, w, h, font, colour, align, text))


def _square(ident, focused):
    x = (SQUARE_STEP - SQUARE) // 2
    return _picture(ident, focused, x, SQUARE, SQUARE, 40, 170, 140, 'live_ring_square.png') + _words(x, RING + SQUARE + 10, SQUARE, 34, '$INFO[ListItem.Label]', align='center')


def _channel(ident, focused):
    x = (CARD_STEP - CARD) // 2
    y = RING + CARD_PIC + 12
    return (_picture(ident, focused, x, CARD, CARD_PIC, 26, 280, 150, 'live_ring_card.png', still=True) + _words(x, y, CARD, 36, '$INFO[ListItem.Label]') +
            _words(x, y + 35, CARD, 34, '$INFO[ListItem.Property(under)]', '99EBEBF5'))


def _layouts(lst, cell, width, height):
    for layout in lst.findall('itemlayout') + lst.findall('focusedlayout'):
        for child in list(layout):
            layout.remove(child)
        layout.set('width', str(width))
        layout.set('height', str(height))
        layout.extend(ET.fromstring('<g>%s</g>' % cell(int(lst.get('id')), layout.tag == 'focusedlayout')))


def head_row(section):
    """A section's title and See all, on the board's line: the same size as a row's title on Home."""
    for node in section.findall('control'):
        text = node.findtext('label') or ''
        if node.get('type') == 'label' and '.title)' in text:
            for tag, value in (('top', HEAD), ('height', 52), ('font', 'wd_heading')):
                _set(node, tag, value)
        elif node.get('type') == 'button' and text == 'See all':
            for tag, value in (('top', HEAD - 6), ('height', 64), ('font', 'wd_v12_text')):
                _set(node, tag, value)


def your_channels(root, ident=9502):
    """Your Channels: the channel's logo on a square, its name under it, as many as the person has (the arrows move seven)."""
    lst = _ctl(root, ident)
    if lst is None:
        return
    _layouts(lst, _square, SQUARE_STEP, SQUARE_ROW - PICS + RING)
    for tag, value in (('left', M - (SQUARE_STEP - SQUARE) // 2), ('top', PICS - RING), ('width', SQUARE_STEP * SQUARES), ('height', SQUARE_ROW - PICS + RING)):
        _set(lst, tag, value)
    section = _parent(root, lst)
    _set(section, 'height', SQUARE_ROW)
    head_row(section)
    section.append(ET.fromstring('<control type="group"><top>%d</top>%s</control>' % (HEAD, _load('home').arrows(ident))))
    note = ET.fromstring('<control type="label"><left>%d</left><top>%d</top><width>1400</width><height>60</height><font>wd_button</font><textcolor>99EBEBF5</textcolor>'
                         '<label>No channels yet. Choose channels with Edit.</label><visible>!String.IsEmpty(Window().Property(favs.empty))</visible></control>' % (M, PICS))
    section.append(note)


def channel_cards(root, first=9510, count=7, everything=9531):
    """Each category block on For You (News, Movies, ...) is its title, See all and one row of four cards; a category's own tab is the same cards, four across, all of them."""
    column = _ctl(root, 9300)
    for ident in range(first, first + count):
        lst = _ctl(root, ident)
        if lst is None:
            continue
        _layouts(lst, _channel, CARD_STEP, CARD_CELL)
        for tag, value in (('left', M - (CARD_STEP - CARD) // 2), ('width', CARD_STEP * CARDS), ('height', CARD_CELL)):
            _set(lst, tag, value)
        section = _parent(root, lst)
        _set(section, 'height', CARD_CELL)
        title = list(column)[list(column).index(section) - 1]
        _set(title, 'height', CARD_ROW - CARD_CELL)
        head_row(title)
    whole = _ctl(root, everything)
    if whole is not None:
        _layouts(whole, _channel, CARD_STEP, CARD_CELL + 10)
        for tag, value in (('left', M - (CARD_STEP - CARD) // 2), ('width', CARD_STEP * CARDS)):
            _set(whole, tag, value)
        to_the_foot(whole)


def to_the_foot(lst):
    """A list drawn past the bottom of the screen counts the rows down there as shown and never scrolls to them: it ends at the screen's foot."""
    for node in lst.findall('height'):
        lst.remove(node)
    if lst.find('bottom') is None:
        lst.insert(0, ET.fromstring('<bottom>0</bottom>'))


def other_heads(root):
    """Continue watching (with Quick switch beside it) and Local news: not on the board, so they keep what they show; their titles and gaps follow the others."""
    card, local = _ctl(root, 9501), _ctl(root, 9401)
    if card is not None:
        section = _parent(root, card)
        head_row(section)
        _set(card, 'top', PICS)
        _set(section, 'height', PICS + int(card.findtext('height')) + 24)
        for node in _parent(root, _ctl(root, QUICK)).findall('control'):
            _set(node, 'top', PICS if node.get('id') else HEAD)
            if not node.get('id'):
                _set(node, 'height', 52)
                _set(node, 'font', 'wd_heading')
    if local is not None:
        section = _parent(root, local)
        head_row(section)
        for node in section.findall('control'):
            if 'local.sub' in (node.findtext('label') or ''):
                for tag, value in (('top', 74), ('height', 34), ('font', 'wd_caption')):
                    _set(node, tag, value)
        _set(section, 'height', 118)


TAB0, TAB_MAX = 9600, 10                       # live.py uses the same: 9600 + 40 x (the tight row) + 20 x (the chosen look) + the tab's place
CHOSEN_IN = 10                                 # + the tab's place: the group around the chosen word, hidden with it
TO_FOR_YOU = TAB0 + 80                         # where Back leads: nobody sees it, it puts the focus on the For You word
ROW = 30                                       # the row itself: without a number Kodi takes its 'noop' for its own number 0, and Left on the first word went round to the last
TAB_TOP, TAB_H = 360, 97                       # 210 on the screen (the body is lifted 150); the line under the chosen word is the last 5


def after_tab(tight):
    """Right of a tab row. Kodi gives every word in a row its neighbours in the row as Left and Right, whatever the page says (CGUIControlGroupList::AddControl), and every tab is there twice, grey
    and chosen: the marker stood on the hidden twins and on the empty places, nothing lit up and each tab took two presses (Laptop tester, 2026-12-31). A hidden group is passed over, so
    the chosen word, which must be able to take the focus while hidden, stands in a group of its own (CHOSEN_IN). In there it has the row's own Right: from the chosen word to the next
    tab, from the last tab to the search."""
    first = TAB0 + 40 * tight
    return (''.join('<onright condition="Control.HasFocus(%d) + !String.IsEmpty(Window().Property(tab.%d))">%d</onright>' % (first + 20 + n, n + 1, first + n + 1) for n in range(TAB_MAX - 1)) +
            '<onright>%d</onright>' % SEARCH)


def tab_words(root):
    """The tabs as words, each as wide as it is (74 apart, or closer and smaller when all the categories would not fit), a white line exactly under the chosen one. A list
    draws every item equally wide, so these are buttons; live.py fills tab.0 .. tab.9 and tab.on. The group keeps the list's number 9210: every key that led there still does."""
    old = _ctl(root, TABS)
    holder = _parent(root, old)
    ways = ''.join(ET.tostring(n, encoding='unicode') for n in old if n.tag in ('onup', 'ondown'))
    rows = ''
    for tight, (gap, font) in enumerate(((74, 'wd_tab'), (40, 'wd_action'))):
        buttons = ''
        for n in range(TAB_MAX):
            for chosen in (0, 1):
                word = ('<control type="button" id="%d"><width min="30" max="600">auto</width><height>%d</height><font>%s</font><label>$INFO[Window().Property(tab.%d)]</label>'
                            '<align>center</align><aligny>center</aligny><textoffsetx>0</textoffsetx><textcolor>%s</textcolor><focusedcolor>FF4FA8FF</focusedcolor>%s'
                            '<visible%s>!String.IsEmpty(Window().Property(tab.%d)) + %sString.IsEqual(Window().Property(tab.on),%d)</visible></control>'
                            % (TAB0 + 40 * tight + 20 * chosen + n, TAB_H, font, n, 'FFFFFFFF' if chosen else 'FF8E8E93',
                               '<texturefocus>special://skin/extras/portrait/live_tab_on.png</texturefocus><texturenofocus>special://skin/extras/portrait/live_tab_on.png</texturenofocus>' if chosen
                               else '<texturefocus /><texturenofocus />',
                               # the chosen look gets the focus in the moment before it is drawn (a press, Back); the grey one keeps it in the moment after it is pressed, or Kodi puts it
                               # on the page's first control (GUIWindow.cpp DoProcess), but cannot be reached while it is hidden
                               ' allowhiddenfocus="%s"' % ('true' if chosen else 'Control.HasFocus(%d)' % (TAB0 + 40 * tight + n)),
                               n, '' if chosen else '!', n))
                buttons += ('<control type="grouplist" id="%d"><width min="30" max="600">auto</width><height>%d</height><orientation>horizontal</orientation><itemgap>0</itemgap>%s'
                            '<visible>String.IsEqual(Window().Property(tab.on),%d)</visible>%s</control>' % (TAB0 + 40 * tight + CHOSEN_IN + n, TAB_H, ways, n, word) if chosen else word)
        rows += ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%s</width><height>%d</height><orientation>horizontal</orientation><itemgap>%d</itemgap><scrolltime>200</scrolltime>%s<onleft>noop</onleft>%s'
                 '<visible>%sString.IsEmpty(Window().Property(tabs.tight))</visible>%s</control>' % (TAB0 + 40 * tight + ROW, M, TAB_TOP, old.findtext('width'), TAB_H, gap, ways, after_tab(tight), '!' if tight else '', buttons))
    group = ET.fromstring('<control type="group" id="%d">%s</control>' % (TABS, rows))
    holder.insert(list(holder).index(old), group)
    holder.remove(old)
    for rule in holder.findall('control'):
        if rule.get('type') == 'image' and rule.findtext('height') == '2':
            _set(rule, 'top', TAB_TOP + 92)
            _set(rule, 'left', M)
            _set(rule, 'width', 1920 - 2 * M)


def messages(root):
    """"Can't load your playlist", "No playlist yet", "No channels selected": in the middle of the wide page and wholly on it (they stood a third of the way across, the link below the foot)."""
    for ident in (9106, 9108, 9109):
        button = _ctl(root, ident)
        if button is None:
            continue
        group = _parent(root, _parent(root, button))
        for node in group.findall('control'):
            _set(node, 'top', int(node.findtext('top')) - 230)
            if int(node.findtext('width') or 0) < 1000:
                _set(node, 'left', 960 - int(node.findtext('width')) // 2)


def pictures():
    show = _load('show')
    line = _load('home').p.png(8, TAB_H, lambda x, y: (255, 255, 255, 255 if y >= 92 else 0))
    return {'live_ring_square.png': show.ring_picture(SQUARE, SQUARE, 40), 'live_ring_card.png': show.ring_picture(CARD, CARD_PIC, 26), 'live_tab_on.png': line}


SEARCH = 9004


def search_icon(root, edit_group):
    """The search icon beside Edit (design round 4): it opens the channel chooser on All channels, where the search box is."""
    if _ctl(root, SEARCH) is not None:
        return
    extra = max(0, reimagined_wordsui.widest('Edit', 30) - 80)     # "Bearbeiten" is wider than the box Edit had and ran over the icon
    icon = ET.fromstring('<control type="image"><left>%d</left><top>11</top><width>56</width><height>56</height><aspectratio>keep</aspectratio>'
                         '<texture colordiffuse="FFEBEBF5">special://skin/extras/icons/search.png</texture></control>' % (94 - extra))
    button = ET.fromstring('<control type="button" id="%d"><left>%d</left><top>0</top><width>84</width><height>78</height><label /><texturefocus /><texturenofocus />'
                           '<animation effect="fade" start="100" end="65" time="0" condition="Control.HasFocus(%d)">Conditional</animation>'
                           '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown>%d</ondown></control>' % (SEARCH, 80 - extra, SEARCH, TABS, EDIT, NAV_LIVE, TABS))
    edit_group.append(icon)
    edit_group.append(button)
    _set(_ctl(root, EDIT), 'left', 170 - extra)
    _set(_ctl(root, EDIT), 'width', 80 + extra)
    for child in _ctl(root, EDIT).findall('onleft'):
        child.text = str(SEARCH)
    tabs = _ctl(root, TABS)
    if tabs.find('onright') is None:
        ET.SubElement(tabs, 'onright').text = str(SEARCH)
    else:
        tabs.find('onright').text = str(SEARCH)


def wide_local_rows(root, first=9503, count=3, extra=1776 - 972):
    """Local news rows across the whole wide page: the picture stays at the left, the words get the room, the chevron and the divider move to the far edge."""
    for ident in range(first, first + count):
        lst = _ctl(root, ident)
        if lst is None:
            continue
        for layout in lst.findall('itemlayout') + lst.findall('focusedlayout'):
            layout.set('width', str(int(layout.get('width')) + extra))
            for node in layout.iter('control'):
                left, width, height = (int(node.findtext(t) or 0) for t in ('left', 'width', 'height'))
                if node.get('type') == 'image' and height <= 4 and width >= 900:
                    _set(node, 'width', width + extra)               # the divider line
                elif left >= 880:
                    _set(node, 'left', left + extra)                  # the chevron
                elif node.get('type') in ('label', 'textbox') and left > 200 and width > 400:
                    _set(node, 'width', width + extra)               # the words
        _set(lst, 'width', 1920 - 2 * M + 18)


def _prop(key, value=None):
    return '!String.IsEmpty(Window().Property(%s))' % key if value is None else 'String.IsEqual(Window().Property(%s),%s)' % (key, value)


def _tab(name, *more):
    return ' + '.join([_prop('state', 'ok'), _prop('tab', name)] + list(more))


# Where Down leads from the tab row: the first line whose condition holds.
INTO = [(_prop('state', 'empty'), 9109), (_prop('state', 'none'), 9108), (_prop('state', 'error'), 9106),
        (_tab('cat', 'Integer.IsGreater(Container(9531).NumItems,0)'), 9531),
        (_tab('local', _prop('sec.localpage')), 9530), (_tab('local', _prop('local.empty', 'true')), 9125), (_tab('local'), 9120),
        (_tab('foryou', _prop('sec.cont')), 9501), (_tab('foryou', _prop('sec.favs')), 9502), (_tab('foryou'), 9401)]
LIVE_ON = 'Skin.HasSetting(Portrait.HasLive) + !Skin.HasSetting(Portrait.TabOff.live)'
AREA_DOWN = [(_prop('sec.localpage'), 9530), (_prop('local.empty', 'true'), 9125)]
STAY = [('', 'noop')]
UP_TO_TABS = [('', TABS)]


def arrow_keys(root, first_pill):
    """The arrows between the tab row and what the chosen tab shows. The keyboard step (dpad.py) links a control to its eight nearest only: the tab row's eight were all parts of For You, so Down
    went nowhere on Local, News and the other tabs, and Up did not lead out of their lists (Laptop tester, 2026-12-31). It leaves alone what is set here.
    Kodi passes over a target that cannot take the focus and goes on with that target's own arrow. So the tab row's group has the arrows as well: Sports' Live channels and the messages have no tabs."""
    up = [(LIVE_ON, NAV_LIVE), ('', first_pill)]
    ways = {9530: (UP_TO_TABS, STAY, STAY, [('', 9120)]), 9531: (UP_TO_TABS, STAY, STAY, STAY), 9120: (UP_TO_TABS, AREA_DOWN, AREA_DOWN, None), 9125: ([('', 9120)], STAY, STAY, STAY),
            9106: (UP_TO_TABS, [('', 9107)], STAY, STAY), 9107: ([('', 9106)], STAY, STAY, STAY), 9108: (UP_TO_TABS, STAY, STAY, STAY), 9109: (UP_TO_TABS, STAY, STAY, STAY)}
    tabs = _ctl(root, TABS)
    todo = [(node, (up, INTO, None, None)) for node in [tabs] + [g for g in tabs.iter('control') if g.get('type') == 'grouplist']] + [(_ctl(root, ident), four) for ident, four in ways.items()]
    for node, four in todo:
        for tag, targets in zip(('onup', 'ondown', 'onleft', 'onright'), four):
            if node is None or targets is None:
                continue
            for old in node.findall(tag):
                node.remove(old)
            for condition, target in targets:
                ET.SubElement(node, tag, **({'condition': condition} if condition else {})).text = str(target)


def back_to_tabs(root):
    """Back on another tab shows For You (live.py). The list that is hidden then kept the focus: the arrows moved in it unseen, and Enter would have started a channel nobody sees (real keys, 2026-12-31).
    Kodi runs a control's onback before the page's script hears of the key: the focus goes to the For You word that is about to be drawn as the chosen one (it takes the focus while hidden).
    Its group is hidden still, and a key's way does not lead into a hidden group (GetFirstFocusableControl), a SetFocus does: so the way leads to TO_FOR_YOU, which does that."""
    other = '%s + !%s + %s' % (_prop('state', 'ok'), _prop('tab', 'foryou'), 'String.IsEmpty(Window().Property(solo))')
    words = [c for c in _ctl(root, TABS).iter('control') if c.get('type') == 'button']      # each word: Kodi asks the control that has the focus, not its row
    for node in words + [_ctl(root, ident) for ident in (9120, 9125, 9530, 9531)]:
        if node is not None:
            ET.SubElement(node, 'onback', condition=other).text = str(TO_FOR_YOU)
    tabs = _ctl(root, TABS)
    holder = _parent(root, tabs)
    holder.insert(list(holder).index(tabs) + 1, ET.fromstring(
        '<control type="button" id="%d"><left>0</left><top>0</top><width>1</width><height>1</height><label /><texturefocus /><texturenofocus />'
        '<onfocus condition="%s">SetFocus(%d)</onfocus><onfocus condition="%s">SetFocus(%d)</onfocus><visible allowhiddenfocus="true">false</visible></control>'
        % (TO_FOR_YOU, _prop('tabs.tight'), TAB0 + 60, 'String.IsEmpty(Window().Property(tabs.tight))', TAB0 + 20)))


def no_old_back(root, home):
    """The arrow is gone, so nothing may stop where it was (Sir, 2026-12-27: a white ring lay loose over the title). What pointed at it goes to the Live tab."""
    back = _ctl(root, 9001)
    holder = _parent(root, back)
    holder.remove(back)
    if not holder.findall('control'):
        _parent(root, holder).remove(holder)
    for node in root.iter():
        text = (node.text or '').strip()
        if node.tag in ('onup', 'ondown', 'onleft', 'onright', 'defaultcontrol') and text == '9001':
            node.text = str(NAV_LIVE)
        elif 'SetFocus(9001' in text:
            node.text = text.replace('SetFocus(9001', 'SetFocus(%d' % NAV_LIVE)
    # with the Live tab switched off there is no such button: Home's, which is always there
    fallback = ET.Element('onload', condition='!Skin.HasSetting(Portrait.HasLive) | Skin.HasSetting(Portrait.TabOff.live)')
    fallback.text = 'SetFocus(%d)' % home.NAV_BASE
    root.insert(1, fallback)


def place(page_xml, home_xml=None):
    """The shell on the page (livetabs.place first). `home_xml` is the generated portrait Home page the rings are copied from; without it only the pills are added."""
    if 'windows-live-shell' in page_xml:
        return page_xml
    home = _load('home')
    header = _load('header')
    root = ET.fromstring(page_xml)
    back = _ctl(root, 9001)
    holder = _parent(root, back)
    for pic in [c for c in holder.findall('control') if c.get('type') == 'image']:
        holder.remove(pic)                                        # the arrow's circle and glyph; the button stays, invisible
    for tag in ('texturefocus', 'texturenofocus'):
        for node in back.findall(tag):
            node.text = ''
    _set(holder, 'left', M)
    _set(holder, 'top', 56)
    controls = root.find('controls')
    column = [c for c in controls.findall('control') if c.get('type') == 'group'][-1]
    labels = [c for c in root.iter('control') if c.get('type') == 'label']
    title = next(c for c in labels if '$INFO[Window().Property(title)' in (c.findtext('label') or ''))
    for tag, value in (('left', M), ('top', 25), ('width', 300), ('height', 70), ('font', TITLE_FONT)):
        _set(title, tag, value)
    sub = next((c for c in labels if 'Property(sub)' in (c.findtext('label') or '')), None)
    if sub is not None:
        for tag, value in (('left', M), ('top', 139), ('width', 1400), ('height', 38), ('font', 'wd_body')):
            _set(sub, tag, value)
    edit = _ctl(root, EDIT)
    edit_group = _parent(root, edit)
    _set(edit_group, 'left', 1920 - M - EDIT_W)
    for pic in [c for c in edit_group.findall('control') if c.get('type') == 'image']:
        edit_group.remove(pic)                                    # a plain blue word, not a pill (design round 4)
    for word in edit_group.findall('control'):
        if word.get('type') == 'label':
            _set(word, 'align', 'right')
    _set(edit_group, 'top', 217)                                  # on the tab row (210 to 302)
    tabs = _ctl(root, TABS)
    _set(tabs, 'width', 1920 - 2 * M - EDIT_W - 24)
    for tag in ('onup',):
        for node in tabs.findall(tag):
            tabs.remove(node)
    ET.SubElement(tabs, 'onup').text = str(NAV_LIVE)
    for tag in ('onup',):
        for node in edit.findall(tag):
            edit.remove(node)
    ET.SubElement(edit, 'onup').text = str(NAV_LIVE)
    for node in edit.findall('onleft'):
        edit.remove(node)
    ET.SubElement(edit, 'onleft').text = str(TABS)
    shrink_card(root)
    quick_switch(root)
    your_channels(root)
    channel_cards(root)
    wide_local_rows(root)
    other_heads(root)
    messages(root)
    if _ctl(root, 9530) is not None:
        to_the_foot(_ctl(root, 9530))
    nav = list(ET.fromstring('<g>%s</g>' % home.top_nav('live', TABS)))
    rings = header.rings(home_xml, TABS, home.NAV_BASE + len(home.p.ios_tabs.ALL) - 1) if home_xml else []
    home.close_first(nav + rings)                              # the Live page is a window of its own that holds the screen: close it, then open the other page
    for node in nav + rings:
        column.append(node)
    search_icon(root, edit_group)
    tab_words(root)
    pills = [_ctl(root, home.NAV_BASE + place) for place, _, _, _ in home.TABS]
    ring_ids = [c.get('id') for node in rings for c in node.iter('control') if c.get('id')]
    for n, pill in enumerate(pills):       # explicit sideways moves: the pills sit in wrapper groups, where Kodi's own Left and Right found nothing
        for tag, target in (('onleft', pills[n - 1].get('id') if n else None), ('onright', pills[n + 1].get('id') if n < len(pills) - 1 else (ring_ids[0] if ring_ids else None))):
            if target and pill.find(tag) is None:
                ET.SubElement(pill, tag).text = str(target)
    no_old_back(root, home)
    arrow_keys(root, home.NAV_BASE)
    back_to_tabs(root)
    marker = ET.Comment('windows-live-shell')
    controls.insert(0, marker)
    return ET.tostring(root, encoding='unicode')


def install(skin):
    skin = Path(skin)
    target = skin / '1080i' / 'IOSLive.xml'
    if not target.is_file():
        raise ValueError('Place the shared page first (column.install): IOSLive.xml')
    text = target.read_text(encoding='utf-8')
    if 'windows-live-shell' in text:
        return []
    if 'id="9003"' not in text or 'special://skin/extras/portrait/pill_72.png' not in text.split('id="9003"')[0][-900:]:
        raise ValueError('Run livetabs first: the Edit pill is not placed')
    home = skin / 'portrait' / 'Home.xml'
    target.write_text(place(text, home.read_text(encoding='utf-8') if home.is_file() else None), encoding='utf-8')
    media = skin / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, data in pictures().items():
        (media / name).write_bytes(data)
    return ['IOSLive.xml']
