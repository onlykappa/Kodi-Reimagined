"""Offline native protocol, queue, cancellation and metadata transport tests."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import datetime
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(shared_files.LIB))
import browser_native_bridge as bridge
import chrome_metadata_host as native
import shared_link_catalog
import provider_candidate_uindex
import stream_providers
import torrent_gate


def observation():
    return {'source_origin': 'https://uindex.org', 'source_path': '/search.php', 'state': 'readable',
            'http': 200, 'checked_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'rows': [{'name': 'Ubuntu 24.04 ISO', 'torrent_hash': '1' * 40, 'size_text': '2.5 GB',
                      'seeders': 5, 'seeders_known': True}], 'count': 1}


class Native(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = temp.name
        self.store = bridge.Store(self.profile)
        self.url = 'https://uindex.org/search.php?search=Ubuntu&c=0'

    def test_only_approved_origin_paths_without_sensitive_query_keys(self):
        for bad in ('https://uindex.org.evil.invalid/', 'http://uindex.org/', 'https://uindex.org:444/',
                    'https://user@uindex.org/', 'https://uindex.org/%2fother',
                    'https://uindex.org/search.php?%74oken=x', 'https://uindex.org/#x'):
            self.assertFalse(bridge.approved(bad))
        self.assertTrue(bridge.approved(self.url))

    def test_connected_provider_check_uses_this_branch_permission_gate(self):
        self.store.poll(True)
        answer = {'at': time.time(), 'kind': 'canceled'}
        adapter = provider_candidate_uindex.UIndex()
        with mock.patch.object(bridge, 'routed_fetch', return_value=object()) as route, \
                mock.patch.object(stream_providers, 'check', return_value=answer):
            stream_providers.run_check(self.profile, 'uindex', adapter, object(), browser=True)
        self.assertIs(route.call_args[0][3], torrent_gate.may_search)
        self.assertFalse(answer['network_comparison_eligible'])

    def test_configured_chrome_does_not_force_normal_checks_through_browser(self):
        self.store.poll(True)
        with mock.patch.object(bridge, 'routed_fetch') as route, \
                mock.patch.object(stream_providers, 'check', return_value={'at': time.time(), 'kind': 'canceled'}):
            stream_providers.run_check(self.profile, 'uindex', provider_candidate_uindex.UIndex(), object())
        route.assert_not_called()

    def test_queue_claim_is_once_and_metadata_never_becomes_arbitrary_html(self):
        host = native.Host(self.profile)
        job = self.store.submit(self.url, 10)
        claimed = host.handle({'type': 'poll', 'ready': True})['job']
        self.assertEqual(claimed['id'], job)
        self.assertIsNone(host.handle({'type': 'poll', 'ready': True})['job'])
        value = observation()
        value['cookies'] = [{'name': 'discard', 'value': 'discard'}]
        self.assertTrue(host.handle({'type': 'result', 'job': job, 'value': value})['accepted'])
        saved = self.store.status(job)['result']
        self.assertNotIn('cookies', saved)
        self.assertEqual(shared_link_catalog.snapshot(self.profile)['count'], 1)

    def test_expired_permit_cannot_claim_or_finish(self):
        job = self.store.submit(self.url, 20, now=100)
        self.assertIsNone(self.store.poll(True, now=103)['job'])
        self.assertFalse(self.store.finish(job, observation(), now=103))

    def test_cancel_rejects_a_late_browser_reply(self):
        job = self.store.submit(self.url, 10)
        self.store.poll(True)
        self.store.cancel(job)
        self.assertFalse(self.store.finish(job, observation()))
        self.assertIsNone(self.store.status(job)['result'])

    def test_deadline_stops_an_active_job(self):
        job = self.store.submit(self.url, 1, now=100)
        self.store.poll(True, now=100)
        self.assertFalse(self.store.allowed(job, now=102))

    def test_readiness_expires(self):
        self.store.poll(True, now=100)
        self.assertTrue(self.store.ready(now=102))
        self.assertFalse(self.store.ready(now=104))

    def test_protocol_handles_multiple_frames_and_has_no_stdout_logging(self):
        incoming = io.BytesIO()
        native.write_message(incoming, {'id': 1, 'type': 'poll', 'ready': False})
        native.write_message(incoming, {'id': 2, 'type': 'invalid'})
        incoming.seek(0)
        outgoing = io.BytesIO()
        native.serve(self.profile, incoming, outgoing)
        outgoing.seek(0)
        self.assertTrue(native.read_message(outgoing)['ok'])
        self.assertFalse(native.read_message(outgoing)['ok'])
        self.assertIsNone(native.read_message(outgoing))

    def test_protocol_rejects_truncated_and_oversize_frames(self):
        for raw in (b'x', struct.pack('=I', native.MAX_MESSAGE + 1), struct.pack('=I', 10) + b'{}'):
            with self.assertRaises(ValueError):
                native.read_message(io.BytesIO(raw))

    def test_opted_in_disconnected_bridge_uses_existing_fetch(self):
        fallback = mock.Mock(return_value='normal')
        self.assertEqual(bridge.routed_fetch(self.profile, fallback)(self.url, 1), 'normal')
        fallback.assert_called_once()

    def test_connected_transport_round_trips_real_reader_fields(self):
        self.store.poll(True)
        host = native.Host(self.profile)
        done = threading.Event()

        def worker():
            while not done.wait(.01):
                job = host.handle({'type': 'poll', 'ready': True})['job']
                if job:
                    host.handle({'type': 'result', 'job': job['id'], 'value': observation()})
                    break
        thread = threading.Thread(target=worker)
        thread.start()
        try:
            fallback = mock.Mock(side_effect=AssertionError('No direct network permitted'))
            text = bridge.routed_fetch(self.profile, fallback)(self.url, 2)
            row = provider_candidate_uindex.UIndex().parse(text, {})[0]
            self.assertEqual((row['torrent_hash'], row['seeders'], row['size']), ('1' * 40, 5, 2.5 * 1024 ** 3))
        finally:
            done.set()
            thread.join(3)

    def test_stop_cancels_waiting_job(self):
        self.store.poll(True)
        stopped = threading.Event()
        timer = threading.Timer(.1, stopped.set)
        timer.start()
        try:
            with self.assertRaises(Exception):
                bridge.request(self.profile, self.url, 2, stopped.is_set, lambda: True)
        finally:
            timer.join()
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT state FROM jobs').fetchone()[0], 'canceled')

    def test_unknown_peer_count_survives_browser_transport(self):
        self.store.poll(True)
        value = observation()
        value['rows'][0].update(seeders=None, seeders_known=False)
        with mock.patch.object(bridge, 'request', return_value=value):
            text = bridge.routed_fetch(self.profile, mock.Mock())(self.url, 2)
        row = provider_candidate_uindex.UIndex().parse(text, {})[0]
        self.assertFalse(row['seeders_known'])
        self.assertEqual(row['seeders'], 0)

    def test_browser_scan_imports_automatically_without_a_json_file(self):
        answer = native.Host(self.profile).handle({'type': 'snapshot', 'value': observation()})
        self.assertTrue(answer['imported'])
        self.assertEqual(shared_link_catalog.snapshot(self.profile)['count'], 1)


if __name__ == '__main__':
    unittest.main()
