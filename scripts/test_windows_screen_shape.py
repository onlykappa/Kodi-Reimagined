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




FULL = '<control type="image"><left>0</left><top>0</top><width>1920</width><height>1080</height><texture>white.png</texture></control>'


class FillHeight(unittest.TestCase):
    def skin(self, files):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        Path(folder.name, '1080i').mkdir()
        for name, text in files.items():
            Path(folder.name, '1080i', name).write_text(text, encoding='utf-8', newline='')
        return folder.name

    def test_a_full_canvas_image_is_pinned_to_the_bottom_instead_of_1080_tall(self):
        skin = self.skin({'A.xml': '<window>' + FULL + '</window>'})
        self.assertEqual(screenshape.fill_height(skin), ['A.xml'])
        text = Path(skin, '1080i', 'A.xml').read_text(encoding='utf-8')
        self.assertIn('<top>0</top><width>1920</width><bottom>0</bottom>', text)
        self.assertNotIn('<height>1080</height>', text)

    def test_second_run_changes_nothing_and_crlf_is_kept(self):
        skin = self.skin({'A.xml': '<window>\r\n' + FULL + '\r\n</window>\r\n'})
        screenshape.fill_height(skin)
        once = Path(skin, '1080i', 'A.xml').read_bytes()
        self.assertEqual(screenshape.fill_height(skin), [])
        self.assertEqual(Path(skin, '1080i', 'A.xml').read_bytes(), once)
        self.assertEqual(once.count(b'\r\n'), 3)

    def test_groups_and_offset_or_smaller_images_are_left_alone(self):
        keep = ('<control type="group"><left>0</left><top>0</top><width>1920</width><height>1080</height></control>'
                '<control type="image"><left>0</left><top>120</top><width>1920</width><height>1080</height></control>'
                '<control type="image"><left>0</left><top>0</top><width>1920</width><height>440</height></control>')
        skin = self.skin({'B.xml': keep})
        self.assertEqual(screenshape.fill_height(skin), [])
        self.assertEqual(Path(skin, '1080i', 'B.xml').read_text(encoding='utf-8'), keep)


if __name__ == '__main__':
    unittest.main()
