"""Windows-only Live Edit page (IOSLiveEdit.xml, "Channels"): drawn for a 1920x1080 window.

The shared page is a phone column: title under the arrow, search, tabs, then switch rows or the channel list, all in a 972 wide column that takes
the whole phone height. Here the title and the summary line sit beside the arrow, Reset is a pill at the right edge, the search box and the tabs
come straight under, and the content is a 1200 wide card column in the middle of the screen with its rows widened (words get the room, switches
and ticks keep the right edge), so the first rows are on screen without scrolling. Ids, properties, scripts and actions are the shared page's.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

CARD_L, CARD_W = 360, 1200
DX = CARD_L - 54                  # a left-anchored thing moves right by this
EXTRA = CARD_W - 972              # the card is this much wider; right-anchored things move DX + EXTRA
SEARCH_LIFT, BELOW_LIFT = 200, 220
TOP_LIST = 390
PILL_W, PILL_H = 250, 78
TAB_CELL = CARD_W // 3


def _num(node, tag):
    try:
        return float(node.findtext(tag))
    except (TypeError, ValueError):
        return None


def _set(node, tag, value):
    child = node.find(tag)
    if child is not None:
        child.text = str(int(round(value)))


def _move(node, inside_layout=False):
    """One control of the content, drawn for a 54..1026 card, moved onto the wide card. In a list item (inside_layout) x starts at 0 and the item is EXTRA wider."""
    left, width, height = _num(node, 'left'), _num(node, 'width'), _num(node, 'height')
    if left is None or width is None:
        return
    kind = node.get('type')
    base = 0 if inside_layout else 54
    if inside_layout:
        if left + width >= 900 and width < 100:                      # the tick
            _set(node, 'left', left + EXTRA)
        elif left + width >= 900 and width >= 300:
            _set(node, 'width', width + EXTRA)
        return
    if width in (324, 264) and kind in ('button', 'label', 'image'):         # the three tabs and the line under the chosen one
        cell = int((left - base) // 324)
        _set(node, 'left', CARD_L + cell * TAB_CELL + (0 if width == 324 else 68))
        if width == 324:
            _set(node, 'width', TAB_CELL)
    elif height == 2 and left == 0 and width == 1080:                        # the rule under the tabs
        _set(node, 'left', CARD_L)
        _set(node, 'width', CARD_W)
    elif width == 1080:
        _set(node, 'width', 1920)
    elif left == 54 and width == 972:
        _set(node, 'left', CARD_L)
        _set(node, 'width', CARD_W)
    elif left >= 830 and width < 300:
        _set(node, 'left', left + DX + EXTRA)                           # a switch, its tap area, the clear cross
    else:
        _set(node, 'left', left + DX)
        if left + width >= 700 and width >= 300 and kind in ('label', 'textbox', 'button', 'image'):
            _set(node, 'width', width + EXTRA)


def _pill(button, column):
    """Reset as the blue-tinted pill the Sports pages use, around the page's own button."""
    for tag, value in (('left', 1848 - PILL_W), ('top', 14), ('width', PILL_W), ('height', PILL_H)):
        _set(button, tag, value)
    button.find('font').text = 'wd_button'
    for tag in ('align', 'aligny'):
        child = button.find(tag)
        if child is not None:
            child.text = 'center'
    image = ET.fromstring('<control type="image"><left>%d</left><top>14</top><width>%d</width><height>%d</height><texture border="39" colordiffuse="2A0A84FF">'
                          'special://skin/extras/portrait/pill_72.png</texture></control>' % (1848 - PILL_W, PILL_W, PILL_H))
    column.insert(list(column).index(button), image)


TABS_ON = 'String.IsEmpty(Window().Property(search.has)) + String.IsEmpty(Window().Property(drill))'
SUMMARY_ON = '[!String.IsEmpty(Window().Property(search.has)) | !String.IsEmpty(Window().Property(drill))]'


def _etab(n):
    return 'String.IsEqual(Window().Property(etab),%d)' % n


def navigation(root):
    """Keyboard order, written out (the shared page has none; the phone is touched): arrow and Reset, the search box, the tabs, then the rows of the chosen tab
    (a text area and its switch side by side), the channel list last. A target is tried in order and the first one on screen wins."""
    nodes = {}
    for c in root.iter('control'):
        if c.get('id') and c.get('id').isdigit():
            nodes.setdefault(int(c.get('id')), []).append(c)

    def put(ident, tag, target, cond=''):
        for node in nodes.get(ident, []):
            extra = ET.SubElement(node, tag)
            if cond:
                extra.set('condition', cond)
            extra.text = str(target)

    chosen_tab = [(9200 + n, '%s + %s' % (TABS_ON, _etab(n))) for n in range(3)]
    put(9001, 'onright', 9002)
    put(9002, 'onleft', 9001)
    for top in (9001, 9002):
        put(top, 'ondown', 9010)
    put(9010, 'onup', 9001)
    put(9010, 'onright', 9011, '!String.IsEmpty(Window().Property(search.has))')
    put(9011, 'onleft', 9010)
    put(9011, 'onup', 9002)
    for src in (9010, 9011):
        for target, cond in chosen_tab:
            put(src, 'ondown', target, cond)
        put(src, 'ondown', 9012, SUMMARY_ON)
        put(src, 'ondown', 9303)
    for n in range(3):
        put(9200 + n, 'onup', 9010)
        if n:
            put(9200 + n, 'onleft', 9199 + n)
        if n < 2:
            put(9200 + n, 'onright', 9201 + n)
    for n, first in enumerate((9310, 9340, 9303)):
        for tab in (9200, 9201, 9202):
            put(tab, 'ondown', first, _etab(n)) if tab == 9200 + n else None
    put(9012, 'onup', 9010)
    put(9012, 'ondown', 9303)
    for i in range(5):                                   # packs: text, then its switch to the right
        put(9310 + i, 'onright', 9320 + i)
        put(9320 + i, 'onleft', 9310 + i)
        for base in (9310, 9320):
            put(base + i, 'onup', base + i - 1 if i else 9200)
            if i < 4:
                put(base + i, 'ondown', base + i + 1)
    rows = list(range(9340, 9348)) + [9013, 9014]         # categories, then "Hide channels that don't work" and "Show what's on"
    for k, ident in enumerate(rows):
        put(ident, 'onup', rows[k - 1] if k else 9201)
        if k < len(rows) - 1:
            put(ident, 'ondown', rows[k + 1])
    for target, cond in chosen_tab:
        put(9303, 'onup', target, cond)
    put(9303, 'onup', 9012, SUMMARY_ON)
    put(9303, 'onup', 9010)


def place(page_xml):
    root = ET.fromstring(page_xml)
    column = [c for c in root.find('controls').findall('control') if c.get('type') == 'group'][-1]
    _set(column, 'left', 0)
    _set(column, 'width', 1920)
    for node in list(column.findall('control')):
        label = node.findtext('label') or ''
        top = _num(node, 'top') or 0
        if node.get('type') == 'image' and _num(node, 'width') == 1080 and _num(node, 'height') == 2090:
            _set(node, 'width', 1920)
        elif node.get('type') == 'group' and _num(node, 'left') == 54 and _num(node, 'width') == 108:
            _set(node, 'left', 72)                                       # the back arrow
        elif node.get('id') == '9002':
            _pill(node, column)
        elif node.get('type') == 'label' and label == 'Channels':
            for tag, value in (('left', 172), ('top', 8), ('width', 900), ('height', 80)):
                _set(node, tag, value)
            node.find('font').text = 'wd_page'
        elif node.get('type') == 'label' and label.endswith('Property(sub)]'):
            for tag, value in (('left', 172), ('top', 84), ('width', 1100), ('height', 40)):
                _set(node, tag, value)
            node.find('font').text = 'wd_caption'
        elif node.get('type') == 'grouplist':
            _set(node, 'left', 0)
            _set(node, 'width', 1920)
            _set(node, 'top', TOP_LIST)
            _set(node, 'height', 1080 - TOP_LIST)
            for group in node.findall('control'):
                for inner in group.iter('control'):
                    if inner is not group:
                        _move(inner)
                _set(group, 'width', 1920)
        elif node.get('type') == 'list':
            _set(node, 'left', CARD_L)
            _set(node, 'width', CARD_W)
            _set(node, 'top', TOP_LIST + 10)
            _set(node, 'height', 1080 - TOP_LIST - 10)
            for layout in list(node.findall('itemlayout')) + list(node.findall('focusedlayout')):
                layout.set('width', str(CARD_W))
                for inner in layout.iter('control'):
                    _move(inner, inside_layout=True)
        elif node.get('type') == 'group' and node.get('id') is None:
            # tabs, summary and the empty note: absolute children, so the whole group is lifted; the search clear cross sits with the search box
            search_part = 'search.has)' in (node.findtext('visible') or '') and node.findtext('visible').startswith('!') and top == 0 and \
                any(c.get('id') == '9011' for c in node.iter('control'))
            for inner in node.iter('control'):
                if inner is not node:
                    _move(inner)
            lift = SEARCH_LIFT if search_part else BELOW_LIFT
            existing = node.find('top')
            if existing is None:
                existing = ET.Element('top')
                node.insert(0, existing)
            existing.text = str(-lift)
        else:
            _move(node)
            if 340 <= top <= 460:
                _set(node, 'top', top - SEARCH_LIFT)
    navigation(root)
    return ET.tostring(root, encoding='unicode')


def install(skin):
    target = Path(skin) / '1080i' / 'IOSLiveEdit.xml'
    if not target.is_file():
        raise ValueError('Place the shared page first (column.install): IOSLiveEdit.xml')
    text = target.read_text(encoding='utf-8')
    new = place(text)
    if new != text:
        target.write_text(new, encoding='utf-8')
        return ['IOSLiveEdit.xml']
    return []
