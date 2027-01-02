"""Tablets, the size of the upright page: phones, Windows and the build machine must not change at all."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, types, unittest
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import shared_files
sys.path.insert(1, str(shared_files.LIB))
import tablet


class Size(unittest.TestCase):
    def test_the_first_set_up_tells_kodi_the_tablets_page_size_before_its_one_reload(self):
        text = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        pages = text.index("stage('portrait_files');portrait.refresh_if_needed(skin,profile)")
        size = text.index("if portrait.add_resolutions(skin/'addon.xml'):invoke('UpdateLocalAddons')")
        self.assertTrue(pages < size < text.index('def verify_skin():'))      # verify_skin returns, then the set-up reloads once

    def test_phones_stay_phones(self):
        for w, h, pt in ((1206, 2622, 0), (750, 1334, 0), (1080, 2195, 393), (1080, 1776, 360), (1440, 3120, 412)):
            self.assertIsNone(tablet.size(w, h, pt), (w, h))

    def test_tablets_keep_the_phone_s_scale(self):
        for w, h, pt in ((1640, 2360, 820), (1488, 2266, 744), (2048, 2732, 1024), (1200, 1920, 800), (800, 1280, 600)):
            wide, high = tablet.size(w, h, pt)
            self.assertAlmostEqual(wide / pt, 1080 / 402.0, delta=0.01)
            self.assertAlmostEqual(high / wide, h / w, delta=0.002)           # round pictures stay round
            self.assertEqual(tablet.size(h, w, pt), (wide, high))             # whichever way it is held at the start

    def test_only_the_shape_is_known(self):
        self.assertIsNotNone(tablet.size(1536, 2048))
        self.assertIsNone(tablet.size(1080, 2195))
        self.assertIsNone(tablet.size(1080, 1776))

    def test_a_screen_that_says_nothing(self):
        for w, h in (('', ''), (0, 0), (None, 5)):
            self.assertIsNone(tablet.size(w, h))


class Points(unittest.TestCase):
    def test_each_system(self):
        self.assertEqual(tablet.points(1640, False, 'iPad13,16'), 820)
        self.assertEqual(tablet.points(1206, False, 'iPhone17,1'), 0)
        with mock.patch.object(tablet, '_android_density', lambda: 240):
            self.assertEqual(tablet.points(1200, True, 'aarch64'), 800)
        with mock.patch.object(tablet, '_android_density', lambda: None):
            self.assertIsNone(tablet.points(1200, True, 'aarch64'))

    def test_android_s_own_words(self):
        said = lambda text: mock.patch('subprocess.run', return_value=types.SimpleNamespace(stdout=text))
        with said(b'Physical density: 320\nOverride density: 280\n'):
            self.assertEqual(tablet._android_density(), 280)
        with said(b''):
            self.assertIsNone(tablet._android_density())


class Foot(unittest.TestCase):
    def test_an_ipad_without_a_home_button_leaves_20_points_free(self):
        for w, h in ((1488, 2266), (1640, 2360), (1668, 2388), (1668, 2420), (2048, 2732), (2064, 2752)):
            self.assertEqual(tablet.foot(w, h, 'iPad14,1'), 20, (w, h))
            wide, high = tablet.size(w, h, w / 2, 20)
            self.assertAlmostEqual(high / wide, (h / 2 - 20) / (w / 2), delta=0.002)
        for w, h in ((1536, 2048), (1620, 2160), (1668, 2224)):
            self.assertEqual(tablet.foot(w, h, 'iPad12,1'), 0, (w, h))

    def test_everything_else_as_before(self):
        for machine in ('iPhone17,1', 'aarch64', 'x86_64', ''):
            self.assertEqual(tablet.foot(1600, 2560, machine), 0)
        self.assertEqual(tablet.size(1600, 2560, 800), tablet.size(1600, 2560, 800, 0))


class Here(unittest.TestCase):
    def kodi(self, w, h):
        labels = {'System.ScreenWidth': str(w), 'System.ScreenHeight': str(h)}
        return types.SimpleNamespace(getInfoLabel=labels.get, getCondVisibility=lambda _c: False)

    def test_windows_and_the_build_machine(self):
        with mock.patch.dict(sys.modules, {'xbmc': self.kodi(1536, 2048)}), mock.patch.object(tablet.os, 'name', 'nt'):
            self.assertIsNone(tablet.here())
        with mock.patch.dict(sys.modules, {'xbmc': None}), mock.patch.object(tablet, 'os', types.SimpleNamespace(name='posix')):
            self.assertIsNone(tablet.here())

    def test_an_ipad(self):
        fake = types.SimpleNamespace(name='posix', environ={}, uname=lambda: types.SimpleNamespace(machine='iPad14,3'))
        with mock.patch.dict(sys.modules, {'xbmc': self.kodi(1668, 2388)}), mock.patch.object(tablet, 'os', fake):
            self.assertEqual(tablet.here()[0], 2240)


class Across(unittest.TestCase):
    def test_more_posters_side_by_side(self):
        self.assertEqual(tablet.across(1080, 300, 54, 24), 3)
        self.assertEqual(tablet.across(2204, 300, 54, 24), 6)


class Columns(unittest.TestCase):
    PAGE = ('<window><controls><control type="image"><left>0</left><top>0</top><width>1500</width><height>3000</height></control>'
            '<control type="label"><left>54</left><width>1392</width></control></controls></window>')

    def test_a_list_page_stands_in_the_middle_and_its_ground_covers_the_screen(self):
        import xml.etree.ElementTree as ET
        group = ET.fromstring(tablet.centred(self.PAGE, 2200, 3000)).find('controls/control')
        self.assertEqual((group.findtext('left'), group.findtext('width')), ('350', '1500'))
        ground, label = group.findall('control')
        self.assertEqual((ground.findtext('left'), ground.findtext('width')), ('-350', '2200'))
        self.assertEqual((label.findtext('left'), label.findtext('width')), ('54', '1392'))

    def test_which_pages(self):
        files = {n: b'wide' for n in ('portrait/IOSTransfers.xml', 'portrait/Home.xml', 'portrait/Bar.xml', '1080i/VideoOSD.xml', 'extras/a.png')}
        narrow = dict.fromkeys(files, self.PAGE.encode())
        narrow['portrait/Bar.xml'] = self.PAGE.replace('<controls>', '<controls><!-- Portrait.NativeTabBar -->').encode()
        out = tablet.columns(files, narrow, 'portrait', 2200, 3000)
        self.assertEqual([n for n, data in out.items() if data != b'wide'], ['portrait/IOSTransfers.xml'])


class Welcome(unittest.TestCase):
    def tops(self, height):
        import xml.etree.ElementTree as ET
        import onboarding_page
        import portrait
        page = types.SimpleNamespace(**{**vars(portrait), 'HEIGHT': height})
        body = ET.fromstring(onboarding_page.welcome(page).encode()).find('controls')
        return [int(c.findtext('top')) for c in body.findall('control') if 'kodi_k' in (c.findtext('texture') or '') or c.get('type') == 'label']

    def test_the_k_and_the_words_stand_in_the_middle_and_phones_keep_theirs(self):
        """Seen on an iPad Air in Apple's simulator (run 53108626588): they stood in the upper third."""
        self.assertEqual(self.tops(2090), [520, 790, 1040])
        self.assertEqual(self.tops(1920), [520, 790, 1040])      # a phone with a home button
        self.assertEqual(self.tops(3114), [1032, 1302, 1552])    # the same step for all three


if __name__ == '__main__':
    unittest.main()
