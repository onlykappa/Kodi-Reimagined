import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import own_sources  # noqa: E402


class SearchYield(unittest.TestCase):
    def setUp(self):
        self.saved = (own_sources.YIELD_WHEN, own_sources.YIELD_CAP, own_sources.YIELD_STEP, own_sources.YIELD_PAUSE)

    def tearDown(self):
        own_sources.YIELD_WHEN, own_sources.YIELD_CAP, own_sources.YIELD_STEP, own_sources.YIELD_PAUSE = self.saved

    def test_without_a_hook_nothing_waits(self):
        own_sources.YIELD_WHEN = None
        began = time.time()
        own_sources.polite()
        self.assertLess(time.time() - began, 0.01)

    def test_it_waits_while_the_person_uses_the_screen_and_goes_on_when_idle(self):
        own_sources.YIELD_STEP, own_sources.YIELD_PAUSE = 0.01, 0
        calls = []
        own_sources.YIELD_WHEN = lambda: calls.append(1) or len(calls) < 6
        own_sources.polite()
        self.assertEqual(len(calls), 6)

    def test_the_wait_has_a_cap_so_the_search_is_never_abandoned(self):
        own_sources.YIELD_STEP, own_sources.YIELD_PAUSE, own_sources.YIELD_CAP = 0.01, 0, 0.1
        own_sources.YIELD_WHEN = lambda: True
        began = time.time()
        own_sources.polite()
        self.assertLess(time.time() - began, 0.5)

    def test_a_broken_hook_never_raises(self):
        def boom():
            raise RuntimeError('x')
        own_sources.YIELD_WHEN = boom
        own_sources.polite()

    def test_every_request_of_a_search_asks_to_yield_first(self):
        own_sources.YIELD_PAUSE = 0
        asked = []
        own_sources.YIELD_WHEN = lambda: asked.append(1) and False

        class One:
            key = 'x'

            def events(self, fetch):
                fetch('http://example.invalid/a')
                fetch('http://example.invalid/b')
                return []
        own_sources.find({'id': 'g', 'state': 'live', 'start': time.time()}, lambda url, headers=None, timeout=None: '', extractors=[One()], breaker=own_sources.Breaker())
        self.assertEqual(len(asked), 2)


if __name__ == '__main__':
    unittest.main()
