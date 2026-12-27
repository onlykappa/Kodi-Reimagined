import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1] / 'migration/windows'
sys.path.insert(0, str(root / 'service.kodi.windows.bootstrap'))
import sports_answer  # noqa: E402


class Clock:
    def __init__(self, stop_after=10 ** 6):
        self.waits, self.stop_after = [], stop_after

    def __call__(self, seconds):
        self.waits.append(seconds)
        return len(self.waits) >= self.stop_after


class SportsAnswer(unittest.TestCase):
    def test_the_first_answer_is_asked_inside_the_first_minute_and_said(self):
        calls, logs = [], []
        wait = Clock(stop_after=2)
        sports_answer.keep(lambda: calls.append(1), lambda: False, wait, logs.append, live=lambda: 3)
        self.assertEqual(calls, [1])
        self.assertLess(wait.waits[0], 60)
        self.assertEqual(wait.waits[1], sports_answer.EVERY)
        self.assertTrue(logs[0].startswith('Kodi Windows sports: ESPN answer saved in'))
        self.assertIn('3 live (try 1)', logs[0])

    def test_each_saved_answer_brings_its_pictures_and_a_failure_there_stops_nothing(self):
        """Owner 2026-12-18: 'the images took a min to appear'. The PC never ran the phone's crest warm-up; it now follows every saved answer."""
        pictures, logs = [], []
        sports_answer.keep(lambda: None, lambda: False, Clock(stop_after=3), logs.append, after=lambda: pictures.append(1))
        self.assertEqual(pictures, [1, 1])                      # the first answer and the next turn's
        def broken():
            raise OSError('offline')
        calls = []
        sports_answer.keep(lambda: calls.append(1), lambda: False, Clock(stop_after=3), logs.append, after=broken)
        self.assertEqual(calls, [1, 1])
        self.assertIn('Kodi Windows sports: pictures not fetched (OSError)', logs)
        fails = []
        sports_answer.keep(lambda: (_ for _ in ()).throw(OSError('x')), lambda: False, Clock(stop_after=2), fails.append, tries=1, after=lambda: pictures.append(2))
        self.assertNotIn(2, pictures)                           # nothing saved: no pictures asked for

    def test_the_service_fetches_the_pictures_with_the_phones_warm_up(self):
        text = (root / 'service.kodi.windows.bootstrap/sports_answer.py').read_text(encoding='utf-8')
        self.assertIn('sports_crest_warm.warm(', text)
        self.assertIn('after=pictures', text)
        sys.path.insert(0, str(root.parent / 'bundled-bootstrap/resources/lib'))
        import sports_crest_warm
        import inspect
        self.assertIn('cap', inspect.signature(sports_crest_warm.warm).parameters)

    def test_later_answers_stay_younger_than_what_the_pages_draw_as_current(self):
        sys.path.insert(0, str(root.parent / 'bundled-bootstrap/resources/lib'))
        import sports_espn
        self.assertLess(sports_answer.EVERY, sports_espn.SHOW_SAVED)

    def test_espn_failing_is_tried_again_then_left_for_the_next_turn(self):
        calls, logs = [], []

        def fail():
            calls.append(1)
            raise OSError('no network')
        wait = Clock(stop_after=1 + sports_answer.TRIES)   # first, then the retries, then the long wait ends it
        sports_answer.keep(fail, lambda: False, wait, logs.append)
        self.assertEqual(len(calls), sports_answer.TRIES)
        self.assertEqual(wait.waits[1:], [sports_answer.RETRY] * (sports_answer.TRIES - 1) + [sports_answer.EVERY])
        self.assertIn('error OSError', logs[0])

    def test_a_fetch_that_hangs_times_out_and_no_second_one_starts_beside_it(self):
        release = threading.Event()
        calls = []

        def hang():
            calls.append(1)
            release.wait(5)
        running = [None]
        first = sports_answer.fetch_once(hang, timeout=0.05, running=running)
        second = sports_answer.fetch_once(hang, timeout=0.05, running=running)
        release.set()
        self.assertEqual(first[0], 'timeout')
        self.assertEqual(second, ('running', 0.0))
        self.assertEqual(calls, [1])

    def test_nothing_is_asked_while_a_video_plays_or_a_sports_page_is_open(self):
        calls = []
        wait = Clock(stop_after=4)
        sports_answer.keep(lambda: calls.append(1), lambda: True, wait, lambda text: None)
        self.assertEqual(calls, [])
        self.assertEqual(wait.waits[1:], [sports_answer.BUSY_WAIT] * 3)

    def test_the_service_starts_it_beside_the_sports_prefetch(self):
        text = (root / 'service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn('target=sports_answer.run', text)
        self.assertLess(text.index('sports_answer.run'), text.index('sports_prefetch.run'))


if __name__ == '__main__':
    unittest.main()
