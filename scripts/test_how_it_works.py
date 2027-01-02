"""Settings > How it works (DEC-076, boards K1-K4): the words fit, the pages are routable and the clicks do what the mockups say."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path[:0] = [str(BOOT / 'resources/lib'), str(BOOT), str(ROOT / 'scripts')]
import how_it_works_rows as hw


class Words(unittest.TestCase):
    def test_every_row_has_a_page_and_none_is_coming_later(self):
        keys = [r[0] for r in hw.ROWS]
        self.assertEqual(keys[-1], 'sports')
        self.assertEqual(hw.COMING_LATER, ())
        for k in keys:
            self.assertIn(k, hw.PAGES, k)

    def test_text_fits_the_page(self):
        # one line of the row's second line is about 40 characters; a step title about 32; step text wraps to three lines (126)
        for key, name, sub, icon, tint in hw.ROWS:
            self.assertLessEqual(len(sub), 38, sub)
        bodies = []
        for page in hw.PAGES.values():
            for body in (page['variants'].values() if 'variants' in page else [page]):
                bodies.append(body)
        for body in bodies:
            self.assertLessEqual(len(body['steps']), hw.MAX_STEPS)
            self.assertLessEqual(len(body['lead']), 130, body['lead'])
            for title, text in body['steps']:
                self.assertLessEqual(len(title), 32, title)
                self.assertLessEqual(len(text), 126, text)

    def test_watching_switch_flips_the_steps(self):
        a, b = hw.properties('watching', 'stream'), hw.properties('watching', 'without')
        self.assertEqual(a['switch'], 'true')
        self.assertIn('Stream', a['step.2.title'])
        self.assertIn('Elementum', b['step.2.title'])
        self.assertNotEqual(a['lead'], b['lead'])
        self.assertEqual(hw.properties('downloading')['switch'], '')

    def test_downloading_has_the_five_approved_steps(self):
        p = hw.properties('downloading')
        self.assertEqual(p['steps'], '5')
        self.assertEqual([p['step.%d.title' % n] for n in range(1, 6)],
                         ['Pick a source', 'AllDebrid fetches it', 'Uploaded to Google Drive', 'Prepared for Kodi and AirPlay', 'Ready in Library'])

    def test_unused_step_slots_are_empty_so_they_are_hidden(self):
        p = hw.properties('tv')
        self.assertEqual(p['step.5.title'], '')
        self.assertEqual(hw.list_properties()['sec.8.name'], '')
        self.assertEqual(hw.list_properties()['rows'], '7')
        self.assertEqual(hw.properties('sports')['steps'], '5')

    def test_claims_that_must_stay_true(self):
        text = repr(hw.PAGES)
        # Umbrella is optional and live-only; alerts never download (docs/HOW-IT-WORKS.md, anticipated.py, episode_watch.py)
        self.assertIn('no AI Upscale', text)
        self.assertIn('never downloads anything', text)
        self.assertIn('still being tested on the phone', hw.PAGES['sports']['lead'])   # Sports is not device-confirmed (docs/archive/SPORTS-HANDOFF.md)


class Skin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import portrait
        import settings_page
        cls.xml = settings_page.how_steps_page(portrait)
        cls.files = settings_page.files(portrait, lambda name: b'<window></window>')

    def test_steps_window_is_well_formed_and_has_the_controls(self):
        ET.fromstring(self.xml.split('?>', 1)[1])
        for control in ('9001', '9020', '9021', '9310', '9300'):
            self.assertIn('id="%s"' % control, self.xml)
        for n in range(1, hw.MAX_STEPS + 1):
            self.assertIn('Window().Property(step.%d.title)' % n, self.xml)
            self.assertIn('Window().Property(step.%d.text)' % n, self.xml)
        self.assertIn('wrapmultiline', self.xml)

    def test_the_window_ships_and_settings_has_the_row(self):
        self.assertTrue(any(k.endswith('IOSHowSteps.xml') for k in self.files))
        import reimagined_settings, settings_page   # the row lives on the Reimagined settings page (Version 1.1)
        self.assertEqual(reimagined_settings.label('how'), 'How it works')
        self.assertIn('how', [key for _, keys in reimagined_settings.rows('phone') for key in keys])
        self.assertIn('how_it_works_page', settings_page.REIMAGINED_ACTION['how'])
        ids = [r[0] for group in settings_page.ROOT for r in group]
        self.assertEqual(len(ids), len(set(ids)))

    def test_the_script_is_routable(self):
        self.assertIn("'how_it_works_page'", (BOOT / 'default.py').read_text())


class FakeDialog:
    instances = []
    script = []

    def __init__(self, xml, path, skin, res):
        self.xml, self.props, self.closed = xml, {}, False
        FakeDialog.instances.append(self)

    def setProperty(self, k, v):
        self.props[k] = v

    def close(self):
        self.closed = True

    def doModal(self):
        self.onInit()
        for control in list(FakeDialog.script.pop(0) if FakeDialog.script else []):
            self.onClick(control)
        self.close()


class Clicks(unittest.TestCase):
    def setUp(self):
        FakeDialog.instances, FakeDialog.script = [], []
        spec = importlib.util.spec_from_file_location('how_it_works_page', BOOT / 'how_it_works_page.py')
        self.page = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.page)
        self.gui = types.SimpleNamespace(WindowXMLDialog=FakeDialog)

    def test_list_opens_a_page_per_row(self):
        # list: tap Watching (row 1) then Sports (row 7); inside Watching: switch to Without, then close
        FakeDialog.script = [[9601, 9607], [9021, 9001], []]
        self.page.show_list(self.gui)
        windows = [d.xml for d in FakeDialog.instances]
        self.assertEqual(windows, ['IOSSection.xml', 'IOSHowSteps.xml', 'IOSHowSteps.xml'])
        rows, steps, sports = FakeDialog.instances
        self.assertEqual(sports.props['title'], 'Sports')
        self.assertEqual(rows.props['rows'], '7')
        self.assertEqual(steps.props['variant'], 'without')
        self.assertIn('Elementum', steps.props['step.2.title'])

    def test_a_key_opens_its_page_directly(self):
        FakeDialog.script = [[]]
        self.page.show_steps(self.gui, 'downloading')
        self.assertEqual(FakeDialog.instances[0].props['title'], 'Downloading')


if __name__ == '__main__':
    unittest.main()
