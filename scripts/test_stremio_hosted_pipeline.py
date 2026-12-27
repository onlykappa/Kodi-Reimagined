"""Real hosted scan ordering with fictional endpoints and injected network I/O."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_fence  # noqa: E402,F401
import test_stremio_source as fixtures  # noqa: E402
import archive_sources  # noqa: E402
import free_http  # noqa: E402
import hosted_sources as hs  # noqa: E402
import hosted_transport  # noqa: E402
import stremio_111477 as site  # noqa: E402
import stremio_source as ss  # noqa: E402


class HostedPipeline(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        ss._rest.clear()
        ss._budgets.clear()
        self.original_scan = ss.scan
        self.now = 0.0
        self.events = []

    def run_pipeline(self, world, native=None, archive=None, signed='signed_out',
                     p2p='off', ready=True, cancel=None, native_seconds=0, request=None):
        def first(*args, **kwargs):
            self.events.append('native')
            self.now += native_seconds
            return native

        def second(*args, **kwargs):
            self.events.append('archive')
            return archive

        def external(request, **kwargs):
            self.events.append('addons')
            self.assertEqual(kwargs['deadline'], 30)
            return self.original_scan(request, probe=world.probe, profile=self.folder.name,
                                      min_bytes=0, **kwargs)

        with mock.patch.object(free_http, 'check', return_value=(free_http.OK, '')), \
                mock.patch.object(free_http, 'literal_sign_in', return_value=signed), \
                mock.patch.object(free_http, 'p2p_state', return_value=p2p), \
                mock.patch.object(hosted_transport, 'ready', return_value=ready), \
                mock.patch.object(hs, 'scan_4khdhub', side_effect=first), \
                mock.patch.object(archive_sources, 'scan', side_effect=second), \
                mock.patch.object(ss, 'scan', side_effect=external), \
                mock.patch.object(ss, 'ENDPOINTS', (ss.CANDIDATE, site.ENDPOINT)):
            return hs._scan(request or fixtures.MOVIE, world.fetch, cancel, None, lambda: self.now,
                            30, lambda: 0, self.folder.name, False)

    def test_native_success_never_asks_either_addon(self):
        world = fixtures.World([], {})
        native = {'url': 'https://native.example/main.mp4'}
        self.assertEqual(self.run_pipeline(world, native=native), native)
        self.assertEqual(self.events, ['native'])
        self.assertEqual(world.fetches, [])

    def test_archive_success_never_asks_either_addon(self):
        world = fixtures.World([], {})
        archive = {'url': 'https://archive.example/main.mp4'}
        self.assertEqual(self.run_pipeline(world, archive=archive), archive)
        self.assertEqual(self.events, ['native', 'archive'])
        self.assertEqual(world.fetches, [])

    def test_empty_sootio_then_operator_filters_and_returns_primary_file(self):
        url = 'https://media.example/main.mp4'
        world = fixtures.World([fixtures.answer(), fixtures.answer(
            fixtures.stream('https://media.example/extra.mp4', title='Old.Film.Extras.01.mp4'),
            fixtures.stream(url, title='Old.Film.1968.mp4'))], {url: fixtures.media()})
        result = self.run_pipeline(world)
        self.assertEqual(result['url'], url)
        self.assertEqual(result['site'], '111477')
        self.assertEqual(self.events, ['native', 'archive', 'addons'])
        self.assertEqual(len(world.fetches), 2)
        self.assertTrue(world.fetches[0].startswith('https://sooti.info/'))
        self.assertTrue(world.fetches[1].startswith(site.BASE))
        self.assertEqual([p[0] for p in world.probes], [url, url])

    def test_episode_second_candidate_rescues_first_html_response(self):
        first, second = 'https://media.example/first.mkv', 'https://media.example/second.mkv'
        world = fixtures.World([fixtures.answer(), fixtures.answer(
            fixtures.stream(first, title='Old.Show.S01E01.mkv', behaviorHints={'videoSize': 3 * fixtures.GB}),
            fixtures.stream(second, title='Old.Show.S01E01.mkv'))],
            {first: fixtures.page(), second: fixtures.media()})
        result = self.run_pipeline(world, request=fixtures.EPISODE)
        self.assertEqual(result['url'], second)
        self.assertEqual(result['site'], '111477')
        self.assertTrue(world.fetches[1].endswith('/stream/series/tt0043194:1:1.json'))
        self.assertEqual([p[0] for p in world.probes], [first, second, second])

    def test_working_sootio_stops_before_operator_endpoint(self):
        world = fixtures.World([fixtures.good_answer()], fixtures.good_files())
        self.assertIsNotNone(self.run_pipeline(world))
        self.assertEqual(len(world.fetches), 1)

    def test_all_excluded_or_unknown_account_states_make_no_external_request(self):
        for signed, p2p in [('signed_in', 'off'), ('signed_in', 'on'),
                            ('unknown', 'off'), ('signed_out', 'unknown')]:
            with self.subTest(signed=signed, p2p=p2p):
                world = fixtures.World([], {})
                self.assertIsNone(self.run_pipeline(world, signed=signed, p2p=p2p))
                self.assertEqual(world.fetches, [])
                self.assertEqual(world.probes, [])

    def test_p2p_on_asks_operator_but_never_sootio(self):
        world = fixtures.World([fixtures.good_answer()], fixtures.good_files())
        result = self.run_pipeline(world, p2p='on')
        self.assertEqual(result['site'], '111477')
        self.assertEqual(len(world.fetches), 1)
        self.assertTrue(world.fetches[0].startswith(site.BASE))
        self.assertEqual(len(world.probes), 3)  # redirect, bounded file read, open-ended file read

    def test_p2p_on_with_pending_transport_restart_asks_neither_endpoint(self):
        world = fixtures.World([], {})
        self.assertIsNone(self.run_pipeline(world, p2p='on', ready=False))
        self.assertEqual(world.fetches, [])

    def test_http2_or_pending_restart_skips_operator_after_empty_sootio(self):
        world = fixtures.World([fixtures.answer()], {})
        self.assertIsNone(self.run_pipeline(world, ready=False))
        self.assertEqual(len(world.fetches), 1)
        self.assertEqual(world.probes, [])

    def test_native_deadline_exhaustion_starts_no_addon(self):
        world = fixtures.World([], {})
        self.assertIsNone(self.run_pipeline(world, native_seconds=30))
        self.assertEqual(self.events, ['native'])
        self.assertEqual(world.fetches, [])

    def test_sootio_consuming_deadline_starts_no_operator(self):
        world = fixtures.World([fixtures.answer()], {})
        fetch = world.fetch

        def slow_fetch(*args, **kwargs):
            reply = fetch(*args, **kwargs)
            self.now = 30
            return reply

        world.fetch = slow_fetch
        self.assertIsNone(self.run_pipeline(world))
        self.assertEqual(len(world.fetches), 1)
        self.assertEqual(world.probes, [])

    def test_cancel_starts_no_external_request(self):
        world = fixtures.World([], {})
        self.assertIsNone(self.run_pipeline(world, cancel=lambda: True))
        self.assertEqual(world.fetches, [])
        self.assertEqual(world.probes, [])


if __name__ == '__main__':
    unittest.main()
