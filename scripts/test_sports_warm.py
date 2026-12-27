"""The game page's modules are imported ahead while the list is open (ISSUE-680). Host test: the importer is injected."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import sports_warm as w  # noqa: E402


class Warm(unittest.TestCase):
    def setUp(self):
        w._started.clear()

    def test_every_module_is_imported_once_and_the_time_is_logged(self):
        seen, lines = [], []
        thread = w.start(lines.append, ('a', 'b'), importer=seen.append)
        thread.join(2)
        self.assertEqual(seen, ['a', 'b'])
        self.assertTrue(lines and lines[0].startswith('game page modules loaded ahead in'))
        self.assertIsNone(w.start(lines.append, ('a', 'b'), importer=seen.append))   # a second page in the same script does not start another thread

    def test_a_module_that_will_not_import_never_stops_the_rest(self):
        seen, lines = [], []
        def importer(name):
            seen.append(name)
            if name == 'a':
                raise ImportError(name)
        w.start(lines.append, ('a', 'b'), importer=importer).join(2)
        self.assertEqual(seen, ['a', 'b'])
        self.assertIn('(1 not loaded)', lines[0])

    def test_a_refused_thread_is_not_an_error_and_may_be_tried_again(self):
        with patch.object(threading.Thread, 'start', side_effect=RuntimeError("can't start new thread")):
            self.assertIsNone(w.start(lambda text: None, ('a',), importer=lambda name: None))
        self.assertIsNotNone(w.start(lambda text: None, ('a',), importer=lambda name: None))

    def test_the_pages_that_list_games_start_it(self):
        for name in ('sports_live.py', 'sports.py'):
            self.assertIn('sports_warm.start(', (ROOT / 'migration/bundled-bootstrap' / name).read_text(), name)


if __name__ == '__main__':
    unittest.main()
