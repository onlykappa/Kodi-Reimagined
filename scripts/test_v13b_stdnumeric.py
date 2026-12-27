"""The Windows number pad (ui/stdnumeric.py, board addon-windows-05): Kodi's ids, the arrows in every mode, one ring, no text read as a string id."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import capsule
import dpad
import stdnumeric as num

# What Kodi 21 writes into label 4 in each mode (its own format strings: {:2}/{:2}/{:4}, {:2}:{:02}, {:2}:{:02}:{:02}, {:3}.{:3}.{:3}.{:3}).
MODES = {'number': '1280', 'number, empty': '', 'date': '27/11/2026', 'time': '20:03', 'seconds': ' 0:05:00', 'address': '192.168.  1.  0', 'hidden': '****'}
CELL = {'date': {20, 22}, 'time': {20, 22}, 'seconds': {20, 22}, 'address': {22}}
WORDS = {'number': 'Type the number', 'number, empty': 'Type the number', 'date': 'Day, month, year', 'time': 'Hours and minutes', 'seconds': 'Hours and minutes',
         'address': 'Four numbers', 'hidden': 'Type the number'}


def true(condition, typed, focus=None):
    text = re.sub(r'String\.Contains\(Control\.GetLabel\(4\),(.)\)', lambda m: str(m.group(1) in typed), condition)
    text = re.sub(r'Control\.HasFocus\((\d+)\)', lambda m: str(int(m.group(1)) == focus), text)
    text = text.replace('!', ' not ').replace('|', ' or ').replace('+', ' and ').replace('[', '(').replace(']', ')')
    assert not re.sub(r'True|False|not|or|and|[() ]', '', text), condition
    return eval(text)


def shown(root, typed, focus=None):
    out = []

    def walk(node):
        for child in node.findall('control'):
            if all(true(v.text, typed, focus) for v in child.findall('visible')):
                out.append(child)
                walk(child)
    walk(root.find('controls'))
    return out


def target(node, tag, typed):
    for move in node.findall(tag):
        if move.get('condition') is None or true(move.get('condition'), typed):
            return int(move.text)


class NumberPad(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(num.window().encode('utf-8'))

    def buttons(self, typed):
        found = [c for c in shown(self.root, typed) if c.get('type') == 'button']
        by_id = {int(c.get('id')): c for c in found}
        self.assertEqual(len(by_id), len(found), 'an id twice on screen')
        return by_id

    def test_kodis_ids(self):
        ids = {int(c.get('id')) for c in self.root.iter('control') if c.get('id')}
        self.assertEqual(ids, {1, 4, 99} | set(range(10, 24)))
        kinds = {c.get('id'): c.get('type') for c in self.root.iter('control') if c.get('id')}
        self.assertEqual((kinds['1'], kinds['4']), ('label', 'label'))      # Kodi writes 4 only when it is a label
        self.assertEqual(self.root.findtext('defaultcontrol'), '11')

    def test_only_close_has_an_action(self):
        clicks = [(c.get('id'), o.text) for c in self.root.iter('control') for o in c.findall('onclick')]
        self.assertEqual(clicks, [('99', 'PreviousMenu')])                  # Kodi acts on its own ids itself

    def test_labels(self):
        for digit in range(10):
            node = next(c for c in self.root.iter('control') if c.get('id') == str(10 + digit))
            self.assertEqual(node.findtext('label'), '$NUMBER[%d]' % digit)
        self.assertEqual([c.findtext('label') for c in self.root.iter('control') if (c.findtext('label') or '').strip().isdigit()], [])

    def test_every_mode(self):
        for mode, typed in MODES.items():
            with self.subTest(mode):
                buttons = self.buttons(typed)
                self.assertEqual(set(buttons), set(range(10, 20)) | {21, 23, 99} | CELL.get(mode, set()))
                words = [c.findtext('label') for c in shown(self.root, typed) if c.get('type') == 'label' and not c.get('id')]
                self.assertEqual(words, [WORDS[mode]])
                seen, todo = {11}, [11]
                while todo:
                    node = buttons[todo.pop()]
                    for tag in ('onup', 'ondown', 'onleft', 'onright'):
                        to = target(node, tag, typed)
                        self.assertIn(to, buttons, '%s of %s goes to a hidden key' % (tag, node.get('id')))
                        if to not in seen:
                            seen.add(to)
                            todo.append(to)
                self.assertEqual(seen, set(buttons))

    def test_the_arrows_go_where_the_eye_does(self):
        for typed in MODES.values():
            buttons = self.buttons(typed)
            at = {i: [float(b.findtext(t)) for t in ('left', 'top', 'width', 'height')] for i, b in buttons.items()}
            for ident, node in buttons.items():
                x, y, w, h = at[ident]
                for tag, ok in (('onup', lambda a: a[1] + a[3] <= y), ('ondown', lambda a: a[1] >= y + h), ('onleft', lambda a: a[0] + a[2] <= x), ('onright', lambda a: a[0] >= x + w)):
                    to = target(node, tag, typed)
                    self.assertTrue(to == ident or ok(at[to]), (typed, ident, tag, to))

    def test_one_ring(self):
        for typed in MODES.values():
            for ident in self.buttons(typed):
                blue = [c for c in shown(self.root, typed, ident) if c.find('texture') is not None and c.find('texture').get('colordiffuse') == num.BLUE]
                self.assertEqual(len(blue), 1, (typed, ident))

    def test_nothing_overlaps_or_leaves_the_card(self):
        for typed in MODES.values():
            boxes = [[float(b.findtext(t)) for t in ('left', 'top', 'width', 'height')] for b in self.buttons(typed).values()]
            for n, (x, y, w, h) in enumerate(boxes):
                self.assertTrue(num.CX < x and x + w < num.CX + num.CW and num.CY < y and y + h < num.CY + num.CH)
                for a, b, c, d in boxes[n + 1:]:
                    self.assertTrue(x + w <= a or a + c <= x or y + h <= b or b + d <= y)

    def test_dpad_step_leaves_it_alone(self):
        self.assertFalse(dpad.fix(num.window(), num.FILE))

    def test_install(self):
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            (skin / '1080i').mkdir()
            self.assertEqual(num.install(skin), [num.FILE])
            self.assertEqual(num.install(skin), [])
            self.assertEqual([f.name for f in (skin / '1080i').iterdir()], [num.FILE])
            capsule.install(skin)
            text = (skin / '1080i' / num.FILE).read_text(encoding='utf-8')
            for name in set(re.findall(r'portrait/([\w.]+\.png)', text)) - {'white.png'}:
                self.assertTrue((skin / 'extras/portrait' / name).is_file(), name)

    def test_fonts_are_ours(self):
        have = (ROOT / 'migration/windows/ui/home.py').read_text(encoding='utf-8')
        for font in {f.text for f in self.root.iter('font')}:
            self.assertIn("('%s'" % font, have)


if __name__ == '__main__':
    unittest.main()
