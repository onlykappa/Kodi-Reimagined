"""Windows 1.2 beta 3: the pop-ups follow their boards (popups-01 to 06, settings-11), and a script that dies leaves no corner note behind."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import re
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'migration/windows/ui'
sys.path[:0] = [str(UI), str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import loading


def load(name):
    spec = importlib.util.spec_from_file_location('v13b_popups_' + name, UI / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


NAMES = ('holdmenu', 'picklist', 'loadingcard', 'textreader', 'filepicker', 'setcontrols', 'keyboard12', 'confirmsheet')
M = {name: load(name) for name in NAMES}


def tree(text):
    return ET.fromstring(text.split('?>', 1)[1])


def pages():
    sc = M['setcontrols']
    return {'hold': tree(M['holdmenu'].page()), 'pick': tree(M['picklist'].page()), 'load': tree(M['loadingcard'].page()), 'text': tree(M['textreader'].page()),
            'file': tree(M['filepicker'].page()), 'choice': tree(sc.choice()), 'wide': tree(sc.choice(900)), 'number': tree(sc.number()), 'ask': tree(sc.ask()),
            'keyboard': tree(M['keyboard12'].window()), 'confirm': tree(M['confirmsheet'].window())}


PAGES = pages()


def control(page, ident):
    return next(c for c in PAGES[page].iter('control') if c.get('id') == str(ident))


class Sizes(unittest.TestCase):
    """Card heights against the boards' own boxes (measured in the browser, 1920 px wide)."""

    def near(self, ours, board, slack):
        self.assertLessEqual(abs(ours - board), slack, (ours, board))

    def test_boards_with_960_px_windows(self):
        self.near(M['holdmenu'].card_h(3), 611, 3)
        self.near(M['holdmenu'].card_h(4), 714, 3)
        self.near(M['picklist'].card_h(0, 3), 570, 3)            # 578 with the board's row that its tick makes taller
        self.near(M['picklist'].card_h(1, 4), 812, 4)
        self.assertEqual((M['holdmenu'].CW, M['textreader'].CW, M['confirmsheet'].S_W), (964, 1396, 996))

    def test_settings_boards(self):
        sc = M['setcontrols']
        self.assertEqual([sc.choice_h(4, False), sc.choice_h(4, True), sc.choice_h(3, False)], [694, 808, 604])
        self.near(sc.ask_h(1, True), 424, 1)
        self.near(sc.ask_h(2, True), 469, 2)
        self.near(sc.ask_h(1, False), 310, 1)
        self.assertEqual((M['keyboard12'].CW, M['keyboard12'].CH), (1200, 886))

    def test_every_card_fits_the_screen(self):
        sc = M['setcontrols']
        self.assertLessEqual(sc.choice_h(sc.MAX_ROWS, True), 1080)
        self.assertLessEqual(sc.ask_h(sc.MAX_LINES, True), 1080)


class OneRing(unittest.TestCase):
    def test_a_list_draws_its_highlight_only_with_the_focus(self):
        """Kodi draws a list's focused layout on its current row even while a button has the focus."""
        for page, ids in (('pick', (9741, 9742)), ('file', (9841,)), ('choice', (9300,)), ('wide', (9300,))):
            for ident in ids:
                seen = 0
                for image in control(page, ident).find('focusedlayout').iter('control'):
                    texture = image.find('texture')
                    if image.get('type') != 'image' or texture.get('colordiffuse') not in ('FF0A84FF', 'FF242426') and '_ring' not in texture.text:
                        continue
                    seen += 1
                    shown = image.findtext('visible')
                    self.assertIn('Control.HasFocus(%d)' % ident, shown)
                    self.assertNotIn('!Control.HasFocus(%d)' % ident, shown)
                self.assertTrue(seen, (page, ident))

    def test_the_ring_takes_the_shape_of_the_rows_place(self):
        for places in (M['setcontrols'].PLACES, M['filepicker'].PLACES):
            self.assertEqual(set(places), {'top', 'bottom', 'both', 'mid'})

    def test_the_pick_lists_ring_is_inside_the_list(self):
        """A list cuts off what is outside it: the white ring reaches 4 px past the row."""
        pk = M['picklist']
        for ident in (9741, 9742):
            box = control('pick', ident)
            left, width = int(box.findtext('left')), int(box.findtext('width'))
            self.assertEqual((left, left + width), (pk.CX + pk.PAD - 4, pk.CX + pk.PAD + pk.RW + 4))
            row = box.find('focusedlayout/control')
            self.assertEqual((row.findtext('left'), row.findtext('top')), ('4', '4'))

    def test_a_page_of_a_list_is_whole_rows(self):
        """Kodi's rows per page are (height - row) / row + 1: a list a few px short scrolls before its last visible row."""
        for page, ident, rows in (('pick', 9741, 6), ('pick', 9742, 5), ('file', 9841, 5), ('choice', 9300, 6), ('wide', 9300, 6)):
            box = control(page, ident)
            height, row = int(box.findtext('height')), int(box.find('focusedlayout').get('height'))
            self.assertEqual((height - row) // row + 1, rows, (page, ident))


class Conditions(unittest.TestCase):
    def test_no_double_not(self):
        for name, root in PAGES.items():
            self.assertNotIn('!!', ET.tostring(root, encoding='unicode'), name)

    def test_every_texture_is_written(self):
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            for name in ('setcontrols', 'keyboard12', 'confirmsheet', 'filepicker', 'holdmenu', 'picklist', 'textreader'):
                M[name].install(skin)
                self.assertFalse([d for d in M[name].install(skin) if d.endswith('.xml')], name)      # once
            load('capsule').install(skin)
            have = {f.name for f in (Path(skin) / 'extras/portrait').glob('*.png')} | {'white.png', 'group.png', 'pill_72.png'}      # the last three: portrait.py's own
            for page in (Path(skin) / '1080i').glob('*.xml'):
                named = set(re.findall(r'extras/portrait/([\w.]+\.png)', page.read_text(encoding='utf-8')))
                self.assertFalse(named - have, page.name)


class Focus(unittest.TestCase):
    def test_start_and_ways_out(self):
        self.assertEqual(PAGES['number'].findtext('defaultcontrol'), '9402')                  # the board starts on plus
        for page in ('choice', 'wide'):
            self.assertEqual({d.text for d in control(page, 9300).findall('ondown')}, {'9310', '9311'})
            self.assertEqual(control(page, 9310).findtext('onup'), '9300')
        for group in (g for g in PAGES['confirm'].iter('control') if g.findtext('visible') == M['confirmsheet'].NOTHING):
            moves = {b.get('id'): (b.findtext('onup'), b.findtext('ondown')) for b in group.iter('control') if b.get('type') == 'button'}
            self.assertEqual(moves, {'9801': ('9802', '9802'), '9802': ('9801', '9801')})

    def test_download_card_and_stream_card_never_show_together(self):
        cf = M['confirmsheet']
        for group in PAGES['confirm'].iter('control'):
            shown = group.findtext('visible') or ''
            if group.get('type') == 'group' and '!String.IsEmpty(Window.Property(Confirm.b2))' in shown:
                self.assertTrue(shown.endswith('+ String.IsEmpty(Window.Property(Confirm.b3)) + !' + cf.NOTHING), shown)

    def test_shift_and_symbols_stay_blue_while_on(self):
        for ident in (302, 304):
            key = control('keyboard', ident)
            for tag in ('textureradioonfocus', 'textureradioonnofocus'):
                self.assertEqual(key.find(tag).get('colordiffuse'), 'FF0A84FF')
            self.assertEqual((key.findtext('radiowidth'), key.findtext('radioheight')), (key.findtext('width'), key.findtext('height')))


class DeadScript(unittest.TestCase):
    """The corner note is drawn only for our own box: a Home property left by a script that died must not match another add-on's box."""

    def box(self, windows=True):
        home, made = {}, []
        real = types.SimpleNamespace(create=lambda *a: made.append(a), update=lambda *a: made.append(a), close=lambda: made.append('closed'))
        gui = types.SimpleNamespace(DialogProgressBG=lambda: real, Window=lambda n: types.SimpleNamespace(setProperty=home.__setitem__, clearProperty=lambda k: home.pop(k, None)))
        note = loading.background(gui, types.SimpleNamespace(getCondVisibility=lambda c: windows), types.SimpleNamespace(exists=lambda f: True))
        return note, home, made

    def shown(self, home, heading):
        """loadingcard.NOTE_SHOWN's first two terms, the way Kodi reads them (String.IsEqual compares two labels, ignoring case)."""
        first, second = M['loadingcard'].NOTE_SHOWN.split(' + ')[:2]
        self.assertEqual(first, '!String.IsEmpty(Window(home).Property(KodiIOS.Note))')
        self.assertEqual(second, 'String.IsEqual(Control.GetLabel(30),Window(home).Property(KodiIOS.Note))')
        mark = home.get(loading.NOTE, '')
        return bool(mark) and heading.lower() == mark.lower()

    def test_ours_shows_and_a_left_over_property_matches_nobody_else(self):
        note, home, made = self.box()
        note.create('Preparing', 'Getting this ready')
        self.assertTrue(self.shown(home, made[-1][0]))
        self.assertEqual(made[-1][0].strip(), 'Preparing')
        for other in ('Preparing', 'preparing ', 'Some add-on', ''):        # the script died here: no close(), the property stays
            self.assertFalse(self.shown(home, other), other)

    def test_a_new_heading_keeps_the_note_and_close_clears_it(self):
        note, home, made = self.box()
        note.create('Copying', 'a')
        note.update(10, message='b')
        self.assertEqual(made[-1], (10, '', 'b'))
        self.assertTrue(self.shown(home, made[0][0]))
        note.update(20, 'Moving', 'c')
        self.assertTrue(self.shown(home, made[-1][1]))
        note.close()
        self.assertEqual((home, made[-1]), ({}, 'closed'))

    def test_the_phone_gets_kodis_box_untouched(self):
        box, home, made = self.box(windows=False)
        box.create('Preparing', 'Getting this ready')
        self.assertEqual((made, home), ([('Preparing', 'Getting this ready')], {}))


if __name__ == '__main__':
    unittest.main()
