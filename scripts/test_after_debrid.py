"""The hosted files AFTER debrid (board settings-19, Sir 2026-12-25): with a debrid service on, the hosted scan starts only once debrid has really ended with nothing; debrid that
delivers causes no request to those sites; a cancel never starts it; the retry values `no_hosted` and `tried` do what they say; a clean "nothing" is remembered 10 minutes, in memory only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import time
import types
import unittest
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, HERE)
import test_own_pipeline_edges as te  # noqa: E402
from test_own_pipeline import Service, row  # noqa: E402
import hosted_sources as hs  # noqa: E402
import free_http as fh  # noqa: E402

FOUND = {'url': 'https://files.example/film.mp4', 'headers': {}, 'size': 3 << 30, 'type': 'video/mp4', 'quality': '720p', 'name': 'x', 'site': 'archive', 'subtitles': []}


import p2p_ask  # noqa: E402
p2p_ask.asking = lambda profile=None: False      # these plays are past the P2P question (board p2p-ask-01); test_p2p_ask.py covers it


class Scan(object):
    def __init__(self, found=None, cancel=None):
        self.found, self.cancel, self.stopped = found, cancel, False

    def wait(self, hold):
        return None if (self.cancel and self.cancel()) else self.found

    def stop(self):
        self.stopped = True


class AfterDebrid(unittest.TestCase):
    def run_app(self, rows=None, found=None, cancel=None, extra='', pool=None, p2p_on=None, windows=None):
        order = []

        def search(request, cancel=None, timeout=0, on_early=None):
            order.append('search')
            return ('ok', rows, {}) if rows else ('ok', [], {})

        def hosted(request, cancel=None, log=None):
            order.append('hosted')
            return Scan(found, cancel=lambda: bool(cancel and cancel()))
        more = {'pool': [Service('torbox', cached={'a' * 40})] if pool is None else pool, 'search': search, 'hosted': hosted,
                'peers': lambda *a, **k: order.append('peers'), 'fallback': lambda v: order.append('fallback')}
        if cancel is not None:
            more['cancel'] = cancel
        if windows is not None:
            more['windows'] = windows
        main = te.Main('run_main')
        argv = list(te.Main.ARGV)
        argv[2] = argv[2] + extra
        hs.forget_memory()
        if p2p_on is None:
            result, calls, error = main.run_main(argv, main.deps(**more))
        else:
            switch = types.ModuleType('p2p_switch')
            switch.path = lambda profile=None: ''
            switch.on = lambda profile=None: p2p_on
            switch.peers = lambda profile=None: False      # the module's own answer where no switch file exists (path ''): no quality card question in these tests
            with mock.patch.dict(sys.modules, {'p2p_switch': switch}):
                result, calls, error = main.run_main(argv, main.deps(**more))
        self.assertIsNone(error)
        return order, calls, result

    def test_debrid_that_delivers_causes_no_request_to_the_hosted_sites(self):
        order, calls, _ = self.run_app(rows=[row('a', '1080p', 2, 5)], found=FOUND)
        self.assertNotIn('hosted', order)
        self.assertEqual(calls['resolved'][0], (7, True))

    def test_debrid_with_nothing_then_asks_the_hosted_files_and_plays_one(self):
        order, calls, _ = self.run_app(rows=None, found=FOUND)
        self.assertEqual(order[:2], ['search', 'hosted'], 'never before debrid has ended')
        self.assertEqual(calls['resolved'][0], (7, True))

    def test_debrid_with_nothing_and_no_hosted_file_asks_them_once_and_ends_as_before(self):
        order, calls, result = self.run_app(rows=None, found=None)
        self.assertEqual(order.count('hosted'), 1)
        self.assertFalse(calls['resolved'] and calls['resolved'][0][1])

    def test_a_cancel_never_starts_the_hosted_scan(self):
        order, calls, _ = self.run_app(rows=None, found=FOUND, cancel=lambda: True)
        self.assertNotIn('hosted', order)
        self.assertEqual(calls['notes'], [])

    def test_the_retry_value_no_hosted_skips_the_scan_whatever_the_reason(self):
        order, calls, _ = self.run_app(rows=None, found=FOUND, extra='&no_hosted=1')
        self.assertNotIn('hosted', order)

    def test_when_every_service_on_was_already_tried_it_ends_as_nothing_found_not_as_nobody_signed_in(self):
        order, calls, _ = self.run_app(rows=[row('a', '1080p', 2, 5)], found=None, extra='&tried=torbox')
        self.assertNotIn('search', order, 'no service left: nothing to ask')
        self.assertNotIn('peers', order, 'never the peers route on the strength of "no service"')
        self.assertEqual(order.count('hosted'), 1, 'debrid had nothing, so the hosted files are still asked once')
        self.assertFalse(calls['resolved'] and calls['resolved'][0][1])

    def test_every_service_tried_and_a_hosted_file_found_plays_it(self):
        order, calls, _ = self.run_app(rows=None, found=FOUND, extra='&tried=torbox')
        self.assertEqual(order, ['hosted'])
        self.assertEqual(calls['resolved'][0], (7, True))

    def test_every_service_tried_with_no_hosted_asked_ends_with_nothing_and_no_scan(self):
        order, calls, _ = self.run_app(rows=None, found=FOUND, extra='&tried=torbox&no_hosted=1')
        self.assertEqual([x for x in order if x in ('hosted', 'search', 'peers')], [])

    def test_no_hosted_with_debrid_off_and_p2p_on_skips_the_scan_and_goes_to_the_peers_route(self):
        order, calls, _ = self.run_app(rows=[row('a', '1080p', 2, 5)], found=FOUND, pool=[], p2p_on=True, extra='&no_hosted=1')
        self.assertNotIn('hosted', order, 'zero scan calls')
        self.assertEqual(order[:2], ['search', 'peers'])

    def test_no_hosted_with_debrid_off_and_p2p_off_ends_as_nothing_found_and_never_searches_torrents(self):
        order, calls, _ = self.run_app(rows=[row('a', '1080p', 2, 5)], found=FOUND, pool=[], p2p_on=False, extra='&no_hosted=1')
        self.assertEqual([x for x in order if x in ('hosted', 'search', 'peers', 'fallback')], [], 'no scan, no torrent search, no peers, no source sheet')
        self.assertTrue(calls['notes'] and 'No source' in calls['notes'][0], calls['notes'])

    def test_without_no_hosted_the_same_two_cases_still_scan_first(self):
        order, _, _ = self.run_app(rows=[row('a', '1080p', 2, 5)], found=None, pool=[], p2p_on=True)
        self.assertEqual(order[:3], ['hosted', 'search', 'peers'])
        order, _, _ = self.run_app(rows=None, found=None, pool=[], p2p_on=False)
        self.assertEqual(order, ['hosted'])

    def test_the_phone_follows_debrid_with_hosted_files_too(self):      # Version 1.5: the phones work like Windows (board mobile-02)
        order, calls, _ = self.run_app(rows=None, found=FOUND, windows=False)
        self.assertEqual(order.count('hosted'), 1)
        order, calls, _ = self.run_app(rows=None, found=FOUND, windows=True)
        self.assertEqual(order.count('hosted'), 1)

    def test_a_remembered_nothing_skips_the_scan(self):
        with mock.patch.object(hs, 'recently_none', lambda request, who='', now=time.time: True):
            order, calls, _ = self.run_app(rows=None, found=FOUND)
        self.assertNotIn('hosted', order)

    def test_the_stopped_by_hand_p2p_state_unknown_closes_the_late_entry(self):
        broken = types.ModuleType('p2p_switch')
        broken.path = lambda profile=None: (_ for _ in ()).throw(OSError('x'))
        broken.on = lambda profile=None: False
        with mock.patch.dict(sys.modules, {'p2p_switch': broken}):
            order, calls, _ = self.run_app(rows=None, found=FOUND)
        self.assertNotIn('hosted', order)

    def test_without_a_service_the_usual_free_route_is_unchanged(self):
        order, calls, _ = self.run_app(rows=None, found=FOUND, pool=[])
        self.assertEqual(order[0], 'hosted')
        self.assertNotIn('search', order)

    def test_every_ending_that_counts_and_the_ones_that_do_not(self):
        import own_play
        import own_pipeline as op
        for why in ('no_sources', 'only_uncached', 'slow_fetch', 'service_refused', 'vpn_blocked', 'search_error', 'tries=3', 'tries=0'):
            kind = op.NO_SERVICE if why in ('slow_fetch', 'service_refused', 'vpn_blocked') else (op.NONE if why in ('no_sources', 'only_uncached') else op.FAILED)
            self.assertTrue(own_play.debrid_ended(op.Result(kind, why=why)), why)
        for result in (op.Result(op.PLAY), op.Result(op.CANCELED, why='cancel'), op.Result(op.FAILED, why='error'), op.Result(op.NONE, why='no_peers')):
            self.assertFalse(own_play.debrid_ended(result), result.kind + result.why)


class Memory(unittest.TestCase):
    REQ = {'media_type': 'movie', 'title': 'Big Film', 'year': 2023, 'tmdb': '55'}

    def setUp(self):
        hs.forget_memory()

    def test_remembered_ten_minutes_under_the_same_accounts_only(self):
        hs.note_none(self.REQ, 'torbox|off', now=lambda: 1000.0)
        self.assertTrue(hs.recently_none(self.REQ, 'torbox|off', now=lambda: 1000.0 + 599))
        self.assertFalse(hs.recently_none(self.REQ, 'torbox|on', now=lambda: 1000.0 + 5), 'P2P switched: void')
        self.assertFalse(hs.recently_none(self.REQ, 'alldebrid|off', now=lambda: 1000.0 + 5), 'other accounts: void')
        self.assertFalse(hs.recently_none(self.REQ, 'torbox|off', now=lambda: 1000.0 + 601))

    def test_an_episode_is_its_own_title(self):
        a = dict(self.REQ, media_type='episode', season=1, episode=1)
        hs.note_none(a, 'x')
        self.assertTrue(hs.recently_none(a, 'x'))
        self.assertFalse(hs.recently_none(dict(a, episode=2), 'x'))

    def run_scan(self, fetch, cancel=None, seconds=35):
        class Gate(object):
            pass
        with mock.patch.object(fh, 'check', lambda profile=None, has_debrid=None: (fh.OK, '')):
            s = hs.Scan(self.REQ, fetch=fetch, cancel=cancel, log=lambda t: None, has_debrid=False, seconds=seconds, memory='who')
            s._thread.join(20)
        return s

    def test_a_clean_nothing_is_stored_and_trouble_is_not(self):
        def empty(url, **kw):
            return {'status': 200, 'headers': {}, 'body': b'[]', 'url': url}
        with mock.patch.object(hs, 'wanted', lambda r: None):
            s = self.run_scan(empty)
        self.assertFalse(hs.recently_none(self.REQ, 'who'), 'a scan that was not even asked is not a found-nothing')
        outcome = {}
        with mock.patch.object(fh, 'check', lambda profile=None, has_debrid=None: (fh.OK, '')), mock.patch.object(hs, 'scan_4khdhub', lambda *a, **k: None), \
                mock.patch.dict(sys.modules, {'archive_sources': types.SimpleNamespace(scan=lambda *a, **k: None), 'stremio_source': types.SimpleNamespace(ENDPOINTS=[], AGGREGATE=False)}):
            self.assertIsNone(hs.scan(self.REQ, fetch=empty, outcome=outcome, has_debrid=False))
        self.assertTrue(outcome['clean_none'])
        with mock.patch.object(fh, 'check', lambda profile=None, has_debrid=None: (fh.OK, '')), mock.patch.object(hs, 'scan_4khdhub', lambda *a, **k: (_ for _ in ()).throw(OSError('x'))), \
                mock.patch.dict(sys.modules, {'archive_sources': types.SimpleNamespace(scan=lambda *a, **k: None), 'stremio_source': types.SimpleNamespace(ENDPOINTS=[], AGGREGATE=False)}):
            outcome = {}
            hs.scan(self.REQ, fetch=empty, outcome=outcome, has_debrid=False)
        self.assertFalse(outcome['clean_none'], 'an error on the way: not a clean nothing')
        with mock.patch.object(fh, 'check', lambda profile=None, has_debrid=None: (fh.OK, '')), mock.patch.object(hs, 'scan_4khdhub', lambda *a, **k: None), \
                mock.patch.dict(sys.modules, {'archive_sources': types.SimpleNamespace(scan=lambda *a, **k: None), 'stremio_source': types.SimpleNamespace(ENDPOINTS=[], AGGREGATE=False)}):
            outcome = {}
            hs.scan(self.REQ, fetch=empty, outcome=outcome, has_debrid=False, cancel=lambda: True)
        self.assertFalse(outcome['clean_none'], 'a cancel: not a clean nothing')

    def test_the_late_scan_has_a_35_second_budget_and_the_entry_checks_debrid_on(self):
        self.assertEqual(hs.LATE_SCAN_SECONDS, 30)
        self.assertEqual(fh.after_debrid(None, False)[0], fh.EXCLUDED)
        self.assertEqual(fh.after_debrid(None, True)[0], fh.OK)
        started = []
        with mock.patch.object(hs, 'Scan', lambda *a, **k: started.append(k) or 'scan'):
            self.assertIsNone(hs.start(self.REQ, after_debrid=False, has_debrid=True))
            self.assertEqual(hs.start(self.REQ, after_debrid=True, memory='w'), 'scan')
        self.assertEqual((started[0]['seconds'], started[0]['memory'], started[0]['has_debrid']), (30, 'w', False))

    def test_the_memory_is_never_written_to_a_file(self):
        source = open(hs.__file__, encoding='utf-8').read()
        block = source[source.index('_NONE = {}'):source.index('def _scan(')]
        for word in ('open(', 'json.dump', 'write', 'Store'):
            self.assertNotIn(word, block)


class HardEnd(unittest.TestCase):
    """The card says "may take up to 30 seconds": on BOTH paths (no debrid, and after debrid had nothing) the wait ends at the budget whatever the scan still does, the scan is told to stop,
    a file that arrives after the end is never played, and a search cut off like that is not a clean nothing for the memory."""

    def test_the_budget_and_the_wait_are_30_seconds_on_both_paths(self):
        import own_play
        self.assertEqual((hs.SCAN_SECONDS, hs.LATE_SCAN_SECONDS), (30, 30))
        self.assertEqual((own_play.hosted_sources_wait(), own_play.late_wait()), (30.0, 30.0))

    def run_blocked(self, pool, rows=None, extra=''):
        """A real hosted_sources.Scan whose requests never answer in time; the wait is cut to 0.6 s for the test. -> (seconds the play took, what the scan saw, order, calls)."""
        import threading
        release = threading.Event()
        seen = {'cancelled': False, 'asked': 0, 'late_file': None}
        order = []

        def fetch(url, **kw):
            seen['asked'] += 1
            release.wait(3.0)      # the site answers long after the end
            return {'status': 404, 'headers': {}, 'body': '', 'final': '', 'error': ''}

        def hosted(request, cancel=None, log=None):
            order.append('hosted')
            scan = hs.Scan(request, fetch=fetch, cancel=cancel, log=lambda t: None, has_debrid=False, seconds=hs.SCAN_SECONDS, memory='who')
            real_stop = scan.stop
            scan.stop = lambda: (seen.__setitem__('cancelled', True), real_stop())[1]
            return scan

        def search(request, cancel=None, timeout=0, on_early=None):
            order.append('search')
            return ('ok', rows or [], {})
        more = {'pool': pool, 'search': search, 'hosted': hosted, 'peers': lambda *a, **k: order.append('peers'), 'fallback': lambda v: order.append('fallback')}
        main = te.Main('run_main')
        hs.forget_memory()
        argv = list(te.Main.ARGV)
        argv[2] = argv[2] + extra
        with mock.patch.object(hs, 'SCAN_SECONDS', 0.6), mock.patch.object(hs, 'LATE_SCAN_SECONDS', 0.6), mock.patch.object(fh, 'p2p_state', lambda profile=None: 'off'):
            t0 = time.monotonic()
            result, calls, error = main.run_main(argv, main.deps(**more))
            took = time.monotonic() - t0
        release.set()
        self.assertIsNone(error)
        return took, seen, order, calls

    def test_no_debrid_the_wait_ends_at_the_budget_and_the_scan_is_stopped(self):
        took, seen, order, calls = self.run_blocked(pool=[])
        self.assertLess(took, 2.5, 'ended at the budget, not when the slow site answered')
        self.assertEqual(order, ['hosted'])
        self.assertTrue(seen['cancelled'], 'the scan was told to stop')
        self.assertTrue(calls['notes'] and 'No source' in calls['notes'][0])
        self.assertFalse(calls['resolved'] and calls['resolved'][0][1])

    def test_after_debrid_the_wait_ends_at_the_budget_and_the_scan_is_stopped(self):
        took, seen, order, calls = self.run_blocked(pool=[Service('torbox', cached={'a' * 40})])
        self.assertLess(took, 2.5)
        self.assertEqual(order[:2], ['search', 'hosted'])      # (the choose-source sheet that follows is today's answer to nothing; the last-resort card replaces it at the merge)
        self.assertTrue(seen['cancelled'])
        self.assertFalse(calls['resolved'] and calls['resolved'][0][1])

    def test_a_file_that_arrives_after_the_end_is_not_played(self):
        import own_pipeline as op
        import threading
        late = threading.Event()
        scan = hs.Scan({'media_type': 'movie', 'title': 'Big Film', 'year': 2023, 'imdb': 'tt1'}, fetch=lambda *a, **k: (late.wait(3), {'status': 404, 'headers': {}, 'body': '', 'final': '', 'error': ''})[1],
                       log=lambda t: None, has_debrid=False, seconds=0.5)
        before = op.Result(op.NONE, why='no_hosted')
        with mock.patch.object(fh, 'check', lambda profile=None, has_debrid=None: (fh.OK, '')):
            result = hs.play_result(scan, before, hold=0.5)
        scan.found = dict(FOUND)      # the file turns up after the end
        late.set()
        self.assertIs(result, before, 'the answer at the end was "no hosted file"; nothing is played afterwards')
        self.assertTrue(scan._stop.is_set())

    def test_a_search_cut_off_at_the_end_is_not_remembered_as_nothing_found(self):
        hs.forget_memory()
        took, seen, order, calls = self.run_blocked(pool=[Service('torbox', cached={'a' * 40})])
        import own_play
        time.sleep(0.3)
        self.assertFalse(hs.recently_none({'media_type': 'movie', 'tmdb': '949', 'title': 'Heat', 'year': 1995}, 'x'))
        self.assertEqual(hs._NONE, {}, 'nothing stored: the search did not end by itself')

    def test_a_scan_that_skipped_a_step_for_lack_of_time_is_not_clean(self):
        ticks = iter([0.0] + [29.0] * 40)
        outcome = {}
        with mock.patch.object(fh, 'check', lambda profile=None, has_debrid=None: (fh.OK, '')), mock.patch.object(hs, 'scan_4khdhub', lambda *a, **k: None), \
                mock.patch.dict(sys.modules, {'archive_sources': types.SimpleNamespace(scan=lambda *a, **k: None), 'stremio_source': types.SimpleNamespace(ENDPOINTS=[1], AGGREGATE=False)}):
            hs.scan({'media_type': 'movie', 'title': 'Big Film', 'year': 2023}, fetch=lambda *a, **k: None, has_debrid=False, clock=lambda: next(ticks), seconds=30, outcome=outcome)
        self.assertFalse(outcome['clean_none'])


class CancelAsItFinishes(unittest.TestCase):
    """Sir's rule: nothing may start or be asked after a cancel, also when the cancel comes in the very moment the scan finishes with a file."""

    def test_wait_hands_over_nothing_when_the_cancel_came_as_the_scan_finished(self):
        state = {'cancel': False}
        scan = hs.Scan({'media_type': 'movie', 'title': 'Big Film', 'year': 2023}, fetch=lambda *a, **k: None, cancel=lambda: state['cancel'], log=lambda t: None,
                       has_debrid=False, seconds=1)
        scan._thread.join(5)
        scan.found = dict(FOUND)
        state['cancel'] = True      # pressed after the thread ended, before anybody read the file
        self.assertIsNone(scan.wait(1))
        scan.found = dict(FOUND)
        state['cancel'] = False
        self.assertEqual(scan.wait(1), FOUND)

    def test_play_result_makes_no_play_of_it(self):
        import own_pipeline as op
        state = {'cancel': False}
        scan = hs.Scan({'media_type': 'movie', 'title': 'Big Film', 'year': 2023}, fetch=lambda *a, **k: None, cancel=lambda: state['cancel'], log=lambda t: None,
                       has_debrid=False, seconds=1)
        scan._thread.join(5)
        scan.found = dict(FOUND)
        state['cancel'] = True
        before = op.Result(op.NONE, why='no_hosted')
        self.assertIs(hs.play_result(scan, before, hold=1), before)

    def test_own_play_checks_the_cancel_once_more_before_the_file_goes_to_the_player(self):
        for pool, rows in (([], None), ([Service('torbox', cached={'a' * 40})], None)):
            state = {'done': False}

            class Eager(object):      # a scan that hands over its file whatever, as a race would; the cancel comes in just as it does
                def wait(self, hold):
                    state['done'] = True
                    return FOUND

                def stop(self):
                    pass

            def hosted(request, cancel=None, log=None):
                return Eager()

            def cancel():      # false while the play is prepared, true from the moment the scan hands its file over
                return state['done']
            more = {'pool': pool, 'search': lambda request, cancel=None, timeout=0, on_early=None: ('ok', [], {}), 'hosted': hosted, 'cancel': cancel,
                    'peers': lambda *a, **k: None, 'fallback': lambda v: None}
            main = te.Main('run_main')
            hs.forget_memory()
            result, calls, error = main.run_main(te.Main.ARGV, main.deps(**more))
            self.assertIsNone(error)
            self.assertFalse(calls['resolved'] and calls['resolved'][0][1], 'nothing was handed to the player after the cancel (pool %d)' % len(pool))


if __name__ == '__main__':
    unittest.main()
