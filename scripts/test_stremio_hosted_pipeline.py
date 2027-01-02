"""Real hosted scan ordering with fictional endpoints and injected network I/O."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_fence  # noqa: E402,F401
import test_stremio_source as fixtures  # noqa: E402
import archive_sources  # noqa: E402
import free_http  # noqa: E402
import hosted_sources as hs  # noqa: E402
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
        self.clock = threading.Lock()      # two lanes move the made-up clock
        self.outside_over = threading.Event()

    def run_pipeline(self, world, native=None, archive=None, signed='signed_out',
                     p2p='off', cancel=None, native_seconds=0, request=None, windows=False, archive_seconds=0, wait=30):
        """wait: how long the outside servers let our own sites go first. The app's own value is 0 since 2026-12-30: all are asked at once, and which of them began first was left to the
        threads (red on GitHub, 2027-01-01). Here they wait until both own sites have ended, or the time is up; wait=None keeps the app's value."""
        def first(*args, **kwargs):
            self.events.append('native')
            with self.clock:
                self.now += native_seconds
            return native() if callable(native) else native

        def second(*args, **kwargs):
            self.events.append('archive')
            with self.clock:
                self.now += archive_seconds
            return archive

        def external(request, probe=None, **kwargs):      # the search hands over its own counted file check; here the made-up world answers
            self.events.append('addons')
            self.assertEqual(kwargs['deadline'], 30)
            try:
                return self.original_scan(request, probe=world.probe, profile=self.folder.name,
                                          min_bytes=0, **kwargs)
            finally:
                self.outside_over.set()

        with mock.patch.object(free_http, 'check', return_value=(free_http.OK, '')), \
                mock.patch.object(free_http, 'literal_sign_in', return_value=signed), \
                mock.patch.object(free_http, 'p2p_state', return_value=p2p), \
                mock.patch.object(hs, 'scan_4khdhub', side_effect=first), \
                mock.patch.object(archive_sources, 'scan', side_effect=second), \
                mock.patch.object(ss, 'scan', side_effect=external), \
                mock.patch.object(hs, 'LAST_START_SECONDS', hs.LAST_START_SECONDS if wait is None else wait), \
                mock.patch.object(ss, 'ENDPOINTS', (ss.CANDIDATE, site.ENDPOINT)):
            found = hs._scan(request or fixtures.MOVIE, world.fetch, cancel, None, lambda: self.now,
                             30, lambda: 0, self.folder.name, False, windows=windows)
            if 'addons' in self.events:      # the made-up world and the folder stay until that lane has ended
                self.assertTrue(self.outside_over.wait(20))
            return found

    def test_with_a_wait_set_native_success_never_asks_either_addon(self):
        world = fixtures.World([], {})
        native = {'url': 'https://native.example/main.mp4'}
        self.assertEqual(self.run_pipeline(world, native=native), native)
        self.assertIn('native', self.events)      # the Archive is read beside it (2026-12-29), the outside servers are not
        self.assertNotIn('addons', self.events)
        self.assertEqual(world.fetches, [])

    def test_asked_at_once_an_empty_outside_server_never_costs_our_own_slower_file(self):
        """The app as it is (no wait): while our own site still looks, the outside servers have already answered with nothing. The search goes on and the own file is the answer."""
        native = {'url': 'https://native.example/main.mp4'}
        world = fixtures.World([fixtures.answer(), fixtures.answer()], {})

        def slower():
            return native if self.outside_over.wait(20) else None      # None: they were not asked beside our own site
        self.assertEqual(self.run_pipeline(world, native=slower, wait=None), native)
        self.assertEqual(self.events.count('addons'), 1)
        self.assertEqual(len(world.fetches), 2)
        self.assertEqual(world.probes, [])

    def test_with_a_wait_set_archive_success_never_asks_either_addon(self):
        world = fixtures.World([], {})
        archive = {'url': 'https://archive.example/main.mp4'}
        self.assertEqual(self.run_pipeline(world, archive=archive), archive)
        self.assertIn('archive', self.events)                              # it had the file; the other own site only if it had started already
        self.assertLessEqual(set(self.events), {'archive', 'native'})      # the add-ons never
        self.assertEqual(world.fetches, [])

    def test_empty_sootio_then_operator_filters_and_returns_primary_file(self):
        url = 'https://media.example/main.mp4'
        world = fixtures.World([fixtures.answer(), fixtures.answer(
            fixtures.stream('https://media.example/extra.mp4', title='Old.Film.Extras.01.mp4'),
            fixtures.stream(url, title='Old.Film.1968.mp4'))], {url: fixtures.media()})
        result = self.run_pipeline(world)
        self.assertEqual(result['url'], url)
        self.assertEqual(result['site'], '111477')
        self.assertEqual((sorted(self.events[:2]), self.events[2:]), (['archive', 'native'], ['addons']))
        self.assertEqual(len(world.fetches), 2)
        self.assertTrue(world.fetches[0].startswith('https://sooti.click/'))
        self.assertTrue(world.fetches[1].startswith(site.BASE))
        self.assertEqual([p[0] for p in world.probes], [url])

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
        self.assertEqual([p[0] for p in world.probes], [first, second])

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

    def test_p2p_on_changes_nothing_for_sootio(self):
        """Sir, 2026-12-30: "hosted files needs to use all http sources" (it was never asked with P2P on before)."""
        asked = []
        for p2p in ('off', 'on'):
            world = fixtures.World([fixtures.good_answer()], fixtures.good_files())
            ss._budgets.clear()
            self.assertIsNotNone(self.run_pipeline(world, p2p=p2p))
            asked.append(world.fetches)
        self.assertEqual(asked[0], asked[1])
        self.assertFalse(asked[1][0].startswith(site.BASE))

    def test_native_deadline_exhaustion_starts_no_addon(self):
        world = fixtures.World([], {})
        self.assertIsNone(self.run_pipeline(world, native_seconds=30))
        self.assertNotIn('addons', self.events)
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

    def test_windows_operator_gets_first_addon_request_with_eighteen_seconds_left(self):
        world = fixtures.World([fixtures.good_answer()], fixtures.good_files())
        began = []
        fetch = world.fetch

        def observed(*args, **kwargs):
            began.append(self.now)
            return fetch(*args, **kwargs)
        world.fetch = observed
        result = self.run_pipeline(world, windows=True, native_seconds=8, archive_seconds=4)
        self.assertEqual(result['site'], '111477')
        self.assertEqual(began, [12])
        self.assertEqual(len(world.fetches), 1)
        self.assertTrue(world.fetches[0].startswith(site.BASE))

    def test_windows_empty_operator_uses_repaired_sootio_next(self):
        world = fixtures.World([fixtures.answer(), fixtures.good_answer()], fixtures.good_files())
        result = self.run_pipeline(world, windows=True)
        self.assertEqual(result['site'], 'sootio')
        self.assertTrue(world.fetches[0].startswith(site.BASE))
        self.assertTrue(world.fetches[1].startswith('https://sooti.click/'))


if __name__ == '__main__':
    unittest.main()
