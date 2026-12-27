"""The download engine that could not open its port is reported at once, not after 45 s (owner log f5a1b4a0, 2026-11-30). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import elementum_engine as ee  # noqa: E402

PANIC = '[31mERRO  exit  ▶ PanicWithCode  Panic: listen tcp :65220: bind: address already in use'


class Engine(unittest.TestCase):
    def test_the_panic_in_the_engines_log_is_recognised(self):
        self.assertTrue(ee.port_busy(PANIC))
        self.assertFalse(ee.port_busy('INFO main Starting HTTP server at :65220'))
        self.assertFalse(ee.port_busy('Panic: listen tcp :9999: bind: address already in use PanicWithCode'))

    def test_ensure_asks_the_engine_to_start_before_it_believes_a_dead_log(self):
        """Build 863 (owner): the log of an earlier launch said the port was busy, and the Download page refused to try at all."""
        order = []
        got = ee.ensure(lambda: order.append('want'), lambda: False, is_running=lambda: False, attempts=45, failed=lambda: order.append('failed') or True)
        self.assertFalse(got)
        self.assertEqual(order, ['want', 'failed'])      # started first, then gave up at once, without waiting 45 s

    def test_ensure_still_waits_for_a_slow_engine(self):
        calls = []
        ready = lambda: len(calls) >= 3
        got = ee.ensure(lambda: None, lambda: calls.append(1) or False, is_running=ready, attempts=45)
        self.assertTrue(got)

    def test_died_at_start_reads_the_end_of_the_log(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'elementum.log'
            path.write_text('x' * 100000 + PANIC)
            self.assertTrue(ee.died_at_start(str(path)))
            path.write_text('all well\n')
            self.assertFalse(ee.died_at_start(str(path)))
        self.assertFalse(ee.died_at_start('/no/such/elementum.log'))

    def test_a_log_left_by_an_earlier_launch_does_not_count(self):
        import os, time
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'elementum.log'
            path.write_text(PANIC)
            old = time.time() - 3600
            os.utime(path, (old, old))
            self.assertFalse(ee.died_at_start(str(path), newer_than=time.time()))      # written an hour before this start
            self.assertTrue(ee.died_at_start(str(path), newer_than=old))               # written by this start


class Ports(unittest.TestCase):
    def test_the_engine_ports_are_below_the_range_ios_gives_to_outgoing_connections(self):
        self.assertLess(ee.PORT, 49152)
        self.assertEqual(ee.URL, 'http://127.0.0.1:%d/' % ee.PORT)

    def test_a_phone_with_the_old_defaults_gets_the_new_ports_and_a_chosen_port_stays(self):
        import bootstrap
        saved = {'remote_port': '65220', 'local_port': '65221'}
        self.assertEqual(sorted(bootstrap.elementum_ports(saved.get, saved.__setitem__)), ['local_port', 'remote_port'])
        self.assertEqual(saved, {'remote_port': str(ee.PORT), 'local_port': str(ee.PORT + 1)})
        mine = {'remote_port': '7000', 'local_port': '7001'}
        self.assertEqual(bootstrap.elementum_ports(mine.get, mine.__setitem__), [])
        self.assertEqual(mine, {'remote_port': '7000', 'local_port': '7001'})

    def test_the_build_moves_the_defaults_and_no_app_code_names_the_old_port(self):
        build = (ROOT / 'scripts/build_customized_ipa.py').read_text()
        self.assertIn('default="18220"', build)
        self.assertIn('default="18221"', build)
        for path in (ROOT / 'migration/bundled-bootstrap').rglob('*.py'):
            if path.name == 'elementum_engine.py' or '/test' in str(path):
                continue
            text = path.read_text()
            for line in text.splitlines():
                if '65220' in line and 'bootstrap.py' not in str(path):
                    self.fail('%s still names the old port: %s' % (path.name, line.strip()[:100]))


if __name__ == '__main__':
    unittest.main()
