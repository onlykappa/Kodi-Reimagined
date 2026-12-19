import sys
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'migration/windows/ui'))
import screenshape  # noqa: E402

BASE = '<addon id="skin.arctic.fuse.3">\n    <extension point="xbmc.gui.skin">\n        ' + screenshape.ANCHOR + '\n        </extension>\n</addon>\n'


class Shapes(unittest.TestCase):
    def skin(self, text=BASE):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        Path(folder.name, 'addon.xml').write_text(text, encoding='utf-8', newline='')
        return folder.name

    def test_adds_16_10_and_3_2_and_keeps_16_9_the_default(self):
        skin = self.skin()
        self.assertEqual(screenshape.install(skin), ['addon.xml'])
        text = Path(skin, 'addon.xml').read_text(encoding='utf-8')
        self.assertIn('<res aspect="16:10" default="false" folder="1080i" width="1920" height="1200" />', text)
        self.assertIn('<res aspect="3:2" default="false" folder="1080i" width="1920" height="1280" />', text)
        self.assertEqual(text.count('default="true"'), 1)
        self.assertIn(screenshape.ANCHOR, text)

    def test_second_run_changes_nothing_and_line_endings_are_kept(self):
        skin = self.skin(BASE.replace('\n', '\r\n'))
        screenshape.install(skin)
        once = Path(skin, 'addon.xml').read_bytes()
        self.assertEqual(screenshape.install(skin), [])
        self.assertEqual(Path(skin, 'addon.xml').read_bytes(), once)
        self.assertNotIn(b'\n', once.replace(b'\r\n', b''))

    def test_refuses_a_skin_without_the_canvas_instead_of_guessing(self):
        with self.assertRaises(ValueError):
            screenshape.install(self.skin('<addon/>'))

    def test_wired_into_the_windows_apply(self):
        self.assertIn('screenshape.py', (root / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
