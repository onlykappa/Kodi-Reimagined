"""Kodi for Windows: a slim scroll bar on every list that can be longer than its place (Sir, 2026-12-23: "some settings seem to not have a scroll bar indicating to go down
more, we need scroll bars where applicable"). One step over the finished pages, so no page has to remember it.

Kodi hides a bar by itself when everything fits (showonepage false). A wide list has it at the right edge of the screen, as Home and the other wide pages do; a narrower one has it
right beside the list. A list that already names a bar keeps its own. The main Settings page has none (the owner, 2026-12-26).

The look (board settings-21, approved by the owner 2026-12-26) is put on in one step over the finished pages (widen), whoever wrote the bar: 18 wide with round ends, a faint track,
a thumb never shorter than 120, brighter under the pointer or with the keys on it (Kodi cannot tell held from focused, so held is the same bright white). Bars inside pop-up cards and
sideways sliders stay as they were.
"""
from pathlib import Path
import re
import struct
import zlib

PAGES = re.compile(r'^(IOS\w+|Settings\w*|SkinSettings|AddonBrowser|EventLog|FileManager|FileBrowser|DialogAddonSettings)\.xml$')
# Phone sheets and cards whose lists are cut to the number of rows they hold, and Live, where the whole page scrolls and has its bar.
NOT = re.compile(r'^(IOSBell\w*|IOSChoiceSheet|IOSNoticeDetail|IOSSeason\w+|IOSLive|IOSPlayOnTV|IOSWinPlayOnTV\w*|SettingsProfile)\.xml$')
KINDS = ('list', 'panel', 'fixedlist', 'grouplist')
TOKEN = re.compile(r'<control\b[^>]*?(/?)>|</control>')
EDGE, WIDTH, GAP, FOOT = 1902, 10, 8, 10          # the screen's right edge bar as on Home; beside a narrower list; the least room under it
WIDE = 1700                                       # a list that ends this far right has its bar at the screen's edge
LOW, HIGH = 250, 1000                             # shorter: a card cut to its rows; taller: it runs on inside a page that scrolls as a whole
FIRST = 7901
NONE_ON = ('Settings.xml',)                       # the main Settings page: no bar
# Pages whose bars are inside a pop-up card: they keep the slim look.
CARDS = re.compile(r'^(DialogAddonInfo|IOSPictureMenu|IOSTrackMenu|IOSWinPick)\.xml$')
CARD_BARS = {('IOSSportsGame.xml', '9411'), ('IOSWinPlayOnTVNow.xml', '9833')}        # the all sources card laid over the game page, the subtitle list over Playing on TV
# A bar whose 18 would cover something next to it, moved over: the add-on settings' rows begin at 535, so it sits between them and the sections (which end at 516).
PLACE = {('DialogAddonSettings.xml', '7901'): 517}
BAR_WIDTH, SHORTEST = 18, 120                     # the board's bar and smallest thumb
MIN_NIB_SIZE = 4                                  # Kodi 21.3 GUIScrollBarControl: smallest thumb = the nib picture's height + 2 * this
BAR_PNG, NIB_PNG = 'extras/portrait/bar_18.png', 'extras/portrait/bar_nib.png'
COLOURS = (('texturesliderbackground', '1AFFFFFF'), ('texturesliderbar', '73FFFFFF'), ('texturesliderbarfocus', 'E0FFFFFF'))   # white 10, 45 and 88 %


class Node:
    def __init__(self, tag, start, inside, parent):
        self.start, self.inside, self.parent, self.end, self.children = start, inside, parent, inside, []
        self.kind = (re.search(r'type="(\w+)"', tag) or [None, ''])[1]
        self.ident = (re.search(r'\bid="(\d+)"', tag) or [None, ''])[1]
        self.values = {}


def tree(text):
    """Every control of the page with its own values (never a nested control's, and not what is drawn in a row)."""
    nodes, stack = [], []
    for token in TOKEN.finditer(text):
        if token.group(0) == '</control>':
            node = stack.pop()
            node.end = token.end()
            own, at = '', node.inside
            for child in node.children:
                own, at = own + text[at:child.start], child.end
            own = re.sub(r'<(itemlayout|focusedlayout|content|animation)\b.*?</\1>', '', own + text[at:token.start()], flags=re.S)
            for name in ('left', 'top', 'width', 'height', 'bottom', 'right', 'orientation', 'pagecontrol', 'centertop', 'centerleft'):
                found = re.search(r'<%s\b[^>]*>([^<]*)</%s>' % (name, name), own)
                if found:
                    node.values[name] = found.group(1).strip()
            node.seen = re.findall(r'<visible\b[^>]*>.*?</visible>', own, flags=re.S)
            continue
        node = Node(token.group(0), token.start(), token.end(), stack[-1] if stack else None)
        if stack:
            stack[-1].children.append(node)
        nodes.append(node)
        if not token.group(1):
            stack.append(node)
        else:
            node.end, node.seen = token.end(), []
    return nodes


def number(node, name, default=0):
    value = node.values.get(name, '')
    return int(value) if re.match(r'^-?\d+$', value) else default


def ancestors(node):
    while node.parent:
        node = node.parent
        yield node


def wanted(node):
    v = node.values
    if node.kind not in KINDS or not node.ident or v.get('orientation', 'vertical') == 'horizontal' or v.get('pagecontrol', '0') not in ('', '0', '-'):
        return False
    if v.get('height') == 'auto':
        return node.ident == '5'                 # an add-on's settings: Kodi's own list, as high as the place it is in
    if any(a.kind in KINDS for a in ancestors(node)):
        return False                             # part of a page that scrolls as a whole
    return 'bottom' in v if 'height' not in v else LOW <= number(node, 'height') <= HIGH


def bar(ident, x, top, size, seen, back):
    tex = lambda tag, colour: '<%s colordiffuse="%s">special://skin/extras/portrait/white.png</%s>' % (tag, colour, tag)
    return ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>%d</width>%s%s%s%s<textureslidernib /><textureslidernibfocus />'
            '<onleft>%s</onleft><orientation>vertical</orientation><showonepage>false</showonepage>%s</control>'
            % (ident, x, top, WIDTH, size, tex('texturesliderbackground', '12FFFFFF'), tex('texturesliderbar', '55FFFFFF'), tex('texturesliderbarfocus', 'CCFFFFFF'),
               back, ''.join(seen)))


def paged(node):
    """A list that fits one page has no bar (Kodi drew one for a single row, seen 2026-12-24). Only lists answer NumPages; a grouplist keeps Kodi's own rule."""
    if node.kind not in ('list', 'panel', 'fixedlist', 'wraplist'):
        return []
    return ['<visible>Integer.IsGreater(Container(%s).NumPages,1)</visible>' % node.ident]


def add(text):
    """The page with its bars; (text, number added)."""
    puts, used = [], set(int(n) for n in re.findall(r'\bid="(\d+)"', text))
    for node in tree(text):
        if not wanted(node):
            continue
        place = node                             # the bar stands beside the list; beside the column it is in when that is a column (an add-on's settings)
        while place.parent and place.parent.kind == 'grouplist':
            place = place.parent
        offset = sum(number(a, 'left') for a in ancestors(place))
        right = number(place, 'left') + number(node, 'width')
        x = EDGE - offset if offset + right >= WIDE else right + GAP
        v = place.values
        size = '<height>%d</height>' % number(node, 'height') if number(node, 'height') else '<bottom>%d</bottom>' % max(number(place, 'bottom'), FOOT)
        ident = next(n for n in range(FIRST, FIRST + 500) if n not in used)
        used.add(ident)
        puts.append((place.end, bar(ident, x, number(place, 'top'), size, (node.seen if place is node else place.seen) + paged(node), node.ident)))
        own = re.compile(r'<pagecontrol>[^<]*</pagecontrol>').search(text, node.inside, node.end) if 'pagecontrol' in node.values else None
        puts.append((own.start(), own.end(), '<pagecontrol>%d</pagecontrol>' % ident) if own else (node.inside, '<pagecontrol>%d</pagecontrol>' % ident))
    for put in sorted(puts, key=lambda p: p[0], reverse=True):
        start, end, new = put if len(put) == 3 else (put[0], put[0], put[1])
        text = text[:start] + new + text[end:]
    return text, len(puts) // 2


GRAB = 8                                          # the unseen part of a bar on each side that the mouse also takes
GRAB_PNG = 'extras/portrait/bar_grab.png'
BLOCK = re.compile(r'<control\b[^>]*\btype="scrollbar"[^>]*>.*?</control>', re.S)
SKINNED = re.compile(r'<(texturesliderbackground|texturesliderbar|texturesliderbarfocus)\b([^>/]*)>[^<]*white\.png</\1>')


def picture():
    """A 26 x 4 picture: the 10 in the middle white, GRAB clear on each side. Its border keeps the clear part unstretched."""
    row = b'\0' + b'\xff\xff\xff\0' * GRAB + b'\xff\xff\xff\xff' * WIDTH + b'\xff\xff\xff\0' * GRAB
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    head = struct.pack('>IIBBBBB', WIDTH + 2 * GRAB, 4, 8, 6, 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', head) + chunk(b'IDAT', zlib.compress(row * 4)) + chunk(b'IEND', b'')


def widen_one(block):
    """A pop-up card's bar, easier to take hold of: the same 10 (or 12) drawn, GRAB more on each side that answers the mouse."""
    width = re.search(r'<width>(1[02])</width>', block)
    left = re.search(r'<left>(-?\d+)</left>', block)
    if not width or not left or '<orientation>vertical</orientation>' not in block or not SKINNED.search(block):
        return block
    block = block.replace(left.group(0), '<left>%d</left>' % (int(left.group(1)) - GRAB), 1)
    block = block.replace(width.group(0), '<width>%d</width>' % (int(width.group(1)) + 2 * GRAB), 1)
    return SKINNED.sub(lambda m: '<%s%s border="%d,0,%d,0">special://skin/%s</%s>' % (m.group(1), m.group(2), GRAB, GRAB, GRAB_PNG, m.group(1)), block)


def _png(width, height, pixels):
    """A white picture; `pixels(x, y)` is the alpha 0-255."""
    data = b''.join(b'\0' + b''.join(b'\xff\xff\xff' + bytes((pixels(x, y),)) for x in range(width)) for y in range(height))
    chunk = lambda kind, body: struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xffffffff)
    head = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', head) + chunk(b'IDAT', zlib.compress(data)) + chunk(b'IEND', b'')


def bar_picture():
    """34 x 20: GRAB clear on each side of an 18 wide shape with round ends (radius 9). The border (8,9,8,9) keeps the clear parts and the ends unstretched."""
    radius, height = BAR_WIDTH // 2, BAR_WIDTH + 2

    def alpha(x, y):
        inside = 0
        for i in range(4):
            for j in range(4):
                px, py = x + (i + .5) / 4 - GRAB - radius, y + (j + .5) / 4
                dy = radius - py if py < radius else py - (height - radius) if py > height - radius else 0
                inside += px * px + dy * dy <= radius * radius
        return inside * 255 // 16
    return _png(BAR_WIDTH + 2 * GRAB, height, alpha)


def nib_picture():
    """Clear, and only there for its height: Kodi's smallest thumb is this height plus 8."""
    return _png(1, SHORTEST - 2 * MIN_NIB_SIZE, lambda x, y: 0)


def restyle_one(block, offset=0, place=None):
    """A slim vertical bar of ours in the board's look. `offset`: the left of the groups round it. A bar at the screen's edge ends 8 from it (and takes the mouse up to it);
    one beside a narrower list keeps its left side. 8 more on each side answers the mouse. Anything else is returned as it is."""
    width = re.search(r'<width>(1[02])</width>', block)
    left = re.search(r'<left>(-?\d+)</left>', block)
    if not width or not left or '<orientation>vertical</orientation>' not in block or not SKINNED.search(block):
        return block
    x = int(left.group(1))
    if place is not None:
        x = place - offset
    elif offset + x + int(width.group(1)) >= EDGE:
        x = EDGE + WIDTH - BAR_WIDTH - offset
    block = block.replace(left.group(0), '<left>%d</left>' % (x - GRAB), 1)
    block = block.replace(width.group(0), '<width>%d</width>' % (BAR_WIDTH + 2 * GRAB), 1)
    block = re.sub(r'<(textureslider\w+)\b[^>]*?(/>|>[^<]*</\1>)', '', block)
    look = ''.join('<%s colordiffuse="%s" border="%d,%d,%d,%d">special://skin/%s</%s>' % (tag, colour, GRAB, BAR_WIDTH // 2, GRAB, BAR_WIDTH // 2, BAR_PNG, tag)
                   for tag, colour in COLOURS)
    look += ''.join('<%s>special://skin/%s</%s>' % (tag, NIB_PNG, tag) for tag in ('textureslidernib', 'textureslidernibfocus'))
    return block[:-len('</control>')] + look + '</control>'


def missing_pictures(skin):
    """Pictures of the skin that a page names by a fixed path and that are not there: Kodi draws nothing for them and says the control is visible."""
    skin = Path(skin)
    named = set()
    for path in (skin / '1080i').glob('*.xml'):
        named.update(re.findall(r'>special://skin/([^<>$]+?\.(?:png|jpg))<', path.read_bytes().decode('utf-8', 'replace')))
    return sorted(name for name in named if not (skin / name).is_file())


def widen(skin):
    """Every page's bars (Sir, 2026-12-24: "drag bars are still meh"; board settings-21). Returns the changed pages; a second run changes nothing."""
    done, used = [], set()
    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        text = path.read_bytes().decode('utf-8')
        if CARDS.match(path.name):
            new = BLOCK.sub(lambda m: widen_one(m.group(0)), text)
        else:
            new = text
            bars = [n for n in tree(text) if n.kind == 'scrollbar'] if 'scrollbar' in text else []
            for node in sorted(bars, key=lambda n: n.start, reverse=True):
                offset = sum(number(a, 'left') for a in ancestors(node))
                key = (path.name, node.ident)
                if key not in CARD_BARS:
                    new = new[:node.start] + restyle_one(new[node.start:node.end], offset, PLACE.get(key)) + new[node.end:]
                else:
                    new = new[:node.start] + widen_one(new[node.start:node.end]) + new[node.end:]
        if new != text:
            path.write_bytes(new.encode('utf-8'))
            done.append(path.name)
        # Every page that names one of our pictures, changed here or not: the show page's bar (ui/show.py) names bar_18.png in a plain image (missing in Kodi 2026-12-26).
        used.update(name for name in (GRAB_PNG, BAR_PNG, NIB_PNG) if name in new)
    pictures = {GRAB_PNG: picture, BAR_PNG: bar_picture, NIB_PNG: nib_picture}
    for name in used:
        target = Path(skin) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(pictures[name]())
    return done


def install(skin):
    """Returns the changed pages; a second run changes nothing (their lists name a bar by then)."""
    done = []
    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        if not PAGES.match(path.name) or NOT.match(path.name) or path.name in NONE_ON:
            continue
        text = path.read_bytes().decode('utf-8')
        new, count = add(text)
        if count:
            path.write_bytes(new.encode('utf-8'))
            done.append(path.name)
    widen(skin)
    return done
