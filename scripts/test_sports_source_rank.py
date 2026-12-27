"""Picking sports sources before they are checked, then ranking by what the check found (owner, 2026-12-05)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import sports_source_rank as r  # noqa: E402

def s(i, name='Stream'):
    return {'id': i, 'name': name}


class Guess(unittest.TestCase):
    def test_viewers_read(self):
        self.assertEqual(r.viewers(s(1, 'Stream 2 [English, HD, 1,234 viewers]')), 1234)
        self.assertEqual(r.viewers(s(1, 'x 2.5k viewers')), 2500)
        self.assertEqual(r.viewers(s(1, 'plain')), 0)

    def test_claimed_height(self):
        self.assertEqual(r.claimed_height(s(1, '1080p feed')), 1080)
        self.assertEqual(r.claimed_height(s(1, '[HD]')), 720)
        self.assertEqual(r.claimed_height(s(1, '[SD]')), 480)
        self.assertEqual(r.claimed_height(s(1, 'HDR')), 0)

    def test_busy_stream_is_checked_first(self):
        order = r.order_for_check([s('a', 'quiet [HD, 3 viewers]'), s('b', 'busy [SD, 5,000 viewers]')])
        self.assertEqual([x['id'] for x in order], ['b', 'a'])

    def test_long_good_record_beats_one_lucky_play(self):
        rec = {'a': {'ok': 1, 'fail': 0}, 'b': {'ok': 30, 'fail': 1}}
        order = r.order_for_check([s('a'), s('b')], rec)
        self.assertEqual(order[0]['id'], 'b')

    def test_ties_keep_scraper_order(self):
        self.assertEqual([x['id'] for x in r.order_for_check([s(1), s(2), s(3)])], [1, 2, 3])


W, SL, D, U = 'working', 'slow', 'dead', 'untested'


class Rank(unittest.TestCase):
    def test_measured_result_beats_the_guess(self):
        src = [s(1), s(2), s(3)]
        res = {'1': {'state': W, 'height': 720}, '2': {'state': SL, 'height': 1080}, '3': {'state': W, 'height': 1080}}
        ordered, moved = r.rank(src, res)
        self.assertEqual([x['id'] for x in ordered], [3, 1, 2])
        self.assertEqual(moved, {'3'})   # 1 slid down, only 3 moved up

    def test_unchecked_before_failed_and_working_first(self):
        res = {'1': {'state': D}, '3': {'state': W, 'height': 480}}
        self.assertEqual([x['id'] for x in r.rank([s(1), s(2), s(3)], res)[0]], [3, 2, 1])
        self.assertEqual(r.rank([s(1), s(2)], {'1': {'state': U}})[0][0]['id'], 1)

    def test_bitrate_then_speed_break_a_picture_tie(self):
        res = {'1': {'state': W, 'height': 720, 'kbps': 2000}, '2': {'state': W, 'height': 720, 'kbps': 4000}}
        self.assertEqual([x['id'] for x in r.rank([s(1), s(2)], res)[0]], [2, 1])


if __name__ == '__main__':
    unittest.main()
