"""A service that has to fetch a torrent (Real-Debrid has no cache check): its own progress is shown, a fetch that keeps moving is waited for, one that does not move
for `stall` seconds is given up with the "Choose another source" words (owner, 2026-12-22)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import alldebrid, integrated_stream


class Clock(object):
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds


class Api(object):
    def __init__(self, clock, steps):
        self.clock, self.steps, self.deleted = clock, steps, False

    def add(self, digest):
        return 'id1', False

    def status(self, ident):
        for until, answer in self.steps:
            if self.clock.t < until:
                return answer
        return self.steps[-1][1]

    def files(self, ident):
        return [(1, 'movie.mkv', 'link', 5000)]

    def unlock(self, link):
        return 'http://file', 'movie.mkv', 5000

    def discard(self, ident):
        self.deleted = True

    delete = discard


def run(steps, **kw):
    clock = Clock()
    api = Api(clock, steps)
    seen = []
    with patch('provider_fallback.verified', return_value=[1]), patch('backup_playback.verify_torrent', return_value='a' * 40), \
            patch.object(alldebrid, 'pick', return_value=[(0, 'movie.mkv', 'link', 5000)]):
        try:
            url = integrated_stream.resolve({'provider': 'p'}, {'media_type': 'movie'}, '', api=api, clock=clock, sleep=clock.sleep, timeout=3600,
                                            progress=lambda label, fraction: seen.append(int(fraction * 100)), **kw)
            return url, seen, api, clock
        except Exception as error:
            return error, seen, api, clock


class Fetch(unittest.TestCase):
    def test_progress_is_reported_and_a_fetch_that_keeps_moving_is_waited_for(self):
        # 0 -> 100 % over ten minutes: far more than the two-minute stall limit, but it never stands still that long
        steps = [(t, (2, t / 600.0, 'downloading')) for t in range(5, 600, 5)] + [(10 ** 9, (alldebrid.READY, 1.0, 'ready'))]
        url, seen, api, clock = run(steps, stall=120)
        self.assertEqual(url, 'http://file')
        self.assertTrue(seen[0] == 0 and 90 <= max(seen[:-1]) < 100, seen[:3])

    def test_a_fetch_that_does_not_move_for_two_minutes_is_given_up(self):
        steps = [(10 ** 9, (2, 0.0, 'queued'))]
        error, seen, api, clock = run(steps, stall=120)
        self.assertIsInstance(error, RuntimeError)
        self.assertIn('Choose another source', str(error))
        self.assertTrue(api.deleted)
        self.assertLess(clock.t, 130)

    def test_no_stall_limit_keeps_the_old_behaviour(self):
        steps = [(10 ** 9, (2, 0.0, 'queued'))]
        error, seen, api, clock = run(steps)
        self.assertIsInstance(error, TimeoutError)


if __name__ == '__main__':
    unittest.main()
