"""Windows Leagues page and League selection (migration/windows/ui/sportsleagues.py): the generated XML, the grid navigation and the padded properties."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import os
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
spec = importlib.util.spec_from_file_location('windows_sportsleagues', ROOT / 'migration/windows/ui/sportsleagues.py')
sl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sl)
import sports_filter as sf
import sports_leagues as leagues
import sports_espn

ROWS = [{'code': c, 'name': n, 'sport': s, 'live': 0, 'next': None} for c, n, s, *_ in sports_espn.LEAGUES]


def ids(text):
    root = ET.fromstring(text.split('\n', 1)[1] if text.startswith('<?xml') else text)
    return [c.get('id') for c in root.iter('control') if c.get('id')], root


class GridNav(unittest.TestCase):
    def test_columns_and_neighbours(self):
        nav = sf.grid_nav([[0, 1, 2, 3, 4], [6, 7]])
        self.assertEqual(nav[0]['lf'], '')
        self.assertEqual(nav[1]['lf'] + nav[1]['rt'], '02')
        self.assertEqual(nav[2]['rt'], '')
        self.assertEqual(nav[3]['up'], '0')
        self.assertEqual(nav[4]['dn'], '7')            # last line of a sport goes down into the next sport, nearest column
        self.assertEqual(nav[6]['up'], '3')
        self.assertEqual(nav[7]['up'], '4')
        self.assertEqual(nav[0]['up'], '')

    def test_down_from_a_short_last_line_lands_on_the_last_tile(self):
        nav = sf.grid_nav([[0, 1, 2], [3]])
        self.assertEqual(nav[2]['dn'], '3')


class LeaguesPage(unittest.TestCase):
    def test_every_sport_starts_a_line_and_no_slot_is_lost(self):
        props, rows = leagues.model(ROWS, 100, 100, 0, pad=True)
        self.assertEqual(len(rows) % 3, 0)
        shown = [r for r in rows if r.get('league')]
        self.assertEqual(len(shown), len(ROWS))
        for n, row in enumerate(rows):
            if row.get('sport'):
                self.assertEqual(n % 3, 0, row['sport'])
        self.assertLessEqual(len(rows), leagues.page.SLOTS)

    def test_placeholders_show_every_league_before_the_times_arrive(self):
        placeholder = leagues.catalog()
        self.assertEqual(len(placeholder), len(sports_espn.LEAGUES))
        props, rows = leagues.model(placeholder, 0, 100, 0, pad=True)
        details = [v for k, v in props.items() if k.endswith('.detail') and v]
        self.assertTrue(details and all('Updating' in d for d in details))

    def test_the_generated_pages_have_unique_ids_and_resolvable_focus_targets(self):
        for text in (sl.leagues_xml(), sl.edit_xml()):
            found, root = ids(text)
            self.assertEqual(len(found), len(set(found)))
            for node in root.iter():
                if node.tag in ('onleft', 'onright', 'onup', 'ondown') and node.text and node.text.startswith('SetFocus('):
                    self.assertIn(node.text[9:-1], found)

    def test_the_button_says_league_selection_and_no_empty_ring(self):
        text = sl.leagues_xml()
        self.assertIn('League selection', text)
        self.assertNotIn('>Edit<', text)
        self.assertNotIn('ring_20.png', text)


class SelectionSheet(unittest.TestCase):
    def test_windows_items_are_padded_lines_with_the_sport_on_its_first_tile(self):
        items = sf.windows_items(ROWS, set(), {}, 100)
        self.assertEqual(len(items) % 3, 0)
        self.assertLessEqual(len(items), sf.EDIT_SLOTS)
        heads = [(n, i['head']) for n, i in enumerate(items) if i.get('head')]
        self.assertEqual(len(heads), len({r['sport'] for r in ROWS}))
        self.assertTrue(all(n % 3 == 0 for n, _ in heads))
        self.assertEqual(sum(1 for i in items if i['kind'] == 'row'), len(ROWS))

    def test_props_count_how_many_are_on(self):
        items = sf.windows_items(ROWS, {'NHL', 'MLB'}, {}, 100)
        props = sf.sheet_props(items)
        self.assertIn('16 of 18 leagues on', props['edit.sub'])


class FirstFrameOrder(unittest.TestCase):
    def test_placeholder_order_follows_the_last_settled_page_and_shows_no_time(self):
        import sports_model as sm
        codes = [c for c, *_ in sports_espn.LEAGUES]
        saved = list(reversed(codes))
        original = leagues.saved_order
        leagues.saved_order = lambda: saved
        try:
            rows = leagues.catalog()
            props, shown = leagues.model(rows, 0, 1000, 0, 'ready', pad=False)
        finally:
            leagues.saved_order = original
        order = [r['code'] for r in shown if r.get('code')]
        for sport in {r['sport'] for r in rows}:
            mine = [c for c in order if next(r['sport'] for r in rows if r['code'] == c) == sport]
            self.assertEqual(mine, [c for c in saved if c in mine])
        self.assertTrue(all('Next' not in r['detail'] for r in shown if r.get('code')))


if __name__ == '__main__':
    unittest.main()
