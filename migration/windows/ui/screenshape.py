"""Windows: the skin declares canvases for 16:10 and 3:2 screens so Kodi stops stretching a 16:9 skin to fit them (owner 2026-12-19: a 2880x1920 laptop stretched everything
about 18.5 % taller, so rings warped and cards lost their shape). The same 1080i folder serves every shape; things placed from the top stay where they are and the extra
height is empty at the bottom. 16:9 is untouched. Ultrawide and other shapes are not declared here."""
import re
from pathlib import Path

NEW = (('16:10', 1920, 1200), ('3:2', 1920, 1280))
TABLET = NEW + (('4:3', 1920, 1440),)      # the phones' packages, for a tablet held sideways: an iPad is 4:3 (Windows keeps its two, windows_payload.TALLER)
ANCHOR = '<res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" />'


def install(skin, shapes=NEW):
    path = Path(skin) / 'addon.xml'
    with open(path, encoding='utf-8', newline='') as handle:
        text = handle.read()
    # Build #197 shipped 16:9 only: the skin's own list already had a 3:2 line (a 1620-wide layout the package removes), so a check for any "3:2" skipped ours.
    # Only our exact 1920-wide lines count as placed.
    line = '<res aspect="%s" default="false" folder="1080i" width="%d" height="%d" />'
    missing = [(a, w, h) for a, w, h in shapes if line % (a, w, h) not in text]
    if not missing:
        return []
    if text.count(ANCHOR) != 1:
        raise ValueError('The skin addon.xml has no single 16:9 canvas to extend')
    nl = '\r\n' if '\r\n' in text else '\n'
    extra = ''.join(nl + '        ' + line % shape for shape in missing)
    with open(path, 'w', encoding='utf-8', newline='') as handle:
        handle.write(text.replace(ANCHOR, ANCHOR + extra))
    return ['addon.xml']


# Slice 1 of "fill the extra height" (owner 2026-12-19): a full-canvas picture (a page background, a dim) is drawn 1080 tall, so on a taller canvas a black band is left at the bottom.
# Pinning its bottom edge to the canvas instead of giving it a height makes it cover whatever height Kodi gives the window; on 16:9 that is 1080, so nothing changes there.
FULL_IMAGE = re.compile(r'(<control type="image"[^>]*>\s*)<left>0</left>(\s*)<top>0</top>(\s*)<width>1920</width>\s*<height>1080</height>')


def fill_height(skin):
    """Pin every full-canvas image's bottom to the canvas. Returns the changed file names; a second run changes nothing."""
    changed = []
    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        with open(path, encoding='utf-8', newline='') as handle:
            text = handle.read()
        new = FULL_IMAGE.sub(r'\1<left>0</left>\2<top>0</top>\3<width>1920</width><bottom>0</bottom>', text)
        if new != text:
            with open(path, 'w', encoding='utf-8', newline='') as handle:
                handle.write(new)
            changed.append(path.name)
    return changed


# Slice 3: our own pages are one group 1080 tall holding lists, grids and scroll bars that end at the canvas bottom. Each of those is pinned to the canvas bottom the same way, so a taller
# canvas shows more items. A control is changed only while every group above it is itself pinned to the bottom, so sheets, cards and anything placed from the middle are not touched.
PAGES = ('IOS*.xml', 'Custom_11*.xml', 'Settings.xml', 'DialogVideoInfo.xml',
         'AddonBrowser.xml', 'DialogAddonInfo.xml', 'DialogAddonSettings.xml')   # the 1.2 add-on pages keep Kodi's names (beta 1: the store list stopped two-thirds down on 3:2)
PIN = ('group', 'grouplist', 'list', 'panel', 'fixedlist', 'wraplist', 'button', 'image', 'scrollbar')
NEAR = ('scrollbar', 'list', 'panel', 'fixedlist', 'wraplist', 'grouplist')   # these may stop a few px above the bottom (a margin); the margin is kept
MARGIN = 60
CARD_MAX = 1000     # a group shorter than this that is centred on the 1080 canvas is a card or sheet: it stays centred on a taller one
TAG = re.compile(r'<control\b[^>]*?(/?)>|</control>|<(top|height|bottom|centertop|width|left)>([^<]*)</\2>')


def _int(text):
    try:
        return int(text.strip())
    except (AttributeError, ValueError):
        return None


def pin_page(text):
    """The page text with its bottom-anchored controls pinned. Controls are read with a small scanner (not a parser) so comments, markers and line endings stay as written."""
    nodes, stack = [], []
    for match in TAG.finditer(text):
        token = match.group(0)
        if token.startswith('<control'):
            kind = re.search(r'type="([^"]*)"', token)
            node = {'type': kind.group(1) if kind else '', 'kids': [], 'props': {}, 'parent': stack[-1] if stack else None}
            if node['parent'] is not None:
                node['parent']['kids'].append(node)
            else:
                nodes.append(node)
            if not match.group(1):
                stack.append(node)
        elif token == '</control>':
            if stack:
                stack.pop()
        elif stack:
            stack[-1]['props'].setdefault(match.group(2), (match.group(3), match.start(), match.end()))
    edits = []

    def visit(node, oy, pinned):
        props = node['props']
        top, height, bottom = _int(props.get('top', ('0',))[0]), props.get('height'), props.get('bottom')
        ok = pinned and top is not None and 'centertop' not in props
        mine = False
        if ok and bottom is not None and height is None:
            mine = _int(bottom[0]) == 0
        elif ok and bottom is None and height is None and node['type'] == 'group' and top == 0 and 'left' not in props:
            mine = True                                # a group with no size of its own spans its parent, so what is inside keeps the parent's bottom
        elif ok and height is not None and bottom is None and node['type'] in PIN:
            h = _int(height[0])
            margin = None if h is None else 1080 - (oy + top + h)
            if margin == 0 or (margin is not None and 0 < margin <= MARGIN and node['type'] in NEAR):
                edits.append((height[1], height[2], '<bottom>%d</bottom>' % margin))
                mine = True
        centred = False
        if ok and not mine and bottom is None and height is not None and node['type'] == 'group' and 'top' in props and 'width' in props:
            h, w = _int(height[0]), _int(props['width'][0])
            if h is not None and w is not None and h < CARD_MAX and w < 1900 and abs(oy + top + h / 2.0 - 540) <= 2:
                top_tag = props['top']
                edits.append((top_tag[1], top_tag[2], '<centertop>50%</centertop>'))
                centred = True
        for kid in node['kids']:
            visit(kid, (oy + (top or 0)) if not centred else 540 - (_int(height[0]) // 2), mine)
    for node in nodes:
        visit(node, 0, True)
    for start, end, new in sorted(edits, reverse=True):
        text = text[:start] + new + text[end:]
    return text, len(edits)


def centre_dialog(text):
    """A flat dialog (a backdrop, then loose controls at fixed tops that make one centred card) gets its card controls wrapped in a group centred on the canvas, so the card
    stays in the middle of a taller screen. Bottom sheets, full-height pages and anything already centred are left alone. Returns (text, 1 or 0)."""
    if '<window type="dialog"' not in text[:300]:
        return text, 0
    nodes, stack = [], []
    for match in TAG.finditer(text):
        token = match.group(0)
        if token.startswith('<control'):
            kind = re.search(r'type="([^"]*)"', token)
            node = {'type': kind.group(1) if kind else '', 'kids': [], 'props': {}, 'start': match.start(), 'end': match.end()}
            if stack:
                stack[-1]['kids'].append(node)
            else:
                nodes.append(node)
            if not match.group(1):
                stack.append(node)
        elif token == '</control>':
            if stack:
                stack.pop()['end'] = match.end()
        elif stack:
            stack[-1]['props'].setdefault(match.group(2), (match.group(3), match.start(), match.end()))
    if len(nodes) != 1 or nodes[0]['type'] != 'group':
        return text, 0
    cluster, backdrop = [], []
    for kid in nodes[0]['kids']:
        props = kid['props']
        top, height, width = (_int(props[k][0]) if k in props else None for k in ('top', 'height', 'width'))
        if 'centertop' in props:
            return text, 0
        if 'bottom' in props or (height is not None and height >= 1080):
            if cluster:
                return text, 0                      # a full-height control after the card: not a flat card
            backdrop.append(kid)
        elif top is None or height is None:
            return text, 0
        else:
            cluster.append((kid, top, top + height))
    if not cluster or not backdrop:
        return text, 0
    low, high = min(c[1] for c in cluster), max(c[2] for c in cluster)
    if high - low >= CARD_MAX or abs((low + high) / 2.0 - 540) > 4:
        return text, 0
    start, end = cluster[0][0]['start'], cluster[-1][0]['end']
    wrapper = '<control type="group"><left>0</left><centertop>50%</centertop><width>1920</width><height>1080</height>'
    return text[:start] + wrapper + text[start:end] + '</control>' + text[end:], 1


def fill_pages(skin):
    """Pin the pages' bottom-anchored groups, lists and scroll bars to the canvas bottom. Returns the changed file names; a second run changes nothing."""
    changed = []
    for pattern in PAGES:
        for path in sorted((Path(skin) / '1080i').glob(pattern)):
            with open(path, encoding='utf-8', newline='') as handle:
                text = handle.read()
            new, count = pin_page(text)
            new, more = centre_dialog(new)
            count += more
            if count:
                with open(path, 'w', encoding='utf-8', newline='') as handle:
                    handle.write(new)
                changed.append(path.name)
    return changed
