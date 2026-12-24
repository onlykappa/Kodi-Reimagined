"""Kodi for Windows: a slim scroll bar on every list that can be longer than its place (Sir, 2026-12-23: "some settings seem to not have a scroll bar indicating to go down
more, we need scroll bars where applicable"). One step over the finished pages, so no page has to remember it.

The bar is Home's (home.scrollbar): 10 px, faint, brighter under the pointer, can be dragged, and Kodi hides it by itself when everything fits (showonepage false). A wide list has
it at the right edge of the screen, as Home and the other wide pages do; a narrower one has it right beside the list. A list that already names a bar keeps its own.
"""
from pathlib import Path
import re

PAGES = re.compile(r'^(IOS\w+|Settings\w*|SkinSettings|AddonBrowser|EventLog|FileManager|FileBrowser|DialogAddonSettings)\.xml$')
# Phone sheets and cards whose lists are cut to the number of rows they hold, and Live, where the whole page scrolls and has its bar.
NOT = re.compile(r'^(IOSBell\w*|IOSChoiceSheet|IOSNoticeDetail|IOSSeason\w+|IOSLive|IOSPlayOnTV|IOSWinPlayOnTV\w*|SettingsProfile)\.xml$')
KINDS = ('list', 'panel', 'fixedlist', 'grouplist')
TOKEN = re.compile(r'<control\b[^>]*?(/?)>|</control>')
EDGE, WIDTH, GAP, FOOT = 1902, 10, 8, 10          # the screen's right edge bar as on Home; beside a narrower list; the least room under it
WIDE = 1700                                       # a list that ends this far right has its bar at the screen's edge
LOW, HIGH = 250, 1000                             # shorter: a card cut to its rows; taller: it runs on inside a page that scrolls as a whole
FIRST = 7901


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


def install(skin):
    """Returns the changed pages; a second run changes nothing (their lists name a bar by then)."""
    done = []
    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        if not PAGES.match(path.name) or NOT.match(path.name):
            continue
        text = path.read_bytes().decode('utf-8')
        new, count = add(text)
        if count:
            path.write_bytes(new.encode('utf-8'))
            done.append(path.name)
    return done
