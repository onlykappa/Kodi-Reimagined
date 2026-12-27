"""A pause from our own code never hits a running try, and every whole-engine pause says who asked (2026-12-25: a try was paused mid-buffer and the log named nobody). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import p2p_engine_rest as rest_  # noqa: E402


class Answer:
    def close(self):
        pass


class Guard(unittest.TestCase):
    def test_a_whole_pause_names_its_caller(self):
        lines = []
        rest_.rest(open_url=lambda url, timeout: Answer(), log=lines.append)
        self.assertEqual(lines[0], 'p2p engine: pause')
        self.assertIn('test_pause_guard.py', lines[1])

    def test_the_delayed_rest_waits_while_a_try_runs(self):
        beat, asked, slept = [time.time()], [], []

        def sleep(seconds):
            slept.append(seconds)
            if len(slept) == 3:
                beat[0] -= 60          # the try is over
            return False
        rest_.after_tries(lambda: asked.append(len(slept)), lambda: beat[0], lambda: False, sleep)
        self.assertEqual(asked, [3])

    def test_a_new_picture_or_kodi_closing_leaves_the_engine_alone(self):
        asked = []
        rest_.after_tries(lambda: asked.append(1), lambda: time.time(), lambda: True, lambda s: False)
        rest_.after_tries(lambda: asked.append(1), lambda: time.time(), lambda: False, lambda s: True)
        self.assertEqual(asked, [])


if __name__ == '__main__':
    unittest.main()
