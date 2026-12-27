"""Every focusable control on the new Windows pages can be reached with the d-pad (arrow keys) from the page's start,
and the page can be left by the d-pad alone (Back arrow or a button that closes it).

Kodi's own rules are modelled: an explicit onup/ondown/onleft/onright goes where it says; inside a grouplist the children chain in their order
(vertical lists by up/down, horizontal by left/right); a group's or list's own on* applies to its children that have none of their own.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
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
                passed = {d: v for d, v in merged.items() if not (kind == 'grouplist' and d in (('onup', 'ondown') if vertical else ('onleft', 'onright')))}      # live: a list's own up / down does not move its rows off the ends on the PC
                walk(child, passed, walk_members)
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
        import dpad
        window_xml = dpad.fix(window_xml, name) or window_xml        # the page as shipped: dpad.py runs last in the build and fills in what a page leaves out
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


class AddonPageRows(unittest.TestCase):
    """Beta 2 (tester): on the add-on page, Down then Select always opened Configure; Enabled, Auto-update and Uninstall could not be reached by keys.
    The rows now name their own Up and Down, so the keys do not depend on the list they sit in."""

    def setUp(self):
        import addondetail
        self.ad = addondetail
        self.default, self.ids, self.edges = graph(addondetail.page())

    def targets(self, ident, direction):
        return self.edges.get(str(ident), {}).get(direction, [])

    def test_down_from_the_actions_reaches_the_first_row_and_the_rest_in_order(self):
        ad = self.ad
        self.assertIn(str(ad.ENABLED), self.targets(ad.CONFIGURE, 'ondown'))
        self.assertEqual([t for t in self.targets(ad.ENABLED, 'ondown') if t != str(ad.ENABLED)][:2], [str(ad.AUTO), str(ad.UNINSTALL)])
        self.assertEqual([t for t in self.targets(ad.AUTO, 'ondown') if t != str(ad.AUTO)][:1], [str(ad.UNINSTALL)])

    def test_up_comes_back_the_same_way(self):
        ad = self.ad
        self.assertIn(str(ad.AUTO), self.targets(ad.UNINSTALL, 'onup'))
        self.assertIn(str(ad.ENABLED), self.targets(ad.AUTO, 'onup'))
        self.assertIn(str(ad.INSTALL), self.targets(ad.ENABLED, 'onup'))        # Up from the first row reaches the actions, or Back when there are none

    def test_every_row_reaches_the_facts_on_the_right_and_back(self):
        ad = self.ad
        for row in (ad.ENABLED, ad.AUTO, ad.UNINSTALL):
            self.assertIn(str(ad.DEPS), self.targets(row, 'onright'))      # the facts list: a group lands on its first row
            self.assertIn(str(ad.BACK), reach(str(row), self.edges))


class DpadCompletion(unittest.TestCase):
    """windows/ui/dpad.py fills in what touch-only pages lack (owner 2026-12-22): arrows reach everything, Back or Close is always on the page and reachable."""
    PAGE = ('<window><defaultcontrol>9001</defaultcontrol><controls>'
            '<control type="button" id="9001"><left>20</left><top>20</top><width>150</width><height>150</height><texturefocus /><texturenofocus /><onclick>Close</onclick></control>'
            '<control type="button" id="9101"><left>100</left><top>300</top><width>800</width><height>100</height><label>One</label><onclick>noop</onclick></control>'
            '<control type="button" id="9102"><left>100</left><top>420</top><width>800</width><height>100</height><label>Two</label><onclick>noop</onclick></control>'
            '<control type="button" id="9103"><left>100</left><top>540</top><width>800</width><height>100</height><label>Three</label><onclick>noop</onclick></control>'
            '</controls></window>')
    SHEET = ('<window><defaultcontrol>9201</defaultcontrol><controls>'
             '<control type="button" id="9201"><left>700</left><top>300</top><width>400</width><height>100</height><label>Download</label><onclick>noop</onclick></control>'
             '<control type="button" id="9202"><left>700</left><top>420</top><width>400</width><height>100</height><label>Stream</label><onclick>noop</onclick></control>'
             '</controls></window>')

    def run_fix(self, xml):
        import dpad
        out = dpad.fix(xml)
        return dpad, (out or xml)

    def test_a_touch_page_gets_arrow_navigation_and_opens_on_its_first_row(self):
        dpad, xml = self.run_fix(self.PAGE)
        default, ids, edges = dpad.graph(xml)
        self.assertEqual(default, '9101')
        self.assertEqual(dpad.reach('9101', edges), set(ids))
        self.assertEqual(edges['9101']['onup'], ['9001'])
        self.assertEqual(edges['9001']['ondown'], ['9101'])

    def test_a_sheet_with_no_close_gets_a_visible_one_that_arrows_reach(self):
        dpad, xml = self.run_fix(self.SHEET)
        default, ids, edges = dpad.graph(xml)
        root = ET.fromstring(xml)
        self.assertTrue(dpad.closers(root, ids), 'no Back or Close was added')
        self.assertEqual(dpad.reach(default, edges), set(ids))
        close = dpad.closers(root, ids)
        for ident in ids:
            self.assertTrue(any(c in dpad.reach(ident, edges) for c in close), ident)

    def test_navigation_a_page_already_sets_is_never_changed(self):
        import dpad
        page = self.PAGE.replace('<label>Two</label>', '<label>Two</label><onup>9103</onup>')
        out = ET.fromstring(dpad.fix(page) or page)
        two = next(n for n in out.iter('control') if n.get('id') == '9102')
        self.assertEqual([e.text for e in two.findall('onup')], ['9103'])

    def test_a_button_with_no_look_for_focus_gets_a_blue_outline(self):
        dpad, xml = self.run_fix(self.PAGE.replace('<label>One</label>', '').replace('<label>Two</label>', ''))
        self.assertIn('HasFocus(9101)', xml)
        self.assertIn('HasFocus(9102)', xml)

    def test_a_page_that_is_already_complete_is_left_alone(self):
        import dpad
        dpad_xml, _ = None, None
        first = dpad.fix(self.PAGE)
        self.assertIsNone(dpad.fix(first))


if __name__ == '__main__':
    unittest.main()
