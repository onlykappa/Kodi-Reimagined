"""The first-open "Getting Kodi ready" screen (approved mockup docs/design/getting-ready-mockups.html): stage table, the K texture, the window XML and the Screen helper."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import struct
import sys
import types
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
import xml.dom.minidom
import zlib
from pathlib import Path

sys.dont_write_bytecode = True
LIB = Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'
sys.path.insert(0, str(LIB))
import getting_ready as g  # noqa: E402
import portrait  # noqa: E402


def decode(data):
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    width, height = struct.unpack('>II', data[16:24])
    raw = zlib.decompress(data[data.index(b'IDAT') + 4:data.rindex(b'IEND') - 8])
    stride = width * 4 + 1
    return width, height, [raw[y * stride + 1:(y + 1) * stride] for y in range(height)]


class Stages(unittest.TestCase):
    def test_every_startup_stage_the_service_logs_has_a_status(self):
        service = (LIB.parents[1] / 'service.py').read_text()
        import re
        used = set(re.findall(r"stage\('([a-z_]+)'\)", service)) | {'generation_verified'}
        for name in used - {'complete'}:
            self.assertIn(name, g.STAGES, name)

    def test_progress_only_moves_forward_and_unknown_stages_keep_the_place(self):
        pct = 0
        for name in ('prepare', 'navigation', 'initialize', 'await_skin_confirmation', 'skin_preferences', 'phone_menus', 'build_views', 'build_shortcuts', 'generation_verified',
                     'enable_addons', 'complete'):
            new, status = g.progress(name, pct)
            self.assertGreaterEqual(new, pct)
            self.assertTrue(status)
            pct = new
        self.assertEqual(pct, 100)
        self.assertEqual(g.progress('something_new', 42), (42, ''))
        self.assertEqual(g.progress('prepare', 50)[0], 50)

    def test_the_status_words_are_short_enough_for_one_line(self):
        for pct, status in g.STAGES.values():
            self.assertLess(len(status), 30)


class Texture(unittest.TestCase):
    def test_the_k_is_a_transparent_png_with_blue_pixels_and_smooth_edges(self):
        width, height, rows = decode(g.k_png(120, portrait.png))
        self.assertEqual((width, height), (120, round(120 * g.BOX[1] / g.BOX[0])))
        alphas = [row[i * 4 + 3] for row in rows for i in range(width)]
        self.assertEqual(alphas[0], 0)                                 # transparent corner
        self.assertGreater(max(alphas), 250)                           # solid inside
        self.assertTrue(any(0 < a < 255 for a in alphas))              # anti-aliased edge
        solid = sum(1 for a in alphas if a > 250) / len(alphas)
        self.assertTrue(.2 < solid < .5, solid)
        x = int(width * .79) * 4
        blue = rows[int(height * .48)][x:x + 3]     # inside the right-hand diamond
        self.assertGreater(blue[2], blue[0])                           # blue, not white or grey

    def test_it_is_fast_enough_for_a_phone(self):
        import time
        start = time.monotonic()
        g.k_png(240, portrait.png)
        self.assertLess(time.monotonic() - start, 1.5)


class Window(unittest.TestCase):
    def setUp(self):
        self.files = g.files(types.SimpleNamespace(**vars(portrait)))

    def test_the_skin_gets_both_window_copies_and_the_texture(self):
        self.assertEqual(set(self.files), {'portrait/IOSGettingReady.xml', '1080i/IOSGettingReady.xml', 'extras/portrait/kodi_k.png', 'extras/portrait/kodi_glow.png'})
        self.assertEqual(self.files['portrait/IOSGettingReady.xml'], self.files['1080i/IOSGettingReady.xml'])

    def test_the_window_is_valid_and_reads_the_three_properties(self):
        xml_text = self.files['portrait/IOSGettingReady.xml'].decode()
        xml.dom.minidom.parseString(xml_text)
        for key in (g.PCT, g.STATUS, g.LEAD):
            self.assertIn('Window(Home).Property(%s)' % key, xml_text)
        self.assertIn('Getting Kodi ready', xml_text)
        self.assertIn('Stay in Kodi', xml_text)
        self.assertEqual(xml_text.count('Integer.IsGreater'), 100)       # one thin line made of 100 slices, nothing else
        self.assertIn('kodi_k.png', xml_text)

    def test_portrait_build_registers_it_and_includes_it_in_the_generation_signature(self):
        source = (LIB / 'portrait.py').read_text()
        self.assertIn('getting_ready.files(ns)', source)
        self.assertIn("with_name('getting_ready.py')", source)

    def test_nothing_in_the_window_can_be_dismissed(self):
        text = (LIB.parents[1] / 'service.py').read_text()
        self.assertIn('def onAction(self,action):pass', text)


class FakeHome:
    def __init__(self):
        self.props = {}

    def setProperty(self, key, value):
        self.props[key] = value

    def clearProperty(self, key):
        self.props.pop(key, None)


class ScreenHelper(unittest.TestCase):
    def make(self, opens):
        home = FakeHome()
        gui = types.SimpleNamespace(Window=lambda ident: home)
        xbmc = types.SimpleNamespace(Monitor=lambda: types.SimpleNamespace(waitForAbort=lambda t: True), getCondVisibility=lambda c: True)
        return g.Screen(xbmc, gui, lambda name: opens.append(name) or types.SimpleNamespace(close=lambda: opens.append('closed')), lambda: True), home

    def test_start_sets_the_first_time_words_and_resume_says_where_it_left_off(self):
        screen, home = self.make([])
        screen.start()
        self.assertEqual(home.props[g.LEAD], g.FIRST_LEAD)
        screen2, home2 = self.make([])
        screen2.start(resume=True)
        self.assertEqual(home2.props[g.LEAD], 'Picking up where it left off.')

    def test_stages_update_percent_and_status_and_finish_clears_everything(self):
        opens = []
        screen, home = self.make(opens)
        screen.start()
        screen.set_stage('initialize')
        self.assertEqual((home.props[g.PCT], home.props[g.STATUS]), ('12', 'Setting up add-ons'))
        for _ in range(100):
            screen._creep()
        self.assertEqual(home.props[g.PCT], '41')   # creeps to just before the next stage (42) and no further
        screen.set_stage('await_skin_confirmation')
        self.assertEqual(home.props[g.PCT], '42')
        screen.set_stage('unknown')
        self.assertEqual(home.props[g.PCT], '42')
        screen.window = types.SimpleNamespace(close=lambda: opens.append('closed'))
        screen.finish()
        self.assertEqual(home.props, {})
        self.assertIn('closed', opens)

    def test_the_keeper_asks_for_the_window_by_name_and_does_not_reopen_while_it_shows(self):
        opens, asked = [], []
        home = FakeHome()
        beats = iter([False, False, False, True])
        xbmc = types.SimpleNamespace(Monitor=lambda: types.SimpleNamespace(waitForAbort=lambda t: next(beats)),
                                     getCondVisibility=lambda c: asked.append(c) or True)
        screen = g.Screen(xbmc, types.SimpleNamespace(Window=lambda i: home), lambda name: opens.append(name) or object(), lambda: True)
        screen._keep()
        self.assertEqual(opens, [g.WINDOW])                      # opened once, then seen as showing
        self.assertTrue(all(c == 'Window.IsActive(%s)' % g.WINDOW for c in asked))

    def test_a_window_that_cannot_open_is_logged_not_raised(self):
        logs = []
        home = FakeHome()
        screen = g.Screen(types.SimpleNamespace(Monitor=None), types.SimpleNamespace(Window=lambda i: home), lambda name: 1 / 0, lambda: True, logs.append)
        screen._open()
        self.assertIsNone(screen.window)
        self.assertTrue(any('could not open' in line for line in logs))

    def test_after_finish_the_keeper_can_never_open_the_screen_again(self):
        # Build 1069 fresh-device log: the keeper was mid-loop when finish() ran and opened the screen again; it stayed up under the checklist ("stuck on Getting Kodi ready").
        opens = []
        home = FakeHome()
        screen = g.Screen(types.SimpleNamespace(Monitor=None), types.SimpleNamespace(Window=lambda i: home), lambda name: opens.append(name) or object(), lambda: True)
        screen.finish()
        screen._open()
        self.assertEqual(opens, [])
        self.assertIsNone(screen.window)


class FirstLaunchCover(unittest.TestCase):
    """Owner, build 971: the Getting ready screen was not the first thing seen; Home showed for about 16 s."""

    def setUp(self):
        import portrait
        self.p = portrait

    def test_startup_sets_the_flag_on_a_fresh_install_only_and_draws_the_cover(self):
        xml = self.p.startup_xml().decode()
        self.assertIn('Skin.SetBool(Portrait.FirstCover)', xml)
        self.assertLess(xml.index('Skin.SetBool(Portrait.FirstCover)'), xml.index('Skin.SetBool(Portrait.FuseStartupDone)'))   # the flag first, so the cover stays after Done is set
        self.assertIn('!Skin.HasSetting(Portrait.FuseStartupDone) | Skin.HasSetting(Portrait.FirstCover)', xml)   # an install that already ran never shows it
        self.assertIn('Getting Kodi ready', xml)
        self.assertIn('ReplaceWindow(Home)', xml)   # the ordinary start is unchanged

    def test_home_carries_the_cover_and_it_takes_every_touch(self):
        cover = g.cover(self.p)
        self.assertIn('id="9399"', cover)
        self.assertIn('Preparing the app', cover)   # words before the service has set any
        self.assertIn('This only happens the first time.', cover)

    def test_startup_holds_the_native_tab_bar_back_while_the_cover_is_up(self):
        # owner build 980 photo: the glass tab bar drew over the cover; the Kodi patch shows it only for Portrait.Tab '', movies or tv
        xml = self.p.startup_xml().decode()
        self.assertIn('SetProperty(Portrait.Tab,cover,home)', xml)
        self.assertEqual(g.COVER_TAB, 'cover')
        run = (ROOT / 'migration/bundled-bootstrap/service.py').read_text()
        self.assertIn("ClearProperty(Portrait.Tab,home)", run)
        self.assertIn("SetProperty(Portrait.Tab,cover,home)", run)

    def test_the_dialog_is_unchanged(self):
        self.assertIn('Getting Kodi ready', g.page(self.p))
        self.assertNotIn('9399', g.page(self.p))


if __name__ == '__main__':
    unittest.main()
