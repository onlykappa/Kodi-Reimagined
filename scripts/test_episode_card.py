"""The episode card of the show page (owner, build 698 screenshot: the description was cut off after two lines)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re, sys, unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import portrait


class Card(unittest.TestCase):
    def test_four_lines_of_plot_fit_inside_the_card_and_the_card_inside_its_row(self):
        for focused in (False, True):
            root = ET.fromstring(portrait.episode_item(focused))
            plot = next(c for c in root.iter('control') if c.findtext('label') == '$INFO[ListItem.Plot]')
            top, height = int(plot.findtext('top')), int(plot.findtext('height'))
            self.assertGreaterEqual(height, 144)                      # four lines of about 36 units
            self.assertLessEqual(top + height, portrait.EPISODE_H - 20)   # the row keeps a gap below the text
    def test_no_row_is_drawn_as_chosen_and_a_tap_names_its_episode(self):
        self.assertEqual(portrait.episode_item(True), portrait.episode_item(False))   # the focused card (the highlight that stayed after scrolling) is gone
        self.assertNotIn('round_s.png', portrait.episode_item(True))
        text = (shared_files.LIB / 'portrait.py').read_text()
        self.assertEqual(text.count('<onclick>SetProperty(KodiIOS.EpisodeTap,'), 1)   # one template
    def test_a_list_that_loads_its_items_from_content_never_has_its_own_onclick(self):
        # ISSUE-487 (owner log f8c6f27b): such a list runs its own onclick INSTEAD of opening the tapped item, so every tap did nothing.
        root = ET.fromstring(portrait.video_nav('<window id="10025" />'))
        lists = [c for c in root.iter('control') if c.get('type') in ('list', 'panel', 'fixedlist', 'wraplist')]
        self.assertTrue(lists)
        for control in lists:
            if control.get('id') in ('60', '52') and control.find('content') is not None:
                self.assertIsNone(control.find('onclick'), 'list %s loads its own content and must keep the default tap' % control.get('id'))
        named = [c.get('id') for c in lists if c.find('onclick') is not None and 'EpisodeTap' in (c.findtext('onclick') or '')]
        self.assertEqual(named, ['52'])   # the plain episode list still names its taps in the open record
    def test_both_episode_lists_use_the_same_row_height(self):
        text = (shared_files.LIB / 'portrait.py').read_text()
        self.assertIn("'%s<itemlayout height=\"%d\">%s</itemlayout><focusedlayout height=\"%d\">%s</focusedlayout>%s</control>')", text)
        self.assertEqual(text.count('EPISODE_H,episode_item(False),EPISODE_H,episode_item(True)'), 2)

    def test_rows_shrink_to_the_longest_plot_of_the_page(self):
        # Owner (2026-12-12): the plot takes the room it needs. Kodi checks a layout's condition for the whole list, so the page's longest plot sets every row.
        root = ET.fromstring('<r>%s</r>' % portrait.episode_sizes())
        heights = {l.get('condition').split(',')[-1].rstrip(')'): int(l.get('height')) for l in root.iter('itemlayout')}
        self.assertEqual(heights['0'] < heights['1'] < heights['2'] < heights['3'] < portrait.EPISODE_H, True)
        for lines in (1, 2, 3):
            layout = next(l for l in root.iter('itemlayout') if l.get('condition').endswith(',%d)' % lines))
            plot = next(c for c in layout.iter('control') if c.findtext('label') == '$INFO[ListItem.Plot]')
            self.assertGreaterEqual(int(plot.findtext('height')), 36 * lines)
            self.assertLessEqual(int(plot.findtext('top')) + int(plot.findtext('height')), int(layout.get('height')) - 20)

    def test_plot_lines_counts_from_the_text(self):
        sys.path.insert(0, str(ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
        import importlib.util
        spec = importlib.util.spec_from_file_location('ios_library_t', ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_library.py')
        src = (ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_library.py').read_text()
        ns = {}
        start = src.index('PLOT_LINE_CHARS'); end = src.index('def play_properties')
        exec(src[start:end], ns)
        f = ns['plot_lines']
        self.assertEqual([f(''), f(None), f('short'), f('x' * 61), f('x ' * 90), f('x' * 900)], [0, 0, 1, 2, 3, 4])

    def test_the_season_count_leaves_out_specials_and_groups(self):
        """Seen 2026-12-31: a show with five seasons said "7 Seasons" (Specials and the add-on's Groups row were counted)."""
        import re
        var = portrait.SHOW_VARS[portrait.SHOW_VARS.index('name="Portrait_Show_Seasons"'):].split('</variable>')[0]
        self.assertNotIn('NumItems', var)
        rows = re.findall(r'IsEqual\(Container\(50\)\.ListItemAbsolute\((\d+)\)\.Season,(\d+)\) \+ !Integer\.IsEqual\(Container\(50\)\.ListItemAbsolute\((\d+)\)\.Season,(\d+)\)">([^<]*)<', var)

        def said(seasons):
            at = lambda n: seasons[n] if n < len(seasons) else None
            return next((word for a, b, c, d, word in rows if at(int(a)) == int(b) and at(int(c)) != int(d)), '')
        self.assertEqual(said([1, 2, 3, 4, 5, 0, 5]), '5 Seasons')     # Specials, then Groups, which carries the number of seasons
        self.assertEqual(said([1, 2, 3, 4]), '4 Seasons')
        self.assertEqual(said([1, 0, 1]), '')                          # one season: no word, as before
        self.assertEqual(said([2019, 2020, 0]), '')                    # seasons named by year: nothing rather than a wrong number

    def test_show_facts_line_has_seasons_and_certificate(self):
        # Approved board 5: "8.5 · 2016 · 4 Seasons · 15 · Mystery"
        text = (shared_files.LIB / 'portrait.py').read_text()
        self.assertIn('$VAR[Portrait_Show_Year]$VAR[Portrait_Show_Seasons,  ·  ]$VAR[Portrait_Show_Certificate,  ·  ]$VAR[Portrait_Show_Genres,  ·  ]', text)
        self.assertIn('name="Portrait_Show_Seasons"', text)
        self.assertIn('name="Portrait_Show_Certificate"', text)


if __name__ == '__main__':
    unittest.main()
