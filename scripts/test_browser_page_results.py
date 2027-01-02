"""Offline schema/import/checker tests; never calls Chrome or an external site."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os as _os, sys as _sys
_sys.path.append(_os.path.dirname(_os.path.abspath(__file__)))
import engine_fence
import datetime
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import browser_page_results as bridge
import stream_providers as providers
import provider_candidate_uindex

NOW = 1800000000


def payload():
    return {'version': 2, 'kind': 'uindex-browser-scan', 'source_origin': 'https://uindex.org',
            'source_path': '/search.php', 'checked_at': datetime.datetime.fromtimestamp(NOW, datetime.timezone.utc).isoformat(),
            'page_cap': 5, 'pages_read': 1, 'pages': [{'state': 'readable'}], 'requests': 0,
            'query': {'search': 'Ubuntu'}, 'stop_reason': 'no-next-page', 'complete': True,
            'more_available': False, 'count': 1, 'rows': [{'name': 'Ubuntu 24.04 ISO',
            'torrent_hash': '1' * 40, 'seeders': 3, 'seeders_known': True, 'size_text': '2.5 GB'}]}


class Imported(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile = folder.name

    def test_only_metadata_survives_import(self):
        data = payload()
        data['cookies'] = [{'name': 'example', 'value': 'not-exported'}]
        data['rows'][0]['headers'] = {'Example': 'not-exported'}
        self.assertTrue(bridge.import_scan(self.profile, data, now=NOW))
        saved = Path(bridge.path(self.profile)).read_text()
        self.assertNotIn('cookies', saved)
        self.assertNotIn('headers', saved)
        self.assertEqual(bridge.load(self.profile, now=NOW)['rows'][0]['size'], 2.5 * 1024 ** 3)

    def test_stale_observation_cannot_replace_current_check(self):
        bridge.import_scan(self.profile, payload(), now=NOW)
        self.assertIsNone(bridge.check_record(self.profile, now=NOW + 121))

    def test_stopped_scan_never_overwrites_previous_cache(self):
        bridge.import_scan(self.profile, payload(), now=NOW)
        before = Path(bridge.path(self.profile)).read_bytes()
        data = payload()
        data['stop_reason'] = 'stopped'
        self.assertFalse(bridge.import_scan(self.profile, data, now=NOW))
        self.assertEqual(Path(bridge.path(self.profile)).read_bytes(), before)

    def test_bad_origin_count_hash_and_limits_are_rejected(self):
        for key, value in [('source_origin', 'https://example.org'), ('count', 2),
                           ('page_cap', 500), ('requests', 8), ('count', True)]:
            data = payload()
            data[key] = value
            with self.assertRaises(ValueError):
                bridge.import_scan(self.profile, data, now=NOW)
        data = payload()
        data['rows'][0]['torrent_hash'] = '0' * 40
        with self.assertRaises(ValueError):
            bridge.validate(data, NOW)

    def test_unknown_seeders_do_not_become_playable_proof(self):
        data = payload()
        data['rows'][0]['seeders_known'] = False
        data['rows'][0]['seeders'] = None
        clean = bridge.validate(data, NOW)
        self.assertEqual((clean['rows'][0]['seeders'], clean['rows'][0]['seeders_known']), (0, False))

    def test_next_page_refusal_keeps_reader_evidence(self):
        data = payload()
        data['stop_reason'] = 'verification-needed'
        data['complete'] = False
        bridge.import_scan(self.profile, data, now=NOW)
        record = bridge.check_record(self.profile, now=NOW)
        self.assertEqual((record['result'], record['evidence']['reader']), ('Refuses us', 'working'))

    def test_cancelled_check_does_not_read_a_browser_record(self):
        bridge.import_scan(self.profile, payload(), now=NOW)
        self.assertIsNone(bridge.check_record(self.profile, now=NOW, cancel=lambda: True))

    def test_normal_checker_preserves_switches_extensions_and_other_providers(self):
        providers.save(self.profile, {'uindex': {'off': True, 'dl_off': True, 'owner_field': 42}, 'other': {'found': 7}})
        bridge.import_scan(self.profile, payload(), now=NOW)
        adapter = provider_candidate_uindex.UIndex()
        with mock.patch.object(providers, 'check', side_effect=AssertionError('Network check should not run')):
            record = providers.run_check(self.profile, 'uindex', adapter, lambda *a: self.fail('Network'), now=NOW)
        self.assertEqual((record['off'], record['dl_off'], record['owner_field']), (True, True, 42))
        self.assertEqual((record['result'], record['found'], record['evidence']['requests']), ('Working', 1, 0))
        self.assertEqual(providers.load(self.profile)['other'], {'found': 7})

    def test_candidates_still_need_existing_identity_and_availability_checks(self):
        bridge.import_scan(self.profile, payload(), now=NOW)
        self.assertEqual(len(bridge.matching_rows(self.profile, {'title': 'Ubuntu'}, now=NOW)), 1)
        self.assertEqual(bridge.matching_rows(self.profile, {'title': 'Unrelated'}, now=NOW), [])
        historical = bridge.matching_rows(self.profile, {'title': 'Ubuntu'}, now=NOW + 601)
        self.assertEqual(len(historical), 1)
        self.assertEqual((historical[0]['seeders'], historical[0]['seeders_known'], historical[0]['browser_metadata_only']), (0, False, True))

    def test_browser_retry_after_is_preserved(self):
        data = payload()
        data.update(stop_reason='rate-limited', retry_after_seconds=600)
        bridge.import_scan(self.profile, data, now=NOW)
        self.assertEqual(bridge.check_record(self.profile, now=NOW)['wait_until'], NOW + 600)

    def test_imported_dom_cannot_be_a_network_outage_control(self):
        import check_verdict
        bridge.import_scan(self.profile, payload(), now=NOW)
        records = {'uindex': bridge.check_record(self.profile, now=NOW),
                   'live': {'at': NOW, 'state': 'working'},
                   'silent': {'at': NOW, 'state': 'failed', 'verdict': 'no-answer'}}
        check_verdict.settle(records)
        self.assertEqual(records['silent']['comparison_count'], 1)
        self.assertEqual(records['silent']['network_result'], 'inconclusive')

    def test_larger_version_three_coverage_does_not_enlarge_health_network_budget(self):
        data=payload()
        data.update(version=3,mode='all',page_cap=100,pages_read=10,pages=[{}]*10,requests=9,complete=False,stop_reason='page-cap')
        self.assertTrue(bridge.import_scan(self.profile,data,now=NOW))
        record=bridge.check_record(self.profile,now=NOW)
        self.assertEqual((record['evidence']['requests'],record['evidence']['browser_requests']), (0,9))

    def test_mode_and_hundred_page_bound_are_validated(self):
        for mode,cap in [('forever',100),('all',101)]:
            data=payload()
            data.update(version=3,mode=mode,page_cap=cap)
            with self.assertRaises(ValueError):bridge.validate(data,NOW)


if __name__ == '__main__':
    unittest.main()
