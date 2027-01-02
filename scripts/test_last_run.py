"""ISSUE-703: a run cut off by iOS (memory) or a crash is reported at the next start; the log also gives the peak memory."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import host_limits  # noqa: E402
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(shared_files.LIB))
import last_run as lr  # noqa: E402


class Breadcrumb(unittest.TestCase):
    def test_a_clean_stop_says_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            lr.beat(folder, clock=lambda: 100, build='1087', screen='home', doing='', threads=50)
            lr.stop(folder, clock=lambda: 105)
            self.assertEqual(lr.report(lr.read(folder), clock=lambda: 200), '')

    def test_a_cut_off_run_is_named_with_what_it_was_doing(self):
        with tempfile.TemporaryDirectory() as folder:
            lr.beat(folder, clock=lambda: 1000, build='1087', screen='10000', doing='peer card: Finding peers / Road to Ninja', threads=74)
            line = lr.report(lr.read(folder), clock=lambda: 1030)
            self.assertIn('without a clean stop', line)
            self.assertIn('30 s ago', line)
            self.assertIn('peer card: Finding peers', line)
            self.assertIn('threads 74', line)

    def test_first_ever_start_and_damaged_file(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(lr.report(lr.read(folder)), '')
            (Path(folder) / lr.NAME).write_text('{not json')
            self.assertEqual(lr.report(lr.read(folder)), '')

    @unittest.skipIf(host_limits.PC,'Windows has no resource module; runs on GitHub')
    def test_peak_memory_is_a_number(self):
        self.assertIsInstance(lr.peak_mb(), int)
        self.assertGreater(lr.peak_mb(), 0)

    def test_the_service_wires_it(self):
        text = (shared_files.BOOT / 'service.py').read_text()
        for needle in ("last_run.report(", "housekeeping.add('run breadcrumb'", "last_run.stop(run_folder)", "peak memory"):
            self.assertIn(needle, text)


class Export(unittest.TestCase):
    def test_export_carries_the_engine_log_tail_and_the_breadcrumb(self):
        import json
        import diagnostics
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            profile = t / 'p'
            (profile / 'addon_data/plugin.video.elementum').mkdir(parents=True)
            (profile / 'addon_data/service.kodi.ios.bootstrap').mkdir(parents=True)
            (profile / 'addon_data/plugin.video.elementum/elementum.log').write_text('\n'.join('line %d' % i for i in range(1000)) + '\npanic: boom\n')
            (profile / 'addon_data/service.kodi.ios.bootstrap/last-run.json').write_text(json.dumps({'at': 1, 'clean': False, 'peak_mb': 900}))
            (t / 'r').mkdir()
            (t / 'l').mkdir()
            text = diagnostics.export(t / 'r', profile, str(t / 'l'), t / 'out').read_text()
            self.assertIn('panic: boom', text)
            self.assertNotIn('line 100\n', text)
            self.assertIn('last-run.json', text)


if __name__ == '__main__':
    unittest.main()
