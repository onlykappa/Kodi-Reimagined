"""Windows d-pad / keyboard completion for every Reimagined page (version 1.1, owner 2026-12-22: "d-pad support everywhere ... the keyboard can drive everything").

Most pages were drawn for touch: a Back arrow, buttons and rows with no explicit navigation, so the arrow keys did nothing or got stuck on Back. This runs last
(after every other page step) over each Reimagined window that the model says cannot be driven by arrows, and only adds what is missing. It never changes a
direction a page already sets, so approved navigation stays as it is:
  1. every focusable control that has no explicit up / down / left / right gets the nearest control in that direction (same visibility condition, so a hidden
     card is never a target); inside a grouplist the list itself still chains its rows;
  2. the Back arrow (9001) or the sheet's own Close / Cancel / Done is reachable: Up from the top row, Down / Right from Back returns to the content;
  3. the page opens on its first content control, not on the Back arrow, so Down / Enter work at once;
  4. a page or sheet with no Back or Close at all gets one (a top-left Back arrow on a page, a Close pill on a sheet), blue while focused.
The model of Kodi's navigation (graph / reach) is shared with scripts/test_pc_dpad_reach.py and scripts/audit_pc_dpad.py.
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(shared_files.LIB))
import reimagined_wordsui

FOCUSABLE = {'button', 'radiobutton', 'togglebutton', 'edit', 'slider', 'spincontrol', 'list', 'panel', 'fixedlist', 'wraplist'}
LISTS = {'list', 'panel', 'fixedlist', 'wraplist'}
DIRS = ('onup', 'ondown', 'onleft', 'onright')
SKIP = {'IOSWinConfirm.xml', 'IOSWinPick.xml', 'Home.xml', 'VideoOSD.xml', 'VideoFullScreen.xml', 'IOSWelcome.xml', 'IOSGettingReady.xml', 'IOSAllSet.xml', 'IOSOnboarding.xml', 'IOSSearching.xml', 'IOSInstallCard.xml',     # the install card has its own buttons and Back (2026-12-24: a stray Close was added at its top left)
        'DialogBusy.xml', 'DialogVolumeBar.xml', 'DialogSeekBar.xml', 'PlayerControls.xml', 'IOSTVBanner.xml', 'IOSTVCard.xml'}
BACK = '9001'
SCRIMS = {'9098', '9099',      # click-outside-closes layers, never a d-pad stop
          '9093', '9094'}      # the unseen first stop of a page's column (onepage): only the rows' own Up names it
X_BUTTON = '9900'              # the top-right X of the player's settings sheets: a hit area with no click action of its own
CLOSE_ID = '9097'
CLOSE_WORDS = ('back', 'close', 'done', 'cancel', 'stop', 'not now', 'later', 'no thanks', 'dismiss', 'got it')
MEDIA = 'special://skin/extras/portrait/'
ICONS = 'special://skin/extras/icons/'


def plain_label(node):
    """A control's words in lower case English without tags: a label from the word list ($ADDON) is read by its English, never by what is shown."""
    text = node.findtext('label') or ''
    if '$ADDON[' in text:
        text = reimagined_wordsui.english(text)
    return re.sub(r'\[/?[a-z]+\]', '', text.lower()).strip()


def num(node, tag, default=0):
    try:
        return float((node.findtext(tag) or '').strip() or default)
    except ValueError:
        return float(default)


def graph(window_xml, live=False):
    """Kodi's navigation as ids: (default control, focusable ids in order, {id: {direction: [ids]}}). A group id stands for its first focusable control.
    live: as Kodi really chains a grouplist: only its own children that have an id. A button inside a group without one is linked to nothing by the list
    (2026-12-24, the title page: Right from Play did nothing while this model said it moved)."""
    root = ET.fromstring(window_xml)
    default = (root.findtext('defaultcontrol') or '').strip()
    edges, ids, alias, unchained = {}, [], {}, []

    def walk(node, inherited, chain):
        for child in node.findall('control'):
            kind, ident = child.get('type'), child.get('id')
            own = {d: [t.text.strip() for t in child.findall(d) if (t.text or '').strip().isdigit()] for d in DIRS}
            if live:      # many pages move with SetFocus(id) instead of a bare id
                for d in DIRS:
                    own[d] += [m for t in child.findall(d) for m in re.findall(r'SetFocus\((\d+)', t.text or '')]
            merged = {d: own[d] or inherited.get(d, []) for d in DIRS}
            unlinked = live and node.get('type') == 'grouplist' and kind in ('group', 'grouplist') and not ident
            if kind in ('group', 'grouplist'):
                vertical = kind == 'grouplist' and (child.findtext('orientation') or 'vertical').strip() == 'vertical'
                walk_members = []
                passed = {d: v for d, v in merged.items() if not (kind == 'grouplist' and d in (('onup', 'ondown') if vertical else ('onleft', 'onright')))}      # live: a list's own up / down does not move its rows off the ends on the PC
                walk(child, passed, walk_members)
                if unlinked:
                    unchained.append(walk_members)
                if ident and ident.isdigit() and walk_members:
                    alias[ident] = walk_members[0]
                if kind == 'grouplist':
                    pair = ('ondown', 'onup') if vertical else ('onright', 'onleft')
                    for a, b in zip(walk_members, walk_members[1:]):
                        edges.setdefault(a, {}).setdefault(pair[0], []).append(b)
                        edges.setdefault(b, {}).setdefault(pair[1], []).append(a)
                if not unlinked:
                    chain.extend(walk_members)
                continue
            if kind in FOCUSABLE and ident and ident.isdigit():
                ids.append(ident)
                chain.append(ident)
                for d in DIRS:
                    edges.setdefault(ident, {}).setdefault(d, []).extend(merged[d])
    walk(root.find('controls'), {}, [])
    for sides in edges.values():
        for d, targets in sides.items():
            sides[d] = [alias.get(x, x) for x in targets]
    return alias.get(default, default), ids, edges


def unreachable(window_xml):
    """[ids] the arrows cannot get to from where the window starts, as Kodi chains its lists. [] when the pattern does not strand anything."""
    default, ids, edges = graph(window_xml, live=True)
    ids = [i for i in ids if i not in SCRIMS]
    if not ids:
        return []
    seen = reach(default if default in ids else ids[0], edges)
    wrong = graph(window_xml)
    expected = reach(default if default in ids else ids[0], wrong[2])
    return [i for i in ids if i in expected and i not in seen]


def reach(start, edges):
    seen, todo = {start}, [start]
    while todo:
        for targets in edges.get(todo.pop(), {}).values():
            for t in targets:
                if t not in seen:
                    seen.add(t)
                    todo.append(t)
    return seen


def closers(root, ids):
    """Focusable controls that leave the page: the Back arrow, or a button that closes it."""
    found = []
    for node in root.iter('control'):
        ident = node.get('id')
        if ident not in ids or node.get('type') not in ('button', 'radiobutton'):
            continue
        clicks = ' '.join((c.text or '').lower() for c in node.findall('onclick'))
        label = plain_label(node)
        if ident == BACK or re.search(r'(^|[ ;,(])(close|action\(back\)|action\(previousmenu\)|previousmenu)\b', clicks) or label in CLOSE_WORDS:
            found.append(ident)
    return found


WAY_OUT = CLOSE_WORDS + ('go back', 'keep it', '$info[window().property(sa.b1)]')      # the last: IOSAsk's own answer, whose words the caller gives


def drawn_closers(root, ids):
    """The page's own Close, Cancel or Done when the words (or the round cross) are drawn over an empty button and the press is handled by its script. Such a
    page has its way out already: it never gets a second one (Sir, 2026-12-23: "remove the top cancel button and then keep bottom ones")."""
    buttons, marks = [], []

    def walk(node, ox, oy):
        for child in node.findall('control'):
            left, top = ox + num(child, 'left'), oy + num(child, 'top')
            kind, ident = child.get('type'), child.get('id')
            if kind in ('group', 'grouplist'):
                walk(child, left, top)
            elif kind == 'button' and ident in ids:
                buttons.append((ident, left, top, num(child, 'width'), num(child, 'height')))
            else:
                words = plain_label(child)
                if words in WAY_OUT or (child.findtext('texture') or '').strip().endswith('close_cross.png'):
                    marks.append((left + num(child, 'width') / 2.0, top + num(child, 'height') / 2.0))
    walk(root.find('controls'), 0.0, 0.0)
    return [i for i, x, y, w, h in buttons if any(x <= mx <= x + w and y <= my <= y + h for mx, my in marks)]


def geometry(root):
    """Absolute rectangles (canvas units) and the visibility conditions in force, for every focusable control."""
    rects, visible = {}, {}

    def walk(node, ox, oy, cond, flow, gap):
        pos = [0.0, 0.0]
        for child in node.findall('control'):
            kind, ident = child.get('type'), child.get('id')
            w, h = num(child, 'width'), num(child, 'height')
            left = ox + num(child, 'left') + (pos[0] if flow == 'h' else 0)
            top = oy + num(child, 'top') + (pos[1] if flow == 'v' else 0)
            vis = [v.text.strip() for v in child.findall('visible') if (v.text or '').strip()]
            here = cond + tuple(vis)
            if kind == 'group':
                walk(child, left, top, here, None, 0)
            elif kind == 'grouplist':
                walk(child, left, top, here, 'v' if (child.findtext('orientation') or 'vertical').strip() == 'vertical' else 'h', num(child, 'itemgap'))
            elif kind in FOCUSABLE and ident and ident.isdigit():
                rects[ident] = (left, top, max(w, 1), max(h, 1))
                visible[ident] = here
            if flow and 'false' not in vis:
                pos[1 if flow == 'v' else 0] += (h if flow == 'v' else w) + gap
    walk(root.find('controls'), 0.0, 0.0, (), None, 0)
    return rects, visible


def centre(r):
    return r[0] + r[2] / 2.0, r[1] + r[3] / 2.0


def nearest(me, direction, rects, visible, pool):
    """The control in `direction` from `me` whose span overlaps it and that is closest; falls back to the best-aligned one."""
    mx, my = centre(rects[me])
    best, best_score = None, None
    for other in pool:
        if other == me or visible.get(other, ())[:1] != visible.get(me, ())[:1] and visible.get(other, ()) and visible.get(me, ()):      # same state of the page, or an always-shown control
            continue
        ox, oy = centre(rects[other])
        dx, dy = ox - mx, oy - my
        if direction == 'onup' and dy >= -4 or direction == 'ondown' and dy <= 4 or direction == 'onleft' and dx >= -4 or direction == 'onright' and dx <= 4:
            continue
        a, b = rects[me], rects[other]
        if direction in ('onup', 'ondown'):
            overlap = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
            along, across = abs(dy), abs(dx)
        else:
            overlap = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
            along, across = abs(dx), abs(dy)
        score = along + (0 if overlap > 0 else 2 * across + 400)
        if best_score is None or score < best_score:
            best, best_score = other, score
    return best


def add_edge(node_by_id, ident, direction, target):
    node = node_by_id[ident]
    if node.find(direction) is None:
        ET.SubElement(node, direction).text = target


def unseen_focus(root, node_by_id):
    """Focusable buttons that show nothing while focused: empty focus texture and no image anywhere that appears on Control.HasFocus(id)."""
    text = ET.tostring(root, encoding='unicode')
    blind = []
    for ident, node in node_by_id.items():
        if node.get('type') != 'button' or ident in SCRIMS:
            continue
        tex = node.find('texturefocus')
        if tex is not None and (tex.text or '').strip():
            continue
        if re.search(r'HasFocus\(%s\)' % ident, text):
            continue
        w, h = num(node, 'width'), num(node, 'height')
        if node.find('left') is None or w < 24 or h < 24 or w > 1700 or h > 400 or node.findtext('label'):
            continue
        blind.append(ident)
    return blind


def ring(root, node_by_id, blind):
    """The white ring drawn over a button that has no look of its own for focus (d-pad / keyboard: never an invisible focus)."""
    parents = {child: parent for parent in root.iter() for child in parent}
    for ident in blind:
        node = node_by_id[ident]
        parent = parents.get(node)
        if parent is None:
            continue
        x, y, w, h = (int(num(node, k)) for k in ('left', 'top', 'width', 'height'))
        if node.findtext('align') == 'right' and (node.findtext('label') or '').strip() and node.findtext('textoffsetx') in (None, '0'):
            offset = node.find('textoffsetx')      # words that end at the button's edge: the ring ran through them (page check, 2026-12-27)
            if offset is None:
                offset = ET.SubElement(node, 'textoffsetx')
            offset.text = '24'
        image = ET.Element('control', {'type': 'image'})
        image.extend(outline(x, y, w, h, ident, node))
        parent.insert(list(parent).index(node) + 1, image)


def same_look(node, normal, chosen):
    """True when the two pictures of a button, or the two layouts of a list, draw the same thing."""
    a, b = node.find(normal), node.find(chosen)
    if normal == 'itemlayout':
        bare = lambda n: re.sub(r'\s+', '', re.sub(r'^<\w+[^>]*>|</\w+>$', '', ET.tostring(n, encoding='unicode').strip()))
        return a is not None and b is not None and bare(a) == bare(b)
    wordless = not (node.findtext('label') or '').strip()      # with a word of its own, the word shows it (its colour changes)
    look = lambda n: ('', []) if n is None or not (n.text or '').strip() or wordless and unseen(n) else (n.text.strip(), sorted(n.attrib.items()))
    return look(a) == look(b)


def unseen(picture):
    """A picture drawn wholly see-through. The shared row (status_ui.tap) has one for its chosen state: on a phone nothing is chosen, here the row showed nothing at all."""
    return bool(re.fullmatch('00[0-9A-Fa-f]{6}', picture.get('colordiffuse') or ''))


BLUE = 'FF0A84FF'


def show_focus(root):
    """What is chosen with the arrow keys or a remote is always seen (Sir, 2026-12-27: "I want to ensure FULL d pad support this is critical for android tv and apple tv versions").
    Many buttons were drawn for touch, with one look for both states. They get the approved white ring; a button whose size the list decides turns blue itself. A layer as large as
    the page (a click beside a card closes it) has no look, and anything with its own look for focus keeps it. Returns the ids it changed."""
    text = ET.tostring(root, encoding='unicode')
    parents, done = {child: parent for parent in root.iter() for child in parent}, []
    for node in list(root.iter('control')):
        ident, kind = node.get('id') or '', node.get('type')
        if not ident.isdigit() or ident in SCRIMS:
            continue
        says = lambda words: len(re.findall(r'HasFocus\(%s\)' % ident, words))
        if says(text) > (says(ET.tostring(node, encoding='unicode')) if kind == 'button' and empty(node) else 0):
            continue
        w, h = num(node, 'width'), num(node, 'height')
        if kind in LISTS:
            chosen = node.find('focusedlayout')
            if num(node, 'left') < -100 or num(node, 'left') > 1920 or not same_look(node, 'itemlayout', 'focusedlayout'):      # off screen: a row kept warm, never chosen
                continue
            iw, ih = (int(float(chosen.get(k) or 0)) or int(size) for k, size in (('width', w), ('height', h)))
            if iw < 24 or ih < 24:
                continue
            ET.SubElement(chosen, 'control', {'type': 'image'}).extend(outline(0, 0, iw, ih, ident))
            done.append(ident)
            continue
        if kind != 'button' or not same_look(node, 'texturenofocus', 'texturefocus'):
            continue
        if w >= 1800 and h >= 500 or w >= 1000 and h >= 1000:      # a layer as large as the page, also in the phone's size (the number sheet's: a white line ran round the whole sheet)
            continue
        parent, sized = parents.get(node), w >= 24 and h >= 24
        clear = node.find('texturefocus') is not None and unseen(node.find('texturefocus'))      # filled with blue it would be a square over the arrow (Back of Library show)
        if parent is not None and sized and (parent.get('type') == 'group' or clear and parent.tag == 'controls'):
            image = ET.Element('control', {'type': 'image'})
            image.extend(drawn(parent, node, ident) if empty(node) else outline(int(num(node, 'left')), int(num(node, 'top')), int(w), int(h), ident, node))
            parent.insert(list(parent).index(node) + 1, image)
            done.append(ident)
        elif node.find('texturefocus') is not None and (node.findtext('texturefocus') or '').strip():
            node.find('texturefocus').set('colordiffuse', BLUE)
            for tag in ('focusedcolor',):
                colour = node.find(tag) if node.find(tag) is not None else ET.SubElement(node, tag)
                colour.text = 'FFFFFFFF'
            done.append(ident)
    return done


def empty(button):
    """A tap area over things drawn beside it: no picture and no word of its own, so its own fade fades nothing (the Live page's search icon, 2026-12-31)."""
    pictures = [n for n in map(button.find, ('texturefocus', 'texturenofocus')) if n is not None and (n.text or '').strip() and not unseen(n)]
    return not pictures and not (button.findtext('label') or '').strip()


def drawn(parent, button, ident):
    """The ring for a tap area: round the pill that is drawn under it, else round the area itself, and never through a word that ends at its edge."""
    import focusring
    x, y, w, h = (int(num(button, k)) for k in ('left', 'top', 'width', 'height'))
    chosen = button.find('texturefocus')
    for other in parent.findall('control'):
        if chosen is not None and unseen(chosen) and 'row_only' in (other.findtext('texture') or '') and other.find('visible') is None and [int(num(other, k)) for k in ('left', 'width')] == [x, w]:
            edge = int(other.find('texture').get('border', '26').split(',')[0])      # a source of a game: along the row that is drawn, not the area round it
            return list(ET.fromstring(focusring.image(x, num(other, 'top'), w, num(other, 'height'), edge, ident)))
        if other.get('type') == 'image' and 'pill_' in (other.findtext('texture') or '') and [int(num(other, k)) for k in ('left', 'top', 'width')] == [x, y, w]:
            h = min(h, int(num(other, 'height')))
            return list(ET.fromstring(focusring.image(x, y, w, h, h // 2, ident, True)))
        if other.get('type') == 'label' and other.findtext('align') == 'right' and int(num(other, 'left') + num(other, 'width')) == x + w:
            return outline(x, y, w + 24, h, ident, button)
    return outline(x, y, w, h, ident, button)


def outline(x, y, w, h, ident, button=None):
    """The approved white ring (focusring.py) for a button or a list's row: round for a round one, along a pill's ends, soft corners for a row. Outside a button that is white itself."""
    import focusring
    look = button.find('texturefocus') if button is not None else None
    name = (look.text or '') if look is not None else ''
    edge = int(look.get('border', '0').split(',')[0] or 0) if look is not None else 0
    pill = 'pill_' in name or 'glass_' in name
    white = pill and look.get('colordiffuse', 'FFFFFFFF').upper() == 'FFFFFFFF'
    round_one = button is not None and max(w, h) <= 200 and abs(w - h) < 8
    radius = min(w, h) // 2 if pill or round_one else min(edge or 26, min(w, h) // 2)
    return list(ET.fromstring(focusring.image(x, y, w, h, radius, ident, white)))


OPPOSITE = {'onup': 'ondown', 'ondown': 'onup', 'onleft': 'onright', 'onright': 'onleft'}


def handed(root, ids):
    """{id: ids} the page itself moves the choice to when that control is pressed or chosen."""
    ways = {}
    for node in root.iter('control'):
        if node.get('id') in ids:
            for act in node.findall('onclick') + node.findall('onfocus'):
                ways.setdefault(node.get('id'), []).extend(re.findall(r'SetFocus\((\d+)', act.text or ''))
    return ways


def ways_back(root):
    """A button that is there only in one state of its page (Try again after an error, Clear while editing) often pointed to the others while nothing pointed to it: the
    arrows never found it. What it points to gets the way back, for as long as the button is there. Returns [(from, direction, to)]."""
    parents, added = {child: parent for parent in root.iter() for child in parent}, []
    nodes = {}
    for node in root.iter('control'):
        if (node.get('id') or '').isdigit() and node.get('type') in FOCUSABLE:
            nodes.setdefault(node.get('id'), []).append(node)

    def shown(ident):
        """When it is on the page: the conditions of the control and of everything it stands in; of either one when it is drawn twice. '' for always."""
        either = []
        for node in nodes[ident]:
            out = []
            while node is not None:
                out += [v.text.strip() for v in node.findall('visible') if (v.text or '').strip()]
                node = parents.get(node)
            if 'false' in out:
                continue
            if not out:
                return ''
            either.append(' + '.join('[%s]' % w for w in dict.fromkeys(out)))
        return None if not either else either[0] if len(either) == 1 else ' | '.join('[%s]' % e for e in either)

    def leads(edges, seen, ident):
        return [(d, t) for d in ('onup', 'ondown', 'onleft', 'onright') for t in edges.get(ident, {}).get(d, ()) if t in seen and t != ident and t in nodes]
    bars = {n.get('id') for n in root.iter('control') if n.get('type') == 'scrollbar'}
    whole = [[m.get('id') for m in g.iter('control') if m.get('id') in nodes] for g in root.iter('control')          # Kodi finds the shown one itself in a group that is named by its id
             if g.get('type') == 'group' and (g.get('id') or '').isdigit() and len(g.findall("control[@type='grouplist']")) > 1]
    tried = set()
    while True:
        default, ids, edges = graph(ET.tostring(root, encoding='unicode'), live=True)
        ids = list(dict.fromkeys(i for i in ids if i not in SCRIMS))
        if not ids:
            return added
        for ident, more in handed(root, ids).items():
            edges.setdefault(ident, {}).setdefault('press', []).extend(more)
        seen = reach(default if default in ids else ids[0], edges)
        for members in whole:
            if any(m in seen for m in members):
                seen.update(members)
        lost = next((i for i in ids if i not in seen and i not in tried and i in nodes and leads(edges, seen, i)), None)
        if lost is None:
            return added
        own, out, when = edges.get(lost, {}), leads(edges, seen, lost), shown(lost)
        tried.add(lost)
        same = len({t for d in DIRS for t in own.get(d, ())}) == 1 and all(own.get(d) for d in DIRS)      # every arrow leads to one place: an unseen first stop, not a button
        if same or when is None:
            continue
        way, target = next(((d, t) for d, t in out if not edges.get(t, {}).get(OPPOSITE[d])), out[0])
        back = OPPOSITE[way]
        goes_on = [t for t in own.get(back, ()) if t not in bars]
        for there in nodes[target]:
            link = ET.Element(back)
            link.text = lost
            if when:
                link.set('condition', when)
            old = there.findall(back)
            there.insert(list(there).index(old[0]) if old else len(there), link)
            if not goes_on and there is nodes[target][0]:       # it stands between the two now: the arrow goes on to where it went before
                for node in nodes[lost]:
                    first = node.find(back)
                    at = len(node) if first is None else list(node).index(first)
                    node[at:at] = [ET.fromstring(ET.tostring(step, encoding='unicode')) for step in old if (step.text or '').strip() != lost]
        added.append((target, back, lost))


# The show and season page and the plain lists (MyVideoNav.xml): (from, direction, to), for as long as `to` is on the page. Up from a list reached Back, and Down did not come back.
LIST_PAGE = (('9001', 'ondown', '53'), ('9001', 'ondown', '51'), ('53', 'onup', '9010'), ('9001', 'onright', '9004'),
             ('52', 'onup', '9005'), ('9002', 'ondown', '9005'), ('9003', 'ondown', '9005'), ('9111', 'ondown', '9005'), ('9112', 'ondown', '9005'),
             ('9005', 'ondown', '52'), ('9005', 'onup', '9002'), ('9005', 'onleft', '9002'))


def link_list_page(root):
    """Adds LIST_PAGE. False when it is there already."""
    parents = {child: parent for parent in root.iter() for child in parent}
    nodes, added = {n.get('id'): n for n in root.iter('control') if n.get('type') in FOCUSABLE}, False
    for here, way, to in LIST_PAGE:
        if here not in nodes or to not in nodes or any((n.text or '').strip() == to for n in nodes[here].findall(way)):
            continue
        when, node = [], nodes[to]
        while node is not None:
            when += [v.text.strip() for v in node.findall('visible') if (v.text or '').strip()]
            node = parents.get(node)
        link, old = ET.Element(way), nodes[here].findall(way)
        link.text = to
        if when:
            link.set('condition', ' + '.join('[%s]' % w for w in dict.fromkeys(when)))
        nodes[here].insert(list(nodes[here]).index(old[0]) if old else len(nodes[here]), link)
        added = True
    return added


ONLY_FOCUS = re.compile(r'^Control\.HasFocus\((\d+)\)$')


def no_ring_alone(root):
    """A ring goes with its button. Kodi leaves the choice on a button that has just been hidden, and a ring drawn beside it stayed on the page by itself (the download card of an
    update, 2026-12-27). Returns how many rings now follow their button."""
    buttons, count = {}, 0
    for node in root.iter('control'):
        if node.get('type') == 'button' and node.get('id'):
            buttons.setdefault(node.get('id'), []).append(node)
    for node in root.iter('control'):
        if node.get('type') != 'image':
            continue
        says = [(v.text or '').strip() for v in node.findall('visible')]
        ident = next((m[1] for m in map(ONLY_FOCUS.match, says) if m), None)
        if ident is None or len(buttons.get(ident, ())) != 1:
            continue
        for when in buttons[ident][0].findall('visible'):
            text = (when.text or '').strip()
            if text and text not in says:
                ET.SubElement(node, 'visible').text = text
                count += 1
    return count


COMMAND = re.compile(r'^SetFocus\((\d+)\)$')


def scrolled(root):
    """[(bar, its list, {row: place})] for every list of rows that a bar beside it scrolls."""
    bars, rects = {n.get('id') for n in root.iter('control') if n.get('type') == 'scrollbar'}, geometry(root)[0]
    return [(g.findtext('pagecontrol').strip(), g, {n.get('id'): rects[n.get('id')] for n in g.iter('control') if n.get('type') in FOCUSABLE and n.get('id') in rects})
            for g in root.iter('control') if g.get('type') == 'grouplist' and (g.findtext('pagecontrol') or '').strip() in bars]


def under(ident, places):
    """The rows that begin below this one, the next first; in one line the one that stands nearest under it."""
    x, y, w, h = places[ident]
    middle = x + w / 2
    return sorted((o for o, r in places.items() if r[1] >= y + h - 4 and o not in SCRIMS), key=lambda o: (places[o][1], abs(places[o][0] + places[o][2] / 2 - middle)))


def rows_before_bars(root):
    """Down goes to the next row, and to the scroll bar only where no row is left (Live Now and Edit sports, 2026-12-31). wide.wheel_to_bar gives every row the bar as its last Down, for the
    wheel. Kodi runs every command of a direction first and then still goes to the first number that holds: a row that was named by a command (SetFocus) lost to the bar's number each time,
    and so did one that stood behind it. -> how many directions changed."""
    bars, parents, changed = {n.get('id') for n in root.iter('control') if n.get('type') == 'scrollbar'}, {c: p for p in root.iter() for c in p}, 0
    for node in root.iter('control'):
        if node.get('type') not in FOCUSABLE:
            continue
        for way in DIRS:
            steps = node.findall(way)
            was = [(s.get('condition'), s.text) for s in steps]
            if any((s.text or '').strip().isdigit() for s in steps):
                for step in steps:
                    named = COMMAND.match((step.text or '').strip())
                    if named and step.get('condition'):
                        step.text = named[1]
            last = [s for s in steps if (s.text or '').strip() in bars and not s.get('condition')]
            if last and steps[-1] is not last[0]:
                at = list(node).index(steps[-1])
                for step in last:
                    node.remove(step)
                node.insert(at - len(last) + 1, last[0])
            changed += was != [(s.get('condition'), s.text) for s in node.findall(way)]
    for bar, listed, places in scrolled(root):
        for node in listed.iter('control'):
            steps = node.findall('ondown')
            if node.get('id') not in places or not steps or any((s.text or '').strip() not in bars for s in steps):
                continue
            below = under(node.get('id'), places)
            for target in [o for o in below if places[o][1] == places[below[0]][1]]:      # every one of that line: the nearest may not be there (a game of two halves has no third quarter)
                when, up = [], next(n for n in listed.iter('control') if n.get('id') == target)
                while up is not None:
                    when += [v.text.strip() for v in up.findall('visible') if (v.text or '').strip()]
                    up = parents.get(up)
                link = ET.Element('ondown')
                link.text = target
                if when:
                    link.set('condition', ' + '.join('[%s]' % w for w in dict.fromkeys(when)))
                node.insert(list(node).index(steps[0]), link)
                changed += 1
    return changed + stop_at_the_last(root, bars)


DRAWN = ('label', 'textbox', 'fadelabel', 'image', 'progress')
FEW = 3      # so many texts below a row are named one by one; a page with more of them is a page to read and always keeps its bar


def text_below(listed, places):
    """[(place in the list, when it is shown)] of what is drawn in the list without a row of its own. The heading of the rows that follow it is none: it is there only with them."""
    kids, out = listed.findall('control'), []
    rows = [any(n.get('id') in places for n in kid.iter('control')) for kid in kids]
    for at, kid in enumerate(kids):
        pictures = [n for n in kid.iter('control') if n.get('type') in DRAWN and any((n.findtext(tag) or '').strip() for tag in ('label', 'texture', 'info'))]
        if rows[at] or not pictures:
            continue
        heading = all(n.get('type') == 'label' for n in pictures) and num(kid, 'height') <= 130 and any(rows[at + 1:])
        if not heading:
            out.append((at, ' + '.join('[%s]' % v.text.strip() for v in kid.findall('visible') if (v.text or '').strip())))
    return out


def stop_at_the_last(root, bars):
    """Down on the last row stays there when nothing is left to see below it, and so does Down from the top of an empty page (HOME PC, 2026-12-31: behind the last row the choice went to
    the scroll bar, and Kodi's bar keeps Up for itself until the page is back at its top). The bar stays the last Down only where text stands below the rows: the wheel, which is
    Up / Down, reaches it in no other way. -> how many directions changed."""
    changed = 0
    for bar, listed, places in scrolled(root):
        texts = text_below(listed, places)
        for at, kid in enumerate(listed.findall('control')):
            below = [when for place, when in texts if place > at]
            if len(below) > FEW or '' in below:
                continue
            for node in kid.iter('control'):
                for step in node.findall('ondown') if node.get('id') in places else ():
                    if (step.text or '').strip() != bar or step.get('condition'):
                        continue
                    if below:
                        step.set('condition', ' | '.join('[%s]' % when for when in below))
                    else:
                        node.remove(step)
                    changed += 1
    return changed


def rows_past(root):
    """[row] whose Down ends on the bar although a row stands below it."""
    bars, out = {n.get('id') for n in root.iter('control') if n.get('type') == 'scrollbar'}, []
    for bar, listed, places in scrolled(root):
        for node in listed.iter('control'):
            words = [(s.text or '').strip() for s in node.findall('ondown')]
            if node.get('id') not in places or not bars & set(words) or not under(node.get('id'), places):
                continue
            first = next(n for n, w in enumerate(words) if w in bars)
            if not any(w.isdigit() for w in words[:first]) or any(w.isdigit() and w not in bars for w in words[first:]) or any(COMMAND.match(w) for w in words):
                out.append(node.get('id'))
    return out


def bars_first(skin):
    """[(window, rows)] for every page where Down leaves out a row for the bar."""
    out = []
    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        try:
            root = ET.fromstring(path.read_bytes())
        except ET.ParseError:
            continue
        rows = rows_past(root) if root.tag == 'window' and root.find('controls') is not None else []
        if rows:
            out.append((path.name, ', '.join(rows[:4])))
    return out


ALSO_SEEN = ('Custom_1103_Hub.xml', 'Custom_1105_Search.xml', 'EventLog.xml', 'AddonBrowser.xml', 'Home.xml', 'MyVideoNav.xml', 'DialogVideoInfo.xml')


def install_focus(skin):
    """Last: every page of ours, also the ones the steps above leave alone."""
    folder, touched = Path(skin) / '1080i', []
    for path in sorted(folder.glob('IOS*.xml')) + [folder / name for name in ALSO_SEEN]:
        if not path.exists():
            continue
        try:
            root = ET.fromstring(path.read_text(encoding='utf-8').encode('utf-8'))
        except ET.ParseError:
            continue
        rows = rows_before_bars(root)
        linked = ways_back(root) if path.name.startswith('IOS') else link_list_page(root) if path.name == 'MyVideoNav.xml' else False
        import focusring
        arrows = focusring.back(root)
        seen = show_focus(root)
        if any((rows, seen, linked, arrows, no_ring_alone(root))):
            path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode'), encoding='utf-8')
            touched.append(path.name)
    return touched


def beside(row, members):
    """Left and Right between the buttons that stand next to each other in one row. Only where a direction is missing."""
    parents, places, added = {c: p for p in row.iter() for c in p}, [], False
    for node in members:
        if node is row or parents[node].get('type') == 'grouplist':          # a list links its own
            continue
        x, y, up = num(node, 'left'), num(node, 'top'), parents[node]
        while up is not row:
            if up.get('type') == 'grouplist':
                break
            x, y, up = x + num(up, 'left'), y + num(up, 'top'), parents[up]
        else:
            places.append((x, y, num(node, 'width'), num(node, 'height'), node))
    for x, y, w, h, node in places:
        for way, side in (('onright', [p for p in places if p[0] >= x + w / 2 and p[0] > x]), ('onleft', [p for p in places if p[0] + p[2] / 2 <= x and p[0] < x])):
            side = [p for p in side if p[1] < y + h and y < p[1] + p[3] and p[4].get('id') != node.get('id')]
            if side and node.find(way) is None:
                ET.SubElement(node, way).text = min(side, key=lambda p: abs(p[0] - x))[4].get('id')
                added = True
    return added


def chain(root):
    """Links the buttons of a grouplist's wrapped rows in the list's own direction. Kodi chains only a list's direct controls and groups that have an id, so a row
    wrapped in a plain group could not be left or reached (2026-12-24: Down never left the first notification). Only adds what is missing; a hidden target is passed
    over by Kodi, which then takes that target's own direction. True when something was added."""
    added = False
    for listed in root.iter('control'):
        if listed.get('type') != 'grouplist':
            continue
        across = (listed.findtext('orientation') or 'vertical').strip() == 'horizontal'
        back, forward = ('onleft', 'onright') if across else ('onup', 'ondown')
        rows = []
        for child in listed.findall('control'):
            members = [c for c in child.iter('control') if c.get('type') in ('button', 'radiobutton', 'togglebutton') and (c.get('id') or '').isdigit()
                       and c.get('id') not in SCRIMS]
            if members:
                rows.append((child, members))
                added = beside(child, members) or added
        for at, (row, members) in enumerate(rows):
            if row.get('id') or row.get('type') not in ('group', 'grouplist'):
                continue                                        # the list links this one itself
            own = {node.get('id') for node in members}
            for way, others in ((back, rows[:at][::-1]), (forward, rows[at + 1:])):
                # the next row with another id: one row can stand twice (its two looks, each with the same button)
                target = next((m[0].get('id') for _, m in others if m[0].get('id') not in own), None)
                for node in members:
                    if target and node.find(way) is None:
                        ET.SubElement(node, way).text = target
                        added = True
    return added


def fix(window_xml, name=''):
    """The window with its missing navigation filled in, or None when it needs nothing."""
    root = ET.fromstring(window_xml)
    before = ET.tostring(root, encoding='unicode')
    for node in root.iter('control'):
        if node.get('id') == X_BUTTON and node.get('type') == 'button' and node.find('onclick') is None:
            ET.SubElement(node, 'onclick').text = 'Close'
    default, ids, edges = graph(ET.tostring(root, encoding='unicode'))
    ids = [i for i in ids if i not in SCRIMS]
    if not ids:
        return None
    start = default if default in ids else ids[0]
    close = closers(root, ids)
    seen = reach(start, edges)
    stuck = [i for i in ids if close and not any(c in reach(i, edges) for c in close)]
    node_by_id = {n.get('id'): n for n in root.iter('control') if n.get('id') in ids}
    blind = unseen_focus(root, node_by_id)
    rects0, _ = geometry(root)
    above = [i for i in ids if i in rects0 and i not in close and i in seen]
    top = min(above, key=lambda i: (rects0[i][1], rects0[i][0])) if above else None
    no_way_up = bool(close and top and not edges.get(top, {}).get('onup'))      # live check 2026-12-22 (Simkl, signed in): Up from the first row did nothing though a conditional path to Back existed
    if set(ids) <= seen and close and not stuck and not blind and not no_way_up:
        after = ET.tostring(root, encoding='unicode')
        return after if after != before else None
    for ident, node in node_by_id.items():          # "stay put" (a control that points at itself) would trap the arrows: let the nearest control answer instead
        for d in DIRS:
            for edge in node.findall(d):
                if (edge.text or '').strip() == ident and edge.get('condition') is None:
                    node.remove(edge)
                    edges.get(ident, {}).get(d, []).clear()
    rects, visible = geometry(root)
    rects = {k: v for k, v in rects.items() if k in node_by_id}
    pool = [i for i in ids if i in rects]
    # 1. nearest neighbour wherever a direction is missing (lists keep their own movement inside; only their edges get a target)
    for ident in ids:
        if ident not in rects:
            continue
        have = edges.get(ident, {})
        for d in DIRS:
            if have.get(d):
                continue
            target = nearest(ident, d, rects, visible, pool)
            if target:
                add_edge(node_by_id, ident, d, target)
    # 2. Back and content find each other
    window_ctrl = root.find('controls')
    content = [i for i in pool if i not in close]
    if close and content:
        top_row = sorted(content, key=lambda i: (rects[i][1], rects[i][0]))
        first = top_row[0]
        for c in close:
            if c in node_by_id:
                add_edge(node_by_id, c, 'ondown', first)
                add_edge(node_by_id, c, 'onright', first)
        for i in content:
            if not edges.get(i, {}).get('onup') and node_by_id[i].find('onup') is None and rects[i][1] <= rects[first][1] + 40:
                add_edge(node_by_id, i, 'onup', close[0])
        if default in close or not default:
            dc = root.find('defaultcontrol')
            # Only to a control that is always there: the person page started on the hidden cross of its "Read more" card, and the arrows stood still.
            sure = next((i for i in top_row if not visible.get(i)), None)
            if dc is not None and (sure or not default):
                dc.text = sure or first
    # 3. no Back or Close at all: add one
    if not close and not drawn_closers(root, ids) and window_ctrl is not None and name not in ('IOSLive.xml', 'IOSSports.xml'):      # Live and Sports are tabs: no Back arrow (liveshell.py, sports.py)
        page_wide = rects and min(r[0] for r in rects.values()) < 600 and max(r[0] + r[2] for r in rects.values()) > 1300
        if page_wide:
            import portrait
            button = ET.fromstring(portrait.nav_button(int(BACK), 36, 22, 'chevron-left.png', 'Action(Back)'))
        else:
            x = int(min(r[0] for r in rects.values())) if rects else 700
            y = max(int(min(r[1] for r in rects.values())) - 100, 4) if rects else 100
            button = ET.fromstring(
                '<control type="button" id="%s"><left>%d</left><top>%d</top><width>200</width><height>72</height><label>Close</label>'
                '<font>p_btn</font><textcolor>FF4FA8FF</textcolor><focusedcolor>FF4FA8FF</focusedcolor><align>center</align><aligny>center</aligny>'
                '<texturenofocus border="36" colordiffuse="FF3A3A3C">%sglass_72.png</texturenofocus>'
                '<texturefocus border="36" colordiffuse="FF636366">%sglass_72.png</texturefocus><onclick>Close</onclick></control>' % (CLOSE_ID, x, y, MEDIA, MEDIA))
        new_id = BACK if page_wide else CLOSE_ID
        if rects:
            first = sorted(pool, key=lambda i: (rects[i][1], rects[i][0]))[0]
            ET.SubElement(button if button.get('id') else button.find('control'), 'ondown').text = first   # the arrow's own button sits inside its group
            for i in pool:
                if rects[i][1] <= rects[first][1] + 40 and node_by_id[i].find('onup') is None:
                    ET.SubElement(node_by_id[i], 'onup').text = new_id
        window_ctrl.append(button)
    ring(root, node_by_id, blind)
    return ET.tostring(root, encoding='unicode')


def install_once(skin):
    changed = []
    folder = Path(skin) / '1080i'
    for path in sorted(folder.glob('IOS*.xml')) + [folder / 'Custom_1105_Search.xml', folder / 'EventLog.xml', folder / 'AddonBrowser.xml']:
        if path.name in SKIP or not path.exists():
            continue
        text = path.read_text(encoding='utf-8')
        if '<include' in text:
            continue
        try:
            root = ET.fromstring(text.encode('utf-8'))
            linked = chain(root)
            source = ET.tostring(root, encoding='unicode') if linked else text
            out = fix(source, path.name) or (source if linked else None)
        except ET.ParseError:
            continue
        if out and out != ET.tostring(ET.fromstring(text.encode('utf-8')), encoding='unicode'):
            path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + out, encoding='utf-8')
            changed.append(path.name)
    return changed


def install(skin):
    """Runs until nothing more changes (a second pass links what the first pass made reachable); returns every window it touched."""
    touched = []
    for _ in range(4):
        step = install_once(skin)
        if not step:
            break
        touched.extend(n for n in step if n not in touched)
    return touched


NO_BACK_OK = {'IOSWinConfirm.xml', 'IOSWinPick.xml', 'Home.xml', 'IOSWelcome.xml', 'IOSGettingReady.xml', 'IOSAllSet.xml', 'IOSOnboarding.xml', 'IOSTVBanner.xml', 'IOSTVCard.xml', 'VideoOSD.xml', 'VideoFullScreen.xml', 'IOSInstallCard.xml',
              'IOSLive.xml', 'IOSSports.xml'}      # tabs, with no Back arrow drawn: Back, Esc and Backspace are their scripts' (liveshell.py, sports.py)
# first screens with no earlier page, a loader, read-only banners, the player itself (its own Back is on the overlay) and Home (the top level)


NOTHING_TO_SELECT = {'IOSRing.xml'}   # the plain loading circle: no button by design (Sir: "it just needs the basic loader"); Back is answered by its own code (loading.py)


def windows(skin):
    folder = Path(skin) / '1080i'
    names = sorted(p.name for p in folder.glob('IOS*.xml')) + [n for n in ('Custom_1105_Search.xml', 'EventLog.xml', 'AddonBrowser.xml') if (folder / n).exists()]
    return folder, names


def offscreen(skin):
    """[(window, what)] for every focus ring, in any window, that begins left of or above the screen and reaches onto it: it is drawn cut (Sir's photo of Back, 2026-12-27).
    Positions are those written in the window; a ring wholly outside is a parked control. A part placed by its `bottom` alone stands that far above the lower edge of what holds it
    (the bars of Library select were read as standing at the top, and stopped the build: 2026-12-31)."""
    out = []

    def number(node, tag):
        text = node.findtext(tag) or ''
        return int(text) if text.lstrip('-').isdigit() else 0

    def walk(name, node, x, y, high):
        for child in node:
            if child.tag == 'controls':
                walk(name, child, x, y, high)
            if child.tag != 'control':
                continue
            left, top, tall = x + number(child, 'left'), y + number(child, 'top'), number(child, 'height')
            if child.find('top') is None and child.find('bottom') is not None:
                top = y + high - number(child, 'bottom') - tall
            picture = (child.findtext('texture') or '').rsplit('/', 1)[-1]
            focused = any('HasFocus' in (v.text or '') for v in child.findall('visible'))
            if child.get('type') == 'image' and focused and ('focus' in picture or 'ring' in picture):
                if left < 0 < left + number(child, 'width') or top < 0 < top + number(child, 'height'):
                    out.append((name, 'ring %s at %d,%d is cut by the screen edge' % (picture, left, top)))
            walk(name, child, left, top, tall or high)

    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        try:root = ET.fromstring(path.read_bytes())
        except ET.ParseError:continue
        if root.tag == 'window':
            walk(path.name, root, 0, 0, 1080)
    return out


def problems(skin):
    """[(window, what)] for every Reimagined window that cannot be driven by the keyboard: nothing focusable, or no Back / Close button the arrows can reach."""
    folder, names = windows(skin)
    out = []
    for name in names:
        text = (folder / name).read_text(encoding='utf-8')
        if '<include' in text or '<window' not in text[:4000]:
            continue
        default, ids, edges = graph(text)
        ids = [i for i in ids if i not in SCRIMS]
        if not ids:
            if name not in NOTHING_TO_SELECT:
                out.append((name, 'nothing focusable'))
            continue
        if name in NO_BACK_OK:
            continue
        root = ET.fromstring(text)
        close = closers(root, ids) or drawn_closers(root, ids)
        if not close:
            out.append((name, 'no Back or Close button'))
            continue
        _, visible = geometry(root)
        # A control shown only in one state of the page (a question, an error card) has the card's own choices next to it: it must reach another control of
        # its state or a closer. Controls always shown must reach Back or Close.
        for i in ids:
            reached = reach(i, edges)
            if any(c in reached for c in close):
                continue
            if visible.get(i) and any(o != i and visible.get(o, ('',))[:1] == visible[i][:1] for o in reached):      # same state of the page
                continue
            if visible.get(i) and sum(1 for o in ids if visible.get(o, ('',))[:1] == visible[i][:1]) == 1:
                continue            # the only control of its state: a one-choice card (Esc also closes it); listed in the 1.1 report
            out.append((name, 'control %s cannot get to Back or Close by arrow keys' % i))
            break
    return out
