"""Continue Watching and Next Episode send only the TMDb id, and the sooti.info fallback asks by IMDb id (2026-12-25). The id is looked up at TMDb by that id, never by title, and only at the
moment the fallback would really be asked. A film gets its own id, an episode its SHOW's. Stand-in Kodi (test_fallback_gate), made-up answers, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import os
import sys
import threading
import time
import unittest
import urllib.parse
import urllib.request
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, HERE)
import debrid_token  # noqa: E402
import hosted_sources as hs  # noqa: E402
import source_match  # noqa: E402
import stremio_source as ss  # noqa: E402
import test_fallback_gate as gate  # noqa: E402
import test_own_pipeline_edges as te  # noqa: E402

ROOT = os.path.join(HERE, '..', 'migration')
WATCH_LIB = os.path.join(ROOT, 'import-overlays', 'plugin.video.kodi.ios.watch', 'resources', 'lib')

FILM = {'media_type': 'movie', 'title': 'Heat', 'year': 1995, 'tmdb': '949'}      # as a Continue Watching link gives it: no IMDb id
SHOW = {'media_type': 'episode', 'title': 'Breaking Bad', 'show_title': 'Breaking Bad', 'year': 2008, 'tmdb': '1396', 'season': 2, 'episode': 5}
FILM_ASKED, SHOW_ASKED = '/stream/movie/tt0113277.json', '/stream/series/tt0903747:2:5.json'
FILM_LOOKUP, SHOW_LOOKUP = '/movie/949', '/tv/1396/external_ids'      # a film's own page has the number, and the player has read that page already (its length)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Base(gate.Kodi):
    def setUp(self):
        super().setUp()
        self.asked, self.lookups, self.lines = [], [], []
        self.tmdb = {FILM_LOOKUP: {'id': 949, 'imdb_id': 'tt0113277'}, SHOW_LOOKUP: {'id': 1396, 'imdb_id': 'tt0903747'}}
        self.hold, self.release = False, threading.Event()
        self.addCleanup(self.release.set)

        def offline(*a, **k):
            raise OSError('no network in this test')
        for patch in (mock.patch.object(source_match, 'tmdb_key', lambda *a, **k: 'k' * 32), mock.patch.object(source_match, '_http', self.http),
                      mock.patch.object(source_match, '_cache', {}), mock.patch.object(source_match, '_cache_loaded', []), mock.patch.object(urllib.request, 'urlopen', offline)):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.let_go)      # the last one named is the first to run: while this test's own cache is still in place

    def let_go(self):
        """A lookup this test held ends before the next test begins. Its late answer was the next test's answer (the release build, 2027-01-01)."""
        self.release.set()
        end = time.monotonic() + 5
        while source_match._asking and time.monotonic() < end:
            time.sleep(0.01)

    def fetch(self, url, headers=None, byte_range=None, timeout=None):
        self.asked.append(url)
        return super().fetch(url, headers, byte_range, timeout)

    def http(self, url, timeout=4):
        parts = urllib.parse.urlsplit(url)
        self.assertEqual(parts.hostname, 'api.themoviedb.org')
        path = parts.path[len('/3'):]
        self.lookups.append(path)
        if self.hold:
            self.release.wait(20)
        if path not in self.tmdb:
            raise OSError('made-up failure')
        return json.dumps(self.tmdb[path])

    def scan(self, request, **kw):
        scan = hs.start(request, log=self.lines.append, **kw)
        self.assertIsNotNone(scan, 'our own sources run')
        scan.wait(10)
        return scan

    def assertAsked(self, ending):
        self.assertEqual(len(self.asked), 2, (self.asked, self.lines))      # sooti, then 111477, by the same id
        expected = [False, True] if os.name == 'nt' else [True, False]
        self.assertEqual([url.startswith(ss.CANDIDATE[0]) for url in self.asked], expected, self.lines)
        for url in self.asked:
            self.assertTrue(url.endswith(ending), url.rsplit('/stream/', 1)[-1])


class LookedUp(Base):
    def test_a_film_with_only_a_tmdb_id_is_asked_with_its_imdb_id(self):
        request = dict(FILM)
        self.scan(request)
        self.assertEqual(self.lookups, [FILM_LOOKUP])
        self.assertAsked(FILM_ASKED)
        self.assertEqual(request, FILM, 'our own sources get what they got before')

    def test_a_film_whose_length_was_read_asks_tmdb_nothing_more(self):      # 2026-12-30: 4.1 s of the 7.2 s to the first hosted file was this one question
        import own_play
        thread, box = own_play.start_runtime_lookup({'type': 'movie', 'tmdb': '949'})
        thread.join(10)
        self.scan(dict(FILM))
        self.assertEqual(self.lookups, [FILM_LOOKUP])
        self.assertAsked(FILM_ASKED)

    def test_a_show_is_asked_for_at_the_start_of_the_play_and_only_once(self):
        import own_play
        thread = own_play.start_show_lookup({'type': 'episode', 'tmdb': str(SHOW['tmdb'])})
        thread.join(10)
        self.assertEqual(self.lookups, [SHOW_LOOKUP])
        self.scan(dict(SHOW))
        self.assertEqual(self.lookups, [SHOW_LOOKUP])
        self.assertAsked(SHOW_ASKED)
        for values in ({'type': 'movie', 'tmdb': '949'}, {'type': 'episode'}, {'type': 'episode', 'tmdb': '1', 'imdb': 'tt0113277'}):
            self.assertIsNone(own_play.start_show_lookup(values))

    def test_an_episode_is_asked_with_the_shows_id_season_and_episode(self):
        self.scan(dict(SHOW))
        self.assertEqual(self.lookups, [SHOW_LOOKUP])
        self.assertAsked(SHOW_ASKED)

    def test_an_imdb_id_that_is_already_there_is_not_looked_up(self):
        self.scan(dict(FILM, imdb='tt0113277'))
        self.assertEqual(self.lookups, [])
        self.assertAsked(FILM_ASKED)

    def test_a_placeholder_instead_of_an_id_counts_as_no_id(self):
        self.scan(dict(FILM, imdb='None'))
        self.assertEqual(self.lookups, [FILM_LOOKUP])
        self.assertAsked(FILM_ASKED)

    def test_a_second_play_is_answered_from_the_apps_tmdb_cache(self):
        self.scan(dict(FILM))
        self.scan(dict(FILM))
        self.assertEqual(self.lookups, [FILM_LOOKUP])
        self.assertEqual(len([u for u in self.asked if u.startswith(ss.CANDIDATE[0])]), 2)

    def test_the_lookup_uses_none_of_the_request_budget(self):
        self.scan(dict(FILM))
        self.assertEqual(len(ss.budget_for(ss.CANDIDATE[0]).times), 1)


class NoAnswer(Base):
    def nothing_found(self):
        self.assertEqual(self.asked, [])
        self.assertIn('hosted: nothing playable', self.lines)

    def test_a_failed_or_useless_answer_means_not_asked(self):
        for answer in (None, {}, {'imdb_id': None}, {'imdb_id': ''}, {'imdb_id': 'nm0000001'}, {'imdb_id': 'tt1/../x'}):
            source_match._cache.clear()
            self.lines.clear()
            self.tmdb = {} if answer is None else {FILM_LOOKUP: answer}
            self.scan(dict(FILM))
            self.nothing_found()
        self.assertEqual(len(self.lookups), 6 if os.name == 'nt' else 7)      # a phone asks TMDb once more, for its second service, when the first try had no answer at all

    def test_no_tmdb_id_means_no_lookup_and_no_search_by_title(self):
        for tmdb in (None, '', 'tt0113277', '9/../x'):
            self.lines.clear()
            self.scan(dict(FILM, tmdb=tmdb))
            self.nothing_found()
        self.assertEqual(self.lookups, [])

    def test_a_slow_lookup_is_given_up(self):
        self.hold = True
        started = time.monotonic()
        with mock.patch.object(ss, 'LOOKUP_SECONDS', 0.5, create=True):
            self.scan(dict(FILM))
        self.assertLess(time.monotonic() - started, 4)
        self.assertEqual(self.lookups, [FILM_LOOKUP])
        self.nothing_found()

    def test_the_lookup_never_runs_past_the_end_of_the_plays_wait(self):
        self.hold = True
        started = time.monotonic()
        self.assertEqual(ss.scan(dict(FILM), log=self.lines.append, deadline=time.monotonic() + 0.5), [])
        self.assertLess(time.monotonic() - started, 3)
        self.assertEqual((self.lookups, self.asked), ([FILM_LOOKUP], []))

    def test_with_no_time_left_nothing_is_looked_up(self):
        self.assertEqual(ss.scan(dict(FILM), deadline=time.monotonic() - 1), [])
        self.assertEqual((self.lookups, self.asked), ([], []))

    def test_the_hosted_chain_hands_its_own_deadline_to_the_fallback(self):
        seen = []
        with mock.patch.object(ss, 'scan', lambda request, **kw: seen.append(kw.get('deadline')) or []):
            hs.scan(dict(FILM), clock=lambda: 100.0, seconds=30)
        self.assertEqual(seen, [130.0])

    def test_a_cancel_during_the_lookup_ends_it_at_once(self):
        self.hold = True
        scan = hs.start(dict(FILM), log=self.lines.append)
        for _ in range(200):
            if self.lookups:
                break
            time.sleep(0.02)
        self.assertEqual(self.lookups, [FILM_LOOKUP])
        started = time.monotonic()
        scan.stop()
        scan._thread.join(5)
        self.assertFalse(scan._thread.is_alive())
        self.assertLess(time.monotonic() - started, 1.5)
        self.assertEqual(self.asked, [])


class NotWhenNotAsked(Base):
    """No question to TMDb whenever the fallback would not be asked."""
    def nothing_sent(self):
        self.assertEqual((self.lookups, self.asked), ([], []), self.lines)

    def direct(self, **kw):
        self.assertEqual(ss.scan(dict(FILM), log=self.lines.append, **kw), [])
        self.nothing_sent()

    def test_p2p_unreadable(self):
        self.p2p('not json')
        self.direct()

    def test_p2p_on_asks_both(self):
        self.p2p('{"on": true}')
        self.assertEqual(ss.scan(dict(FILM), log=self.lines.append), [])
        self.assertEqual(sorted(u.startswith(ss.CANDIDATE[0]) for u in self.asked), [False, True], self.lines)      # Sootio's web files only (T4)

    def only_111477(self):
        self.assertEqual(ss.scan(dict(FILM), log=self.lines.append), [])
        self.assertEqual([u.startswith(ss.CANDIDATE[0]) for u in self.asked], [False], self.lines)

    def test_debrid_signed_in(self):
        self.assertTrue(debrid_token.save_own('made-up-key', self.data))
        self.direct()

    def test_resting_in_memory_or_saved(self):
        ss.rest_endpoint(ss.CANDIDATE[0], 600)
        self.only_111477()      # only sooti is resting
        ss._rest.clear()
        self.asked.clear()
        ss.rest_endpoint(ss.CANDIDATE[0], 600, store=ss.state_path())
        ss._rest.clear()
        self.only_111477()

    def test_no_request_budget_left_in_memory(self):
        budget = ss.budget_for(ss.CANDIDATE[0])
        while budget.take():
            pass
        self.only_111477()      # its own budget

    def test_no_request_budget_left_saved_by_an_earlier_interpreter(self):
        store, budget = ss.state_path(), ss.budget_for(ss.CANDIDATE[0])
        while ss.saved_take(store, ss.CANDIDATE[0], budget):
            pass
        self.only_111477()      # its own budget

    def test_cancelled_before(self):
        self.direct(cancel=lambda: True)

    def test_our_own_sources_found_a_file(self):
        self.native = dict(gate.NATIVE)
        self.scan(dict(FILM))
        self.nothing_sent()

    def test_the_late_scan_after_debrid_asks_them_by_the_looked_up_id(self):      # until 2026-12-31 it asked our own two sites only
        self.scan(dict(FILM), after_debrid=True)
        self.assertEqual(self.lookups, [FILM_LOOKUP])
        self.assertAsked(FILM_ASKED)


class FromTheAppsOwnLinks(Base):
    """The links Continue Watching and Next Episode really build, played through own_play.main with nobody signed in and P2P off."""
    def play(self, url):
        main = te.Main('run_main')
        deps = main.deps(pool=[], offset=lambda exp: None)
        del deps['hosted']
        result, calls, error = main.run_main(['plugin://x/', '7', '?' + urllib.parse.urlsplit(url).query], deps)
        self.assertIsNone(error)

    def external(self):
        return [path for path in self.lookups if path in (FILM_LOOKUP, SHOW_LOOKUP)]

    def continue_url(self, entry):
        sys.path.insert(0, WATCH_LIB)
        self.addCleanup(sys.path.remove, WATCH_LIB)
        url = load('ios_continue_imdb', os.path.join(WATCH_LIB, 'ios_continue.py')).own_url(entry)
        self.assertNotIn('imdb', url)
        return url

    def test_continue_watching_a_film(self):
        self.play(self.continue_url({'kind': 'movie', 'tmdb_id': '949', 'title': 'Heat', 'year': '1995'}))
        self.assertEqual(self.external(), [FILM_LOOKUP])
        self.assertAsked(FILM_ASKED)

    def test_continue_watching_an_episode(self):
        self.play(self.continue_url({'kind': 'episode', 'tmdb_id': '1396', 'title': 'Peekaboo', 'tvshowtitle': 'Breaking Bad', 'year': '2008', 'season': 2, 'episode': 5}))
        self.assertEqual(self.external(), [SHOW_LOOKUP])
        self.assertAsked(SHOW_ASKED)

    def test_next_episode(self):
        next_episode = load('next_episode_imdb', os.path.join(shared_files.BOOT, 'next_episode.py'))
        action, url = next_episode.plan({'type': 'episode', 'showtitle': 'Breaking Bad', 'season': 2, 'episode': 4}, 0, 1,
                                        current={'player': 'own', 'tmdb_id': '1396', 'year': '2008'})
        self.assertEqual(action, 'play')
        self.assertNotIn('imdb', url)
        self.play(url)
        self.assertEqual(self.external(), [SHOW_LOOKUP])
        self.assertAsked(SHOW_ASKED)


if __name__ == '__main__':
    unittest.main()
