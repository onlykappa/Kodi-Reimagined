"""Windows-only: every full page still in the phone's centred column is stretched to the window, margin to margin.

The shared pages are drawn for a 1080-wide phone: a 972 wide card 54 in from each side. column.install centres that in a 1920 window with black bars either side.
Here the page keeps its own rows and fonts but its horizontal frame follows the window: the column becomes 1848 wide inside a 36 inset (so the cards run from x 90 to x 1830),
and inside every group that grew, each child is moved by what it is:

    spans the group (wide, starts near the left edge)  -> widens by the growth (a card, a row's hit area, a heading)
    ends at the group's right edge                     -> widens by the growth (a divider that starts after the icon)
    sits in the right part                             -> moves right by the growth (a chevron, a value, a switch, a button)
    sits in the middle                                 -> moves right by half (a centred title)
    anything else (left side)                          -> stays (an icon, a name)

Vertical lists' item layouts follow the same rules. Pop-up sheets (dialogs) are left alone: a card in the middle is right for those. Ids, properties, actions, the
order of focus and every other tag are untouched; only <left> and <width> (and a layout's width attribute) change. Runs last, from the generated portrait page.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

OLD_W = 1080
INSET = 36
DELTA = 768                        # the column grows from 1080 to 1848
CANVAS = (1920, 1080)
FILL_START = 0.12                  # a child starting within this fraction of the left edge ...
FILL_WIDTH = 0.85                  # ... and this wide spans the group
EDGE_GAP = 0.04                    # ends this close to the right edge: reaches it
RIGHT_CENTRE = 0.70                # centre beyond this fraction: right part
MIDDLE = 0.07                      # centre within this fraction of the middle: middle


def _num(node, tag):
    try:
        return float(node.findtext(tag))
    except (TypeError, ValueError):
        return None


def _set(node, tag, value):
    child = node.find(tag)
    if child is None and tag == 'left':
        child = ET.SubElement(node, tag)
    if child is not None:
        child.text = str(int(round(value)))


def classify(node, old_w):
    """'fill', 'stretch', 'right', 'middle' or 'left' for a child of a group old_w wide; None when it has no left and width to go by."""
    left, width = _num(node, 'left'), _num(node, 'width')
    if left is None and width is not None:
        left = 0.0                   # a list lays its children out itself: they start at its left edge
    if left is None or width is None or old_w <= 0:
        return None
    gap = old_w - (left + width)
    centre = left + width / 2.0
    align = node.findtext('align') or ''
    if 0.2 * old_w <= width <= 0.27 * old_w and (node.get('type') != 'label' or align == 'center') and abs(54 + 4 * width - (old_w - 54)) <= 14:
        # One of four equal parts of a switch (All / General / Downloads / Problems): part k sits k widths in from the left margin.
        part = (left - 54) / width
        if abs(part - round(part)) < 0.12 and 0 <= round(part) <= 3:
            return 'quarter_%d' % round(part)
    if 0.28 * old_w <= width <= 0.36 * old_w and (node.get('type') != 'label' or align == 'center'):
        # One of three equal parts of a switch (Today / Yesterday / 7 days).
        if left <= FILL_START * old_w:
            return 'third_first'
        if gap <= FILL_START * old_w and left >= 0.6 * old_w:
            return 'third_last'
        if abs(centre - old_w / 2.0) <= 0.1 * old_w:
            return 'third_middle'
    if 0.38 * old_w <= width <= 0.5 * old_w and (node.get('type') != 'label' or align == 'center'):
        # One of two equal halves (a segmented switch): each half takes half of the extra width, the second also moves over.
        if left <= FILL_START * old_w:
            return 'half_first'
        if gap <= FILL_START * old_w and left >= 0.45 * old_w:
            return 'half_second'
    if node.get('type') in ('label', 'textbox'):
        # Text goes by its alignment, not by where its box happens to sit: centred text stays centred, right-aligned text stays at the right,
        # and left-aligned text stays at the left (a long one that starts at the edge widens, so a longer line still fits).
        if align == 'center':
            return 'fill' if width >= 0.5 * old_w else 'middle'
        if align == 'right':
            return 'right' if left + width / 2.0 >= 0.5 * old_w else 'left'
        return 'fill' if width >= FILL_WIDTH * old_w and left <= FILL_START * old_w else 'left'
    if width >= FILL_WIDTH * old_w and left <= FILL_START * old_w:
        return 'fill'
    if gap <= EDGE_GAP * old_w and left > FILL_START * old_w and width >= 0.3 * old_w:
        return 'stretch'
    if centre >= RIGHT_CENTRE * old_w and gap <= 0.3 * old_w:
        return 'right'
    if abs(centre - old_w / 2.0) <= MIDDLE * old_w:
        return 'middle'
    return 'left'


def _layouts(control, old_w, delta):
    """A vertical list's item layouts are as wide as the list: they follow it."""
    if (control.findtext('orientation') or 'vertical') != 'vertical':
        return
    for tag in ('itemlayout', 'focusedlayout'):
        for layout in control.findall(tag):
            try:
                width = float(layout.get('width'))
            except (TypeError, ValueError):
                continue
            layout.set('width', str(int(round(width + delta))))
            widen(layout, width, delta)


def widen(parent, old_w, delta):
    """Move and widen the children of parent (old_w wide, now old_w + delta wide), recursing into the groups that grew."""
    for child in parent.findall('control'):
        kind = classify(child, old_w)
        if kind is None:
            if child.get('type') in ('group', 'grouplist') and _num(child, 'width') is None:
                widen(child, old_w, delta)   # a wrapper with no size of its own is as wide as its parent: its children still move
            continue
        left, width = _num(child, 'left') or 0.0, _num(child, 'width')
        if kind in ('fill', 'stretch'):
            _set(child, 'width', width + delta)
            if child.get('type') in ('group', 'grouplist', 'list', 'panel', 'fixedlist'):
                widen(child, width, delta)
                if child.get('type') == 'list':
                    _layouts(child, width, delta)
        elif kind.startswith('quarter_'):
            _set(child, 'left', left + delta / 4.0 * int(kind[-1]))
            _set(child, 'width', width + delta / 4.0)
        elif kind in ('third_first', 'third_middle', 'third_last'):
            _set(child, 'left', left + delta / 3.0 * ('third_first', 'third_middle', 'third_last').index(kind))
            _set(child, 'width', width + delta / 3.0)
        elif kind == 'half_first':
            _set(child, 'width', width + delta / 2.0)
        elif kind == 'half_second':
            _set(child, 'left', left + delta / 2.0)
            _set(child, 'width', width + delta / 2.0)
        elif kind == 'right':
            _set(child, 'left', left + delta)
        elif kind == 'middle':
            _set(child, 'left', left + delta / 2.0)
    spread(parent, old_w, delta)


def flatten(parent):
    """A tall list of numbered rows (prop.N.name) nested in the page's own scrolling list becomes a plain group with each row at its own top.

    Kodi scrolls the outer list to show the whole inner list when focus enters it, which on a 1080 high window pushes the title off the top."""
    for child in parent.findall('control'):
        if child.get('type') == 'grouplist' and (_num(child, 'height') or 0) >= 1000:
            rows = [c for c in child.findall('control') if c.get('type') == 'group']
            tops = []
            for row in rows:
                found = re.search(r'\.(\d+)\.', row.findtext('visible') or '')
                height = _num(row, 'height')
                if not found or not height or row.find('top') is not None:
                    tops = None
                    break
                tops.append((int(found.group(1)) - 1) * height)
            if tops:
                child.set('type', 'group')
                for tag in ('orientation', 'itemgap', 'usecontrolcoords'):
                    for node in child.findall(tag):
                        child.remove(node)
                for row, top in zip(rows, tops):
                    node = ET.SubElement(row, 'top');node.text = str(int(top))
        flatten(child)


def _image(left, width, height, texture, border, visible):
    node = ET.Element('control', type='image')
    for tag, value in (('left', left), ('top', 0), ('width', width), ('height', height)):
        ET.SubElement(node, tag).text = str(int(value))
    ET.SubElement(node, 'texture', border=str(border), colordiffuse='FF1C1C1E').text = 'special://skin/extras/portrait/' + texture
    ET.SubElement(node, 'visible').text = visible
    return node


def hoist(column):
    """Rows of a settings page (sec.N.name) become direct children of the page's scrolling list, each with its own card piece.

    Kodi scrolls a list one direct child at a time. The phone page puts every row in one tall group over one tall card, which on a 1080 high window
    scrolls the title away and never moves to the row in focus. Here the card is drawn row by row (first, middle, last) so the list scrolls normally."""
    for outer in column.iter('control'):
        if outer.get('type') != 'grouplist':
            continue
        for wrapper in outer.findall('control'):
            inner = next((c for c in wrapper.findall('control') if c.get('type') in ('grouplist', 'group') and c.get('id')), None)
            rows = [c for c in inner.findall('control') if c.get('type') == 'group'] if inner is not None else []
            numbered = [re.search(r'\.(\d+)\.name', r.findtext('visible') or '') for r in rows]
            if wrapper.get('type') != 'group' or not rows or not all(numbered):
                continue
            prefix = re.search(r'Property\((\w+)\.\d+\.name', rows[0].findtext('visible')).group(1)
            index = list(outer).index(wrapper)
            outer.remove(wrapper)
            foot = [c for c in wrapper.findall('control') if c.get('type') == 'group']
            foot = [c for c in foot if any(x.get('type') == 'label' for x in c.findall('control'))]
            left = _num(inner, 'left') or 0
            width = _num(inner, 'width') or 1740
            first_button = rows[0].find("control[@type='button']")
            up = first_button.findtext('onup') or inner.findtext('onup')
            for number, row in enumerate(rows, 1):
                height = _num(row, 'height') or 200
                if row.find('left') is None:
                    ET.SubElement(row, 'left').text = str(int(left))
                nxt = 'String.IsEmpty(Window().Property(%s.%d.name))' % (prefix, number + 1)
                kinds = [('row_only.png', 43, number == 1 and nxt), ('row_first.png', 43, number == 1 and '!' + nxt),
                         ('row_last.png', 43, number > 1 and nxt), ('white.png', 0, number > 1 and '!' + nxt)]
                at = 0
                for texture, border, cond in kinds:
                    if cond:
                        row.insert(list(row).index(row.find('control')) , _image(0, width, height, texture, border, cond))
                        at += 1
                if number == 1 and up:
                    button = row.find("control[@type='button']")
                    if button is not None and button.find('onup') is None:
                        ET.SubElement(button, 'onup').text = up
                outer.insert(index + number - 1, row)
            # The note under the card: one group with the label that says how many rows each section shows.
            note = ET.Element('control', type='group')
            ET.SubElement(note, 'width').text = str(int(_num(wrapper, 'width') or 1848))
            ET.SubElement(note, 'height').text = '160'
            labels = [x for g in foot[:1] for x in g.findall("control[@type='label']")]
            for label in labels:
                label.find('top').text = '14'
                note.append(label)
            outer.insert(index + len(rows), note)
            return True
    return False


def spread(parent, old_w, delta):
    """A row of three or more equal labels side by side (the stat tiles) is spread across the wider card, keeping the same first left and end margin."""
    rows = {}
    for child in parent.findall('control'):
        if child.get('type') != 'label':
            continue
        left, top, width = _num(child, 'left'), _num(child, 'top'), _num(child, 'width')
        if None in (left, top, width):
            continue
        rows.setdefault((top, width), []).append((left, child))
    for (top, width), items in rows.items():
        lefts = sorted({left for left, _ in items})
        if len(lefts) < 3:
            continue
        first = lefts[0]
        step = (old_w + delta - 2 * first) / float(len(lefts))
        for left, child in items:
            _set(child, 'left', first + lefts.index(left) * step)


# Windows the app opens as a whole page although Kodi calls them dialogs (opaque backdrop, back arrow, a list). Pop-up sheets are not in this list.
KODI_WINDOWS = ('SettingsSystemInfo.xml',)   # same list as column.py
DIALOG_PAGES = ('IOSAddonUpdates.xml', 'IOSLibraryFreeUp.xml', 'IOSLibrarySelect.xml', 'IOSLibraryShow.xml', 'IOSQueueList.xml',
                'IOSUpscaleNext.xml', 'IOSUpscaleShow.xml')   # IOSSettingsSearch.xml: drawn for the PC by settings.search_xml (2026-12-20)


def is_column(root, page=False):
    """The shape column.wrap makes: <controls> holding a backdrop image and one group that is 1080 wide."""
    controls = root.find('controls')
    if controls is None or (root.get('type') == 'dialog' and not page):
        return None
    groups = [c for c in controls.findall('control') if c.get('type') == 'group' and _num(c, 'width') == OLD_W and _num(c, 'left') == 420]
    return groups[-1] if groups else None


ROW_NAME = 548      # rows_page.slot: the width of a row's name


def long_names(column, delta):
    """IOSRows.xml: a row's name and its grey line keep the phone's 548 while the arrows beside them move to the far right, so names were cut at a third of the row (HOME PC, 2026-12-31).
    They get the room the arrows left."""
    for text in column.iter('control'):
        if text.get('type') == 'label' and _num(text, 'width') == ROW_NAME and re.search(r'Property\(row\.\d+\.(title|sub)\)', text.findtext('label') or ''):
            _set(text, 'width', ROW_NAME + delta)


def place(page_xml, page=False):
    """The page stretched, or the same text when it is not a full page in the centred column (a dialog, or already drawn for the window)."""
    body = page_xml.split('?>', 1)[1] if page_xml.lstrip().startswith('<?xml') else page_xml
    root = ET.fromstring(body)
    column = is_column(root, page)
    if column is None:
        return page_xml
    _set(column, 'left', INSET)
    _set(column, 'width', OLD_W + DELTA)
    widen(column, OLD_W, DELTA)
    long_names(column, DELTA)
    if not hoist(column):
        flatten(column)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS desktop: full width -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin, names=None):
    folder = Path(skin) / '1080i'
    done = []
    for path in sorted(list(folder.glob('IOS*.xml')) + [folder / n for n in KODI_WINDOWS if (folder / n).is_file()]):
        if names is not None and path.name not in names:
            continue
        text = path.read_text(encoding='utf-8')
        if 'desktop: full width' in text:
            continue
        new = place(text, path.name in DIALOG_PAGES)
        if new != text:
            path.write_text(new, encoding='utf-8')
            done.append(path.name)
    return done
