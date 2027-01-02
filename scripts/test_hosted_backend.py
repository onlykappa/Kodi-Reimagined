"""Hosted board data, stable switches and repair outcomes; offline only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import hosted_backend as backend
import hosted_providers as hp
import hosted_service_address as address


class Hosted(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile = self.temp.name
        patch = mock.patch.object(hp, 'not_asked_because', return_value='')
        patch.start()
        self.addCleanup(patch.stop)

    def test_master_off_retains_ten_individual_switches_and_reports_effective_state(self):
        hp.set_off(self.profile, hp.EXTRA_HTTP[0], True)
        hp.set_off(self.profile, 'sootio', True)
        rows = hp.state(self.profile, now=100)['rows']
        children = [row for row in rows if row['key'] in hp.EXTRA_HTTP]
        self.assertEqual(len(children), 10)
        self.assertTrue(all(not row['asked'] and not row['effective_enabled'] for row in children))
        self.assertTrue(all(row['state'] == 'off' for row in children))
        self.assertEqual(sum(row['own_enabled'] for row in children), 9)
        hp.set_off(self.profile, 'sootio', False)
        self.assertEqual(sum(row['own_enabled'] for row in hp.state(self.profile, 100)['rows'] if row['key'] in hp.EXTRA_HTTP), 9)

    def test_remaining_seconds_are_bounded_and_facts_are_preserved(self):
        record = {'at': 50, 'state': 'working', 'until': 130.1, 'found': 2, 'first': 3.2,
                  'type': 'movie', 'title': 'Example', 'owner_field': 'keep'}
        hp.save(self.profile, {'111477': record})
        state = hp.state(self.profile, now=100)
        row = next(row for row in state['rows'] if row['key'] == '111477')
        self.assertEqual(row['rest_seconds'], 31)
        self.assertEqual(row['state'], 'resting')
        self.assertEqual(row['last_check'], {'checked_at': 50, 'test_type': 'movie', 'title': 'Example',
                                             'files_found': 2, 'seconds_to_first_file': 3.2})
        self.assertEqual(row['record']['owner_field'], 'keep')
        self.assertEqual(state['counts']['not_checked'], 14)
        self.assertEqual(backend.facts('111477', dict(record, until=10 ** 10), self.profile, now=100)['rest_seconds'], 86400)

    def test_a_rest_a_play_was_told_is_shown_and_a_spent_day_is_told_apart(self):
        """The stream search keeps its rests in its own file: the page said "Working" while the site had used up its day."""
        import stremio_source as ss
        store, base = ss.state_path(self.profile), ss.stremio_111477.ENDPOINT[0]
        self.addCleanup(ss._rest.clear)
        now = 1798550060 // 86400 * 86400 + 80000
        hp.save(self.profile, {'111477': {'at': now - 50, 'state': 'working', 'found': 2}})
        for seconds, spent in ((900, False), (86400 - 80000 + 60, True)):
            with mock.patch.object(ss, 'wall', return_value=now):
                ss.rest_endpoint(base, seconds, store=store)
                row = next(r for r in hp.state(self.profile, now=now)['rows'] if r['key'] == '111477')
                asked = []
                hp.check(self.profile, '111477', fetch=lambda *a, **k: asked.append(a), now=now)
            self.assertEqual((row['reason_code'], row['rest_until'], row['used_up'], asked), ('resting', now + seconds, spent, []))
        other = next(r for r in hp.state(self.profile, now=now)['rows'] if r['key'] == 'archive')
        self.assertEqual((other['rest_until'], other['used_up']), (0, False))

    def test_counts_and_dual_routes_count_only_ten_named_sites_as_sources(self):
        hp.save(self.profile, {'4khdhub': {'at': 10, 'state': 'working'},
                              'archive': {'at': 10, 'state': 'failed'}, 'sootio': {'off': True}})
        value = hp.state(self.profile, now=100)
        self.assertEqual(value['counts'], {'working': 1, 'need_a_look': 1, 'not_checked': 1, 'off': 11, 'sources': 10})
        self.assertEqual({row['key'] for row in value['rows'] if row['two_ways']}, {'4khdhub', 'archive', '111477'})
        self.assertEqual(value['sootio_address'], 'https://sooti.click')

    def test_one_reason_is_derived_without_inventing_progress(self):
        for record, expected in (
                ({}, 'not-checked'),
                ({'at': 10, 'state': 'failed', 'kind': 'timeout'}, 'timeout'),
                ({'at': 10, 'state': 'failed', 'kind': 'unsupported'}, 'unsupported'),
                ({'at': 10, 'state': 'failed', 'kind': 'account-required'}, 'account-required'),
                ({'at': 10, 'state': 'blocked', 'kind': 'account-required', 'verdict': 'refuses'}, 'account-required'),
                ({'at': 10, 'state': 'failed', 'verdict': 'no-answer', 'evidence': {'http': 503}}, 'no-answer'),
                ({'at': 10, 'state': 'failed', 'verdict': 'changed'}, 'unsupported'),
                ({'at': 10, 'state': 'checking'}, 'checking'),
                ({'at': 10, 'state': 'blocked', 'evidence': {'http': 429}}, 'file-host-refused'),
                ({'at': 10, 'state': 'failed'}, 'no-test-title')):
            with self.subTest(expected=expected):
                value = backend.facts('111477', record, self.profile, now=100)
                self.assertEqual(value['reason_code'], expected)
                self.assertNotIn('progress', value)
        self.assertEqual(backend.facts('111477', {}, self.profile, 100, checking=True)['reason_code'], 'checking')

    def response(self, status=200, final='https://sooti.click/manifest.json', identity=address.IDENTITY):
        return {'status': status, 'headers': {}, 'final': final,
                'body': json.dumps({'id': identity, 'resources': ['stream'], 'types': ['movie']})}

    def test_repair_reports_repaired_with_validated_address(self):
        with mock.patch.object(hp, 'check', return_value=('', {'at': 100, 'state': 'working'})):
            value = hp.repair_result(self.profile, 'sootio', fetch=mock.Mock(return_value=self.response()), now=100)
        self.assertEqual((value['outcome'], value['address']), ('repaired', 'https://sooti.click'))

    def test_unreviewed_redirect_or_manifest_refusal_is_not_trusted_with_wait(self):
        for reply in (self.response(final='https://unreviewed.example/manifest.json'),
                      self.response(status=429), self.response(identity='wrong.fixture')):
            hp.save(self.profile, {'sootio': {'at': 10, 'state': 'working', 'title': 'Keep title'}})
            with mock.patch.object(hp, 'check') as check:
                value = hp.repair_result(self.profile, 'sootio', fetch=mock.Mock(return_value=reply), now=100)
            self.assertEqual(value['outcome'], 'not-trusted')
            self.assertEqual(value['address'], 'https://sooti.click')
            self.assertEqual((value['record']['at'], value['record']['title']), (10, 'Keep title'))
            self.assertEqual(value['record']['until'], 1000)
            check.assert_not_called()

    def test_no_answer_is_failed_and_stop_keeps_old_results(self):
        with mock.patch.object(hp, 'check', return_value=('', {'at': 100, 'state': 'failed'})):
            value = hp.repair_result(self.profile, 'sootio', fetch=mock.Mock(return_value={'status': 0}), now=100)
        self.assertEqual(value['outcome'], 'failed')
        old = {'at': 10, 'state': 'working', 'title': 'Keep title'}
        hp.save(self.profile, {'sootio': old})
        stopped = threading.Event()
        def check(*args, **kwargs):
            hp.save(self.profile, {'sootio': {'at': 100, 'state': 'failed'}})
            stopped.set()
            return '', {'at': 100, 'state': 'failed'}
        with mock.patch.object(hp, 'check', side_effect=check):
            value = hp.repair_result(self.profile, 'sootio', fetch=mock.Mock(return_value=self.response()),
                                     now=100, stop=stopped.is_set)
        self.assertTrue(value['stopped'])
        self.assertEqual(hp.load(self.profile)['sootio'], old)


if __name__ == '__main__':
    unittest.main()
