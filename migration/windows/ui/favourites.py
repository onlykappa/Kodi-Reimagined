"""Windows-only: the Favourites page across the wide screen (same control ids, properties and scripts as the shared page).

Shared page: title, chips (9020-9022), Import (9030) and sort (9031) rows, poster rows of three (9701-9790, `fav.N.*` window properties), an
empty state (Import 9032), back 9001 and Edit / Done 9010 / 9011. Here: the title sits beside the back arrow, the chips, sort and Import share one
row, posters are six across at 296 pitch, the empty state is centred in the screen and Up / Down / Left / Right are written out (Kodi does not move
focus between buttons in a scrolling list by itself). The portrait folder is never edited.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

W, H = 1920, 1080
M = 72
TOP = 190
PER = 6
PITCH = (W - 2 * M) // PER                     # 296
POSTER = PITCH - 24                            # 272 (the shared poster is 306)
K = POSTER / 306.0
ROW_H = 520
SIDE = 360
FIRST = 9701
LAST = 9790
HAS = lambda n: '!String.IsEmpty(Window().Property(fav.%d.title))' % n
CHIPS = '!String.IsEmpty(Window().Property(chips))'


def _num(node, tag):
    text = node.findtext(tag)
    return int(text) if text is not None and text.lstrip('-').isdigit() else None


def _set(node, tag, value):
    child = node.find(tag)
    if child is None:
        child = ET.SubElement(node, tag)
    child.text = str(value)


def _scale(node, k):
    for tag in ('left', 'top', 'width', 'height'):
        for child in node.findall(tag):
            if child.text and child.text.lstrip('-').isdigit():
                child.text = str(int(round(int(child.text) * k)))
    for child in node.findall('control'):
        _scale(child, k)


def _ctl(root, ident):
    return next((c for c in root.iter('control') if c.get('id') == str(ident)), None)


def _links(button, **links):
    for tag in ('onup', 'ondown', 'onleft', 'onright'):
        for old in button.findall(tag):
            button.remove(old)
    for tag in ('onup', 'ondown', 'onleft', 'onright'):
        for condition, target in links.get(tag, []):
            node = ET.SubElement(button, tag)
            if condition:
                node.set('condition', condition)
            node.text = str(target)


def _posters(body):
    """Pairs of three-poster rows become one row of six; every poster keeps its id and properties."""
    rows = list(body)
    groups = [g for g in rows if g.get('type') == 'group' and g.find('.//control[@type="button"]') is not None
              and (g.find('.//control[@type="button"]').get('id') or '').startswith('97')]
    merged = []
    for index in range(0, len(groups), 2):
        first = groups[index]
        for slot, poster in enumerate(first.findall('control')):
            _place(poster, slot)
        if index + 1 < len(groups):
            for slot, poster in enumerate(groups[index + 1].findall('control')):
                _place(poster, slot + 3)
                first.append(poster)
            body.remove(groups[index + 1])
        _set(first, 'left', 0)
        _set(first, 'width', W)
        _set(first, 'height', ROW_H)
        merged.append(first)
    return merged


def _place(poster, slot):
    _scale(poster, K)
    _set(poster, 'left', M + slot * PITCH)


def _navigation(root, count):
    for number in range(1, count + 1):
        ident = FIRST - 1 + number
        col = (number - 1) % PER
        links = {'onleft': [], 'onright': [], 'onup': [], 'ondown': []}
        if col:
            links['onleft'].append((None, ident - 1))
        else:
            links['onleft'].append((None, ident))
        links['onright'].append((HAS(number + 1) if col < PER - 1 else None, ident + 1 if col < PER - 1 else ident))
        if col < PER - 1:
            links['onright'].append((None, ident))
        if number > PER:
            links['onup'].append((None, ident - PER))
        else:
            links['onup'] += [(CHIPS, 9020), (None, 9001)]
        links['ondown'].append((HAS(number + PER), ident + PER))
        links['ondown'].append((None, ident))
        _links(_ctl(root, ident), **links)


def place(page_xml):
    root = ET.fromstring(page_xml)
    controls = root.find('controls')
    column = [c for c in controls.findall('control') if c.get('type') == 'group'][-1]
    _set(column, 'left', 0)
    _set(column, 'width', W)
    body = _ctl(root, 9300)
    _set(body, 'left', 0)
    _set(body, 'width', W)
    _set(body, 'top', TOP)
    _set(body, 'height', H - TOP)
    rows = list(body)
    title = next(c for c in rows if c.tag == 'control' and c.get('type') == 'label' and c.findtext('label') == 'Favourites')
    body.remove(title)
    # chips, sort and Import on one row
    chip_row = next(c for c in rows if c.tag == 'control' and _ctl(c, 9020) is not None)
    tool_row = next(c for c in rows if c.tag == 'control' and _ctl(c, 9030) is not None)
    # the segmented pill sits in the middle of the screen; Import a List and the sort button are pill buttons either side of it
    shift = (W - 972) // 2 - 54
    for node in chip_row.iter('control'):
        if node.findtext('left') is not None and node.get('type') != 'group':
            _set(node, 'left', int(node.findtext('left')) + shift)
    for ident, x in (('9020', 59), ('9021', 379), ('9022', 699)):
        _set(_ctl(chip_row, ident), 'left', x + shift)
        _set(_ctl(chip_row, ident), 'width', 320)
    for ident, x in (('9030', M), ('9031', W - M - SIDE)):
        button = _ctl(tool_row, ident)
        for old in list(button):
            if old.tag in ('texturefocus', 'texturenofocus'):
                button.remove(old)
        for tag, colour in (('texturefocus', 'FF3A3A3C'), ('texturenofocus', 'FF1C1C1E')):
            node = ET.SubElement(button, tag)
            node.set('border', '27')
            node.set('colordiffuse', colour)
            node.text = 'special://skin/extras/portrait/r27.png'
        _set(button, 'left', x)
        _set(button, 'width', SIDE)
        _set(button, 'top', 0)
        _set(button, 'height', 97)
        button.find('align').text = 'center'
        button.find('font').text = 'wd_button'
        tool_row.remove(button)
        chip_row.append(button)
    body.remove(tool_row)
    for node in (chip_row,):
        _set(node, 'width', W)
        _set(node, 'height', 130)
    _posters(body)
    for row in body:
        if row.tag == 'control' and row.get('type') == 'group' and _num(row, 'width') == 1080:
            _set(row, 'width', W)
    # the empty state in the middle of the screen, the no-results line across it
    for row in body:
        if row.tag != 'control' or row.get('type') != 'group':
            continue
        if 'count' in (row.findtext('visible') or ''):
            for node in row.iter('control'):
                top = _num(node, 'top')
                if node.get('type') == 'label' and node.findtext('left') == '54':
                    _set(node, 'left', M)
                    _set(node, 'width', W - 2 * M)
                elif node.get('type') == 'label' and node.findtext('left') == '114':
                    _set(node, 'left', 372)
                    _set(node, 'width', W - 744)
                if node.get('type') == 'image' and _num(node, 'width') == 172:
                    _set(node, 'left', (W - 172) // 2)
                elif node.get('type') == 'image' and _num(node, 'width') == 132:
                    _set(node, 'left', (W - 132) // 2)
                if top is not None and top >= 100:
                    _set(node, 'top', top - 100)
            _set(row, 'height', 640)
            _set(row, 'width', W)
            for holder in row.findall('control'):
                if holder.get('type') == 'group' and holder.find('.//control[@id="9032"]') is not None:
                    _set(holder, 'left', (W - 792) // 2)
        elif 'none' in (row.findtext('visible') or ''):
            for node in row.iter('control'):
                if node.get('type') == 'label':
                    _set(node, 'left', M)
                    _set(node, 'width', W - 2 * M)
    # header: backdrop images full width, the title beside the arrow, Edit / Done at the right edge
    for node in column.findall('control'):
        if node.get('type') == 'image' and _num(node, 'width') == 1080:
            _set(node, 'width', W)
            # the page header only needs to cover the title row; the old 190 + fade overdrew the tabs
            if _num(node, 'top') in (None, 0) and _num(node, 'height') == 190:
                _set(node, 'height', 160)
            elif _num(node, 'top') == 190:
                _set(node, 'top', 160)
                _set(node, 'height', 30)
    for ident in ('9010', '9011'):
        button = _ctl(root, ident)
        if button is not None:
            _set(button, 'left', W - M - 240)
    column.append(ET.fromstring('<control type="label"><left>%d</left><top>36</top><width>900</width><height>108</height><font>wd_page</font>'
                                '<textcolor>FFFFFFFF</textcolor><align>left</align><aligny>center</aligny><label>Favourites</label></control>' % (M + 100)))
    _empty_page(root)
    count = sum(1 for i in range(FIRST, LAST + 1) if _ctl(root, i) is not None)
    _navigation(root, count)
    chip_links = {'onup': [(None, 9001)], 'ondown': [(HAS(1), FIRST), ('String.IsEmpty(Window().Property(count)) | String.IsEqual(Window().Property(count),0)', 9032)]}
    for ident, left_id, right_id in (('9030', None, 9020), ('9020', 9030, 9021), ('9021', 9020, 9022), ('9022', 9021, 9031), ('9031', 9022, None)):
        button = _ctl(root, ident)
        _links(button, onup=chip_links['onup'], ondown=chip_links['ondown'],
               onleft=[(None, left_id)] if left_id else [(None, ident)], onright=[(None, right_id)] if right_id else [(None, ident)])
    # with nothing saved the list and Edit are hidden: Down and Right from Back go to Import a List, never onto something that is not there (page check, 2026-12-27)
    empty = 'String.IsEmpty(Window().Property(count)) | String.IsEqual(Window().Property(count),0)'
    back = _ctl(root, 9001)
    _links(back, ondown=[(CHIPS, 9020), (empty, IMPORT_EMPTY), (None, 9300)], onright=[(empty, IMPORT_EMPTY), (None, 9010)])
    for ident in ('9010', '9011'):
        edit = _ctl(root, ident)
        if edit is not None:
            _links(edit, ondown=[(CHIPS, 9022), (None, 9300)], onleft=[(None, 9001)])
    return ET.tostring(root, encoding='unicode')


EMPTY_H = 124
IMPORT_EMPTY = 9032       # the empty page's "Import a List"


def _empty_page(root):
    """With nothing saved the page's first focus (Edit, 9010) is hidden, so nothing was chosen and Import a List could not be reached (2026-12-24). The script chooses
    the button (favourites_page.py); here it gets its way up and back and the title page's blue outline: both its textures are the same white pill."""
    button = _ctl(root, IMPORT_EMPTY)
    _links(button, onup=[(None, 9001)], ondown=[(None, IMPORT_EMPTY)], onleft=[(None, 9001)], onright=[(None, IMPORT_EMPTY)])
    holder = next(node for node in root.iter('control') if button in list(node))
    ring = ET.SubElement(holder, 'control', {'type': 'image'})
    for tag in ('left', 'top', 'width', 'height'):
        ET.SubElement(ring, tag).text = button.findtext(tag) or '0'
    ET.SubElement(ring, 'texture', {'border': str(EMPTY_H // 2)}).text = 'special://skin/extras/portrait/wd_focus_%d.png' % EMPTY_H
    ET.SubElement(ring, 'visible').text = 'Control.HasFocus(%d)' % IMPORT_EMPTY


def install(skin):
    import importlib.util
    spec = importlib.util.spec_from_file_location('windows_title_ring', Path(__file__).resolve().parent / 'title.py')
    title = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(title)
    media = Path(skin) / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    (media / ('wd_focus_%d.png' % EMPTY_H)).write_bytes(title.ring_picture(EMPTY_H))
    target = Path(skin) / '1080i' / 'IOSFavourites.xml'
    if not target.is_file():
        raise ValueError('Place the shared page first (column.install): IOSFavourites.xml')
    text = target.read_text(encoding='utf-8')
    new = place(text)
    if new != text:
        target.write_text(new, encoding='utf-8')
        return ['IOSFavourites.xml']
    return []
