"""Untrusted reported names become review items, never network authority."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import provider_discovery as discovery
import provider_upstreams
import source_provenance
import stream_providers


class Discovery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile = self.temp.name

    def test_declared_names_are_review_data_not_automatically_active_providers(self):
        names = discovery.extract('<p>Currently supports YTS(+), EXT(+), AniDex(+).</p>', 'torrentio')
        self.assertEqual(names, ['AniDex', 'EXT', 'YTS'])
        count = len(stream_providers.NAMES)
        discovery.observe(self.profile, 'torrentio', names, evidence='public-declaration')
        rows = discovery.rows(self.profile)
        self.assertEqual({row['name'] for row in rows}, {'EXT', 'AniDex'})
        discovery.decide(self.profile, rows[0]['id'], 'approved')
        self.assertFalse(any(row['active'] for row in discovery.rows(self.profile)))
        self.assertEqual(len(stream_providers.NAMES), count)

    def test_denial_and_first_observation_survive_later_reports(self):
        discovery.observe(self.profile, 'torrentio', ['Example Site'], now=10)
        discovery.decide(self.profile, 'examplesite', 'denied')
        discovery.observe(self.profile, 'knaben', ['Example Site'], now=20)
        row = discovery.rows(self.profile)[0]
        self.assertEqual((row['decision'], row['first_seen'], row['last_seen']), ('denied', 10, 20))
        self.assertEqual(set(row['services']), {'torrentio', 'knaben'})

    def test_registry_collects_unrecognised_labels_without_trusting_a_domain(self):
        provider_upstreams.Registry(self.profile).observe('knaben', ['Example Site'])
        self.assertEqual(discovery.rows(self.profile)[0]['name'], 'Example Site')
        self.assertNotIn('origins', discovery.rows(self.profile)[0])

    def test_urls_and_auth_header_shapes_are_not_saved_as_names(self):
        values = {'source': 'https://example.org/private', 'trackers': ['Example Site', 'Authorization: fixture'],
                  'description': 'File\n\u2699 Another Site'}
        names = source_provenance.reported_labels(values)
        self.assertEqual(names, ['Another Site', 'Example Site'])
        discovery.observe(self.profile, 'knaben', names)
        self.assertEqual(len(discovery.rows(self.profile)), 2)

    def test_unknown_declaration_shape_is_not_an_empty_success(self):
        with self.assertRaises(ValueError):
            discovery.extract('<html>changed</html>', 'torrentio')

    def test_mediafusion_keeps_reported_names_without_adopting_urls(self):
        import provider_pack14
        rows = provider_pack14.MediaFusion().parse(json.dumps({'streams': [
            {'infoHash': 'a' * 40, 'title': 'Example Film 2020 1080p\n\U0001f464 10',
             'source': 'Example Site', 'url': 'https://example.org/not-used'}]}), {})
        self.assertEqual(rows[0]['reported_upstreams'], ['Example Site'])
        self.assertNotIn('url', rows[0])

    def test_stopped_manual_review_starts_no_request(self):
        fetch = mock.Mock()
        result = discovery.refresh(self.profile, cancel=lambda: True, fetch=fetch)
        self.assertEqual(result['status'], 'stopped')
        fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
