"""What a remote and a TV need on the wide pages, applied to the assembled add-ons (scripts/tv_payload.py) after the Windows steps.
Each function names the finding of the remote audit or the owner's request it answers (docs/TV-ROADMAP.md)."""
import io
import json
from pathlib import Path
import re
import shutil
import tokenize
import xml.etree.ElementTree as ET

import arrows
import menu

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
    # A title that is not out yet came in dark red italics, which is hard to read from the sofa. Its date is on the page already.
    change(lists / 'listitem.py', ("label_format_unaired = '[COLOR=ffcc0000][I]{}[/I][/COLOR]'", "label_format_unaired = '{}'  # TV: plain, like every other title"))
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


BLUE = 'FF0A84FF'                       # the outline the first-run pages of 1.1 already use
RADII = (12, 20, 28, 36, 48)
LINE = 6                                # 6 of 1080 lines: seen from a sofa
FAINT = {'FF1C1C1E', 'FF2C2C2E', 'FF3A3A3C', 'FF636366', 'FF5A5A5E'}
OUTLINE = ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture border="%d" colordiffuse="FF0A84FF">special://skin/extras/portrait/tv_ring_%d.png'
           '</texture>%s</control>')


def draw_outlines(folder):
    """The outlines as pictures Kodi can stretch: tv_ring_<radius>.png, white (coloured where they are used), clear inside."""
    from PIL import Image, ImageDraw
    for radius in RADII:
        size, big = 2 * radius, 8
        picture = Image.new('L', (size * big, size * big), 0)
        ImageDraw.Draw(picture).rounded_rectangle((0, 0, size * big - 1, size * big - 1), radius * big, fill=255)
        ImageDraw.Draw(picture).rounded_rectangle((LINE * big, LINE * big, (size - LINE) * big - 1, (size - LINE) * big - 1), max(radius - LINE, 2) * big, fill=0)
        alpha = picture.resize((size, size), Image.LANCZOS)
        white = Image.new('RGBA', (size, size), (255, 255, 255, 0))
        white.putalpha(alpha)
        white.save(Path(folder) / ('tv_ring_%d.png' % radius))


def number(node, tag, default=0.0):
    try:
        return float(node.findtext(tag))
    except (TypeError, ValueError):
        return default


def outline(left, top, width, height, shape, visible=''):
    """The outline for a thing of this size; `shape` is the picture it is drawn with, which says how round it is."""
    if shape.startswith(('pill_', 'glass_', 'round.', 'menu_round', 'avatar')):
        round_ = min(width, height) / 2
    elif shape.startswith(('row_', 'round_s', 'r21', 'hl', 'qc_box')):
        round_ = 20
    else:
        round_ = 12
    radius = max(r for r in RADII if r <= max(min(round_, min(width, height) / 2), RADII[0]))
    return ET.fromstring(OUTLINE % (left, top, width, height, radius, radius, visible and '<visible>%s</visible>' % visible))


def look_of(node, tag):
    found = node.find(tag)
    return (None, '') if found is None else (found.get('colordiffuse') or 'FFFFFFFF', (found.text or '').split('/')[-1])


def hard_to_see(colour, picture, rest):
    """True when a selected button looks (nearly) as it does unselected: a dark grey, a thin tint, or no difference at all."""
    if not picture:
        return False
    colour = colour.upper()
    return colour in FAINT or (len(colour) == 8 and int(colour[:2], 16) < 0x60) or (colour, picture) == rest


TOP_ROW = ('101', '102', '103', '104', '105', '106', '9206', '9207', '9208', '9209')


def outlines(text):
    """TV-02: on 29 of 61 pages the selected thing only turned a slightly lighter grey, and the round buttons at the top of Home showed nothing at all. Whatever
    is selected and hard to see gets the blue outline. Returns the new text, or None when nothing on the page needs it."""
    root, done = ET.fromstring(text), 0
    shown = {}                  # {id: a clear picture is drawn when it is selected}
    for node in root.iter('control'):
        if node.get('type') == 'image':
            colour, picture = look_of(node, 'texture')
            clear = not hard_to_see(colour or '', picture, None) and not picture.endswith('chevron-left.png')
            for ident in re.findall(r'(?<!!)Control\.HasFocus\((\d+)\)', ' '.join(n.text or '' for n in node.findall('visible'))):
                shown[ident] = shown.get(ident, False) or clear
    for parent in list(root.iter()):
        for node in [n for n in parent if n.tag == 'control']:
            ident, kind = node.get('id') or '', node.get('type')
            if kind in ('button', 'togglebutton') and ident.isdigit():
                width, height = number(node, 'width'), number(node, 'height')
                selected, rest = look_of(node, 'texturefocus'), look_of(node, 'texturenofocus')
                top = ident in TOP_ROW and 60 <= height <= 110
                if width < 40 or height < 30 or not (top or hard_to_see(*selected, rest) or not selected[1]) or shown.get(ident):
                    continue
                left, top_, shape = number(node, 'left'), number(node, 'top'), selected[1]
                if not shape:       # a button without a picture of its own: the one drawn in the same place says how round it is
                    box = [number(node, side) for side in ('left', 'top', 'width', 'height')]
                    shape = next((look_of(n, 'texture')[1] for n in parent.findall('control') if n.get('type') == 'image' and
                                  [number(n, side) for side in ('left', 'top', 'width', 'height')] == box and look_of(n, 'texture')[1].startswith('pill_')), 'row_')
                if top:
                    shape = 'pill_'
                    if abs(width - height) < 8:         # its hit area is 4 wider than the circle a person sees
                        left, top_, width, height = left + 1, top_ + 1, width - 2, height - 2
                if parent.get('type') == 'grouplist':   # a group list would make room for another picture: the button draws the outline itself
                    if selected[0] and selected[0].upper() in ('FFFFFFFF',):
                        continue
                    texture = outline(0, 0, width, height, shape).find('texture')
                    old = node.find('texturefocus')
                    old.text, old.attrib = texture.text, dict(texture.attrib)
                else:
                    ring = outline(left, top_, width, height, shape, 'Control.HasFocus(%s)' % ident)
                    ring.extend([ET.fromstring(ET.tostring(a, encoding='unicode')) for a in node.findall('animation') if a.get('effect') == 'slide'])        # it goes where its button goes
                    parent.insert(list(parent).index(node) + 1, ring)
                done += 1
            elif kind in ('list', 'panel', 'fixedlist') and ident.isdigit():
                layout = node.find('focusedlayout')
                if layout is None or 'poster_mask' in ET.tostring(layout, encoding='unicode'):
                    continue
                rest = node.find('itemlayout')
                pictures = [n for n in layout.findall('control') if n.get('type') == 'image' and number(n, 'width') >= 60 and number(n, 'height') >= 40]
                wide, high = (float(layout.get(side) or 0) or number(node, side) for side in ('width', 'height'))
                same = rest is not None and [ET.tostring(n) for n in rest] == [ET.tostring(n) for n in layout]        # selected or not, it looked the same
                card = max([number(n, 'width') * number(n, 'height') for n in pictures if 'round_' in look_of(n, 'texture')[1]] or [0])
                if same and card < .4 * wide * high:            # words, as Live's tabs; a channel is a card with its name under it, and its card gets the outline
                    if wide >= 60 and high >= 40:
                        layout.append(outline(0, 4, wide, high - 8, '', 'Control.HasFocus(%s)' % ident))
                        done += 1
                    continue
                if not pictures or any(look_of(n, 'texture') == ('FFFFFFFF', 'round_s.png') for n in pictures):      # it has its outline
                    continue
                plate = max(pictures, key=lambda n: number(n, 'width') * number(n, 'height'))
                layout.append(outline(number(plate, 'left'), number(plate, 'top'), number(plate, 'width'), number(plate, 'height'), look_of(plate, 'texture')[1],
                                      'Control.HasFocus(%s)' % ident))
                if any('ListItem.Art' in look_of(n, 'texture')[1] or 'ListItem.Art' in (n.findtext('texture') or '') for n in pictures):
                    layout[-1].find('texture').set('colordiffuse', 'FFFFFFFF')      # pictures have a white outline on every page, buttons a blue one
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
    for name in ('Home.xml', 'DialogVideoInfo.xml', 'Custom_1105_Search.xml', 'MyVideoNav.xml'):
        text = fit((skin / name).read_text(encoding='utf-8'))
        if not text:
            raise ValueError(name + ' changed: check that its rows fit')
        (skin / name).write_text(text, encoding='utf-8', newline='')


ONLY_LIST = ('52', '53', '60')        # full pages and episodes: the outline stays while a title's menu is open
PICTURE_SHAPES = ('poster_mask.png', 'avatar_s.png', 'thumb_mask.png')        # posters, people, trailers and episodes


def poster_focus(text):
    """TV-03: from a sofa the selected poster hardly stood out: a thin white line on Home, only 4% bigger on full pages. The approved white outline is now
    twice as thick and the same on every page, and nothing grows over the title above it."""
    root, done = ET.fromstring(text), 0
    owners = {child: parent for parent in root.iter() for child in parent}
    for layout in list(root.iter('focusedlayout')):
        parents = {child: parent for parent in layout.iter() for child in parent}
        masks = [n for n in layout.iter('control') if n.get('type') == 'image' and n.find('texture') is not None and (n.find('texture').get('diffuse') or '').endswith(PICTURE_SHAPES)]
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
        shown = white[0].findtext('visible')
        left, top = float(white[0].findtext('left') or 0), float(white[0].findtext('top') or 0)
        inside = (('left', left + 8), ('top', top + 8), ('width', full[0] - 16), ('height', full[1] - 16))
        if shown:        # Home and Search know when their row is in use
            white[0].find('texture').set('colordiffuse', 'FFFFFFFF')
            for node in art:
                if node.findtext('visible') == shown:        # the picture of a row that is not in use keeps its size
                    for tag, value in inside:
                        node.find(tag).text = '%d' % value
        else:            # Kodi draws a row's last place as "focused" even when the remote is in another row: the outline is only for the row in use
            row = owners[layout]
            used = 'Control.HasFocus(%s)' % row.get('id') + (' | Window.IsVisible(contextmenu)' if row.get('id') in ONLY_LIST else '')
            for node in white[:1] + art:
                copy = ET.fromstring(ET.tostring(node, encoding='unicode'))
                if node is white[0]:
                    copy.find('texture').set('colordiffuse', 'FFFFFFFF')
                else:
                    for tag, value in inside:
                        copy.find(tag).text = '%d' % value
                    ET.SubElement(node, 'visible').text = '![%s]' % used
                ET.SubElement(copy, 'visible').text = used
                parents[node].insert(list(parents[node]).index(node) + 1, copy)
        done += 1
    return ET.tostring(root, encoding='unicode') if done else None


HOP = ('<control type="button" id="9019"><left>-60</left><top>-60</top><width>1</width><height>1</height><texturefocus /><texturenofocus /></control>')


def unmoved(node, parents):
    """How far the groups around a control move it from its own numbers (0: it is where it says)."""
    moved, group = 0, parents.get(node)
    while group is not None:
        moved += abs(number(group, 'left')) + abs(number(group, 'top'))
        group = parents.get(group)
    return moved


BESIDE = ('$INFO[Window().Property(parent)]', '$INFO[Window().Property(back)]')       # the name of the page the arrow led to


def move_up(page, arrow):
    """Owner, DEC-AND-006: a page whose top row held only the arrow starts higher, so no empty strip is left. The name beside the arrow goes with it."""
    rest = [n for n in page.findall('control') if n is not arrow and not (n.get('type') == 'image' and number(n, 'top') <= 0)]
    names = [n for n in rest if (n.findtext('label') or '') in BESIDE]
    rest = [n for n in rest if n not in names and not (n.get('type') == 'label' and not n.get('id') and not (n.findtext('label') or '').strip())]
    by = min((number(n, 'top') for n in rest), default=0) - 40
    if by < 60:
        return
    for node in names:
        ET.SubElement(node, 'visible').text = 'false'
    for node in page.findall('control'):       # the dark band the list scrolls under
        if node.get('type') == 'image' and number(node, 'top') <= 0 and by < number(node, 'height') < 300:
            node.find('height').text = '%d' % (number(node, 'height') - by)
    for node in rest:
        node.find('top').text = '%d' % (number(node, 'top') - by)
        if node.find('height') is not None and node.get('type') in ('grouplist', 'list', 'panel') and number(node, 'height') > 400:
            node.find('height').text = '%d' % (number(node, 'height') + by)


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
        if not title:           # the title sits in another group on the same spot of the page
            title = [n for n in root.iter('control') if n.get('type') in ('label', 'textbox') and left + 60 <= number(n, 'left', -1) < left + 200 and number(n, 'top', 999) < 100
                     and not unmoved(n, parents)]
        if top < 60 and title:
            shift = min(float(n.findtext('left')) for n in title) - (left + 86 if left < 0 else EDGE)          # a full list counts from the middle of the page: its margin is 86 right of the arrow
            for node in title:
                node.find('left').text = '%d' % (float(node.findtext('left')) - shift)
        move_up(around, group)
        first = root.find('defaultcontrol')
        if first is not None and first.text == '9001':
            first.text = button.findtext('ondown') or button.findtext('onright') or first.text
    return ET.tostring(root, encoding='unicode') if arrows else None


def no_close(text):
    """The X of a film's page did only what Back does, and lay on top of Play and the titles once the page had scrolled."""
    root = ET.fromstring(text)
    parents = {child: parent for parent in root.iter() for child in parent}
    button = [n for n in root.iter('control') if n.get('id') == '9001' and n.findtext('onclick') == 'Close']
    if len(button) != 1:
        raise ValueError('the film page changed: check its X')
    ET.SubElement(parents[button[0]], 'visible').text = 'false'
    return ET.tostring(root, encoding='unicode')


def show_buttons(text):
    """Without a Download button, a show page kept its place empty with a loose arrow in it, and Right from Play went nowhere, so the star could not be reached."""
    root = ET.fromstring(text)
    parents = {child: parent for parent in root.iter() for child in parent}
    by_id = {n.get('id'): n for n in root.iter('control') if n.get('id') in ('9002', '9003', '9111')}
    download, star = parents[by_id['9003']], parents[by_id['9111']]
    line = [n for n in parents[star].findall('control') if n.get('type') == 'group' and n.findtext('top') == star.findtext('top') and number(n, 'left') >= number(star, 'left')]
    arrow = [n for n in parents[star].findall('control') if n.find('texture') is not None and (n.find('texture').text or '').endswith('chevron-down.png')
             and number(download, 'left') < number(n, 'left') < number(star, 'left')]
    if len(arrow) != 1 or parents[download] is not parents[star]:
        raise ValueError('the show page changed: check its row of buttons')
    arrow[0].insert(0, ET.fromstring('<visible>Control.IsVisible(9003)</visible>'))
    away = number(download, 'left') - number(star, 'left')
    for group in line:
        group.insert(0, ET.fromstring('<animation effect="slide" end="%d,0" time="0" condition="!Control.IsVisible(9003)">Conditional</animation>' % away))
    for button, way, over in (('9002', 'onright', '9111'), ('9111', 'onleft', '9002')):
        node = by_id[button].find(way)
        if node.text != '9003':
            raise ValueError('the show page changed: check %s of %s' % (way, button))
        node.set('condition', 'Control.IsVisible(9003)')
        by_id[button].insert(list(by_id[button]).index(node) + 1, ET.fromstring('<%s>%s</%s>' % (way, over, way)))
    return ET.tostring(root, encoding='unicode')


def pages(addons):
    skin = addons / 'skin.arctic.fuse.3/1080i'
    draw_outlines(addons / 'skin.arctic.fuse.3/extras/portrait')
    for path in sorted(skin.glob('*.xml')):
        text = path.read_text(encoding='utf-8')
        new = no_back(text) if 'id="9001"' in text else None
        if new and path.name == 'MyVideoNav.xml':      # a show page scrolls to its top by moving focus out to Back and in again: an unseen stop takes over
            new = new.replace('(9001)', '(9019)')
            root = ET.fromstring(new)
            root.find('controls').append(ET.fromstring(HOP))
            new = ET.tostring(root, encoding='unicode')
        new = outlines(new or text) or new
        new = (poster_focus(new or text) if any(shape in text for shape in PICTURE_SHAPES) else None) or new
        if path.name == 'MyVideoNav.xml':
            new = show_buttons(new)
        if path.name == 'DialogVideoInfo.xml':
            new = no_close(new)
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


WORDS = ((re.compile(r'\bHold a poster\b'), 'Hold OK on a poster'), (re.compile(r'\bin one tap\b'), 'at once'), (re.compile(r'\bTAP A LINE\b'), 'SELECT A LINE'), (re.compile(r'\bTap to '), 'Press OK to '), (re.compile(r'\b[Tt]ap \(or hold\) '), 'Select '), (re.compile(r'(?<=· )tap to '), 'press OK to '), (re.compile(r'\bTap (?!at )(?=[a-z])'), 'Select '),
         (re.compile(r'(?<=you )tap (?=[a-zA-Z])'), 'select '), (re.compile(r'(?<=, )tap (?=it )'), 'select '))
NOT_ON_A_TV = {'cast.py', 'navigation.py'}      # AirPlay from an iPhone; the iPhone's touch keymap


def reword(text):
    for pattern, new in WORDS:
        text = pattern.sub(new, text)
    return text


def words(addons):
    """TV-04: nobody taps a TV. Only words on the screen: text and labels in the pages, and the scripts' own strings (never comments, descriptions or names)."""
    count = 0
    for path in sorted((addons / 'skin.arctic.fuse.3/1080i').glob('*.xml')):
        text = path.read_text(encoding='utf-8')
        new = re.sub(r'(?<=>)[^<>]*\b(?:[Tt]ap|TAP|Hold)\b[^<>]*(?=<)', lambda found: reword(found.group()), text)
        if new != text:
            path.write_text(new, encoding='utf-8', newline='')
            count += 1
    for path in sorted((addons / 'service.kodi.ios.bootstrap').rglob('*.py')):
        text = path.read_text(encoding='utf-8')
        if path.name in NOT_ON_A_TV or not re.search(r'\b[Tt]ap\b', text):
            continue
        lines, edits = text.splitlines(keepends=True), []
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.STRING and token.start[0] == token.end[0] and not token.string.lstrip('rbfuRBFU').startswith(('"""', "'''")):
                new = reword(token.string)
                if new != token.string:
                    edits.append((token.start, token.end, new))
        for (row, start), (_, end), new in reversed(edits):
            line = lines[row - 1]
            lines[row - 1] = line[:start] + new + line[end:]
        if edits:
            new = ''.join(lines)
            compile(new, str(path), 'exec')
            path.write_text(new, encoding='utf-8', newline='')
            count += 1
    return count


def steady(addons):
    """Live channels and sports go through the relay (migration/tv/service/live_steady.py), so that an ad that comes as new tracks does not stop them. The channel's
    own address stays the second try, as it was.
    The type is named (setMimeType): Kodi's screen thread asks an address without one what it is, while the page that closes its card holds Python and waits for the
    screen thread. The relay runs in Python too, so both stood still for 20 seconds (setContentLookup does not stop that question)."""
    boot = addons / 'service.kodi.ios.bootstrap'
    shutil.copyfile(Path(__file__).resolve().parents[2] / 'windows/service.kodi.windows.bootstrap/live_steady.py', boot / 'resources/lib/live_steady.py')
    change(boot / 'live.py',
           ("    item = xbmcgui.ListItem(card['label'], path=picked or card['url'])\n",
            "    import live_steady\n    live_steady.listen(xbmc)\n    picked = live_steady.through(picked or card['url'], xbmcgui.Window(10000), live=True) or picked\n"
            "    item = xbmcgui.ListItem(card['label'], path=picked or card['url'])\n    if live_steady.OPEN in (picked or ''):item.setMimeType('application/vnd.apple.mpegurl')\n"),
           ("            xbmc.Player().play(url, item)\n", "            live_steady.listen(xbmc)\n            again = '' if card.get('picked') and n == 1 else live_steady.through(url, xbmcgui.Window(10000), live=True)\n            if again:item.setMimeType('application/vnd.apple.mpegurl')\n            xbmc.Player().play(again or url, item)\n"))
    change(boot / 'live.py',
           ("    import live_opening_ring\n    monitor = xbmc.Monitor()\n    urls = [card['url']]", "    import live_opening_ring\n    import live_steady\n    monitor = xbmc.Monitor()\n    urls = [card['url']]"),
           ("                return 'played'\n        if n == 0 and card.get('picked'):", "                return 'played'\n            if live_steady.gave_up(xbmc):      # Kodi said no: the next source now, not after the whole wait\n                break\n        if n == 0 and card.get('picked'):"))
    change(boot / 'resources/lib/sports_jet.py',
           ("            address = link['address']   # a plain playlist address", "            import live_steady\n            address = live_steady.through(link['address'], xbmcgui.Window(10000)) or link['address']   # a plain playlist address"),
           ("            _play_session.opening.stage('Opening your game')\n        xbmc.Player().play(address)\n",
            "            _play_session.opening.stage('Opening your game')\n        item = xbmcgui.ListItem(path=address)\n        if live_steady.OPEN in address:item.setMimeType('application/vnd.apple.mpegurl')\n        xbmc.Player().play(address, item)\n"))


def live_back(addons):
    """Back from a channel led to "For you", whatever tab it was started on: with a remote that is the whole way again. The page now opens on the tab it was left on; the
    selection finds the channel by itself (tv_focus.py)."""
    change(addons / 'service.kodi.ios.bootstrap/live.py',
           ("            self.setProperty('tabi', '0')\n",
            "            self.setProperty('tabi', '0')\n"
            "            if mode == 'back':\n"
            "                import json\n"
            "                try:\n                    self.tab, self.cat = json.loads(xbmcgui.Window(10000).getProperty('KodiTV.LiveTab'))\n"
            "                    self.setProperty('tab', self.tab)\n"
            "                except ValueError:\n                    pass\n"),
           ("    del page\n    if started:\n",
            "    if started and mode != 'sports':\n        import json\n        xbmcgui.Window(10000).setProperty('KodiTV.LiveTab', json.dumps([page.tab, page.cat]))\n    del page\n    if started:\n"),
           ("reopen=('live,sports' if mode == 'sports' else 'live')", "reopen=('live,sports' if mode == 'sports' else 'live,back')"))


def look(addons):
    pages(addons)
    rows(addons)
    words(addons)
    wide_names(addons)
    typing(addons)
    sign_in(addons)
    menu.pages(addons)
    home_back(addons)
    exit_card(addons)
    steady(addons)
    live_back(addons)
    arrows.pages(addons)
    player(addons)


NEXT_EPISODE = '!String.IsEmpty(VideoPlayer.TVShowTitle) + !String.IsEmpty(VideoPlayer.Episode) + ![VideoPlayer.Content(movies)]'       # when that button is there
STAY = 6        # seconds the player's controls stay after the last move; 15 on the time bar and in a row of posters, where moving does not change the selection


def player(addons):
    """TV-07: the player's controls hid three seconds after they came up, also in the middle of moving through them: a mouse or a finger never needs longer.
    Every move now starts the wait again. The arrow at the top left goes: the remote's Back does the same."""
    path = addons / 'skin.arctic.fuse.3/1080i/VideoOSD.xml'
    root = ET.fromstring(path.read_text(encoding='utf-8'))
    controls = {n.get('id'): n for n in root.iter('control') if n.get('id') and n.get('type') in ('button', 'slider', 'list')}
    arrow = [n for n in root.findall('controls/control') if (n.findtext('texture') or '').endswith('chevron-left.png')]
    if not {'7101', '7103', '7111', '7112', '7124', '7131', '7201'} <= set(controls) or len(arrow) != 1:
        raise ValueError("the player's controls changed: check them with a remote")
    for node in root.findall('onload'):
        node.text = node.text.replace('Skin.SetString(OSD_Timeout,3)', 'Skin.SetString(OSD_Timeout,%d)' % STAY).replace('00:03,silent', '00:%02d,silent' % STAY)
    for ident, node in controls.items():
        if ident in ('7100', '7101'):
            continue
        for old in node.findall('onfocus') + node.findall('onunfocus'):
            node.remove(old)
        ET.SubElement(node, 'onfocus').text = 'CancelAlarm(osd_timeout,true)'
        ET.SubElement(node, 'onfocus', condition='!Player.Paused').text = 'AlarmClock(osd_timeout,Dialog.Close(videoosd),00:%02d,silent)' % (STAY if node.get('type') == 'button' else 15)
        for way in ('onup', 'ondown', 'onleft', 'onright'):
            for old in [n for n in node.findall(way) if n.text == '7101']:
                if way == 'onup':
                    old.text = '7124'
                    node.insert(list(node).index(old), ET.fromstring('<onup condition="%s">7103</onup>' % NEXT_EPISODE))
                elif ident == '7124':
                    old.text = '7103'
                else:
                    node.remove(old)
    for node in (controls['7101'], arrow[0]):
        ET.SubElement(node, 'visible').text = 'false'
    path.write_text(ET.tostring(root, encoding='unicode'), encoding='utf-8', newline='')


def typing(addons):
    """The on-screen keyboard opened on its "done" key, the farthest from every letter; it now opens in the middle of them (G). Up from the search box goes to
    the Search tab, where it says the person is, not to Home."""
    skin = addons / 'skin.arctic.fuse.3/1080i'
    for name, old, new in (('DialogKeyboard.xml', '>300</defaultcontrol>', '>144</defaultcontrol>'), ('Custom_1105_Search.xml', '<onup>9301</onup>', '<onup>9306</onup>')):
        text = (skin / name).read_text(encoding='utf-8')
        if old not in text:
            raise ValueError(name + ' changed: check typing with a remote')
        (skin / name).write_text(text.replace(old, new), encoding='utf-8', newline='')


PILLS = {'9000': '101', '9010': '102', '9020': '104'}       # a tab's rows, and its name in the top row


def home_back(addons):
    """TV-03: Back on Home goes one step at a time: from the rows to the top row, from Movies and TV to Home, and from Home out to the TV's own screen.
    The app stays as it was, so coming back is quick. Outside Android there is nothing to go out to and Back stays where it is."""
    path = addons / 'skin.arctic.fuse.3/1080i/Home.xml'
    root = ET.fromstring(path.read_text(encoding='utf-8'))
    rows = {n.get('id'): n for n in root.iter('control') if n.get('id') in PILLS}
    top = [n for n in root.iter('control') if n.get('id') == menu.LIST]
    corner = [n for n in root.iter('control') if n.get('id') in ('9206', '9207')]
    if len(rows) != len(PILLS) or len(top) != 1 or len(corner) != 2:
        raise ValueError('Home changed: check where Back goes')
    home = 'String.IsEmpty(Window(Home).Property(Portrait.Tab))'
    leave = (('SetFocus(101)', '!Control.HasFocus(101)'), ('Minimize', home + ' + Control.HasFocus(101) + System.Platform.Android'),
             ('ClearProperty(Portrait.Tab,home)', '!' + home))
    parts = [(rows[ident], (('SetFocus(%s)' % pill, ''),)) for ident, pill in PILLS.items()] + [(node, (('SetFocus(101)', ''),)) for node in corner] + [(top[0], leave)]
    for part, steps in parts:
        for node in part.iter('control'):           # a group does not listen to Back: every button and every row has to know
            if node.get('id') and node.get('type') in ('button', 'togglebutton', 'radiobutton', 'list', 'fixedlist', 'wraplist', 'panel'):
                for step, when in steps:
                    ET.SubElement(node, 'onback', {'condition': when} if when else {}).text = step
    path.write_text(ET.tostring(root, encoding='unicode'), encoding='utf-8', newline='')


def exit_card(addons):
    """TV-03: Kodi leaves "Restart" out on Android, so the card would say "Restarting" and stay; and a TV has no taskbar."""
    path = addons / 'skin.arctic.fuse.3/1080i/IOSExit.xml'
    root, cut = ET.fromstring(path.read_text(encoding='utf-8')), 0
    for card in root.find('controls').findall('control'):
        for node in [n for n in card.findall('control') if n.get('id') in ('9802', '9812')]:
            ident, top, step = node.get('id'), number(node, 'top'), number(node, 'height') + 16
            for part in card.findall('control'):
                if part is node or any('HasFocus(%s)' % ident in (v.text or '') for v in part.findall('visible')):
                    card.remove(part)
                    continue
                if number(part, 'top') > top:
                    part.find('top').text = '%d' % (number(part, 'top') - step)
                elif part.get('type') == 'image' and number(part, 'top') == 0:
                    part.find('height').text = '%d' % (number(part, 'height') - step)
                for way, to in (('onup', node.findtext('onup')), ('ondown', node.findtext('ondown'))):
                    for arrow in part.findall(way):
                        if arrow.text == ident:
                            arrow.text = to
            card.find('height').text = '%d' % (number(card, 'height') - step)
            cut += 1
    line = [n for n in root.iter('label') if n.text == 'Close hides Kodi to the taskbar. Quit ends it.']
    if cut != 2 or len(line) != 1:
        raise ValueError('the Exit card changed')
    line[0].text = 'Close keeps Kodi ready for next time. Quit ends it.'
    path.write_text(ET.tostring(root, encoding='unicode'), encoding='utf-8', newline='')


def sign_in(addons):
    """TV-08: a TV has no browser and no clipboard. The code on the screen is typed on a phone or a computer, so "Open link" and "Copy code" go, what is below them
    moves up, and the words say so."""
    words = 'Type this code on your phone or computer. This page closes by itself when you are signed in.'
    for path in sorted((addons / 'skin.arctic.fuse.3/1080i').glob('IOSSignIn*.xml')):
        root = ET.fromstring(path.read_text(encoding='utf-8'))
        parents = {child: parent for parent in root.iter() for child in parent}
        gone = [n for n in root.iter('control') if n.get('type') == 'button' and any(w in (n.findtext('label') or '') for w in ('Open link', 'Copy code'))]
        cancel = [n for n in root.iter('control') if n.get('type') == 'button' and 'Cancel' in (n.findtext('label') or '')]
        foot = [n for n in root.iter('control') if n.get('type') == 'label' and 'browser' in (n.findtext('label') or '')]
        if not gone or len(cancel) != 1 or not foot:
            raise ValueError(path.name + ' changed: check signing in on a TV')
        ids = {n.get('id') for n in gone}
        first, moved = min(number(n, 'top') for n in gone), 0
        for node in gone:
            moved += 92        # a button and the space below it
            for hidden in node.findall('visible'):
                node.remove(hidden)
            ET.SubElement(node, 'visible').text = 'false'
        card = parents[gone[0]]
        for node in card.findall('control'):
            if node not in gone and number(node, 'top') > first:
                node.find('top').text = '%d' % (number(node, 'top') - moved)
        card.find('height').text = '%d' % (number(card, 'height') - moved)
        for node in card.findall('control'):       # the card itself is drawn as a picture of the card's size
            if node.get('type') == 'image' and number(node, 'height') > 600:
                node.find('height').text = '%d' % (number(node, 'height') - moved)
        for node in foot:
            node.find('label').text = words
        start = root.find('defaultcontrol')
        if start.text in ids:
            start.text = cancel[0].get('id')
        for node in root.iter('control'):
            for way in ('onup', 'ondown'):
                for step in [s for s in node.findall(way) if s.text in ids]:
                    node.remove(step)
        path.write_text(ET.tostring(root, encoding='unicode'), encoding='utf-8', newline='')


def wide_names(addons):
    """The page that orders Home's rows kept the phone's narrow names on the wide screen: "Recommended Movies Fo..."."""
    path = addons / 'skin.arctic.fuse.3/1080i/IOSRows.xml'
    text, count = re.subn(r'(<left>78</left><top>\d+</top><width>)548(</width><height>\d+</height><font>p_pill(?:_s)?</font>)', r'\g<1>1400\2', path.read_text(encoding='utf-8'))
    if not count:
        raise ValueError('IOSRows.xml changed: check that the names of the rows fit')
    path.write_text(text, encoding='utf-8', newline='')


def apply(addons):
    addons = Path(addons)
    look(addons)
    titles(addons)
