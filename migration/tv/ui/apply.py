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
    from PIL import Image, ImageChops, ImageDraw
    for radius in RADII:
        size, big = 2 * radius, 8
        picture = Image.new('L', (size * big, size * big), 0)
        ImageDraw.Draw(picture).rounded_rectangle((0, 0, size * big - 1, size * big - 1), radius * big, fill=255)
        ImageDraw.Draw(picture).rounded_rectangle((LINE * big, LINE * big, (size - LINE) * big - 1, (size - LINE) * big - 1), max(radius - LINE, 2) * big, fill=0)
        alpha = picture.resize((size, size), Image.LANCZOS)
        white = Image.new('RGBA', (size, size), (255, 255, 255, 0))
        white.putalpha(alpha)
        white.save(Path(folder) / ('tv_ring_%d.png' % radius))
    size, big = 420, 4          # a face is 210 wide; a 4K screen shows it at 420
    circle, inner = Image.new('L', (size * big, size * big), 0), Image.new('L', (size * big, size * big), 0)
    ImageDraw.Draw(circle).ellipse((0, 0, size * big - 1, size * big - 1), fill=255)
    ImageDraw.Draw(inner).ellipse((16 * big, 16 * big, (size - 16) * big - 1, (size - 16) * big - 1), fill=255)
    for name, colour, alpha in (('tv_face_mask', 0, circle.point(lambda v: 255 - v)), ('tv_face_ring', 255, ImageChops.subtract(circle, inner))):
        picture = Image.new('RGBA', (size, size), (colour, colour, colour, 0))
        picture.putalpha(alpha.resize((size, size), Image.LANCZOS))
        picture.save(Path(folder) / (name + '.png'))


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
                inside = [layout] + [g for g in layout.findall('control') if g.get('type') == 'group' and not number(g, 'left') and not number(g, 'top')]
                pictures = next(filter(None, ([n for n in place.findall('control') if n.get('type') == 'image' and number(n, 'width') >= 60 and number(n, 'height') >= 40]
                                              for place in inside)), [])       # the Add-ons page keeps a row in a group of its own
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


def faces(root):
    """Starring and Crew: a portrait is taller than the circle, and Kodi cut the circle to the portrait's shape, so every face was flat at its top and bottom. The
    portrait is now drawn whole and a black picture with a round hole lies on it, as the posters have it; the pages behind are black. Selected, it has a white ring."""
    done = 0
    for node in root.iter('control'):
        for layout in (node.find('itemlayout'), node.find('focusedlayout')):
            for group in layout.iter('control') if layout is not None else ():
                portraits = [n for n in group.findall('control') if n.get('type') == 'image' and n.findtext('aspectratio') == 'scale' and
                             (n.findtext('texture') or '').startswith('$INFO[ListItem.Art(') and 'avatar_s' in n.find('texture').get('diffuse', '')]
                if not portraits or not node.get('id'):
                    continue
                for old in portraits:
                    if number(old, 'width') < 210:
                        group.remove(old)
                        continue
                    del old.find('texture').attrib['diffuse']
                    for condition in [n for n in old.findall('visible') if 'HasFocus' in (n.text or '')]:
                        old.remove(condition)
                last = max(list(group).index(n) for n in portraits if n in list(group))
                for name, when in (('tv_face_mask', ''), ('tv_face_ring', '<visible>Control.HasFocus(%s)</visible>' % node.get('id')))[:2 if layout.tag == 'focusedlayout' else 1]:
                    last += 1
                    group.insert(last, ET.fromstring('<control type="image"><left>0</left><top>0</top><width>210</width><height>210</height><texture>special://skin/extras/'
                                                     'portrait/%s.png</texture>%s</control>' % (name, when)))
                done += 1
    return done


def season_ring(root):
    """The season that is open is white, and selecting it only made it a hair bigger. The outline of a selected season is blue now, as on the white buttons above it."""
    for node in root.iter('control'):
        if node.get('id') != '61' or node.find('focusedlayout') is None:
            continue
        for group in node.find('focusedlayout').findall('control'):
            rings = [n for n in group.findall('control') if n.get('type') == 'image' and number(n, 'left') == -4]
            if len(rings) == 1:
                rings[0].find('texture').set('colordiffuse', BLUE)
                group.remove(rings[0])
                group.insert([n.tag == 'control' for n in group].index(True), rings[0])
                return
    raise ValueError('MyVideoNav.xml changed: check the outline of a selected season')


def season_page(root):
    """The page of one season (Kodi's list 52) was a dead end: Up from the first episode did nothing, so Play and the other seasons were out of reach. A list that stands
    directly in a scrolling page loses its own Up and Down (Kodi puts its neighbours there, here a hidden list), so it gets a group around it. And the season menu, on the
    PC an unseen place to click, is a button like the seasons of a show."""
    parents = {child: parent for parent in root.iter() for child in parent}
    episodes, menu = (next(n for n in root.iter('control') if n.get('id') == ident) for ident in ('52', '9005'))
    page = parents[episodes]
    if page.get('type') != 'grouplist' or episodes.findtext('onup') != '9002' or menu.findtext('texturefocus'):
        raise ValueError('MyVideoNav.xml changed: check the page of one season')
    group = ET.fromstring('<control type="group"><height>928</height><visible>Container.Content(episodes)</visible></control>')
    episodes.find('height').text = '928'         # four episodes under the heading, as on the page of a show: with more, the page scrolled the heading half away
    page.insert(list(page).index(episodes), group)
    page.remove(episodes)
    group.append(episodes)
    episodes.insert(list(episodes).index(episodes.find('onup')), ET.fromstring('<onup condition="Control.IsVisible(9005)">9005</onup>'))
    for tag in ('left', 'top', 'width', 'height', 'label', 'texturefocus', 'texturenofocus', 'onup', 'ondown'):
        for old in menu.findall(tag):
            menu.remove(old)
    pill = '<texture%s border="26" colordiffuse="FF2C2C2E">special://skin/extras/portrait/round_s.png</texture%s>'
    look = ('<a><left>72</left><top>70</top><width>190</width><height>52</height><font>wd_caption</font><align>center</align><aligny>center</aligny><textcolor>FFFFFFFF</textcolor>'
            '<focusedcolor>FFFFFFFF</focusedcolor><label>Seasons</label>' + pill % ('focus', 'focus') + pill % ('nofocus', 'nofocus') + '<onup>9002</onup><ondown>52</ondown></a>')
    for n, new in enumerate(ET.fromstring(look)):
        menu.insert(n, new)
    parents[menu].insert(list(parents[menu]).index(menu), ET.fromstring(
        '<control type="image"><left>68</left><top>66</top><width>198</width><height>60</height><texture border="26" colordiffuse="%s">special://skin/extras/portrait/round_s.png'
        '</texture><visible>Control.HasFocus(9005)</visible></control>' % BLUE))
    for button in root.iter('control'):
        if button.get('id') in ('9002', '9003', '9111', '9112') and button.find('ondown') is not None:
            button.insert(list(button).index(button.find('ondown')), ET.fromstring('<ondown condition="Control.IsVisible(9005)">9005</ondown>'))


def show_end(root):
    """Down to the episodes threw a show page to its very end, with the selected episode out of sight. The rows below them are not drawn while the title or the seasons are
    selected (1.1 does that for speed), so the episodes were the last thing that can be selected at that moment, and Kodi scrolls to the end for the last thing. Now
    something unseen always comes last."""
    page = next(n for n in root.iter('control') if n.get('id') == '9900')
    last = [n for n in page.iter('control') if n.get('id') == '5304']
    if len(last) != 1 or last[0].find('ondown') is not None and last[0].findtext('ondown'):
        raise ValueError('MyVideoNav.xml changed: check the end of a show page')
    for old in last[0].findall('ondown'):
        last[0].remove(old)
    ET.SubElement(last[0], 'ondown').text = '5304'
    page.append(ET.fromstring('<control type="group"><height>1</height>' + HOP.replace('9019', '9018').replace('-60', '0') + '</control>'))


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


def loose_back(text):
    """The same rule for the pages whose arrow lies loose on the page instead of in a group of its own."""
    root = ET.fromstring(text)
    parents = {child: parent for parent in root.iter() for child in parent}
    button = [n for n in root.iter('control') if n.get('id') == '9001'][0]
    around, left, top = parents[button], number(button, 'left'), number(button, 'top')
    arrow = [n for n in around.findall('control') if n.get('type') == 'image' and left <= number(n, 'left', -999) < left + 40 and top <= number(n, 'top', -999) < top + 40
             and number(n, 'width', 999) <= 130]
    if not any('chevron-left' in (n.findtext('texture') or '') for n in arrow):
        raise ValueError('The Back arrow moved')
    for node in arrow + [button]:
        around.remove(node)
    for node in root.iter('control'):
        for way in [w for w in node if w.text == '9001']:
            node.remove(way)
    return ET.tostring(root, encoding='unicode')


def no_close(text):
    """The X of a film's page did only what Back does, and lay on top of Play and the titles once the page had scrolled."""
    root = ET.fromstring(text)
    parents = {child: parent for parent in root.iter() for child in parent}
    button = [n for n in root.iter('control') if n.get('id') == '9001' and n.findtext('onclick') == 'Close']
    if len(button) != 1:
        raise ValueError('the film page changed: check its X')
    ET.SubElement(parents[button[0]], 'visible').text = 'false'
    return ET.tostring(root, encoding='unicode')


# Windows drawn for a phone, 2090 high, that 1.1 never fitted to a wide screen: where their contents begin and end, counted from the top of the screen.
TOO_TALL = {'IOSPlaylistSheet.xml': (-160, 1020), 'IOSSportsRemind.xml': (1060, 2060), 'IOSUpscaleCopy.xml': (300, 1600), 'IOSLibraryItem2.xml': (-860, 770),
            'IOSNoticeDetail.xml': (-700, 1080), 'IOSAllSet.xml': (112, 1148)}
ROOM = 1020         # what 1.1 gives a card on a screen that is 1080 high (sheets.MAX_HEIGHT)


def fit_window(name, text):
    """Some windows opened partly or wholly under the edge of the screen: the message window, the bell, a sports reminder, a title in the library, the button that ends the
    first start. A finger drags a sheet up; a remote cannot. They stand in the middle now, made smaller where they are too tall, as 1.1 does with its download sheets."""
    root = ET.fromstring(text)
    controls = root.find('controls')
    column = max(controls.findall('control'), key=lambda n: len(list(n.iter('control'))))
    sheets = [n for n in column.iter('control') if (n.findtext('texture') or '').endswith('sheet_bg.png')]
    if name in TOO_TALL:
        top, bottom = TOO_TALL[name]
    else:
        parents = {child: parent for parent in root.iter() for child in parent}
        top, bottom, node = 0, 2090, sheets[0] if len(sheets) == 1 else None
        while node is not None:
            top, node = top + number(node, 'top'), parents.get(node)
        if not top:
            raise ValueError(name + ' changed: check where its sheet begins')
    if not (number(column, 'left') in (420, 36) or name == 'IOSAllSet.xml') or bottom - top < 500:
        raise ValueError(name + ' changed: check where it stands on the screen')

    def lowest(node, y):
        found = []
        for child in node.findall('control'):
            here = y + (number(child, 'top') if child.find('top') is not None or number(child, 'height') != 2090 or child.find('bottom') is None else 1080 - 2090 - number(child, 'bottom'))
            if child.get('type') == 'button' and number(child, 'height') != 2090:
                found.append(here + number(child, 'height'))
            found += lowest(child, here)
        return found
    if max(lowest(column, number(column, 'top')) or [0]) > bottom:
        raise ValueError(name + ' has a button below its last line: check TOO_TALL')
    for node in list(column.iter('control')):
        phone = (number(node, 'width'), number(node, 'height')) == (1080, 2090)
        if phone and node.get('type') in ('button', 'image') and node not in sheets:          # the unseen place beside a sheet that a finger touches to close it; the phone's own dimming
            for old in node.findall('visible'):
                node.remove(old)
            ET.SubElement(node, 'visible').text = 'false'
        elif node.get('type') == 'image' and (node.findtext('texture') or '').rsplit('/', 1)[-1] in ('sheet_bg.png', 'r27.png') and number(node, 'height') > bottom - top:
            node.find('height').text = str(int(bottom - top))           # a card, round at its foot too
            node.find('texture').text = 'special://skin/extras/portrait/round.png'
            node.find('texture').set('border', '64')
    scale, middle = min(1.0, ROOM / (bottom - top)), (top + bottom) / 2
    if scale == 1:
        for old in column.findall('top'):
            column.remove(old)
        column.insert(0, ET.fromstring('<top>%d</top>' % (540 - middle + (80 if name == 'IOSAllSet.xml' else 0))))
    else:       # the point that stays where it is while the rest shrinks: the middle of the card ends in the middle of the screen
        column.append(ET.fromstring('<animation effect="zoom" start="%.2f" end="%.2f" time="0" center="960,%d" condition="true">Conditional</animation>'
                                    % (scale * 100, scale * 100, (540 - scale * middle) / (1 - scale))))
    if name != 'IOSAllSet.xml':
        dim = [n for n in controls.findall('control') if n.get('type') == 'image' and (n.findtext('texture') or '').endswith('white.png')]
        if len(dim) != 1:
            raise ValueError(name + ' changed: check what lies behind it')
        dim[0].find('texture').set('colordiffuse', 'CC000000')
    return ET.tostring(root, encoding='unicode')


def rows_into_view(root):
    """The channel editor: its third row was half and its fourth wholly under the edge, and stayed there. Kodi scrolls to the next part of a page, but all rows are one part.
    The rows now move up far enough for the one that is selected, under the search box and the tabs. (Inside Kodi's own scrolling part they would be cut off first and moved
    after that, so that part is a plain group now.)"""
    parents, moved = {child: parent for parent in root.iter() for child in parent}, 0
    for page in [n for n in root.iter('control') if n.get('id') in ('9304', '9305') and n.get('type') == 'grouplist']:
        rows, view = page.find('control'), number(page, 'height') or 1080 - number(page, 'top') - number(page, 'bottom')
        needed = {}
        for button in [n for n in rows.findall('control') if n.get('type') == 'button' and n.get('id')]:
            below = number(button, 'top') + number(button, 'height') - view
            if below > 0:
                needed.setdefault(int(below + 40), []).append('Control.HasFocus(%s)' % button.get('id'))
        for way, condition in needed.items():
            rows.append(ET.fromstring('<animation effect="slide" end="0,%d" time="200" tween="cubic" easing="out" condition="%s">Conditional</animation>' % (-way, ' | '.join(condition))))
            moved += 1
        home, top = parents[page], number(page, 'top')
        ground = next(n for n in home.findall('control') if n.get('type') == 'image' and number(n, 'height') >= 1080)
        for tag in ('orientation', 'usecontrolcoords', 'bottom'):
            for old in page.findall(tag):
                page.remove(old)
        page.set('type', 'group')
        home.remove(page)
        home.insert(list(home).index(ground) + 1, page)
        if moved == len(needed):        # once: what the rows disappear under
            cover = ET.fromstring(ET.tostring(ground, encoding='unicode'))
            cover.find('height').text = '%d' % top
            home.insert(list(home).index(page) + 1, cover)
    if not moved:
        raise ValueError('IOSLiveEdit.xml changed: check that its lower rows come into view')


def updates_page(root):
    """Add-on Updates: its rows ran on under the edge of the screen, with Check Now below them. The rows scroll in the part of the screen there is, and Check Now stands
    under them, always in sight."""
    parents = {child: parent for parent in root.iter() for child in parent}
    by_id = {n.get('id'): n for n in root.iter('control') if n.get('id')}
    rows, foot = by_id['9310'], parents[by_id['9652']]
    page, view = parents[rows], parents[parents[rows]]
    top, bottom = 204, 884
    fade = [n for n in view.findall('control') if (n.findtext('texture') or '').endswith('fade_down.png')]
    cover = [n for n in view.findall('control') if n.get('type') == 'image' and number(n, 'height') == 190]
    parts = foot.findall('control')
    if (len(rows.findall('control')), number(page, 'top'), len(fade), len(cover), [number(n, 'top') for n in parts]) != (11, 360, 1, 1, [1550, 1560, 1630]):
        raise ValueError('IOSAddonUpdates.xml changed: check that its rows come into view')
    view.remove(fade[0])
    cover[0].find('height').text = '%d' % top
    page.find('top').text = '%d' % top
    page.find('height').text = rows.find('height').text = '%d' % (bottom - top)
    for spare in rows.findall('control')[8:]:         # Check Now under a short list, and the room for the one that stands still
        rows.remove(spare)
    foot.find('visible').text = '!String.IsEqual(Window().Property(rows),0)'
    for node, at in zip(parts, (bottom, bottom + 6, bottom + 62)):
        node.find('top').text = '%d' % at
    parts[0].find('height').text = '%d' % (1080 - bottom)
    for node in root.iter('control'):
        for way in [w for w in node if w.text == '9651']:
            if node is by_id['9652']:
                node.remove(way)
            else:
                way.text = '9652'
        if node.get('id') == '9608':
            ET.SubElement(node, 'ondown').text = '9652'


def not_a_place(root):
    """The three lists behind the big picture on Home, Movies and TV are one point large and only hand out the titles. Going right from the side bar could select one:
    nothing on the screen showed a selection until the next press."""
    lists = [n for n in root.iter('control') if n.get('type') == 'list' and n.get('id') in ('4000', '14000', '24000') and n.findtext('width') == '1']
    if len(lists) != 3:
        raise ValueError('Home changed: check the lists behind the big picture')
    for node in lists:
        ET.SubElement(node, 'enable').text = 'false'


CLOSED_BY_X = {'IOSTrackMenu.xml': '9500', 'IOSPictureMenu.xml': '9500', 'IOSNoticeDetail.xml': '9700', 'IOSLibraryItem.xml': '9200', 'IOSLibraryItem2.xml': '9001',
               'IOSUpscaleCopy.xml': '9200', 'IOSPlayOnTV.xml': '9500'}


def no_x(name, text):
    """Six small windows opened with their X selected: the first press of OK closed them again. A remote has Back for that, so the X goes, and the first real choice is
    selected."""
    root = ET.fromstring(text)
    parents = {child: parent for parent in root.iter() for child in parent}
    button = [n for n in root.iter('control') if n.get('type') == 'button' and n.get('id') == CLOSED_BY_X[name]]
    group = parents[button[0]] if len(button) == 1 else ()
    drawn = [n for n in group if re.search(r'(close_disc|close_cross|xmark)\.png$', n.findtext('texture') or '')]
    if not drawn:
        raise ValueError(name + ' changed: check its X')
    loose = [n for n in root.iter('control') if n.get('id') == '9097' and n.findtext('label') == 'Close']       # 1.1 adds one for the mouse, in the corner of the screen
    for node in button + drawn + loose:
        for old in node.findall('visible'):
            node.remove(old)
        ET.SubElement(node, 'visible').text = 'false'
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
            show_end(root)
            season_ring(root)
            season_page(root)
            new = ET.tostring(root, encoding='unicode')
        if path.name in TOO_TALL or path.name.startswith('IOSBell'):
            new = fit_window(path.name, new or text)
        if path.name == 'IOSLiveEdit.xml':
            root = ET.fromstring(new or text)
            rows_into_view(root)
            new = ET.tostring(root, encoding='unicode')
        if path.name in ('IOSDebridPick.xml', 'IOSWatchHistory.xml', 'IOSLibraryShow.xml'):
            new = loose_back(new or text)
        if path.name in ('IOSAddonUpdates.xml', 'Home.xml'):
            root = ET.fromstring(new or text)
            (updates_page if path.name == 'IOSAddonUpdates.xml' else not_a_place)(root)
            new = ET.tostring(root, encoding='unicode')
        if path.name in CLOSED_BY_X:
            new = no_x(path.name, new or text)
        new = outlines(new or text) or new
        new = (poster_focus(new or text) if any(shape in text for shape in PICTURE_SHAPES) else None) or new
        if path.name == 'MyVideoNav.xml':
            new = show_buttons(new)
        if path.name == 'DialogVideoInfo.xml':
            new = no_close(new)
        if path.name in ('MyVideoNav.xml', 'DialogVideoInfo.xml'):
            root = ET.fromstring(new)
            if faces(root) != 4:
                raise ValueError('%s changed: check its Starring and Crew rows' % path.name)
            new = ET.tostring(root, encoding='unicode')
        if new:
            path.write_text(new, encoding='utf-8', newline='')


def service(folder):
    """The wide version's own service. The two watchers that scroll a show page to its top use the unseen stop instead of the Back button (pages)."""
    for name in ('show_watch.py', 'showtop.py'):
        path = Path(folder) / name
        text = path.read_text(encoding='utf-8')
        if '(9001)' not in text:
            raise ValueError(name + ' changed: check how a show page scrolls to its top')
        path.write_text(text.replace('(9001)', '(9019)'), encoding='utf-8', newline='')
    # Two seconds without episodes and the show page was swapped for the bare page of one season. That is right on a PC; a TV may just be slow, and Kodi says so.
    change(Path(folder) / 'show_watch.py', ('EARLY = 2.0 ', 'EARLY = 6.0 '), ("updating = xbmc.getCondVisibility('Container.IsUpdating')\n",
           "updating = xbmc.getCondVisibility('Container.IsUpdating') or (clock() - (state['since'] or clock()) < 40 and xbmc.getCondVisibility('Container(60).IsUpdating'))\n"))
    change(Path(folder) / 'subtitle_key.py', ('            self.setFocusId(9831)\n', OUTSIDE % 'KEY_PAGE' + '            self.setFocusId(9832)\n'), ("'Paste your SubDL key'", "'Your SubDL key'"))        # key_cards
    said(Path(folder))
    phone_words(Path(folder))


WORDS = ((re.compile(r'\bHold a poster\b'), 'Hold OK on a poster'), (re.compile(r'\bin one tap\b'), 'at once'), (re.compile(r'\bTAP A LINE\b'), 'SELECT A LINE'), (re.compile(r'\bTap to '), 'Press OK to '), (re.compile(r'\b[Tt]ap \(or hold\) '), 'Select '), (re.compile(r'(?<=· )tap to '), 'press OK to '), (re.compile(r'\bTap (?!at )(?=[a-z])'), 'Select '),
         (re.compile(r'(?<=you )tap (?=[a-zA-Z])'), 'select '), (re.compile(r'(?<=, )tap (?=it )'), 'select '))
# Sentences that named the phone, the PC or a tap. A new one stops the build (phone_words).
SAID = (
    ('Zips sent with Share or AirDrop and ones copied into the Kodi folder are', 'Zips in the Kodi folder are'), ('Sent with Share or AirDrop', 'Files sent to Kodi'),
    ('Space left is not available right now.', 'Space left unknown'),      # it was cut off in the bar of the library's files
    ('A .txt file from the Files app', 'A .txt file on this TV'), ('Download it to the Files app', 'Download it'), ('Off in iPhone Settings', 'Off'), ('refused in iPhone Settings', 'refused'),
    ('This build has no iPhone notifications yet. They need the newer Kodi framework (r8). In-app messages still work.', 'A TV shows messages inside Kodi only.'),
    ('iPhone notifications are off for Kodi. Turn them on in iPhone Settings > Notifications > Kodi, then try again.', 'Messages are off.'),
    ('Test notification: iPhone alerts work.', 'Test message: it works.'), ('iOS took the audio from Kodi (a call or another app)', 'Another app took the audio from Kodi'),
    ('Refused this phone', 'Refused this TV'), ('The site refused this phone', 'The site refused this TV'), ('A notification on this phone.', 'A message on this TV.'),
    ('Copy your key on that page, then choose Paste key.', 'Find your key on that page, then choose Enter key.'), ("else 'this phone'", "else 'this TV'"),
    ('Paste the links your provider gave you. They stay on this phone.', 'Type the links your provider gave you. They stay on this TV.'), ('Paste the XMLTV link.', 'The XMLTV link'),
    ('Opens a code page with an Open link button. Sign in with Google, then come back.', 'Shows a code to use on your phone.'), ('Opens a box to paste the key into.', 'Opens the keyboard.'),
    ('Copy it again from %s.', 'Find it at %s and type it again.'), ('Copy it from %s and paste it here.', 'Find it at %s and type it here.'),
    ("'Paste a list', 'detail': 'Paste what you copied from Notes'", "'Type a title', 'detail': 'With the keyboard on the screen'"), ('Copy your list in Notes first, or pick a text file.', 'Type a title, or pick a text file with your list.'),
    ("'Paste your list'", "'Title of a film or show'"), ("'Paste the list', 'Or choose a text file.", "'Type a title', 'Or choose a text file with your list."),
    ('files on the phone open', 'files on this TV open'), ('or on the phone opens', 'or on this TV opens'), ('stays on the phone.', 'stays on this TV.'), ('So the phone does not', 'So this TV does not'),
    (' is still being tested on the phone.', ' is still being tested.'), ('The original stays for the phone and older TVs.', 'The original stays for older TVs.'), ("'Watching on a TV'", "'Watching on another TV'"),
    ('uses only what is on the phone', 'uses only what is on this TV'), ('crests on the phone', 'crests on this TV'), ('then off the phone', 'then off this TV'), ('reaches the phone slower', 'reaches this TV slower'), ('the phone spent %.1f s', 'this TV spent %.1f s'), ('nothing kept on the phone', 'nothing kept on this TV'),
    ('Duplicate removed from the phone', 'Duplicate removed from this TV'), ('re-encoded on the phone;', 're-encoded on this TV;'), ('Straight to Google Drive, not the phone', 'Straight to Google Drive, not this TV'),
    ('removed from the phone instead', 'removed from this TV instead'), ('Keep Kodi open and the phone plugged in;', 'Keep Kodi open;'),
    ('=== Kodi iOS support log ===', '=== Kodi Reimagined for TV support log ==='), ('Kodi on your iPhone is the server', 'Kodi on this TV is the server'),
    ('Ready on iPhone and Apple TV', 'Ready on this TV'), ('Plays on iPhone already · TV after this', 'Plays on this TV already'), ('it still plays on this iPhone', 'it still plays on this TV'),
    ("'iPhone); Library status", "'TV); Library status"), ('iPhone navigation / recovery', 'Navigation / recovery'),
    ('iPhone and Google Drive', 'This TV and Google Drive'), ('not available on iPhone yet', 'not available on a TV yet'), ('Restart Kodi iOS to', 'Restart Kodi to'), ('THIS IPHONE', 'THIS TV'),
    ("Apple's AI super resolution needs iOS 26. Videos", 'Not on a TV yet. Videos'), ("Apple's AI super resolution · iOS 26", 'AI super resolution'),
    ('AI Upscale needs iOS 26 (not available on this device)', 'AI Upscale is not available on this TV'), ('memory than iOS gives an app', 'memory than an app gets'),
    ('No AI upscaler on Windows', 'No AI upscaler on a TV'), ('The PC could not check', 'This TV could not check'), ('The PC still sends', 'This TV still sends'),
    ('Check Settings › Privacy & Security › Local Network › Kodi, and that the TV and iPhone are on the same Wi-Fi.', 'Check that both are on the same Wi-Fi.'),
    ('Tap Check Now to', 'Select Check Now to'), ('Not this title: tap to see', 'Not this title: press OK to see'), ('tap for why', 'press OK for why'), ('then tap Apply', 'then select Apply'),
    ('Tap Continue to', 'Select Continue to'), ('Tap Remind me', 'Select Remind me'), ('Tap a quality, it', 'Select a quality, it'),
    ("notification('Kodi iOS'", "notification('Kodi'"), ("'info':'Kodi iOS'", "'info':'Kodi'"), ("item.get('kind'),'Kodi iOS')", "item.get('kind'),'Kodi')"), ("or 'Kodi iOS'", "or 'Kodi'"),
    ("APP = 'Kodi iOS'", "APP = 'Kodi Reimagined'"), ('Notification(Kodi iOS,', 'Notification(Kodi,'),
)
PHONE = re.compile(r'\biPhones?\b|\b(?:on|off|from|and|reaches) the phone\b|\bAirDrop\b|\bFiles app\b|\bthis computer\b|\bCtrl\b|\bthe PC\b|\bThe PC\b|\b[Tt]ap (?:to|a|the|for)\b|\bswipe (?:up|down|left|right)\b|\bthis phone\b|\b[Pp]aste (?:a|the|your|what|it|key|from)\b')
# Sending a video from here to another TV needs the PC's helper, which a TV has not got; the capability notes are for us and on no page.
NOT_SHOWN = {'signin_dialogs.py', 'cast.py', 'navigation.py', 'library_tools.py', 'airplay_helper.py', 'playontv_ui.py', 'capabilities.py', 'gesture_note.py', 'notice_help.py', 'notices.py', 'vpn_check.py', 'service.py'}
NOT_ON_A_TV = {'cast.py', 'navigation.py'}      # AirPlay from an iPhone; the iPhone's touch keymap


def reword(text):
    for pattern, new in WORDS:
        text = pattern.sub(new, text)
    return text


def said(*folders):
    """The exact sentences of SAID, in the pages and the scripts."""
    for path in [p for folder in folders for p in sorted(folder.rglob('*.py')) + sorted(folder.glob('*.xml'))]:
        text = new = path.read_text(encoding='utf-8')
        for old, better in SAID:
            new = new.replace(old, better)
        if new != text:
            path.write_text(new, encoding='utf-8', newline='')


def phone_words(*folders):
    """Sentences on a page that still speak of a phone, a PC or a tap."""
    import ast
    found = []
    for folder in folders:
        for path in sorted(folder.rglob('*.py')):
            if path.name in NOT_SHOWN:
                continue
            tree = ast.parse(path.read_text(encoding='utf-8'))
            skip = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                    skip.add(id(node.value))
                elif isinstance(node, ast.Call) and 'log' in ast.unparse(node.func).lower():
                    skip.update(id(child) for child in ast.walk(node))
            found += ['%s: %s' % (path.name, node.value[:120]) for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip
                      and ' ' in node.value and not node.value.startswith('Mozilla/') and PHONE.search(node.value)]
    if found:
        raise ValueError('These sentences still speak of a phone, a PC or a tap (SAID in migration/tv/ui/apply.py):\n' + '\n'.join(found))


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
    key_cards(addons)          # before the outlines are drawn
    pages(addons)
    rows(addons)
    words(addons)
    said(addons / 'service.kodi.ios.bootstrap', addons / WATCH, addons / 'skin.arctic.fuse.3/1080i')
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
    phone_words(addons / 'service.kodi.ios.bootstrap', addons / WATCH)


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


def without(root, idents):
    """The Exit card without these buttons: what stood below them moves up, the card gets shorter, and the arrows go past. Returns how many went."""
    cut = 0
    for card in root.find('controls').findall('control'):
        for node in [n for n in card.findall('control') if n.get('id') in idents]:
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
    return cut


def exit_card(addons, gone=('9802', '9812'), said=(('Close hides Kodi to the taskbar. Quit ends it.', 'Close keeps Kodi ready for next time. Quit ends it.'),
                                                   ('Quit or Restart pauses them', 'Quit pauses them'))):
    """TV-03: Kodi leaves "Restart" out on Android, so the card would say "Restarting" and stay; and a TV has no taskbar."""
    path = addons / 'skin.arctic.fuse.3/1080i/IOSExit.xml'
    root = ET.fromstring(path.read_text(encoding='utf-8'))
    if without(root, gone) != 2:
        raise ValueError('the Exit card changed')
    for old, new in said:
        line = [n for n in root.iter('label') if old in (n.text or '')]
        if len(line) != 1:
            raise ValueError('the Exit card changed: ' + old)
        line[0].text = line[0].text.replace(old, new)
    path.write_text(ET.tostring(root, encoding='unicode'), encoding='utf-8', newline='')


def key_cards(addons):
    """The Premiumize and the subtitle key: "Open key page" and Ctrl+V are for a PC. A TV has no browser and nothing to paste, so the steps are for the phone and one button
    opens the keyboard. What is typed can be seen: a long key typed blind with a remote goes wrong."""
    for name, first in (('IOSPremiumizeKey.xml', 9841), ('IOSSubtitleKey.xml', 9831)):
        path = addons / 'skin.arctic.fuse.3/1080i' / name
        root = ET.fromstring(path.read_text(encoding='utf-8'))
        by = {n.get('id'): n for n in root.iter('control') if n.get('id')}
        top, key, later = (by[str(first + n)] for n in range(3))
        card = next(p for p in root.iter('control') if top in p.findall('control'))
        moved = int(number(key, 'top') - number(top, 'top'))
        for tag in ('textcolor', 'focusedcolor', 'texturefocus', 'texturenofocus'):        # the white button is the one that is left
            key.remove(key.find(tag))
            key.append(top.find(tag))
        card.remove(top)
        for node in card.findall('control'):
            if number(node, 'top') >= number(top, 'top'):
                node.find('top').text = '%d' % (number(node, 'top') - moved)
        for node in [card] + [n for n in card.findall('control') if n.get('type') == 'image' and number(n, 'height') > 600]:
            node.find('height').text = '%d' % (number(node, 'height') - moved)
        for node, up, down in ((key, first + 2, first + 2), (later, first + 1, first + 1)):
            for tag, value in (('onup', up), ('ondown', down)):
                for old in node.findall(tag):
                    node.remove(old)
                ET.SubElement(node, tag).text = str(value)
        for control in root.iter('defaultcontrol'):
            control.text = str(first + 1)
        plate = [n for n in card.findall('control') if n.get('type') == 'image' and number(n, 'width') == 800]
        if len(plate) != 1 or number(card, 'width') != 800:
            raise ValueError(name + ' changed: check the key page on a TV')
        ready = ET.SubElement(card, 'control', {'type': 'group'})       # the key's page, to scan with the phone
        ET.SubElement(ready, 'visible').text = '!String.IsEmpty(Window().Property(KodiTV.qr))'
        for tag, value in (('left', 820), ('top', 0), ('width', 440), ('height', 700)):
            ET.SubElement(ready, tag).text = str(value)
        for kind, parts in (('image', (('left', 0), ('top', 104), ('width', 400), ('height', 400), ('aspectratio', 'keep'), ('texture', '$INFO[Window().Property(KodiTV.qr)]'))),
                            ('label', (('left', 0), ('top', 516), ('width', 400), ('height', 66), ('font', 'wd_caption'), ('textcolor', '99EBEBF5'), ('align', 'center'),
                                       ('label', 'Scan it to open the page on your phone.'), ('wrapmultiline', 'true')))):
            part = ET.SubElement(ready, 'control', {'type': kind})
            for tag, value in parts:
                ET.SubElement(part, tag).text = str(value)
        for node in (card, plate[0]):
            node.find('width').text = '1268'
        text = ET.tostring(root, encoding='unicode')
        for old, new in (('Open the key page', 'On your phone or computer'), ('Copy your API key', 'Find your API key'), ('Copy your key', 'Find your key'), ('Paste it here', 'Type it here'),
                         ('Choose Paste key. Ctrl+V works in the box.', 'Choose Enter key, then use the remote.'), ('Paste key', 'Enter key')):
            text = text.replace(old, new)
        if 'aste' in re.sub('<[^>]*>', '', text) or 'Enter key' not in text:
            raise ValueError(name + ' changed: check the key page on a TV')
        path.write_text(text, encoding='utf-8', newline='')
    change(addons / 'service.kodi.ios.bootstrap/premiumize_key_card.py', ('self.setFocusId(9841)', 'import tv_code;tv_code.show(self,ui.KEY_URL);self.setFocusId(9842)'),
           ("'Paste your Premiumize key',type=xbmcgui.INPUT_ALPHANUM,option=xbmcgui.ALPHANUM_HIDE_INPUT", "'Your Premiumize key',type=xbmcgui.INPUT_ALPHANUM"))


# In a window of another add-on: the picture of the address that follows (tv_code.py).
OUTSIDE = ("            try:\n                import os, sys, xbmcaddon\n"
           "                sys.path.append(os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib'))\n"
           "                import tv_code\n                tv_code.show(self, %s)\n            except Exception:\n                pass\n")
PLACES = {'IOSSignInAllDebrid.xml': 'alldebrid.com/pin', 'IOSSignInDrive.xml': 'google.com/device', 'IOSSignInPremiumize.xml': 'premiumize.me/device', 'IOSSignInRealDebrid.xml': 'real-debrid.com/device',
          'IOSSignInSimkl.xml': 'simkl.com/pin', 'IOSSignInTMDb.xml': 'trakt.tv/activate', 'IOSSignInTorBox.xml': 'tor.box/link', 'IOSSignInTrakt.xml': 'trakt.tv/activate'}
WIDE, TALL, SIDE = 1440, 800, 680       # the sign-in card, and where its right half starts


def sign_in(addons):
    """TV-08: a TV has no browser and no clipboard, so "Open link" and "Copy code" go. The owner asked for a picture to scan with the code under it (2026-12-24): they
    stand on the left, as large as the card allows because people sit far away; what to do and the buttons stand on the right."""
    folder = addons / 'skin.arctic.fuse.3/1080i'
    if sorted(PLACES) != sorted(p.name for p in folder.glob('IOSSignIn*.xml')):
        raise ValueError('There is another sign-in page: check signing in on a TV')
    for name, place in PLACES.items():
        path = folder / name
        root = ET.fromstring(path.read_text(encoding='utf-8'))
        parents = {child: parent for parent in root.iter() for child in parent}
        buttons = [n for n in root.iter('control') if n.get('type') == 'button']
        gone = {n.get('id') for n in buttons if any(w in (n.findtext('label') or '') for w in ('Open link', 'Copy code'))}
        kept = sorted((n for n in buttons if n.get('id') not in gone), key=lambda n: number(n, 'top'))
        cancel = [n for n in kept if 'Cancel' in (n.findtext('label') or '')]
        if not gone or len(cancel) != 1:
            raise ValueError(name + ' changed: check signing in on a TV')
        card, found = parents[cancel[0]], set()
        nodes = card.findall('control')
        turn, below = {}, 372          # the buttons, one under the other, from here
        for node in kept:
            turn[node.get('id')] = below
            below += number(node, 'height') + 16
        foot = below + 16
        down = (TALL - (foot + 40 - 56)) // 2 - 56          # the right half stands in the middle, whatever the number of buttons (owner, 2026-12-24)

        def at(node, left, top, width, height):
            for tag, value in (('left', left), ('top', top), ('width', width), ('height', height)):
                node.find(tag).text = '%d' % value

        def says(node, text):
            node.find('label').text = text

        for node in nodes:
            label, top, height, texture = node.findtext('label') or '', number(node, 'top'), number(node, 'height'), node.findtext('texture') or ''
            owner = re.search(r'HasFocus\((\d+)\)', ' '.join(v.text or '' for v in node.findall('visible')))
            ident = owner.group(1) if owner else node.get('id')
            if ident in gone or 'SIGN IN WITH' in label:
                card.remove(node)
            elif ident in turn:
                at(node, SIDE, turn[ident] + down, WIDE - SIDE - 60, height)
            elif node.get('type') == 'image' and height > 600:
                at(node, 0, 0, WIDE, TALL), found.add('card')
            elif node.get('type') == 'image' and top == 280:
                at(node, 40, 40, 580, TALL - 80), found.add('panel')
            elif node.get('type') in ('image', 'label') and top < 130:
                node.find('left').text = '%d' % (number(node, 'left') - 400 + (SIDE + WIDE - 60) // 2)
                node.find('top').text = '%d' % (top + 28 + down)
                found.add('tile')
            elif top == 138:
                at(node, SIDE, 166 + down, WIDE - SIDE - 60, height), found.add('title')
            elif top == 196:
                at(node, SIDE, 232 + down, WIDE - SIDE - 60, 124), found.add('steps')
                says(node, 'Scan the QR code with your phone, or go to [B]%s[/B] on any phone or computer. Type the code if it asks for it.' % place)
            elif 'YOUR CODE' in label:
                at(node, 50, 540, 560, 32), found.add('heading')
                says(node, '[B]YOUR CODE[/B]')
                for old in node.findall('visible'):
                    node.remove(old)
            elif top == 330:
                at(node, 50, 576, 560, 84), found.add('code')
                if name in ('IOSSignInDrive.xml', 'IOSSignInSimkl.xml'):          # nine signs; the others have at most eight
                    node.find('font').text = 'wd_page'
            elif top == 426:
                at(node, 50, 676, 560, 40), found.add('time')
            elif 'browser' in label or 'Open link opens' in label:
                if 'foot' in found:
                    card.remove(node)
                    continue
                at(node, SIDE, foot + down, WIDE - SIDE - 60, 40), found.add('foot')
                says(node, 'This page closes by itself when you are signed in.')
                for old in node.findall('visible'):
                    node.remove(old)
            else:
                raise ValueError('%s changed: %s at %s' % (name, label or texture or node.get('id'), top))
        if len(found) != 9:
            raise ValueError('%s changed: found only %s' % (name, sorted(found)))
        card.find('width').text, card.find('height').text = str(WIDE), str(TALL)
        ready = 'String.IsEmpty(Window().Property(KodiTV.qr))'
        picture = ET.SubElement(card, 'control', {'type': 'image'})
        for tag, value in (('left', '100'), ('top', '64'), ('width', '460'), ('height', '460'), ('aspectratio', 'keep'), ('texture', '$INFO[Window().Property(KodiTV.qr)]'), ('visible', '!' + ready)):
            ET.SubElement(picture, tag).text = value
        instead = ET.SubElement(card, 'control', {'type': 'label'})
        for tag, value in (('left', '50'), ('top', '64'), ('width', '560'), ('height', '460'), ('font', 'wd_page'), ('textcolor', 'FFFFFFFF'), ('align', 'center'), ('aligny', 'center'),
                           ('label', 'Go to[CR][B]%s[/B]' % place.replace('/', '[CR]/')), ('wrapmultiline', 'true'), ('visible', ready)):
            ET.SubElement(instead, tag).text = value
        root.find('defaultcontrol').text = cancel[0].get('id')
        ring = [n.get('id') for n in kept]
        for n, node in enumerate(kept):
            for way, to in (('onup', ring[n - 1]), ('ondown', ring[(n + 1) % len(ring)])):
                for old in node.findall(way):
                    node.remove(old)
                ET.SubElement(node, way).text = to
        path.write_text(ET.tostring(root, encoding='unicode'), encoding='utf-8', newline='')
    codes(addons)


def codes(addons):
    """The addresses for the pictures, no browser anywhere, and Google's own sign-in for TVs."""
    lib, drive = addons / 'service.kodi.ios.bootstrap/resources/lib', addons / 'script.module.clouddrive.common/clouddrive/common'
    ours = Path(__file__).resolve().parents[1] / 'signin'
    shutil.copy2(ours / 'tv_code.py', lib / 'tv_code.py')
    change(lib / 'native_open.py', ('def library(xbmcvfs=None):return True', 'def library(xbmcvfs=None):return None      # a TV has no browser'),
           ('    try:os.startfile(str(address));return True\n    except OSError:return False', '    return False'))
    change(lib.parents[1] / 'more_signin_page.py', ('   import webbrowser;return lambda url:webbrowser.open(url)', '   return None      # a TV has no browser'))
    # Kodi's own search of add-ons asked twice: Back on the keyboard brought the keyboard again.
    change(lib.parents[1] / 'addon_search.py', ("  xbmc.executebuiltin('Container.Update(%s,replace)'%addon_search.BASE);return\n",
                                                "  import urllib.parse\n  text=xbmcgui.Dialog().input('Search add-ons',type=xbmcgui.INPUT_ALPHANUM).strip()\n"
                                                "  if text:xbmc.executebuiltin('Container.Update(%s%s)'%(addon_search.BASE,urllib.parse.quote(text,safe='')))\n  return\n"))
    change(lib / 'signin_sheet.py', ("                for key, value in props.items():\n", "                import tv_code\n                tv_code.show(self, block.get('url') or '')\n                for key, value in props.items():\n"),
           ('self.setFocusId(OPEN if can_open else CANCEL)', 'self.setFocusId(CANCEL)'))
    for name, line in (('debrid_signin_ui.py', "else PAGE   # AllDebrid's own address for this code, else its pin page\n"), ('torbox_signin_ui.py', "else 'https://torbox.app/oauth/device'\n"),
                       ('more_signin_ui.py', "else 'https://' + service.PAGE\n")):
        change(lib / name, (line, line + "        spec['signin']['url'] = where['url']\n"))
    change(lib / 'simkl_signin_ui.py', ("        picked = choose(pin_spec(pin['user_code'], pin.get('expires_in') or 900, can_open=open_link is not None))\n",
                                        "        sheet = pin_spec(pin['user_code'], pin.get('expires_in') or 900, can_open=False)\n        sheet['signin']['url'] = url\n        picked = choose(sheet)\n"))
    for name, service, page in (('debrid_signin_ui.py', 'AllDebrid', 'alldebrid.com/offer'), ('torbox_signin_ui.py', 'TorBox', 'torbox.app/pricing')):
        text = (lib / name).read_text(encoding='utf-8')
        text, count = re.subn(r"\{'label': 'Open %s', 'detail': '[^']*'\}" % service, "{'label': 'Check again', 'detail': 'Subscribe at %s on your phone or computer first.'}" % page, text)
        if count != 1:
            raise ValueError(name + ' changed: check an account without a subscription on a TV')
        (lib / name).write_text(text, encoding='utf-8', newline='')
        change(lib / name, ("        if picked == 0 and open_link is not None:\n            open_link(UPGRADE)\n            opened = True\n            continue\n",
                            "        if picked == 0:\n            if recheck is not None and recheck():\n                notify('info', '%s is ready', 'Streams can use it now.')\n                return 'signed-in'\n"
                            "            notify('info', 'No subscription yet', 'It can take a minute after paying.')\n            continue\n" % service))
    # The phone's build gives TMDb Helper's Trakt sign-in the same page (scripts/tmdb_signin_patch.py); the wide one kept a plain box whose text ran into its bar.
    change(addons / HELPER / 'tmdbhelper/lib/api/trakt/authenticator.py',
           ("        auth_dialog = DialogProgress()\n        auth_dialog.create(self.auth_dialog_head, self.auth_dialog_text)\n        return auth_dialog",
            "        import os, sys, xbmcaddon\n        sys.path.append(os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib'))\n"
            "        import tmdb_signin\n        return tmdb_signin.progress(self.user_code, self.expires_in)"))
    change(lib / 'tmdb_signin.py', ("                    self.getControl(204).setLabel(signin_dialogs.spaced(code))\n",
                                    "                    self.getControl(204).setLabel('[B]%s[/B]' % code)\n                    import tv_code\n                    tv_code.show(self, 'https://trakt.tv/activate/' + str(code))\n"))
    change(addons / 'script.trakt/resources/lib/deviceAuthDialog.py', ("        authcode.setLabel(self.code)\n", "        authcode.setLabel('[B]%s[/B]' % self.code)\n" + re.sub('(?m)^    ', '', OUTSIDE % "'https://trakt.tv/activate/' + self.code")))
    dialog = (drive / 'ui/dialog.py').read_text(encoding='utf-8')
    first, last = dialog.index('        import pyqrcode\n'), dialog.index('        self.update(self.percent, self.line1, self.line2, self.line3)\n')
    if not 0 < last - first < 1500:
        raise ValueError("Google Drive's sign-in page changed: check it on a TV")
    dialog = (dialog[:first] + "        self.getControl(self._heading_control).setLabel(self.heading)\n        self.setProperty('KodiIOS.code', str(getattr(self, 'tv_code', '') or ''))\n"
              + re.sub('(?m)^    ', '', OUTSIDE % 'self.qr_code') + dialog[last:])
    (drive / 'ui/dialog.py').write_text(dialog, encoding='utf-8', newline='')
    # Every second the page gave its new time and also took the selection back to Cancel: the other two buttons could not be reached with a remote.
    change(drive / 'ui/dialog.py', ("        self.setFocus(self.getControl(self._cancel_btn_control))\n        \n" if "_cancel_btn_control))\n        \n" in dialog else "        self.setFocus(self.getControl(self._cancel_btn_control))\n",
                                    "        if not getattr(self, 'tv_ready', False):\n            self.tv_ready = True\n            self.setFocus(self.getControl(self._cancel_btn_control))\n"))
    change(drive / 'ui/signin.py', ("        self.pin_dialog.open_link = pin_info['url']\n", "        self.pin_dialog.tv_code = pin_info.get('user_code')\n"))
    for path in (lib / 'google_direct.py', drive / 'remote/google_direct.py'):
        path.write_text(path.read_text(encoding='utf-8').rstrip('\n') + '\n' + (ours / 'google_code.py').read_text(encoding='utf-8'), encoding='utf-8', newline='')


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
