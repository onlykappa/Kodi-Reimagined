import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration' / 'bundled-bootstrap' / 'resources' / 'lib'))
import vpn_change as v
import tmdb_probe as t


class Change(unittest.TestCase):
    def test_only_a_known_flip_counts(self):
        self.assertTrue(v.changed('direct', 'tunnel'))
        self.assertTrue(v.changed('tunnel', 'direct'))
        self.assertFalse(v.changed('direct', 'direct'))
        self.assertFalse(v.changed('unknown', 'tunnel'))
        self.assertFalse(v.changed('direct', 'unknown'))

    def test_told_once_per_change(self):
        said, logs = [], []
        told = v.step('direct', 'tunnel', None, lambda a, b: said.append(a), logs.append)
        told = v.step('direct', 'tunnel', told, lambda a, b: said.append(a), logs.append)
        self.assertEqual(said, ['VPN switched on'])
        told = v.step('direct', 'direct', told, lambda a, b: said.append(a), logs.append)
        told = v.step('direct', 'tunnel', told, lambda a, b: said.append(a), logs.append)
        self.assertEqual(len(said), 2)


class Probe(unittest.TestCase):
    def test_dns_failure_is_named(self):
        def boom(*a, **k):
            raise OSError('nope')
        self.assertIn('dns failed (OSError)', t.probe(resolve=boom))

    def test_https_failure_is_named(self):
        def opener(*a, **k):
            raise OSError('reset')
        out = t.probe(resolve=lambda *a, **k: [1], opener=opener)
        self.assertIn('https failed (OSError', out)

    def test_run_never_raises(self):
        logs = []
        t.run(logs.append, wait=lambda: 1 / 0)
        self.assertIn('not run', logs[0])


if __name__ == '__main__':
    unittest.main()
