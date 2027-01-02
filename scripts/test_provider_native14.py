"""Balla's native pack: real dispatch, cache proof, gate, addresses and retirement."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import tempfile
import time
import types
import unittest
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB), str(ROOT / 'scripts')]
import independent_sites as sites
import stream_providers as catalog
import provider_native
import provider_addresses as addresses
import provider_fallback
import provider_upstreams
import provider_network
import source_contract as contract
import torrent_gate
import own_providers
import source_match

REQ = {'media_type': 'episode', 'title': 'Fixture Show', 'show_title': 'Fixture Show',
       'anime': True, 'season': 1, 'episode': 3, 'imdb': 'tt1234567'}
HASH = 'a' * 40
REQ['expected'] = source_match.expected('anime', ['Fixture Show'], season=1, episode=3, absolute=3)


class Native(unittest.TestCase):
    def setUp(self):
        profile = tempfile.TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        self.profile = profile.name
        for obj, name, value in [(own_providers, 'profile_dir', lambda: self.profile),
                                 (torrent_gate, 'needed', lambda profile=None: False)]:
            patch = mock.patch.object(obj, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def enable(self, key):
        catalog.set_off(self.profile, key, False)

    def test_real_dispatch_and_absorption_keep_peer_backed_result(self):
        self.enable('nekobt')
        adapter = next(a for a in sites.SIMPLE if a.name == 'nekobt')
        body = json.dumps({'data': {'results': [{'title': 'Fixture Show S01E03 1080p', 'infohash': HASH, 'seeders': 5}]}})
        rows = sites._one(adapter, REQ, lambda *a: body, time.monotonic() + 3, time.monotonic)
        future = types.SimpleNamespace(result=lambda: rows)
        report, found = {}, []
        sites.absorb(future, adapter, REQ, report, found, {})
        self.assertEqual(found[0]['torrent_hash'], HASH)
        self.assertEqual(report['nekobt'], contract.OK)

    def test_seedless_result_needs_real_cache_proof(self):
        import debrid_pick
        import own_pipeline
        self.enable('subsplease')
        body = json.dumps({'x': {'show': 'Fixture Show', 'episode': '03', 'downloads': [{'res': '1080', 'magnet': 'magnet:?xt=urn:btih:' + HASH}]}})
        adapter = provider_native.Native('subsplease')
        with mock.patch.object(debrid_pick, 'services', return_value=[]):
            self.assertEqual(adapter.run(REQ, lambda *a: body, time.monotonic() + 3), [])
        client = types.SimpleNamespace(cached=lambda hashes: {HASH: True})
        service = types.SimpleNamespace(name='fixture-service', make=lambda: client)
        with mock.patch.object(debrid_pick, 'services', return_value=[service]):
            result = adapter.run(REQ, lambda *a: body, time.monotonic() + 3)
        self.assertTrue(result[0]['cached'])
        self.assertEqual(result[0]['seeders'], 0)
        self.assertEqual(result[0]['cache'], own_pipeline.CACHED)

    def test_native_entry_and_address_finder_cannot_bypass_closed_gate(self):
        import provider_address_search
        fetch = mock.Mock(side_effect=AssertionError('Network must stay closed'))
        with mock.patch.object(torrent_gate, 'start', return_value=torrent_gate.Session('', self.profile)):
            with self.assertRaises(contract.Outcome):
                provider_native.Native('nekobt').run(REQ, fetch, time.monotonic() + 3)
            self.assertEqual(provider_address_search.find('nekobt', fetch, fetch, profile=self.profile)['status'], 'offline')
        fetch.assert_not_called()

    def test_cancel_before_search_starts_no_requests(self):
        fetch = mock.Mock(side_effect=AssertionError('Canceled'))
        self.assertEqual(sites.search_all(REQ, fetch=fetch, cancel=lambda: True)[0], contract.CANCELED)
        fetch.assert_not_called()

    def test_finished_search_session_blocks_late_worker_requests(self):
        session = torrent_gate.Session(None, self.profile)
        fetch = mock.Mock()
        guarded = session.guard(fetch)
        session.close()
        with self.assertRaises(contract.Outcome):
            guarded('https://nekobt.to/', 1)
        fetch.assert_not_called()

    def test_saved_new_address_is_used_and_obeys_switch_and_wait(self):
        self.enable('nekobt')
        candidate = {'status': 'new-address-found', 'origin': 'https://nekobt.net'}
        self.assertTrue(addresses.remember('nekobt', self.profile, candidate))
        self.assertFalse(addresses.remember('nekobt', self.profile, dict(candidate, origin='https://other.example')))
        policy = provider_network.Policy(self.profile)
        self.assertEqual(policy.source('https://nekobt.net/x'), 'nekobt')
        original = mock.Mock(side_effect=AssertionError('Old address must not be used'))
        with mock.patch.object(addresses, 'public_fetch', return_value=('https://nekobt.net/x', 'body')) as public:
            routed = addresses.routed_fetch('nekobt', original, self.profile)
            self.assertEqual(routed('https://nekobt.to/x', 1), 'body')
            self.assertEqual(public.call_args.args[0], 'https://nekobt.net/x')
        catalog.health_of(self.profile).record('nekobt', contract.REFUSED, 600)
        with self.assertRaises(contract.Outcome):
            policy.check('https://nekobt.net/x')

    def test_mediafusion_configuration_is_not_in_registry_and_stays_private(self):
        self.assertTrue(addresses.configure(self.profile, 'fixture-configuration'))
        self.assertEqual(provider_native.Native('mediafusion').client().configuration, 'fixture-configuration')
        self.assertNotIn('fixture-configuration', json.dumps(provider_upstreams.inventory()))
        with self.assertRaises(ValueError):
            addresses.configure(self.profile, 'https://arbitrary.example/config')

    def test_windows_lock_removes_only_retired_addons_and_prism_payload(self):
        import provider_addons
        original = json.loads(provider_addons.LOCK.read_text())
        lock = provider_addons.windows_lock(original)
        before = {p['id'] for p in original['packages']}
        after = {p['id'] for p in lock['packages']}
        self.assertEqual(before - after, before & set(provider_addons.WINDOWS_DROPPED))
        self.assertFalse({'plugin.video.prism', 'plugin.video.pov', 'plugin.video.otaku', 'context.prism', 'context.otaku'} & after)
        self.assertEqual(lock['provider_packages'], [])
        self.assertEqual(lock['data_assets'], original['data_assets'])

    def test_dns_private_answer_is_refused_before_connect(self):
        with mock.patch.object(addresses.socket, 'getaddrinfo', return_value=[(2, 1, 6, '', ('127.0.0.1', 443))]), mock.patch.object(addresses.socket, 'create_connection') as connect:
            with self.assertRaises(ValueError):
                addresses.public_fetch('https://nekobt.net/', 1)
            connect.assert_not_called()

    def test_malformed_saved_route_does_not_break_all_providers(self):
        target = Path(addresses.path(self.profile))
        target.parent.mkdir(parents=True)
        target.write_text(json.dumps({'nekobt': 'damaged entry'}))
        self.assertEqual(addresses.origins('nekobt', self.profile, ('https://nekobt.to',)), ('https://nekobt.to',))
        self.assertEqual(provider_network.Policy(self.profile).source('https://nekobt.to/api'), 'nekobt')

    def test_slow_response_cannot_reset_the_probe_deadline(self):
        raw = mock.Mock()
        response = mock.Mock(status=200)
        response.read1.return_value = b'x'
        connection = mock.Mock()
        connection.getresponse.return_value = response
        context = types.SimpleNamespace(wrap_socket=lambda *a, **k: raw)
        with mock.patch.object(addresses.socket, 'getaddrinfo', return_value=[(2, 1, 6, '', ('93.184.216.34', 443))]), \
             mock.patch.object(addresses.socket, 'create_connection', return_value=raw), \
             mock.patch.object(addresses.ssl, 'create_default_context', return_value=context), \
             mock.patch.object(addresses.http.client, 'HTTPSConnection', return_value=connection), \
             mock.patch.object(addresses.time, 'monotonic', side_effect=[0, 0, .2, 2]):
            with self.assertRaises(TimeoutError):
                addresses.public_fetch('https://nekobt.net/', 1)
        response.read1.assert_called_once()

    def test_retired_ready_update_is_not_reinstalled(self):
        import windows_fixpacks
        update = windows_fixpacks.module('addon_selfupdate')
        self.assertFalse(set(update.RETIRED) & set(update.IDS))
        with tempfile.TemporaryDirectory() as folder:
            manager = update.Updates(folder, folder, folder, lambda text: None)
            manager.folder.mkdir(parents=True)
            (manager.folder / 'state.json').write_text(json.dumps({'sets': {'plugin.video.prism': {'stage': 'ready'}}}))
            self.assertEqual(manager.read()['sets'], {})


if __name__ == '__main__':
    unittest.main()
