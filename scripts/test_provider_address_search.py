"""New-address discovery, publisher scope, real parsing and failure boundaries."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import provider_address_search as addresses
import provider_pack14 as pack
import provider_recovery
import provider_upstreams
import source_contract as contract

REQUEST = {'media_type': 'episode', 'title': 'Fixture Show', 'show_title': 'Fixture Show', 'anime': True,
           'season': 1, 'episode': 3, 'imdb': 'tt1234567'}


def metadata(*origins):
    return json.dumps({'trackers': {'nekobt': {'domains': [{'base': v} for v in origins]}}})


class Discovery(unittest.TestCase):
    def setUp(self):
        from unittest import mock
        import torrent_gate
        patch = mock.patch.object(torrent_gate, 'needed', return_value=False)
        patch.start()
        self.addCleanup(patch.stop)
        import stream_providers
        patch = mock.patch.object(stream_providers, 'off_keys', return_value=set())
        patch.start()
        self.addCleanup(patch.stop)

    def test_new_published_address_is_checked_with_real_adapter_and_identity(self):
        calls = []
        candidate = 'https://nekobt.net'
        def public(url, timeout):
            calls.append(url)
            if url == addresses.PUBLISHER:
                return url, metadata(candidate)
            if url.startswith('https://nekobt.to/'):
                raise OSError('fixture old domain unavailable')
            if url.startswith(candidate + '/'):
                return url, json.dumps({'data': {'results': [{'title': 'Fixture Show S01E03 1080p',
                                                              'infohash': 'a' * 40, 'seeders': 4}]}})
            self.fail('Unexpected address')
        with tempfile.TemporaryDirectory() as profile:
            result = addresses.find('nekobt', public, addresses.make_probe(pack.NekoBT(), REQUEST, public), profile=profile)
            self.assertEqual(result['status'], 'new-address-found')
            self.assertEqual(result['origin'], candidate)
            self.assertTrue(result['requires_routing'])
            self.assertEqual(provider_recovery.default(profile).events('nekobt'), [])  # Discovery is not a completed repair.
        self.assertIn(addresses.PUBLISHER, calls)
        self.assertNotIn(candidate, provider_upstreams.inventory()['nekobt']['origins'])

    def test_known_working_origin_does_not_fetch_publisher(self):
        result = addresses.find('nekobt', lambda *a: self.fail('Metadata not needed'), lambda *a: True)
        self.assertEqual(result['status'], 'known-working')

    def test_only_matching_provider_same_brand_https_domains_are_candidates(self):
        text = metadata('http://nekobt.net', 'https://other.example', 'https://127.0.0.1',
                        'https://nekobt.net/path', 'https://nekobt.net/?token=private',
                        'https://nekobt.local', 'https://nekobt.net')
        self.assertEqual(addresses.candidates('nekobt', text), ['https://nekobt.net'])
        self.assertEqual(addresses.candidates('subsplease', text), [])

    def test_auth_sites_are_not_probed_or_moved(self):
        for site in ('dmm', 'mediafusion'):
            result = addresses.find(site, lambda *a: self.fail('No auth discovery'), lambda *a: self.fail('No auth probe'))
            self.assertEqual(result['status'], 'unsupported')

    def test_refusal_cancellation_deadline_and_publisher_redirect_stop(self):
        class Refused(Exception):
            code = 429
        with self.assertRaises(Refused):
            addresses.find('nekobt', lambda *a: self.fail('Do not continue'), lambda *a: (_ for _ in ()).throw(Refused()))
        with self.assertRaises(contract.Outcome):
            addresses.find('nekobt', lambda *a: self.fail('Canceled'), lambda *a: False, cancel=lambda: True)
        with self.assertRaises(TimeoutError):
            addresses.find('nekobt', lambda *a: self.fail('Expired'), lambda *a: False, timeout=0)
        with self.assertRaises(contract.Outcome):
            addresses.find('nekobt', lambda *a: ('https://other.example/', metadata()), lambda *a: False)

    def test_empty_or_wrong_release_does_not_validate_a_candidate(self):
        adapter = pack.NekoBT()
        for title in ('Other Show S01E03 1080p', 'Fixture Show S01E04 1080p'):
            def public(url, timeout):
                return url, json.dumps({'data': {'results': [{'title': title, 'infohash': 'a' * 40, 'seeders': 9}]}})
            probe = addresses.make_probe(adapter, REQUEST, public)
            self.assertFalse(probe('https://nekobt.net', time.monotonic() + 2, lambda: False))

    def test_candidate_redirect_is_not_accepted(self):
        probe = addresses.make_probe(pack.NekoBT(), REQUEST, lambda *a: ('https://other.example/', '{}'))
        with self.assertRaises(contract.Outcome):
            probe('https://nekobt.net', time.monotonic() + 2, lambda: False)

    def test_candidate_count_is_bounded_and_does_not_execute_metadata(self):
        attempted = []
        public = lambda *a: (addresses.PUBLISHER, metadata('https://nekobt.net', 'https://nekobt.org', 'https://nekobt.app', 'https://nekobt.live'))
        result = addresses.find('nekobt', public, lambda origin, *a: attempted.append(origin) or False)
        self.assertEqual(result['status'], 'not-found')
        self.assertLessEqual(len(attempted), addresses.MAX_TRY)



class RealFolders(unittest.TestCase):
    """Kodi's userdata folder and the app's data folder inside it, apart: the sign-in is only in the second."""

    def run_repair(self, signed_in):
        from unittest import mock
        import independent_sites, p2p_switch, provider_addresses, stream_providers, torrent_gate
        root = tempfile.mkdtemp()
        data = os.path.join(root, 'addon_data', 'service.kodi.ios.bootstrap')
        os.makedirs(data)
        asked = []

        def public(url, timeout):
            asked.append(url)
            if url == addresses.PUBLISHER:
                return url, '{"trackers": {}}'
            raise TimeoutError('timed out')

        def name(profile=None):
            return 'AllDebrid' if signed_in and profile is not None and os.path.normpath(str(profile)) == os.path.normpath(data) else ''
        adapter = next(a for a in independent_sites.SIMPLE if a.name == 'limetorrents')
        with mock.patch.object(p2p_switch, 'debrid_name', side_effect=name), mock.patch.object(provider_addresses, 'public_fetch', side_effect=public), \
                mock.patch.object(torrent_gate, 'green', return_value=''), mock.patch.object(torrent_gate.os, 'name', 'nt'), \
                mock.patch.object(stream_providers, 'off_keys', return_value=set()):
            return provider_addresses.repair(root, 'limetorrents', adapter), asked

    def test_the_search_really_asks(self):
        result, asked = self.run_repair(signed_in=True)
        self.assertEqual(result['status'], 'not-found')
        self.assertIn(addresses.PUBLISHER, asked)

    def test_without_a_sign_in_or_a_vpn_nothing_is_asked(self):
        result, asked = self.run_repair(signed_in=False)
        self.assertEqual((result['status'], asked), ('offline', []))

if __name__ == '__main__':
    unittest.main()
