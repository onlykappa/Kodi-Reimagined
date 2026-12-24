"""Checks of the TV version that need no Kodi: the walker's exploring, the keymap, the new profile, the APK's manifest rule."""
import collections
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/tv/service'), str(ROOT / 'migration/tv/ui')]
import apply as tv_ui
import arrows
import tv_focus
import tv_more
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

    def test_a_way_back_that_is_not_known_yet(self):
        row = {'r%d' % i: {'Left': 'r%d' % max(i - 1, 0), 'Up': 'top'} for i in range(4)}
        self.assertEqual(walk(dict(row, top={'Down': 'r3', 'Right': 'end'}, end={'Left': 'top'}), 'r3', ['top', 'end'])['unreached'], [])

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


class Pages(unittest.TestCase):
    """migration/tv/ui/apply.py, on small pages shaped like the real ones."""
    ARROW = ('<window><defaultcontrol>9001</defaultcontrol><controls><control type="group"><left>80</left><top>16</top><control type="button" id="9001"><left>-21</left><top>-21</top>'
             '<width>150</width><height>150</height><ondown>9300</ondown></control></control><control type="label"><left>162</left><top>32</top><width>800</width></control>'
             '<control type="group"><left>1698</left><top>16</top></control></controls></window>')

    def test_no_back_arrow_and_the_title_takes_its_place(self):
        root = ET.fromstring(tv_ui.no_back(self.ARROW))
        self.assertEqual(root.find('controls/control[1]/visible').text, 'false')
        self.assertEqual([n.findtext('left') for n in root.findall('controls/control')], ['80', '72', '1698'])
        self.assertEqual(root.findtext('defaultcontrol'), '9300')            # focus never starts on something that is gone
        self.assertIsNone(tv_ui.no_back('<window><controls /></window>'))

    def test_a_row_shows_whole_posters_only(self):
        row = '<window><control type="list"><left>72</left><width>1848</width><orientation>horizontal</orientation><itemlayout width="256" /></control></window>'
        width = int(ET.fromstring(tv_ui.fit(row)).findtext('control/width'))
        self.assertEqual(width, 7 * 256)
        self.assertLessEqual(72 + width - 24, 1920 - 72)

    def test_every_stop_in_the_top_row_shows_when_it_is_selected(self):
        top = '<group>%s</group>' % ''.join('<control type="button" id="%s"><left>0</left><top>0</top><width>96</width><height>%d</height><texturefocus /></control>'
                                            % (i, 72 if len(i) == 3 else 96) for i in tv_ui.TOP_ROW)
        new = tv_ui.outlines(top)
        for ident in tv_ui.TOP_ROW:
            self.assertEqual(new.count('Control.HasFocus(%s)' % ident), 1, ident)

    def test_a_faint_selection_gets_the_outline_and_a_clear_one_is_left_alone(self):
        page = '<g><control type="button" id="1"><width>900</width><height>120</height><texturefocus colordiffuse="%s">x/row_only.png</texturefocus></control></g>'
        for faint in ('22FFFFFF', 'FF2C2C2E', '1FFFFFFF'):
            self.assertIn('tv_ring_20.png', tv_ui.outlines(page % faint))
        self.assertIsNone(tv_ui.outlines(page % 'FF0A84FF'))
        inside = page.replace('<g>', '<control type="grouplist">').replace('</g>', '</control>') % '22FFFFFF'
        self.assertEqual(len(ET.fromstring(tv_ui.outlines(inside)).findall('control')), 1)          # a group list must not get another item

    def test_a_tv_is_not_tapped(self):
        for old, new in (('Tap to see them all', 'Press OK to see them all'), ('Tap a quality to play', 'Select a quality to play'), ('%s · tap to show %s', '%s · press OK to show %s'),
                         ('checked only when you tap Check.', 'checked only when you select Check.'), ('extra tap ignored', 'extra tap ignored')):
            self.assertEqual(tv_ui.reword(old), new)

    def test_a_changed_base_stops_the_build(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'a.py'
            path.write_text('x = 1\n')
            with self.assertRaises(ValueError):
                tv_ui.change(path, ('y = 1', 'y = 2'))


class FirstRun(unittest.TestCase):
    def test_only_keys_lead_from_welcome_to_home(self):
        """Run 51506245976 force-closed Welcome and then measured the loading cover for 14 minutes."""
        where = ['IOSGettingReady.xml/', 'IOSWelcome.xml/9200', 'IOSOnboarding.xml/9100', 'IOSOnboarding.xml/9200', 'Home.xml/4001']
        pressed = []

        class Remote:
            def key(remote, key):
                self.assertIn(key, tv_walk.Device.KEYS)         # run 51511831574 stopped on a key the emulator's remote has not got
                pressed.append(key)
                where.pop(0)

        def place():
            if where[0].startswith('IOSGetting'):
                return tv_walk.Place(*where.pop(0).split('/'), '')
            return tv_walk.Place(*where[0].split('/'), '')
        with mock.patch.object(tv_walk, 'place', place), mock.patch.object(tv_walk.time, 'sleep', lambda s: None):
            tv_walk.first_run(Remote())
        self.assertEqual(pressed, ['OK', 'Left', 'OK'])


class Locks(unittest.TestCase):
    def test_android_keeps_locks_in_its_own_storage(self):
        """Run 51513093713, Android 14: no lock in the shared storage, so no workers and "Setup could not finish"."""
        import os
        with tempfile.TemporaryDirectory() as folder:
            values = {'os': os, '__file__': folder + '/cache/apk/assets/addons/service/resources/lib/file_lock.py'}
            exec(tv_payload.PLACE, values)
            first, second = values['place']('/storage/emulated/0/a.lock'), values['place']('/storage/emulated/0/b.lock')
            self.assertTrue(first.startswith(folder + '/cache/locks/') and first != second)
            self.assertEqual(first, values['place']('/storage/emulated/0/a.lock'))
            self.assertEqual(values['place']('/home/x/a.lock', here='/usr/share/kodi/file_lock.py'), '/home/x/a.lock')


class ComingBack(unittest.TestCase):
    """The watcher, against a pretend Kodi: a page whose row is empty for a while after coming back."""
    def watch(self, looks):
        done = []

        class Kodi:
            now = None

            def getInfoLabel(self, name):
                return 'x/Home.xml' if 'xmlfile' in name else self.now[0]

            def getCondVisibility(self, condition):
                return self.now[1]

            def executebuiltin(self, text):
                done.append(text)
        kodi, steps = Kodi(), iter(looks)

        class Monitor:
            def waitForAbort(self, _):
                kodi.now = next(steps, None)
                return kodi.now is None
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'tv_focus.json'
            path.write_text(json.dumps({'Home.xml': [[101, ''], [5004, 'filled']]}))
            tv_focus.run(kodi, Monitor(), lambda text: None, path)
        return done

    def test_the_row_that_was_left_is_selected_again(self):
        self.assertEqual(self.watch([('5004', True)] + [('', False)] * 6 + [('', True)]), ['SetFocus(5004)'])

    def test_it_does_not_wait_for_ever(self):
        self.assertEqual(self.watch([('5004', True)] + [('', False)] * 16), ['SetFocus(101)'])

    def test_a_new_page_gets_its_first_place(self):
        self.assertEqual(self.watch([('', True)] * 2), ['SetFocus(101)'])


class NoStrip(unittest.TestCase):
    def test_a_page_moves_up_into_the_arrows_row(self):
        page = ET.fromstring('<control type="group"><control type="group"><top>36</top></control><control type="image"><top>0</top><height>190</height></control>'
                             '<control type="label"><top>36</top><label>$INFO[Window().Property(parent)]</label></control><control type="label"><top>160</top><label>Queue</label></control>'
                             '<control type="grouplist"><top>365</top><height>700</height></control></control>')
        tv_ui.move_up(page, page[0])
        self.assertEqual([n.findtext('top') for n in page], ['36', '0', '36', '40', '245'])
        self.assertEqual((page[1].findtext('height'), page[2].findtext('visible'), page[4].findtext('height')), ('70', 'false', '820'))

    def test_a_page_with_a_title_there_stays(self):
        page = ET.fromstring('<control type="group"><control type="group"><top>36</top></control><control type="label"><top>40</top><label>Providers</label></control><control type="grouplist"><top>230</top></control></control>')
        tv_ui.move_up(page, page[0])
        self.assertEqual([n.findtext('top') for n in page], ['36', '40', '230'])


class Arrows(unittest.TestCase):
    ROW = '<control type="group"><top>%d</top><visible>%s</visible><control type="button" id="%d"><width>900</width><height>80</height>%s</control></control>'

    def ways(self, text, ident):
        node = next(n for n in ET.fromstring(text).iter('control') if n.get('id') == str(ident))
        return {way: [(n.get('condition'), n.text) for n in node.findall(way)] for way in ('onup', 'ondown') if node.find(way) is not None}

    def test_rows_made_for_a_finger_get_their_arrows(self):
        page = '<window><defaultcontrol>7</defaultcontrol><controls>%s</controls></window>' % ''.join(
            self.ROW % (200 + 100 * n, 'has(%d)' % n, 101 + n, '<onup>9001</onup>' if n == 0 else '') for n in range(3))
        text, starts = arrows.fill(page)
        self.assertEqual(self.ways(text, 101), {'onup': [(None, '9001')], 'ondown': [('[has(1)]', '102'), ('[has(2)]', '103')]})      # row 2 may be empty: then row 3
        self.assertEqual(self.ways(text, 103), {'onup': [('[has(1)]', '102'), ('[has(0)]', '101')]})
        self.assertEqual([ident for ident, _ in starts], [101, 102, 103])

    def test_a_hidden_target_is_passed_over_and_a_command_is_kept(self):
        page = '<window><controls>%s%s%s</controls></window>' % (self.ROW % (200, 'true', 101, '<ondown>102</ondown><onup>SetFocus(5)</onup>'), self.ROW % (300, 'false', 102, ''), self.ROW % (400, 'true', 103, ''))
        text, _ = arrows.fill(page)
        self.assertEqual(self.ways(text, 101), {'onup': [(None, 'SetFocus(5)')], 'ondown': [(None, '103')]})

    def test_something_is_always_selected(self):
        places = [[1, '[a]'], [2, '[b]'], [3, '']]
        self.assertEqual(tv_focus.lost('', places, lambda c: c == '[b]'), 2)
        self.assertEqual(tv_focus.lost('1', places, lambda c: False), 3)        # selected, but no longer on the screen
        self.assertIsNone(tv_focus.lost('2', places, lambda c: c == '[b]'))
        self.assertIsNone(tv_focus.lost('77', places, lambda c: False))         # not one of ours: Kodi's own business


class LongLists(unittest.TestCase):
    def test_a_list_grows_only_near_its_end(self):
        self.assertEqual(tv_more.wanted('1', '30', '40', '2'), 5)
        self.assertEqual(tv_more.wanted('1', '5', '40', '2'), 0)
        self.assertEqual(tv_more.wanted('', '40', '40', '2'), 0)          # the source has no more
        self.assertEqual(tv_more.wanted('1', '490', '500', '24'), 25)
        self.assertEqual(tv_more.wanted('1', '500', '500', '25'), 0)


class Payload(unittest.TestCase):
    def test_the_two_questions(self):
        self.assertEqual(tv_payload.YES.sub('True', "if os.name == 'nt' and x:"), 'if True and x:')
        self.assertEqual(tv_payload.NO.sub('False', "if _os_name.name != 'nt':"), 'if False:')


if __name__ == '__main__':
    unittest.main()
