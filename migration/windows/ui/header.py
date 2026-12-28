"""Windows-only: the Home top bar uses the app's own refresh, bell and settings controls (owner, 2026-12-10: "fix the top bar on home").

The phone's Home header has three ring buttons: refresh (9208), the bell with its progress ring and count badge (9207) and settings with its red
dot (9206). The desktop Home drew two plain circles (bell and a person). Here the shared controls are copied from the generated portrait Home page
(same ids, scripts and badge/ring properties) into the desktop header, right-aligned beside the tab pill; the person circle goes (accounts live under
Settings). Focus: tabs -> bell -> settings, Down goes to the hero. The portrait folder is never edited.
"""
from pathlib import Path
import copy
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import focusring

RIGHT = 1920 - 72
SHARED = ('9207', '9206')                  # no refresh (Sir, 2026-12-26: "i also want the refresh button removed at the top"): the rows look for new content by themselves
EXIT = '9209'                              # the Exit ring after Settings (owner approved the mockup, 2026-12-10): opens the Exit card
RINGS = SHARED + (EXIT,)
EXIT_ACTION = 'RunScript(service.kodi.windows.bootstrap,exit)'
SIZE = 84                                  # the ring (the phone draws 108): a little smaller, centred on the tab pill's line
TOP = 20
STEP = 96
DOWN = '4001'


def _group_of(root, ident, lefts):
    parents = {c: p for p in root.iter() for c in p}
    node = next(c for c in root.iter('control') if c.get('id') == ident)
    while node.findtext('left') not in lefts:
        node = parents[node]
    return node


def _num(node, tag):
    try:
        return float(node.findtext(tag))
    except (TypeError, ValueError):
        return None


def _leftover(parents, image):
    """True when the glyph sits in an old, id-less group on the right of the bar (not the shared bell copy, which is added after)."""
    node = parents.get(image)
    return node is not None and node.get('type') == 'group' and node.get('id') is None and (_num(node, 'left') or 0) > 1500


def _scale(group, factor):
    """The ring button drawn smaller: every position and size inside the group follows (the group's own place is set by the caller)."""
    for node in group.iter('control'):
        for tag in ('left', 'top', 'width', 'height'):
            value = _num(node, tag)
            if value is not None:
                _set(node, tag, int(round(value * factor)))


def _set(node, tag, value):
    child = node.find(tag)
    if child is None:
        child = ET.SubElement(node, tag)
    child.text = str(value)


def _exit_ring(group):
    """The Settings ring turned into Exit: power glyph, no red dot, its own id and click."""
    for parent in list(group.iter('control')):
        for child in list(parent):
            if child.tag == 'control' and child.get('type') == 'group' and any((c.findtext('texture') or '').endswith('dot.png') for c in child.iter('control')):
                parent.remove(child)
    for node in group.iter('control'):
        if (node.findtext('texture') or '').endswith('gear.png'):
            node.find('texture').text = node.find('texture').text.replace('gear.png', 'power.png')
        if node.get('id') == '9206':
            node.set('id', EXIT)
            for tag in ('onclick', 'visible'):
                for old in node.findall(tag):
                    node.remove(old)
            ET.SubElement(node, 'onclick').text = EXIT_ACTION
            for anim in node.findall('animation'):
                anim.set('condition', 'Control.HasFocus(%s)' % EXIT)


UPDATE_DOT = '[!String.IsEmpty(System.AddonUpdateCount) + !String.IsEqual(System.AddonUpdateCount,0)] | '


def _quiet_dot(group):
    """The red dot on Settings said "add-on updates waiting" (`System.AddonUpdateCount`). The portable PC build updates its add-ons with the app, so the dot was on for no reason
    (PC tests 2026-12-12). It keeps the other reason the phone gives it, the setup dot."""
    for node in group.iter('visible'):
        if node.text and node.text.startswith(UPDATE_DOT):
            node.text = node.text[len(UPDATE_DOT):]


def _chosen(group, ident):
    """The approved white ring just outside the bell, Settings or Power while it is chosen (board pages-02-focus-ring, Sir 2026-12-27). First in its group, so the count and the red
    dot stay on top of it."""
    button = next(c for c in group.iter('control') if c.get('id') == ident)
    x, y = ((_num(button, k) or 0) + (_num(button, s) or SIZE) / 2 - SIZE / 2 for k, s in (('left', 'width'), ('top', 'height')))
    first = next(i for i, c in enumerate(group) if c.tag == 'control')
    group.insert(first, ET.fromstring(focusring.image(round(x), round(y), SIZE, SIZE, SIZE // 2, ident, True)))


def rings(portrait_home_xml, down, first_left):
    """The same three rings (bell, settings, exit) for the Library and Search pages, copied from the generated portrait Home page like Home's own. Focus runs left to right,
    Left from the first goes to `first_left` (the last tab) and Down to `down` (the page's first control). Returns the groups, placed in the right margin."""
    shared = ET.fromstring(portrait_home_xml)
    lefts = {'9207': '786', '9206': '918'}
    out = []
    for index, ident in enumerate(RINGS):
        source = '9206' if ident == EXIT else ident
        group = copy.deepcopy(_group_of(shared, source, (lefts[source],)))
        if ident == EXIT:
            _exit_ring(group)
        else:
            _quiet_dot(group)
        _scale(group, SIZE / 108.0)
        _set(group, 'left', RIGHT - SIZE - (len(RINGS) - 1 - index) * STEP)
        _set(group, 'top', TOP)
        button = next(c for c in group.iter('control') if c.get('id') == ident)
        for tag in ('onleft', 'onright', 'ondown', 'onup'):
            for old in button.findall(tag):
                button.remove(old)
        ET.SubElement(button, 'onleft').text = str(first_left) if index == 0 else RINGS[index - 1]
        if index < len(RINGS) - 1:
            ET.SubElement(button, 'onright').text = RINGS[index + 1]
        ET.SubElement(button, 'ondown').text = str(down)
        _chosen(group, ident)
        out.append(group)
    return out


def place(home_xml, portrait_xml):
    home = ET.fromstring(home_xml)
    shared = ET.fromstring(portrait_xml)
    parents = {c: p for p in home.iter() for c in p}
    for ident in ('120', '121'):
        button = next((c for c in home.iter('control') if c.get('id') == ident), None)
        if button is None:
            continue
        node = button
        while parents[node].tag == 'control' and parents[node].get('type') == 'group' and parents[node].get('id') is None and len(list(parents[node])) <= 3:
            node = parents[node]
        parents[node].remove(node)
    # The old person circle is drawn as a group of its own (ring, glyph, button): the glyph stays when only the button goes, and shows behind Settings.
    parents = {c: p for p in home.iter() for c in p}
    for image in [c for c in home.iter('control') if (c.findtext('texture') or '').endswith(('icons/user.png', 'icons/bell.png')) and c.get('id') is None and _leftover(parents, c)]:
        node = image
        while parents[node].tag == 'control' and parents[node].get('type') == 'group' and parents[node].get('id') is None and _num(parents[node], 'left') is not None and _num(parents[node], 'left') > 1500:
            node = parents[node]
        parents[node].remove(node)
    holder = home.find('controls')
    lefts = {'9207': '786', '9206': '918'}
    for index, ident in enumerate(RINGS):
        group = copy.deepcopy(_group_of(shared, '9206' if ident == EXIT else ident, (lefts['9206' if ident == EXIT else ident],)))
        if ident == EXIT:
            _exit_ring(group)
        else:
            _quiet_dot(group)
        _scale(group, SIZE / 108.0)
        _set(group, 'left', RIGHT - SIZE - (len(RINGS) - 1 - index) * STEP)
        _set(group, 'top', TOP)
        button = next(c for c in group.iter('control') if c.get('id') == ident)
        for tag in ('onleft', 'onright', 'ondown', 'onup'):
            for old in button.findall(tag):
                button.remove(old)
        left = '106' if index == 0 else RINGS[index - 1]
        ET.SubElement(button, 'onleft').text = left
        if index < len(RINGS) - 1:
            ET.SubElement(button, 'onright').text = RINGS[index + 1]
        for tab, hero in (('movies', '14001'), ('tv', '24001')):   # Movies and TV have their own hero (Home's is 4001)
            ET.SubElement(button, 'ondown', condition='String.IsEqual(Window(Home).Property(Portrait.Tab),%s)' % tab).text = hero
        ET.SubElement(button, 'ondown').text = DOWN
        _chosen(group, ident)
        holder.append(group)
    last = next((c for c in home.iter('control') if c.get('id') == '106'), None)
    if last is not None:
        for old in last.findall('onright'):
            last.remove(old)
        ET.SubElement(last, 'onright').text = SHARED[0]
    return ET.tostring(home, encoding='unicode')


def install(skin):
    skin = Path(skin)
    target = skin / '1080i' / 'Home.xml'
    source = skin / 'portrait' / 'Home.xml'
    if not target.is_file() or not source.is_file():
        return []
    text = target.read_text(encoding='utf-8')
    if 'id="9207"' in text:
        return []
    target.write_text(place(text, source.read_text(encoding='utf-8')), encoding='utf-8')
    return ['Home.xml']
