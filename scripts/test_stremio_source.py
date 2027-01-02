"""stremio_source: the bundled-provider client for a Stremio-protocol aggregator, tested on in-memory fixtures (a made-up endpoint and made-up files; no network).
Redirects by behaviour, relays dropped, donation entries dropped, headers and subtitles kept, native results kept and de-duplicated, retries off by default and bounded when on,
the free HTTP gate (no debrid AND P2P off) with no request when excluded."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import time
import types
import unittest
from unittest import mock
import urllib.parse
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, HERE)
import free_http  # noqa: E402
import hosted_sources as hs  # noqa: E402
import own_pipeline  # noqa: E402
import provider_fallback  # noqa: E402
import stremio_addon  # noqa: E402
import stremio_source as ss  # noqa: E402

GB = 1 << 30
BASE = 'https://agg.example'
CONFIG = {'DebridServices': [{'provider': 'httpstreaming', 'httpInternetArchive': True}]}
ENDPOINT = (BASE, CONFIG)
MOVIE = {'media_type': 'movie', 'title': 'Old Film', 'year': 1968, 'imdb': 'tt0063350'}
EPISODE = {'media_type': 'episode', 'title': 'Old Show', 'imdb': 'tt0043194', 'season': 1, 'episode': 1}
ASKED = ss.stream_url(BASE, CONFIG, MOVIE)


def media(size=3 * GB, kind='video/mp4'):
    return {'status': 206, 'headers': {'content-type': kind, 'content-range': 'bytes 0-0/%d' % size}, 'location': '', 'body': 'x', 'error': ''}


def redirect(to, code=302):
    return {'status': code, 'headers': {}, 'location': to, 'body': '', 'error': ''}


def page(status=200, kind='text/html', body='<html>'):
    return {'status': status, 'headers': {'content-type': kind}, 'location': '', 'body': body, 'error': ''}


class World(object):
    """probe(url, headers, byte_range, timeout, read) and fetch(url, headers, timeout), with every request recorded."""
    def __init__(self, stream_answers, files):
        self.answers = list(stream_answers)
        self.files = files
        self.fetches, self.probes = [], []

    def fetch(self, url, headers=None, byte_range=None, timeout=None):
        self.fetches.append(url)
        reply = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return reply if isinstance(reply, dict) and 'status' in reply else {'status': 200, 'headers': {}, 'body': json.dumps(reply), 'final': url, 'error': ''}

    def probe(self, url, headers=None, byte_range=None, timeout=None, read=1):
        self.probes.append((url, byte_range, dict(headers or {})))
        got = self.files.get(url)
        if callable(got):
            got = got(headers or {}, byte_range)
        return got or page(404, 'text/plain', 'no')


def answer(*streams):
    return {'streams': list(streams)}


def stream(url, title='Old.Film.1968.720p.mkv\n\U0001F4BE 3.00 GB | InternetArchive', name='[HS+] Sootio 720p', **extra):
    out = {'name': name, 'title': title, 'url': url}
    out.update(extra)
    return out


class Resolving(unittest.TestCase):
    def go(self, url, files, headers=None, **kw):
        world = World([], files)
        return ss.resolve(url, headers or {}, ss.origin_of(BASE), world.probe, **kw), world

    def test_a_redirect_endpoint_is_followed_to_the_file(self):
        found, world = self.go(BASE + '/resolve/a', {BASE + '/resolve/a': redirect('https://files.example/film.mp4'), 'https://files.example/film.mp4': media()})
        self.assertEqual((found['url'], found['kind'], found['hops'], found['size']), ('https://files.example/film.mp4', 'redirect', 1, 3 * GB))

    def test_a_relay_is_dropped_by_behaviour_even_with_an_innocent_name(self):
        with self.assertRaises(ss.Rejected) as caught:
            self.go(BASE + '/files/film.mp4', {BASE + '/files/film.mp4': media()})
        self.assertEqual(caught.exception.why, 'relay')
        with self.assertRaises(ss.Rejected) as caught:      # a redirect that ends at the addon's own origin is a relay too
            self.go(BASE + '/resolve/a', {BASE + '/resolve/a': redirect(BASE + '/bytes/a'), BASE + '/bytes/a': media()})
        self.assertEqual(caught.exception.why, 'relay')

    def test_a_path_called_relay_on_another_origin_that_redirects_is_fine(self):
        found, _ = self.go('https://cdn.example/relay/a', {'https://cdn.example/relay/a': redirect('https://files.example/f.mp4'), 'https://files.example/f.mp4': media()})
        self.assertEqual(found['kind'], 'redirect')

    def test_a_direct_file_from_another_origin(self):
        found, _ = self.go('https://files.example/f.mp4', {'https://files.example/f.mp4': media()})
        self.assertEqual((found['kind'], found['hops']), ('direct', 0))

    def test_redirects_are_bounded_and_every_hop_is_checked(self):
        chain = {'https://a.example/%d' % i: redirect('https://a.example/%d' % (i + 1)) for i in range(6)}
        chain['https://a.example/6'] = media()
        with self.assertRaises(ss.Rejected) as caught:
            self.go('https://a.example/0', chain)
        self.assertEqual(caught.exception.why, 'too many redirects')
        for bad, why in (('http://files.example/f.mp4', 'address not https and public'), ('https://127.0.0.1/f.mp4', 'address not https and public'), ('https://10.0.0.5/f.mp4', 'address not https and public'),
                         ('https://' + 'user:pw' + '@files.example/f.mp4', 'address not https and public'), ('ftp://files.example/f.mp4', 'address not https and public')):
            with self.assertRaises(ss.Rejected) as caught:
                self.go(BASE + '/resolve/a', {BASE + '/resolve/a': redirect(bad)})
            self.assertEqual(caught.exception.why, why, bad)
        with self.assertRaises(ss.Rejected) as caught:
            self.go('https://a.example/x', {'https://a.example/x': redirect('https://a.example/y'), 'https://a.example/y': redirect('https://a.example/x')})
        self.assertEqual(caught.exception.why, 'redirect loop')
        with self.assertRaises(ss.Rejected):
            self.go(BASE + '/resolve/a', {BASE + '/resolve/a': {'status': 302, 'headers': {}, 'location': '', 'body': '', 'error': ''}})

    def test_not_media_is_not_offered(self):
        for reply in (page(200, 'text/html'), page(200, 'application/json', '{}'), page(403, 'text/plain'), page(404, 'text/plain'), page(429, 'text/plain'),
                      {'status': 200, 'headers': {'content-type': 'video/mp4'}, 'location': '', 'body': 'x', 'error': ''},      # whole file, no range support
                      {'status': 403, 'headers': {'cf-mitigated': 'challenge'}, 'location': '', 'body': '', 'error': ''}):
            with self.assertRaises(ss.Rejected):
                self.go('https://files.example/f.mp4', {'https://files.example/f.mp4': reply})

    def test_rejection_diagnostics_distinguish_missing_html_and_json_types(self):
        url, final = BASE + '/resolve/a', 'https://files.example/file.mkv'
        for kind, body, shown, hint in (('', '', 'missing', 'empty'),
                                        ('text/html; charset=utf-8', '<html>private text', 'text/html', 'html'),
                                        ('application/json', '{"secret":"private"}', 'application/json', 'json-like')):
            with self.subTest(kind=kind), self.assertRaises(ss.Rejected) as caught:
                self.go(url, {url: redirect(final), final: page(kind=kind, body=body)})
            self.assertIn('not media (200;', caught.exception.why)
            self.assertIn('type=%s range=missing redirects=1 body=%s' % (shown, hint), caught.exception.why)
            self.assertNotIn('private', caught.exception.why)
            self.assertNotIn('https', caught.exception.why)

    def test_untrusted_response_values_cannot_reach_diagnostics(self):
        private = 'sensitive-fixture-value'
        reply = page(kind='text/' + private, body='<html>' + private)
        reply['headers'].update({'content-range': private, 'location': 'https://files.example/' + private,
                                 'set-cookie': private})
        with self.assertRaises(ss.Rejected) as caught:
            self.go('https://files.example/' + private, {'https://files.example/' + private: reply})
        self.assertIn('type=other range=other redirects=0 body=html', caught.exception.why)
        self.assertNotIn(private, caught.exception.why)

    def test_headers_reach_the_server_and_the_size_floor_applies(self):
        gate = lambda headers, rng: media() if headers.get('Referer') == 'https://site.example/' else page(403, 'text/plain')
        found, world = self.go('https://files.example/f.mp4', {'https://files.example/f.mp4': gate}, {'Referer': 'https://site.example/'})
        self.assertEqual(world.probes[0][2], {'Referer': 'https://site.example/'})
        with self.assertRaises(ss.Rejected):
            self.go('https://files.example/f.mp4', {'https://files.example/f.mp4': gate})
        with self.assertRaises(ss.Rejected) as caught:
            self.go('https://files.example/f.mp4', {'https://files.example/f.mp4': media(size=1000)}, min_bytes=50 << 20)
        self.assertEqual(caught.exception.why, 'too small')

    def test_a_playlist_is_judged_by_what_it_is_not_by_notwebready(self):
        playlist = {'status': 200, 'headers': {'content-type': 'application/vnd.apple.mpegurl'}, 'location': '', 'body': '#EXTM3U\n#EXT-X-VERSION:3', 'error': ''}
        found, _ = self.go('https://stream.example/master.m3u8', {'https://stream.example/master.m3u8': playlist}, {'Referer': 'https://stream.example/'})
        self.assertEqual(found['kind'], 'hls')
        with self.assertRaises(ss.Rejected):
            self.go('https://stream.example/master.m3u8', {'https://stream.example/master.m3u8': dict(playlist, body='<html>')})
        with self.assertRaises(ss.Rejected):
            self.go(BASE + '/pl.m3u8', {BASE + '/pl.m3u8': playlist})      # the addon's own origin carrying a playlist: a relay

    def test_cancel_stops_before_any_request(self):
        world = World([], {})
        with self.assertRaises(ss.Rejected):
            ss.resolve('https://files.example/f.mp4', {}, ss.origin_of(BASE), world.probe, cancel=lambda: True)
        self.assertEqual(world.probes, [])


class Parsing(unittest.TestCase):
    def test_donation_torrents_and_junk_are_dropped_and_metadata_kept(self):
        body = json.dumps(answer(
            {'name': 'SUPPORT', 'title': 'tap to donate', 'externalUrl': 'https://donate.example/'},
            {'name': 't', 'title': 'x', 'infoHash': 'a' * 40},
            {'name': 'y', 'title': 'x', 'ytId': 'abc'},
            stream('https://files.example/a.mp4', behaviorHints={'proxyHeaders': {'request': {'Referer': 'https://r.example/', 'User-Agent': 'UA'}}, 'fileName': 'Old.Film.1968.720p.mp4'},
                   subtitles=[{'url': 'https://subs.example/en.vtt', 'lang': 'eng'}, {'url': 'file:///etc/passwd', 'lang': 'x'}]),
            stream('https://files.example/b.m3u8', behaviorHints={'notWebReady': True, 'proxyHeaders': {'request': {'Referer': 'https://r.example/'}}}),
            stream('https://files.example/c.mp4', behaviorHints={'proxyHeaders': {'request': {'Bad\nName': 'x'}}}),
            stream('ftp://files.example/d.mp4')))
        found, skipped = stremio_addon.parse_streams(body, MOVIE, 'x', allow_not_web_ready=True)
        self.assertEqual([c['url'] for c in found], ['https://files.example/a.mp4', 'https://files.example/b.m3u8'])
        self.assertEqual(found[0]['headers'], {'Referer': 'https://r.example/', 'User-Agent': 'UA'})
        self.assertEqual([s['url'] for s in found[0]['subtitles']], ['https://subs.example/en.vtt'])
        self.assertEqual((found[0]['quality'], round(found[0]['size'], 2)), ('720p', 3.0))
        self.assertFalse(found[1]['web_ready'])
        self.assertEqual((skipped['externalUrl'], skipped['infoHash'], skipped['ytId'], skipped['bad_headers'], skipped['bad_url']), (1, 1, 1, 1, 1))

    def test_the_old_default_still_drops_notwebready(self):
        found, skipped = stremio_addon.parse_streams(json.dumps(answer(stream('https://x.example/a.m3u8', behaviorHints={'notWebReady': True}))), MOVIE)
        self.assertEqual((found, skipped), ([], {'notWebReady': 1}))


def good_files():
    return {'https://files.example/film.mp4': media(), BASE + '/resolve/film': redirect('https://files.example/film.mp4'),
            BASE + '/relay/other': media(2 * GB), 'https://files.example/headers.mp4': lambda h, r: media() if h.get('Referer') == 'https://r.example/' else page(403, 'text/plain')}


SUB = [{'url': 'https://subs.example/en.vtt', 'lang': 'eng'}]


def good_answer():
    return answer(
        {'name': '\u2615', 'title': 'SUPPORT / donate', 'externalUrl': 'https://donate.example/'},
        stream(BASE + '/resolve/film', subtitles=SUB),
        stream('https://files.example/film.mp4?token=1', title='Old.Film.1968.720p.mkv\n3.00 GB'),      # the same file again (query string only)
        stream(BASE + '/relay/other', name='[HS+] Sootio 1080p'),      # bytes from the addon itself
        stream('https://files.example/headers.mp4', title='Old.Film.1968.480p.avi\r\n2.00 GB', name='[HS+] Sootio 480p', behaviorHints={'proxyHeaders': {'request': {'Referer': 'https://r.example/'}}}),
        {'name': 'torrent', 'title': 'x', 'infoHash': 'b' * 40})


class Scanning(unittest.TestCase):
    def setUp(self):
        ss._rest.clear()
        ss._budgets.clear()

    def run_scan(self, world, **kw):
        lines = []
        kw.setdefault('has_debrid', False)
        kw.setdefault('min_bytes', 0)
        kw.setdefault('workers', 8)      # every candidate of the fixture is checked side by side: these tests read the whole list
        with mock.patch.dict(sys.modules, {'p2p_switch': None}):
            found = ss.scan(MOVIE, endpoints=[ENDPOINT], fetch=world.fetch, probe=world.probe, log=lines.append, **kw)
        return found, lines

    def test_search_to_picker_to_playback(self):
        world = World([good_answer()], good_files())
        found, lines = self.run_scan(world)
        self.assertEqual(world.fetches, [ASKED], 'one stream request, to the documented route')
        self.assertEqual([item['url'] for item in found], ['https://files.example/film.mp4', 'https://files.example/headers.mp4'], 'relay and duplicate and donation dropped')
        self.assertEqual(found[0]['subtitles'], SUB)
        self.assertEqual(found[1]['headers'], {'Referer': 'https://r.example/'})
        self.assertTrue(all('http' not in line and 'agg.example' not in line for line in lines), lines)
        labels = provider_fallback.picker_items(ss.picker_candidates(found))
        self.assertEqual(len(labels), 2)
        self.assertTrue(all(isinstance(label, str) and label for label in labels))
        url = hs.play_url(found[1])
        self.assertEqual(url, 'https://files.example/headers.mp4|Referer=https%3A%2F%2Fr.example%2F')
        result = hs.play_result(types.SimpleNamespace(wait=lambda hold: found[0], stop=lambda: None), own_pipeline.Result(own_pipeline.NO_SERVICE), None)
        self.assertEqual(result.kind, own_pipeline.PLAY)
        self.assertEqual(result.item['subtitles'], SUB)

    def test_episode_route_and_other_episodes_are_left_out(self):
        url = ss.stream_url(BASE, CONFIG, EPISODE)
        self.assertTrue(url.endswith('/stream/series/tt0043194:1:1.json'))
        found, _ = stremio_addon.parse_streams(json.dumps(answer(stream('https://f.example/a.mp4', title='Old.Show.S01E01.mkv'), stream('https://f.example/b.mp4', title='Old.Show.S01E02.mkv'))), EPISODE)
        self.assertEqual([c['url'] for c in found], ['https://f.example/a.mp4'])

    def test_native_results_stay_and_only_established_overlaps_are_removed(self):
        native = [{'url': 'https://archive.org/download/id/film.mp4', 'name': 'Old Film', 'size': 3 * GB, 'site': 'archive'}]
        extra = [{'url': 'https://agg.example/resolve/x', 'chain': ['https://agg.example/resolve/x', 'https://archive.org/download/id/film.mp4', 'https://ia800.us.archive.org/1/film.mp4'], 'name': 'x', 'size': 1},
                 {'url': 'https://other.example/o.mp4', 'name': 'Old Film', 'size': 3 * GB},      # same name and size on another host: NOT established, so kept
                 {'url': 'https://third.example/t.mp4', 'name': 'Third', 'size': 5}]
        merged = ss.merge(native, extra)
        self.assertEqual([m['url'] for m in merged], ['https://archive.org/download/id/film.mp4', 'https://other.example/o.mp4', 'https://third.example/t.mp4'])
        self.assertIs(merged[0], native[0])

    def test_verification_stops_after_enough_files(self):
        many = answer(*[stream('https://files.example/f%d.mp4' % i, title='F%d.720p.mkv\n%d.00 GB' % (i, i + 1)) for i in range(8)])
        files = dict((('https://files.example/f%d.mp4' % i), media()) for i in range(8))
        world = World([many], files)
        found = ss.scan(MOVIE, endpoints=[ENDPOINT], fetch=world.fetch, probe=world.probe, has_debrid=False, min_bytes=0, want=2)
        self.assertEqual(len(found), 2)
        self.assertLess(len(world.probes), 16, 'not all 8 were checked (two reads each): no new check starts once the best verified one is known')

    def test_query_strings_are_not_stripped_blindly(self):
        distinct = [{'url': 'https://h.example/play?id=1'}, {'url': 'https://h.example/play?id=2'}, {'url': 'https://h.example/play?id=1&quality=720'}]
        self.assertEqual(len(ss.merge([], distinct)), 3, 'different files behind one path stay different')
        signed = [{'url': 'https://h.example/f.mp4?token=aaa&expires=1'}, {'url': 'https://h.example/f.mp4?expires=2&token=bbb'},
                  {'url': 'https://h.example/f.mp4?X-Amz-Signature=zzz&X-Amz-Expires=60'}]
        self.assertEqual(len(ss.merge([], signed)), 1, 'only signing parameters are ignored: these are one file')
        self.assertEqual(len(ss.merge([], [{'url': 'https://h.example/f.mp4?v=1&token=a'}, {'url': 'https://h.example/f.mp4?v=2&token=a'}])), 2)

    def test_name_and_size_alone_never_merge(self):
        same = [{'url': 'https://a.example/x.mkv', 'name': 'Film.2020.1080p.mkv', 'size': 4 * GB}, {'url': 'https://b.example/y.mkv', 'name': 'Film.2020.1080p.mkv', 'size': 4 * GB}]
        self.assertEqual(len(ss.merge([], same)), 2)

    def test_internet_archive_video_is_kept_and_compressed_archives_are_dropped(self):
        body = json.dumps(answer(
            dict(stream('https://archive.org/download/Night_Of_The_Living_Dead/Night.mp4', name='[HS+] Sootio 480p'), httpProvider='InternetArchive',
                 behaviorHints={'fileName': 'Night.mp4', 'bingeGroup': 'internetarchive-streams'}),
            {'name': 'x', 'title': 'Old.Film.rar', 'url': 'https://files.example/a.bin', 'rarUrls': [{'url': 'https://files.example/a.rar'}]},
            {'name': 'x', 'title': 'Old.Film.zip', 'url': 'https://files.example/a.bin', 'zipUrls': [{'url': 'https://files.example/a.zip'}]},
            stream('https://files.example/movie.zip'), stream('https://files.example/movie.RAR'), stream('https://files.example/movie.7z'), stream('https://files.example/movie.r01')))
        found, skipped = stremio_addon.parse_streams(body, MOVIE, 'x', allow_not_web_ready=True)
        self.assertEqual([c['url'] for c in found], ['https://archive.org/download/Night_Of_The_Living_Dead/Night.mp4'])
        self.assertEqual((skipped.get('rarUrls'), skipped.get('zipUrls'), skipped.get('compressed')), (1, 1, 4))

    def test_the_candidate_configuration_is_explicit_minimal_and_enabled_for_validation(self):
        base, config = ss.CANDIDATE
        self.assertEqual(base, 'https://sooti.click')
        entry = config['DebridServices'][0]
        import sootio_http
        self.assertEqual(config, sootio_http.configuration(), 'all thirteen reviewed HTTP sources, no key or proxy')
        self.assertEqual(entry['provider'], 'httpstreaming')
        self.assertEqual(ss.ENDPOINTS[0], ss.CANDIDATE, 'the existing Archive-only Sootio fallback stays first')
        self.assertEqual(ss.ENDPOINTS[1], ss.stremio_111477.ENDPOINT, 'operator addon is guarded by loaded HTTP/1.1 and the free-HTTP gate')
        self.assertFalse(ss.AGGREGATE)
        url = ss.stream_url(base, config, MOVIE)
        self.assertEqual(urllib.parse.unquote(url.split('/stream/')[0][len(base) + 1:]), json.dumps(config, separators=(',', ':')))
        self.assertTrue(url.endswith('/stream/movie/tt0063350.json'))

    def hosted(self, aggregate, native_found):
        world = World([good_answer()], good_files())
        calls = []
        real = ss.scan

        def spy(request, **kw):
            calls.append(1)
            return real(request, endpoints=[ENDPOINT], fetch=world.fetch, probe=world.probe, has_debrid=False, min_bytes=0, workers=8, **{k: v for k, v in kw.items() if k in ('log', 'cancel', 'clock', 'gate')})
        with mock.patch.dict(sys.modules, {'p2p_switch': None}), mock.patch.object(ss, 'ENDPOINTS', (ENDPOINT,)), mock.patch.object(ss, 'AGGREGATE', aggregate), \
                mock.patch.object(ss, 'scan', spy), mock.patch.object(hs, 'scan_4khdhub', lambda *a, **k: native_found), mock.patch.dict('sys.modules', {'archive_sources': types.SimpleNamespace(scan=lambda *a, **k: None)}):
            found = hs.scan(MOVIE, fetch=lambda *a, **k: {'status': 404, 'headers': {}, 'body': '', 'final': '', 'error': ''}, has_debrid=False)
        return found, calls

    def test_with_a_wait_set_a_native_file_means_no_outside_request(self):
        """The app sets none since 2026-12-30 (LAST_START_SECONDS): our own sites never had a file by then."""
        native = {'url': 'https://files.example/native.mkv', 'headers': {}, 'size': 9 * GB, 'type': 'video/x-matroska', 'quality': '1080p', 'name': 'n', 'site': '4khdhub'}
        with mock.patch.object(hs, 'LAST_START_SECONDS', 1.5):
            found, calls = self.hosted(False, native)
        self.assertEqual((calls, found['url']), ([], native['url']))
        found, calls = self.hosted(False, None)
        self.assertEqual(len(calls), 1)
        self.assertEqual((found['site'], found['url']), ('addon', 'https://files.example/film.mp4'))

    def test_aggregate_mode_keeps_native_first_and_adds_the_rest_as_alternatives(self):
        native = {'url': 'https://files.example/film.mp4', 'headers': {}, 'size': 3 * GB, 'type': 'video/mp4', 'quality': '720p', 'name': 'n', 'site': '4khdhub'}
        found, calls = self.hosted(True, native)
        self.assertEqual(len(calls), 1)
        self.assertEqual((found['site'], found['url']), ('4khdhub', native['url']), 'native stays the first')
        self.assertEqual([a['url'] for a in found['alternatives']], ['https://files.example/headers.mp4'], 'the duplicate of the native file is not repeated')

    def test_hosted_scan_asks_the_addon_only_when_native_finds_nothing(self):
        with mock.patch.object(ss, 'ENDPOINTS', ()):      # no endpoint: nothing is asked
            world = World([good_answer()], good_files())
            calls = []
            with mock.patch.dict(sys.modules, {'p2p_switch': None}):
                self.assertIsNone(hs.scan({'media_type': 'movie', 'title': 'Unknown Thing', 'year': 2001}, fetch=lambda url, **kw: calls.append(url) or {'status': 404, 'headers': {}, 'body': '', 'final': url, 'error': ''},
                                          has_debrid=False))
            self.assertEqual([c for c in calls if 'agg.example' in c], [])

    def test_a_broken_answer_is_never_an_error(self):
        for reply in ({'status': 200, 'headers': {}, 'body': 'not json', 'final': '', 'error': ''}, {'status': 500, 'headers': {}, 'body': '', 'final': '', 'error': ''},
                      {'status': 0, 'headers': {}, 'body': '', 'final': '', 'error': 'URLError'}, {'status': 200, 'headers': {}, 'body': '{"streams": 5}', 'final': '', 'error': ''}):
            self.assertEqual(self.run_scan(World([reply], {}))[0], [])


class Retrying(unittest.TestCase):
    def setUp(self):
        ss._rest.clear()
        ss._budgets.clear()
        self.now = [0.0]

    def clock(self):
        return self.now[0]

    def sleep(self, seconds):
        self.now[0] += seconds

    def ask(self, replies, **policy):
        world = World(replies, {})
        cancel = policy.pop('cancel', None)
        found, notes = ss.ask(ENDPOINT, MOVIE, world.fetch, cancel=cancel, clock=self.clock, sleep=self.sleep, policy=ss.Policy(**policy))
        return world, found, notes

    def test_no_retry_by_default(self):
        world, found, _ = self.ask([answer(), answer(stream('https://f.example/a.mp4'))])
        self.assertEqual((len(world.fetches), found), (1, []))

    def test_one_more_ask_when_a_policy_allows_it_and_the_first_is_empty(self):
        world, found, _ = self.ask([answer(), answer(stream('https://f.example/a.mp4'))], attempts=2, gap=3.0)
        self.assertEqual((len(world.fetches), len(found)), (2, 1))
        self.assertGreaterEqual(self.now[0], 3.0)

    def test_attempts_are_a_hard_cap(self):
        world, _, _ = self.ask([answer()], attempts=3, gap=1.0)
        self.assertEqual(len(world.fetches), 3)
        world, _, _ = self.ask([answer()], attempts=99, gap=1.0)
        self.assertLessEqual(len(world.fetches), 10, 'the endpoint budget caps it')

    def test_the_total_timeout_is_strict(self):
        world, _, notes = self.ask([answer()], attempts=5, gap=6.0, total=10.0)
        self.assertLessEqual(self.now[0], 10.0 + 1e-9)
        self.assertLessEqual(len(world.fetches), 2)

    def test_cancel_during_the_wait_stops_everything(self):
        count = [0]

        def cancel():
            count[0] += 1
            return count[0] > 3
        world, found, _ = self.ask([answer()], attempts=4, gap=5.0, cancel=cancel)
        self.assertEqual(len(world.fetches), 1)
        self.assertEqual(found, [])
        world, found, notes = self.ask([answer()], attempts=4, cancel=lambda: True)
        self.assertEqual((world.fetches, notes), ([], ['canceled']))

    def test_low_rate_headers_stop_a_retry(self):
        low = {'status': 200, 'headers': {'ratelimit-remaining': '5'}, 'body': json.dumps(answer()), 'final': '', 'error': ''}
        world, _, _ = self.ask([low], attempts=3, gap=1.0, min_remaining=20)
        self.assertEqual(len(world.fetches), 1)

    def test_a_refusal_never_retries_and_rests_the_endpoint(self):
        for status in (429, 403, 503):
            ss._rest.clear()
            ss._budgets.clear()
            world, found, notes = self.ask([{'status': status, 'headers': {}, 'body': '', 'final': '', 'error': ''}], attempts=3, gap=1.0)
            self.assertEqual((len(world.fetches), found, notes), (1, [], ['refused']))
            again, _, notes = self.ask([answer(stream('https://f.example/a.mp4'))], attempts=3)
            self.assertEqual((again.fetches, notes), ([], ['resting']))
        ss._rest.clear()
        challenge = {'status': 200, 'headers': {'cf-mitigated': 'challenge'}, 'body': '', 'final': '', 'error': ''}
        world, _, notes = self.ask([challenge], attempts=3)
        self.assertEqual((len(world.fetches), notes), (1, ['refused']))

    def test_the_request_budget_holds_across_asks(self):
        ss._budgets[BASE] = ss.Budget(limit=2, window=600.0, clock=self.clock)
        counts = []
        for _ in range(4):
            world, _, _ = self.ask([answer()])
            counts.append(len(world.fetches))
        self.assertEqual(counts, [1, 1, 0, 0])


COMBOS = ((False, False, True), (False, True, True), (True, False, False), (True, True, False))      # P2P on with nobody signed in: hosted files first


def fake_p2p(on):
    module = types.ModuleType('p2p_switch')
    module.path = lambda profile=None: ''
    module.on = lambda profile=None: on
    return module


class Gate(unittest.TestCase):
    def setUp(self):
        ss._rest.clear()
        ss._budgets.clear()

    def test_four_combinations_and_no_request_when_excluded(self):
        for debrid, p2p, _pathway in COMBOS:
            expected = not debrid and not p2p      # stricter than the pathway's own check (Sir, 2026-12-25): this server is asked with no debrid AND P2P off only
            world = World([good_answer()], good_files())
            with mock.patch.dict(sys.modules, {'p2p_switch': fake_p2p(p2p)}):
                found = ss.scan(MOVIE, endpoints=[ENDPOINT], fetch=world.fetch, probe=world.probe, has_debrid=debrid, min_bytes=0)
            if expected:
                self.assertTrue(found and world.fetches, 'eligible')
            else:
                self.assertEqual((found, world.fetches, world.probes), ([], [], []), 'debrid=%s p2p=%s' % (debrid, p2p))

    def test_unknown_state_and_no_endpoint_make_no_request(self):
        world = World([good_answer()], good_files())
        broken = types.ModuleType('p2p_switch')
        broken.path = lambda profile=None: ''
        broken.on = mock.Mock(side_effect=RuntimeError('x'))
        with mock.patch.dict(sys.modules, {'p2p_switch': broken}):
            self.assertEqual(ss.scan(MOVIE, endpoints=[ENDPOINT], fetch=world.fetch, probe=world.probe, has_debrid=False), [])
        with mock.patch.dict(sys.modules, {'p2p_switch': None}):
            self.assertEqual(ss.scan(MOVIE, endpoints=(), fetch=world.fetch, probe=world.probe, has_debrid=False), [], 'no endpoint, no request')
        self.assertEqual((world.fetches, world.probes), ([], []))

    def test_the_hosted_route_with_the_gate_closed_never_reaches_the_addon(self):
        world = World([good_answer()], good_files())
        with mock.patch.dict(sys.modules, {'p2p_switch': fake_p2p(False)}), mock.patch.object(ss, 'ENDPOINTS', (ENDPOINT,)):
            self.assertIsNone(hs.scan({'media_type': 'movie', 'title': 'Unknown Thing', 'year': 2001}, fetch=world.fetch, has_debrid=True))
        self.assertEqual(world.fetches, [])

    def test_no_new_setting_or_address_entry(self):
        for name in ('set_switch', 'manifest_url', 'api_key', 'add_endpoint', 'save'):
            self.assertFalse(hasattr(ss, name))
        import inspect
        self.assertNotIn('input(', inspect.getsource(ss))


class ParallelVerify(unittest.TestCase):
    """The candidates are checked side by side; the answer is the best-ranked one that verified, released as soon as every better-ranked one has finished."""

    def make(self, outcomes):
        """outcomes: per candidate, (seconds to take, True to verify). Candidate i is 'https://files.example/f<i>.mp4'."""
        import threading
        import time as _time
        started, lock = [], threading.Lock()
        urls = ['https://files.example/f%d.mp4' % i for i in range(len(outcomes))]
        candidates = [{'url': u, 'headers': {}, 'quality': '', 'name': 'F', 'subtitles': []} for u in urls]

        def resolve(url, headers, origin, probe, cancel, allow_local, floor):
            i = urls.index(url)
            with lock:
                started.append(i)
            _time.sleep(outcomes[i][0])
            if not outcomes[i][1]:
                raise ss.Rejected('refused')
            return {'url': url, 'size': 1 << 30, 'type': 'video/mp4', 'kind': 'file', 'chain': []}
        return candidates, resolve, started

    def go(self, outcomes, want=3, workers=3, cancel=None):
        candidates, resolve, started = self.make(outcomes)
        dropped = {}
        with mock.patch.object(ss, 'resolve', resolve):
            t0 = time.monotonic()
            got = ss.verify(candidates, 'https://sooti.info', None, cancel, False, 0, want, dropped, workers=workers)
            took = time.monotonic() - t0
        return [g['url'][-6:-4] for g in got], took, sorted(started), dropped

    def test_the_best_ranked_verified_file_comes_first_even_if_a_worse_one_answers_sooner(self):
        got, took, started, _ = self.go([(0.4, True), (0.0, True), (0.0, True)])
        self.assertEqual(got, ['f0', 'f1', 'f2'], 'rank order, not the order of arrival')

    def test_it_does_not_wait_for_slow_worse_candidates_beyond_the_grace(self):
        got, took, started, _ = self.go([(0.0, True), (5.0, True), (5.0, True)])
        self.assertEqual(got[0][-1], '0')
        self.assertLess(took, 3.0, 'released after the grace, not after the 5 s checks')

    def test_the_quality_somebody_waits_for_is_looked_at_first_and_ends_the_wait(self):
        import hosted_shelf
        candidates, resolve, started = self.make([(3.0, True)] * 4 + [(0.1, False), (0.1, True)])
        for number, item in enumerate(candidates):
            item['quality'] = '2160p' if number < 4 else '1080p'
        shelf = hosted_shelf.Shelf(20)
        shelf.tapped = '1080p'
        with mock.patch.object(ss, 'resolve', resolve):
            began = time.monotonic()
            got = ss.verify(candidates, 'https://sooti.info', None, None, False, 0, 1, {}, workers=1, checking=hosted_shelf.Lane(shelf, 0))
        self.assertEqual(([item['url'][-6:-4] for item in got], started), (['f5'], [4, 5]))
        self.assertLess(time.monotonic() - began, 2)

    def test_a_refused_better_candidate_hands_over_to_the_next_that_verified(self):
        got, took, started, dropped = self.go([(0.1, False), (0.0, True), (0.0, True)])
        self.assertEqual(got[0][-1], '1')
        self.assertEqual(dropped, {'refused': 1})

    def test_a_slow_first_candidate_is_waited_for_not_skipped(self):
        got, took, started, _ = self.go([(0.5, True), (0.0, True), (0.0, True)])
        self.assertEqual(got[0][-1], '0')
        self.assertGreaterEqual(took, 0.45)

    def test_no_new_check_starts_once_the_answer_is_known_and_at_most_three_run_at_once(self):
        got, took, started, _ = self.go([(0.0, True)] * 8)
        self.assertEqual(started, [0, 1, 2], 'the first three only')

    def test_lower_ranked_success_stops_new_checks_while_higher_rank_is_pending(self):
        got, took, started, dropped = self.go([(0.15, False), (0.0, True)] + [(0.0, True)] * 6)
        self.assertEqual(started, [0, 1, 2])
        self.assertEqual(got[0], 'f1')
        self.assertEqual(dropped, {'refused': 1})

    def test_nothing_verified_checks_them_all_and_returns_nothing(self):
        got, took, started, dropped = self.go([(0.0, False)] * 5)
        self.assertEqual((got, started, dropped), ([], [0, 1, 2, 3, 4], {'refused': 5}))

    def test_when_all_wait_for_long_the_next_link_of_the_same_source_gets_its_turn(self):
        """Inception, 2026-12-31: six links of one server, three held the places for 8 s each, and the time was up."""
        with mock.patch.object(ss, 'SLOW_SECONDS', .1):
            got, took, started, _ = self.go([(3.0, False)] * 3 + [(0.0, True)])
        self.assertEqual((got, started), (['f3'], [0, 1, 2, 3]))
        self.assertLess(took, 2.5)

    def test_a_cancel_returns_quickly_with_what_is_verified(self):
        got, took, started, _ = self.go([(3.0, True)] * 3, cancel=lambda: True)
        self.assertLess(took, 1.0)

    def test_it_is_faster_than_one_after_another(self):
        got, took, started, _ = self.go([(0.4, False), (0.4, False), (0.4, True)])
        self.assertLess(took, 1.0, 'three 0.4 s checks side by side: about 0.4 s, not 1.2 s')
        self.assertEqual(got[0][-1], '2')


# What a media host answered when its Cloudflare Workers plan was used up (observed 2026-12-25, redacted): status 429, no Retry-After, Cloudflare's own error page, error 1027.
PLAN_LIMIT_PAGE = {'status': 429, 'headers': {'content-type': 'text/html; charset=UTF-8', 'server': 'cloudflare', 'cache-control': 'private, max-age=0, no-store'},
                   'location': '', 'error': '',
                   'body': '<title>This website has been temporarily rate limited | worker | Cloudflare</title><h2>Error 1027</h2>You cannot access this site because the owner has reached their plan limits.'}


class MediaHostLimits(unittest.TestCase):
    """A host that LIMITS us (429, a busy 503 with Retry-After, a challenge) rests the whole endpoint: no other candidate of it is asked, its Retry-After is honoured, REST_SECONDS applies
    otherwise, and nothing else (another endpoint, the native sources) is held back."""
    def setUp(self):
        ss._rest.clear()
        ss._budgets.clear()
        self.now = [100.0]
        self.say = []
        hs._file_waits.clear()

    def clock(self):
        return self.now[0]

    def with_limit(self, limit_answer, files=3, endpoints=None, **kw):
        hs._file_waits.clear()  # each fictional World has its own file hosts
        urls = ['https://w%d.example/d/%d.mkv' % (n, n) for n in range(files)]
        listing = answer(*[stream(u, title='Old.Film.1968.1080p.mkv\n\U0001F4BE 3.00 GB') for u in urls])
        world = World([listing], dict((u, limit_answer) for u in urls))
        with mock.patch.dict(sys.modules, {'p2p_switch': None}):
            found = ss.scan(MOVIE, endpoints=endpoints or [ENDPOINT], fetch=world.fetch, probe=world.probe, log=self.say.append, has_debrid=False, min_bytes=0, workers=kw.pop('workers', 1),
                            clock=self.clock, **kw)
        return found, world

    def test_a_429_on_the_first_candidate_stops_the_others_and_rests_the_endpoint(self):
        found, world = self.with_limit(PLAN_LIMIT_PAGE)
        self.assertEqual(found, [])
        self.assertEqual(len(world.probes), 1, 'one request to the limited host, not one per candidate')
        self.assertEqual(ss._rest[BASE], 100.0 + ss.REST_SECONDS, 'no Retry-After: the bounded default')
        again, world2 = self.with_limit(media())
        self.assertEqual((world2.fetches, world2.probes), ([], []), 'resting: no stream request and no media request')

    def test_side_by_side_checks_start_no_new_candidate_after_the_first_limit(self):
        found, world = self.with_limit(PLAN_LIMIT_PAGE, files=9, workers=3)
        self.assertLessEqual(len(world.probes), 3, 'only the checks already running; none of the other six is started')
        self.assertIn(BASE, ss._rest)

    def test_retry_after_is_honoured_in_seconds_and_as_a_date_and_bounded(self):
        for header, expect in (('120', 120), ('999999999', ss.MAX_REST_SECONDS), ('0', 1), ('soon', ss.REST_SECONDS), ('-5', ss.REST_SECONDS)):
            ss._rest.clear()
            ss._budgets.clear()
            limited = dict(PLAN_LIMIT_PAGE, headers=dict(PLAN_LIMIT_PAGE['headers'], **{'retry-after': header}))
            self.with_limit(limited)
            self.assertEqual(ss._rest[BASE] - 100.0, expect, header)
        import email.utils
        then = 1800000000.0
        self.assertEqual(ss.retry_after({'retry-after': email.utils.formatdate(then + 60, usegmt=True)}, now=then), 60)      # an HTTP date: the seconds left until then
        self.assertEqual(ss.retry_after({'retry-after': email.utils.formatdate(then - 60, usegmt=True)}, now=then), 1, 'a date in the past is the shortest rest, not a negative one')

    def test_a_busy_503_with_retry_after_rests_but_a_plain_503_is_only_that_candidate(self):
        found, world = self.with_limit({'status': 503, 'headers': {'retry-after': '30'}, 'location': '', 'body': '', 'error': ''})
        self.assertEqual((len(world.probes), ss._rest[BASE] - 100.0), (1, 30))
        ss._rest.clear()
        ss._budgets.clear()
        found, world = self.with_limit({'status': 503, 'headers': {}, 'location': '', 'body': '', 'error': ''})
        self.assertEqual(len(world.probes), 3, 'a plain 503 says nothing about the others')
        self.assertNotIn(BASE, ss._rest)

    def test_a_403_and_a_404_are_only_that_candidate(self):
        for status in (403, 404):
            ss._rest.clear()
            ss._budgets.clear()
            found, world = self.with_limit({'status': status, 'headers': {}, 'location': '', 'body': '', 'error': ''})
            self.assertEqual(len(world.probes), 3, status)
            self.assertNotIn(BASE, ss._rest)

    def test_a_challenge_on_a_file_rests_the_endpoint(self):
        found, world = self.with_limit({'status': 403, 'headers': {'cf-mitigated': 'challenge'}, 'location': '', 'body': '', 'error': ''})
        self.assertEqual(len(world.probes), 1)
        self.assertEqual(ss._rest[BASE] - 100.0, ss.REST_SECONDS)

    def test_a_limit_on_the_open_ended_read_counts_too(self):
        calls = []

        def second_read_limited(headers, byte_range):
            calls.append(byte_range)
            return media() if byte_range == 'bytes=0-0' else PLAN_LIMIT_PAGE
        urls = ['https://w%d.example/d/%d.mkv' % (n, n) for n in range(3)]
        world = World([answer(*[stream(u, title='Old.Film.1968.1080p.mkv\n\U0001F4BE 3.00 GB') for u in urls])], dict((u, second_read_limited) for u in urls))
        with mock.patch.dict(sys.modules, {'p2p_switch': None}):
            found = ss.scan(MOVIE, endpoints=[ENDPOINT], fetch=world.fetch, probe=world.probe, log=self.say.append, has_debrid=False, min_bytes=0, workers=1, clock=self.clock)
        self.assertEqual(found, [])
        self.assertEqual(calls, ['bytes=0-'], 'the first candidate only, then no other candidate')
        self.assertIn(BASE, ss._rest)

    def test_a_plain_503_or_403_on_the_open_ended_read_is_only_that_candidate(self):
        for status in (503, 403):
            ss._rest.clear()
            ss._budgets.clear()
            urls = ['https://w%d.example/d/%d.mkv' % (n, n) for n in range(3)]
            reads = lambda headers, byte_range, status=status: media() if byte_range == 'bytes=0-0' else {'status': status, 'headers': {}, 'location': '', 'body': '', 'error': ''}
            world = World([answer(*[stream(u, title='Old.Film.1968.1080p.mkv\n\U0001F4BE 3.00 GB') for u in urls])], dict((u, reads) for u in urls))
            with mock.patch.dict(sys.modules, {'p2p_switch': None}):
                ss.scan(MOVIE, endpoints=[ENDPOINT], fetch=world.fetch, probe=world.probe, log=self.say.append, has_debrid=False, min_bytes=0, workers=1, clock=self.clock)
            self.assertEqual(len(world.probes), 3, 'every candidate got its read: %s' % status)
            self.assertNotIn(BASE, ss._rest)

    def test_one_read_per_file_and_a_second_only_for_a_whole_answer(self):
        """2026-12-30: a slow server took 5 to 8 s for the two reads of one file. The open-ended one names the size too."""
        whole = {'status': 200, 'headers': {'content-type': 'video/x-matroska'}, 'location': '', 'body': '', 'error': ''}
        for reads, asked, good in ((lambda rng: media(), ['bytes=0-'], True), (lambda rng: media() if rng == 'bytes=0-0' else whole, ['bytes=0-', 'bytes=0-0'], True),
                                   (lambda rng: whole, ['bytes=0-', 'bytes=0-0'], False)):
            calls = []

            def probe(url, headers=None, byte_range=None, timeout=0, read=1):
                calls.append(byte_range)
                return reads(byte_range)
            try:
                found = bool(ss.resolve('https://files.example/a.mkv', {}, 'https://list.example', probe)['size'])
            except ss.Rejected as error:
                found = False
                self.assertEqual(error.why, 'no range support')
            self.assertEqual((calls, found), (asked, good))

    def test_a_stream_list_refusal_honours_its_retry_after_too(self):
        world = World([{'status': 429, 'headers': {'retry-after': '45'}, 'body': '', 'final': '', 'error': ''}], {})
        ss.ask(ENDPOINT, MOVIE, world.fetch, clock=self.clock)
        self.assertEqual(ss._rest[BASE] - 100.0, 45)
        ss._rest.clear()
        ss._budgets.clear()
        world = World([{'status': 429, 'headers': {}, 'body': '', 'final': '', 'error': ''}], {})
        ss.ask(ENDPOINT, MOVIE, world.fetch, clock=self.clock)
        self.assertEqual(ss._rest[BASE] - 100.0, ss.REST_SECONDS)

    def test_the_endpoint_is_asked_again_when_its_rest_is_over(self):
        self.with_limit(PLAN_LIMIT_PAGE)
        self.now[0] += ss.REST_SECONDS + 1
        found, world = self.with_limit(media())
        self.assertEqual(len(world.fetches), 1)
        self.assertTrue(found)

    def test_only_the_limited_endpoint_rests_another_one_and_the_native_sources_go_on(self):
        other = ('https://other.example', CONFIG)
        good = 'https://ok.example/f.mkv'
        urls_bad = ['https://w%d.example/d/%d.mkv' % (n, n) for n in range(2)]
        calls = {}

        def fetch(url, headers=None, byte_range=None, timeout=None):
            calls[url.split('/')[2]] = calls.get(url.split('/')[2], 0) + 1
            streams = [stream(u) for u in urls_bad] if url.startswith(BASE) else [stream(good)]
            return {'status': 200, 'headers': {}, 'body': json.dumps(answer(*streams)), 'final': url, 'error': ''}

        def probe(url, headers=None, byte_range=None, timeout=None, read=1):
            return PLAN_LIMIT_PAGE if url in urls_bad else media()
        with mock.patch.dict(sys.modules, {'p2p_switch': None}):
            found = ss.scan(MOVIE, endpoints=[ENDPOINT, other], fetch=fetch, probe=probe, log=self.say.append, has_debrid=False, min_bytes=0, workers=1, clock=self.clock)
        self.assertEqual([item['url'] for item in found], [good], 'the second endpoint still answered')
        self.assertIn(BASE, ss._rest)
        self.assertNotIn('https://other.example', ss._rest)
        self.assertNotIn('https://other.example', ' '.join(self.say))
        native = {'url': 'https://native.example/a.mp4', 'headers': {}, 'size': 3 * GB, 'type': 'video/mp4', 'quality': '1080p', 'name': 'n', 'site': 'archive', 'subtitles': []}
        self.assertEqual(ss.merge([native], []), [native], 'native results are not touched by an endpoint limit')


if __name__ == '__main__':
    unittest.main()
