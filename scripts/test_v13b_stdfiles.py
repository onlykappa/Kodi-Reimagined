"""Kodi's own file browser (ui/stdfiles.py, board popups-05) and the three-answer question (ui/kodisettings.py, board addon-windows-03). Host checks on the XML: not Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import kodiconfirm as kc
import stdfiles as sf

DIRS = ('onup', 'ondown', 'onleft', 'onright')


def by_id(root):
    out = {}
    for node in root.iter('control'):
        if node.get('id'):
            out.setdefault(int(node.get('id')), []).append(node)
    return out


class FileBrowser(unittest.TestCase):
    def setUp(self):
        self.text = sf.page()
        self.root = ET.fromstring(self.text.encode('utf-8'))
        self.ids = by_id(self.root)

    def test_kodis_ids_once_each_with_kodis_types(self):
        for ident, kind in {450: 'list', 451: 'panel', 411: 'label', 412: 'label', 413: 'button', 414: 'button', 415: 'button', 416: 'radiobutton'}.items():
            self.assertEqual([n.get('type') for n in self.ids[ident]], [kind], ident)
        self.assertEqual([i for i, nodes in self.ids.items() if len(nodes) > 1], [])
        self.assertEqual(self.root.findtext('defaultcontrol'), '450')
        self.assertNotIn('<zorder>', self.text)          # the keyboard for New folder opens over it

    def test_the_foot_shapes_cover_every_mix_and_never_two_at_once(self):
        def value(cond, ok, new, folder, empty, ticked):
            facts = {sf.USE: ok and (folder or empty), sf.TICKED: ok and ticked and not folder and not empty, sf.NOTHING: empty, sf.ALLOWED(sf.NEW): new}
            for key in sorted(facts, key=len, reverse=True):
                cond = cond.replace(key, str(facts[key]))
            self.assertNotIn('Control', cond)
            return eval(cond.replace('!', ' not ').replace('+', ' and ').replace('[', '(').replace(']', ')'))
        for n in range(32):
            state = [bool(n >> k & 1) for k in range(5)]
            self.assertEqual(sum(bool(value(cond, *state)) for cond, _ in sf.feet()), 1, state)

    def test_arrows_reach_everything_and_come_back(self):
        go = lambda ident, tag: [int(e.text) for e in self.ids[ident][0].findall(tag)]
        for _, buttons in sf.feet():
            chain = [i for i, _ in buttons]
            for ident in (450, 451):
                self.assertIn(chain[0], go(ident, 'ondown'))
                self.assertEqual(go(ident, 'onup'), [9001])
            for a, b in zip(chain, chain[1:]):
                self.assertEqual(go(a, 'onright'), [b])
                self.assertEqual(go(b, 'onleft'), [a])
            for ident in chain:
                self.assertEqual(go(ident, 'onup'), [451, 450])
        self.assertEqual(go(9001, 'ondown'), [451, 450])
        self.assertIn(416, go(9001, 'onright'))
        self.assertEqual(go(416, 'onleft'), [9001])
        for nodes in self.ids.values():
            for node in nodes:
                for tag in DIRS:
                    for edge in node.findall(tag):
                        self.assertIn(int(edge.text), self.ids)

    def test_the_buttons_press_kodis_own(self):
        clicks = {e.text for e in self.root.iter('onclick')}
        self.assertEqual(clicks, {'Action(Back)', 'SendClick(413)', 'SendClick(414)', 'SendClick(415)', 'SetFocus(450)', 'SetFocus(451)'})

    def test_one_blue_row_only_while_the_list_has_focus(self):
        for ident in (450, 451):
            focused = self.ids[ident][0].find('focusedlayout')
            blue = [c for c in focused.iter('control') if c.find('texture') is not None and 'pk_' in c.findtext('texture')]
            self.assertEqual(len(blue), 8)
            for node in blue:
                self.assertTrue(node.findtext('visible').startswith('Control.HasFocus(%d) + ' % ident))

    def test_install_twice(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '1080i').mkdir()
            self.assertIn('FileBrowser.xml', sf.install(tmp))
            self.assertEqual(sf.install(tmp), [])
            wanted = {n for n in re.findall(r'extras/portrait/((?:pk|pop)_\w+\.png)', self.text)}
            self.assertEqual([n for n in wanted if not (Path(tmp) / 'extras/portrait' / n).is_file()], [])


class Question(unittest.TestCase):
    """One card for OK, Yes / No, three answers and progress (ui/kodiconfirm.py; board addon-windows-03, for all of them since the owner's word of 2026-12-23)."""

    def setUp(self):
        self.root = ET.fromstring('<g>%s</g>' % kc.include())
        self.ids = by_id(self.root)

    def shape(self, *on):
        def holds(cond):
            cond = re.sub(r'Control\.IsVisible\((\d+)\)|Control\.IsEnabled\((\d+)\)', lambda m: str(int(m.group(1) or m.group(2)) in on), cond)
            return eval(cond.replace('!', ' not ').replace('+', ' and ').replace('|', ' or ').replace('[', '(').replace(']', ')'))
        return [(b, bar) for cond, b, bar in kc.SHAPES if holds(cond)]

    def test_exactly_one_shape_for_every_mix(self):
        for n in range(16):
            on = [i for k, i in enumerate((10, 11, 12, 20)) if n >> k & 1]
            self.assertEqual(len(self.shape(*on)), 1, on)
        self.assertEqual(self.shape(11), [(1, False)])               # OK
        self.assertEqual(self.shape(10, 11), [(2, False)])           # Yes / No
        self.assertEqual(self.shape(10, 11, 12), [(4, False)])       # three answers and Close
        self.assertEqual(self.shape(10, 20), [(1, True)])            # progress with Cancel
        self.assertEqual(self.shape(20), [(0, True)])

    def test_kodis_controls_are_there_once(self):
        for ident, kind in {1: 'label', 9: 'textbox', 20: 'progress'}.items():
            self.assertEqual([n.get('type') for n in self.ids[ident]], [kind])
        self.assertEqual([i for i, nodes in self.ids.items() if len(nodes) > 1], [])
        hidden = {i.find('param').text: i.find('onfocus').text for i in self.root.iter('include') if i.get('content') == 'Object_Hidden_Button'}
        self.assertEqual(hidden, {'10': 'SetFocus(9120)', '11': 'SetFocus(9121)', '12': 'SetFocus(9122)'})

    def test_buttons_press_kodis_and_close_is_back(self):
        click = lambda i: [e.text for e in self.ids[i][0].findall('onclick')]
        self.assertEqual([click(i) for i in (9121, 9120, 9122, 9123)], [['SendClick(11)'], ['SendClick(10)'], ['SendClick(12)'], ['Action(Back)']])
        self.assertEqual([int(c.get('id')) for c in self.ids[9000][0].findall('control')], [9121, 9120, 9122, 9123])

    def test_the_card_grows_and_always_fits(self):
        tallest = max(kc.height(kc.LINES, b, bar) for _, b, bar in kc.SHAPES)
        self.assertEqual(tallest, kc.FULL)
        self.assertLess(tallest, 1080)
        self.assertEqual(kc.include().count('<autoscroll delay='), 1)

    def test_place_swaps_the_box_and_keeps_the_rest(self):
        page = '<includes>\n' + kc.START + '\nold\n    </include>\n\n' + kc.END + '\n<include name="DialogConfirm_Items" />\n</includes>'
        new = kc.place(page)
        ET.fromstring(new)
        self.assertNotIn('old', new)
        self.assertIn('DialogConfirm_Items', new)
        self.assertEqual(kc.place(new), new)
        with self.assertRaises(ValueError):
            kc.place('<includes />')


if __name__ == '__main__':
    unittest.main()
