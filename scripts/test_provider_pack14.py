"""Staged pack protocols, conservative identity, explicit availability and trust."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import json
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import provider_pack14 as pack
import provider_upstreams as upstreams
import provider_network
import provider_recovery
import provider_sites_page
import stream_providers
import source_health
import source_contract as contract
import source_match
import torrent_gate

HASH = 'a' * 40
MOVIE = {'media_type': 'movie', 'title': 'Heat', 'year': 1995, 'imdb': 'tt0113277'}
EPISODE = {'media_type': 'episode', 'title': 'Fixture Show', 'show_title': 'Fixture Show', 'season': 1, 'episode': 3, 'imdb': 'tt1234567'}
ANIME = dict(EPISODE, anime=True, expected=source_match.expected('anime', ['Fixture Show'], season=1, episode=3, absolute=3))


def rss(name, magnet=None, attrs=''):
    return '<rss xmlns:t="http://torznab.com/schemas/2015/feed"><channel><item><title>%s</title><link>%s</link>%s</item></channel></rss>' % (name, magnet or 'magnet:?xt=urn:btih:' + HASH, attrs)


class Protocols(unittest.TestCase):
    def test_eleven_registry_entries_ten_clients_and_explicit_readiness(self):
        self.assertEqual(len(upstreams.PACK), 11)
        self.assertEqual(len(pack.adapters()), 10)
        self.assertEqual(upstreams.PACK['dmm'][3], 'registry-only')
        self.assertNotIn('dmm', {a.name for a in pack.adapters()})

    def test_animetosho_feed_attributes_and_rejected_entities(self):
        adapter = pack.AnimeTosho()
        text = rss('Fixture Show S01E03 1080p', attrs='<t:attr name="infohash" value="%s"/><t:attr name="seeders" value="9"/><t:attr name="size" value="2048"/>' % HASH)
        row = adapter.parse(text, ANIME)[0]
        self.assertEqual((row['torrent_hash'], row['seeders'], row['size']), (HASH, 9, 2048))
        with self.assertRaises(ValueError):
            adapter.parse('<!DOCTYPE rss [<!ENTITY a "bad">]>' + text, ANIME)

    def test_mediafusion_configuration_gate_streams_and_sentinel(self):
        adapter = pack.MediaFusion()
        with self.assertRaises(contract.Outcome) as caught:
            adapter.path(MOVIE)
        self.assertEqual(caught.exception.kind, contract.ACCOUNT_REQUIRED)
        adapter = pack.MediaFusion('fixture-config')
        self.assertIn('/fixture-config/stream/series/tt1234567:1:3.json', adapter.path(EPISODE))
        rows = adapter.parse(json.dumps({'streams': [{'infoHash': HASH, 'description': 'Heat 1995 1080p\n👤 7 💾 2 GB'}]}), MOVIE)
        self.assertEqual(rows[0]['seeders'], 7)
        with self.assertRaises(contract.Outcome):
            adapter.parse(json.dumps({'streams': [{'url': 'invalid_config.mp4'}]}), MOVIE)

    def test_rarbg_and_torrentfunk_clients_are_self_contained(self):
        clients = {a.name: a for a in pack.adapters()}
        for key, row in [('therarbg', {'n': 'Heat 1995 1080p', 'h': HASH, 'se': 3, 's': 1024}),
                         ('torrentfunk', {'name': 'Heat 1995 1080p', 'infohash': HASH, 'seeds': 4, 'size_bytes': 2048})]:
            rows = clients[key].parse(json.dumps({'results': [row]}), MOVIE)
            self.assertEqual(rows[0]['torrent_hash'], HASH)
            self.assertTrue(clients[key].path(MOVIE).startswith('/'))

    def test_magnetdl_uses_only_bounded_numeric_detail_paths(self):
        asks = []
        text = '<table><tr>' + ''.join('<td>%s</td>' % c for c in ('', '<a href="/single/42">Heat 1995 1080p</a>', '', '', '2 GB', '9')) + '</tr></table>'
        def fetch(url, seconds):
            asks.append(url)
            return '<dt>Info Hash:</dt><dd>' + HASH if '/single/' in url else text
        context = pack.Context('magnetdl', fetch, MOVIE, time.monotonic() + 3)
        rows = pack.MagnetDL().search(context)
        self.assertEqual(rows[0]['seeders'], 9)
        self.assertEqual(len(asks), 2)
        self.assertEqual(asks[-1], 'https://magnetdl.co/single/42')

    def test_showrss_exact_show_selection_and_ambiguity(self):
        asks = []
        def fetch(url, seconds):
            asks.append(url)
            return '<option value="42">Fixture Show</option><option value="99">Fixture Show Other</option>' if '/browse' in url else rss('Fixture Show S01E03 1080p')
        rows = pack.ShowRSS().search(pack.Context('showrss', fetch, EPISODE, time.monotonic() + 3))
        self.assertEqual(len(rows), 1)
        self.assertTrue(asks[-1].endswith('/show/42.rss'))
        def ambiguous(url, seconds):
            return '<option value="42">Fixture Show</option><option value="99">Fixture Show</option>'
        with self.assertRaises(ValueError):
            pack.ShowRSS().search(pack.Context('showrss', ambiguous, EPISODE, time.monotonic() + 3))

    def test_nekobt_and_tsukihime_protocols_do_not_invent_peers(self):
        n = pack.NekoBT().parse(json.dumps({'data': {'results': [{'title': 'Fixture Show S01E03 1080p', 'infohash': HASH, 'filesize': 4096, 'seeders': 5}]}}), ANIME)[0]
        t = pack.TsukiHime().parse(json.dumps({'results': [{'name': 'Fixture Show - 03 (1080p)', 'btih': HASH, 'totalsize': 4096}]}), ANIME)[0]
        self.assertEqual(n['seeders'], 5)
        self.assertFalse(t['seeders_known'])
        self.assertEqual(t['seeders'], 0)

    def test_subsplease_and_tokyo_feed_have_real_hashes_not_http_media(self):
        text = json.dumps({'entry': {'show': 'Fixture Show', 'episode': '03', 'downloads': [{'res': '1080', 'magnet': 'magnet:?xt=urn:btih:' + HASH}]}})
        row = pack.SubsPlease().parse(text, ANIME)[0]
        self.assertIn('Fixture Show - 03', row['name'])
        self.assertEqual(row['torrent_hash'], HASH)
        self.assertFalse(row['seeders_known'])
        self.assertEqual(pack.TokyoTosho().path(ANIME), '/rss.php?terms=Fixture+Show&filter=1%2C11&entries=150')
        self.assertEqual(len(pack.TokyoTosho().parse(rss(row['name']), ANIME)), 1)
        self.assertEqual(pack.TokyoTosho().parse(rss(row['name'], 'https://unapproved.example/file.torrent'), ANIME), [])

    def test_anime_clients_do_not_search_regular_tv(self):
        for adapter in pack.adapters():
            if adapter.name in pack.ANIME:
                self.assertFalse(adapter.applies(EPISODE))
                self.assertTrue(adapter.applies(ANIME))

    def test_identity_quality_exclusions_and_missing_absolute_mapping(self):
        row = pack._row('subsplease', 'Fixture Show - 03 (1080p)', HASH)
        self.assertEqual(len(pack._verify([row], ANIME)), 1)
        self.assertEqual(pack._verify([dict(row, name='Other Show - 03 (1080p)')], ANIME), [])
        self.assertEqual(pack._verify([row], dict(ANIME, excluded_names=[row['name']])), [])
        self.assertEqual(pack._verify([row], dict(ANIME, quality='720p', profile={'strict_quality': True})), [])
        bad = dict(ANIME, expected=source_match.expected('anime', ['Fixture Show'], season=2, episode=3))
        with self.assertRaises(contract.Outcome):
            pack._verify([row], bad)

    def test_seedless_results_require_explicit_matching_host_proof(self):
        row = pack._row('subsplease', 'Fixture Show - 03 (1080p)', HASH)
        self.assertFalse(pack._verify([row], ANIME)[0]['available'])
        for proof in (True, {'verified': True}, {'verified': True, 'kind': 'cached', 'torrent_hash': 'b' * 40}):
            self.assertFalse(pack._verify([row], ANIME, lambda *a, **kw: proof)[0]['available'])
        result = pack._verify([row], ANIME, lambda *a, **kw: {'verified': True, 'kind': 'cached', 'torrent_hash': HASH})[0]
        self.assertTrue(result['available'])
        self.assertTrue(result['cached'])

    def test_context_cancellation_deadline_origin_and_body_bound(self):
        asked = []
        fetch = lambda *args: asked.append(args) or 'x'
        for context in (pack.Context('showrss', fetch, EPISODE, time.monotonic() + 3, cancel=lambda: True),
                        pack.Context('showrss', fetch, EPISODE, time.monotonic() - 1)):
            with self.assertRaises((contract.Outcome, TimeoutError)):
                context.get('/browse')
        self.assertEqual(asked, [])
        context = pack.Context('showrss', fetch, EPISODE, time.monotonic() + 3)
        for path, origin in [('//other.example/path', None), ('/browse', 'https://unapproved.example')]:
            with self.assertRaises(ValueError):
                context.get(path, origin)
        context = pack.Context('showrss', lambda *a: 'x' * (pack.MAX_BODY + 1), EPISODE, time.monotonic() + 3)
        with self.assertRaises(ValueError):
            context.get('/browse')


class Runner(unittest.TestCase):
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

    def test_opt_in_off_gates_and_dmm_access_status(self):
        asked = []
        with mock.patch.object(torrent_gate, 'needed', return_value=False):
            result = pack.search(MOVIE, lambda *a: asked.append(a) or '', enabled=())
            self.assertEqual(asked, [])
            self.assertEqual(result['ready'], [])
            result = pack.search(MOVIE, lambda *a: asked.append(a) or '', enabled=('dmm',))
            self.assertEqual(result['sites']['dmm'], contract.UNSUPPORTED)
            self.assertEqual(asked, [])

    def test_discovery_ready_dedup_and_observations_end_to_end(self):
        def fetch(url, seconds):
            if 'subsplease.org' in url:
                return json.dumps({'entry': {'show': 'Fixture Show', 'episode': '03', 'downloads': [{'res': '1080', 'magnet': 'magnet:?xt=urn:btih:' + HASH}]}})
            return json.dumps({'results': [{'name': 'Fixture Show - 03 (1080p)', 'btih': HASH, 'totalsize': 4096}]})
        with tempfile.TemporaryDirectory() as profile, mock.patch.object(torrent_gate, 'needed', return_value=False):
            result = pack.search(ANIME, fetch, profile, enabled=('subsplease', 'tsukihime'))
            self.assertEqual(result['status'], contract.OK)
            self.assertEqual(len(result['discovered']), 1)
            self.assertEqual(result['ready'], [])
            self.assertEqual(sorted(result['discovered'][0]['sites']), ['subsplease', 'tsukihime'])
            result = pack.search(ANIME, fetch, profile, enabled=('subsplease',),
                                 availability=lambda row, req, **kw: {'verified': True, 'kind': 'cached', 'torrent_hash': row['torrent_hash']})
            self.assertEqual(len(result['ready']), 1)
            self.assertTrue(upstreams.Registry(profile)._read())

    def test_pre_cancel_and_rate_limit_never_try_alternative_domains(self):
        asked = []
        with mock.patch.object(torrent_gate, 'needed', return_value=False):
            result = pack.search(ANIME, lambda *a: asked.append(a), enabled=('nekobt',), cancel=lambda: True)
            self.assertEqual(result['status'], contract.CANCELED)
            self.assertEqual(asked, [])
            class Refused(Exception):
                code = 429
                headers = {'Retry-After': '120'}
            def fetch(*args):
                asked.append(args)
                raise Refused()
            result = pack.search(MOVIE, fetch, enabled=('magnetdl',))
            self.assertEqual(result['sites']['magnetdl'], contract.REFUSED)
            self.assertEqual(len(asked), 1)



if __name__ == '__main__':
    unittest.main()
