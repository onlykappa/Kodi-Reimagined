import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
import ios_watch_dialog as d  # noqa: E402


class CappedLinkCheck(unittest.TestCase):
    def setUp(self):
        self.saved = d._link_alive

    def tearDown(self):
        d._link_alive = self.saved

    def test_a_slow_check_does_not_hold_the_open(self):
        d._link_alive = lambda url, timeout=6: (time.sleep(1.5), False)[1]
        began = time.time()
        self.assertTrue(d._alive_capped('http://x', 0.2))
        self.assertLess(time.time() - began, 1.0)

    def test_a_refusal_that_comes_back_in_time_still_says_no(self):
        d._link_alive = lambda url, timeout=6: False
        self.assertFalse(d._alive_capped('http://x', 1.0))

    def test_an_answer_that_comes_back_in_time_is_used(self):
        d._link_alive = lambda url, timeout=6: True
        self.assertTrue(d._alive_capped('http://x', 1.0))


@unittest.skipUnless(__import__('os').name == 'nt', 'Windows only')
class FreshLinkIsNotChecked(unittest.TestCase):
    """Build 152 rerun: the link check held every re-entry for its whole 1.0 s cap. A link seen playing in the last 30 minutes is not checked (the continue guard covers a dead one)."""

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import test_fast_stream
        self.fast = test_fast_stream.Fast()
        self.saved = d._link_alive

    def tearDown(self):
        d._link_alive = self.saved

    def test_a_link_played_minutes_ago_opens_without_the_check(self):
        d._link_alive = lambda url, timeout=6: self.fail('must not check')
        played = []
        read = self.fast.seeded(at=1000.0)
        self.assertTrue(d.fast_stream(7, self.fast.PARAMS, read, play=lambda h, entry, url, pos, total: played.append(url), now=lambda: 1500.0))
        self.assertEqual(len(played), 1)

    def test_an_older_link_is_still_checked(self):
        called = []
        d._link_alive = lambda url, timeout=6, size=None: called.append(url) or True      # the full check also reads the film's size
        played = []
        read = self.fast.seeded(at=1000.0)
        self.assertTrue(d.fast_stream(7, self.fast.PARAMS, read, play=lambda h, entry, url, pos, total: played.append(url), now=lambda: 1000.0 + d.WINDOWS_SKIP_CHECK + 60))
        self.assertTrue(called)
        d._link_alive = lambda url, timeout=6, size=None: False
        self.assertFalse(d.fast_stream(7, self.fast.PARAMS, read, play=lambda *a: self.fail('refused'), now=lambda: 1000.0 + d.WINDOWS_SKIP_CHECK + 60))


if __name__ == '__main__':
    unittest.main()
