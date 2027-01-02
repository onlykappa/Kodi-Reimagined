"""next_ahead: the next episode's sources are found, checked and unlocked while this one still plays. No Kodi, no site, no service."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

import shared_files

sys.dont_write_bytecode = True
for folder in (shared_files.LIB, shared_files.BOOT):
    sys.path.insert(0, str(folder))
import binge  # noqa: E402
import next_ahead  # noqa: E402
import own_pipeline  # noqa: E402
import own_prefetch  # noqa: E402
from test_binge import EP, with_card  # noqa: E402

NEXT = {'action': 'own_play', 'type': 'episode', 'tmdb': '30984', 'title': 'A Show', 'year': '2004', 'season': '2', 'episode': '4'}


def row(name, quality, cache='cached'):
    return {'name': 'A.Show.S02E04.%s.%s' % (quality, name), 'quality': quality, 'torrent_hash': name * 40, 'cache': cache, 'size': 900 * 1024 * 1024, 'seeders': 5}


class When(unittest.TestCase):
    """Laptop tester 2026-12-30: 39 and 45 s from the end to the picture of the next episode: search 11, cache check 8, unlock 12."""
    def binger(self, left, **more):
        b, _, _ = with_card(left, **more)
        asked, stop = [], threading.Event()
        b.ahead = lambda item, total: asked.append((item['episode'], total)) or stop
        return b, asked, stop

    def test_once_in_the_last_minutes(self):
        b, asked, stop = self.binger(binge.AHEAD_SECONDS + 1)
        b.tick()
        self.assertEqual(asked, [])
        b, asked, stop = self.binger(binge.AHEAD_SECONDS)
        b.tick()
        b.tick()
        self.assertEqual(asked, [(EP['episode'], 2700)])
        self.assertTrue(b.stopped('{"end": true}'))
        self.assertFalse(stop.is_set())      # the play waits for what is still running

    def test_not_while_paused_when_off_or_when_the_person_is_asked_first(self):
        b, asked, _ = self.binger(60, speed=0)
        b.tick()
        b2, asked2, _ = self.binger(60)
        b2.run = binge.IN_A_ROW
        b2.tick()
        b3, asked3, _ = self.binger(60)
        b3.visible = lambda cond: cond == 'Skin.HasSetting(%s)' % binge.NO_AUTO
        b3.tick()
        self.assertEqual((asked, asked2, asked3), ([], [], []))

    def test_a_stop_or_cancel_ends_it(self):
        b, _, stop = self.binger(60)
        b.tick()
        b.stopped('{"end": false}')
        self.assertTrue(stop.is_set())
        b, _, stop = self.binger(4)
        b.tick()
        self.assertFalse(stop.is_set())
        b.card.tap = 'cancel'
        b.tick()
        self.assertTrue(stop.is_set())

    def test_a_video_that_just_stopped_to_load_keeps_the_line_for_itself(self):
        """Only a real stop to load counts. The buffer's level says nothing near the end, where the rest of the file may be loaded (Advisor 2026-12-30)."""
        b, asked, stop = self.binger(100)
        now, lines, loading = [1000.0], [], [True]
        b.clock, b.log, b.visible = (lambda: now[0]), lines.append, lambda cond: loading[0] and cond == 'Player.Caching'
        b.tick()
        loading[0] = False
        now[0] += binge.CALM_SECONDS - 1
        b.tick()
        b.tick()
        self.assertEqual((asked, len([line for line in lines if 'waits' in line])), ([], 1))      # said once
        now[0] += 1
        b.tick()
        self.assertEqual((len(asked), stop.is_set()), (1, False))
        loading[0] = True      # it stops to load while the next one is prepared
        b.tick()
        self.assertTrue(stop.is_set())
        loading[0] = False
        now[0] += 100
        b.tick()
        self.assertEqual(len(asked), 1)

    def test_a_low_buffer_level_near_the_end_holds_nothing_back(self):
        b, asked, _ = self.binger(100)
        rpc = b.rpc
        b.rpc = lambda method, params: {'result': {'Player.CacheLevel': '0'}} if method == 'XBMC.GetInfoLabels' else rpc(method, params)
        b.tick()
        self.assertEqual(len(asked), 1)

    def test_a_preparation_that_fails_never_hides_the_card(self):
        b, _, _ = self.binger(4)
        b.ahead = mock.Mock(side_effect=OSError('x'))
        b.tick()
        self.assertEqual(b.card.shown, [(4, False)])


class Prepared(unittest.TestCase):
    def setUp(self):
        self.store = own_prefetch.Store(tempfile.mkdtemp(), build='9')
        self.asked, self.lines = [], []

    def go(self, rows, kept='1080p', auto=False, pool=True, allowed=True, stop=None):
        def search(request, cancel=None, timeout=0):
            return [dict(r) for r in rows], {}

        def resolve(item, request, token, cancel=None, timeout=0):
            self.asked.append(item['torrent_hash'][0])
            return 'https://cdn.example/' + item['torrent_hash'][0]
        request = {'imdb': 'tt1', 'media_type': 'episode', 'title': 'A Show', 'season': 2, 'episode': 4}
        with mock.patch.object(own_pipeline, 'find', lambda request, search_, cancel=None, log=None: search(request)), \
                mock.patch.object(own_pipeline, 'check', lambda rows, pool, **k: rows), \
                mock.patch.dict(sys.modules, {'swarm_scan': types.SimpleNamespace(scan=lambda rows: None)}):
            return next_ahead.prepare(NEXT, self.store, stop or threading.Event(), pool=['service'] if pool else [], allowed=lambda pool: '' if allowed else 'P2P off', search=search,
                                      request_for=lambda v: request, resolve=resolve, quality=lambda v: (kept, auto), fit=lambda request: None, token='t', log=self.lines.append)

    def test_the_file_of_the_kept_quality_is_unlocked_and_the_play_finds_it(self):
        self.go([row('a', '4k'), row('b', '1080p'), row('c', '720p')])
        self.assertEqual(self.asked, ['b'])
        rows = own_prefetch.take(NEXT, self.store)
        self.assertEqual({r['torrent_hash'][0]: r.get('prelink') for r in rows}, {'a': None, 'b': 'https://cdn.example/b', 'c': None})

    def test_a_smaller_one_when_the_kept_one_is_not_there_never_a_bigger_one(self):
        self.go([row('a', '4k'), row('c', '720p')])
        self.assertEqual(self.asked, ['c'])
        self.asked.clear()
        self.store = own_prefetch.Store(tempfile.mkdtemp(), build='9')
        self.go([row('a', '4k')])
        self.assertEqual(self.asked, [])

    def test_best_match_takes_the_top_and_a_question_unlocks_nothing(self):
        self.go([row('a', '4k'), row('b', '1080p')], kept='', auto=True)
        self.assertEqual(self.asked, ['a'])
        self.asked.clear()
        self.store = own_prefetch.Store(tempfile.mkdtemp(), build='9')
        self.go([row('a', '4k'), row('b', '1080p')], kept='')
        self.assertEqual(self.asked, [])
        self.assertEqual(len(own_prefetch.take(NEXT, self.store)), 2)      # the search is still saved

    def test_nothing_is_fetched_for_an_account_or_searched_when_it_is_not_allowed(self):
        self.go([row('b', '1080p', cache='uncached')])
        self.assertEqual(self.asked, [])
        self.store = own_prefetch.Store(tempfile.mkdtemp(), build='9')
        self.assertFalse(self.go([row('b', '1080p')], allowed=False))
        self.assertIsNone(own_prefetch.take(NEXT, self.store))

    def test_a_stop_saves_nothing(self):
        stop = threading.Event()
        stop.set()
        self.assertFalse(self.go([row('b', '1080p')], stop=stop))
        self.assertIsNone(own_prefetch.take(NEXT, self.store))


class FreeRoute(unittest.TestCase):
    def test_without_debrid_the_hosted_search_runs_and_no_torrent_search(self):
        import free_http
        import hosted_ahead
        did = []
        for eligible in (True, False):
            with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda number: None)}), mock.patch.object(free_http, 'eligible', lambda profile=None, has_debrid=None: eligible), mock.patch.object(hosted_ahead, 'prepare', lambda *a, **k: did.append((a[1], k['kept']))):
                self.assertEqual(next_ahead.hosted(NEXT, threading.Event(), [], lambda v: {'title': 'A Show'}, lambda v: ('720p', False), None), eligible)
        self.assertEqual(did, [({'title': 'A Show'}, '720p')])
        self.assertFalse(next_ahead.hosted(NEXT, threading.Event(), ['service'], None, None, None))

    def test_the_operators_site_is_not_asked_before_anybody_presses_play(self):
        """Reviewer, 2026-12-31: 111477 was asked for the next episode while this one played."""
        import free_http
        import hosted_ahead
        import hosted_sources
        import stream_spare
        more = []
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda number: None)}), mock.patch.object(free_http, 'eligible', return_value=True), \
                mock.patch.object(hosted_sources, 'enabled', return_value=True), mock.patch.object(stream_spare, 'slow', return_value=[]), \
                mock.patch.object(hosted_ahead, 'prepare', lambda values, request, stop, home, begin, **k: begin(request)), \
                mock.patch.object(hosted_sources, 'start', lambda request, **k: more.append(k)):
            self.assertTrue(next_ahead.hosted(NEXT, threading.Event(), [], lambda v: {'title': 'A Show'}, lambda v: ('', False), None))
        self.assertEqual(more[0]['part'], hosted_sources.AHEAD)


class MobileData(unittest.TestCase):
    def test_nothing_is_prepared_on_mobile_data(self):
        import cache_tune
        lines, done = [], threading.Event()
        with mock.patch.object(cache_tune, 'on_mobile', lambda: True), mock.patch.object(next_ahead, 'values_of', lambda *a: done.set()):
            thread = next_ahead.start({'season': 2, 'episode': 3}, log=lines.append)
            for other in threading.enumerate():
                if other is not threading.current_thread() and other.daemon:
                    other.join(5)
        self.assertFalse(done.is_set())
        self.assertTrue(any('mobile data' in text for text in lines), lines)
        self.assertFalse(thread.is_set())


class Which(unittest.TestCase):
    """The same choice as the end of the episode makes (next_episode)."""
    def test_only_our_own_route(self):
        own = {'player': 'own', 'tmdb_id': '30984', 'tvshowtitle': 'A Show', 'year': '2004'}
        item = {'type': 'episode', 'showtitle': 'A Show', 'season': 2, 'episode': 3}
        self.assertEqual(next_ahead.values_of(item, own, {2: 20}), NEXT)
        self.assertEqual(next_ahead.values_of(dict(item, episode=20), own, {2: 20, 3: 5})['season'], '3')
        self.assertIsNone(next_ahead.values_of(dict(item, episode=20), own, {2: 20}))
        self.assertIsNone(next_ahead.values_of(item, dict(own, player='umbrella'), {2: 20}))
        self.assertIsNone(next_ahead.values_of(item, None, {2: 20}))

    def test_both_starters_use_it(self):
        for path in (shared_files.path('migration/bundled-bootstrap/service.py'), shared_files.ROOT / 'migration/windows/service.kodi.windows.bootstrap/next_after.py'):
            self.assertIn('next_ahead', path.read_text(encoding='utf-8'), path.name)


if __name__ == '__main__':
    unittest.main()
