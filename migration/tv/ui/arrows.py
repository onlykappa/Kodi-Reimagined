"""TV-06: every button of our own pages can be reached with the arrows. The phone's pages were made for a finger: many rows had no Up or Down at all, and some
pages open on a button that is hidden. Missing directions are worked out from where things are on the page. What a page already says is kept, and is only
passed over while its target is not on the screen."""
import json
import xml.etree.ElementTree as ET

STOPS = {'button', 'togglebutton', 'radiobutton', 'list', 'panel', 'fixedlist', 'wraplist', 'edit', 'sliderex'}
WAYS = {'onup': 'vertical', 'ondown': 'vertical', 'onleft': 'horizontal', 'onright': 'horizontal'}
MOST = 10        # places tried in one direction before giving up


def size(node, tag, default=0.0):
    try:
        return float(node.findtext(tag) or default)
    except ValueError:
        return default


def layout(root):
    """{control: (left, top, right, bottom, condition for being on the screen or None when it never is, direction its own grouplist moves it in)}"""
    found = {}

    def walk(node, left, top, shown, inside):
        shown = shown + [v.text.strip() for v in node.findall('visible') if v.text and v.text.strip().lower() != 'true']
        x, y = left + size(node, 'left'), top + size(node, 'top')
        kind = node.get('type')
        if kind in STOPS and (node.get('id') or '').isdigit():
            enabled = [e.text.strip() for e in node.findall('enable') if e.text and e.text.strip().lower() != 'true']
            conditions = list(dict.fromkeys(shown + enabled))
            never = any(c.lower() == 'false' for c in conditions)
            found[node] = (x, y, x + size(node, 'width'), y + size(node, 'height'), None if never else ' + '.join('[%s]' % c for c in conditions), inside)
        if kind in ('group', 'grouplist'):
            across, offset = (node.findtext('orientation') or 'vertical') if kind == 'grouplist' else None, 0.0
            for child in node.findall('control'):
                walk(child, x + (offset if across == 'horizontal' else 0), y + (offset if across == 'vertical' else 0), shown, across)
                if across:
                    offset += size(child, 'width' if across == 'horizontal' else 'height') + size(node, 'itemgap')
    for node in root.findall('controls/control'):
        walk(node, 0.0, 0.0, [], None)
    return found


def cover(box):
    """The unseen button behind a sheet that closes it when a finger lands beside the sheet."""
    return box[2] - box[0] >= 1800 and box[3] - box[1] >= 1000


def off(box):
    return box[2] <= 0 or box[0] >= 1920 or box[3] <= 0


def distance(way, here, there):
    """How far a place is in this direction, or None when it is not that way. Straight ahead is always nearer than off to the side."""
    if way in ('onup', 'onleft'):
        ahead = here[1] - there[3] if way == 'onup' else here[0] - there[2]
    else:
        ahead = there[1] - here[3] if way == 'ondown' else there[0] - here[2]
    side = max(there[0] - here[2], here[0] - there[2], 0) if WAYS[way] == 'vertical' else max(there[1] - here[3], here[1] - there[3], 0)
    level = min(here[3], there[3]) - max(here[1], there[1])
    if ahead < -8 or WAYS[way] == 'horizontal' and level < 8:
        return None
    return max(ahead, 0) + 3 * side + (0.01 * abs(here[0] - there[0]) if WAYS[way] == 'vertical' else 0.01 * abs(here[1] - there[1]))


def fill(text):
    """The page with its missing directions, and the places the remote may start on, best first: [[id, condition]...]. None when nothing had to change."""
    root = ET.fromstring(text)
    boxes = layout(root)
    by_id = {}
    for node, box in boxes.items():
        by_id.setdefault(node.get('id'), (node, box))
    # The menu at the left (menu.py) has its own arrows, and the page's own Left leads to it.
    menu = {n for group in root.iter('control') if group.get('id') == '9290' for n in group.iter('control')}
    places = {node: box for node, box in boxes.items() if node not in menu and box[4] is not None and not cover(box) and not off(box)}
    changed = 0
    for node, here in places.items():
        for way, axis in WAYS.items():
            if here[5] == axis:                # directly in a grouplist Kodi itself moves along it; not in a group inside one
                continue
            told = node.findall(way)
            last = told[-1] if told and not told[-1].get('condition') else None
            if last is not None:
                if not (last.text or '').strip().isdigit() or last.text.strip() == node.get('id') or last.text.strip() not in by_id:
                    continue                   # a command, a deliberate stop, or something this page keeps elsewhere
                condition = by_id[last.text.strip()][1][4]
                if condition == '':
                    continue                   # always there
            ways = sorted((far, index, other) for index, other in enumerate(places) if other is not node
                          for far in [distance(way, here, places[other])] if far is not None)
            ways = [other for _, _, other in ways if last is None or other.get('id') != last.text.strip()][:MOST]
            if last is not None:
                if condition is None:
                    node.remove(last)
                else:
                    last.set('condition', condition)
            for other in ways:
                step = ET.SubElement(node, way)
                step.text = other.get('id')
                if places[other][4]:
                    step.set('condition', places[other][4])
                else:
                    break
            changed += bool(ways) or last is not None
    default = root.findtext('defaultcontrol')
    starts = sorted(places, key=lambda n: (n.get('id') != default, places[n][1] < 130, places[n][1], places[n][0]))      # the page itself before the buttons beside its title
    kept = {n.get('id') for n in starts}
    hidden = sorted({n.get('id') for n, box in boxes.items() if box[4] is None or (box[4] == '' and n not in menu and off(box))} - kept, key=int)        # a page's script may still select one: the watcher moves on from there
    return (ET.tostring(root, encoding='unicode') if changed else None), [[int(n.get('id')), places[n][4]] for n in starts] + [[int(i), 'false'] for i in hidden]


def shown_tab(condition):
    """1.1 keeps Home's other two tabs drawn out of sight ("warm") so that they open fast. Only the tab that is shown counts here."""
    condition = condition.replace('!String.IsEmpty(Window(Home).Property(Portrait.Warm))', 'false')
    if 'Portrait.Warm' in condition:
        raise RuntimeError('Home keeps its tabs drawn in a way this does not know: %s' % condition)
    return condition


def pages(addons):
    skin, starts = addons / 'skin.arctic.fuse.3/1080i', {}
    for path in sorted(skin.glob('IOS*.xml')):
        text, first = fill(path.read_text(encoding='utf-8'))
        if text:
            path.write_text(text, encoding='utf-8', newline='')
        if first:
            starts[path.name] = first
    # Home's rows come in late. Its unseen lists (behind the big picture) and its unseen first stop are never where a person should be.
    _, first = fill((skin / 'Home.xml').read_text(encoding='utf-8'))
    unseen = {4000, 14000, 24000, 9097, 900, 901, 902}
    first = [(ident, shown_tab(condition)) for ident, condition in first]
    starts['Home.xml'] = [[ident, condition] for ident, condition in first if ident not in unseen] + [[ident, 'false'] for ident in sorted(unseen)]
    (addons / 'service.kodi.ios.bootstrap/tv_focus.json').write_text(json.dumps(starts), encoding='utf-8')
    return len(starts)
