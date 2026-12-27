"""Every list that can be longer than its place has a slim scroll bar (Sir, 2026-12-23)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import importlib.util
import struct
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

    def test_a_page_that_only_names_the_bars_picture_still_gets_it(self):
        """Seen in Kodi 2026-12-26: the show page's bar is a plain image naming bar_18.png; with no scroll bar restyled in the run, the picture was never written."""
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / '1080i' / 'MyVideoNav.xml'
            target.parent.mkdir()
            target.write_bytes(page('<control type="image"><texture>special://skin/extras/portrait/bar_18.png</texture></control>').encode('utf-8'))
            self.assertEqual(bars.missing_pictures(folder), ['extras/portrait/bar_18.png'])
            bars.widen(folder)
            self.assertEqual(bars.missing_pictures(folder), [])

    def built(self, name, inner):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / '1080i' / name
            target.parent.mkdir()
            target.write_bytes(page(inner).encode('utf-8'))
            bars.install(folder)
            once = target.read_bytes()
            self.assertEqual(bars.widen(folder), [])
            self.assertEqual(bars.install(folder), [])
            self.assertEqual(target.read_bytes(), once)
            pictures = {p.name: p.read_bytes() for p in (Path(folder) / 'extras/portrait').glob('*.png')}
            root = ET.fromstring(once)
            return root, [c for c in root.iter('control') if c.get('type') == 'scrollbar'], pictures

    def test_the_boards_bar_at_the_screen_edge(self):
        _, found, pictures = self.built('IOSSetPage.xml', rows(1, 559, 0, 1295, '<bottom>9</bottom>'))
        bar = found[0]
        self.assertEqual((bar.findtext('left'), bar.findtext('width')), ('1886', '34'))      # drawn 1894 to 1912; the mouse from 1886 to the window's edge
        for tag, colour in (('texturesliderbackground', '1AFFFFFF'), ('texturesliderbar', '73FFFFFF'), ('texturesliderbarfocus', 'E0FFFFFF')):
            self.assertEqual((bar.find(tag).get('border'), bar.find(tag).get('colordiffuse')), ('8,9,8,9', colour))
            self.assertTrue(bar.findtext(tag).endswith('bar_18.png'))
        self.assertEqual(struct.unpack('>II', pictures['bar_18.png'][16:24]), (34, 20))

    def test_the_thumb_is_never_shorter_than_120(self):
        _, found, pictures = self.built('IOSSetPage.xml', rows(1, 0, 0, 400, '<bottom>9</bottom>'))
        for tag in ('textureslidernib', 'textureslidernibfocus'):
            self.assertEqual(len(found[0].findall(tag)), 1)
            self.assertTrue(found[0].findtext(tag).endswith('bar_nib.png'))
        self.assertEqual(struct.unpack('>II', pictures['bar_nib.png'][16:24]), (1, 112))     # Kodi adds 8

    def test_a_bar_beside_a_list_keeps_its_left_side(self):
        _, found, _ = self.built('IOSSetPage.xml', rows(1, 0, 0, 400, '<bottom>9</bottom>'))
        self.assertEqual(found[0].findtext('left'), '400')                                   # drawn from 408, as before

    def test_a_bar_in_a_group_ends_at_the_same_place_on_screen(self):
        inner = ('<control type="group"><left>60</left><control type="scrollbar" id="5"><left>1842</left><width>10</width><orientation>vertical</orientation>'
                 '<texturesliderbar>a/white.png</texturesliderbar></control></control>')
        _, found, _ = self.built('IOSX.xml', inner)
        self.assertEqual(found[0].findtext('left'), '1826')

    def test_a_pop_up_cards_bar_keeps_the_slim_look(self):
        _, found, pictures = self.built('IOSWinPick.xml', rows(1, 0, 0, 400, '<height>500</height>'))
        self.assertEqual((found[0].findtext('width'), sorted(pictures)), ('26', ['bar_grab.png']))

    def test_the_all_sources_cards_bar_keeps_the_slim_look(self):
        _, found, _ = self.built('IOSSportsGame.xml', '<control type="scrollbar" id="9411"><left>1530</left><width>10</width><orientation>vertical</orientation>'
                                 '<texturesliderbar>a/white.png</texturesliderbar></control>')
        self.assertEqual((found[0].findtext('left'), found[0].findtext('width')), ('1522', '26'))

    def test_the_addon_settings_bar_stays_clear_of_the_rows(self):
        _, found, _ = self.built('DialogAddonSettings.xml', rows(1, 66, 114, 450, '<height>600</height>'))
        self.assertEqual(found[0].findtext('left'), '509')            # drawn 517 to 535, where the rows begin

    def test_the_main_settings_page_has_no_bar_and_names_none(self):
        root, found, _ = self.built('Settings.xml', '<control type="grouplist" id="9139"><left>72</left><top>124</top><width>720</width><bottom>40</bottom></control>')
        self.assertEqual(found, [])
        self.assertEqual([c for c in root.iter('pagecontrol')], [])

    def test_the_other_settings_pages_have_it_only_when_the_list_is_longer(self):
        for name in ('IOSSetPage.xml', 'IOSSettingsCategory.xml', 'IOSSkinList.xml', 'IOSSettingsSearch.xml', 'DialogAddonSettings.xml'):
            _, found, _ = self.built(name, rows(1, 0, 0, 900, '<bottom>9</bottom>'))
            self.assertEqual((found[0].findtext('width'), found[0].findtext('showonepage')), ('34', 'false'), name)
            self.assertIn('Container(1).NumPages', found[0].findtext('visible'))

    def test_a_sideways_bar_is_left_alone(self):
        block = '<control type="scrollbar" id="6199"><left>75</left><width>1770</width><texturesliderbar>a/white.png</texturesliderbar></control>'
        self.assertEqual(bars.widen_one(block), block)

    def test_the_build_runs_it_after_the_pages(self):
        text = (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8')
        self.assertLess(text.index("'windows_scrollbars'"), text.index("'windows_tvpill'"))
        self.assertGreater(text.index("'windows_scrollbars'"), text.index('capsule.install(skin)'))


if __name__ == '__main__':
    unittest.main()
