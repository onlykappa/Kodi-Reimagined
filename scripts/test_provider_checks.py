"""Manual health checks and address discovery: deterministic one-provider flow."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import provider_checks as checks
import provider_addresses
import stream_providers as providers


class Check(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile, self.events = folder.name, []
        self.adapter, self.fetch = mock.Mock(), mock.Mock()

    def run_check(self, **kwargs):
        return checks.check(self.profile, 'torlock', self.adapter, self.fetch,
                            say=lambda *a: self.events.append(a), **kwargs)

    def test_a_site_that_changed_is_searched_for_and_a_refusal_never_is(self):
        for record, asked in (({'state': 'broken', 'verdict': 'changed'}, 1), ({'state': 'broken', 'verdict': 'no-match'}, 0),
                              ({'state': 'blocked', 'verdict': 'refuses'}, 0), ({'state': 'failed', 'kind': 'offline', 'verdict': 'refuses'}, 0)):
            with mock.patch.object(providers, 'run_check', return_value=record), mock.patch.object(provider_addresses, 'repair', return_value={'status': 'not-found'}) as finder:
                self.run_check()
                self.assertEqual(finder.call_count, asked, record)

    def test_how_the_address_search_ended_is_logged_and_said(self):
        record = {'state': 'failed', 'kind': 'offline'}
        for status, words in (('not-found', 'No new address was found'), ('offline', 'could not run'), ('known-working', 'current address is kept')):
            self.events = []
            with mock.patch.object(providers, 'run_check', return_value=record), mock.patch.object(provider_addresses, 'repair', return_value={'status': status}):
                _row, note = self.run_check()
            self.assertIn(words, note)
            self.assertIn(('torlock', 'address-result', status), self.events)

    def test_working_check_does_not_search_for_another_address(self):
        with mock.patch.object(providers, 'run_check', return_value={'state': 'working'}) as health, mock.patch.object(provider_addresses, 'repair') as finder:
            row, note = self.run_check()
            self.assertEqual(row['state'], 'working')
            health.assert_called_once()
            finder.assert_not_called()

    def test_failed_health_then_applied_address_then_recheck_in_order(self):
        order = []
        def health(*args, **kwargs):
            order.append('health')
            return {'state': 'failed', 'kind': 'expired'} if len(order) == 1 else {'state': 'working'}
        def address(*args, **kwargs):
            order.append('address')
            return {'applied': True}
        with mock.patch.object(providers, 'run_check', side_effect=health), mock.patch.object(provider_addresses, 'repair', side_effect=address):
            row, note = self.run_check()
        self.assertEqual(order, ['health', 'address', 'health'])
        self.assertEqual(row['state'], 'working')
        self.assertIn('new address', note)
        self.assertEqual([e[1] for e in self.events], ['health-start', 'health-result', 'address-start', 'address-result', 'address-applied', 'recheck-result'])

    def test_empty_accounts_and_refusals_are_not_changed_addresses(self):
        for row in ({'state': 'broken'}, {'state': 'blocked', 'kind': 'refused'}, {'state': 'failed', 'kind': 'account-required'}):
            with mock.patch.object(providers, 'run_check', return_value=row), mock.patch.object(provider_addresses, 'repair') as finder:
                self.run_check()
                finder.assert_not_called()

    def test_off_and_server_wait_preserve_health_without_io(self):
        with mock.patch.object(providers, 'run_check') as health, mock.patch.object(provider_addresses, 'repair') as finder:
            providers.set_off(self.profile, 'torlock', True)
            self.run_check()
            providers.set_off(self.profile, 'torlock', False)
            with mock.patch.object(providers, 'asked_until', return_value=9999999999):
                self.run_check()
            health.assert_not_called()
            finder.assert_not_called()

    def test_stop_before_or_after_health_does_not_start_discovery(self):
        with mock.patch.object(providers, 'run_check') as health, mock.patch.object(provider_addresses, 'repair') as finder:
            self.run_check(cancel=lambda: True)
            health.assert_not_called()
            self.run_check(cancel=mock.Mock(side_effect=[False, True]))
            finder.assert_not_called()

    def test_no_verified_candidate_keeps_the_failed_health_result(self):
        row = {'state': 'failed', 'kind': 'offline'}
        with mock.patch.object(providers, 'run_check', return_value=row) as health, mock.patch.object(provider_addresses, 'repair', return_value={'status': 'not-found'}):
            result, note = self.run_check()
            self.assertEqual(result, row)
            self.assertIn('kept', note)
            health.assert_called_once()

    def test_repair_uses_the_same_address_flow(self):
        with mock.patch.object(providers, 'repair', return_value=(0, {'state': 'working'})) as repair, mock.patch.object(provider_addresses, 'repair') as finder:
            self.run_check(repair=True)
            repair.assert_called_once()
            finder.assert_not_called()

    def test_canceled_manual_check_does_not_replace_previous_result(self):
        old = {'state': 'working', 'at': 1, 'found': 5, 'off': False}
        providers.save(self.profile, {'torlock': old})
        with mock.patch.object(providers, 'check', return_value={'state': 'failed', 'kind': 'canceled'}):
            self.assertEqual(providers.run_check(self.profile, 'torlock', self.adapter, self.fetch), old)
        self.assertEqual(providers.load(self.profile)['torlock'], old)


if __name__ == '__main__':
    unittest.main()
