"""Regression cases for Windows hosted scheduling and Sootio address repair."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_fence  # noqa: F401
import shared_files
sys.path.insert(0, str(shared_files.LIB))
import hosted_sources as hs
import hosted_providers as hp
import hosted_service_address as address
import proven_addresses
import stremio_source as ss
import stremio_111477 as operator


class Addresses(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.profile = temporary.name

    def response(self, url='https://sooti.click/manifest.json', identity=address.IDENTITY, status=200):
        return {'status': status, 'final': url, 'headers': {}, 'body': json.dumps({
            'id': identity, 'types': ['movie', 'series'], 'resources': ['stream']})}

    def test_current_default_is_the_verified_new_service(self):
        self.assertEqual(ss.CANDIDATE[0], 'https://sooti.click')

    def test_repair_updates_the_shared_origin_memory_without_claiming_playback(self):
        proven_addresses.note(self.profile, address.MEMORY, 'sooti.info')
        fetch = mock.Mock(return_value=self.response())
        result = address.refresh(self.profile, fetch)
        self.assertEqual(result['status'], 'service-reachable')
        self.assertEqual(address.base(self.profile), 'https://sooti.click')
        self.assertEqual(hp._endpoint('sootio', self.profile)[0], 'https://sooti.click')
        self.assertEqual(result['requests'], 1)

    def test_unreviewed_redirect_and_wrong_identity_are_not_adopted(self):
        for response in (self.response('https://other.example/manifest.json'), self.response(identity='other')):
            with self.subTest(response=response):
                result = address.refresh(self.profile, mock.Mock(return_value=response))
                self.assertNotEqual(result['status'], 'service-reachable')
                self.assertEqual(proven_addresses.known(self.profile, address.MEMORY), [])

    def test_refusal_does_not_try_an_alternate_domain(self):
        fetch = mock.Mock(return_value=self.response(status=429))
        self.assertEqual(address.refresh(self.profile, fetch)['status'], 'refused')
        self.assertEqual(fetch.call_count, 1)

    def test_stop_starts_no_manifest_request(self):
        fetch = mock.Mock()
        self.assertEqual(address.refresh(self.profile, fetch, cancel=lambda: True)['status'], 'stopped')
        fetch.assert_not_called()

    def test_repair_refusal_saves_cooldown_without_retrying_the_check(self):
        hp.save(self.profile, {'sootio': {'custom_field': 'keep'}})
        fetch = mock.Mock(return_value=self.response(status=429))
        with mock.patch.object(hp, 'not_asked_because', return_value=''), mock.patch.object(hp, 'check') as check:
            record = hp.repair(self.profile, 'sootio', fetch=fetch, now=100)[1]
        self.assertEqual((record['state'], record['until'], record['custom_field']), ('blocked', 1000, 'keep'))
        check.assert_not_called()
        self.assertEqual(fetch.call_count, 1)

    def test_check_stop_keeps_the_old_record_and_starts_no_request(self):
        old = {'at': 10, 'state': 'working', 'custom_field': 'keep'}
        hp.save(self.profile, {'sootio': old})
        fetch = mock.Mock()
        with mock.patch.object(hp, 'not_asked_because', return_value=''):
            self.assertEqual(hp.check(self.profile, 'sootio', fetch=fetch, stop=lambda: True)[1], old)
        fetch.assert_not_called()
        self.assertEqual(hp.load(self.profile)['sootio'], old)

    def test_repaired_legacy_origin_is_used_by_checks_and_normal_scans(self):
        responses = [self.response(status=0), self.response(url='https://sooti.info/manifest.json')]
        address.refresh(self.profile, mock.Mock(side_effect=responses))
        self.assertEqual(hp._endpoint('sootio', self.profile)[0], 'https://sooti.info')
        self.assertEqual(ss.configured_endpoints(self.profile)[0][0], 'https://sooti.info')

    def test_repair_preserves_saved_fields_and_passes_stop_through(self):
        old = {'at': 10, 'state': 'failed', 'custom_field': 'keep'}
        hp.save(self.profile, {'sootio': old})
        with mock.patch.object(hp, 'not_asked_because', return_value=''), \
                mock.patch.object(address, 'refresh', return_value={'status': 'service-reachable'}) as refresh, \
                mock.patch.object(hp, 'check', return_value=('', old)) as check:
            stop = lambda: False
            hp.repair(self.profile, 'sootio', fetch=object(), stop=stop)
        refresh.assert_called_once()
        self.assertIs(refresh.call_args[1]['cancel'], stop)
        self.assertEqual(hp.load(self.profile)['sootio']['custom_field'], 'keep')
        self.assertIs(check.call_args[1]['stop'], stop)


class Deadlines(unittest.TestCase):
    def test_native_budget_is_not_reduced_when_both_service_switches_are_off(self):
        import free_http
        seen = []

        def native(want, fetch, cancel, deadline, clock, say):
            seen.append(deadline)
            return {'url': 'https://example.org/film.mp4'}
        with mock.patch.object(free_http, 'check', return_value=(free_http.OK, '')), \
                mock.patch.object(free_http, 'p2p_state', return_value='off'), \
                mock.patch.object(hp, 'is_on', side_effect=lambda key, profile=None: key in ('4khdhub', 'archive')), \
                mock.patch.object(hs, 'scan_4khdhub', side_effect=native):
            hs._scan({'media_type': 'movie', 'title': 'Night of the Living Dead', 'year': 1968},
                     mock.Mock(), None, None, lambda: 0, 30, lambda: 0, '', False, windows=True)
        self.assertEqual(seen, [30])

    def test_in_flight_socket_count_is_bounded(self):
        entered, release = threading.Event(), threading.Event()

        def fetch(url, **options):
            entered.set()
            release.wait(2)
            return {'status': 200, 'body': '', 'headers': {}}
        results = []
        with mock.patch.object(hs, '_HTTP_SLOTS', threading.BoundedSemaphore(1)):
            bounded = hs.bounded_fetch(fetch, lambda: False, time.monotonic() + 1)
            first = threading.Thread(target=lambda: results.append(bounded('https://example.org/first')))
            first.start()
            try:
                self.assertTrue(entered.wait(.5))
                self.assertEqual(bounded('https://example.org/second')['error'], 'Busy')
            finally:
                release.set()
                first.join(2)
        self.assertEqual(results[0]['status'], 200)

    def test_file_host_rate_limit_prevents_another_object_on_the_same_host(self):
        self.addCleanup(hs._file_waits.clear)
        fetch = mock.Mock(return_value={'status': 429, 'headers': {'retry-after': '120'}})
        self.assertIsNone(hs.check_file('https://limited.example/one.mp4', '', fetch, gate=True))
        self.assertIsNone(hs.check_file('https://limited.example/two.mp4', '', fetch, gate=True))
        self.assertEqual(fetch.call_count, 1)

    def test_stopping_bounded_call_does_not_send_the_next_request(self):
        stopped = threading.Event()
        calls = []

        def fetch(url, **options):
            calls.append(url)
            stopped.set()
            return {'status': 200, 'body': '', 'headers': {}}
        bounded = hs.bounded_fetch(fetch, stopped.is_set, time.monotonic() + 1)
        with self.assertRaises(hs.Stop):
            bounded('https://example.org/first')
        with self.assertRaises(hs.Stop):
            bounded('https://example.org/second')
        self.assertEqual(calls, ['https://example.org/first'])

    def test_native_get_clamps_timeout_and_discards_late_response(self):
        clock = [1.0]
        seen = []

        def fetch(url, **options):
            seen.append(options['timeout'])
            clock[0] = 3.0
            return {'status': 200, 'body': '', 'headers': {}}
        with self.assertRaises(hs.Stop):
            hs._get(fetch, 'https://example.org/', lambda: False, 2.0, lambda: clock[0])
        self.assertLessEqual(seen[0], 1.0)

    def test_blocking_fetch_does_not_hold_the_windows_phase_open(self):
        release = threading.Event()
        self.addCleanup(release.set)

        def fetch(url, **options):
            release.wait(2)
            return {'status': 200, 'body': '', 'headers': {}}
        started = time.monotonic()
        bounded = hs.bounded_fetch(fetch, lambda: False, started + .1, time.monotonic)
        with self.assertRaises(hs.Stop):
            bounded('https://example.org/')
        self.assertLess(time.monotonic() - started, .7)

    def test_windows_addon_plan_prioritizes_operator_and_reserves_sootio_time(self):
        plan = ss.windows_endpoints('')
        self.assertEqual(plan[0][2]['site'], '111477')
        self.assertEqual(plan[0][2]['reserve_after'], 6)
        self.assertEqual(plan[1][0], 'https://sooti.click')

    def test_windows_keeps_time_for_sootio_whenever_it_may_be_asked(self):
        import free_http
        for state, seconds in (('off', 6), ('on', 6), ('unknown', 0)):      # with P2P on too: its web files (T4)
            with mock.patch.object(free_http, 'p2p_state', return_value=state):
                self.assertEqual(ss.windows_endpoints('')[0][2]['reserve_after'], seconds, state)

    def test_stale_probe_result_cannot_pass_after_deadline(self):
        now = [0.0]

        def probe(*args):
            now[0] = 5
            return {'status': 206, 'headers': {'content-type': 'video/mp4'}, 'body': 'x'}
        result = ss.endpoint_probe(probe, {}, deadline=1, clock=lambda: now[0])('https://example.org/file')
        self.assertEqual(result['status'], 0)
        self.assertEqual(result['error'], 'stopped')


class InHandAtTheLimit(unittest.TestCase):
    """Nothing already verified or answered is thrown away because the time limit has just passed."""

    def test_a_verified_file_is_kept_when_another_listed_one_hangs_to_the_limit(self):
        listed = [{'url': 'https://slow.example.com/a.mkv', 'quality': '1080p', 'name': 'a'},
                  {'url': 'https://good.example.com/b.mkv', 'quality': '720p', 'name': 'b'}]

        def probe(url, headers=None, byte_range=None, timeout=5, read=1):
            if 'slow' in url:
                time.sleep(min(timeout, 9))
                return {'status': 0, 'headers': {}, 'body': '', 'error': 'TimeoutError'}
            return {'status': 206, 'headers': {'content-type': 'video/x-matroska', 'content-range': 'bytes 0-0/2000000000'}, 'body': ''}

        import free_http
        with mock.patch.object(ss, 'ask', return_value=(listed, [])), mock.patch.object(hp, 'is_on', return_value=True), \
                mock.patch.object(free_http, 'fallback_check', return_value=(free_http.OK, '')):
            found = ss.scan({'title': 'A', 'year': 2020, 'type': 'movie', 'imdb': 'tt1'}, endpoints=[('https://addon.example.org', {}, {'site': '111477'})],
                            fetch=lambda *a, **k: {}, probe=probe, deadline=time.monotonic() + 2)
        self.assertEqual([item['url'] for item in found], ['https://good.example.com/b.mkv'])

    def test_an_answer_inside_the_limit_counts_even_when_looked_at_after_it(self):
        asker, answered = threading.current_thread(), threading.Event()

        def clock():      # the answering thread is inside the limit; the asking one only looks again after it
            return 3.0 if answered.is_set() and threading.current_thread() is asker else 1.0

        def fetch(url, **options):
            answered.set()
            return {'status': 200, 'body': 'x', 'headers': {}}
        self.assertEqual(hs.bounded_fetch(fetch, None, 2.0, clock)('https://example.org/')['body'], 'x')

    def test_a_lane_that_ends_just_after_the_limit_still_hands_over_its_file(self):
        deadline = time.monotonic() + .3

        def late(_notes):
            time.sleep(max(0, deadline + .15 - time.monotonic()))
            return {'url': 'https://good.example.com/b.mkv'}
        found = hs._side_by_side([('addon', late, 0.0)], lambda: False, deadline, time.monotonic, lambda text: None, {})
        self.assertEqual(found['url'], 'https://good.example.com/b.mkv')

    def test_a_service_answer_that_arrives_at_the_limit_is_still_read(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        now = [0.0]

        def fetch(url, **options):
            now[0] = 10.0
            return {'status': 200, 'final': url, 'headers': {}, 'body': json.dumps({'id': address.IDENTITY, 'types': ['movie'], 'resources': ['stream']})}
        result = address.refresh(temporary.name, fetch, clock=lambda: now[0])
        self.assertEqual((result['status'], result['requests']), ('service-reachable', 1))


if __name__ == '__main__':
    unittest.main()
