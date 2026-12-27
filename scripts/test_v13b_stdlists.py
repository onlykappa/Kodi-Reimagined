"""Kodi's own select box and text viewer in the approved look on Windows (migration/windows/ui/stdlists.py; boards popups-02, addon-windows-02 screens 3-4, popups-04).
Host checks of the skin files only: what Kodi draws is for the tester (scripts/fake_repo.py's dummy add-on opens every case)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import itertools
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import stdlists as s

OK = 'OK'


def check(cond, true, info):
    """A Kodi condition: '!' binds one term, then '+', then '|', brackets group."""
    tokens = re.findall(r'\[|\]|\+|\||!|[A-Za-z][\w.]*(?:\((?:[^()]|\([^()]*\))*\))(?:\.\w+)*', cond)
    pos = [0]

    def atom(t):
        m = re.match(r'(String|Integer)\.(IsEqual|IsLess|IsGreater)\((.*),([^,]*)\)$', t)
        if not m:
            return t in true
        left, right = info.get(m.group(3), ''), {'$LOCALIZE[186]': OK, '$LOCALIZE[39020]': 'Also installed', '$LOCALIZE[39024]': 'Dependencies'}.get(m.group(4), m.group(4))
        if m.group(1) == 'String':
            return left == right
        return {'IsEqual': int.__eq__, 'IsLess': int.__lt__, 'IsGreater': int.__gt__}[m.group(2)](int(left or 0), int(right))

    def term():
        t = tokens[pos[0]]
        pos[0] += 1
        if t == '!':
            return not term()
        if t == '[':
            v = either()
            pos[0] += 1
            return v
        return atom(t)

    def chain(part, sign, join):
        v = part()
        while pos[0] < len(tokens) and tokens[pos[0]] == sign:
            pos[0] += 1
            v = join(part(), v)
        return v
    both = lambda: chain(term, '+', lambda a, b: a and b)
    either = lambda: chain(both, '|', lambda a, b: a or b)
    return either()


def state(ident, n, several=False, extra='', extra2='', heading='Pick'):
    true = {'Control.IsVisible(%d)' % ident, 'Control.IsVisible(7)'}
    extra = OK if several else extra
    true |= {'Control.IsVisible(%d)' % i for i, words in ((5, extra), (8, extra2)) if words}
    return true, {'Control.GetLabel(1)': heading, 'Control.GetLabel(5)': extra, 'Container(%d).NumItems' % ident: str(n)}


def ids(root):
    return {c.get('id'): c for c in root.iter('control') if c.get('id')}


class Select(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(s.select_window())
        self.ours = next(i for i in self.root.iter('include') if i.get('content') == 'Object_Control')
        self.ids = ids(self.ours)

    def test_kodi_control_ids_and_types(self):
        self.assertEqual({i: self.ids[i].get('type') for i in ('1', '2', '3', '5', '6', '7', '8')},
                         {'1': 'label', '2': 'label', '3': 'list', '5': 'button', '6': 'list', '7': 'button', '8': 'button'})
        found = [c.get('id') for c in self.ours.iter('control') if c.get('id')]
        self.assertEqual(len(found), len(set(found)), 'an id twice in one window')

    def test_kodi_alone_decides_which_list_and_button_shows_and_what_a_press_does(self):
        for i in ('3', '6', '5', '7', '8'):
            self.assertIsNone(self.ids[i].find('visible'), i)
            self.assertIsNone(self.ids[i].find('onclick'), i)

    def test_exactly_one_card_for_every_length_and_button_set(self):
        for ident, n, several, extra, extra2 in itertools.product((3, 6), (0, 1, 2, 4, 5, 6, 7, 200), (False, True), ('', 'Get more...'), ('', 'No art')):
            true, info = state(ident, n, several, extra, extra2)
            hits = [(c, k) for c in s.CARDS for k in range(1, c.most + 1) if check(c.shown(k), true, info)]
            self.assertEqual(len(hits), 1, (ident, n, several))
            card, rows = hits[0]
            self.assertEqual((card.ident, card.several, rows), (ident, several, max(1, min(n, card.most))))
            rows_of = [order for cond, order in s.ROWS_OF_BUTTONS if check(cond, true, info)]
            self.assertEqual(rows_of, [tuple(i for i in (5, 8, 7) if i == 7 or 'Control.IsVisible(%d)' % i in true)])
            feet = [c for c, cond in s.FEET if check(cond, true, info)]
            self.assertEqual([(c.width, c.btn_h) for c in feet], [(card.width, card.btn_h)])

    def test_each_list_has_one_layout_for_every_state(self):
        for ident, several in itertools.product((3, 6), (False, True)):
            true, info = state(ident, 4, several)
            for tag in ('itemlayout', 'focusedlayout'):
                hits = [n for n in self.ids[str(ident)].findall(tag) if check(n.get('condition'), true, info)]
                self.assertEqual(len(hits), 1)

    def test_the_add_ons_an_install_needs_are_not_a_tick_list(self):
        for heading in ('Also installed', 'Dependencies'):
            self.assertFalse(check(s.SEVERAL, *state(6, 3, extra=OK, heading=heading)))
        self.assertTrue(check(s.SEVERAL, *state(6, 3, several=True)))
        self.assertFalse(check(s.SEVERAL, *state(3, 3, extra='Get more...')))

    def test_cards_fit_the_screen_and_the_boards_sizes(self):
        for card in s.CARDS:
            for n in range(1, card.most + 1):
                self.assertLess(card.height(n), 1060)
                self.assertGreaterEqual(s.R0 - card.head + card.slide(n), 10)
        self.assertEqual((s.A.width, s.A.row_h, s.A.most), (964, 88, 6))
        self.assertEqual((s.B.width, s.B.row_h, s.B.most), (1204, 96, 5))
        for ident, card in ((3, s.A), (6, s.C)):        # whole rows only
            self.assertEqual(s.LIST_H[ident] % card.pitch, 0)

    def go(self, ident, direction, true, info):
        for n in self.ids[str(ident)].findall(direction):
            if n.get('condition') is None or check(n.get('condition'), true, info):
                return int(n.text)

    def test_arrows_reach_every_button_and_come_back(self):
        for ident, several, extra, extra2 in itertools.product((3, 6), (False, True), ('', 'More'), ('', 'No art')):
            true, info = state(ident, 50, several, extra, extra2)
            here = [i for i in (5, 8, 7) if i == 7 or 'Control.IsVisible(%d)' % i in true]
            for d in ('onup', 'ondown'):
                self.assertEqual(self.go(ident, d, true, info), here[0])
                for b in here:
                    self.assertEqual(self.go(b, d, true, info), ident)
            for a, b in zip(here, here[1:]):
                self.assertEqual((self.go(a, 'onright', true, info), self.go(b, 'onleft', true, info)), (b, a))
            bar = s.BAR[ident]
            self.assertEqual((self.go(ident, 'onright', true, info), self.go(bar, 'onleft', true, info)), (bar, ident))
            self.assertIsNone(self.go(ident, 'onright', *state(ident, 3, several, extra, extra2)))      # nothing to scroll: Right stays put

    def test_one_ring_only_the_control_with_the_focus_is_blue(self):
        for i in ('3', '6'):
            for layout in self.ids[i].findall('focusedlayout'):
                rings = [c for c in layout.iter('control') if 'pop_ring.png' in (c.findtext('texture') or '')]
                self.assertTrue(rings)
                self.assertTrue(all('Control.HasFocus(%s)' % i in c.findtext('visible') for c in rings))

    def test_ticks_are_pictures_and_every_word_is_plain_text(self):
        text = s.select_window() + s.viewer_window()
        self.assertTrue(text.isascii())
        self.assertIn('check.png', text)

    def test_the_base_skins_other_uses_of_the_file_stay(self):
        names = {(i.text or '').strip() for i in self.root.iter('include')}
        self.assertLessEqual({'DialogSelect_Viewtype', 'DialogSelect_Versions', 'DialogSelect_GamePreview', 'DialogSelect_GameSaves', 'DialogSelect_InGameSaves'}, names)
        hidden = [i for i in self.root.iter('include') if i.get('content') == 'Object_Hidden_Button']
        self.assertEqual({i.get('condition') for i in hidden}, {'![%s]' % self.ours.get('condition')})


class Viewer(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(s.viewer_window())
        self.ids = ids(self.root)

    def test_ids_focus_and_paging(self):
        self.assertEqual((self.ids['1'].get('type'), self.ids['5'].get('type')), ('label', 'textbox'))
        self.assertEqual(self.ids['5'].findtext('pagecontrol'), '61')
        self.assertEqual(self.root.findtext('defaultcontrol'), str(s.CLOSE))
        close = self.ids[str(s.CLOSE)]
        self.assertEqual([close.findtext(t) for t in ('onclick', 'onup', 'ondown', 'onright')], ['Action(Close)', 'PageUp(61)', 'PageDown(61)', '61'])
        self.assertEqual([self.ids['61'].findtext(t) for t in ('onleft', 'onright')], [str(s.CLOSE)] * 2)

    def test_one_card_for_every_length_and_the_tallest_when_unknown(self):
        for lines in range(0, 40):
            info = {'Container(%d).NumPages' % s.LINES: str(lines), 'Container(5).NumPages': str(-(-lines // 12))}
            hits = [n for n in range(1, 13) if check(s.text_shown(n), set(), info)]
            self.assertEqual(hits, [min(lines, 12) if lines else 12])


class Install(unittest.TestCase):
    def test_writes_two_windows_once_with_their_pictures(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / '1080i').mkdir()
            done = s.install(folder)
            self.assertEqual(sorted(p.name for p in (Path(folder) / '1080i').iterdir()), [s.SELECT, s.VIEWER])
            self.assertLessEqual(set(s.TEXTURES), set(done))
            self.assertEqual(s.install(folder), [])
            made = {p.name for p in (Path(folder) / 'extras/portrait').iterdir()} | {'white.png'}
            for name in re.findall(r'extras/portrait/([\w.]+)', s.select_window() + s.viewer_window()):
                self.assertIn(name, made)


if __name__ == '__main__':
    unittest.main()
