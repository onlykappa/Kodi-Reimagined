"""Windows-only: the Live page wears the same top bar as Home, Movies, TV, Library and Search (stage 1 of the Live tab, owner order 2026-12-17).

The page keeps its own controls and ids (tab list 9210, Edit 9003, the sections, the shared scripts). What changes is the frame: the back arrow's picture is gone (Esc and
Backspace still go back; the button 9001 stays as an invisible target so every `onup` / `onleft` that names it still lands), the title is the big page title at the left like
Library, the Home pill of tabs (Home, Movies, Live in blue, TV, Library, Search) and the four rings (refresh, bell, settings, exit) are drawn on top, and Edit sits at the right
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
TITLE_FONT = 'wd_s_title'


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


TILE_W, TILE_H, TILE = 243, 322, 222           # Your channels: one square tile per channel (design round 4), the name and "Live" or the time under it


def _tile(focused):
    pic = 'special://skin/extras/portrait/round_s.png'
    ring = ('<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture border="40" colordiffuse="%s">%s</texture></control>'
            % (TILE, TILE, 'FF2C2C2E' if focused else 'FF1C1C1E', pic))
    logo = ('<control type="image"><left>41</left><top>34</top><width>140</width><height>140</height><aspectratio>keep</aspectratio><texture>$INFO[ListItem.Art(thumb)]</texture>'
            '<visible>!String.IsEmpty(ListItem.Art(thumb))</visible></control>')
    initials = ('<control type="label"><left>0</left><top>0</top><width>%d</width><height>%d</height><align>center</align><aligny>center</aligny><font>wd_s_title</font>'
                '<textcolor>FFFFFFFF</textcolor><label>$INFO[ListItem.Property(initials)]</label><visible>String.IsEmpty(ListItem.Art(thumb))</visible></control>' % (TILE, TILE))
    number = ('<control type="label"><left>0</left><top>10</top><width>%d</width><height>36</height><align>right</align><font>wd_caption</font><textcolor>99EBEBF5</textcolor>'
              '<label>$INFO[ListItem.Property(num)]</label></control>' % (TILE - 18))
    dot = ('<control type="image"><left>%d</left><top>%d</top><width>16</width><height>16</height><texture colordiffuse="FFFF453A">special://skin/extras/portrait/dot.png</texture>'
           '<visible>!String.IsEmpty(ListItem.Property(bar))</visible></control>' % (TILE // 2 - 8, TILE - 30))
    name = ('<control type="label"><left>0</left><top>%d</top><width>%d</width><height>40</height><font>wd_caption</font><textcolor>FFFFFFFF</textcolor>'
            '<align>left</align><scroll>false</scroll><label>$INFO[ListItem.Label]</label></control>' % (TILE + 8, TILE))
    when = ('<control type="label"><left>0</left><top>%d</top><width>%d</width><height>34</height><font>wd_caption</font><textcolor>99EBEBF5</textcolor>'
            '<align>left</align><label>$INFO[ListItem.Property(when)]</label></control>' % (TILE + 50, TILE))
    return ring + logo + initials + number + dot + name + when


def your_channels(root, ident=9502):
    """Your channels as square tiles with the channel's number, its logo, its name and "Live" or the time it is on next. No provider words anywhere."""
    lst = _ctl(root, ident)
    if lst is None:
        return
    for layout in lst.findall('itemlayout') + lst.findall('focusedlayout'):
        for child in list(layout):
            layout.remove(child)
        body = ET.fromstring('<g>%s</g>' % _tile(layout.tag == 'focusedlayout'))
        for node in body:
            layout.append(node)
    section = _parent(root, lst)
    note = ET.fromstring('<control type="label"><left>%d</left><top>118</top><width>1400</width><height>60</height><font>wd_button</font><textcolor>99EBEBF5</textcolor>'
                         '<label>No channels yet. Choose channels with Edit.</label><visible>!String.IsEmpty(Window().Property(favs.empty))</visible></control>' % M)
    section.append(note)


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


ROW_K = 0.9                                    # On now cards: 486 x 520 cells scaled to 437 x 468, so four sit across the 1776 wide page (the phone shows two)


def on_now_rows(root, first=9510, count=7, k=ROW_K):
    """Each category block (News, Movies, ...) is one row of four On now cards across the wide page, real still and programme title, not two beside an empty half."""
    for ident in range(first, first + count):
        lst = _ctl(root, ident)
        if lst is None:
            continue
        for layout in lst.findall('itemlayout') + lst.findall('focusedlayout'):
            layout.set('width', str(round(int(layout.get('width')) * k)))
            layout.set('height', str(round(int(layout.get('height')) * k)))
            for node in layout.iter('control'):
                _scaled(node, k)
        old = int(lst.findtext('height'))
        _set(lst, 'width', 1920 - 2 * M)
        _set(lst, 'height', round(old * k))
        section = _parent(root, lst)
        _set(section, 'height', int(section.findtext('height')) - (old - round(old * k)))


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
    for tag, value in (('left', M), ('top', 56), ('width', 700), ('height', 64), ('font', TITLE_FONT)):
        _set(title, tag, value)
    sub = next((c for c in labels if 'Property(sub)' in (c.findtext('label') or '')), None)
    if sub is not None:
        for tag, value in (('left', M), ('top', 116), ('width', 700), ('height', 36), ('font', 'wd_caption')):
            _set(sub, tag, value)
    edit = _ctl(root, EDIT)
    edit_group = _parent(root, edit)
    _set(edit_group, 'left', 1920 - M - EDIT_W)
    for pic in [c for c in edit_group.findall('control') if c.get('type') == 'image']:
        edit_group.remove(pic)                                    # a plain blue word, not a pill (design round 4)
    for word in edit_group.findall('control'):
        if word.get('type') == 'label':
            _set(word, 'align', 'right')
    _set(edit_group, 'top', 221)                                  # on the tab row (the body is lifted 150, the row sits at 200 to 318)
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
    on_now_rows(root)
    wide_local_rows(root)
    nav = list(ET.fromstring('<g>%s</g>' % home.top_nav('live', TABS)))
    rings = header.rings(home_xml, TABS, home.NAV_BASE + len(home.p.ios_tabs.ALL) - 1) if home_xml else []
    for node in nav + rings:
        for ctl in node.iter('control'):
            clicks = ctl.findall('onclick')
            first = next((c for c in clicks if 'ActivateWindow(' in (c.text or '')), None)
            if first is not None:                                  # the Live page is a window of its own that holds the screen: close it, then open the other page
                shut = ET.Element('onclick')
                shut.text = 'Dialog.Close(all,true)'            # at once: a plain Close is queued and Kodi refused the next window with a modal dialog still open
                ctl.insert(list(ctl).index(first), shut)
        column.append(node)
    search_icon(root, edit_group)
    pills = [_ctl(root, home.NAV_BASE + n) for n in range(len(home.p.ios_tabs.ALL))]
    ring_ids = [c.get('id') for node in rings for c in node.iter('control') if c.get('id')]
    for n, pill in enumerate(pills):       # explicit sideways moves: the pills sit in wrapper groups, where Kodi's own Left and Right found nothing
        for tag, target in (('onleft', pills[n - 1].get('id') if n else None), ('onright', pills[n + 1].get('id') if n < len(pills) - 1 else (ring_ids[0] if ring_ids else None))):
            if target and pill.find(tag) is None:
                ET.SubElement(pill, tag).text = str(target)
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
    return ['IOSLive.xml']
