"""A game that has kicked off but that ESPN still calls "pre" stays on the Sports hub (owner log 7f41f254, 2026-11-29: NFL games just started, the hub said nothing was live and dropped them)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

BOOT = Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap'
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.path.insert(0, str(BOOT))
import sports

NOW = 1_800_000_000


def game(gid, start):
    return {'id': gid, 'state': 'upcoming', 'start': start, 'league': 'NFL'}


class Kickoff(unittest.TestCase):
    def test_up_next_keeps_a_game_kicked_off_under_ten_minutes_ago(self):
        games = [game('a', NOW - 180), game('b', NOW - 700), game('c', NOW + 3600)]
        ids = [g['id'] for g in sports.up_next(games, NOW, 0)]
        self.assertEqual(ids, ['a', 'c'])

    def test_hub_says_games_are_starting_instead_of_nothing_live(self):
        props = sports.props_for({'updated': NOW, 'live': 0, 'next': NOW + 9000, 'starting': 4, 'upcoming': 8}, NOW, 0)
        self.assertEqual(props['live.title'], 'Games are starting')
        self.assertIn('4 games kicked off', props['live.detail'])
        idle = sports.props_for({'updated': NOW, 'live': 0, 'next': NOW + 9000, 'upcoming': 8}, NOW, 0)
        self.assertEqual(idle['live.title'], 'Nothing live right now')

    def test_live_games_still_win(self):
        props = sports.props_for({'updated': NOW, 'live': 2, 'live_sports': ['football'], 'next': NOW + 9000, 'starting': 4}, NOW, 0)
        self.assertEqual(props['live.title'], 'Live right now')


if __name__ == '__main__':
    unittest.main()
