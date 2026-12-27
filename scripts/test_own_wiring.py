"""Own scrapers on the Sports page: the only source of a game's streams, results stream in, nothing changes while the switch is off."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'scripts'))
import own_sources as o  # noqa: E402
import test_sports_hybrid as th  # noqa: E402

GAME = {'id': 'g', 'league': 'NBA', 'state': 'live', 'start': 1, 'away': {'name': 'A'}, 'home': {'name': 'B'}}


def src(sid, addon):
    return {'id': sid, 'addon': addon, 'quality': '720p', 'language': 'English', 'viewers': 0, 'play': '{}'}


class Fast(o.StreamsCenter):
    key = 'f'

    def events(self, fetch):
        return [{'x': 1}]

    def streams(self, event, fetch):
        return [{'address': 'https://a.example/f.m3u8', 'embed': '', 'embed_referer': '', 'quality': '1080p', 'viewers': 50}]


class Slow(Fast):
    key = 's'

    def streams(self, event, fetch):
        time.sleep(0.4)
        return [{'address': 'https://b.example/s.m3u8', 'embed': '', 'embed_referer': '', 'quality': '720p', 'viewers': 5}]


def nofetch(*a, **k):
    return ('', '')


class Wiring(unittest.TestCase):
    def setUp(self):
        o.BREAKER.state.clear()

    def test_own_sources_answer_for_a_game(self):
        p = th.provider(lambda game, emit=None: [src('own1', 'Own')])
        gid = p.upcoming_games()[0]['id']
        token = p.request_game(gid)
        self.assertTrue(th.wait_until(lambda: not p.searching_game(gid, token)))
        self.assertEqual([s['id'] for s in p.game(gid)['sources']], ['own1'])

    def test_own_failure_is_a_failed_search_not_a_crash(self):
        def boom(game, emit=None):
            raise OSError('down')
        p = th.provider(boom)
        gid = p.upcoming_games()[0]['id']
        token = p.request_game(gid)
        self.assertTrue(th.wait_until(lambda: not p.searching_game(gid, token)))
        self.assertTrue(p.game_search_failed(token))

    def test_switch_off_means_no_own_provider(self):
        p = th.provider(None)
        self.assertIsNone(p.own_sources)        # the test provider never wires it
        self.assertFalse(o.enabled({o.ENV: 'off'}))
        self.assertTrue(o.enabled({}))           # on the phone it is on unless switched off

    def test_first_extractor_streams_in_before_the_slow_one(self):
        seen, first_at, t0 = [], [], time.time()

        def emit(found):
            first_at.append(time.time() - t0)
            seen.append(len(found))
        with unittest.mock.patch.object(o, 'pick', lambda g, ev, now: ev[0]):
            result = o.find(GAME, nofetch, [Fast, Slow], timeout=3, now=1, emit=emit)
        self.assertEqual(seen, [1, 2])
        self.assertLess(first_at[0], 0.3)
        self.assertEqual(len(result), 2)

    def test_best_measured_first_and_no_provider_names(self):
        with unittest.mock.patch.object(o, 'pick', lambda g, ev, now: ev[0]):
            result = o.find(GAME, nofetch, [Slow, Fast], timeout=3, now=1)
        self.assertEqual(result[0]['quality'], '1080p')
        for s in result:
            self.assertEqual(s['addon'], 'Own')


if __name__ == '__main__':
    unittest.main()
