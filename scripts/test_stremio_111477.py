"""Operator addon integration; fictional in-memory streams, no public requests."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import base64
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'scripts'))
import free_http
import stremio_111477 as site
import stremio_source as ss
import test_stremio_source as fixtures


class Integration(unittest.TestCase):
    def setUp(self):
        import hosted_sources
        hosted_sources._file_waits.clear()
        ss._rest.clear()
        ss._budgets.clear()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.gate = mock.patch.object(free_http, 'fallback_check', return_value=(free_http.OK, ''))
        self.gate.start()
        self.addCleanup(self.gate.stop)

    def scan(self, world, endpoints=None, **kw):
        return ss.scan(fixtures.MOVIE, endpoints=endpoints or [site.ENDPOINT], fetch=world.fetch,
                       probe=world.probe, profile=self.folder.name, min_bytes=0, **kw)

    def test_config_bounds_two_sequential_candidates_and_has_no_credentials(self):
        encoded = site.BASE.rsplit('/', 1)[1]
        config = base64.urlsafe_b64decode(encoded + '=' * (-len(encoded) % 4)).decode()
        self.assertEqual(config, 'https://a.111477.xyz/::sort=file-asc::limit=2')
        url = ss.stream_url(site.BASE, {}, fixtures.MOVIE)
        self.assertTrue(url.endswith('/stream/movie/tt0063350.json'))
        episode = ss.stream_url(site.BASE, {}, fixtures.EPISODE)
        self.assertTrue(episode.endswith('/stream/series/tt0043194:1:1.json'))
        self.assertNotIn('tmdb=', config)
        self.assertTrue(site.ENDPOINT[2]['filter_non_feature'])
        self.assertEqual(site.ENDPOINT[2]['max_candidates'], 2)
        self.assertEqual(site.ENDPOINT[2]['workers'], 1)

    def test_extra_is_filtered_before_the_media_budget(self):
        extra, main = 'https://media.example/extra.mkv', 'https://media.example/main.mkv'
        world = fixtures.World([fixtures.answer(
            fixtures.stream(extra, title='Old.Film.1968.Extras.01.1080p.mkv'),
            fixtures.stream(main, title='Old.Film.1968.1080p.mkv'))],
            {extra: {'status': 429, 'headers': {}, 'body': 'limited'}, main: fixtures.media()})
        found = self.scan(world)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['url'], main)
        self.assertEqual([p[0] for p in world.probes], [main])
        self.assertEqual(len(world.fetches), 1)

    def test_a_3d_version_is_taken_only_when_there_is_no_flat_one(self):
        """Seen in a test Kodi with made-up servers, 2026-12-31: the 3D file stood first, so only that one was checked and played."""
        three, flat, small = ('https://media.example/' + name for name in ('three.mkv', 'flat.mkv', 'small.mkv'))
        listed = {three: 'Old.Film.1968.1080p.BluRay.3D.HSBS.x264-TWO.mkv', flat: 'Old.Film.1968.1080p.BluRay.x264-FLAT.mkv', small: 'Old.Film.1968.720p.BluRay.x264-FLAT.mkv'}
        files = {url: dict(fixtures.media(), head=b'\x1a\x45\xdf\xa3' + b'\0' * 60) for url in listed}
        for urls, want in (([three, flat], flat), ([three, small], small), ([three], three), ([flat, small], flat), ([small, flat], small)):
            with self.subTest(urls=urls):
                ss._rest.clear()
                ss._budgets.clear()
                world = fixtures.World([fixtures.answer(*(fixtures.stream(url, title=listed[url]) for url in urls))], files)
                found = ss.scan(fixtures.MOVIE, endpoints=[site.ENDPOINT], fetch=world.fetch, probe=world.probe, profile=tempfile.mkdtemp(dir=self.folder.name), min_bytes=0)
                self.assertEqual([item['url'] for item in found][:1], [want])
                self.assertEqual({asked[0] for asked in world.probes}, {want})      # no further request

    def test_a_download_passes_a_disc_image_over_and_a_play_does_not(self):
        """Seen in a test Kodi, 2026-12-31: the one file that was checked was the image, and Download said "No sources found" with a good film beside it."""
        image, hidden, film = ('https://media.example/' + name for name in ('old.iso', 'two', 'film.mkv'))
        files = {image: fixtures.media(), hidden: dict(fixtures.media(), head=b'\0' * 64), film: dict(fixtures.media(), head=b'\x1a\x45\xdf\xa3' + b'\0' * 60)}
        listed = {image: 'Old.Film.1968.1080p.iso', hidden: 'Old.Film.1968.1080p', film: 'Old.Film.1968.1080p.mkv'}
        for urls, save, want in (([image, film], True, film), ([image, hidden, film], True, film), ([image, hidden], True, None), ([image, film], False, image)):
            with self.subTest(urls=urls, save=save):
                ss._rest.clear()
                ss._budgets.clear()
                world = fixtures.World([fixtures.answer(*(fixtures.stream(url, title=listed[url]) for url in urls))], files)
                found = ss.scan(dict(fixtures.MOVIE, **({'to_save': True} if save else {})), endpoints=[site.ENDPOINT], fetch=world.fetch, probe=world.probe, profile=tempfile.mkdtemp(dir=self.folder.name), min_bytes=0)
                self.assertEqual([item['url'] for item in found][:1], [want] if want else [])
                if save:
                    self.assertNotIn(image, [asked[0] for asked in world.probes])

    def test_only_supplements_mean_no_media_reads_and_no_new_lookup(self):
        world = fixtures.World([fixtures.answer(
            fixtures.stream('https://media.example/a.mp4', title='Old.Film.1968.Trailer.mp4'),
            fixtures.stream('https://media.example/b.mp4', title='Old.Film.1968.sample.mkv'))], {})
        self.assertEqual(self.scan(world), [])
        self.assertEqual(world.probes, [])
        self.assertEqual(len(world.fetches), 1)

    def test_legitimate_title_word_is_not_filtered_in_the_scan(self):
        url = 'https://media.example/episode.mkv'
        world = fixtures.World([fixtures.answer(fixtures.stream(url, title='Extras.2005.1080p.mkv'))], {url: fixtures.media()})
        found = ss.scan(dict(fixtures.MOVIE, title='Extras', year=2005), endpoints=[site.ENDPOINT], fetch=world.fetch,
                        probe=world.probe, profile=self.folder.name, min_bytes=0)
        self.assertEqual(len(found), 1)
        self.assertEqual(len(world.probes), 1)

    def test_every_server_is_filtered_sootio_too(self):      # Sir, build 1384: its "Behind the Scenes" was played as the film
        url = 'https://media.example/sample.mp4'
        world = fixtures.World([fixtures.answer(fixtures.stream(url, title='Old.Film.1968.Sample.mp4'))], {url: fixtures.media()})
        self.assertEqual(self.scan(world, endpoints=[fixtures.ENDPOINT]), [])
        self.assertEqual(world.probes, [])

    def test_first_success_starts_no_second_candidate_even_if_server_returns_extra(self):
        urls = ['https://media.example/%d.mp4' % i for i in range(3)]
        world = fixtures.World([fixtures.answer(*(fixtures.stream(url) for url in urls))],
                               {url: fixtures.media() for url in urls})
        found = self.scan(world)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['site'], '111477')
        self.assertEqual([r[0] for r in world.probes], [urls[0]])
        self.assertEqual(len(world.fetches), 1)

    def test_indexed_size_does_not_prevent_fallback_after_html_response(self):
        first, second = 'https://media.example/first.mkv', 'https://media.example/second.mkv'
        world = fixtures.World([fixtures.answer(
            fixtures.stream(first, behaviorHints={'videoSize': 3 * fixtures.GB}),
            fixtures.stream(second))], {first: fixtures.page(), second: fixtures.media()})
        lines = []
        found = self.scan(world, log=lines.append)
        self.assertEqual(found[0]['url'], second)
        self.assertEqual([p[0] for p in world.probes], [first, second])
        self.assertTrue(any('111477: 1 of 2 verified' in line and 'type=text/html' in line for line in lines))

    def test_both_bad_candidates_stop_before_unlisted_third(self):
        urls = ['https://media.example/%d.mkv' % i for i in range(3)]
        world = fixtures.World([fixtures.answer(*(fixtures.stream(url) for url in urls))],
                               {urls[0]: fixtures.page(), urls[1]: fixtures.page(kind='application/json', body='{}'), urls[2]: fixtures.media()})
        lines = []
        self.assertEqual(self.scan(world, log=lines.append), [])
        self.assertEqual([p[0] for p in world.probes], urls[:2])
        self.assertTrue(any('111477: 0 of 2 verified' in line and 'type=application/json' in line for line in lines))

    def test_failed_open_ended_read_tries_second_candidate(self):
        first, second = 'https://media.example/first.mkv', 'https://media.example/second.mkv'
        world = fixtures.World([fixtures.answer(fixtures.stream(first), fixtures.stream(second))],
                               {first: lambda headers, rng: fixtures.media() if rng == 'bytes=0-0' else fixtures.page(),
                                second: fixtures.media()})
        found = self.scan(world)
        self.assertEqual(found[0]['url'], second)
        self.assertEqual([p[0] for p in world.probes], [first, second])

    def test_media_limit_still_stops_before_second_candidate(self):
        first, second = 'https://media.example/first.mkv', 'https://media.example/second.mkv'
        world = fixtures.World([fixtures.answer(fixtures.stream(first), fixtures.stream(second))],
                               {first: fixtures.page(status=429), second: fixtures.media()})
        self.assertEqual(self.scan(world), [])
        self.assertEqual([p[0] for p in world.probes], [first])

    def test_cancellation_after_first_failure_starts_no_second_read(self):
        first, second = 'https://media.example/first.mkv', 'https://media.example/second.mkv'
        canceled = []
        def fail(headers, rng):
            canceled.append(True)
            return fixtures.page()
        world = fixtures.World([fixtures.answer(fixtures.stream(first), fixtures.stream(second))],
                               {first: fail, second: fixtures.media()})
        self.assertEqual(self.scan(world, cancel=lambda: bool(canceled)), [])
        self.assertEqual([p[0] for p in world.probes], [first])

    def test_deadline_after_first_failure_starts_no_second_read(self):
        first, second = 'https://media.example/first.mkv', 'https://media.example/second.mkv'
        now = [0]
        def fail(headers, rng):
            now[0] = 30
            return fixtures.page()
        world = fixtures.World([fixtures.answer(fixtures.stream(first), fixtures.stream(second))],
                               {first: fail, second: fixtures.media()})
        self.assertEqual(self.scan(world, deadline=30, clock=lambda: now[0]), [])
        self.assertEqual([p[0] for p in world.probes], [first])

    def refusal(self, title, path='/slowdown'):
        url, logs = 'https://st.111477.xyz' + path, []
        world = fixtures.World([fixtures.answer(fixtures.stream(url, title=title))] * 2,
                               {url: {'status': 200, 'headers': {'content-type': 'text/html'}, 'body': '<html>status</html>'}})
        found = self.scan(world, log=logs.append)
        return world, logs, found

    def test_vpn_ban_notice_is_named_not_opened_as_a_file_and_not_rested(self):
        world, logs, found = self.refusal('\u26d4 Spammy IP \u2014 st.111477.xyz/slowdown')
        self.assertEqual((found, world.probes), ([], []), 'the notice is never read as a film')
        self.assertIn('stremio: 111477 blocks this connection (VPN, hosting or datacenter address): hosted files need the VPN off', logs)
        self.scan(world)
        self.assertEqual(len(world.fetches), 2, 'asked again at once: the VPN may be off now')

    def test_slow_down_notice_rests_the_endpoint(self):
        world, logs, found = self.refusal('\u26a0\ufe0f Slow down \u2014 st.111477.xyz/slowdown')
        self.assertEqual((found, world.probes), ([], []))
        self.scan(world)
        self.assertEqual(len(world.fetches), 1)

    def test_only_the_sites_own_status_page_is_a_notice(self):
        self.assertEqual(site.notice([{'url': 'https://media.example/slowdown', 'name': 'Spammy IP'}]), '')
        self.assertEqual(site.notice([{'url': 'https://st.111477.xyz/slowdown.mkv', 'name': 'Old Film'}]), '')
        self.assertEqual(site.notice([]), '')

    def test_account_gate_precedes_network_and_both_p2p_states_are_supported(self):
        for signed, p2p, eligible in ((False, False, True), (False, True, True), (True, False, False), (True, True, False)):
            with self.subTest(signed=signed, p2p=p2p):
                state = free_http.OK if eligible else free_http.EXCLUDED
                world = fixtures.World([fixtures.answer()], {})
                with mock.patch.object(free_http, 'fallback_check', return_value=(state, 'test')), \
                        mock.patch.object(free_http, 'literal_sign_in', return_value='signed_in' if signed else 'signed_out'), \
                        mock.patch.object(free_http, 'p2p_state', return_value='on' if p2p else 'off'):
                    self.scan(world)
                self.assertEqual(len(world.fetches), 1 if eligible else 0)

    def test_working_sootio_prevents_request_to_last_resort(self):
        world = fixtures.World([fixtures.good_answer()], fixtures.good_files())
        found = self.scan(world, endpoints=[fixtures.ENDPOINT, site.ENDPOINT])
        self.assertTrue(found)
        self.assertEqual(len(world.fetches), 1)
        self.assertTrue(world.fetches[0].startswith(fixtures.BASE))

    def test_empty_sootio_can_reach_operator_endpoint(self):
        world = fixtures.World([fixtures.answer(), fixtures.good_answer()], fixtures.good_files())
        found = self.scan(world, endpoints=[fixtures.ENDPOINT, site.ENDPOINT])
        self.assertTrue(found)
        self.assertEqual(len(world.fetches), 2)
        self.assertTrue(world.fetches[1].startswith(site.BASE))

    def test_media_429_rest_survives_new_interpreter_state(self):
        url = 'https://media.example/video.mp4'
        reply = {'status': 429, 'headers': {'retry-after': '120'}, 'body': 'busy'}
        world = fixtures.World([fixtures.answer(fixtures.stream(url))], {url: reply})
        self.assertEqual(self.scan(world), [])
        self.assertEqual(len(world.probes), 1)
        ss._rest.clear()
        ss._budgets.clear()
        self.assertEqual(self.scan(world), [])
        self.assertEqual(len(world.fetches), 1)
        self.assertEqual(len(world.probes), 1)
        saved = Path(self.folder.name, ss.STATE_NAME).read_text()
        self.assertNotIn('media.example', saved)
        self.assertNotIn(fixtures.MOVIE['title'], saved)

    def test_confirmed_1027_uses_reset_policy_without_mutating_response(self):
        original = {'status': 429, 'headers': {}, 'body': 'Error 1027: owner has reached their plan limits'}
        with mock.patch.object(ss, 'wall', return_value=22 * 3600):
            probe = ss.endpoint_probe(lambda *a: original, site.ENDPOINT[2])
            got = probe('https://media.example/file')
        self.assertEqual(int(got['headers']['retry-after']), 2 * 3600 + 60)
        self.assertEqual(original['headers'], {})
        self.assertIsNot(got, original)

    def test_the_first_time_a_day_is_logged_once_with_the_local_time(self):
        """Sir, 2026-12-31: to learn when the site's day is usually spent. The list itself can say it too, not only a file."""
        import time
        lines, now = [], [1798550060 // 86400 * 86400 + 80000]
        store = str(Path(self.folder.name, 'limits.json'))
        clock = lambda when: time.strftime('%H:%M', time.localtime(when))

        def meet():
            ss._rest.clear()
            ss._budgets.clear()
            told = ss.ask(site.ENDPOINT, dict(fixtures.MOVIE), lambda *a, **k: {'status': 429, 'headers': {}, 'body': 'Error 1027: plan limits'}, say=lines.append, store=store)
            self.assertEqual(told, ([], ['refused']))
            Path(store).write_text(Path(store).read_text().replace('"rest"', '"was"'))      # as if the wait were forgotten: the line stays one a day
            return [line for line in lines if 'first met at' in line]
        with mock.patch.object(ss, 'wall', side_effect=lambda: now[0]):
            first = '111477 used up for today, first met at %s local time, back at %s' % (clock(now[0]), clock(now[0] // 86400 * 86400 + 86460))
            self.assertEqual(meet(), [first])
            now[0] += 700
            self.assertEqual(meet(), [first])
            now[0] += 86400
            self.assertEqual(len(meet()), 2)

    def test_server_retry_after_takes_precedence(self):
        original = {'status': 429, 'headers': {'retry-after': '300'}, 'body': 'Error 1027: plan limits'}
        self.assertIs(ss.endpoint_probe(lambda *a: original, site.ENDPOINT[2])('https://media.example/f'), original)

    def test_cancellation_and_deadline_start_no_media_read(self):
        calls = []
        probe = ss.endpoint_probe(lambda *a: calls.append(a), site.ENDPOINT[2], cancel=lambda: True)
        self.assertEqual(probe('https://media.example/f')['status'], 0)
        probe = ss.endpoint_probe(lambda *a: calls.append(a), site.ENDPOINT[2], deadline=1, clock=lambda: 2)
        self.assertEqual(probe('https://media.example/f')['status'], 0)
        self.assertEqual(calls, [])

    def test_operator_result_reaches_actual_app_handoff_with_headers_and_subtitles(self):
        import test_stremio_source_app_path as app_tests
        url = 'https://media.example/synthetic.mp4'
        subtitles = [{'url': 'https://media.example/subtitle.srt', 'lang': 'en'}]
        answer = fixtures.answer(fixtures.stream(url, subtitles=subtitles,
                                  behaviorHints={'proxyHeaders': {'request': {'X-Test': 'fixture'}}}))
        world = fixtures.World([answer], {url: fixtures.media()})
        results = self.scan(world)
        self.assertEqual(len(results), 1)
        harness = app_tests.AppPath('runTest')
        calls, _ = harness.run_app({'hosted': harness.starter(results, [])})
        handed = calls['played'][0][0] if calls['played'] else calls['resolved_items'][0].path
        self.assertTrue(handed.startswith(url))
        self.assertIn('X-Test=fixture', handed)
        self.assertEqual(calls['subtitles'], [['https://media.example/subtitle.srt']])


if __name__ == '__main__':
    unittest.main()
