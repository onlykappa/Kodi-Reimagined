"""Every focusable control on the new Windows pages can be reached with the d-pad (arrow keys) from the page's start,
and the page can be left by the d-pad alone (Back arrow or a button that closes it).

Kodi's own rules are modelled: an explicit onup/ondown/onleft/onright goes where it says; inside a grouplist the children chain in their order
(vertical lists by up/down, horizontal by left/right); a group's or list's own on* applies to its children that have none of their own.
"""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib'), str(ROOT / 'migration/bundled-bootstrap')]

FOCUSABLE = {'button', 'radiobutton', 'togglebutton', 'edit', 'slider', 'spincontrol', 'list', 'panel', 'fixedlist', 'wraplist'}
DIRS = ('onup', 'ondown', 'onleft', 'onright')


def graph(window_xml):
    root = ET.fromstring(window_xml)
    default = (root.findtext('defaultcontrol') or '').strip()
    edges, ids, alias = {}, [], {}

    def walk(node, inherited, chain):
        for child in node.findall('control'):
            kind, ident = child.get('type'), child.get('id')
            own = {d: [t.text.strip() for t in child.findall(d) if (t.text or '').strip().isdigit()] for d in DIRS}
            merged = {d: own[d] or inherited.get(d, []) for d in DIRS}
            if kind in ('group', 'grouplist'):
                members = []
                vertical = kind == 'grouplist' and (child.findtext('orientation') or 'vertical').strip() == 'vertical'
                walk_members = []
                walk(child, merged, walk_members)
                if ident and ident.isdigit() and walk_members:alias[ident] = walk_members[0]      # moving onto a group lands on its first control
                if kind == 'grouplist':
                    pair = ('ondown', 'onup') if vertical else ('onright', 'onleft')
                    for a, b in zip(walk_members, walk_members[1:]):
                        edges.setdefault(a, {}).setdefault(pair[0], []).append(b)
                        edges.setdefault(b, {}).setdefault(pair[1], []).append(a)
                chain.extend(walk_members)
                continue
            if kind in FOCUSABLE and ident and ident.isdigit():
                if (child.findtext('width'), child.findtext('height')) == ('1', '1'):
                    continue        # a 1x1 carrier Kodi writes its state into (a drawn control presses it with SendClick); never focused
                ids.append(ident);chain.append(ident)
                for d in DIRS:
                    edges.setdefault(ident, {}).setdefault(d, []).extend(merged[d])
                for click in child.findall('onclick'):      # a press that moves the focus itself (Changelog opens its card on Done)
                    text = (click.text or '').strip()
                    if text.startswith('SetFocus(') and text[9:-1].isdigit():
                        edges[ident].setdefault('onclick', []).append(text[9:-1])
    walk(root.find('controls'), {}, [])
    for sides in edges.values():
        for d, targets in sides.items():
            sides[d] = [alias.get(x, x) for x in targets]
    return alias.get(default, default), ids, edges


def reach(start, edges):
    seen, todo = {start}, [start]
    while todo:
        for targets in edges.get(todo.pop(), {}).values():
            for t in targets:
                if t not in seen:seen.add(t);todo.append(t)
    return seen


class PcDpad(unittest.TestCase):
    def check(self, name, window_xml):
        default, ids, edges = graph(window_xml)
        self.assertTrue(ids, name + ': no focusable control')
        start = default if default in ids else ids[0]
        seen = reach(start, edges)
        missing = [i for i in ids if i not in seen]
        self.assertEqual(missing, [], '%s: the d-pad cannot reach %s from %s' % (name, missing, start))
        # one more thing: from anywhere the Back arrow (or a closing button) can be reached back
        if '9001' in ids:
            stuck = [i for i in ids if '9001' not in reach(i, edges)]
            self.assertEqual(stuck, [], '%s: from %s the d-pad cannot get to Back (9001)' % (name, stuck))

    def test_new_pc_pages(self):
        import debridservicespage, downloadroutepage, premiumizecloudpage, simklpage, traktpage, transferspage, accountspage, onboarding, driveaccountspage, premiumizekey
        pages = {'debrid services': debridservicespage.page(), 'where downloads go': downloadroutepage.page(), 'premiumize cloud': premiumizecloudpage.page(),
                 'simkl': simklpage.page(), 'trakt': traktpage.page(), 'transfers': transferspage.page(), 'accounts': accountspage.page(), 'drive accounts': driveaccountspage.page(), 'premiumize key': premiumizekey.window()}
        for name, xml in onboarding.pages().items():
            pages['first open ' + name] = xml
        import addonshome   # Version 1.2 Set 1, the Add-ons pages
        pages['add-ons home'] = addonshome.page()
        import addonslist
        pages['my add-ons'] = addonslist.page()
        import addondetail
        pages['add-on page'] = addondetail.page()
        for name, xml in pages.items():
            with self.subTest(name):
                self.check(name, xml)


if __name__ == '__main__':
    unittest.main()
