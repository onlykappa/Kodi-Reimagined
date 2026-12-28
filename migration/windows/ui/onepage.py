"""Windows-only: a page with a tall fixed top part scrolls as ONE page (Sir, 2026-12-26: "The 19 split pages each become one smooth page").

These pages kept their big title, text and numbers in place while only the lower half moved. Here everything but the back arrow, a short title and the page's own
buttons (Done, Edit ...) moves into the page's scrolling column as its first part, so one column and one drag bar run from under the top line to the bottom.
Runs after every page is written and before the keyboard step (dpad) and the bars (scrollbars), which then see one tall list.

Kodi's own rules this rests on (21.3 source, GUIControlGroupList.cpp, read 2026-12-27; none of this has been seen in Kodi yet):
  * the FIRST control of a column that can take focus scrolls the column to its top, the last one to its end. A row of the page must therefore not be the first: resting
    the pointer on it while the page is a little way down would throw the page to the top. An unseen stop in the title part is the first instead. Only Up from
    the top row (a key, the wheel) reaches it; it brings the title back and hands the focus on to the page's own button, so it is never a key press of its own;
  * a part of the column takes the pointer only while it is wholly in sight, so a title part with buttons in it is cut in two (`cut`): the words, then the buttons.

Two settings pages show one of Kodi's lists, which cannot stand in a column. There the title is the list's own first row (list_page; settings_category.titled fills it).
The Event log keeps its fixed options: the PC shows its own page instead (service events_page) and opens Kodi's only when that page is missing.
IOSLibraryShow.xml and IOSLibraryItem.xml are drawn as one page by their own modules (libraryshow, libraryitem).
"""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scrollbars

LINE = 150                         # the back arrow and the buttons beside it end at 154 at most: the page scrolls under this line
STOP = 9093                        # the unseen first stop (9094 for a page's second column); dpad.SCRIMS names both, so no other arrow leads there
MARK = 'Kodi-iOS desktop: one page'
FOCUSABLE = ('button', 'togglebutton', 'radiobutton', 'edit', 'slider')
BACK = '9001'

# page -> up: where Up from the top row goes; cut: where the title part is cut in two; line: where the page starts when not at LINE
COLUMNS = {
    'IOSHistory.xml': {'up': BACK, 'cut': 298},
    'IOSAirPlayCheck.xml': {'up': BACK},
    'IOSQueue.xml': {'up': BACK},
    'IOSLibraryStatus.xml': {'up': BACK, 'line': 130},
    'IOSUpscaleShow.xml': {'up': BACK},
    'IOSRows.xml': {'up': BACK},
    'IOSLibrarySelect.xml': {'up': '9004', 'cut': 330},
    'IOSImportReport.xml': {'up': BACK},
    'IOSDownloadProblems.xml': {'up': BACK},
    'IOSLibraryFreeUp.xml': {'up': BACK},
    'IOSQueueList.xml': {'up': '9002'},
    'IOSUpscale.xml': {'up': BACK},
    'IOSUpscaleNext.xml': {'up': '9002'},
}
LISTS = {'IOSSkinList.xml': '9310', 'IOSSettingsCategory.xml': '9310'}      # page -> its list


def num(node, tag):
    try:
        return int(float(node.findtext(tag)))
    except (TypeError, ValueError):
        return None


def put(node, tag, value):
    child = node.find(tag)
    if child is None:
        child = ET.SubElement(node, tag)
    child.text = str(value)


def drop(node, *tags):
    for tag in tags:
        for child in node.findall(tag):
            node.remove(child)


def top_of(node):
    """Where a control starts; a wrapper with no place of its own starts where the highest thing in it does."""
    top = num(node, 'top')
    if top is not None or node.get('type') != 'group':
        return top
    inside = [t for t in map(top_of, node.findall('control')) if t is not None]
    return min(inside) if inside else None


def columns(root):
    """(parent, column) of every scrolling column that stands on the page itself."""
    found = []
    for parent in [root.find('controls')] + [c for c in root.find('controls').findall('control') if c.get('type') == 'group']:
        found += [(parent, c) for c in parent.findall('control') if c.get('type') == 'grouplist' and c.get('id') and c.findtext('orientation') == 'vertical']
    return found


STOP_XML = ('<control type="button" id="%d"><left>-400</left><top>0</top><width>1</width><height>1</height><label></label><texturefocus /><texturenofocus />'
            '<onfocus>SetFocus(%s)</onfocus><onup>%s</onup></control>')


def stop(ident, up):
    """The unseen first stop: 1 x 1, no pictures, left of the canvas. Taking focus scrolls the column to its top (Kodi), then the focus goes on to `up`."""
    return ET.fromstring(STOP_XML % (ident, up, up))


def part(width, start, end, left, controls, first=None):
    """One part of the column: what stood between `start` and `end` on the page, at the same place."""
    outer = ET.Element('control', type='group')
    put(outer, 'width', width)
    put(outer, 'height', end - start)
    seen = [c.find('visible') for c in controls]
    if len(controls) == 1 and seen[0] is not None:       # nothing to show: no empty room either
        ET.SubElement(outer, 'visible').text = seen[0].text
    inner = ET.SubElement(outer, 'control', type='group')
    put(inner, 'left', -left)
    put(inner, 'top', -start)
    inner.extend(controls)
    if first is not None:
        outer.append(first)
    return outer


def links(root, column, ident, up):
    """Up and Down where the page's parts meet: Up from the first row goes to the unseen stop, Up from a button in the title part straight to `up`, and Down from the
    button above goes to the first row (a hidden row hands the key on to its own neighbour, Kodi's rule)."""
    rows = [[n for n in c.iter('control') if n.get('type') in FOCUSABLE and n.get('id') and n.get('id') != str(ident)] for c in column.findall('control')]
    title = next(i for i, c in enumerate(column.findall('control')) if any(n.get('id') == str(ident) for n in c.iter('control')))
    first = next((row for row in rows[title + 1:] if row), [])
    for node, target in [(n, up) for n in rows[title]] + [(n, str(ident)) for n in first]:
        if node.find('onup') is None:
            ET.SubElement(node, 'onup').text = target
    top = next((c for c in root.iter('control') if c.get('id') == up), None)
    if top is not None and not any(d.get('condition') is None for d in top.findall('ondown')) and (rows[title] or first):
        down = ET.SubElement(top, 'ondown')
        down.text = (rows[title] or first)[0].get('id')
        if column.findtext('visible'):                       # two columns that take turns: into the one that shows
            down.set('condition', column.findtext('visible'))


def join(root, up, cut=None, line=LINE):
    """The page's top part moved into its column (each of its columns, when it has two that take turns)."""
    pairs = columns(root)
    if not pairs:
        raise ValueError('no scrolling column')
    parent, start = pairs[0][0], num(pairs[0][1], 'top')
    if any(p is not parent or num(c, 'top') != start for p, c in pairs):
        raise ValueError('columns do not start together')
    lists = [c for _, c in pairs]
    head = [c for c in parent.findall('control') if c not in lists and c.get('type') != 'scrollbar' and top_of(c) is not None and line - 5 <= top_of(c) < start]
    if not head:
        raise ValueError('nothing above the column')
    if len(lists) > 1 and any(n.get('id') for c in head for n in c.iter('control')):
        raise ValueError('a control with an id cannot stand in two columns')
    for control in head:
        parent.remove(control)
    for index, column in enumerate(lists):
        mine = head if index == 0 else [ET.fromstring(ET.tostring(c)) for c in head]
        ident = STOP + index
        for node in column.iter('control'):
            for step in node.findall('onup'):
                if step.text == up:
                    step.text = str(ident)
        width, left = num(column, 'width'), num(column, 'left') or 0
        groups = [(line, cut or start, [c for c in mine if not cut or top_of(c) < cut])]
        if cut:
            groups.append((cut, start, [c for c in mine if top_of(c) >= cut]))
            for control in groups[1][2]:
                for step in control.iter('onup'):
                    if step.text == up:
                        step.text = str(ident)
        at = list(column).index(column.find('control'))
        for offset, (low, high, controls) in enumerate(groups):
            column.insert(at + offset, part(width, low, high, left, controls, stop(ident, up) if offset == 0 else None))
        links(root, column, ident, up)
        put(column, 'top', line)
        if column.find('bottom') is None:                # a fixed height stopped at 1080 on a taller screen too
            drop(column, 'height')
            put(column, 'bottom', 0)
        for node in root.iter('control'):                # Down from the back arrow into the column: its first row, never the unseen stop
            for step in node.findall('ondown'):
                if step.text == column.get('id'):
                    step.text = next(c.get('id') for c in column.iter('control') if c.get('type') in FOCUSABLE and c.get('id') and c.get('id') != str(ident))
    return parent, lists


def airplay_check(root, parent, lists):
    """Nothing on this page but Back takes focus, so keys and the wheel had nowhere to go: Down gives the bar the focus, and Kodi's bar scrolls its page on Up and Down."""
    column = lists[0]
    ident = scrollbars.FIRST
    put(column, 'pagecontrol', ident)
    bar = ET.fromstring(scrollbars.bar(ident, scrollbars.EDGE - (num(parent, 'left') or 0), LINE, '<bottom>%d</bottom>' % scrollbars.FOOT, [], BACK))
    ET.SubElement(bar, 'onup').text = BACK
    parent.append(bar)
    back = next(c for c in root.iter('control') if c.get('id') == BACK)
    drop(back, 'ondown')
    ET.SubElement(back, 'ondown').text = str(ident)


def library_select(root, parent, lists):
    """Select All, Done and how many are picked stay. The tools and the red Delete stood where a phone's screen ends (y 1840 and 1896), below the PC's window: they
    could not be seen or clicked. They are pinned to the bottom of the window, and the list ends above them."""
    column = lists[0]
    drop(column, 'animation')                             # the season chips are part of the page now and make their own room
    column.find('bottom').text = '190'
    labels = {(c.findtext('label') or ''): c for c in parent.iter('control') if c.get('type') == 'label'}
    title = labels['$INFO[Window().Property(title)]']
    holder = next(c for c in parent.iter('control') if title in list(c))
    holder.remove(title)
    width = num(parent, 'width')
    for tag, value in (('left', 660), ('top', 36), ('width', width - 1320), ('height', 118), ('align', 'center')):
        put(title, tag, value)
    parent.append(title)
    for group in [c for c in parent.findall('control') if c.get('type') == 'group' and (num(c, 'top') or 0) > 1080]:
        tools = 'Property(tools)' in (group.findtext('visible') or '') and '!String.IsEmpty(Window().Property(tools))' in group.findtext('visible') and 'delete.label' not in group.findtext('visible')
        drop(group, 'top')
        put(group, 'height', 190 if tools else 134)
        put(group, 'bottom', 0 if tools else 28)


EXTRA = {'IOSAirPlayCheck.xml': airplay_check, 'IOSLibrarySelect.xml': library_select}


def list_page(root, ident):
    """The large title (or an add-on's icon, name and version) becomes the list's first row: the script gives that item the property hero and the words. One list from
    under the top line to the window's edge, and one bar beside it."""
    parent = {c: p for p in root.iter() for c in p}
    lst = next(c for c in root.iter('control') if c.get('id') == ident)
    holder, start, left = parent[lst], num(lst, 'top'), num(lst, 'left') or 0
    row = int(lst.find('itemlayout').get('height'))
    fades = [c for c in holder.findall('control') if 'fade_down' in (c.findtext('texture') or '')]
    head = [c for c in holder.findall('control') if c is not lst and c not in fades and top_of(c) is not None and LINE <= top_of(c) < start]
    if not head:
        raise ValueError('nothing above the list')
    for control in fades + head:                             # the soft edge lay over the first rows: the page ends sharp under the top line, as Home does
        holder.remove(control)
    hero = ''
    for control in head:
        put(control, 'left', num(control, 'left') - left)
        put(control, 'top', max(0, num(control, 'top') - (start - row) - 10))
        hero += ET.tostring(control, encoding='unicode')
    hero = re.sub(r'Window(\(\))?\.Property\((title|heroicon|herosub)\)', r'ListItem.Property(\2)', hero)
    if 'Window' in hero:
        raise ValueError('the title row asks for something the list does not have')
    for tag in ('itemlayout', 'focusedlayout'):
        lst.find(tag).append(ET.fromstring('<control type="group"><visible>String.IsEqual(ListItem.Property(hero),1)</visible>%s</control>' % hero))
    for control in holder.findall('control'):
        if control.get('type') == 'image' and (num(control, 'top') or 0) == 0 and num(control, 'height') == 190:
            put(control, 'height', LINE)
    put(lst, 'top', LINE)
    back = next(c for c in root.iter('control') if c.get('id') == BACK)
    drop(back, 'ondown')                                     # the skin list's went to a list that is not on this page
    ET.SubElement(back, 'ondown').text = ident


def addon_updates(root):
    """Add-on Updates: the card behind the rows, the line under them and Check Now were separate pieces placed for a phone's height (Check Now stood at y 1630). One column:
    every row brings its own piece of the card, then the line and the button."""
    parent = {c: p for p in root.iter() for c in p}
    lst = next(c for c in root.iter('control') if c.get('id') == '9310')
    block = parent[lst]
    page = parent[block]
    margin, width = num(lst, 'left'), num(lst, 'width')
    pinned = next(c for c in page.findall('control') if any(b.get('id') == '9652' for b in c.iter('control')))
    page.remove(pinned)
    block.remove(lst)
    at = list(page).index(block)
    page.remove(block)
    shown = block.findtext('visible')
    out = []
    for child in lst.findall('control'):
        lst.remove(child)
        found = re.search(r'Property\(upd\.(\d+)\.name\)', child.findtext('visible') or '')
        if found:
            number = int(found.group(1))
            following = 'String.IsEmpty(Window().Property(upd.%d.name))' % (number + 1)
            kinds = (('row_only.png', 43, following), ('row_first.png', 43, '!' + following)) if number == 1 else (('row_last.png', 43, following), ('white.png', 0, '!' + following))
            first = list(child).index(child.find('control'))
            for offset, (texture, border, cond) in enumerate(kinds):
                child.insert(first + offset, ET.fromstring(
                    '<control type="image"><left>0</left><top>0</top><width>%d</width><height>%s</height><texture border="%d" colordiffuse="FF1C1C1E">special://skin/extras/portrait/%s</texture>'
                    '<visible>%s</visible></control>' % (width, child.findtext('height'), border, texture, cond)))
        elif any(True for _ in child.iter('control')) and len(child.findall('control')):
            drop(child, 'visible')                           # the line and Check Now follow the rows, however many there are
        else:
            continue                                         # the empty room for the pinned panel
        put(child, 'left', margin)
        out.append(child)
    lst.append(ET.fromstring('<control type="group"><width>%d</width><height>30</height></control>' % num(page, 'width')))
    lst.extend(out)
    for tag, value in (('left', 0), ('top', LINE), ('width', num(page, 'width'))):
        put(lst, tag, value)
    drop(lst, 'height', 'usecontrolcoords')
    put(lst, 'bottom', 0)
    put(lst, 'usecontrolcoords', 'true')
    ET.SubElement(lst, 'visible').text = shown
    page.insert(at, lst)
    empty = next(c for c in root.iter('control') if c.findtext('visible') == 'String.IsEqual(Window().Property(rows),0)')
    put(empty, 'top', -300)                                  # "up to date": its Check Now stood at y 1190, below the PC's window
    for control in page.findall('control'):
        if 'fade_down' in (control.findtext('texture') or ''):
            page.remove(control)


def place(text, name):
    """`text` as one page (the same text when it is one already or is not one of ours)."""
    if MARK in text or not (name in COLUMNS or name in LISTS or name == 'IOSAddonUpdates.xml'):
        return text
    root = ET.fromstring(text.split('?>', 1)[1] if text.lstrip().startswith('<?xml') else text)
    if name in LISTS:
        list_page(root, LISTS[name])
    elif name in COLUMNS:
        parent, lists = join(root, **COLUMNS[name])
        if name in EXTRA:
            EXTRA[name](root, parent, lists)
    else:
        addon_updates(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n%s\n' % (MARK, ET.tostring(root, encoding='unicode'))


def install(skin):
    """Returns the changed pages; a second run changes nothing. A page that is not there or has another shape stops the build: it must not go out half done."""
    done = []
    for name in sorted((*COLUMNS, *LISTS, 'IOSAddonUpdates.xml')):
        path = Path(skin) / '1080i' / name
        text = path.read_text(encoding='utf-8')
        try:
            new = place(text, name)
        except (ValueError, StopIteration, KeyError, IndexError, AttributeError) as error:
            raise ValueError('One page: %s: %s' % (name, error or type(error).__name__))
        if new != text:
            path.write_text(new, encoding='utf-8')
            done.append(name)
    return done
