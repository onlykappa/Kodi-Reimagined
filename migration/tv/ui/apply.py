"""What a remote and a TV need on the wide pages, applied to the assembled add-ons (scripts/tv_payload.py) after the Windows steps.
Each function names the finding of the remote audit or the owner's request it answers (docs/TV-ROADMAP.md)."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

HELPER = 'plugin.video.themoviedb.helper/resources'
WATCH = 'plugin.video.kodi.ios.watch/resources'


def change(path, *pairs):
    """Replace exact text that must be there once: a changed base stops the build instead of leaving the TV version half done."""
    text = path.read_text(encoding='utf-8')
    for old, new in pairs:
        if text.count(old) != 1:
            raise ValueError('%s changed: check the TV version (%s)' % (path.name, old.strip()[:70]))
        text = text.replace(old, new)
    path.write_text(text, encoding='utf-8', newline='')


def is_tile(item):
    return 'nextpage' in str((item.get('art') or {}).get('icon', ''))


def titles(addons):
    """Owner, 2026-12-24: rows and pages fit the screen instead of ending in "Next page". Rows hold two pages of titles (40) and end on a title; a full
    page of posters grows by itself (service: tv_more.py)."""
    lists = addons / HELPER / 'tmdbhelper/lib/items'
    change(lists / 'container.py',
           ('        self.params = kwargs  # paramstring dictionary\n',
            '''        # TV version: how many pages this list has grown to (service: tv_more.py)
        import hashlib
        import xbmcgui
        self.tv_key = hashlib.md5((paramstring or '').encode('utf-8')).hexdigest()[:12]
        grown = xbmcgui.Window(10000).getProperty('TV.Pages.' + self.tv_key)
        if grown.isdigit():
            kwargs['length'] = grown
        self.params = kwargs  # paramstring dictionary
'''),
           ('''        make_items = [self.make_item(i) for i in items if i]
''', '''        tiles = [i for i in items if (i.get('next_page') if isinstance(i, dict) else getattr(i, 'next_page', None))]
        make_items = [self.make_item(i) for i in items if i and not any(i is tile for tile in tiles)]
        if tiles and self.handle != -1:      # TV version: no "Next page" tile; the list says that it can grow
            from xbmcplugin import setProperty
            setProperty(self.handle, 'TV.Key', self.tv_key)
            setProperty(self.handle, 'TV.Length', str(self.params.get('length') or get_setting('pagemulti_tmdb', 'int') or 1))
            setProperty(self.handle, 'TV.More', '1')
'''))
    change(lists / 'directories/lists_default.py',
           ('        pmax = min(pmax, 8 if self.is_cacheonly else self.page_length)\n', '        pmax = min(pmax, 25)      # TV version: a list may grow to 500 titles\n'))
    settings = addons / HELPER / 'settings.xml'
    for name in ('pagemulti_tmdb', 'pagemulti_trakt'):
        text = settings.read_text(encoding='utf-8')
        start = text.index('<setting id="%s"' % name)
        end = text.index('</default>', start)
        if not text[:end].endswith('<default>1'):
            raise ValueError('TMDb Helper settings changed: ' + name)
        settings.write_text(text[:end - 1] + '2' + text[end:], encoding='utf-8', newline='')
    # the ready-made first rows, and copies an older version made
    change(addons / WATCH / 'lib/ios_cache.py',
           ('LIMIT=60', 'LIMIT=40'),
           ("  for item in (entry or {}).get('items') or []:\n", "  for item in (entry or {}).get('items') or []:\n   if 'nextpage' in str((item.get('art') or {}).get('icon','')):continue   # TV version: no \"Next page\" tile\n"))
    seeds = addons / WATCH / 'seeds/listings.json'
    data = json.loads(seeds.read_text(encoding='utf-8'))
    rows = data.get('lists', data)
    for name, items in rows.items():
        if isinstance(items, list):
            rows[name] = [i for i in items if not is_tile(i)]
    seeds.write_text(json.dumps(data, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')


TOP_ROW = ('101', '102', '103', '104', '105', '106', '9206', '9207', '9208', '9209')
BLUE, DARK = 'FF0A84FF', 'FF1C1C1E'
SHAPE = '<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s colordiffuse="%s">special://skin/extras/portrait/%s</texture><visible>Control.HasFocus(%s)</visible></control>'


def rings(text):
    """TV-02: in the row at the top a selected tab only went a shade darker, and the round buttons showed nothing at all. They get the thick blue outline of
    the first-run buttons: a blue shape behind a dark one. Returns the new text, or None when the page has no such row."""
    root, done = ET.fromstring(text), 0
    for parent in list(root.iter()):
        for node in list(parent):
            ident = node.get('id')
            if node.tag != 'control' or node.get('type') != 'button' or ident not in TOP_ROW:
                continue
            left, top, width, height = (float(node.findtext(tag) or 0) for tag in ('left', 'top', 'width', 'height'))
            if width < 60 or height < 60:
                continue
            if abs(width - height) < 8:         # its hit area is 4 wider than the circle a person sees
                shapes = ((-2, BLUE, '', 'pill_96.png'), (4, DARK, '', 'pill_96.png'))
            else:                               # inside the row's own height, which cuts off anything that stands out
                shapes = ((0, BLUE, ' border="36"', 'pill_72.png'), (8, DARK, ' border="28"', 'pill_56.png'))
            for place, (inside, colour, border, picture) in enumerate(shapes):
                parent.insert(place, ET.fromstring(SHAPE % (left + inside, top + inside, width - 2 * inside, height - 2 * inside, border, colour, picture, ident)))
            for old in node.findall('texturefocus'):       # it was a shade of grey over the row
                old.text = None
                old.attrib.clear()
            done += 1
    return ET.tostring(root, encoding='unicode') if done else None


EDGE = 72       # what 1.1 leaves free at the left of every row


def fit(text):
    """Owner, 2026-12-24: rows fit the page. A row ran off the right side: its last poster was sliced and its title read "The L". A row now shows as many whole
    titles as fit between equal margins, and moves on one by one."""
    root, done = ET.fromstring(text), 0
    for node in root.iter('control'):
        layout = node.find('itemlayout')
        if node.get('type') != 'list' or layout is None or (node.findtext('orientation') or '') != 'horizontal':
            continue
        left, width, step = (float(v or 0) for v in (node.findtext('left'), node.findtext('width'), layout.get('width')))
        if step < 100 or left + width < 1900:
            continue
        gap = 24
        whole = int((1920 - EDGE - left + gap) // step)
        node.find('width').text = str(int(whole * step))
        done += 1
    return ET.tostring(root, encoding='unicode') if done else None


def rows(addons):
    skin = addons / 'skin.arctic.fuse.3/1080i'
    for name in ('Home.xml', 'DialogVideoInfo.xml', 'Custom_1105_Search.xml'):
        text = fit((skin / name).read_text(encoding='utf-8'))
        if not text:
            raise ValueError(name + ' changed: check that its rows fit')
        (skin / name).write_text(text, encoding='utf-8', newline='')


def top_rows(addons):
    for path in sorted((addons / 'skin.arctic.fuse.3/1080i').glob('*.xml')):
        text = path.read_text(encoding='utf-8')
        if 'id="9206"' in text:
            new = rings(text)
            if new:
                path.write_text(new, encoding='utf-8', newline='')


def poster_focus(text):
    """TV-03: from a sofa the selected poster hardly stood out: a thin white line on Home, only 4% bigger on full pages. The approved white outline is now
    twice as thick and the same on every page, and nothing grows over the title above it."""
    root, done = ET.fromstring(text), 0
    for layout in root.iter('focusedlayout'):
        parents = {child: parent for parent in layout.iter() for child in parent}
        masks = [n for n in layout.iter('control') if n.get('type') == 'image' and n.find('texture') is not None and 'poster_mask' in (n.find('texture').get('diffuse') or '')]
        if not masks:
            continue
        for node in list(layout.iter()):
            for zoom in [a for a in node.findall('animation') if a.get('effect') == 'zoom']:
                node.remove(zoom)
        full = max(float(n.findtext('width')) for n in masks), max(float(n.findtext('height')) for n in masks)
        size = lambda n: (float(n.findtext('width')), float(n.findtext('height')))
        plates = [n for n in masks if size(n) == full]
        white = [n for n in plates if (n.find('texture').text or '').endswith('/white.png')]
        art = [n for n in masks if n not in white and (full[0] - size(n)[0]) in (0, 8)]
        if not white or not art:
            continue
        white[0].find('texture').set('colordiffuse', 'FFFFFFFF')
        shown = white[0].findtext('visible')
        for node in art:
            if shown and node.findtext('visible') != shown:        # Home: the picture of a row that is not in use keeps its size
                continue
            left, top = float(white[0].findtext('left') or 0), float(white[0].findtext('top') or 0)
            for tag, value in (('left', left + 8), ('top', top + 8), ('width', full[0] - 16), ('height', full[1] - 16)):
                node.find(tag).text = '%d' % value
        done += 1
    return ET.tostring(root, encoding='unicode') if done else None


HOP = ('<control type="button" id="9019"><left>-60</left><top>-60</top><width>1</width><height>1</height><texturefocus /><texturenofocus /></control>')


def no_back(text):
    """Owner's rule: no Back button on the screen where the device has its own, and a remote always has one. The arrow goes, the title takes its place.
    Returns the new text, or None when the page has no arrow."""
    root = ET.fromstring(text)
    parents = {child: parent for parent in root.iter() for child in parent}
    arrows = [n for n in root.iter('control') if n.get('id') == '9001' and n.findtext('left') == '-21']
    for button in arrows:
        group = parents[button]
        ET.SubElement(group, 'visible').text = 'false'
        left, top = float(group.findtext('left')), float(group.findtext('top'))
        around = parents[group]
        title = [n for n in around.findall('control') if n is not group and n.get('type') in ('label', 'textbox', 'image', 'button', 'group')
                 and n.findtext('left') is not None and left + 60 <= float(n.findtext('left')) < left + 200 and float(n.findtext('top') or 0) < 140]
        if top < 60 and title:
            shift = min(float(n.findtext('left')) for n in title) - (left if left < 0 else EDGE)
            for node in title:
                node.find('left').text = '%d' % (float(node.findtext('left')) - shift)
        first = root.find('defaultcontrol')
        if first is not None and first.text == '9001':
            first.text = button.findtext('ondown') or button.findtext('onright') or first.text
    return ET.tostring(root, encoding='unicode') if arrows else None


def pages(addons):
    skin = addons / 'skin.arctic.fuse.3/1080i'
    for path in sorted(skin.glob('*.xml')):
        text = path.read_text(encoding='utf-8')
        new = no_back(text) if 'id="9001"' in text else None
        if new and path.name == 'MyVideoNav.xml':      # a show page scrolls to its top by moving focus out to Back and in again: an unseen stop takes over
            new = new.replace('(9001)', '(9019)')
            root = ET.fromstring(new)
            root.find('controls').append(ET.fromstring(HOP))
            new = ET.tostring(root, encoding='unicode')
        new = (poster_focus(new or text) if 'poster_mask' in text else None) or new
        if new:
            path.write_text(new, encoding='utf-8', newline='')


def service(folder):
    """The two watchers that scroll a show page to its top use the unseen stop instead of the Back button (pages)."""
    for name in ('show_watch.py', 'showtop.py'):
        path = Path(folder) / name
        text = path.read_text(encoding='utf-8')
        if '(9001)' not in text:
            raise ValueError(name + ' changed: check how a show page scrolls to its top')
        path.write_text(text.replace('(9001)', '(9019)'), encoding='utf-8', newline='')


def look(addons):
    pages(addons)
    top_rows(addons)
    rows(addons)


def apply(addons):
    addons = Path(addons)
    look(addons)
    titles(addons)
