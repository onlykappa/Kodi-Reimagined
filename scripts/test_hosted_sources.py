"""hosted_sources: reading a free file site's pages, picking the right title, trying the next row when one is dead, never working around a challenge page,
and the small hook in own_play. Made-up pages in the shapes measured on 2026-12-24 (10 Current/4KHDHub Step 0 probe results.md); no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import base64
import codecs
import itertools
import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
LIB = shared_files.LIB
sys.path.insert(0, str(LIB))
import hosted_sources as h  # noqa: E402
import own_domains as od  # noqa: E402
import own_pipeline  # noqa: E402

BASE = 'https://site.example'
GATE = 'https://gate.example/?id=%s'
HUB = 'https://hub.example/drive/%s'
BUTTONS = 'https://buttons.example/hubcloud.php?host=hubcloud&id=%s'
FILE = 'https://files.example/%s.mkv'
GB = 1 << 30
h.BASES = (BASE,)      # the tests' made-up site, not the real address


def b64(text):
    return base64.b64encode(text.encode()).decode()


def gate_page(target):
    """Inverse of the page's own hiding: joined = b64(b64(rot13(b64(json)))), split across script calls."""
    joined = b64(b64(codecs.encode(b64(json.dumps({'o': b64(target)})), 'rot13')))
    half = len(joined) // 2
    return "<script>s('o','%s');s('o','%s')</script>" % (joined[:half], joined[half:])


def card(href, title, year, series=False):
    return '<a href="%s" class="movie-card"><div class="movie-card-title">%s</div><div class="movie-card-meta">%s</div>%s</a>' % (
        href, title, year, '<span class="movie-card-format">Series</span>' if series else '<span class="movie-card-format">Movies</span>')


def movie_row(name, size, gate_id):
    return ('<div class="download-item border"><div>%s %s GB Hindi, English BluRay</div><a href="%s">Download HubCloud&nbsp;</a><a href="https://gate.example/?id=hd">Download HubDrive&nbsp;</a></div>'
            % (name, size, GATE % gate_id))


def episode_row(name, size, gate_id):
    return ('<div class="episode-download-item"><div class="episode-file-title">%s</div><span>Episode</span> %s GB<a href="%s">Download HubCloud&nbsp;</a></div>' % (name, size, GATE % gate_id))


MOVIE_PAGE = '<html>' + ''.join([
    movie_row('Big Film (2023) 2160p BluRay HEVC', '30.5', 'uhd'),
    movie_row('Big Film (2023) 1080p BluRay x264', '22.0', 'heavy'),
    movie_row('Big Film (2023) 1080p WEB-DL x265', '6.0', 'good'),
    movie_row('Big Film (2023) 1080p WEBRip x265', '2.5', 'small'),
    '<div class="download-item"><div>Big Film (2023) 1080p Hindi 5.0 GB</div><a href="%s">Download HubCloud&nbsp;</a></div>' % (GATE % 'hindi'),
]) + '</html>'

SERIES_PAGE = '<html>' + ''.join([
    '<div class="season-item"><div>S01 1080p WEB-DL English</div>',
    episode_row('Show.S01E01.Pilot.1080p.WEB-DL.mkv', '1.4', 'e1'),
    episode_row('Show.S01E02.Second.1080p.WEB-DL.mkv', '1.4', 'e2'),
    '</div><div class="season-item"><div>S02 1080p WEB-DL Hindi</div>',
    episode_row('Show.S02E01.Back.1080p.WEB-DL.mkv', '1.5', 'h1'),
    '</div>',
]) + '</html>'

BUTTON_PAGE = ('<a href="https://hub.example/drive/admin">Login</a><a href="https://t.me/x">@Telegram</a>'
               '<a href="https://pixeldrain.dev/u/abc123">Download [PixelServer : 2]</a><a href="https://hub.example/tg/go?x=1">Download From Telegram</a>'
               '<a href="https://files.example/%s.mkv">Download File [6 GB]</a><a href="https://files.example/%s-fsl.mkv">Download [FSLv2 Server]</a>'
               '<a href="https://hub.example/box">Download [TBOX Server]</a>')


def reply(status=200, body='', **headers):
    return {'status': status, 'headers': dict((k.replace('_', '-'), v) for k, v in headers.items()), 'body': body, 'final': '', 'error': ''}


def file_ok(gb):
    return reply(206, '', content_type='video/x-matroska', content_range='bytes 0-0/%d' % int(gb * GB))


class World(object):
    """url -> reply. A url not listed answers 404. Records the order and kind of requests (counts only)."""
    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, url, headers=None, byte_range=None, timeout=None):
        self.calls.append((url, bool(byte_range)))
        return self.routes.get(url, reply(404, 'not found'))


def full_world(good_gb=6.0, dead_first=True):
    """A movie whose best rows are dead and whose 6 GB row plays."""
    routes = {
        BASE + '/?s=Big+Film': reply(200, '<html>' + card('/big-film-movie-1/', 'Big Film', '2023') + card('/big-film-2-movie-2/', 'Big Film 2', '2024') + '</html>'),
        BASE + '/big-film-movie-1/': reply(200, MOVIE_PAGE),
    }
    for row, ok in (('good', True), ('small', True), ('heavy', False), ('uhd', False)):
        routes[GATE % row] = reply(200, gate_page(HUB % row))
        routes[HUB % row] = reply(200, '<a href="%s">Generate Direct Download Link</a>' % (BUTTONS % row))
        routes[BUTTONS % row] = reply(200, BUTTON_PAGE % (row, row))
    routes['https://pixeldrain.dev/api/file/abc123?download'] = reply(404, '{"success":false}', content_type='application/json')
    routes[FILE % 'good'] = file_ok(good_gb)
    routes[FILE % 'good' + ''] = file_ok(good_gb)
    routes[FILE % 'good-fsl'] = reply(403, '')
    routes[FILE % 'small'] = reply(403, '')
    routes[FILE % 'small-fsl'] = reply(404, '')
    routes[FILE % 'heavy'] = reply(404, '')
    return World(routes)


def request(**kw):
    base = {'media_type': 'movie', 'title': 'Big Film', 'year': 2023}
    base.update(kw)
    return base


class Reading(unittest.TestCase):
    def test_python_38_only(self):
        source = (LIB / 'hosted_sources.py').read_text(encoding='utf-8')
        ast.parse(source, feature_version=(3, 8))
        for banned in ('removeprefix', 'removesuffix', 'cancel_futures', ':=', 'match '):
            self.assertNotIn(banned, source.replace('Python 3.8 (Kodi on Windows): no str.removeprefix, no dict union, no builtin generics, nothing newer than 3.8.', ''))

    def test_on_by_default_with_no_setting(self):
        self.assertTrue(h.enabled(env={}, profile=''))
        with tempfile.TemporaryDirectory() as folder:
            self.assertTrue(h.enabled(env={}, profile=folder))
            self.assertFalse(hasattr(h, 'switched_on'))
            self.assertFalse(hasattr(h, 'set_switch'))

    def test_turned_off_only_for_testing_by_env_or_the_off_file(self):
        for value in ('0', 'off', 'false', 'no', ' OFF '):
            self.assertFalse(h.enabled(env={'KODIIOS_HOSTED': value}, profile=''), value)
        for value in ('1', 'on', 'true', 'yes'):
            self.assertTrue(h.enabled(env={'KODIIOS_HOSTED': value}, profile=''), value)
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, h.OFF_FLAG).write_text('')
            self.assertFalse(h.enabled(env={}, profile=folder))
            self.assertTrue(h.enabled(env={'KODIIOS_HOSTED': '1'}, profile=folder), 'the env flag still means on')
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'hosted_sources.on').write_text('')
            self.assertTrue(h.enabled(env={}, profile=folder), 'the old on-file means nothing now')

    def test_only_public_https(self):
        for bad in ('http://site.example/x', 'https://localhost/x', 'https://127.0.0.1/x', 'https://10.0.0.5/x', 'https://[::1]/x', 'file:///c:/x', 'https://' + 'user' + ':' + 'word' + '@site.example/x', ''):
            self.assertFalse(h.public(bad), bad)
        self.assertTrue(h.public('https://site.example/x'))
        self.assertTrue(h.public('https://8.8.8.8/x'))

    def test_cards_and_the_right_title(self):
        cards = h.parse_cards('<html>' + card('/a-movie-1/', 'Big Film', '2023') + card('/b-movie-2/', 'Big Film 2', '2024') + card('/c-series-3/', 'Big Film', '2023-2025 S01', series=True) + '</html>')
        self.assertEqual(len(cards), 3)
        self.assertEqual(h.pick_card(cards, ['Big Film'], 2023, False)['href'], '/a-movie-1/')
        self.assertEqual(h.pick_card(cards, ['Big Film'], 2024, False)['href'], '/a-movie-1/', 'a year off by one is the same film')
        self.assertIsNone(h.pick_card(cards, ['Big Film'], 2010, False), 'a different year is another film')
        self.assertIsNone(h.pick_card(cards, ['Big'], 2023, False), 'a look-alike title is not a match')
        self.assertEqual(h.pick_card(cards, ['Big Film'], None, True)['href'], '/c-series-3/')
        self.assertEqual(h.pick_card(h.parse_cards(card('/x-movie-9/', 'Dune: Part Two', '2024')), ['Dune Part Two'], 2024, False)['href'], '/x-movie-9/', 'punctuation does not matter')

    def test_movie_rows_and_order(self):
        rows = h.parse_rows(MOVIE_PAGE, False)
        self.assertEqual(len(rows), 4, 'the Hindi-only row is left out; the English one stays')
        order = [r['gate'] for r in h.order_rows(rows, False)]
        self.assertEqual(order, [GATE % 'good', GATE % 'small', GATE % 'heavy', GATE % 'uhd'], '1080p first, heavy ones after the sensible ones, 4K after 1080p')

    def test_episode_rows_by_season_and_episode(self):
        self.assertEqual([r['gate'] for r in h.parse_rows(SERIES_PAGE, True, 1, 2)], [GATE % 'e2'])
        self.assertEqual([r['gate'] for r in h.parse_rows(SERIES_PAGE, True, 1, 1)], [GATE % 'e1'])
        self.assertEqual(h.parse_rows(SERIES_PAGE, True, 2, 1), [], 'a season listed only in another language is left out')
        self.assertEqual(h.parse_rows(SERIES_PAGE, True, 1, 3), [])

    def test_gate_decode_round_trip(self):
        self.assertEqual(h.decode_gate(gate_page('https://hub.example/drive/x y')), 'https://hub.example/drive/x y')
        self.assertEqual(h.decode_gate('<html>nothing here</html>'), '')
        self.assertEqual(h.decode_gate("s('o','AAAA')"), '')

    def test_buttons_best_first_and_ads_dropped(self):
        found = h.parse_buttons(BUTTON_PAGE % ('a', 'a'))
        links = [href for _, href in found]
        self.assertEqual(links[0], 'https://files.example/a-fsl.mkv', 'FSLv2 first')
        self.assertEqual(links[1], 'https://files.example/a.mkv')
        self.assertEqual(links[-1], 'https://pixeldrain.dev/u/abc123', 'Pixeldrain last')
        for text in ('t.me', 'tg/go', 'admin', 'box'):
            self.assertFalse(any(text in link for link in links), text)

    def test_pixeldrain_link_becomes_its_file_api(self):
        self.assertEqual(h.pixeldrain_api('https://pixeldrain.dev/u/abc123'), 'https://pixeldrain.dev/api/file/abc123?download')
        self.assertEqual(h.pixeldrain_api('https://files.example/a.mkv'), 'https://files.example/a.mkv')


class ReleaseNumbers(unittest.TestCase):
    """A made-up show TMDb counts as season 2 while releases say season 17."""

    def request(self):
        numbering = {'tmdb_season': 2, 'tmdb_episode': 5, 'season': 17, 'part': None, 'episode': 5, 'by_season': True}
        return {'media_type': 'episode', 'show_title': 'Made Up Show', 'season': 2, 'episode': 5,
                'expected': {'titles': ['Made Up Show'], 'season': 2, 'episode': 5, 'numbering': numbering}}

    def page(self, *names):
        return '<div class="season-item"><h3>Season</h3>%s</div>' % ''.join(episode_row(n, '1.2', str(i)) for i, n in enumerate(names))

    def labels(self, page, want):
        return [r['label'].split()[0] for r in h.parse_rows(page, True, want['season'], want['episode'], want.get('also'))]

    def test_the_releases_number_is_found_and_goes_before_tmdbs(self):
        want = h.wanted(self.request())
        self.assertEqual(want['also'], (17, 5))
        self.assertEqual(self.labels(self.page('Show.S17E05.1080p', 'Show.S17E06.1080p'), want), ['Show.S17E05.1080p'])
        self.assertEqual(self.labels(self.page('Old.S02E05.1080p', 'Show.S17E05.1080p'), want), ['Show.S17E05.1080p'])

    def test_tmdbs_number_still_counts_where_the_page_has_no_other(self):
        want = h.wanted(self.request())
        self.assertEqual(self.labels(self.page('Show.S02E05.1080p'), want), ['Show.S02E05.1080p'])
        plain = self.request()
        del plain['expected']['numbering']
        self.assertIsNone(h.wanted(plain)['also'])
        self.assertEqual(self.labels(self.page('Show.S17E05.1080p'), h.wanted(plain)), [])


class Checking(unittest.TestCase):
    def check(self, response, expect=0.0):
        return h.check_file('https://files.example/a.mkv', 'https://buttons.example/x', lambda *a, **k: response, expect)

    def test_a_real_file_answers_206_with_a_size(self):
        found = self.check(file_ok(6))
        self.assertEqual(found['size'], 6 * GB)
        self.assertEqual(found['headers']['Referer'], 'https://buttons.example/x')

    def test_everything_else_is_not_a_file(self):
        self.assertIsNone(self.check(reply(404, '', content_type='application/json')))
        self.assertIsNone(self.check(reply(403, '<html>no</html>', content_type='text/html')))
        self.assertIsNone(self.check(reply(200, '<html>a page</html>', content_type='text/html')), 'a 200 web page is not a file')
        self.assertIsNone(self.check(reply(206, '', content_type='text/html', content_range='bytes 0-0/%d' % (6 * GB))))
        self.assertIsNone(self.check(reply(206, '', content_type='video/mp4', content_range='bytes 0-0/1000')), 'too small to be a film')
        self.assertIsNone(self.check(reply(206, '', content_type='video/mp4')), 'no total size')

    def test_size_must_be_near_what_the_page_said(self):
        self.assertIsNotNone(self.check(file_ok(6), expect=5.0))
        self.assertIsNone(self.check(file_ok(0.2), expect=5.0))
        self.assertIsNone(self.check(file_ok(30), expect=5.0))


def by_range(bounded, opened):
    """A fake fetch that answers the bounded probe (bytes=0-0) and the open-ended one Kodi sends (bytes=0-) differently."""
    def fetch(url, headers=None, byte_range=None, timeout=None):
        return bounded if byte_range == 'bytes=0-0' else opened
    return fetch


QUOTA = reply(403, '{"error":"The download quota for this file has been exceeded"}', content_type='application/json')
R2_LINK = 'https://r.r2.cloudflarestorage.com/a.mkv'
WORKERS_LINK = 'https://w.workers.dev/a.mkv'


class OpenEnded(unittest.TestCase):
    """Kodi asks bytes=0- ; a bounded 206 is not enough. Hosts that refuse the open read are not files for us."""

    def check(self, fetch):
        return h.check_file(WORKERS_LINK, 'https://buttons.example/x', fetch, 0.0)

    def test_bounded_ok_but_open_ended_quota_refusal_is_rejected(self):
        self.assertIsNone(self.check(by_range(file_ok(6), QUOTA)))

    def test_open_ended_html_or_json_200_is_rejected(self):
        self.assertIsNone(self.check(by_range(file_ok(6), reply(200, '<html>x</html>', content_type='text/html'))))
        self.assertIsNone(self.check(by_range(file_ok(6), reply(200, '{}', content_type='application/json'))))

    def test_open_ended_206_or_200_video_is_accepted(self):
        self.assertIsNotNone(self.check(by_range(file_ok(6), file_ok(6))))
        self.assertIsNotNone(self.check(by_range(file_ok(6), reply(200, '', content_type='video/mp4'))))

    def test_the_open_read_asks_for_no_more_than_one_byte_on_the_real_fetch(self):
        # default_fetch never reads a media body past one byte, for any range
        source = (LIB / 'hosted_sources.py').read_text(encoding='utf-8')
        self.assertIn("if byte_range or not kind.startswith", source)

    def test_r2_comes_before_workers_dev_and_pixeldrain_last(self):
        page = ('<a href="%s">Download [FSLv2 Server]</a><a href="%s">Download File [6 GB]</a>'
                '<a href="https://pixeldrain.dev/u/abc123">Download [PixelServer : 2]</a>') % (WORKERS_LINK, R2_LINK)
        links = [link for _label, link in h.parse_buttons(page)]
        self.assertEqual(links, [R2_LINK, WORKERS_LINK, 'https://pixeldrain.dev/u/abc123'])

    def test_the_walk_skips_a_refused_workers_dev_link_and_takes_the_next(self):
        routes = {
            GATE % 'x': reply(200, gate_page(HUB % 'x')),
            HUB % 'x': reply(200, '<a href="%s">Generate Direct Download Link</a>' % (BUTTONS % 'x')),
            BUTTONS % 'x': reply(200, '<a href="%s">Download [FSLv2 Server]</a><a href="%s">Download File [6 GB]</a>' % (WORKERS_LINK, R2_LINK)),
        }
        answers = {WORKERS_LINK: by_range(file_ok(6), QUOTA), R2_LINK: by_range(file_ok(6), file_ok(6))}

        def fetch(url, headers=None, byte_range=None, timeout=None):
            if url in answers:
                return answers[url](url, headers=headers, byte_range=byte_range)
            return routes.get(url, reply(404, 'not found'))
        lines = []
        found = h._walk({'gate': GATE % 'x', 'gb': 6.0}, BASE + '/title/', fetch, lambda: False, 1e12, lambda: 0.0, lines.append)
        self.assertIsNotNone(found)
        self.assertEqual(found['url'], R2_LINK)

    def test_all_refused_is_nothing_found_quietly(self):
        routes = {
            GATE % 'x': reply(200, gate_page(HUB % 'x')),
            HUB % 'x': reply(200, '<a href="%s">Generate Direct Download Link</a>' % (BUTTONS % 'x')),
            BUTTONS % 'x': reply(200, '<a href="%s">Download [FSLv2 Server]</a>' % WORKERS_LINK),
            WORKERS_LINK: reply(206, '', content_type='video/x-matroska', content_range='bytes 0-0/%d' % (6 * GB)),
        }

        def fetch(url, headers=None, byte_range=None, timeout=None):
            if url == WORKERS_LINK:
                return by_range(routes[WORKERS_LINK], QUOTA)(url, headers=headers, byte_range=byte_range)
            return routes.get(url, reply(404, 'not found'))
        lines = []
        self.assertIsNone(h._walk({'gate': GATE % 'x', 'gb': 6.0}, BASE + '/title/', fetch, lambda: False, 1e12, lambda: 0.0, lines.append))
        self.assertTrue(any('no playable file' in line for line in lines))

    def rows_with(self, answer, count=4):
        """The rows of a title whose gates lead to one file site, which gives `answer` -> (file sites asked, log)"""
        asked, lines = [], []

        def fetch(url, headers=None, byte_range=None, timeout=None):
            for n in range(count):
                if url == GATE % n:
                    return reply(200, gate_page(HUB % n))
                if url == HUB % n:
                    asked.append(n)
                    return dict(answer)
            return reply(404)
        rows = [{'gate': GATE % n, 'gb': 2.0, 'quality': '1080p', 'label': 'row %d' % n} for n in range(count)]
        self.assertIsNone(h._open_rows(rows, BASE + '/title/', fetch, lambda: False, 1e12, lambda: 0.0, lines.append))
        return asked, lines

    def test_a_silent_file_site_is_left_after_two_rows(self):
        """Tester, 2026-12-31: four rows of 12 s each on one site that did not answer, 30 s for "Nothing found", and the log said "no button page"."""
        asked, lines = self.rows_with({'status': 0, 'headers': {}, 'body': '', 'final': '', 'error': 'TimeoutError'})
        self.assertEqual(asked, [0, 1])
        self.assertIn('row: no answer from the file site (TimeoutError)', lines)
        self.assertTrue(any(word in lines[0].lower() for word in h._BAD_WORDS))      # so this "nothing" is not remembered for ten minutes
        self.assertFalse([key for key in h._host_rest if h.family(HUB % 0) in key])      # the next Play asks it again

    def test_a_page_without_a_file_says_nothing_about_the_other_rows(self):
        self.assertEqual(self.rows_with(reply(200, 'file removed'))[0], [0, 1, 2, 3])
        self.assertEqual(self.rows_with({'status': 0, 'headers': {}, 'body': '', 'final': '', 'error': 'Busy'})[0], [0, 1, 2, 3])
        asked, lines = self.rows_with(reply(404))
        self.assertEqual((asked, lines[0]), ([0, 1, 2, 3], 'row: file site status 404'))


class Scanning(unittest.TestCase):
    def setUp(self):
        h._rest.clear()

    def run_scan(self, world, req=None, **kw):
        lines = []
        found = h.scan(req or request(), fetch=world, log=lines.append, **kw)
        return found, lines

    def test_finds_the_first_playable_row_and_verifies_the_file(self):
        world = full_world()
        found, lines = self.run_scan(world)
        self.assertTrue(found['url'].startswith('https://files.example/'))
        self.assertEqual(found['quality'], '1080p')
        self.assertEqual(found['site'], '4khdhub')
        self.assertTrue(any(ranged for _, ranged in world.calls), 'the file itself was asked for with a Range request')
        self.assertNotIn(GATE % 'heavy', [u for u, _ in world.calls], 'the first playable row ends the scan')
        self.assertTrue(all('http' not in line for line in lines), 'no address in any log line: %r' % lines)

    def test_the_log_says_how_long_each_request_took_and_never_an_address(self):
        _, lines = self.run_scan(full_world())
        times = [line for line in lines if 'times: ' in line]
        self.assertEqual(len(times), 1, lines)
        self.assertRegex(times[0], r'first file after \d+\.\d s \| .*4khdhub \(\d+\): search \d\.\d, page \d\.\d, page')
        self.assertRegex(times[0], r'file \d\.\d')
        self.assertNotIn('example', times[0])

    def test_the_log_says_once_what_the_whole_search_cost(self):
        """Sir, 2026-12-31: respect every limit. The checks of the outside servers' files and what comes after the first file were in no line."""
        lines, over, world = [], [], full_world()
        h._side_by_side([('one', lambda own: {'url': 'https://a.example/1'}, 0), ('two', lambda own: time.sleep(.2), 0)], lambda: False, time.monotonic() + 5, time.monotonic, lines.append, {},
                        ended=lambda: over.append(time.monotonic()))
        end = time.monotonic() + 5
        while not over and time.monotonic() < end:
            time.sleep(.01)
        time.sleep(.1)
        self.assertEqual(len(over), 1)
        times = h.Times(time.monotonic)
        times.watch('4khdhub', world)(BASE + '/')
        times.watch('addon files', lambda *a: {'status': 206})('https://a.example/1', {}, 'bytes=0-', 5, 1)
        self.assertEqual(times.total(), 'asked in all: 4khdhub 1, addon files 1')

    def test_a_dead_row_falls_through_to_the_next(self):
        world = full_world()
        world.routes[FILE % 'good'] = reply(404)
        world.routes[FILE % 'good-fsl'] = reply(404)
        world.routes['https://pixeldrain.dev/api/file/abc123?download'] = reply(404)
        world.routes[FILE % 'small'] = file_ok(2.5)
        found, _ = self.run_scan(world)
        self.assertEqual(found['size'], int(2.5 * GB))
        self.assertIn(GATE % 'small', [u for u, _ in world.calls])

    def test_nothing_playable_is_none(self):
        world = full_world()
        for key in list(world.routes):
            if key.startswith('https://files.example/'):
                world.routes[key] = reply(404)
        found, lines = self.run_scan(world)
        self.assertIsNone(found)
        self.assertTrue(lines[-1].endswith('nothing playable'))

    def test_a_challenge_page_is_not_worked_around_and_the_site_rests(self):
        world = full_world()
        world.routes[GATE % 'good'] = reply(403, '<html><title>Just a moment...</title>cf_chl_opt</html>')
        clock = [1000.0]
        found, lines = self.run_scan(world, now=lambda: clock[0])
        self.assertIsNone(found)
        self.assertTrue(any('refused' in line for line in lines))
        site = lambda: len([c for c in world.calls if 'archive.org' not in c[0]])      # the free archive is asked beside the site (archive_sources.py)
        before = site()
        found, lines = self.run_scan(world, now=lambda: clock[0] + 60)
        self.assertIsNone(found)
        self.assertEqual(site(), before, 'resting: not one request to the site while it rests')
        found, _ = self.run_scan(world, now=lambda: clock[0] + h.REST_SECONDS + 1)
        self.assertGreater(site(), before, 'asked again after the rest')

    def test_a_big_normal_page_that_mentions_a_word_is_not_a_challenge(self):
        big = '<html>' + 'x' * 40000 + ' security check ' + '</html>'
        self.assertFalse(h.challenged(reply(200, big)))
        self.assertTrue(h.challenged(reply(403, big)), 'the same words on an error status are a challenge')
        self.assertTrue(h.challenged(reply(200, '<html>Just a moment...</html>')), 'a small page is the interstitial')

    def test_the_cloudflare_header_alone_counts_as_a_challenge(self):
        world = full_world()
        world.routes[BASE + '/?s=Big+Film'] = reply(200, '<html>x</html>', cf_mitigated='challenge')
        found, lines = self.run_scan(world)
        self.assertIsNone(found)
        self.assertTrue(any('refused' in line for line in lines))

    def test_another_title_is_never_offered(self):
        world = full_world()
        world.routes[BASE + '/?s=Big+Film'] = reply(200, '<html>' + card('/big-film-2-movie-2/', 'Big Film 2', '2024') + '</html>')
        self.assertIsNone(self.run_scan(world)[0])
        world.routes[BASE + '/?s=Big+Film'] = reply(200, '<html>' + card('/big-film-movie-1/', 'Big Film', '1999') + '</html>')
        self.assertIsNone(self.run_scan(world)[0], 'same title, other year')

    def test_an_episode_is_found_by_its_season_and_number(self):
        world = full_world()
        world.routes[BASE + '/?s=Show'] = reply(200, '<html>' + card('/show-series-5/', 'Show', 'S01-S02', series=True) + '</html>')
        world.routes[BASE + '/show-series-5/'] = reply(200, SERIES_PAGE)
        for row in ('e1', 'e2'):
            world.routes[GATE % row] = reply(200, gate_page(HUB % row))
            world.routes[HUB % row] = reply(200, '<a href="%s">Generate</a>' % (BUTTONS % row))
            world.routes[BUTTONS % row] = reply(200, BUTTON_PAGE % ('e2file', 'e2file'))
        world.routes[FILE % 'e2file'] = file_ok(1.4)
        found, _ = self.run_scan(world, request(media_type='episode', title='Show S01E02', show_title='Show', season=1, episode=2, year=None))
        self.assertIsNotNone(found)
        self.assertIn(GATE % 'e2', [u for u, _ in world.calls])
        self.assertNotIn(GATE % 'e1', [u for u, _ in world.calls])

    def test_a_request_without_identity_is_not_asked(self):
        world = full_world()
        self.assertIsNone(self.run_scan(world, request(year=None))[0])
        self.assertIsNone(self.run_scan(world, request(title=''))[0])
        self.assertEqual(world.calls, [])

    def test_cancel_and_time_stop_the_scan(self):
        world = full_world()
        self.assertIsNone(h.scan(request(), fetch=world, cancel=lambda: True))
        self.assertEqual(world.calls, [])
        ticks = itertools.count(0.0, 100.0)
        self.assertIsNone(h.scan(request(), fetch=world, clock=lambda: next(ticks), seconds=5))
        self.assertEqual(world.calls, [], 'the time was up before the first request')

    def test_a_crashing_fetch_is_a_quiet_none(self):
        def broken(url, headers=None, byte_range=None, timeout=None):
            raise RuntimeError('boom')
        self.assertIsNone(h.scan(request(), fetch=broken))

    def test_play_url_carries_the_checked_headers(self):
        url = h.play_url({'url': 'https://files.example/a.mkv', 'headers': {'Referer': 'https://buttons.example/x', 'User-Agent': 'UA 1/2'}})
        self.assertEqual(url, 'https://files.example/a.mkv|Referer=https%3A%2F%2Fbuttons.example%2Fx&User-Agent=UA%201%2F2')


class Hook(unittest.TestCase):
    """The few lines in own_play: nothing changes with a service signed in, or with the switch off; a found file becomes a normal PLAY result."""
    def setUp(self):
        import own_play
        self.own_play = own_play

    def found(self):
        return {'url': 'https://files.example/a.mkv', 'headers': {'Referer': 'https://b.example/'}, 'size': 6 * GB, 'type': 'video/x-matroska', 'quality': '1080p', 'name': 'Big Film', 'site': '4khdhub'}

    def fake(self, found):
        class Fake(object):
            stopped = False

            def wait(self, seconds=0):
                return found

            def stop(self):
                self.stopped = True
        return Fake()

    def test_with_a_service_signed_in_nothing_starts(self):
        started = []
        deps = {'pool': ['alldebrid'], 'hosted': lambda *a, **k: started.append(1)}
        self.assertIsNone(self.own_play.start_hosted(deps, {}))
        self.assertEqual(started, [])

    def test_with_nobody_signed_in_the_scan_starts_beside_the_search(self):
        sentinel = object()
        deps = {'pool': [], 'hosted': lambda request, cancel=None, log=None: sentinel}
        self.assertIs(self.own_play.start_hosted(deps, {'title': 'x'}), sentinel)

    def test_off_for_testing_means_nothing_starts(self):
        saved = os.environ.get('KODIIOS_HOSTED')
        os.environ['KODIIOS_HOSTED'] = '0'
        try:
            with mock.patch.object(h, 'start') as start:
                self.assertIsNone(self.own_play.start_hosted({'pool': []}, {}))
            start.assert_not_called()
        finally:
            if saved is None:
                os.environ.pop('KODIIOS_HOSTED', None)
            else:
                os.environ['KODIIOS_HOSTED'] = saved

    def test_automatic_with_no_service_signed_in_and_no_setting(self):
        saved = os.environ.pop('KODIIOS_HOSTED', None)
        sentinel = object()
        try:
            with tempfile.TemporaryDirectory() as folder, mock.patch.object(self.own_play, 'profile_dir', return_value=folder), mock.patch.object(h, 'start', return_value=sentinel) as start:
                self.assertIs(self.own_play.start_hosted({'pool': []}, {'title': 'x'}), sentinel)
                start.assert_called_once()
                Path(folder, h.OFF_FLAG).write_text('')
                self.assertIsNone(self.own_play.start_hosted({'pool': []}, {'title': 'x'}))
                self.assertEqual(start.call_count, 1)
        finally:
            if saved is not None:
                os.environ['KODIIOS_HOSTED'] = saved

    def test_a_service_signed_in_never_starts_even_when_automatic(self):
        saved = os.environ.pop('KODIIOS_HOSTED', None)
        try:
            with tempfile.TemporaryDirectory() as folder, mock.patch.object(self.own_play, 'profile_dir', return_value=folder), mock.patch.object(h, 'start') as start:
                self.assertIsNone(self.own_play.start_hosted({'pool': ['alldebrid']}, {'title': 'x'}))
            start.assert_not_called()
        finally:
            if saved is not None:
                os.environ['KODIIOS_HOSTED'] = saved

    def test_a_starter_that_crashes_is_a_quiet_none(self):
        def boom(*a, **k):
            raise RuntimeError('x')
        self.assertIsNone(self.own_play.start_hosted({'pool': [], 'hosted': boom}, {}))

    def test_a_found_file_replaces_no_service_none_and_failed(self):
        for kind in (own_pipeline.NO_SERVICE, own_pipeline.NONE, own_pipeline.FAILED):
            result = self.own_play.hosted_play(self.fake(self.found()), own_pipeline.Result(kind), {})
            self.assertEqual(result.kind, own_pipeline.PLAY, kind)
            self.assertTrue(result.url.startswith('https://files.example/a.mkv|Referer='))
            self.assertEqual(result.quality, '1080p')
            self.assertEqual(result.item['name'], '', 'no release name is invented from the row label')

    def test_nothing_found_leaves_the_answer_alone_and_stops_the_scan(self):
        previous = own_pipeline.Result(own_pipeline.NO_SERVICE)
        scan = self.fake(None)
        self.assertIs(self.own_play.hosted_play(scan, previous, {}), previous)
        self.assertTrue(scan.stopped)

    def test_nothing_found_keeps_the_no_service_word_for_the_notice(self):
        previous = own_pipeline.Result(own_pipeline.NO_SERVICE, why='no-service-word')
        result = self.own_play.hosted_play(self.fake(None), previous, {})
        self.assertIs(result, previous)
        self.assertEqual(result.why, 'no-service-word')

    def test_a_played_or_canceled_result_is_never_replaced(self):
        for kind in (own_pipeline.PLAY, own_pipeline.CANCELED):
            previous = own_pipeline.Result(kind, url='x')
            scan = self.fake(self.found())
            self.assertIs(self.own_play.hosted_play(scan, previous, {}), previous)
            self.assertTrue(scan.stopped, 'the scan stops: %s' % kind)

    def test_no_scan_no_change(self):
        previous = own_pipeline.Result(own_pipeline.NONE)
        self.assertIs(self.own_play.hosted_play(None, previous, {}), previous)


class HostedFirst(unittest.TestCase):
    """With no streaming service signed in the hosted answer comes before any torrent question or peers() call. Checked on the source order of own_play (no Kodi run); the P2P switch itself is not built yet."""

    def setUp(self):
        import own_play
        self.own_play = own_play
        source = (LIB / 'own_play.py').read_text(encoding='utf-8')
        tree = ast.parse(source)
        self.calls = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                names = []
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call):
                        func = sub.func
                        if isinstance(func, ast.Name):
                            names.append((sub.lineno, func.id))
                        elif isinstance(func, ast.Attribute):
                            names.append((sub.lineno, func.attr))
                if any(name == 'start_hosted' for _, name in names):
                    self.calls = {'function': node.name, 'calls': sorted(names)}
        self.assertTrue(self.calls, 'own_play has no function that starts the hosted scan')

    def first(self, name):
        lines = [line for line, called in self.calls['calls'] if called == name]
        self.assertTrue(lines, '%s is not called in %s' % (name, self.calls['function']))
        return lines[0]

    def test_the_hosted_scan_starts_before_the_search_and_its_answer_comes_before_any_peer_question(self):
        start = self.first('start_hosted')
        self.assertLess(start, self.first('run'), 'the scan starts before the torrent search')
        answer = max(line for line, called in self.calls['calls'] if called == 'hosted_play')      # the last read: after the search (the first one is the P2P-on hosted-first read)
        self.assertLess(self.first('run'), answer, 'the answer is read after the search, before the offer')
        for later in ('no_service_notice', 'peers'):
            self.assertLess(answer, self.first(later), '%s comes only after the hosted answer' % later)

    def test_no_peer_question_or_quality_card_comes_before_the_hosted_answer(self):
        # peers_only() only decides whether the quality card opens (line order is the same either way)
        answer = self.first('hosted_play')
        for line, called in self.calls['calls']:
            if called in ('peers', 'no_service_notice'):
                self.assertGreater(line, answer, called)

    def test_a_found_hosted_file_is_played_and_no_offer_follows(self):
        # The P2P switch comes with the P2P update; until then this is the only state a no-service play can be in.
        import own_pipeline
        found = {'url': 'https://files.example/a.mkv', 'headers': {}, 'size': 6 * GB, 'type': 'video/x-matroska', 'quality': '1080p', 'name': 'Big Film', 'site': '4khdhub'}
        scan = type('Scan', (), {'wait': lambda self, seconds=0: found, 'stop': lambda self: None})()
        previous = own_pipeline.Result(own_pipeline.NO_SERVICE, item={'name': 'torrent'})
        result = self.own_play.hosted_play(scan, previous, {})
        self.assertEqual(result.kind, own_pipeline.PLAY)
        self.assertTrue(result.url.startswith(found['url']), result.url)      # the checked headers follow after a '|'

    def test_nothing_found_leaves_the_no_service_answer_so_the_p2p_question_comes(self):
        import own_pipeline
        scan = type('Scan', (), {'wait': lambda self, seconds=0: None, 'stop': lambda self: None})()
        previous = own_pipeline.Result(own_pipeline.NO_SERVICE, item={'name': 'torrent'})
        self.assertIs(self.own_play.hosted_play(scan, previous, {}), previous)


class Background(unittest.TestCase):
    def test_scan_object_runs_beside_and_waits(self):
        world = full_world()
        h._rest.clear()
        scan = h.start(request(), fetch=world)
        found = scan.wait(10)
        self.assertIsNotNone(found)
        self.assertEqual(found['site'], '4khdhub')

    def test_a_slow_scan_does_not_hold_the_play_past_the_limit(self):
        def slow(url, headers=None, byte_range=None, timeout=None):
            time.sleep(0.5)
            return reply(404)
        scan = h.start(request(), fetch=slow)
        began = time.time()
        self.assertIsNone(scan.wait(0.05))
        self.assertLess(time.time() - began, 0.4)
        scan.stop()


class QuietFailures(unittest.TestCase):
    """Site down, a changed layout, a 500 or junk answers: nothing found, no exception, no error text for the person; the scan is capped in requests."""

    def run_scan(self, fetch, now=None):
        lines = []
        found = h.scan(request(), fetch=fetch, log=lines.append, now=now or (lambda: 1000.0))
        return found, lines

    def test_site_down_is_quiet_none(self):
        down = World({})
        def dead(url, headers=None, byte_range=None, timeout=None):
            down.calls.append((url, bool(byte_range)))
            return {'status': 0, 'headers': {}, 'body': '', 'final': url, 'error': 'URLError'}
        found, lines = self.run_scan(dead)
        self.assertIsNone(found)
        self.assertTrue(lines[-1].endswith('nothing playable') or 'error' in lines[-1] or 'status' in lines[-1])
        searches = [u for u, _ in down.calls if '?s=' in u]
        self.assertEqual(len(searches), 2, 'the search, then one retry after the address is looked up again')
        self.assertLessEqual(len(down.calls), 2 * od.MAX_TRY + 4, 'the resolver cap is per look, never a crawl')

    def test_changed_layout_with_no_cards_is_none(self):
        world = World({BASE + '/?s=Big+Film': reply(200, '<html><div class="new-grid"><p>moved</p></div></html>')})
        found, lines = self.run_scan(world)
        self.assertIsNone(found)
        self.assertEqual(len([u for u, _ in world.calls if '?s=' in u]), 2, 'no cards: looked again once, then quiet')

    def test_a_title_page_500_is_none_and_no_crash(self):
        world = full_world()
        world.routes[BASE + '/big-film-movie-1/'] = reply(500, 'server error')
        found, lines = self.run_scan(world)
        self.assertIsNone(found)
        self.assertTrue(any('title page status 500' in line for line in lines))

    def test_junk_answers_never_raise(self):
        for junk in (None, {}, {'status': 200}, {'status': 200, 'body': None}):
            found, _ = self.run_scan(lambda url, headers=None, byte_range=None, timeout=None, value=junk: value)
            self.assertIsNone(found)

    def test_request_count_is_capped(self):
        world = full_world()
        found, _ = self.run_scan(world)
        self.assertLessEqual(len(world.calls), 40, 'a few pages and file checks per title, never a crawl')


FRONT_PAD = '<!-- ' + 'x' * 2100 + ' -->'      # the resolver's check wants a page over 2000 characters with the grid in it


class SiteMoves(unittest.TestCase):
    """The address comes from own_domains (as the sports sites do); a failed read looks again once; a parked page is never the site; a dead site costs a capped few requests."""

    def setUp(self):
        h._domains.clear()
        h._rest.clear()
        patch = mock.patch.dict(od.SITES, {'4khdhub': {'known': ['old.site.example'], 'brands': ['4khdhub'], 'check': od.has('movie-card'), 'classes': []}})
        patch.start()
        self.addCleanup(patch.stop)

    def moved(self, host):
        """full_world() served under another address (its own ending)."""
        routes = dict((url.replace(BASE, 'https://' + host), rep) for url, rep in full_world().routes.items())
        routes['https://%s/' % host] = reply(200, '<html>' + FRONT_PAD + card('/big-film-movie-1/', 'Big Film', '2023') + '</html>')
        return World(routes)

    def test_a_site_that_moved_its_ending_is_found(self):
        od.SITES['4khdhub']['known'] = ['new.site.example']
        world = self.moved('new.site.example')
        found = h.scan(request(), fetch=world, now=lambda: 1000.0)
        self.assertIsNotNone(found)
        self.assertEqual(h.site_base(world), 'https://new.site.example')

    def test_the_address_is_looked_up_once_a_day_and_not_with_every_play(self):
        """Laptop log, 2026-12-31: 8 requests for each film, 7 of them for the address; every Play is a new Python."""
        import proven_addresses
        od.SITES['4khdhub']['known'] = ['new.site.example']
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(proven_addresses, 'folder', return_value=folder):
            world = self.moved('new.site.example')
            self.assertEqual(h.site_base(world), 'https://new.site.example')
            self.assertEqual(len(world.calls), 1, 'the known address alone; the guesses only when it has moved')
            place = os.path.join(folder, h.ADDRESS_FILE)
            for _ in range(3):
                h._domains.clear()
                self.assertEqual(h.site_base(world), 'https://new.site.example')
            self.assertEqual(len(world.calls), 1)
            h._domains.clear()      # it moved again: the kept one fails, and a new one is looked for and kept
            od.SITES['4khdhub']['known'] = ['next.site.example']
            world = self.moved('next.site.example')
            self.assertIsNotNone(h.scan(request(), fetch=world, now=lambda: 1000.0))
            with open(place, encoding='utf-8') as handle:
                self.assertEqual(json.load(handle)['good']['4khdhub'][0], 'next.site.example')
            for spoiled in ('no json', '[]', '{"good": {"4khdhub": ["evil.example/path", 1]}}', '{"good": {"4khdhub": ["later.example", 99999999999]}}'):
                with open(place, 'w', encoding='utf-8') as handle:
                    handle.write(spoiled)
                h._domains.clear()
                self.assertEqual(h.site_base(world), 'https://next.site.example', spoiled)

    def test_a_search_that_is_stopped_does_not_call_the_address_bad(self):
        od.SITES['4khdhub']['known'] = ['new.site.example']

        def stopped(url, **options):
            raise h.Stop()
        h.site_base(stopped)
        self.assertEqual(h._domains['d'].state['bad'], {})
        world = self.moved('new.site.example')
        self.assertEqual((h.site_base(world), len(world.calls)), ('https://new.site.example', 1))

    def test_a_parked_page_at_the_new_address_is_rejected_and_the_known_site_is_used(self):
        od.SITES['4khdhub']['known'] = ['parked.site.example']
        world = full_world()
        world.routes['https://parked.site.example/'] = reply(200, '<html>parked</html>')
        self.assertEqual(h.site_base(world), BASE, 'the fallback, never the parked host')
        self.assertIsNotNone(h.scan(request(), fetch=world, now=lambda: 1000.0))

    def test_dead_everywhere_is_quiet_and_capped(self):
        world = World({})
        lines = []
        found = h.scan(request(), fetch=world, log=lines.append, now=lambda: 1000.0)
        self.assertIsNone(found)
        self.assertLessEqual(len(world.calls), 2 * od.MAX_TRY + 4, 'at most a capped look, twice, never a crawl')
        self.assertTrue(any('giving up' in line for line in lines))


class ScanWaitCancel(unittest.TestCase):
    def test_a_cancel_ends_the_wait_at_once_while_a_request_is_still_running(self):
        import threading
        release, flag = threading.Event(), []

        def slow_fetch(url, headers=None, byte_range=None, timeout=None, **kw):
            release.wait(10)
            return {'status': 0, 'headers': {}, 'body': '', 'final': '', 'error': 'x'}
        with mock.patch.dict(sys.modules, {'p2p_switch': None}):
            scan_ = h.Scan({'media_type': 'movie', 'title': 'Slow Film', 'year': 1999, 'imdb': 'tt0000001'}, fetch=slow_fetch, cancel=lambda: bool(flag), has_debrid=False)
            started = time.monotonic()
            flag.append(1)
            self.assertIsNone(scan_.wait(20))
            self.assertLess(time.monotonic() - started, 2.0, 'the wait must not sit out the request')
            scan_.stop()
            release.set()


class ScanWaitCheck(unittest.TestCase):
    """`check`: the play's own cancel (Back on the card), asked from the waiting thread only."""
    REQUEST = {'media_type': 'movie', 'title': 'Slow Film', 'year': 1999, 'imdb': 'tt0000001'}

    def slow_scan(self, release):
        def slow_fetch(url, headers=None, byte_range=None, timeout=None, **kw):
            release.wait(10)
            return {'status': 0, 'headers': {}, 'body': '', 'final': '', 'error': 'x'}
        return h.Scan(self.REQUEST, fetch=slow_fetch, has_debrid=False)

    def test_a_true_check_ends_the_wait_at_once_and_stops_the_scan(self):
        import threading
        release, asked_in = threading.Event(), []
        with mock.patch.dict(sys.modules, {'p2p_switch': None}):
            scan_ = self.slow_scan(release)
            started = time.monotonic()
            self.assertIsNone(scan_.wait(20, check=lambda: asked_in.append(threading.current_thread()) or True))
            self.assertLess(time.monotonic() - started, 2.0, 'the wait must not sit out the request')
            self.assertTrue(scan_._stop.is_set(), 'the scan is told to stop')
            self.assertEqual(set(asked_in), {threading.current_thread()}, 'asked from the waiting thread only, never the scan worker')
            release.set()

    def test_a_check_that_stays_false_changes_nothing(self):
        world = full_world()
        h._rest.clear()
        scan_ = h.start(request(), fetch=world)
        self.assertIsNotNone(scan_.wait(10, check=lambda: False))

    def test_a_check_that_raises_counts_as_no_cancel(self):
        world = full_world()
        h._rest.clear()
        scan_ = h.start(request(), fetch=world)

        def broken():
            raise RuntimeError('card gone')
        self.assertIsNotNone(scan_.wait(10, check=broken))

    def test_a_cancel_in_the_moment_the_scan_finishes_does_not_hand_the_file_over(self):
        world = full_world()
        h._rest.clear()
        scan_ = h.start(request(), fetch=world)
        scan_._thread.join(10)
        self.assertFalse(scan_._thread.is_alive())
        self.assertIsNone(scan_.wait(10, check=lambda: True))
        self.assertTrue(scan_._stop.is_set())

    def test_play_result_hands_the_check_on_only_when_there_is_one(self):
        import own_pipeline
        seen = []

        class Fake(object):
            def wait(self, seconds, check=None):
                seen.append(check)
                return None

            def stop(self):
                pass

        class Old(object):      # a scan object that does not know `check` still works when none is given
            def wait(self, seconds):
                seen.append('old')
                return None

            def stop(self):
                pass
        previous = own_pipeline.Result(own_pipeline.NONE, why='no_hosted')
        mark = lambda: False
        h.play_result(Fake(), previous, hold=1, check=mark)
        h.play_result(Old(), previous, hold=1)
        self.assertEqual(seen, [mark, 'old'])


if __name__ == '__main__':
    unittest.main()
