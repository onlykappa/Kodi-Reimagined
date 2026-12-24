"""Checks of the TV version that need no Kodi: the walker's exploring, the keymap, the new profile, the APK's manifest rule."""
import collections
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/tv/service')]
import tv_payload
import tv_profile
import tv_rig
import tv_walk


class Board:
    """A made-up page: {control: {key: control}}; '0' is nothing selected."""
    settle = 0

    def __init__(self, moves, start):
        self.moves, self.at, self.pressed = moves, start, []

    def key(self, name):
        self.pressed.append(name)
        self.at = self.moves[self.at].get(name, self.at)

    def picture(self):
        from PIL import Image
        return Image.new('RGB', (4, 4))


def walk(moves, start, visible):
    box = Board(moves, start)
    old = tv_walk.place, tv_walk.on_screen, tv_walk.changed
    tv_walk.place = lambda: tv_walk.Place('IOSTest.xml', box.at, '')
    tv_walk.on_screen = lambda skin, window: {i: 'button' for i in visible}
    tv_walk.changed = lambda a, b: 10 ** 6
    try:
        with tempfile.TemporaryDirectory() as folder:
            return tv_walk.Walk(box, '', folder).page('test')
    finally:
        tv_walk.place, tv_walk.on_screen, tv_walk.changed = old


class Walker(unittest.TestCase):
    def test_a_good_page(self):
        found = walk({'1': {'Down': '2'}, '2': {'Up': '1', 'Right': '3'}, '3': {'Left': '2'}}, '1', '123')
        self.assertEqual((found['unreached'], found['lost'], found['one_way'], found['finished']), ([], [], [], True))

    def test_a_control_no_key_reaches(self):
        self.assertEqual(walk({'1': {'Down': '2'}, '2': {'Up': '1'}, '3': {}}, '1', '123')['unreached'], ['3'])

    def test_focus_that_vanishes(self):
        self.assertEqual(walk({'1': {'Right': '0'}, '0': {'Left': '1'}}, '1', '1')['lost'], ['Right from 1'])

    def test_a_dead_end(self):
        self.assertEqual(walk({'1': {'Down': '2'}, '2': {}}, '1', '12')['one_way'], ['2'])

    def test_the_verdict(self):
        good = {'lost': [], 'unreached': [], 'back': ['IOSLive.xml', 'Home.xml']}
        self.assertEqual(tv_rig.verdict({'live': good}), [])
        self.assertEqual(len(tv_rig.verdict({'a': dict(good, unreached=['5']), 'b': dict(good, back=['X.xml', 'X.xml']), 'c': {'did_not_open': True}})), 3)


class Remote(unittest.TestCase):
    keys = ET.parse(ROOT / 'migration/tv/keymaps/remote.xml').getroot()

    def test_no_mouse_and_ok_still_picks_letters(self):
        self.assertIsNone(self.keys.find('.//mouse'))
        self.assertEqual([k.tag for k in self.keys.find('VirtualKeyboard/keyboard')if isinstance(k.tag, str)], ['backspace', 'browser_back'])

    def test_back_is_the_same_for_both_back_keys(self):
        for board in self.keys.iter('keyboard'):
            found = {k.tag: k.text for k in board if k.tag in ('backspace', 'browser_back')}
            self.assertIn(len(found), (0, 2))
            self.assertLessEqual(len(set(found.values())), 1)


class Profile(unittest.TestCase):
    def test_a_new_profile_is_filled_once_and_nothing_is_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            root, profile = Path(folder) / 'app', Path(folder) / 'profile'
            ready = root / 'portable_data/userdata/addon_data'
            for name, text in (('x/new.json', 'new'), ('x/kept.json', 'ready'), ('skin.arctic.fuse.3/settings.xml',
                               '<settings><setting id="a" type="bool">true</setting><setting id="b" type="bool">false</setting><setting id="c" type="string">p,"q"</setting></settings>')):
                (ready / name).parent.mkdir(parents=True, exist_ok=True)
                (ready / name).write_text(text)
            (profile / 'addon_data/x').mkdir(parents=True)
            (profile / 'addon_data/x/kept.json').write_text('mine')
            ran = []
            self.assertTrue(tv_profile.seed(root, profile, ran.append, str))
            self.assertEqual(ran, ['Skin.SetBool(a)', 'Skin.SetString(c,"p,\\"q\\"")'])
            self.assertEqual(((profile / 'addon_data/x/kept.json').read_text(), (profile / 'addon_data/x/new.json').read_text()), ('mine', 'new'))
            self.assertFalse(tv_profile.seed(root, profile, ran.append, str))

    def test_a_pc_style_profile_is_left_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'portable_data/userdata').mkdir(parents=True)
            self.assertFalse(tv_profile.seed(folder, Path(folder) / 'portable_data/userdata', None, None))


class Payload(unittest.TestCase):
    def test_the_two_questions(self):
        self.assertEqual(tv_payload.YES.sub('True', "if os.name == 'nt' and x:"), 'if True and x:')
        self.assertEqual(tv_payload.NO.sub('False', "if _os_name.name != 'nt':"), 'if False:')


if __name__ == '__main__':
    unittest.main()
