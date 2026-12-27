"""The mouse wheel keeps its place: a page's default control is an off-screen anchor that sends focus lost later to the page's column."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('windows_wheel', ROOT / 'migration/windows/ui/wheel.py')
wheel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wheel)

PAGE = '<window><defaultcontrol%s>%s</defaultcontrol><controls><control type="button" id="1" /></controls></window>'


def actions(root):
    button = [c for c in root.iter('control') if c.get('id') == str(wheel.ANCHOR)][0]
    return [(a.get('condition'), a.text) for a in button.findall('onfocus')]


class Anchor(unittest.TestCase):
    def test_home_opens_on_the_home_pill_and_later_focus_goes_to_the_shown_column(self):
        root = ET.fromstring(wheel.place(PAGE % ('', '101'), 'Home.xml'))
        self.assertEqual(root.findtext('defaultcontrol'), str(wheel.ANCHOR))
        acts = actions(root)
        first = [t for c, t in acts if c.startswith('String.IsEmpty')]
        later = [t for c, t in acts if c.startswith('!String.IsEmpty')]
        self.assertIn('SetFocus(101)', first)
        self.assertTrue(any(t.startswith('SetProperty(KodiWindows.Opened,1,home)') for t in first))
        self.assertEqual(sorted(later), ['SetFocus(101)', 'SetFocus(9000)', 'SetFocus(9010)', 'SetFocus(9020)'])
        self.assertIsNone(root.find('onunload'))            # Home keeps its mark: it reopens on its saved focus

    def test_show_page_keeps_its_own_opening_focus_and_clears_the_mark_on_close(self):
        root = ET.fromstring(wheel.place(PAGE % (' always="true"', '50'), 'MyVideoNav.xml'))
        self.assertEqual(root.find('defaultcontrol').get('always'), 'true')
        acts = actions(root)
        self.assertIn('SetFocus(50)', [t for c, t in acts if c.startswith('String.IsEmpty')])
        self.assertIn('SetFocus(9900)', [t for c, t in acts if 'Control.IsVisible(9900)' in c and not c.startswith('!String.IsEmpty(Window(videos).Property(KodiWindows.Opened)) + ![')])
        self.assertEqual(root.findtext('onunload'), 'ClearProperty(KodiWindows.Opened,videos)')

    def test_live_goes_to_its_page_column(self):
        root = ET.fromstring(wheel.place(PAGE % (' always="true"', '9001'), 'IOSLive.xml'))
        self.assertIn('SetFocus(9300)', [t for c, t in actions(root)])
        self.assertIn('SetFocus(9001)', [t for c, t in actions(root)])

    def test_the_anchor_is_off_screen_and_every_key_leaves_it(self):
        root = ET.fromstring(wheel.place(PAGE % ('', '101'), 'Home.xml'))
        button = [c for c in root.iter('control') if c.get('id') == str(wheel.ANCHOR)][0]
        self.assertLess(int(button.findtext('left')), 0)
        for tag in ('onup', 'ondown', 'onleft', 'onright'):
            self.assertEqual(button.findtext(tag), '101')

    def test_idempotent_and_other_pages_untouched(self):
        once = wheel.place(PAGE % ('', '101'), 'Home.xml')
        self.assertEqual(wheel.place(once, 'Home.xml'), once)
        self.assertEqual(wheel.place(PAGE % ('', '5'), 'Other.xml'), PAGE % ('', '5'))

    def test_applied_after_the_pages_are_final(self):
        text = (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8')
        self.assertGreater(text.index('wheel.install(skin)'), text.index('liveshell.install(skin)'))
        self.assertGreater(text.index('wheel.install(skin)'), text.index('show.install(skin)'))


if __name__ == '__main__':
    unittest.main()
