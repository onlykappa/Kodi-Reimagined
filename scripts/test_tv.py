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
import menu
import live_steady
import tv_focus
import tv_more
import tv_package
import tv_apple
import tv_payload
import tv_profile
import tv_quit
import tv_room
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
        good = {'lost': [], 'unseen': [], 'unreached': [], 'back': ['IOSLive.xml', 'Home.xml']}
        self.assertEqual(tv_rig.verdict({'live': good}), [])
        self.assertEqual(len(tv_rig.verdict({'a': dict(good, unreached=['5']), 'b': dict(good, back=['X.xml', 'X.xml']), 'c': {'did_not_open': True}, 'd': dict(good, unseen=['Down from 60'])})), 4)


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

    def test_a_button_drawn_by_a_round_picture_gets_a_round_outline(self):
        box = '<left>80</left><top>310</top><width>840</width><height>112</height>'
        page = ('<window><controls><control type="image">%s<texture>x/pill_112.png</texture></control><control type="button" id="9911">%s<texturefocus /></control>'
                '<control type="button" id="9912"><left>0</left><top>0</top><width>840</width><height>112</height><texturefocus /></control></controls></window>') % (box, box)
        drawn = [n.findtext('texture') for n in ET.fromstring(tv_ui.outlines(page)).iter('control') if 'tv_ring' in (n.findtext('texture') or '')]
        self.assertEqual([name.rsplit('/', 1)[-1] for name in drawn], ['tv_ring_48.png', 'tv_ring_20.png'])

    def test_a_changed_base_stops_the_build(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'a.py'
            path.write_text('x = 1\n')
            with self.assertRaises(ValueError):
                tv_ui.change(path, ('y = 1', 'y = 2'))


class ShowPage(unittest.TestCase):
    """The three faults a season had on a TV: episodes out of sight, a page without a way up, and faces cut flat."""
    page = """<window><controls><control type="grouplist" id="9900"><control type="group"><control type="button" id="9002"><ondown>61</ondown></control></control>
      <control type="group"><control type="list" id="61"><focusedlayout><control type="group"><control type="image"><left>0</left><texture colordiffuse="FFFFFFFF">a.png</texture></control>
      <control type="image"><left>-4</left><texture colordiffuse="FFFFFFFF">a.png</texture></control></control></focusedlayout></control>
      <control type="button" id="9005"><left>1408</left><top>0</top><width>440</width><height>56</height><label /><texturefocus /><texturenofocus /><onclick>x</onclick></control></control>
      <control type="list" id="50" /><control type="list" id="52"><height>960</height><onup>9002</onup></control>
      <control type="group"><control type="list" id="5304"><itemlayout><control type="group"><control type="image"><width>210</width><aspectratio>scale</aspectratio>
      <texture diffuse="avatar_s.png">$INFO[ListItem.Art(poster)]</texture></control></control></itemlayout></control></control></control></controls></window>"""

    def test_the_selected_episode_stays_in_sight(self):
        root = ET.fromstring(self.page)
        tv_ui.show_end(root)
        last = root.find('controls/control').findall('control')[-1]
        self.assertEqual([n.get('id') for n in last.iter('control')][1:], ['9018'])     # Kodi scrolls to the end for the last thing: that is never an episode

    def test_the_page_of_one_season_has_a_way_up(self):
        root = ET.fromstring(self.page)
        tv_ui.season_page(root)
        page = root.find('controls/control')
        self.assertNotIn('52', [n.get('id') for n in page.findall('control')])
        episodes, menu, play = (next(n for n in root.iter('control') if n.get('id') == ident) for ident in ('52', '9005', '9002'))
        self.assertEqual([n.text for n in episodes.findall('onup')], ['9005', '9002'])
        self.assertEqual((menu.findtext('label'), menu.findtext('onup'), menu.findtext('ondown'), play.findtext('ondown')), ('Seasons', '9002', '52', '9005'))

    def test_a_selected_season_is_blue_around_and_a_face_is_round(self):
        root = ET.fromstring(self.page)
        tv_ui.season_ring(root)
        first = next(n for n in root.iter('control') if n.get('id') == '61').find('focusedlayout/control/control')
        self.assertEqual(first.find('texture').get('colordiffuse'), tv_ui.BLUE)
        self.assertEqual(tv_ui.faces(root), 1)
        self.assertIn('tv_face_mask', ET.tostring(root, encoding='unicode'))


class SmallWindows(unittest.TestCase):
    def test_the_x_goes_and_the_rest_stays(self):
        page = ('<window><controls><control type="group"><control type="button" id="9700" /><control type="image"><texture>x/close_cross.png</texture></control>'
                '<control type="button" id="9701" /></control></controls></window>')
        hidden = [n.get('id') or 'picture' for n in ET.fromstring(tv_ui.no_x('IOSNoticeDetail.xml', page)).iter('control') if n.findtext('visible') == 'false']
        self.assertEqual(hidden, ['9700', 'picture'])
        with self.assertRaises(ValueError):
            tv_ui.no_x('IOSNoticeDetail.xml', page.replace('close_cross', 'other'))


    def test_a_phone_sheet_stands_in_the_middle_of_the_screen(self):
        page = ('<window><controls><control type="image"><texture colordiffuse="FF000000">x/white.png</texture></control><control type="group"><left>420</left><top>0</top>'
                '<control type="button" id="9099"><width>1080</width><height>2090</height></control><control type="group"><top>%d</top><control type="image"><top>0</top><height>1526</height>'
                '<texture>x/sheet_bg.png</texture></control><control type="button" id="9771"><top>300</top><height>150</height></control></control></control></controls></window>')
        tall, short = (ET.fromstring(tv_ui.fit_window('IOSBellSheet.xml', page % top)).find('controls').findall('control')[1] for top in (704, 1150))
        zoom = tall.find('animation')
        scale, still = float(zoom.get('end')) / 100, float(zoom.get('center').split(',')[1])
        for y, on_screen in ((704, 30), (2090, 1050)):
            self.assertAlmostEqual(still + scale * (y - still), on_screen, delta=2)
        self.assertEqual(tall.find('control').findtext('visible'), 'false')        # the finger's place to close it
        self.assertEqual((short.findtext('top'), short.find('animation')), ('-1080', None))
        with self.assertRaises(ValueError):
            tv_ui.fit_window('IOSBellSheet.xml', (page % 704).replace('<top>300', '<top>1300'))

    def test_the_lower_rows_of_the_channel_editor_come_into_view(self):
        page = ET.fromstring('<window><controls><control type="group"><control type="image"><height>2090</height><texture>x/white.png</texture></control><control type="button" id="9010" />'
                             '<control type="grouplist" id="9304"><top>390</top><bottom>0</bottom><control type="group"><control type="button" id="9311"><top>380</top><height>250</height></control>'
                             '<control type="button" id="9312"><top>630</top><height>250</height></control></control></control></control></controls></window>')
        tv_ui.rows_into_view(page)
        first, rows, cover, search = page.find('controls/control').findall('control')
        self.assertEqual((rows.get('id'), rows.get('type'), cover.findtext('height'), search.get('id')), ('9304', 'group', '390', '9010'))
        self.assertEqual([(a.get('end'), a.get('condition')) for a in rows.find('control').findall('animation')], [('0,-230', 'Control.HasFocus(9312)')])


class Wording(unittest.TestCase):
    def test_a_sentence_about_a_phone_stops_the_build(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / 'page.py'
            page.write_text("A = 'Kodi on your iPhone is the server'\n")
            with self.assertRaises(ValueError):
                tv_ui.phone_words(Path(folder))
            tv_ui.said(Path(folder))
            self.assertIn('Kodi on this TV is the server', page.read_text())
            tv_ui.phone_words(Path(folder))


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
                if 'xmlfile' in name:
                    return 'x/' + (self.now[3] if len(self.now) > 3 else 'Home.xml')
                if name.startswith('Container'):
                    return str(self.now[2]) if len(self.now) > 2 and 'CurrentItem' in name else '20'
                return self.now[0]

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
            path.write_text(json.dumps({'Home.xml': [[101, ''], [5004, 'filled']], 'IOSUpNext.xml': [[9903, ''], [9901, 'filled']]}))
            tv_focus.run(kodi, Monitor(), lambda text: None, path)
        return done

    def test_the_row_that_was_left_is_selected_again(self):
        self.assertEqual(self.watch([('5004', True)] + [('', False)] * 6 + [('', True)]), ['SetFocus(5004)'])

    def test_the_title_in_the_row_too(self):
        there, away, first = ('5004', True, 4), ('', True, 0, 'Film.xml'), ('5004', True, 1)
        self.assertEqual(self.watch([there, away, first]), ['SetFocus(5004,3,absolute)'])
        self.assertEqual(self.watch([there, away, ('', False)] + [('', True, 0)] * 2 + [first]), ['SetFocus(5004)', 'SetFocus(5004,3,absolute)'])

    def test_a_person_who_moves_on_is_left_alone(self):
        there, away = ('5004', True, 4), ('', True, 0, 'Film.xml')
        self.assertEqual(self.watch([there, away, ('5004', True, 2), ('5004', True, 1)]), [])
        self.assertEqual(self.watch([there, ('5004', True, 1), ('5004', True, 1)]), [])

    def test_it_does_not_wait_for_ever(self):
        self.assertEqual(self.watch([('5004', True)] + [('', False)] * 16), ['SetFocus(101)'])

    def test_the_next_episode_card_does_not_wait(self):
        """Its two forms have other buttons; waiting for a row that never comes left it without a selection for 4 of its 20 seconds."""
        self.assertEqual(self.watch([('9901', True, 0, 'IOSUpNext.xml')] + [('9901', False, 0, 'IOSUpNext.xml')] * 2), ['SetFocus(9903)'])

    def test_a_new_page_gets_its_first_place(self):
        self.assertEqual(self.watch([('', True)] * 2), ['SetFocus(101)'])


class Menu(unittest.TestCase):
    """The menu at the left (DEC-TV-004), on a small page with the old row at the top."""
    ROW = ''.join('<control type="group">%s<control type="button" id="%d"><onclick>do %d</onclick></control></control>'
                  % ('<visible>on.%d</visible>' % n if n in (1, 2, 3) else '', 9301 + n, n) for n in range(6))
    PAGE = ('<window><controls><control type="image"><left>0</left><top>0</top><width>1920</width></control><control type="group"><width>1920</width>'
            '<control type="grouplist"><orientation>horizontal</orientation><top>26</top><width>1920</width>' + ROW + '</control>'
            '<control type="group"><left>1572</left><top>20</top><control type="button" id="9207" /></control>'
            '<control type="list" id="5000"><left>72</left><top>180</top><width>1776</width><height>276</height><onup>9305</onup><itemlayout width="1776" height="90" /></control>'
            '<control type="button" id="5003"><left>1700</left><top>500</top><width>148</width><height>60</height></control></control></controls></window>')

    def setUp(self):
        self.root = ET.fromstring(menu.page('Custom_1103_Hub.xml', self.PAGE))
        self.by = {n.get('id'): n for n in self.root.iter('control') if n.get('id')}

    def test_the_page_stands_between_the_menu_and_the_right_edge(self):
        row, small = self.by['5000'], self.by['5003']
        place = lambda n: (menu.SHIFT + menu.number(n, 'left'), menu.SHIFT + menu.number(n, 'left') + menu.number(n, 'width'))
        self.assertEqual(place(row), (160, 1848))
        self.assertEqual(place(small), (1700, 1848))
        self.assertEqual(row.find('itemlayout').get('width'), '1688')

    def test_left_opens_the_menu_and_right_goes_back(self):
        self.assertEqual([n.text for n in self.by['5000'].findall('onleft')], ['9305'])
        self.assertEqual(self.by['5000'].findall('onup'), [])
        self.assertEqual([n.text for n in self.by['9305'].findall('onright')], [menu.PAGE])
        self.assertEqual([n.text for n in self.by['9305'].findall('onclick')], ['SetFocus(%s)' % menu.PAGE])      # the page that is shown: back to it
        self.assertEqual([n.text for n in self.by['9306'].findall('onclick')], ['do 5'])

    def test_up_and_down_pass_over_a_tab_that_is_switched_off(self):
        ways = [(n.get('condition'), n.text) for n in self.by['9301'].findall('ondown')]
        self.assertEqual(ways, [('[on.1]', '9302'), ('[on.3]', '9304'), ('[on.2]', '9303'), (None, '9305')])
        self.assertEqual([n.text for n in self.by['9305'].findall('ondown')], ['9207'])
        self.assertEqual([n.text for n in self.by['9206'].findall('ondown')], ['9306'])

    def test_six_whole_posters_stay_beside_the_open_menu(self):
        step, width = menu.POSTER[1], menu.POSTER[3]
        lefts = [menu.LEFT + menu.AWAY + n * step for n in range(7)]
        self.assertGreater(lefts[0], menu.WIDE)
        self.assertLessEqual(lefts[5] + width, 1920)
        self.assertGreaterEqual(lefts[6], 1920)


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

    def test_a_tab_kept_ready_out_of_sight_does_not_count_as_shown(self):
        warm = '!String.IsEmpty(Window(Home).Property(Portrait.Warm))'
        self.assertEqual(arrows.shown_tab('[tab | [%s + other]] + [%s]' % (warm, warm)), '[tab | [false + other]] + [false]')
        with self.assertRaises(RuntimeError):
            arrows.shown_tab('String.IsEqual(Window(Home).Property(Portrait.Warm),1)')


def table(kind, body):
    section = bytes([kind, 0xB0 | len(body) + 4 >> 8, len(body) + 4 & 0xFF]) + body
    return section + live_steady.crc(section).to_bytes(4, 'big')


def piece(table_pid, tracks, packets=3):
    """A small MPEG-TS piece: its tables and a few packets of each track. tracks: [(number, type)]."""
    pat = table(0, bytes([0, 1, 0xC1, 0, 0, 0, 1, 0xE0 | table_pid >> 8, table_pid & 0xFF]))
    clock = tracks[0][0]
    words = b''.join(bytes([code, 0xE0 | pid >> 8, pid & 0xFF, 0xF0, 0]) for pid, code in tracks)
    pmt = table(2, bytes([0, 1, 0xC1, 0, 0, 0xE0 | clock >> 8, clock & 0xFF, 0xF0, 0]) + words)
    data = b''.join(live_steady.packets(pat, 0) + live_steady.packets(pmt, table_pid))
    for n in range(packets):
        for pid, _ in tracks:
            data += bytes([0x47, pid >> 8, pid & 0xFF, 0x10 | n]) + bytes([n]) * 184
    return data


class SteadyLive(unittest.TestCase):
    """BOTH-6: an ad that comes as new tracks goes on as the show."""
    SHOW = piece(4096, [(256, 0x1B), (257, 0x0F)])

    def through(self, channel, data, step=1000):
        changer = channel.changer(data)
        return b''.join(changer.feed(data[at:at + step]) for at in range(0, len(data), step)) if changer else data

    def carried(self, data):
        found = live_steady.read_layout(data)
        pids = [live_steady.pid_of(data, at) for at in range(0, len(data), 188)]
        return [t[:2] for t in found.tracks], {p: pids.count(p) for p in set(pids) if p not in (0, found.table_pid)}

    def test_it_hears_when_kodi_gives_up_on_a_channel(self):
        class Kodi:
            closed = []
            executebuiltin = closed.append
            Player = type('Player', (), {'busy': False, 'isPlaying': lambda self: self.busy})
        live_steady.listen(Kodi)
        self.assertFalse(live_steady.gave_up(Kodi))
        live_steady.EAR.onPlayBackStopped()
        self.assertTrue(live_steady.gave_up(Kodi))
        self.assertEqual(Kodi.closed, ['Dialog.Close(okdialog,true)'])
        live_steady.listen(Kodi)            # the next source starts with a clean slate
        self.assertFalse(live_steady.gave_up(Kodi))
        Kodi.Player.busy = True             # another video ends because this one starts
        live_steady.listen(Kodi)
        live_steady.EAR.onPlayBackStopped()
        self.assertFalse(live_steady.gave_up(Kodi))

    def test_the_show_and_an_ad_on_its_own_tracks_are_left_alone(self):
        channel = live_steady.Channel()
        for data in (self.SHOW, self.SHOW, piece(4096, [(256, 0x1B), (257, 0x0F)], 5), b'ID3 raw sound', b'\0\0\0 ftypiso5'):
            self.assertIsNone(channel.changer(data))

    def test_an_ad_gets_the_shows_numbers_and_the_show_goes_on_after_it(self):
        channel = live_steady.Channel()
        channel.changer(self.SHOW)
        for ad in (piece(4200, [(512, 0x1B), (513, 0x0F)]), piece(4200, [(513, 0x0F), (512, 0x1B)]), piece(4200, [(257, 0x1B), (256, 0x0F)])):
            self.assertEqual(self.carried(self.through(channel, ad)), ([(256, 0x1B), (257, 0x0F)], {256: 3, 257: 3}))
        self.assertIsNone(channel.changer(self.SHOW))

    def test_a_second_sound_and_notes_are_left_out(self):
        channel = live_steady.Channel()
        channel.changer(self.SHOW)
        ad = piece(4200, [(512, 0x1B), (513, 0x0F), (514, 0x0F), (515, 0x15), (516, 0x86)])
        self.assertEqual(self.carried(self.through(channel, ad)), ([(256, 0x1B), (257, 0x0F)], {256: 3, 257: 3}))

    def test_a_playlist_of_only_the_picture_stays_that(self):
        channel = live_steady.Channel(only=True)
        channel.changer(piece(4096, [(256, 0x1B)]))
        self.assertEqual(self.carried(self.through(channel, piece(4200, [(512, 0x1B), (513, 0x0F)]))), ([(256, 0x1B)], {256: 3}))

    def test_another_kind_of_sound_is_announced(self):
        channel = live_steady.Channel()
        channel.changer(self.SHOW)
        out = self.through(channel, piece(4200, [(512, 0x1B), (513, 0x81)]))
        self.assertEqual(self.carried(out)[0], [(256, 0x1B), (257, 0x81)])
        found = live_steady.read_layout(out)
        self.assertEqual(live_steady.crc(found.table), 0)             # a table Kodi will believe

    def test_the_relay(self):
        import http.server
        import threading
        import urllib.request
        ad, asked = piece(4200, [(512, 0x1B), (513, 0x0F)]), []
        files = {'/c.m3u8': b'#EXTM3U\n#EXTINF:2,\na.ts?k=1\n#EXT-X-DISCONTINUITY\n#EXTINF:2,\nb.ts\n#EXT-X-KEY:METHOD=AES-128,URI="k.key"\n#EXTINF:2,\nlocked.ts\n',
                 '/a.ts?k=1': self.SHOW, '/b.ts': ad}

        class Origin(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                asked.append((self.path, self.headers.get('Referer')))
                data = files.get(self.path)
                self.send_response(200 if data else 403)
                self.send_header('Content-Length', str(len(data or b'')))
                self.end_headers()
                self.wfile.write(data or b'')
        origin = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Origin)
        threading.Thread(target=origin.serve_forever, daemon=True).start()
        relay = live_steady.Relay()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            home = 'http://127.0.0.1:%d' % origin.server_port
            first = '%s/open.m3u8?n=1&u=%s/c.m3u8' % (relay.base, home.replace(':', '%3A').replace('/', '%2F'))
            read = lambda url, **headers: opener.open(urllib.request.Request(url, headers=headers), timeout=5).read()
            text = read(first, Referer='https://show.test/').decode()
            pieces = [l for l in text.splitlines() if l.startswith('http')]
            self.assertEqual(pieces[2], home + '/locked.ts')                                    # locked: Kodi has the key
            self.assertIn('URI="%s/k.key"' % home, text)
            self.assertEqual(read(pieces[0]), self.SHOW)
            self.assertEqual(self.carried(read(pieces[1]))[1], {256: 3, 257: 3})
            self.assertEqual({who for _, who in asked}, {'https://show.test/'})                 # Kodi says it only once
            self.assertEqual(read(first).decode(), text)                                        # read again: the same addresses
            files.pop('/b.ts')
            class Stay(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, *args):
                    return None
            with self.assertRaises(urllib.error.HTTPError) as error:                            # refused: Kodi goes to the channel itself
                urllib.request.build_opener(urllib.request.ProxyHandler({}), Stay()).open('%s/open.m3u8?n=1&u=%s%%2Fgone.m3u8' % (relay.base, home), timeout=5)
            self.assertEqual((error.exception.code, error.exception.headers['Location']), (302, home + '/gone.m3u8'))
            self.assertEqual(read('%s/open.m3u8?n=1&u=%s%%2Fa.ts%%3Fk%%3D1' % (relay.base, home)), self.SHOW)   # not a playlist: the same
            for wrong, code in ((pieces[1], 403), (relay.base[:-1] + 'x/1.ts', 404), (relay.base + '/open.m3u8?n=1&u=%2Fetc%2Fpasswd', 404)):
                with self.assertRaises(urllib.error.HTTPError) as error:
                    read(wrong)
                self.assertEqual(error.exception.code, code)
        finally:
            relay.close()
            origin.shutdown()
            origin.server_close()

    def test_only_playlists_go_through_it(self):
        class Window:
            def getProperty(self, name):
                return 'http://127.0.0.1:5/key'
        ask = lambda address: live_steady.through(address, Window())
        self.assertIn('/open.m3u8?n=', ask('https://a.test/x.m3u8?t=1'))
        self.assertTrue(ask('https://a.test/x.m3u8|Referer=b').endswith('|Referer=b'))
        live = lambda address: live_steady.through(address, Window(), live=True)
        self.assertIn('/open.m3u8?n=', live('https://short.test/USBD7'))
        for other in ('', 'plugin://x/', 'https://a.test/x.mpd', '/storage/x.ts', 'http://127.0.0.1:9/a'):
            self.assertEqual(live(other), '')
        for other in ('', 'https://a.test/film.mkv', 'http://127.0.0.1:9/live/x.m3u8', 'plugin://x/?u=y.m3u8'):
            self.assertEqual(ask(other), '')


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


class HiddenLists(unittest.TestCase):
    def test_the_lists_behind_the_big_picture_cannot_be_selected(self):
        one = '<control type="list" id="%s"><width>1</width></control>'
        root = ET.fromstring('<window><controls>%s</controls></window>' % ''.join(one % i for i in (4000, 14000, 24000)))
        tv_ui.not_a_place(root)
        self.assertEqual([n.findtext('enable') for n in root.iter('control')], ['false'] * 3)
        with self.assertRaises(ValueError):
            tv_ui.not_a_place(ET.fromstring('<window><controls>%s</controls></window>' % (one % 4000)))

    def test_a_row_in_a_group_of_its_own_gets_the_outline(self):
        row = '<%s width="1740" height="112"><control type="group"><control type="image"><width>1740</width><height>112</height><texture colordiffuse="%s">white.png</texture></control></control></%s>'
        page = ET.fromstring(tv_ui.outlines('<window><controls><control type="list" id="50"><width>1740</width>%s%s</control></controls></window>' % (
            row % ('itemlayout', 'FF1C1C1E', 'itemlayout'), row % ('focusedlayout', 'FF2C2C2E', 'focusedlayout'))))
        self.assertIn('Control.HasFocus(50)', [v.text for v in page.find('.//focusedlayout').iter('visible')])


class Quit(unittest.TestCase):
    def test_a_helper_thread_ends_when_kodi_closes(self):
        import queue
        import types
        space, closing = {}, []
        exec(tv_payload.NEXT, space)
        jobs = queue.Queue()
        jobs.put('one')
        monitor = types.SimpleNamespace(abortRequested=lambda: bool(closing))
        with mock.patch.dict(sys.modules, xbmc=types.SimpleNamespace(Monitor=lambda: monitor)):
            self.assertEqual(space['next_job'](jobs), 'one')
            closing.append(1)
            with self.assertRaises(SystemExit):
                space['next_job'](jobs, .01)


class SignIn(unittest.TestCase):
    """The picture to scan, and Google's sign-in for TVs with an answer made up here."""
    def setUp(self):
        sys.path.insert(0, str(ROOT / 'migration/tv/signin'))
        self.addCleanup(sys.path.remove, str(ROOT / 'migration/tv/signin'))

    def test_the_picture_is_a_png_with_a_white_edge(self):
        import struct
        import zlib
        import tv_code
        data = tv_code.png([[True, False], [False, True]], edge=4, dot=2)
        self.assertEqual(struct.unpack('>II', data[16:24]), (20, 20))
        size = struct.unpack('>I', data[33:37])[0]
        lines = zlib.decompress(data[41:41 + size])
        rows = [lines[n * 21 + 1:(n + 1) * 21] for n in range(20)]
        self.assertEqual(set(rows[0]) | set(rows[7]) | set(rows[19]), {255})
        self.assertEqual(rows[8], b'\xff' * 8 + b'\0\0\xff\xff' + b'\xff' * 8)

    def google(self):
        import base64, hashlib, secrets, time
        space = dict(time=time, secrets=secrets, SESSIONS={}, SCOPE='drive.file', TOKEN='token', ConfigError=RuntimeError, config=lambda: None, log=lambda text: None, _post=None,
                     b64url=lambda raw: base64.urlsafe_b64encode(raw).decode(), fingerprint=lambda text: hashlib.sha256(text.encode()).hexdigest()[:32], load_state=lambda path: {}, save_state=self.saved.append)
        space['save_state'] = lambda state, path: self.saved.append(state)
        exec((ROOT / 'migration/tv/signin/google_code.py').read_text(encoding='utf-8'), space)
        return space

    def test_google_gives_a_code_and_waits_for_it(self):
        self.saved = []
        google, clock, asked = self.google(), [100.0], []
        answers = [(200, {'device_code': 'D', 'user_code': 'ABCD-EFGH', 'verification_url': 'https://www.google.com/device', 'expires_in': 1800, 'interval': 5}),
                   (428, {'error': 'authorization_pending'}), (403, {'error': 'slow_down'}), (200, {'access_token': 'a', 'refresh_token': 'r', 'expires_in': 3599})]

        def post(url, fields):
            asked.append((url, fields))
            return answers[len(asked) - 1]
        now = lambda: clock[0]
        info = google['create_pin'](cfg=('id', 'secret'), now=now, post=post)
        self.assertEqual((info['user_code'], info['url']), ('ABCD-EFGH', 'https://www.google.com/device'))
        look = lambda: google['fetch'](info, cfg=('id', 'secret'), now=now, post=post)
        self.assertEqual(look(), {})
        self.assertEqual(len(asked), 1)        # not before Google's own pause is over
        for wait in (5, 5):
            clock[0] += wait
            self.assertEqual(look(), {})
        clock[0] += 5
        self.assertEqual(look(), {})
        self.assertEqual(len(asked), 3)        # "slow down" made the pause longer
        clock[0] += 5
        self.assertEqual(look()['refresh_token'], 'r')
        self.assertEqual(len(self.saved), 1)
        self.assertRaises(RuntimeError, look)

    def test_google_says_no(self):
        self.saved = []
        google = self.google()
        self.assertRaises(RuntimeError, google['create_pin'])      # no client in this version
        info = google['create_pin'](cfg=('id', 'secret'), now=lambda: 0, post=lambda url, fields: (200, {'device_code': 'D', 'user_code': 'X'}))
        self.assertRaises(RuntimeError, google['fetch'], info, ('id', 'secret'), lambda url, fields: (403, {'error': 'access_denied'}), lambda: 9)


class RoomForLabels(unittest.TestCase):
    def test_more_labels_than_the_step_before_and_all_different(self):
        import types
        asked = []
        kodi = types.SimpleNamespace(executeJSONRPC=lambda text: asked.extend(json.loads(text)['params']['labels']))
        tv_room.make(kodi, lambda text: None)
        self.assertGreater(len(asked), 8192)
        self.assertEqual(len(asked), len(set(asked)))


class QuitOnAndroid(unittest.TestCase):
    def test_the_program_is_ended_only_when_kodi_itself_quits(self):
        import types
        started, ended = [], []
        kodi = types.SimpleNamespace(Monitor=object, getCondVisibility=lambda what: False)
        self.assertIsNone(tv_quit.watch(kodi, print))                   # not Android: Kodi ends by itself
        watcher = tv_quit.watch(kodi, lambda text: None, lambda: started.append(1))
        watcher.onNotification('xbmc', 'Addon.OnDisabled', '')
        self.assertEqual(started, [])
        watcher.onNotification('xbmc', 'System.OnQuit', '')
        watcher.onNotification('xbmc', 'System.OnQuit', '')
        self.assertEqual(started, [1])
        tv_quit.end(lambda text: None, 3, ended.append, ended.append)
        self.assertEqual(ended, [3, 0])

    def quit(self, alive, shown, place):
        result, clock = {}, iter(range(10000))
        with mock.patch.object(tv_rig.time, 'monotonic', lambda: next(clock)), mock.patch.object(tv_rig.time, 'sleep'), mock.patch.object(tv_rig, 'on_screen', side_effect=shown), \
                mock.patch.object(tv_rig.rig, 'alive', side_effect=alive), mock.patch.object(tv_rig.rig, 'start'), mock.patch.object(tv_rig.tv_walk, 'builtins'), \
                mock.patch.object(tv_rig.tv_walk, 'place', return_value=place):
            return tv_rig.leave(result), result

    def test_a_program_that_goes_on_without_a_window_is_a_failure(self):
        home = tv_walk.Place('Home.xml', '4001', '')
        wrong, result = self.quit(iter(lambda: True, None), [True] + [False] * 50, home)
        self.assertIn('still running', wrong[0])
        wrong, result = self.quit([True, False], [True, False, False], home)
        self.assertEqual(wrong, [])
        self.assertLess(result['quit_seconds'], result['ended_seconds'])
        self.assertTrue(self.quit([False], [False], home)[0])


class TvApp(unittest.TestCase):
    def test_the_app_for_people_has_no_probe_and_one_processor(self):
        good = ['AndroidManifest.xml', 'lib/armeabi-v7a/libkodi.so', 'assets/windows-manifest.json', 'assets/addons/skin.arctic.fuse.3/1080i/Home.xml']
        with tempfile.TemporaryDirectory() as folder:
            for extra, count in (([], 0), (['assets/addons/%s/addon.xml' % tv_rig.rig.PROBE], 1), (['lib/x86/libkodi.so'], 1)):
                path = Path(folder) / 'app.apk'
                with tv_package.zipfile.ZipFile(path, 'w') as app:
                    for name in good + extra:
                        app.writestr(name, b'')
                self.assertEqual(len(tv_package.check(path, 'armeabi-v7a')), count, extra)


class LooseArrow(unittest.TestCase):
    def test_a_back_arrow_lying_loose_on_the_page_goes_with_every_way_to_it(self):
        page = ('<window><controls><control type="image"><left>87</left><top>55</top><width>88</width><texture>x/chevron-left.png</texture></control>'
                '<control type="button" id="9001"><left>72</left><top>40</top><width>118</width></control><control type="label"><left>72</left><top>170</top></control>'
                '<control type="button" id="9003"><left>1488</left><top>40</top><onleft>9001</onleft></control></controls></window>')
        self.assertEqual([(n.get('type'), n.findtext('onleft')) for n in ET.fromstring(tv_ui.loose_back(page)).iter('control')], [('label', None), ('button', None)])


class AppleTV(unittest.TestCase):
    def keys(self, path, kind, name):
        return {(window.tag, key.get('id') or key.tag): key.text for window in ET.parse(path).getroot() for part in window.findall(kind) for key in part
                if name is None or part.get('name') == name}

    def test_the_siri_remote_does_what_every_remote_does(self):
        siri = self.keys(ROOT / 'migration/tv/apple/siri.xml', 'customcontroller', 'SiriRemote')
        remote = self.keys(ROOT / 'migration/tv/keymaps/remote.xml', 'keyboard', None)
        for (window, key), action in remote.items():
            if key == 'backspace' and window != 'VirtualKeyboard':       # Back is Back there already
                self.assertEqual(siri[window, '6'], action, window)
            if key in ('up', 'down'):
                self.assertEqual(siri[window, {'up': '1', 'down': '2'}[key]], action)

    def test_the_ready_made_files_are_complete(self):
        ready = ROOT / 'migration/tv/apple/ready'
        names = {n.get('name') for n in ET.parse(ready / 'script-skinviewtypes-includes.xml').getroot()}
        self.assertNotIn('Exp_ViewTypes_RebuildPending', names)
        names = {n.get('name') for n in ET.parse(ready / 'script-skinvariables-generator-includes-.xml').getroot()}
        self.assertIn('skinvariables-homewidgets-standard', names)

    def test_another_systems_program_stops_it(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder).resolve()
            (app / 'x.so').write_bytes(b'\x7fELF' + b'0' * 20)
            with self.assertRaises(ValueError):
                tv_apple.strip(app)
            (app / 'x.so').write_text('text')
            self.assertEqual(tv_apple.strip(app), 0)


if __name__ == '__main__':
    unittest.main()
