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


PAGE = ('<window><controls><!--marker--><control type="group"><left>0</left><top>0</top><width>1920</width><height>1080</height>'
        '<control type="grouplist" id="9"><left>0</left><top>120</top><width>1920</width><height>960</height></control>'
        '<control type="scrollbar" id="10"><left>1902</left><top>130</top><width>10</width><height>940</height></control>'
        '<control type="group"><left>400</left><top>300</top><width>800</width><height>500</height>'
        '<control type="list" id="11"><left>0</left><top>0</top><width>800</width><height>780</height></control></control>'
        '</control></controls></window>')


class FillPages(unittest.TestCase):
    def test_bottom_anchored_groups_lists_and_scrollbars_are_pinned_and_nothing_else(self):
        text, count = screenshape.pin_page(PAGE)
        self.assertEqual(count, 3)
        self.assertIn('<top>120</top><width>1920</width><bottom>0</bottom>', text)
        self.assertIn('<top>130</top><width>10</width><bottom>10</bottom>', text)
        self.assertIn('<width>1920</width><bottom>0</bottom>', text)
        self.assertIn('<height>500</height>', text)          # a card placed in the middle keeps its size
        self.assertIn('<height>780</height>', text)          # ... and so does what is inside it
        self.assertIn('<!--marker-->', text)

    def test_a_group_with_no_size_passes_the_bottom_on_to_what_it_holds(self):
        page = ('<controls><control type="group"><left>0</left><top>0</top><width>1920</width><height>1080</height>'
                '<control type="group"><visible>x</visible><control type="panel" id="1"><left>0</left><top>308</top><width>9</width><height>768</height></control></control>'
                '</control></controls>')
        text, count = screenshape.pin_page(page)
        self.assertEqual(count, 2)
        self.assertIn('<top>308</top><width>9</width><bottom>4</bottom>', text)

    def test_a_card_centred_on_the_1080_canvas_stays_centred_on_a_taller_one(self):
        page = ('<controls><control type="group"><left>0</left><top>0</top><width>1920</width><height>1080</height>'
                '<control type="group"><left>600</left><top>270</top><width>720</width><height>540</height><control type="label"><top>0</top><height>40</height></control></control>'
                '<control type="group"><left>0</left><top>700</top><width>1920</width><height>380</height></control>'
                '</control></controls>')
        text, count = screenshape.pin_page(page)
        self.assertIn('<left>600</left><centertop>50%</centertop><width>720</width><height>540</height>', text)
        self.assertIn('<top>0</top><height>40</height>', text)           # what is inside the card keeps its place
        self.assertIn('<top>700</top><width>1920</width><bottom>0</bottom>', text)   # a bottom strip is pinned, not centred
        self.assertEqual(screenshape.pin_page(text)[1], 0)

    def test_second_run_changes_nothing(self):
        once, _ = screenshape.pin_page(PAGE)
        self.assertEqual(screenshape.pin_page(once), (once, 0))

    def test_centred_controls_are_left_alone(self):
        keep = '<controls><control type="group"><centertop>50%</centertop><top>0</top><width>9</width><height>1080</height></control></controls>'
        self.assertEqual(screenshape.pin_page(keep), (keep, 0))

    def test_wired_into_the_windows_apply(self):
        self.assertIn('fill_pages', (root / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
