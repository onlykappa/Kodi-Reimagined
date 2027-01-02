"""Direct public-list rounds: four requests, Stop/gates, persistence and no Chrome."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(shared_files.LIB))
import catalogue_refresh as refresh
import shared_link_catalog as catalogue
import torrent_gate
import stream_providers
from test_uindex import html


class Refresh(unittest.TestCase):
    def test_service_worker_wiring_is_valid_python_without_importing_kodi(self):
        path = shared_files.BOOT / 'service.py'
        compile(path.read_text(encoding='utf-8'), str(path), 'exec')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile = self.temp.name
        self.now, self.calls, self.allowed = 0., [], True
        gate = mock.Mock()
        gate.ok.return_value = True
        gate.guard.side_effect = lambda fetch: fetch
        patch = mock.patch.object(torrent_gate, 'search')
        self.gate = patch.start()
        self.gate.return_value.__enter__.return_value = gate
        self.addCleanup(patch.stop)

    def fetch(self, url, **kwargs):
        self.calls.append((url, self.now))
        return {'status': 200, 'body': html(), 'headers': {}}

    def sleep(self, seconds):
        self.now += seconds

    def run_round(self, **kwargs):
        options = dict(fetch=self.fetch, permitted=lambda profile: self.allowed, clock=lambda: self.now,
                       wall=lambda: 1000, sleep=self.sleep)
        options.update(kwargs)
        return refresh.run_round(self.profile, **options)

    def test_four_polite_requests_dedup_and_restart_cursor_without_browser(self):
        with mock.patch('browser_native_bridge.existing', side_effect=AssertionError('Chrome not needed')):
            result = self.run_round()
        self.assertEqual((result['requests'], result['pages'], result['added']), (4, 4, 1))
        self.assertEqual(catalogue.snapshot(self.profile)['count'], 1)
        self.assertTrue(all(self.calls[i + 1][1] - self.calls[i][1] >= 1.99 for i in range(3)))
        self.assertEqual(refresh.state(self.profile)['cursor'], 4)
        self.assertEqual(self.run_round()['status'], 'waiting')
        result = self.run_round(wall=lambda: 2000)
        self.assertEqual(result['added'], 0)
        self.assertEqual(refresh.state(self.profile)['cursor'], 8)

    def test_stop_between_pages_keeps_first_completed_page(self):
        stopped = [False]
        result = self.run_round(cancel=lambda: stopped[0], progress=lambda value: stopped.__setitem__(0, True))
        self.assertEqual((result['requests'], result['pages'], result['status']), (1, 1, 'stopped'))
        self.assertEqual(catalogue.snapshot(self.profile)['count'], 1)

    def test_switch_off_or_gate_loss_during_gap_starts_no_second_request(self):
        def sleep(seconds):
            self.now += seconds
            self.allowed = False
        result = self.run_round(sleep=sleep)
        self.assertEqual((result['requests'], result['status']), (1, 'not-allowed'))
        stream_providers.save(self.profile, {'uindex': {'off': True}})
        self.calls.clear()
        self.run_round(wall=lambda: 3000)
        self.assertEqual(self.calls, [])

    def test_refusal_keeps_catalogue_and_records_retry_after(self):
        result = self.run_round(fetch=lambda *a, **k: {'status': 429, 'headers': {'retry-after': '3600'}})
        self.assertEqual((result['status'], result['requests']), ('refused', 1))
        self.assertEqual(refresh.state(self.profile)['not_before'], 4600)

    def test_late_reply_is_not_imported(self):
        def fetch(*args, **kwargs):
            self.now += 21
            return {'status': 200, 'body': html()}
        result = self.run_round(fetch=fetch)
        self.assertEqual(result['pages'], 0)
        self.assertEqual(catalogue.snapshot(self.profile)['count'], 0)

    def test_automatic_is_opt_in_and_malformed_state_does_not_enable_it(self):
        self.assertFalse(refresh.state(self.profile)['enabled'])
        refresh.update(self.profile, lambda value: value.update(enabled='yes', cursor='bad', stop=None))
        self.assertFalse(refresh.state(self.profile)['enabled'])
        self.assertEqual(refresh.state(self.profile)['cursor'], 0)
        refresh.stop(self.profile)
        self.assertEqual(refresh.state(self.profile)['stop'], 1)


if __name__ == '__main__':
    unittest.main()
