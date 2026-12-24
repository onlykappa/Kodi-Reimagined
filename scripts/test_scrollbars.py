"""Every list that can be longer than its place has a slim scroll bar (Sir, 2026-12-23)."""
from pathlib import Path
import importlib.util
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('scrollbars', ROOT / 'migration/windows/ui/scrollbars.py')
bars = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bars)


def page(inner):
    return '<?xml version="1.0" encoding="UTF-8"?>\n<window><controls>%s</controls></window>\n' % inner


def rows(ident, left, top, width, size, extra=''):
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width>%s%s<itemlayout width="1" height="90"><control type="label"><left>5</left><top>5</top><width>9</width>'
            '<height>9</height></control></itemlayout></control>' % (ident, left, top, width, size, extra))


class Bars(unittest.TestCase):
    def one(self, inner):
        text, count = bars.add(page(inner))
        root = ET.fromstring(text.encode('utf-8'))
        return count, root, [c for c in root.iter('control') if c.get('type') == 'scrollbar']

    def test_a_settings_list_gets_one_at_the_screen_edge(self):
        count, root, found = self.one(rows(9200, 559, 116, 1295, '<bottom>118</bottom>', '<visible>Player.HasVideo</visible>'))
        self.assertEqual(count, 1)
        bar = found[0]
        self.assertEqual([bar.findtext(n) for n in ('left', 'top', 'width', 'bottom', 'showonepage', 'visible')], ['1902', '116', '10', '118', 'false', 'Player.HasVideo'])
        owner = next(c for c in root.iter('control') if c.get('id') == '9200')
        self.assertEqual(owner.findtext('pagecontrol'), bar.get('id'))

    def test_a_narrow_list_has_it_beside_itself(self):
        self.assertEqual(self.one(rows(20, 90, 290, 850, '<bottom>40</bottom>'))[2][0].findtext('left'), '948')

    def test_the_place_of_the_group_around_it_counts(self):
        inner = '<control type="group"><left>36</left><top>0</top><width>1848</width><bottom>0</bottom>%s</control>' % rows(9300, 0, 200, 1848, '<bottom>0</bottom>')
        bar = self.one(inner)[2][0]
        self.assertEqual((bar.findtext('left'), bar.findtext('bottom')), ('1866', '10'))

    def test_left_alone(self):
        for inner in (rows(1, 0, 0, 900, '<height>132</height>'), rows(1, 0, 0, 900, '<height>1480</height>'),
                      rows(1, 0, 0, 900, '<bottom>0</bottom>', '<orientation>horizontal</orientation>'),
                      rows(1, 0, 0, 900, '<bottom>0</bottom>', '<pagecontrol>61</pagecontrol>'),
                      '<control type="grouplist" id="9300"><height>2000</height>%s</control>' % rows(1, 0, 0, 900, '<height>600</height>')):
            self.assertEqual(self.one(inner)[0], 0, inner)

    def test_two_lists_get_two_and_a_second_run_changes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / '1080i' / 'IOSSetPage.xml'
            target.parent.mkdir()
            target.write_bytes(page(rows(1, 0, 0, 400, '<bottom>9</bottom>') + rows(2, 500, 0, 400, '<bottom>9</bottom>')).encode('utf-8'))
            self.assertEqual(bars.install(folder), ['IOSSetPage.xml'])
            once = target.read_bytes()
            self.assertEqual(once.count(b'type="scrollbar"'), 2)
            self.assertEqual(bars.install(folder), [])
            self.assertEqual(target.read_bytes(), once)

    def test_the_build_runs_it_after_the_pages(self):
        text = (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8')
        self.assertLess(text.index("'windows_scrollbars'"), text.index("'windows_tvpill'"))
        self.assertGreater(text.index("'windows_scrollbars'"), text.index('capsule.install(skin)'))


if __name__ == '__main__':
    unittest.main()
