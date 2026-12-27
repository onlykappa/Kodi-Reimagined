"""The Premiumize cloud page layouts (phone: settings_page, Windows: migration/windows/ui/premiumizecloudpage.py) carry the window contract of premiumize_cloud_page.py."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import portrait  # noqa: E402
import settings_page  # noqa: E402

spec = importlib.util.spec_from_file_location('win_premiumizecloudpage', ROOT / 'migration/windows/ui/premiumizecloudpage.py')
win = importlib.util.module_from_spec(spec)
spec.loader.exec_module(win)

PROPS = ['card.name', 'card.line', 'card.until'] + ['row.%d.%s' % (n, k) for n in range(1, 5) for k in ('name', 'sub', 'value', 'kind', 'on', 'tint', 'icon')]


class Layouts(unittest.TestCase):
    def texts(self):
        return {'phone': settings_page.premiumize_cloud_page(portrait), 'windows': win.page()}

    def test_both_layouts_parse_and_have_the_buttons(self):
        for name, text in self.texts().items():
            root = ET.fromstring(text.split('\n', 2)[2] if text.startswith('<?xml\n') or text.startswith('<?xml') else text)
            buttons = set()
            for c in root.iter('control'):
                if c.get('type') == 'button' and c.get('id'):
                    buttons.add(int(c.get('id')))
            for ident in (9001, 9611, 9612, 9613, 9614):
                self.assertIn(ident, buttons, '%s lacks button %d' % (name, ident))
            self.assertEqual(root.findtext('defaultcontrol'), '9611')

    def test_every_property_is_referenced(self):
        for name, text in self.texts().items():
            for prop in PROPS:
                self.assertIn('Window().Property(%s)' % prop, text, '%s lacks %s' % (name, prop))
            for word in ('toggle_on.png', 'toggle_off.png', 'chevron-right.png', 'FFFF453A', 'FFFF375F', 'Premiumize cloud'):
                self.assertIn(word, text, '%s lacks %s' % (name, word))

    def test_windows_install_writes_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '1080i').mkdir()
            self.assertEqual(win.install(tmp), ['IOSPremiumizeCloud.xml'])
            self.assertEqual((Path(tmp) / '1080i' / 'IOSPremiumizeCloud.xml').read_text(encoding='utf-8'), win.page())
            self.assertEqual(win.install(tmp), [])
        self.assertEqual(win.NAME, 'IOSPremiumizeCloud.xml')

    def test_the_phone_page_is_in_the_portrait_files(self):
        out = settings_page.files(portrait, lambda name: b'<window/>')
        self.assertIn(portrait.FOLDER + '/IOSPremiumizeCloud.xml', out)


if __name__ == '__main__':
    unittest.main()
