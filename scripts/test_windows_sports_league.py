"""Windows desktop league page (approved board round 3): live games first, then every game of the next 7 days under day headers; no sources on the day rows."""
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
import sports_league_desk as ld  # noqa: E402

spec = importlib.util.spec_from_file_location('windows_sportsleague', ROOT / 'migration/windows/ui/sportsleague.py')
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)

NOW = 1763316000   # 2025-11-16 18:00 UTC, a Sunday
HOUR = 3600


def team(name, code, score=None):
    return {'name': name, 'short': name, 'code': code, 'record': '1-0', 'crest': '', 'score': score}


def game(gid, league, start, state='upcoming', sources=()):
    g = {'id': gid, 'state': state, 'league': league, 'league_name': 'National Basketball Association' if league == 'NBA' else league, 'sport': 'Basketball', 'start': start,
         'away': team('Lakers', 'LAL', 10 if state == 'live' else None), 'home': team('Celtics', 'BOS', 12 if state == 'live' else None), 'sources': list(sources), 'joiner': 'at', 'title': ''}
    if state == 'live':
        g.update({'clock': 'Q2 · 5:00', 'left': 0.6})
    return g


class Build(unittest.TestCase):
    def build(self, live, up, code='NBA', state='ok'):
        return ld.build(live, up, code, 'NBA', NOW, 0, NOW, state=state)

    def test_live_first_then_the_day_list_with_every_game(self):
        live = [game('l1', 'NBA', NOW - HOUR, 'live', sources=['x', 'y'])]
        up = [game('u%d' % i, 'NBA', NOW + HOUR * (1 + i)) for i in range(8)] + [game('other', 'NHL', NOW + HOUR)]
        props, shown, rows = self.build(live, up)
        self.assertEqual((props['sec.live'], props['l.1.src'], props['l.1.srcok']), ('LIVE NOW', '2 sources', 'true'))
        self.assertEqual(len(rows), 8)   # every game of the league, no 3-a-league limit, no View all row
        self.assertTrue(all(r['lines'] != '3' for r in rows))
        self.assertTrue(props['sub'].startswith('1 live now'))
        self.assertTrue(props['row.0.day'].startswith('TODAY · SUNDAY 16 NOV'))
        self.assertEqual(props['row.0.tag'], 'in 1 h 0 min')

    def test_nothing_live_says_so_and_the_next_games_follow(self):
        props, shown, rows = self.build([], [game('u', 'NBA', NOW + HOUR * 2)])
        self.assertEqual(props['none.live'], 'No live games right now')
        self.assertIn('Games appear here', props['none.live.text'])
        self.assertEqual(props['sub'].split(' · ')[0], 'Nothing live')

    def test_no_games_in_seven_days(self):
        props, shown, rows = self.build([], [game('far', 'NBA', NOW + 9 * 24 * HOUR)])
        self.assertEqual(props['none.up'], 'No games coming up for NBA')
        self.assertEqual(rows, [])

    def test_a_game_past_its_start_is_in_live_not_the_day_list(self):
        started = game('s', 'NBA', NOW - 60, 'live')
        props, shown, rows = self.build([started], [])
        self.assertEqual([g['id'] for g in shown], ['s'])
        self.assertEqual(rows, [])

    def test_missing_logo_gets_letters_and_loading_keeps_the_title(self):
        props, shown, rows = self.build([], [game('u', 'NBA', NOW + HOUR)], state='loading')
        self.assertEqual(props['lg.code'], 'NBA')
        self.assertEqual((props['row.0.away.code'], props['title']), ('LAL', 'NBA'))


class Page(unittest.TestCase):
    def test_xml_is_valid_with_refresh_and_no_league_selection_or_pills(self):
        text = ui.page()
        root = ET.fromstring(text)
        ids = [c.get('id') for c in root.iter('control') if c.get('id', '').isdigit()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn(str(ld.REFRESH), ids)
        self.assertNotIn('League selection', text)
        self.assertNotIn('9007', ids)
        self.assertIn('avatar_s.png', text)

    def test_day_rows_have_no_sources(self):
        text = ui.page()
        self.assertNotIn('row.0.src', text)


if __name__ == '__main__':
    unittest.main()
