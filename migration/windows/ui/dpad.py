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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / 'bundled-bootstrap/resources/lib'))
import reimagined_wordsui

FOCUSABLE = {'button', 'radiobutton', 'togglebutton', 'edit', 'slider', 'spincontrol', 'list', 'panel', 'fixedlist', 'wraplist'}
LISTS = {'list', 'panel', 'fixedlist', 'wraplist'}
DIRS = ('onup', 'ondown', 'onleft', 'onright')
SKIP = {'IOSWinConfirm.xml', 'IOSWinPick.xml', 'Home.xml', 'VideoOSD.xml', 'VideoFullScreen.xml', 'IOSWelcome.xml', 'IOSGettingReady.xml', 'IOSAllSet.xml', 'IOSOnboarding.xml', 'IOSSearching.xml', 'IOSInstallCard.xml',     # the install card has its own buttons and Back (2026-12-24: a stray Close was added at its top left)
        'DialogBusy.xml', 'DialogVolumeBar.xml', 'DialogSeekBar.xml', 'PlayerControls.xml', 'IOSTVBanner.xml', 'IOSTVCard.xml'}
BACK = '9001'
SCRIMS = {'9098', '9099'}      # click-outside-closes layers, never a d-pad stop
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
    """A blue outline drawn over a button that has no look of its own for focus (d-pad / keyboard: never an invisible focus)."""
    parents = {child: parent for parent in root.iter() for child in parent}
    for ident in blind:
        node = node_by_id[ident]
        parent = parents.get(node)
        if parent is None:
            continue
        x, y, w, h = (int(num(node, k)) for k in ('left', 'top', 'width', 'height'))
        small = max(w, h) <= 130
        texture, border = ('hdr_ring.png', 0) if small and abs(w - h) < 8 else ('qc_box_line.png', 62 if min(w, h) >= 124 else max(min(w, h) // 2 - 1, 8))
        image = ET.fromstring('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s colordiffuse="FF0A84FF">%s%s</texture>'
                              '<visible>Control.HasFocus(%s)</visible></control>' % (x, y, w, h, ' border="%d"' % border if border else '', MEDIA, texture, ident))
        parent.insert(list(parent).index(node) + 1, image)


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
            if dc is not None:
                dc.text = first
    # 3. no Back or Close at all: add one
    if not close and not drawn_closers(root, ids) and window_ctrl is not None:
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


NO_BACK_OK = {'IOSWinConfirm.xml', 'IOSWinPick.xml', 'Home.xml', 'IOSWelcome.xml', 'IOSGettingReady.xml', 'IOSAllSet.xml', 'IOSOnboarding.xml', 'IOSTVBanner.xml', 'IOSTVCard.xml', 'VideoOSD.xml', 'VideoFullScreen.xml', 'IOSInstallCard.xml'}
# first screens with no earlier page, a loader, read-only banners, the player itself (its own Back is on the overlay) and Home (the top level)


NOTHING_TO_SELECT = {'IOSRing.xml'}   # the plain loading circle: no button by design (Sir: "it just needs the basic loader"); Back is answered by its own code (loading.py)


def windows(skin):
    folder = Path(skin) / '1080i'
    names = sorted(p.name for p in folder.glob('IOS*.xml')) + [n for n in ('Custom_1105_Search.xml', 'EventLog.xml', 'AddonBrowser.xml') if (folder / n).exists()]
    return folder, names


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
