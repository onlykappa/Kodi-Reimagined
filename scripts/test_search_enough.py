"""Phone and Windows search stopping rules and saved incomplete searches. Fake sites and clock only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import independent_sites as s
import source_contract as c
import own_pipeline as p
import own_prefetch as pf
from test_own_pipeline import row as film_row

EP = {'media_type': 'episode', 'title': 'Example Show', 'show_title': 'Example Show',
      'season': 2, 'episode': 48, 'year': 2020, 'imdb': 'tt7654321', 'profile': {}}
VALUES = {'type': 'episode', 'title': 'Example Show', 'tmdb': '123', 'season': '2', 'episode': '48'}


def row(*args):
    return film_row(*args, name='Example.Show.S02E48.%s')


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def candidate(number, peers, name='Example.Show.S02E48.1080p.WEB'):
    return {'name': name, 'torrent_hash': '%040x' % number, 'seeders': peers, 'size': 1e9}


def weak():
    return [candidate(n, peers) for n, peers in enumerate((1, 0, 1, 2, 3, 1, 2), 1)]


class Site:
    def __init__(self, name, at, rows):
        self.name, self.at, self.rows = name, at, rows

    def applies(self, request):
        return True


class Schedule:
    """Each submitted site answers at its appointed time. No threads, sleeping or network."""
    def __init__(self, clock):
        self.clock = clock
        self.jobs = {}
        self.asked = []
        self.stops = []
        self.reads = []
        self.closed = False

    def submit(self, fn, adapter, request, fetch, deadline, clock, cancel):
        job = Future()
        self.jobs[job] = adapter
        self.asked.append(adapter.name)
        self.stops.append(cancel)
        self.reads.append(fetch)
        return job

    def wait(self, jobs, timeout, return_when):
        self.clock.now = min(self.clock.now + timeout, min(self.jobs[j].at for j in jobs))
        done = {j for j in jobs if self.jobs[j].at <= self.clock.now}
        for job in done:
            job.set_result(self.jobs[job].rows)
        return done, jobs - done

    def shutdown(self, wait=True, cancel_futures=False):
        self.closed = True


def absorb(job, adapter, request, report, found, waits):
    # The fixtures represent the rows already accepted by the identity filter.
    rows = job.result()
    report[adapter.name] = c.OK if rows else c.EMPTY
    found.extend(dict(item, site=adapter.name) for item in rows)


class Search(unittest.TestCase):
    def search(self, platform, sites, timeout=20, cancel_at=None):
        clock = Clock()
        pool = Schedule(clock)
        early, requests = [], []
        cancel = (lambda: clock() >= cancel_at) if cancel_at is not None else None
        gate = SimpleNamespace(ok=lambda: True)

        def fetch(url, seconds):
            requests.append(url)
            raise AssertionError('no network')

        def first(rows):
            early.append((clock(), [r['torrent_hash'] for r in rows]))

        modules = {'stream_providers': SimpleNamespace(off_keys=lambda: ()),
                   'provider_recovery': SimpleNamespace(default=lambda: SimpleNamespace(event=lambda *a, **k: None))}
        with patch.object(s, 'os', SimpleNamespace(name=platform)), \
                patch.object(s, 'SIMPLE', tuple(sites)), \
                patch.object(s, 'ThreadPoolExecutor', return_value=pool), \
                patch.object(s, 'wait', pool.wait), \
                patch.object(s, 'absorb', absorb), \
                patch.dict(sys.modules, modules):
            outcome, found, report = s._search_all(EP, gate, fetch, cancel, timeout, clock, ('1337x',), None, first)

        self.assertCountEqual(pool.asked, [a.name for a in sites])
        self.assertEqual(len(pool.asked), len(set(pool.asked)))
        self.assertTrue(pool.closed)
        self.assertTrue(all(job.done() for job in pool.jobs))
        self.assertTrue(all(stop() for stop in pool.stops))
        for read in pool.reads:
            with self.assertRaises(c.Outcome):
                read('https://fixture.invalid/', 1)
        self.assertEqual(requests, [])
        return clock(), outcome, found, report, early

    def case(self):
        rows = weak()
        sites = [Site('zilean', 6.0, rows[:1]), Site('early', 6.0, rows[1:])]
        sites += [Site('empty%d' % n, 1.0, []) for n in range(14)]
        sites += [Site('late', 8.0, [candidate(8, 25)])]
        sites += [Site('slow%d' % n, 10.0, []) for n in range(15)]
        return sites

    def test_phone_keeps_listening_and_takes_the_late_row(self):
        elapsed, outcome, found, report, early = self.search('posix', self.case())
        self.assertEqual((elapsed, outcome, len(found)), (10.0, c.OK, 8))
        self.assertEqual(found[0]['torrent_hash'], candidate(8, 25)['torrent_hash'])
        self.assertEqual(report['late'], c.OK)
        self.assertNotIn('pending', report.values())
        self.assertEqual(len(report), 32)
        self.assertEqual(len(early), 1)
        self.assertEqual((early[0][0], len(early[0][1])), (6.0, 7))
        self.assertNotIn(found[0]['torrent_hash'], early[0][1])

    def test_windows_still_finishes_at_six_and_a_half_seconds(self):
        elapsed, outcome, found, report, early = self.search('nt', self.case())
        self.assertEqual((elapsed, outcome, len(found)), (6.5, c.OK, 7))
        self.assertEqual(len(report), 32)
        self.assertEqual(list(report.values()).count('pending'), 16)
        self.assertEqual(report['late'], 'pending')
        self.assertEqual(len(early), 1)
        self.assertEqual((early[0][0], len(early[0][1])), (6.0, 7))

    def test_good_list_ends_after_the_same_grace_on_both_platforms(self):
        for platform in ('posix', 'nt'):
            with self.subTest(platform=platform):
                sites = [Site('fast', 1, [candidate(n, 5) for n in range(1, 6)]),
                         Site('slow', 15, [])]
                elapsed, outcome, found, report, early = self.search(platform, sites)
                self.assertEqual((elapsed, outcome, len(found)), (1.5, c.OK, 5))
                self.assertEqual(report['slow'], 'pending')
                self.assertEqual(len(early), 1)
                self.assertEqual(early[0][0], 1)

    def test_phone_stops_when_the_late_answer_makes_three_strong(self):
        sites = [Site('weak', 1, weak()), Site('late', 8, [candidate(n, 10) for n in (8, 9, 10)]),
                 Site('slow', 15, [])]
        elapsed, outcome, found, report, early = self.search('posix', sites)
        self.assertEqual((elapsed, outcome, len(found)), (8, c.OK, 10))
        self.assertEqual(report['slow'], 'pending')
        self.assertEqual(len(early), 1)

    def test_cache_index_counts_but_a_single_cached_release_is_insufficient(self):
        sites = [Site('zilean', 1, [candidate(1, 1)]),
                 Site('fast', 1, [candidate(2, 5), candidate(3, 5), candidate(4, 1), candidate(5, 1)]),
                 Site('slow', 15, [])]
        elapsed, outcome, found, report, early = self.search('posix', sites)
        self.assertEqual(elapsed, 1.5)
        self.assertEqual(report['slow'], 'pending')

    def test_phone_does_not_count_duplicate_hashes_or_whole_seasons_as_strong(self):
        pack = 'Example.Show.S02.COMPLETE.1080p'
        rows = [candidate(1, 20), candidate(1, 30), candidate(1, 40),
                candidate(2, 50, pack), candidate(3, 60, pack)]
        sites = [Site('fast', 1, rows), Site('last', 9, [])]
        elapsed, outcome, found, report, early = self.search('posix', sites)
        self.assertEqual((elapsed, outcome, len(found)), (9, c.OK, 3))
        self.assertEqual(report['last'], c.EMPTY)
        self.assertEqual(len(early), 1)

    def test_all_answered_ends_at_once_even_before_grace(self):
        for platform in ('posix', 'nt'):
            with self.subTest(platform=platform):
                elapsed, outcome, found, report, early = self.search(
                    platform, [Site('first', 1, weak()), Site('last', 1.125, [])])
                self.assertEqual((elapsed, outcome, len(found)), (1.125, c.OK, 7))
                self.assertEqual(report, {'first': c.OK, 'last': c.EMPTY})

    def test_existing_deadline_holds_and_late_sites_are_timeouts(self):
        sites = [Site('first', 1, weak()), Site('late', 30, [candidate(8, 50)])]
        elapsed, outcome, found, report, early = self.search('posix', sites, timeout=9.125)
        self.assertEqual((elapsed, outcome, len(found)), (9.125, c.OK, 7))
        self.assertEqual(report['late'], c.TIMEOUT)
        self.assertEqual(len(early), 1)

    def test_phone_ends_at_twelve_seconds_with_anything_at_all(self):
        for rows in ([candidate(1, 1)], weak()):
            with self.subTest(rows=len(rows)):
                sites = [Site('first', 3, rows), Site('late', 18, [candidate(8, 50)])]
                elapsed, outcome, found, report, early = self.search('posix', sites, timeout=25)
                self.assertEqual((elapsed, outcome, len(found)), (12, c.OK, len(rows)))
                self.assertEqual(report['late'], 'pending')
        self.assertLess(s.PHONE_PATIENT, pf.take.__defaults__[3])      # shorter than a play waits for the page's search

    def test_phone_with_nothing_yet_takes_the_first_answer_after_twelve_seconds(self):
        sites = [Site('empty', 1, []), Site('late', 14, [candidate(8, 1)]), Site('never', 30, [])]
        elapsed, outcome, found, report, early = self.search('posix', sites, timeout=25)
        self.assertEqual((elapsed, len(found)), (14, 1))

    def test_a_search_that_had_enough_is_not_incomplete(self):
        strong = [candidate(n, 10) for n in (1, 2, 3)]
        self.assertFalse(self.marked('posix', strong, 'pending'))
        self.assertTrue(self.marked('posix', weak(), 'pending'))
        self.assertTrue(self.marked('posix', weak(), c.TIMEOUT))
        self.assertFalse(self.marked('posix', weak(), c.EMPTY))
        self.assertFalse(self.marked('nt', weak(), 'pending'))

    def marked(self, platform, rows, late):
        with patch.object(s, 'os', SimpleNamespace(name=platform)):
            return s.incomplete({'fast': c.OK, 'late': late}, rows, EP)

    def test_cancel_drops_rows_and_stops_waiting(self):
        for platform in ('posix', 'nt'):
            with self.subTest(platform=platform):
                sites = [Site('first', 1, weak()), Site('late', 15, [candidate(8, 50)])]
                elapsed, outcome, found, report, early = self.search(platform, sites, cancel_at=2.0)
                self.assertEqual((outcome, found), (c.CANCELED, []))
                self.assertGreaterEqual(elapsed, 2.0)
                self.assertLessEqual(elapsed, 2.051)
                self.assertEqual(len(early), 1)

    def test_cancel_before_search_asks_nobody(self):
        for platform in ('posix', 'nt'):
            with self.subTest(platform=platform), patch.object(s, 'os', SimpleNamespace(name=platform)), \
                    patch.object(s, 'ThreadPoolExecutor') as pool:
                self.assertEqual(s.search_all(EP, fetch=lambda *a: self.fail('fetch'), cancel=lambda: True),
                                 (c.CANCELED, [], {}))
                pool.assert_not_called()


class Saved(unittest.TestCase):
    def setUp(self):
        platform = patch.object(s, 'os', SimpleNamespace(name='posix'))
        platform.start()
        self.addCleanup(platform.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock = Clock()
        self.clock.now = 1000
        self.store = pf.Store(self.tmp.name, self.clock)
        self.key = pf.key_of(VALUES)
        self.rows = [dict(row('a', '1080p', 2, 5), cache=p.CACHED)]
        self.calls = []

    def save(self, report):
        def search(request, cancel=None, timeout=0):
            self.calls.append(1)
            return c.OK, list(self.rows), report
        with patch.dict(sys.modules, {'swarm_scan': SimpleNamespace(scan=lambda rows: self.fail('tracker scan'))}):
            return pf.prefetch(VALUES, self.store, lambda v: dict(EP), search, [], lambda: False)

    def test_pending_and_timeout_are_saved_incomplete_and_searched_again(self):
        for late in ('pending', c.TIMEOUT):
            with self.subTest(late=late):
                self.store.merge(self.key, state=None, time=None, found=None)
                self.calls.clear()
                self.assertTrue(self.save({'fast': c.OK, 'late': late}))
                saved = json.loads(Path(self.store.path()).read_text(encoding='utf-8'))['entries'][self.key]
                self.assertTrue(saved['incomplete'])
                self.assertEqual(saved['state'], 'done')
                self.assertEqual(len(saved['found']), 1)
                self.assertIsNone(self.store.fresh(self.key))
                self.assertIsNone(self.store.fresh(self.key, pf.RECHECK))
                self.assertIsNone(pf.take(VALUES, self.store))
                self.assertTrue(self.save({'fast': c.OK, 'late': c.EMPTY}))
                self.assertEqual(len(self.calls), 2)
                self.assertNotIn('incomplete', self.store.entry(self.key))
                self.assertIsNotNone(pf.take(VALUES, self.store))
                self.assertFalse(self.save({'fast': c.OK}))
                self.assertEqual(len(self.calls), 2)

    def test_only_a_play_already_waiting_can_take_the_incomplete_answer(self):
        self.store.merge(self.key, state='running', time=self.clock())

        def finish(seconds):
            self.clock.now += seconds
            self.store.merge(self.key, state='done', time=self.clock(), found=self.rows,
                             with_imdb=True, incomplete=True)

        got = pf.take(VALUES, self.store, sleep=finish, clock=self.clock)
        self.assertEqual(len(got), 1)
        self.assertIsNone(pf.take(VALUES, self.store))
        self.assertIsNone(self.store.fresh(self.key))

    def test_an_older_complete_list_is_used_during_and_after_a_poor_refresh(self):
        self.assertTrue(self.save({'fast': c.OK}))
        began = self.clock()
        self.clock.now += pf.RECHECK + 5
        full, seen = self.rows, []

        def search(rows, report):
            def ask(request, cancel=None, timeout=0):
                self.assertTrue(self.store.running(self.key))
                seen.append(pf.take(VALUES, self.store, sleep=lambda n: self.fail('waited')))
                return c.OK, rows, report
            return ask
        for rows, report in (([], {'fast': c.EMPTY}), ([dict(row('b', '720p', 1, 1))], {'late': 'pending'})):
            with patch.dict(sys.modules, {'swarm_scan': SimpleNamespace(scan=lambda rows: None)}):
                pf.prefetch(VALUES, self.store, lambda v: dict(EP), search(rows, report), [], lambda: False)
            entry = self.store.entry(self.key)
            self.assertEqual((entry['time'], entry['found']), (began, full))
            self.assertFalse(self.store.running(self.key))
        self.assertEqual([len(x) for x in seen], [1, 1])
        self.assertEqual(seen[0][0]['cache'], p.UNCHECKED)
        self.assertTrue(self.save({'fast': c.OK}))
        self.assertEqual(self.store.entry(self.key)['time'], self.clock())

    def test_a_direct_play_passes_the_missing_sites_on(self):
        import own_play
        for late, marked in (('pending', True), (c.EMPTY, False)):
            self.store.merge(self.key, state=None, time=None, found=None)
            search = lambda request, cancel=None, timeout=0: (c.OK, [dict(row('a', '1080p', 2, 1))], {'fast': c.OK, 'late': late})
            service = SimpleNamespace(name='torbox', label='TorBox', make=lambda: SimpleNamespace(cached=lambda hashes: {h: True for h in hashes}))
            with patch.object(own_play, 'profile_dir', lambda: self.tmp.name), patch.object(pf.time, 'time', self.clock):
                p.run(dict(EP), search, [service], 't', lambda *a, **k: 'https://h/v', keep=own_play.keeper(VALUES),
                      refused=p.Refusals(self.tmp.name), log=lambda text: None)
            entry = json.loads(Path(self.store.path()).read_text(encoding='utf-8'))['entries'][self.key]
            self.assertEqual(bool(entry.get('incomplete')), marked)

    def test_short_expiry_removes_the_list_and_preserves_the_copy(self):
        self.store.merge(self.key, copy={'path': '/example.mkv'}, copy_time=self.clock())
        self.assertTrue(self.save({'fast': c.OK, 'late': 'pending'}))
        self.clock.now += pf.PARTIAL + 1
        self.assertLess(pf.PARTIAL, pf.RECHECK)
        self.assertIsNone(self.store.fresh(self.key, allow_incomplete=True))
        self.assertNotIn('found', self.store.entry(self.key))
        self.assertEqual(self.store.copy(self.key), {'path': '/example.mkv'})
        self.store.merge('another', state='running', time=self.clock())
        saved = json.loads(Path(self.store.path()).read_text(encoding='utf-8'))['entries'][self.key]
        self.assertNotIn('found', saved)
        self.assertNotIn('incomplete', saved)
        self.assertEqual(saved['copy'], {'path': '/example.mkv'})

    def test_old_files_open_but_their_list_has_no_build_and_is_not_used(self):
        path = Path(self.store.path())
        path.parent.mkdir(parents=True, exist_ok=True)
        old = {'state': 'done', 'time': self.clock(), 'found': self.rows, 'with_imdb': True}
        for data in (dict(old, key=self.key), {'entries': {self.key: old}}):
            with self.subTest(single='key' in data):
                path.write_text(json.dumps(data), encoding='utf-8')
                self.assertEqual(self.store.entry(self.key)['found'], self.rows)
                self.assertIsNone(pf.take(VALUES, self.store))
        self.store.save(self.key, self.rows)
        self.assertEqual(len(pf.take(VALUES, self.store)), 1)
        self.clock.now += pf.RECHECK + 1
        self.assertEqual(pf.take(VALUES, self.store)[0]['cache'], p.UNCHECKED)
        self.clock.now += pf.KEEP
        self.assertIsNone(pf.take(VALUES, self.store))

    def test_old_file_without_imdb_is_still_rejected(self):
        self.store.merge(self.key, state='done', time=self.clock(), found=self.rows)
        self.assertIsNone(pf.take(VALUES, self.store))


if __name__ == '__main__':
    unittest.main()
