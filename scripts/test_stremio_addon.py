"""stremio_addon against a LOCAL mock addon and a synthetic sample video made for this test (ffmpeg test pattern; no third-party content, no Sootio, no internet).
The mock deliberately answers the awkward cases: a config-required manifest, a header-gated file, a torrent, a notWebReady stream, a wrong episode, subtitles."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migration', 'bundled-bootstrap', 'resources', 'lib'))
import stremio_addon as sa

SAMPLE = os.environ.get('STREMIO_SAMPLE') or ''
KEY = 'abc123SECRETkey'
MANIFEST = {'id': 'mock', 'version': '1.0.0', 'name': 'Mock', 'types': ['movie', 'series'], 'idPrefixes': ['tt'], 'resources': ['stream'], 'catalogs': []}


class Mock(BaseHTTPRequestHandler):
    seen = []
    mode = {'manifest': MANIFEST}

    def log_message(self, *a):
        pass

    def _send(self, code, body, kind='application/json', extra=None):
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        Mock.seen.append(self.path)
        base = '/%s' % KEY
        if self.path == base + '/manifest.json':
            return self._send(200, json.dumps(Mock.mode['manifest']).encode())
        host = 'http://127.0.0.1:%d' % self.server.server_port
        if self.path == base + '/stream/movie/tt0000001.json':
            streams = [{'name': 'Mock 1080p', 'title': 'Film.2020.1080p.mkv\n2 GB', 'url': host + '/file.mp4', 'behaviorHints': {'videoSize': 2 << 30, 'filename': 'Film.2020.1080p.mkv',
                                                                                                                        'proxyHeaders': {'request': {'X-Mock-Token': 'let-me-in'}}},
                        'subtitles': [{'url': host + '/s.srt', 'lang': 'eng'}, {'url': 'file:///etc/passwd', 'lang': 'x'}]},
                       {'name': 'Mock torrent', 'infoHash': 'a' * 40},
                       {'name': 'Mock web', 'url': host + '/x.mp4', 'behaviorHints': {'notWebReady': True}},
                       {'name': 'Mock yt', 'ytId': 'abc'},
                       {'name': 'Mock bad', 'url': 'ftp://x/y.mp4'},
                       {'name': 'Mock badheader', 'url': host + '/x.mp4', 'behaviorHints': {'proxyHeaders': {'request': {'A\r\nB': 'c'}}}}]
            return self._send(200, json.dumps({'streams': streams}).encode())
        if self.path == base + '/stream/series/tt0000002:1:2.json':
            streams = [{'name': 'ep', 'title': 'Show.S01E02.720p.mkv', 'url': host + '/file.mp4'}, {'name': 'wrong', 'title': 'Show.S01E03.720p.mkv', 'url': host + '/file.mp4'},
                       {'name': 'unnamed', 'title': 'Show 720p', 'url': host + '/file.mp4'}]
            return self._send(200, json.dumps({'streams': streams}).encode())
        if self.path == '/file.mp4':
            if self.headers.get('X-Mock-Token') != 'let-me-in':
                return self._send(403, b'{"error":"token"}')
            data = open(SAMPLE, 'rb').read()
            rng = self.headers.get('Range')
            if rng and rng.startswith('bytes='):
                a, _, b = rng[6:].partition('-')
                a = int(a or 0)
                b = int(b) if b else len(data) - 1
                return self._send(206, data[a:b + 1], 'video/mp4', {'Content-Range': 'bytes %d-%d/%d' % (a, b, len(data))})
            return self._send(200, data, 'video/mp4')
        self._send(404, b'{}')


class AdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(('127.0.0.1', 0), Mock)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.manifest = 'http://127.0.0.1:%d/%s/manifest.json' % (cls.server.server_port, KEY)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        Mock.mode['manifest'] = MANIFEST
        Mock.seen[:] = []

    def test_manifest_url_rules(self):
        for bad in ('', 'http://example.com/a/manifest.json', 'https://u:p@example.com/manifest.json', 'https://example.com/a.json', 'ftp://x/manifest.json', 'https://example.com/manifest.json#x'):
            with self.assertRaises(sa.AddonError, msg=bad) as ctx:
                sa.parse_manifest_url(bad)
            self.assertEqual(ctx.exception.kind, 'bad_url')
        url, base = sa.parse_manifest_url('stremio://example.com/cfg%20x/manifest.json?k=1')
        self.assertEqual((url, base), ('https://example.com/cfg%20x/manifest.json?k=1', 'https://example.com/cfg%20x'))
        self.assertEqual(sa.parse_manifest_url(self.manifest)[1], self.manifest[:-len('/manifest.json')])

    def test_discovery(self):
        info = sa.read_manifest(self.manifest)
        self.assertEqual(info['types'], ['movie', 'series'])
        for manifest, kind in (({'resources': ['catalog'], 'types': ['movie']}, 'unsupported'), ({'resources': ['stream'], 'types': ['tv']}, 'unsupported'),
                               ({'resources': ['stream'], 'types': ['movie'], 'idPrefixes': ['kitsu']}, 'unsupported'),
                               ({'resources': ['stream'], 'types': ['movie'], 'behaviorHints': {'configurationRequired': True}}, 'config_needed')):
            Mock.mode['manifest'] = manifest
            with self.assertRaises(sa.AddonError) as ctx:
                sa.read_manifest(self.manifest)
            self.assertEqual(ctx.exception.kind, kind)
        Mock.mode['manifest'] = {'resources': [{'name': 'stream', 'types': ['series'], 'idPrefixes': ['tt']}], 'types': ['movie', 'series']}
        self.assertEqual(sa.read_manifest(self.manifest)['types'], ['series'])
        with self.assertRaises(sa.AddonError) as ctx:
            sa.read_manifest('http://127.0.0.1:1/x/manifest.json')
        self.assertIn(ctx.exception.kind, ('offline', 'timeout'))

    def test_movie_mapping_skips_what_it_cannot_play_and_never_invents(self):
        found, skipped, info = sa.search(self.manifest, {'media_type': 'movie', 'imdb': 'tt0000001'})
        self.assertEqual(len(found), 1)
        item = found[0]
        self.assertEqual((item['quality'], round(item['size'], 2), item['headers']), ('1080p', 2.0, {'X-Mock-Token': 'let-me-in'}))
        self.assertEqual([s['url'].split('/')[-1] for s in item['subtitles']], ['s.srt'])      # the file:// subtitle is dropped
        self.assertEqual(skipped, {'infoHash': 1, 'notWebReady': 1, 'ytId': 1, 'bad_url': 1, 'bad_headers': 1})
        self.assertIn('/stream/movie/tt0000001.json', Mock.seen[-1])

    def test_episode_request_and_wrong_episode_dropped(self):
        found, skipped, _ = sa.search(self.manifest, {'media_type': 'episode', 'imdb': 'tt0000002', 'season': 1, 'episode': 2})
        self.assertEqual([i['name'] for i in found], ['Show.S01E02.720p.mkv', 'Show 720p'])      # an unnamed file is the addon's id-based answer: kept, not verified
        self.assertEqual(skipped, {'other_episode': 1})
        self.assertTrue(Mock.seen[-1].endswith('/stream/series/tt0000002:1:2.json'))

    def test_no_imdb_or_episode_is_a_clear_unsupported(self):
        for request in ({'media_type': 'movie'}, {'media_type': 'episode', 'imdb': 'tt0000002'}):
            with self.assertRaises(sa.AddonError) as ctx:
                sa.search(self.manifest, request)
            self.assertEqual(ctx.exception.kind, 'unsupported')

    def test_cancel_and_timeout_and_layout(self):
        with self.assertRaises(sa.AddonError) as ctx:
            sa.search(self.manifest, {'media_type': 'movie', 'imdb': 'tt0000001'}, cancel=lambda: True)
        self.assertEqual(ctx.exception.kind, 'canceled')
        with self.assertRaises(sa.AddonError) as ctx:
            sa.parse_streams('{"streams": 5}', {'media_type': 'movie'})
        self.assertEqual(ctx.exception.kind, 'layout')
        with self.assertRaises(sa.AddonError) as ctx:
            sa.parse_streams('<html>', {'media_type': 'movie'})
        self.assertEqual(ctx.exception.kind, 'layout')

    def test_logs_never_carry_the_address_or_keys(self):
        url, base = sa.parse_manifest_url(self.manifest)
        line = 'failed %s and %s/stream/movie/tt1.json key %s' % (url, base, KEY)
        out = sa.redact(line, url, base)
        self.assertNotIn(KEY, out)
        self.assertNotIn('127.0.0.1', out)
        tag = sa.label(url)
        self.assertNotIn(KEY, tag)
        try:
            sa.search('http://127.0.0.1:1/%s/manifest.json' % KEY, {'media_type': 'movie', 'imdb': 'tt0000001'})
        except sa.AddonError as error:
            self.assertNotIn(KEY, str(error))

    @unittest.skipUnless(SAMPLE and os.path.exists(SAMPLE), 'set STREMIO_SAMPLE to the synthetic sample video')
    def test_sample_plays_only_with_the_headers_the_addon_gave(self):
        found, _, _ = sa.search(self.manifest, {'media_type': 'movie', 'imdb': 'tt0000001'})
        item = found[0]
        bare = urllib.request.Request(item['url'], headers={'Range': 'bytes=0-'})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(bare, timeout=5)
        self.assertEqual(ctx.exception.code, 403)
        for rng, want in (('bytes=0-', 206), ('bytes=1000-1999', 206)):
            req = urllib.request.Request(item['url'], headers=dict(item['headers'], Range=rng))
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, want)
                self.assertEqual(resp.headers['Content-Type'], 'video/mp4')

    def test_python38_syntax_only(self):
        import ast
        source = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migration', 'bundled-bootstrap', 'resources', 'lib', 'stremio_addon.py')).read()
        ast.parse(source, feature_version=(3, 8))


if __name__ == '__main__':
    unittest.main()
