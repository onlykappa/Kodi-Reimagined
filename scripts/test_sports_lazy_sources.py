"""ISSUE-700: the Sports hub's provider no longer imports the whole source pipeline (own_sources) before the first frame."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import subprocess
import sys
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'


class Lazy(unittest.TestCase):
    def test_provider_does_not_import_own_sources(self):
        code = "import sys; sys.path.insert(0, %r); import sports_provider; sports_provider.reset(); sports_provider.get(); print('own_sources' in sys.modules)" % str(LIB)
        out = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.stdout.strip(), 'False', out.stderr)

    def test_switch_matches_own_sources(self):
        sys.path.insert(0, str(LIB))
        import own_sources
        import sports_provider as sp
        for value in ('', '0', 'off', 'No', 'false', '1', 'on'):
            env = {own_sources.ENV: value}
            self.assertEqual(sp.own_sources_on(env), own_sources.enabled(env), value)
        import inspect
        self.assertIn('skip', inspect.signature(sp.own_sources_for_game).parameters)


class Crests(unittest.TestCase):
    def test_two_threads_fetching_the_same_crest_both_get_a_file(self):
        import tempfile
        import threading
        sys.path.insert(0, str(LIB))
        import sports_logos as sl
        png = b'\x89PNG' + b'x' * 300
        with tempfile.TemporaryDirectory() as profile:
            url = sl.CREST_HOST + 'i/teamlogos/a.png'
            gate = threading.Barrier(4)
            results = []

            def get(_):
                gate.wait()
                return png
            threads = [threading.Thread(target=lambda: results.append(sl.crest(profile, url, get))) for _ in range(4)]
            [t.start() for t in threads]
            [t.join() for t in threads]
            self.assertEqual(len(results), 4)
            self.assertTrue(all(results) and len(set(results)) == 1, results)


if __name__ == '__main__':
    unittest.main()
