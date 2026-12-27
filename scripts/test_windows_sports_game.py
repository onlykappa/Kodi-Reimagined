"""Windows desktop game page (approved board round 3): two columns, centred logos with a letter-badge fallback, shared ids untouched, sources best first with Best / Also good."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
spec = importlib.util.spec_from_file_location('windows_sportsgame', ROOT / 'migration/windows/ui/sportsgame.py')
sg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sg)
import sports_game_page as page  # noqa: E402
import sports_game_feed_page as feed_page  # noqa: E402


class Game(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = sg.build()
        cls.root = ET.fromstring(cls.text.split('\n', 1)[1])
        cls.ids = [c.get('id') for c in cls.root.iter('control') if c.get('id')]

    def test_no_pill_border_is_taller_than_half_its_shape(self):
        # pill_96 at 76 px with border 48 drew a band through the Show all label
        for image in self.root.iter('control'):
            texture = image.find('texture')
            if texture is not None and 'pill_96' in (texture.text or '') and texture.get('border'):
                self.assertLessEqual(int(texture.get('border')) * 2, int(image.findtext('height')), ET.tostring(image, encoding='unicode')[:200])

    def test_ids_are_unique_and_the_shared_ones_are_all_there(self):
        self.assertEqual(len(self.ids), len(set(self.ids)))
        shared = [page.BACK, page.REFRESH, page.RETRY, page.SEARCH_RETRY, page.AUTO, page.REMIND, page.REMIND_ON, page.AUTO_SLOW, page.MORE, page.LIST]
        shared += list(feed_page.TAB_IDS.values()) + list(feed_page.QTR_IDS.values())
        for ident in shared:
            self.assertIn(str(ident), self.ids, ident)
        for n in range(3):   # the three best on the page
            self.assertIn(str(page.SOURCE + n), self.ids)
            self.assertIn(str(sg.PLAY_SOURCE + n), self.ids)
        for n in range(page.SLOTS):   # all of them in the list that opens over the page (the ids the page script already handles)
            self.assertIn(str(page.SCROLL_SOURCE + n), self.ids)
            self.assertIn(str(sg.SCROLL_PLAY + n), self.ids)
        self.assertIn(str(sg.SHOW_ALL), self.ids)

    def test_logos_are_centred_over_the_name_and_record_with_a_letter_badge_fallback(self):
        for side in ('away', 'home'):
            card = sg.team(side, 300)
            nodes = ET.fromstring('<r>%s</r>' % card)
            boxes = {}
            for node in nodes.iter('control'):
                label = (node.findtext('label') or node.findtext('texture') or '')
                if node.get('type') in ('label', 'image') and node.findtext('left'):
                    boxes[label] = (int(node.findtext('left')), int(node.findtext('width')))
            for key in (side + '.crest', side + '.name', side + '.record'):
                match = [v for k, v in boxes.items() if key in k]
                self.assertTrue(match, key)
                self.assertEqual(match[0][0] + match[0][1] / 2, 300, key)   # every one is centred on the same x
            self.assertIn('avatar_s.png', card)          # the round badge
            self.assertIn(side + '.code', card)          # with the team's letters

    def test_refresh_glyph_is_a_real_path(self):
        self.assertIn('extras/portrait/hdr_refresh.png', self.text)

    def test_sources_have_best_and_also_good_and_the_empty_states_say_what_they_mean(self):
        for words in ('Best', 'Also good', 'This game has not started', 'No source for this game yet', 'Remind me', 'Look again', 'Looking for sources'):
            self.assertIn(words, self.text)
        self.assertNotIn('League selection', self.text)

    def test_hd_only_from_720p_and_speed_and_watching_are_separate_properties(self):
        import sports_source_view as view
        import sports_source_check as check
        rows = view.build([{'id': 'a', 'quality': '1080p', 'addon': 'x', 'viewers': 214}, {'id': 'b', 'quality': '480p', 'addon': 'y'}], {}, 1000, None, False, False, desktop=True)['rows']
        by = {r['source']['id']: r for r in rows}
        self.assertTrue(by['a']['hd'])
        self.assertFalse(by['b']['hd'])
        self.assertEqual(by['a']['watch'], '214 watching')
        self.assertEqual(by['b']['watch'], '')
        self.assertIn('speed', by['a'])

    def test_two_columns_each_with_a_scroll_bar(self):
        self.assertIn(str(sg.LEFT_BAR), self.ids)
        self.assertIn(str(sg.RIGHT_BAR), self.ids)
        self.assertIn(str(sg.RIGHT_LIST), self.ids)

    def test_live_sources_view_fits_without_scrolling(self):
        """A live game with sources: card, Play, head, bar, three rows and Show all together fit under the header, so Show all is whole and reachable (owner test 2026-12-17: it was cut off at the bottom)."""
        total = sg.CARD_H + 104 + 76 + 18 + 3 * sg.ROW_H + 84 + 50   # 50: the "N more did not start" line under Show all
        self.assertLessEqual(total, sg.H - sg.TOP)


if __name__ == '__main__':
    unittest.main()
