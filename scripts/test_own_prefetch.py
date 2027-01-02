"""own_prefetch: sources found and checked while a title's page is open, then used by Play (owner, 2026-12-06). No site, no Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import own_pipeline as p  # noqa: E402
import own_prefetch as pf  # noqa: E402
import provider_fallback  # noqa: E402
import source_match  # noqa: E402
from test_own_pipeline import Service, row as film_row  # noqa: E402

EP = {'type': 'episode', 'tmdb': '1396', 'season': '1', 'episode': '3', 'title': 'Breaking Bad'}


class Clock(object):
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def row(*args):
    return film_row(*args, name='Breaking.Bad.S01E03.%s')      # a phone keeps only single episodes (pack_rule)


def request_for(values):
    return {'media_type': 'episode', 'title': values['title'], 'imdb': 'tt0903747'}


class Saving(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.clock = Clock()
        self.store = pf.Store(self.tmp.name, self.clock)
        self.logs = []

    def tearDown(self):
        self.tmp.cleanup()

    def search(self, found):
        return lambda request, cancel=None, timeout=0: ('ok', list(found), {})

    def test_keys(self):
        self.assertEqual(pf.key_of(EP), 'episode:1396:1:3')
        self.assertEqual(pf.key_of({'type': 'movie', 'tmdb': '603', 'season': '9'}), 'movie:603::')
        self.assertEqual(pf.key_of({'type': 'movie'}), '')

    def test_prefetch_saves_the_checked_list_and_play_takes_it(self):
        rows = [row('a', '1080p', 2, 5), row('b', '1080p', 2, 5)]
        self.assertTrue(pf.prefetch(EP, self.store, request_for, self.search(rows), [Service('torbox', cached={'a' * 40})], lambda: False, self.logs.append))
        got = pf.take(EP, self.store, log=self.logs.append)
        self.assertEqual([r['cache'] for r in got], [p.CACHED, p.UNCACHED])
        self.assertTrue(any('used the saved search' in line for line in self.logs))

    def test_the_play_uses_the_link_the_page_unlocked_and_waits_for_one_under_way(self):
        # Build 1087 logs 73ca10a2 and 6eb3f37a: the play resolved the same file 1.0 s after the page's own unlock finished
        rows = [row('a', '1080p', 2, 5)]
        pf.prefetch(EP, self.store, request_for, self.search(rows), [Service('torbox', cached={'a' * 40})], lambda: False, self.logs.append)
        key = pf.key_of(EP)
        name = str(p._key(rows[0]))
        self.assertEqual(pf.wait_link(EP, self.store, rows[0], sleep=lambda s: None), '')          # nothing unlocked, nothing under way: the play unlocks it itself
        self.store.merge(key, unlocking=self.clock())
        naps = []

        def nap(seconds):
            naps.append(seconds)
            if len(naps) == 3:
                self.store.merge(key, links={name: {'url': 'https://x/y.mkv', 'time': self.clock()}}, unlocking=None)
        self.assertEqual(pf.wait_link(EP, self.store, rows[0], sleep=nap), 'https://x/y.mkv')
        self.assertEqual(len(naps), 3)

    def test_an_unlock_that_never_finishes_is_waited_for_only_so_long(self):
        rows = [row('a', '1080p', 2, 5)]
        pf.prefetch(EP, self.store, request_for, self.search(rows), [Service('torbox', cached={'a' * 40})], lambda: False, self.logs.append)
        self.store.merge(pf.key_of(EP), unlocking=self.clock())
        ticks = [0.0]

        def clock():
            ticks[0] += 0.5
            return ticks[0]
        self.assertEqual(pf.wait_link(EP, self.store, rows[0], sleep=lambda s: None, clock=clock), '')
        self.assertLessEqual(ticks[0], pf.UNLOCK_WAIT + 1.0)

    def test_a_stale_unlock_mark_is_not_waited_for(self):
        rows = [row('a', '1080p', 2, 5)]
        pf.prefetch(EP, self.store, request_for, self.search(rows), [Service('torbox', cached={'a' * 40})], lambda: False, self.logs.append)
        self.store.merge(pf.key_of(EP), unlocking=self.clock() - 300)
        naps = []
        self.assertEqual(pf.wait_link(EP, self.store, rows[0], sleep=naps.append), '')
        self.assertEqual(naps, [])

    def test_a_page_with_no_show_title_gets_it_from_tmdb_and_is_still_searched(self):
        # Breaking Bad, build 1075 log 193eb631: no show title on the list item, so no search was ever made and every Play started from scratch
        seen = []
        def request_for_title(values):
            seen.append(values.get('title'))
            return request_for(values) if values.get('title') else None
        rows = [row('a', '1080p', 2, 5)]
        blank = dict(EP, title='')
        self.assertTrue(pf.prefetch(blank, self.store, request_for_title, self.search(rows), [], lambda: False, self.logs.append, lookup=lambda v: 'Breaking Bad'))
        self.assertEqual(seen, ['Breaking Bad'])

    def test_a_title_that_cannot_be_found_says_so_in_the_log(self):
        self.assertFalse(pf.prefetch(dict(EP, title=''), self.store, lambda v: None, self.search([]), [], lambda: False, self.logs.append, lookup=lambda v: ''))
        self.assertTrue(any('not searched' in line and 'no title' in line for line in self.logs))

    def test_tmdb_title_reads_the_name_and_never_raises(self):
        self.assertEqual(pf.tmdb_title({'type': 'episode', 'tmdb': '1396'}, 'k', lambda url: b'{"name": "Breaking Bad"}'), 'Breaking Bad')
        self.assertEqual(pf.tmdb_title({'type': 'movie', 'tmdb': '603'}, 'k', lambda url: b'{"title": "The Matrix"}'), 'The Matrix')
        self.assertEqual(pf.tmdb_title({'type': 'movie', 'tmdb': '603'}, '', lambda url: b'{}'), '')
        def boom(url):raise OSError('x')
        self.assertEqual(pf.tmdb_title({'type': 'movie', 'tmdb': '603'}, 'k', boom), '')

    def test_a_focused_episode_with_a_blank_show_title_is_still_a_title_page(self):
        labels = {'ListItem.FileNameAndPath': 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=1396&season=1&episode=3'}
        got = pf.focused_values(lambda label: labels.get(label, ''))
        self.assertEqual((got['type'], got['tmdb'], got['season'], got['episode'], got['title']), ('episode', '1396', '1', '3', ''))

    def test_a_list_older_than_ten_minutes_or_for_another_episode_is_not_used(self):
        pf.prefetch(EP, self.store, request_for, self.search([row('a', '1080p', 2, 5)]), [], lambda: False)
        self.assertIsNone(pf.take(dict(EP, episode='4'), self.store))
        self.clock.now += pf.KEEP + 1
        self.assertIsNone(pf.take(EP, self.store))

    def test_a_stopped_search_leaves_nothing_and_a_search_for_nothing_is_dropped(self):
        self.assertFalse(pf.prefetch(EP, self.store, request_for, self.search([row('a', '1080p', 2, 5)]), [], lambda: True))
        self.assertIsNone(pf.take(EP, self.store))
        self.assertFalse(pf.prefetch(EP, self.store, request_for, self.search([]), [], lambda: False))
        self.assertFalse(self.store.running(pf.key_of(EP)))

    def none_of(self, outcome):
        return lambda request, cancel=None, timeout=0: (outcome, [], {})

    def test_no_source_at_all_is_an_answer_for_one_play(self):
        """Laptop, 2026-12-30: such a film was searched for 11.6 s on its page and for 10.9 s again after Play."""
        pf.prefetch(EP, self.store, request_for, self.none_of('empty'), [], lambda: False)
        self.assertEqual(pf.take(EP, self.store, log=self.logs.append), [])
        self.assertIn('not searched again', self.logs[-1])
        self.assertIsNone(pf.take(EP, self.store))      # the next press looks again

    def test_the_tap_does_not_search_again_right_after_a_nothing(self):
        """Play closes the page for a moment, and its sheet named the title again: a second search began, and the play waited 8.9 s for it (laptop, 2026-12-31)."""
        key = pf.key_of(EP)
        self.store.nothing(key)
        refuse = lambda *a, **k: self.fail('searched again')
        self.assertFalse(pf.prefetch(dict(EP, _hint=True), self.store, request_for, refuse, [], lambda: False))
        self.assertEqual(pf.take(EP, self.store), [])      # the play still has the answer
        asked = []
        pf.prefetch(dict(EP, _hint=True), self.store, request_for, lambda *a, **k: asked.append(1) or self.search([])(*a, **k), [], lambda: False)
        self.assertEqual(asked, [1])      # it was used up: the next one looks

    def test_only_a_real_and_new_nothing_counts(self):
        for outcome in ('offline', 'timeout', 'refused', 'canceled'):
            pf.prefetch(EP, self.store, request_for, self.none_of(outcome), [], lambda: False)
            self.assertIsNone(pf.take(EP, self.store), outcome)
        pf.prefetch(EP, self.store, request_for, self.none_of('empty'), [], lambda: False)
        self.clock.now += pf.NOTHING + 1
        self.assertIsNone(pf.take(EP, self.store))
        pf.prefetch(EP, self.store, request_for, self.none_of('empty'), [], lambda: False)
        self.assertIsNone(pf.take(EP, pf.Store(self.tmp.name, self.clock, build='another')))

    def test_a_page_opened_again_searches_again_and_a_full_list_stays(self):
        asked = []
        for _ in range(2):
            pf.prefetch(EP, self.store, request_for, lambda *a, **k: asked.append(1) or ('empty', [], {}), [], lambda: False)
        self.assertEqual(len(asked), 2)
        pf.prefetch(EP, self.store, request_for, self.search([row('a', '1080p', 2, 5)]), [], lambda: False)
        self.clock.now += pf.RECHECK + 1
        pf.prefetch(EP, self.store, request_for, self.none_of('empty'), [], lambda: False)
        with mock.patch('pack_rule.phone', return_value=False):      # a phone refuses a list this old without a stored source
            self.assertEqual(len(pf.take(EP, self.store)), 1)

    def test_a_play_that_waited_for_it_gets_it_too(self):
        key = pf.key_of(EP)
        self.store.begin(key)
        self.assertEqual(pf.take(EP, self.store, sleep=lambda s: self.store.nothing(key)), [])

    def test_the_play_then_asks_no_site(self):
        import own_pipeline
        for saved, searches in (([], 0), (None, 1)):
            asked = []
            result = own_pipeline.run(request_for(EP), lambda *a, **k: asked.append(1) or ('empty', [], {}), [], '', None, saved=saved)
            self.assertEqual((result.kind, result.why, result.empty, len(asked)), (own_pipeline.NONE, 'no_sources', True, searches))

    def test_play_waits_for_a_search_that_is_still_running_and_never_longer_than_the_limit(self):
        key = pf.key_of(EP)
        self.store.merge(key, state='running', time=self.clock())
        ticks = []

        def sleep(seconds):
            ticks.append(seconds)
            if len(ticks) == 3:
                self.store.merge(key, state='done', time=self.clock(), found=[row('a', '1080p', 2, 5)], with_imdb=True)
        self.assertEqual(len(pf.take(EP, self.store, sleep=sleep)), 1)
        self.assertEqual(len(ticks), 3)
        self.store.merge(key, state='running', found=None, time=self.clock())
        began = [0.0]

        def clock():
            began[0] += 1.0
            return began[0]
        self.assertIsNone(pf.take(EP, self.store, sleep=lambda s: None, clock=clock, limit=5))

    def test_a_dead_running_mark_is_ignored(self):
        self.store.merge(pf.key_of(EP), state='running', time=self.clock())
        self.clock.now += pf.RUNNING + 1
        self.assertFalse(self.store.running(pf.key_of(EP)))

    def test_nothing_that_looks_like_a_secret_is_asked_for_and_the_file_is_json(self):
        pf.prefetch(EP, self.store, request_for, self.search([row('a', '1080p', 2, 5)]), [], lambda: False)
        data = json.loads(Path(self.store.path()).read_text())
        self.assertEqual(sorted(data), ['entries'])
        self.assertEqual(sorted(list(data['entries'].values())[0]), ['build', 'found', 'state', 'time', 'took', 'with_imdb'])

    def test_the_copy_answer_is_kept_beside_the_sources_and_survives_a_dropped_search(self):
        pf.warm_copy(EP, self.store, lambda *a: {'path': '/x.mkv', 'source': 'local'}, lambda: False)
        self.assertEqual(pf.saved_copy(self.store, 'tv', '1396', '1', '3'), {'path': '/x.mkv', 'source': 'local'})
        pf.prefetch(EP, self.store, request_for, self.search([]), [], lambda: False)      # nothing found: the search entry goes, the copy answer stays
        self.assertEqual(pf.saved_copy(self.store, 'tv', '1396', '1', '3'), {'path': '/x.mkv', 'source': 'local'})
        pf.warm_copy(dict(EP, episode='4'), self.store, lambda *a: None, lambda: False)
        self.assertEqual(pf.saved_copy(self.store, 'tv', '1396', '1', '4'), {})            # {} means "looked, no copy"
        self.assertEqual(pf.saved_copy(self.store, 'tv', '1396', '1', '3'), {'path': '/x.mkv', 'source': 'local'})   # each title keeps its own entry
        self.clock.now += pf.COPY_FRESH + 1
        self.assertIsNone(pf.saved_copy(self.store, 'tv', '1396', '1', '4'))


class WithoutTheImdbNumber(unittest.TestCase):
    """Sir 2026-12-26 (round 10): a list made without the IMDb number missed several sites and was then reused for two days."""
    def setUp(self):
        self.clock = Clock()
        self.store = pf.Store(tempfile.mkdtemp(), self.clock)

    def test_it_is_not_searched_ahead_or_saved(self):
        asked = []

        def search(request, cancel=None, timeout=0):
            asked.append(1)
            return 'ok', [row('a', '1080p', 2, 5)], {}
        self.assertFalse(pf.prefetch(EP, self.store, lambda v: {'media_type': 'episode', 'title': 'x', 'imdb': None}, search, [], lambda: False))
        self.assertEqual((asked, self.store.entry(pf.key_of(EP)).get('found')), ([], None))

    def test_one_saved_like_that_before_is_not_used(self):
        self.store.merge(pf.key_of(EP), state='done', time=self.clock.now, found=[row('a', '1080p', 2, 5)])
        self.assertIsNone(pf.take(EP, self.store, log=lambda t: None))


class TwoDays(unittest.TestCase):
    def test_a_list_lives_two_days_per_title_and_an_old_one_is_unchecked(self):
        import tempfile
        clock = type('C', (), {'now': 1000.0})()
        store = pf.Store(tempfile.mkdtemp(), clock=lambda: clock.now)
        K1, K2 = pf.key_of({'type': 'movie', 'tmdb': '1'}), pf.key_of({'type': 'movie', 'tmdb': '2'})
        rows = [dict(row('a', '1080p', 2, 5), cache='cached', cache_service='debrid')]
        store.merge(K1, state='done', time=clock.now, found=rows, with_imdb=True)
        store.merge(K2, state='done', time=clock.now, found=rows, with_imdb=True)
        self.assertIsNotNone(store.fresh(K1))              # a second title no longer pushes the first out
        clock.now += pf.RECHECK + 5
        self.assertIsNone(store.fresh(K1, pf.RECHECK))     # the page-entry search would run again
        taken = pf.take({'type': 'movie', 'tmdb': '1'}, store, log=lambda t: None)
        self.assertEqual(taken[0]['cache'], 'unchecked')          # but a play may still use it, with the cache answer not trusted
        clock.now += pf.KEEP
        self.assertIsNone(store.fresh(K1))


class OldList(unittest.TestCase):
    """A list from another build is never played from; one older than ten minutes only with a single source that was stored."""
    def setUp(self):
        import pack_rule
        for target in (mock.patch.object(pack_rule, 'phone', lambda: True),):
            target.start()
            self.addCleanup(target.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder, self.clock, self.key = tmp.name, Clock(), pf.key_of(EP)
        self.store = pf.Store(tmp.name, self.clock, build='2')
        exp = source_match.expected('episode', ['Breaking Bad'], season=1, episode=3)
        self.request = provider_fallback.request_from_expected(exp, 'stream')

    single = staticmethod(lambda h, cache: dict(row(h, '1080p', 2, 5), cache=cache))
    pack = staticmethod(lambda h, cache, **more: dict(film_row(h, '1080p', 40, 5, name='Breaking.Bad.S01.%s'), cache=cache, **more))

    def take(self, **kw):
        return pf.take(EP, self.store, request=self.request, **dict({'sleep': lambda s: self.fail('waited')}, **kw))

    def test_another_builds_list_is_not_used_and_its_links_and_copy_stay(self):
        links = {'x': {'url': 'https://h/v', 'time': self.clock()}}
        pf.Store(self.folder, self.clock, build='1').merge(self.key, state='done', time=self.clock(), found=[self.single('a', 'cached')], with_imdb=True, links=links, copy={}, copy_time=self.clock())
        self.assertIsNone(self.take())
        self.assertIsNone(self.store.fresh(self.key, pf.RECHECK))      # the page searches again
        self.store.begin(self.key)
        self.assertEqual((self.store.entry(self.key)['links'], self.store.copy(self.key)), (links, {}))
        self.store.save(self.key, [self.single('b', 'cached')])
        self.assertEqual(len(self.take()), 1)
        entries = self.store._all()
        del entries[self.key]['build']      # as builds up to 1385 wrote it
        self.store._write(entries)
        self.assertIsNone(self.take())

    def test_an_old_list_with_a_stored_single_is_used_at_once_also_during_a_refresh(self):
        self.store.save(self.key, [self.pack('a', 'cached'), self.single('b', 'cached')])
        self.clock.now += pf.RECHECK + 1
        self.assertEqual(len(self.take()), 2)
        self.store.begin(self.key)
        self.assertEqual(len(self.take()), 2)

    def test_an_old_list_of_packs_or_unstored_rows_waits_for_the_refresh(self):
        for rows in ([self.pack('a', 'cached')], [self.pack('a', 'cached', file=True)], [self.pack('a', 'cached'), self.single('b', 'uncached')], [self.single('b', 'unknown')]):
            with self.subTest([r['name'] for r in rows]):
                self.store.save(self.key, rows)
                self.assertEqual(len(self.take()), len(rows))      # just made: used
                self.clock.now += pf.RECHECK + 1
                self.assertIsNone(self.take())                     # no refresh running: the play searches itself
                self.store.begin(self.key)
                ticks = []

                def sleep(seconds):
                    ticks.append(1)
                    if len(ticks) == 3:
                        self.store.save(self.key, [self.single('c', 'cached')])
                self.assertEqual([r['torrent_hash'][0] for r in self.take(sleep=sleep)], ['c'])
                self.assertEqual(len(ticks), 3)

    def test_a_refresh_that_finds_nothing_or_never_ends_gives_no_list(self):
        self.store.save(self.key, [self.pack('a', 'cached')])
        self.clock.now += pf.RECHECK + 1
        self.store.begin(self.key)
        ticks = iter(range(100))
        self.assertIsNone(self.take(sleep=lambda s: None, clock=lambda: next(ticks), limit=5))
        self.assertIsNone(self.take(sleep=lambda s: self.store.drop(self.key)))

    def test_the_first_tap_after_an_update_plays_a_stored_source_of_the_new_list(self):
        """own_play.main with its own saved-list step: another build's list is there, the page's new search ends while the play waits."""
        import independent_sites
        import own_play
        import own_providers
        import test_own_pipeline_edges as te
        values = {'type': 'movie', 'tmdb': '949'}
        key, tried = pf.key_of(values), []
        film = lambda h, cache: dict(film_row(h, '1080p', 2, 5, name='Heat.1995.%s'), cache=cache, cache_service='torbox' if cache == 'cached' else '')
        pf.Store(self.folder, build='1').merge(key, state='done', time=pf.time.time() - 10627, found=[film('a', 'uncached')], with_imdb=True)
        new = pf.Store(self.folder, build='2')
        new.begin(key)
        timer = threading.Timer(0.5, lambda: new.save(key, [film('b', 'uncached'), film('c', 'cached')]))
        main = te.Main('run_main')
        deps = main.deps(resolve=lambda item, request, token, cancel=None, timeout=0: tried.append(item['torrent_hash'][0]) or 'https://x/y.mkv')
        del deps['search']
        with mock.patch.object(own_providers, 'profile_dir', lambda: self.folder), mock.patch.object(pf, 'this_build', lambda: '2'), \
                mock.patch.object(independent_sites, 'search_all', lambda *a, **k: self.fail('searched again')):
            timer.start()
            _, calls, error = main.run_main(te.Main.ARGV, deps)
        timer.join()
        self.assertIsNone(error)
        self.assertEqual((tried, calls['resolved']), (['c'], [(7, True)]))

    def test_windows_with_peers_only_keeps_its_old_list(self):
        import pack_rule
        self.store.save(self.key, [self.single('a', 'unknown')])
        self.clock.now += pf.RECHECK + 1
        with mock.patch.object(pack_rule, 'phone', lambda: False):
            self.assertEqual(len(self.take()), 1)


class Unlock(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.clock = type('C', (), {'now': 1000.0})()
        self.store = pf.Store(tempfile.mkdtemp(), clock=lambda: self.clock.now)
        self.key = pf.key_of(EP)
        self.logs = []

    def rows(self, state):
        return [dict(row('a', '1080p', 2, 5), cache=state, cache_service='debrid' if state == 'cached' else '')]

    def test_the_best_cached_source_is_unlocked_kept_and_used_by_the_play(self):
        kept, asked = [], []

        def resolve(item, request, token, cancel=None, timeout=0):
            asked.append(item['torrent_hash'][0])
            return 'https://cdn.example/v.mkv'
        rows = self.rows('cached')
        self.store.merge(self.key, state='done', time=self.clock.now, found=rows, with_imdb=True)
        url = pf.unlock_best(self.store, self.key, {}, rows, 't', resolve, lambda link: kept.append(link) or 8, lambda: False, log=self.logs.append, episode=True)
        self.assertEqual((url, asked, kept), ('https://cdn.example/v.mkv', ['a'], ['https://cdn.example/v.mkv']))
        taken = pf.take(EP, self.store, log=lambda t: None)
        self.assertEqual(taken[0]['prelink'], 'https://cdn.example/v.mkv')
        self.assertEqual(self.store.entry(self.key)['links'][next(iter(self.store.entry(self.key)['links']))]['url'], url)
        self.clock.now += pf.LINK_FRESH + 1
        self.store.merge(self.key, time=self.clock.now)
        self.assertNotIn('prelink', pf.take(EP, self.store, log=lambda t: None)[0])      # an old link is not handed over

    def test_nothing_is_unlocked_for_a_source_the_service_would_have_to_fetch(self):
        asked = []
        url = pf.unlock_best(self.store, self.key, {}, self.rows('unchecked'), 't', lambda *a, **k: asked.append(1), None, lambda: False, log=self.logs.append)
        self.assertEqual((url, asked), ('', []))
        self.assertTrue(any('not cached' in t for t in self.logs))

    def test_a_failed_unlock_is_only_logged(self):
        def boom(*a, **k):
            raise OSError('x')
        self.assertEqual(pf.unlock_best(self.store, self.key, {}, self.rows('cached'), 't', boom, None, lambda: False, log=self.logs.append), '')

    def test_the_play_uses_the_unlocked_link_without_asking_the_service(self):
        import own_pipeline as op
        item = dict(self.rows('cached')[0], prelink='https://cdn.example/p.mkv')

        def resolve(*a, **k):
            raise AssertionError('the service must not be asked')
        r = op.resolve([item], {}, 't', resolve, log=lambda t: None)
        self.assertEqual((r.kind, r.url), (op.PLAY, 'https://cdn.example/p.mkv'))


class Hint(unittest.TestCase):
    def test_the_sheet_hint_names_the_title_and_goes_stale(self):
        import json
        now = [500.0]
        text = json.dumps({'type': 'episode', 'tmdb': '2691', 'title': 'Two and a Half Men', 'season': '1', 'episode': '1', 'time': 490.0})
        got = pf.hint_values(lambda: text, now=lambda: now[0])
        self.assertEqual((got['tmdb'], got['_hint'], pf.key_of(got)), ('2691', True, 'episode:2691:1:1'))
        now[0] = 530.1
        self.assertIsNone(pf.hint_values(lambda: text, now=lambda: now[0]))
        self.assertIsNone(pf.hint_values(lambda: 'not json'))
        self.assertIsNone(pf.hint_values(lambda: ''))

    def test_a_hint_starts_the_search_at_once_without_the_scroll_wait(self):
        clock = [0.0]
        started = []
        w = pf.Watcher(lambda: {'type': 'episode', 'tmdb': '1', 'season': '1', 'episode': '2', '_hint': True}, lambda v: started.append(v) or object(), clock=lambda: clock[0])
        w.tick()                    # first sight of the title
        clock[0] += 0.5
        w.tick()
        self.assertEqual(len(started), 1)


class Reading(unittest.TestCase):
    def info(self, **labels):
        return lambda label: labels.get(label, '')

    def test_an_episode_row(self):
        info = self.info(**{'ListItem.FileNameAndPath': 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=1396&season=1&episode=3',
                            'ListItem.TVShowTitle': 'Breaking Bad', 'ListItem.IMDBNumber': 'tt0903747', 'ListItem.Year': '2008'})
        self.assertEqual(pf.focused_values(info), {'type': 'episode', 'tmdb': '1396', 'title': 'Breaking Bad', 'year': '', 'imdb': 'tt0903747', 'season': '1', 'episode': '3'})

    def test_a_movie_row_and_things_that_are_not_title_rows(self):
        movie = self.info(**{'ListItem.FileNameAndPath': 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=603',
                             'ListItem.Title': 'The Matrix', 'ListItem.Year': '1999'})
        self.assertEqual(pf.focused_values(movie)['type'], 'movie')
        self.assertIsNone(pf.focused_values(self.info()))
        self.assertIsNone(pf.focused_values(self.info(**{'ListItem.FileNameAndPath': 'plugin://plugin.video.themoviedb.helper/?info=details&tmdb_type=tv&tmdb_id=1'})))
        self.assertIsNone(pf.focused_values(self.info(**{'ListItem.FileNameAndPath': 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=1396'})))   # no episode
        self.assertIsNone(pf.focused_values(self.info(**{'ListItem.FileNameAndPath': 'smb://x/y.mkv'})))


class Watching(unittest.TestCase):
    def make(self):
        self.now = [0.0]
        self.focus = [None]
        self.events = []
        self.watcher = pf.Watcher(lambda: self.focus[0], lambda values: self.events.append(threading.Event()) or self.events[-1], clock=lambda: self.now[0], dwell=1.0)

    def tick(self, seconds=0.5, times=1):
        for _ in range(times):
            self.now[0] += seconds
            self.watcher.tick()

    def test_starts_after_the_dwell_once_and_stops_when_the_page_is_left(self):
        self.make()
        self.focus[0] = EP
        self.tick(times=2)
        self.assertEqual(len(self.events), 0)
        self.tick(times=2)
        self.assertEqual(len(self.events), 1)
        self.tick(times=6)
        self.assertEqual(len(self.events), 1)                 # the same title is not searched twice in one visit
        self.focus[0] = None
        self.tick()
        self.assertTrue(self.events[0].is_set())              # left the page: the search is told to stop
        self.focus[0] = EP
        self.tick(times=4)
        self.assertEqual(len(self.events), 2)                 # a new visit searches again

    def test_scrolling_does_not_search_every_row(self):
        self.make()
        for episode in '12345':
            self.focus[0] = dict(EP, episode=episode)
            self.tick(times=1)
        self.assertEqual(len(self.events), 0)
        self.tick(times=3)
        self.assertEqual(len(self.events), 1)

    def test_moving_to_another_row_stops_the_running_search(self):
        self.make()
        self.focus[0] = EP
        self.tick(times=4)
        self.focus[0] = dict(EP, episode='4')
        self.tick()
        self.assertTrue(self.events[0].is_set())


class EarlyCheck(unittest.TestCase):
    def test_rows_checked_early_are_kept_and_only_the_rest_asked_again(self):
        asked = []

        class Count(Service):
            def make(self):
                api = Service.make(self)
                inner = api.client.cached
                api.client.cached = lambda hashes: asked.append(sorted(hashes)) or inner(hashes)
                return api
        pool = [Count('torbox', cached={'a' * 40, 'c' * 40})]
        a, b, c = row('a', '1080p', 2, 5), row('b', '1080p', 2, 5), row('c', '1080p', 2, 5)
        early = p.EarlyCheck(pool, None, p.Refusals())
        early.start([a, b])
        got = early.finish([a, b, c])
        self.assertEqual([r['cache'] for r in got], [p.CACHED, p.UNCACHED, p.CACHED])
        self.assertEqual(asked, [['a' * 40, 'b' * 40], ['c' * 40]])

    def test_without_an_early_start_it_is_one_check(self):
        rows = [row('a', '1080p', 2, 5)]
        early = p.EarlyCheck([Service('torbox', cached={'a' * 40})], None, p.Refusals())
        self.assertEqual(early.finish(rows)[0]['cache'], p.CACHED)


class PlayUsesTheSavedList(unittest.TestCase):
    def test_run_skips_find_and_check_when_a_saved_list_is_given(self):
        rows = [row('a', '1080p', 2, 5)]
        rows[0]['cache'] = p.CACHED
        calls = []
        result = p.run({'media_type': 'movie'}, lambda *a, **k: calls.append('search') or ('ok', [], {}), [Service('torbox', cached=set())], 'tok',
                       lambda item, request, token, cancel=None, timeout=0: 'https://link', saved=rows, log=lambda t: None)
        self.assertEqual(calls, [])
        self.assertEqual(result.kind, p.PLAY)

    def test_run_uses_the_early_check_only_for_a_search_that_supports_it(self):
        rows = [row('a', '1080p', 2, 5)]
        plain = lambda request, cancel=None, timeout=0: ('ok', list(rows), {})
        result = p.run({'media_type': 'movie'}, plain, [Service('torbox', cached={'a' * 40})], 'tok', lambda *a, **k: 'https://link', log=lambda t: None)
        self.assertEqual(result.kind, p.PLAY)

        def early_search(request, cancel=None, timeout=0, on_early=None):
            on_early(list(rows))
            return 'ok', list(rows), {}
        early_search.takes_early = True
        result = p.run({'media_type': 'movie'}, early_search, [Service('torbox', cached={'a' * 40})], 'tok', lambda *a, **k: 'https://link', log=lambda t: None)
        self.assertEqual((result.kind, rows[0]['cache']), (p.PLAY, p.CACHED))


if __name__ == '__main__':
    unittest.main()
