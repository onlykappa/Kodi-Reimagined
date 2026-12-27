"""Windows desktop Sports > Upcoming (approved board, round 3): the next 7 days by day then league, 3 games a league and a View all row, no sources, no day totals."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap'))
import sports_upcoming as su  # noqa: E402

spec = importlib.util.spec_from_file_location('windows_sportsupcoming', ROOT / 'migration/windows/ui/sportsupcoming.py')
page = importlib.util.module_from_spec(spec)
spec.loader.exec_module(page)

NOW = 1763316000   # 2025-11-16 18:00 UTC
HOUR = 3600


def game(gid, league, start, away='Away', home='Home', code='AAA'):
    team = lambda name, c: {'name': name, 'short': name, 'code': c, 'record': '1-0', 'crest': '', 'score': None}
    return {'id': gid, 'state': 'upcoming', 'league': league, 'league_name': league, 'sport': 'Basketball', 'start': start,
            'away': team(away, code), 'home': team(home, 'BBB'), 'sources': [], 'joiner': 'at', 'title': ''}


class Model(unittest.TestCase):
    def rows(self, games, view=None):
        props, rows, codes, league = su.model(games, NOW, NOW, 0, 'All', desk=True, view=view)
        return props, rows

    def test_three_games_a_league_then_view_all_and_no_day_totals(self):
        games = [game('n%d' % i, 'NBA', NOW + HOUR * (1 + i)) for i in range(5)] + [game('h1', 'NHL', NOW + HOUR * 2)]
        props, rows = self.rows(games)
        self.assertEqual([r.get('lines') for r in rows], ['1', '1', '1', '3', '1'])
        more = rows[3]
        self.assertEqual((more['vtext'], more['vleague']), ('View all 5 games', 'NBA'))
        self.assertEqual(props['row.0.lg'], 'NBA')
        self.assertEqual(props['row.4.lg'], 'NHL')
        self.assertTrue(all(not r.get('day.count') for r in rows))
        self.assertEqual(props['row.0.day'], rows[0]['day'])

    def test_only_the_next_seven_days_and_nothing_started(self):
        games = [game('a', 'NBA', NOW + HOUR), game('far', 'NBA', NOW + 8 * 24 * HOUR), game('started', 'NBA', NOW - 60)]
        props, rows = self.rows(games)
        self.assertEqual([r['game']['id'] for r in rows], ['a'])   # a game leaves at its start time (it is in Live Now from then)

    def test_view_all_lists_one_league_for_one_day_in_full(self):
        games = [game('n%d' % i, 'NBA', NOW + HOUR * (1 + i)) for i in range(5)] + [game('h1', 'NHL', NOW + HOUR * 2)]
        _, rows = self.rows(games)
        _, full = self.rows(games, view=(rows[3]['vleague'], rows[3]['vday']))
        self.assertEqual([r['game']['id'] for r in full], ['n0', 'n1', 'n2', 'n3', 'n4'])

    def test_phone_list_is_unchanged(self):
        props, rows, _, _ = su.model([game('a', 'NBA', NOW + HOUR)], NOW, NOW, 0, 'All')
        self.assertNotIn('row.0.lg', props)
        self.assertEqual(len(rows), 1)

    def test_a_team_without_a_logo_gets_letters(self):
        _, rows = self.rows([game('a', 'NBA', NOW + HOUR, code='LAL')])
        self.assertEqual((rows[0]['away.code'], rows[0]['home.code']), ('LAL', 'BBB'))


class Xml(unittest.TestCase):
    def test_page_is_valid_and_has_no_sources_pills_or_totals(self):
        text = page.page(30)
        ET.fromstring(text)
        low = text.lower()
        self.assertNotIn('source', low)
        self.assertNotIn('day.count', low)
        self.assertIn('Refresh', text)
        self.assertIn('id="%d"' % su.DESK_TAP, text)
        self.assertIn('avatar_s.png', text)   # the round badge for a missing logo

    def test_tap_ids_are_unique(self):
        ids = [n.get('id') for n in ET.fromstring(page.page(30)).iter('control') if n.get('id', '').isdigit()]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == '__main__':
    unittest.main()
