"""own_pipeline (movies, cached torrents): find -> check -> rank -> resolve, on saved fixtures. No site, no Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import own_pipeline as p  # noqa: E402

GB = 1 << 30


def row(h, quality, gb, seeders, site='a', name='Movie.2020.%s'):
    return {'provider': 'local', 'site': site, 'torrent_hash': h * 40, 'quality': quality, 'size': gb * GB, 'seeders': seeders,
            'name': name % quality, 'magnet': 'magnet:?xt=urn:btih:' + h * 40}


class Service(object):
    def __init__(self, name, cached=None, boom=False):
        self.name, self.label, self._cached, self._boom = name, name.title(), cached, boom

    def make(self):
        outer = self

        class Client(object):
            def cached(self, hashes):
                if outer._boom:
                    raise OSError('down')
                return {h: True for h in hashes if h in outer._cached}
        return type('Api', (), {'client': Client()})() if self._cached is not None else object()


class Rank(unittest.TestCase):
    def test_cached_first_then_resolution_then_size_then_seeders(self):
        a, b, c, d = row('a', '720p', 4, 50), row('b', '1080p', 2, 5), row('c', '1080p', 6, 1), row('d', '4k', 20, 90)
        for item, state in ((a, p.CACHED), (b, p.UNCHECKED), (c, p.UNCHECKED), (d, p.UNCACHED)):
            item['cache'] = state
        self.assertEqual([i['torrent_hash'][0] for i in p.rank([d, c, b, a])], ['a', 'c', 'b', 'd'])

    def test_size_is_read_in_gigabytes_not_bytes(self):
        big, small = row('a', '1080p', 3, 1), row('b', '1080p', 1.5, 9)
        big['cache'] = small['cache'] = p.CACHED
        self.assertEqual(p.rank([small, big])[0]['torrent_hash'][0], 'a')       # ISSUE-624: a bytes value must not look like 3 billion GB

    def test_audio_and_hdr_break_a_tie_before_seeders(self):
        plain, hdr = row('a', '1080p', 3, 99, name='Movie %s'), row('b', '1080p', 3, 1, name='Movie %s HDR Atmos')
        plain['cache'] = hdr['cache'] = p.CACHED
        self.assertEqual(p.rank([plain, hdr])[0]['torrent_hash'][0], 'b')


class Check(unittest.TestCase):
    def test_torbox_marks_cached_and_uncached_in_one_batch(self):
        rows = [row('a', '1080p', 2, 5), row('b', '1080p', 2, 5)]
        p.check(rows, [Service('torbox', cached={'a' * 40})], log=lambda t: None)
        self.assertEqual([r['cache'] for r in rows], [p.CACHED, p.UNCACHED])

    def test_a_service_that_cannot_answer_leaves_rows_unchecked(self):
        rows = [row('a', '1080p', 2, 5)]
        p.check(rows, [Service('debrid')], log=lambda t: None)
        self.assertEqual(rows[0]['cache'], p.UNCHECKED)

    def test_a_failed_check_is_unknown_and_logged_with_the_type_only(self):
        rows, lines = [row('a', '1080p', 2, 5)], []
        p.check(rows, [Service('torbox', cached=set(), boom=True)], log=lines.append)
        self.assertEqual(rows[0]['cache'], p.UNKNOWN)
        self.assertTrue(any('error:OSError' in t for t in lines))

    @unittest.skipUnless(__import__('os').name == 'nt', 'Windows only')
    def test_a_service_that_stalls_does_not_hold_the_check_past_the_cap(self):      # build 152 rerun: Severance waited 30 s for one slow service
        import time

        class Slow(object):
            name, label = 'slow', 'Slow'

            def make(self):
                class Client(object):
                    def cached(self, hashes):
                        time.sleep(2.0)
                        return {}
                return type('Api', (), {'client': Client()})()
        saved = p.CHECK_CAP
        p.CHECK_CAP = 1.0
        try:
            rows, lines = [row('a', '1080p', 2, 5)], []
            began = time.time()
            p.check(rows, [Slow(), Service('torbox', cached={'a' * 40})], log=lines.append)
            self.assertLess(time.time() - began, 1.8)
            self.assertTrue(any('outcome=slow' in t for t in lines))
            self.assertIn(rows[0]['cache'], (p.UNKNOWN, p.UNCHECKED))
        finally:
            p.CHECK_CAP = saved

    def test_alldebrid_then_torbox_cached_wins(self):
        rows = [row('a', '1080p', 2, 5)]
        p.check(rows, [Service('debrid'), Service('torbox', cached={'a' * 40})], log=lambda t: None)
        self.assertEqual((rows[0]['cache'], rows[0]['cache_service']), (p.CACHED, 'torbox'))


class Fit(unittest.TestCase):
    """The automatic ranking knows the connection and what opened fast on this phone (gap 3 of docs/DEPENDENCIES.md). With no fit nothing changes."""
    def cached(self, *rows):
        for r in rows:
            r['cache'] = p.CACHED
        return list(rows)

    def test_without_a_fit_the_order_is_the_old_one(self):
        big, small = self.cached(row('a', '4k', 30, 1), row('b', '1080p', 6, 9))
        self.assertEqual(p.rank([small, big])[0]['torrent_hash'][0], 'a')

    def test_a_version_too_heavy_for_the_connection_goes_after_a_lighter_one(self):
        big, small = self.cached(row('a', '4k', 30, 1), row('b', '1080p', 6, 9))
        fit = p.make_fit({'media_type': 'movie'}, limit=10.0)               # a 30 GB film over 110 min averages about 39 Mbit/s
        self.assertEqual(p.rank([big, small], fit=fit)[0]['torrent_hash'][0], 'b')
        self.assertEqual(p.heavy(big, fit), 1)
        self.assertEqual(p.heavy(small, fit), 0)

    def test_an_unknown_limit_never_calls_a_version_heavy(self):
        big, = self.cached(row('a', '4k', 30, 1))
        self.assertEqual(p.heavy(big, p.make_fit({'media_type': 'movie'}, limit=0)), 0)

    def test_a_disc_copy_is_always_heavy(self):
        disc, = self.cached(row('a', '1080p', 2, 1, name='Movie.2020.COMPLETE.UHD.BLURAY.%s'))
        self.assertEqual(p.heavy(disc, p.make_fit({'media_type': 'movie'})), 1)

    def test_a_file_that_never_opened_goes_last_and_a_fast_source_wins_a_tie(self):
        import source_speed
        a, b = self.cached(row('a', '1080p', 3, 5, site='slow', name='Movie.A.%s'), row('b', '1080p', 3, 5, site='quick', name='Movie.B.%s'))
        store = source_speed.Speed(None)
        store.ok('|quick', 2.0)
        store.ok('|slow', 20.0)
        self.assertEqual(p.rank([a, b], fit=p.make_fit({'media_type': 'movie'}, speed=store))[0]['site'], 'quick')
        store.bad(source_speed.fingerprint(b))
        self.assertEqual(p.rank([a, b], fit=p.make_fit({'media_type': 'movie'}, speed=store))[0]['site'], 'slow')

    def test_the_fit_line_says_whether_it_fits(self):
        big, small = row('a', '4k', 30, 1), row('b', '1080p', 6, 9)
        fit = p.make_fit({'media_type': 'movie'}, limit=10.0)
        self.assertTrue(p.fit_text(big, fit).startswith('Heavy, needs about 39'))
        self.assertTrue(p.fit_text(small, fit).startswith('Fits your connection, needs about 8'))
        self.assertEqual(p.fit_text(big, None), '')


class QualityPick(unittest.TestCase):
    request = {'media_type': 'movie', 'title': 'Movie', 'year': 2020}

    def run_with(self, choose, resolved, extra=()):
        rows = [row('a', '1080p', 3, 5), row('b', '720p', 1, 9), row('c', '1080p', 2, 2)] + list(extra)
        pool = [Service('torbox', cached={r['torrent_hash'] for r in rows})]
        tried = []

        def resolve_fn(item, request, token, cancel=None, timeout=0):
            tried.append(item['torrent_hash'][0])
            return 'https://x/' + item['torrent_hash'][0] if item['torrent_hash'][0] in resolved else ''
        out = p.run(self.request, lambda request, cancel=None, timeout=0: ('ok', list(rows), {'a': 'ok'}), pool, 't', resolve_fn, log=lambda t: None, choose=choose)
        return out, tried

    def test_no_choice_plays_the_best_match_by_itself(self):
        out, tried = self.run_with(None, {'a', 'b', 'c'})
        self.assertEqual((out.kind, tried, out.quality), (p.PLAY, ['a'], '1080p'))

    def test_a_chosen_quality_plays_the_best_source_at_that_quality(self):
        out, tried = self.run_with(lambda ranked: '720p', {'a', 'b', 'c'})
        self.assertEqual((out.kind, tried, out.quality, out.wanted), (p.PLAY, ['b'], '720p', '720p'))

    def test_the_next_source_at_the_same_quality_is_tried_before_another_quality(self):
        out, tried = self.run_with(lambda ranked: '1080p', {'c', 'b'})
        self.assertEqual((out.kind, tried, out.quality), (p.PLAY, ['a', 'c'], '1080p'))

    def test_another_quality_only_when_none_at_the_chosen_one_start(self):
        out, tried = self.run_with(lambda ranked: '1080p', {'b'})
        self.assertEqual((out.kind, tried, out.quality, out.wanted), (p.PLAY, ['a', 'c', 'b'], '720p', '1080p'))

    def test_a_quality_nothing_was_found_in_falls_to_best_match(self):
        out, tried = self.run_with(lambda ranked: '4k', {'a', 'b', 'c'})
        self.assertEqual((out.kind, tried[0], out.quality, out.wanted), (p.PLAY, 'a', '1080p', '4k'))

    def test_cancel_in_the_sheet_plays_nothing(self):
        out, tried = self.run_with(lambda ranked: p.CANCEL, {'a', 'b', 'c'})
        self.assertEqual((out.kind, tried), (p.CANCELED, []))

    def test_a_sheet_that_breaks_plays_the_best_match(self):
        def broken(ranked):
            raise RuntimeError('x')
        out, tried = self.run_with(broken, {'a', 'b', 'c'})
        self.assertEqual((out.kind, tried), (p.PLAY, ['a']))

    def test_buckets(self):
        self.assertEqual([p.bucket_of(q) for q in ('4k', '2160p', '1440p', '1080p', '720p', '480p', 'sd', None)], ['4k', '4k', '1080p', '1080p', '720p', 'sd', 'sd', 'sd'])


class Refused(unittest.TestCase):
    def test_a_service_that_refused_is_not_asked_again_for_a_while(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            clock = [1000.0]
            memory = p.Refusals(d, clock=lambda: clock[0])
            asked = []

            class Boom(Service):
                def make(self):
                    asked.append(1)
                    raise OSError('Problem')
            service = Boom('debrid', cached=set())
            rows = [row('a', '1080p', 2, 5)]
            p.check(rows, [service], log=lambda t: None, refused=memory)
            self.assertEqual((len(asked), rows[0]['cache']), (2, p.UNKNOWN))      # blind pass + the ask
            asked.clear()
            p.check(rows, [service], log=lambda t: None, refused=memory)
            self.assertEqual((asked, rows[0]['cache']), ([], p.UNCHECKED))
            clock[0] += p.REFUSED_SECONDS + 1
            p.check(rows, [service], log=lambda t: None, refused=memory)
            self.assertTrue(asked)

    def test_another_service_saying_not_cached_does_not_stand_for_the_refusing_one(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            memory = p.Refusals(d)
            memory.note('debrid')
            rows = [row('a', '1080p', 2, 5)]
            p.check(rows, [Service('debrid', cached=set()), Service('torbox', cached=set())], log=lambda t: None, refused=memory)
            self.assertEqual(rows[0]['cache'], p.UNCHECKED)


class AllDebridCheck(unittest.TestCase):
    """AllDebrid has no availability call (its docs list none): the cache check uploads the best candidates, reads `ready` and deletes the rest."""
    def api(self, ready):
        import json as _json
        import alldebrid
        asked = []

        def request(method, url, data, headers):
            asked.append((method, url, data))
            if '/magnet/upload' in url:
                return _json.dumps({'status': 'success', 'data': {'magnets': [{'magnet': h, 'hash': h, 'id': n, 'ready': h in ready} for n, h in enumerate(data['magnets[]'])]}}).encode()
            return _json.dumps({'status': 'success', 'data': {'message': 'deleted'}}).encode()
        return alldebrid.AllDebrid('token', request=request), asked

    def test_ready_ones_are_cached_and_the_others_are_deleted_again(self):
        api, asked = self.api({'a' * 40})
        self.assertEqual(api.cached(['A' * 40, 'b' * 40]), {'a' * 40: True})
        posts = [(url.split('?')[0].rsplit('/', 2)[-2:], data) for method, url, data in asked]
        self.assertEqual(posts[0][0], ['magnet', 'upload'])
        self.assertEqual([p[0] for p in posts[1:]], [['magnet', 'delete']])
        self.assertEqual(posts[1][1], {'id': 1})          # only the one that was not ready

    def test_at_most_the_limit_is_uploaded(self):
        api, asked = self.api(set())
        api.cached([chr(97 + n) * 40 for n in range(20)])
        self.assertEqual(len(asked[0][2]['magnets[]']), api.CHECK_LIMIT)

    def test_rows_that_were_not_asked_stay_unchecked(self):
        api, _ = self.api({'a' * 40})
        service = type('S', (), {'name': 'debrid', 'label': 'AllDebrid', 'make': lambda self: api})()
        rows = [row(chr(97 + n), '1080p', 2, 100 - n) for n in range(15)]
        p.check(rows, [service], log=lambda t: None)
        self.assertEqual(rows[0]['cache'], p.CACHED)
        counts = {c: sum(1 for r in rows if r['cache'] == c) for c in (p.UNCACHED, p.UNCHECKED)}
        self.assertEqual(counts, {p.UNCACHED: api.CHECK_LIMIT - 1, p.UNCHECKED: 3})

    def test_every_quality_gets_its_best_rows_asked_first(self):
        rows = [row('a', '1080p', 3, 9), row('b', '1080p', 3, 8), row('c', '720p', 1, 1), row('d', '4k', 20, 2), row('e', 'sd', .7, 1)]
        self.assertEqual([h[0] for h in p.pick_for_check(rows, 4)], ['d', 'a', 'c', 'e'])

    def test_the_pipeline_marks_alldebrid_rows_cached_and_uncached(self):
        api, _ = self.api({'a' * 40})
        service = type('S', (), {'name': 'debrid', 'label': 'AllDebrid', 'make': lambda self: api})()
        rows = [row('a', '1080p', 2, 5), row('b', '1080p', 2, 5)]
        p.check(rows, [service], log=lambda t: None)
        self.assertEqual([r['cache'] for r in rows], [p.CACHED, p.UNCACHED])
        self.assertEqual(rows[0]['cache_service'], 'debrid')


class Run(unittest.TestCase):
    request = {'media_type': 'movie', 'title': 'Movie', 'year': 2020}

    def search(self, rows, report=None):
        return lambda request, cancel=None, timeout=0: ('ok' if rows else 'empty', list(rows), report or {'a': 'ok'})

    def test_nothing_found(self):
        r = p.run(self.request, self.search([]), [Service('debrid')], 't', lambda *a, **k: 'x', log=lambda t: None)
        self.assertEqual((r.kind, r.why), (p.NONE, 'no_sources'))

    def test_the_cached_row_plays_first(self):
        tried = []

        def res(item, request, token, cancel=None, timeout=0):
            tried.append(item['torrent_hash'][0])
            return 'https://host.example/v.mkv'
        rows = [row('a', '4k', 30, 99), row('b', '1080p', 2, 1)]
        r = p.run(self.request, self.search(rows), [Service('torbox', cached={'b' * 40})], 't', res, log=lambda t: None)
        self.assertEqual((r.kind, tried), (p.PLAY, ['b']))

    def test_a_service_that_refuses_every_source_at_once_sends_them_to_the_peers_route(self):
        class Problem(Exception):
            code = 'AUTH_BLOCKED'
        lines, tried = [], []

        def res(item, request, token, cancel=None, timeout=0):
            tried.append(item['torrent_hash'][0])
            raise Problem('no')
        rows = [row('a', '1080p', 2, 9), row('b', '1080p', 3, 5), row('c', '720p', 1, 4)]
        r = p.run(self.request, self.search(rows), [Service('debrid')], 't', res, log=lines.append)
        self.assertEqual((r.kind, r.why, len(r.candidates)), (p.NO_SERVICE, 'service_refused', 3))
        self.assertEqual(len(tried), 3)          # one pass, no fetch-first pass, no second quality pass
        self.assertTrue(any('code=AUTH_BLOCKED' in t for t in lines))

    def test_a_found_list_is_kept_for_the_next_tap_and_an_answering_service_clears_its_refusal(self):
        import tempfile
        kept = []
        refused = p.Refusals(tempfile.mkdtemp())
        refused.note('torbox')
        self.assertTrue(refused.active('torbox'))
        rows = [row('b', '1080p', 2, 1)]
        refused.clock = lambda: 0           # no time passes: still refused
        p.check(list(rows), [Service('torbox', cached={'b' * 40})], refused=p.Refusals(refused.profile))
        refused.clear('torbox')
        self.assertFalse(refused.active('torbox'))
        p.run(dict(self.request, imdb='tt0000001'), self.search(rows), [Service('torbox', cached={'b' * 40})], 't', lambda *a, **k: 'https://h/v.mkv', log=lambda t: None, refused=refused,
              keep=kept.append)
        self.assertEqual([len(k) for k in kept], [1])
        p.run(dict(self.request, imdb=None), self.search(rows), [Service('torbox', cached={'b' * 40})], 't', lambda *a, **k: 'https://h/v.mkv', log=lambda t: None, keep=kept.append)
        self.assertEqual(len(kept), 1)          # made without the IMDb number: not kept
        self.assertTrue(p.REFUSED_SECONDS <= 900)

    def test_a_failed_row_moves_to_the_next_and_three_tries_is_the_limit(self):
        tried = []

        def res(item, request, token, cancel=None, timeout=0):
            tried.append(timeout)
            raise TimeoutError('slow')
        rows = [row(c, '1080p', 2, 9 - i) for i, c in enumerate('abcde')]
        r = p.run(self.request, self.search(rows), [Service('debrid')], 't', res, log=lambda t: None)
        # three quick tries, then the rest go to the service together with the long wait (the race), never more than RACE_WIDTH at once
        self.assertEqual((r.kind, tried), (p.FAILED, [p.UNCHECKED_SECONDS] * 3 + [p.PREPARE_SECONDS] * 2))

    def test_a_row_the_service_already_holds_is_found_by_asking_and_played_first(self):
        # owner log 588ec98e (The Mist S1E2): AllDebrid cannot check a hash, three unstored rows were waited for 25 s each, then a stored one came back in 0.3 s
        calls, asked = [], []

        def res(item, request, token, cancel=None, timeout=0):
            calls.append((item['torrent_hash'][0], timeout))
            return 'https://host.example/v.mkv'

        def probe(item, request, token):
            asked.append(item['torrent_hash'][0])
            return item['torrent_hash'][0] == 'e'
        rows = [row(c, '1080p', 2, 9 - i) for i, c in enumerate('abcde')]
        lines = []
        r = p.run(self.request, self.search(rows), [Service('debrid')], 't', res, log=lines.append, probe=probe)
        self.assertEqual(sorted(asked), list('abcde'))
        self.assertEqual((r.kind, calls[0]), (p.PLAY, ('e', p.CACHED_SECONDS)))
        self.assertTrue(any('probe: 5 rows asked, 1 stored on the service, 4 not stored' in l for l in lines), lines)

    def test_rows_the_one_service_does_not_hold_go_straight_to_the_fetch_race(self):
        calls = []

        def res(item, request, token, cancel=None, timeout=0):
            calls.append(timeout)
            return 'https://host.example/v.mkv'
        rows = [row(c, '1080p', 2, 9 - i) for i, c in enumerate('abc')]
        r = p.run(self.request, self.search(rows), [Service('debrid')], 't', res, log=lambda t: None, probe=lambda item, request, token: False)
        self.assertEqual((r.kind, set(calls)), (p.PLAY, {p.PREPARE_SECONDS}))        # the three go to the service together; no 25 s waits one after the other first

    def test_with_two_services_a_row_one_did_not_hold_stays_unchecked(self):
        rows = [row('a', '1080p', 2, 9), row('b', '1080p', 2, 5)]
        calls = []

        def res(item, request, token, cancel=None, timeout=0):
            calls.append(timeout)
            return 'https://host.example/v.mkv'
        r = p.run(self.request, self.search(rows), [Service('debrid'), Service('torbox')], 't', res, log=lambda t: None, probe=lambda item, request, token: False)
        self.assertEqual((r.kind, calls), (p.PLAY, [p.UNCHECKED_SECONDS]))

    def test_a_probe_that_fails_changes_nothing(self):
        calls = []

        def res(item, request, token, cancel=None, timeout=0):
            calls.append(timeout)
            return 'https://host.example/v.mkv'
        rows = [row('a', '1080p', 2, 9)]
        r = p.run(self.request, self.search(rows), [Service('debrid')], 't', res, log=lambda t: None, probe=lambda item, request, token: 1 / 0)
        self.assertEqual((r.kind, calls), (p.PLAY, [p.UNCHECKED_SECONDS]))
    def test_an_uncached_row_is_only_prepared_when_nothing_else_started(self):
        calls, shown = [], []

        def res(item, request, token, cancel=None, timeout=0):
            calls.append(timeout)
            return 'https://host.example/v.mkv'
        rows = [row('a', '1080p', 2, 5)]
        r = p.run(self.request, self.search(rows), [Service('torbox', cached=set())], 't', res, log=lambda t: None, preparing=shown.append)
        self.assertEqual((r.kind, calls, shown), (p.PLAY, [p.PREPARE_SECONDS], [True, False]))

    def test_cached_and_unchecked_rows_are_tried_before_any_preparing(self):
        calls = []

        def res(item, request, token, cancel=None, timeout=0):
            calls.append((item['torrent_hash'][0], timeout))
            if item['torrent_hash'][0] in 'bc':
                raise TimeoutError('slow')
            return 'https://host.example/v.mkv'
        rows = [row('a', '4k', 30, 99), row('b', '1080p', 2, 5), row('c', '720p', 1, 4)]
        r = p.run(self.request, self.search(rows), [Service('torbox', cached={'b' * 40, 'c' * 40})], 't', res, log=lambda t: None)
        self.assertEqual((r.kind, calls), (p.PLAY, [('b', p.CACHED_SECONDS), ('c', p.CACHED_SECONDS), ('a', p.PREPARE_SECONDS)]))

    def test_a_preparing_that_fails_ends_failed_and_clears_the_state(self):
        shown = []

        def res(item, request, token, cancel=None, timeout=0):
            raise TimeoutError('still fetching')
        r = p.run(self.request, self.search([row('a', '1080p', 2, 5)]), [Service('torbox', cached=set())], 't', res, log=lambda t: None, preparing=shown.append)
        self.assertEqual((r.kind, shown), (p.FAILED, [True, False]))

    def test_with_no_service_the_best_row_is_returned_for_a_peer_stream(self):
        rows = [row('a', '720p', 4, 50), row('b', '1080p', 2, 5)]
        r = p.run(self.request, self.search(rows), [], '', lambda *a, **k: 'x', log=lambda t: None)
        self.assertEqual((r.kind, r.item['torrent_hash'][0]), (p.NO_SERVICE, 'b'))

    def test_with_no_service_every_ranked_row_goes_to_the_peers_route(self):
        # Owner log e7fb2f19: 5 sources found, only the top one was offered to the peers engine, and it never found a peer
        rows = [row('a', '720p', 4, 50), row('b', '1080p', 2, 5), row('c', '1080p', 2, 9)]
        r = p.run(self.request, self.search(rows), [], '', lambda *a, **k: 'x', log=lambda t: None)
        self.assertEqual(len(r.candidates), 3)
        self.assertIs(r.candidates[0], r.item)

    def test_a_cancel_stops_before_any_try(self):
        r = p.run(self.request, self.search([row('a', '1080p', 2, 5)]), [Service('debrid')], 't', lambda *a, **k: 'x', cancel=lambda: True, log=lambda t: None)
        self.assertEqual(r.kind, p.CANCELED)

    def test_the_log_has_no_link_hash_or_release_name(self):
        lines = []
        rows = [row('a', '1080p', 2, 5, name='Secret.Release.Name.%s')]
        p.run(self.request, self.search(rows), [Service('debrid')], 'TOKEN123', lambda *a, **k: 'https://host.example/p?x=1', log=lines.append)
        text = '\n'.join(lines)
        self.assertTrue(lines and all(t.startswith('Kodi iOS own:') for t in lines))
        for secret in ('Secret', 'Release', 'TOKEN123', 'host.example', 'a' * 40, 'magnet'):
            self.assertNotIn(secret, text)

    def test_one_find_line_per_site(self):
        lines = []
        rows = [row('a', '1080p', 2, 5, site='x')]
        p.find(self.request, self.search(rows, {'x': 'ok', 'y': 'empty', 'z': 'timeout'}), log=lines.append)
        self.assertEqual([t for t in lines if 'find site=' in t],
                         ['Kodi iOS own: find site=x found=1', 'Kodi iOS own: find site=y outcome=empty', 'Kodi iOS own: find site=z outcome=timeout'])


class Episodes(unittest.TestCase):
    def test_an_episode_request_carries_the_show_season_and_episode(self):
        r = p.request_from_params({'type': 'episode', 'title': 'Some Show', 'year': '2018', 'tmdb': '7', 'season': '2', 'episode': '9'})
        self.assertEqual((r['media_type'], r['show_title'], r['season'], r['episode'], r['integrated_stream']), ('episode', 'Some Show', 2, 9, True))

    def test_a_show_made_in_japan_is_searched_as_anime_and_keeps_the_offset(self):
        def enrich(exp):
            return dict(exp, countries=['JP'], absolute=60)
        r = p.request_from_params({'type': 'episode', 'title': 'Some Anime', 'tmdb': '7', 'season': '2', 'episode': '9'}, enrich=enrich, offset=lambda exp: 51)
        self.assertEqual((r['expected']['kind'], r['expected']['absolute'], r['absolute_base']), ('anime', 60, 51))

    def test_a_failing_enrich_or_offset_does_not_stop_the_request(self):
        def boom(exp):
            raise OSError('tmdb down')
        r = p.request_from_params({'type': 'episode', 'title': 'Some Show', 'tmdb': '7', 'season': '2', 'episode': '9'}, enrich=boom, offset=boom)
        self.assertEqual((r['expected']['kind'], 'absolute_base' in r), ('episode', False))

    def test_an_uncached_single_episode_ranks_before_an_uncached_pack_but_a_cached_pack_is_fine(self):
        pack = row('a', '1080p', 30, 99, name='Some.Show.S02.COMPLETE.%s')
        single = row('b', '1080p', 1, 5, name='Some.Show.S02E09.%s')
        for item in (pack, single):
            item['cache'] = p.UNCHECKED
        self.assertEqual(p.rank([pack, single], episode=True)[0]['torrent_hash'][0], 'b')
        pack['cache'] = p.CACHED
        self.assertEqual(p.rank([pack, single], episode=True)[0]['torrent_hash'][0], 'a')

    def test_the_right_file_in_an_absolute_numbered_pack(self):
        # TMDb numbers the show S02E03 but the pack numbers straight through: season 1 has 12 episodes, so this is file 015 (Black Clover S02E09 is this kind of case).
        import integrated_stream
        files = [('Some Anime/Some Anime - %03d [1080p].mkv' % n, 500 + n, 'link%d' % n) for n in range(1, 25)]

        class Api(object):
            def add(self, digest):
                return 'id', True

            def status(self, ident):
                return 4, 1, ''

            def files(self, ident):
                return files

            def unlock(self, link):
                return 'https://host.example/' + link, link, 1
        candidate = {'provider': 'local', 'name': 'Some Anime S01-S02 [1080p]', 'torrent_hash': 'c' * 40, 'magnet': 'magnet:?xt=urn:btih:' + 'c' * 40,
                     'quality': '1080p', 'size': 1.0, 'seeders': 5, '_id': 'x'}
        req = p.request_from_params({'type': 'episode', 'title': 'Some Anime', 'tmdb': '7', 'season': '2', 'episode': '3', 'anime': '1'},
                                    enrich=lambda e: dict(e, countries=['JP'], absolute=15), offset=lambda e: 12)
        self.assertEqual(integrated_stream.resolve(candidate, req, 't', api=Api()), 'https://host.example/link15')


class ContinueAndNext(unittest.TestCase):
    def continue_module(self):
        import importlib.util
        path = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'
        sys.path.insert(0, str(path))
        spec = importlib.util.spec_from_file_location('ios_continue_own', path / 'ios_continue.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_art_for_names_episode_and_film_art_and_caches_it(self):
        import tempfile
        import own_play
        profile = tempfile.mkdtemp()
        asked = []

        def get(url):
            asked.append(url)
            return json.dumps({'id': 5, 'name': 'Show', 'title': 'Film', 'poster_path': '/p.jpg', 'backdrop_path': '/b.jpg'})
        show = own_play.art_for({'type': 'episode', 'tmdb': '5'}, profile, 'k' * 32, get)
        self.assertEqual(sorted(show), ['tvshow.fanart', 'tvshow.poster'])
        film = own_play.art_for({'type': 'movie', 'tmdb': '9'}, profile, 'k' * 32, get)
        self.assertEqual(sorted(film), ['fanart', 'poster'])
        self.assertEqual(len(asked), 2)
        own_play.art_for({'type': 'episode', 'tmdb': '5'}, profile, 'k' * 32, get)
        self.assertEqual(len(asked), 2)      # cached
        self.assertEqual(own_play.art_for({'type': 'movie', 'tmdb': ''}, profile, 'k' * 32, get), {})
        self.assertEqual(own_play.art_for({'type': 'movie', 'tmdb': '9'}, profile, '', get), {})

    def test_continue_replays_an_own_play_through_the_own_route(self):
        ic = self.continue_module()
        movie = {'kind': 'movie', 'tmdb_id': '603', 'title': 'The Matrix', 'year': '1999', 'player': 'own'}
        episode = {'kind': 'episode', 'tmdb_id': '7', 'tvshowtitle': 'Some Show', 'title': 'Pilot', 'year': '2018', 'season': '2', 'episode': '9', 'player': 'own'}
        self.assertEqual(ic.play_url(movie), 'plugin://plugin.video.kodi.ios.watch/?action=own_play&type=movie&tmdb=603&title=The+Matrix&year=1999')
        self.assertEqual(ic.play_url(episode), 'plugin://plugin.video.kodi.ios.watch/?action=own_play&type=episode&tmdb=7&title=Some+Show&year=2018&season=2&episode=9')
        self.assertIn('info=play', ic.play_url(dict(movie, player='umbrella')))      # every other player is untouched

    def test_next_episode_stays_on_the_own_pipeline_and_crosses_to_the_next_season(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('next_episode_own', ROOT / 'migration/bundled-bootstrap/next_episode.py')
        ne = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ne)
        item = {'type': 'episode', 'showtitle': 'Some Show', 'season': 2, 'episode': 12, 'uniqueid': {}}
        current = {'tmdb_id': '7', 'tvshowtitle': 'Some Show', 'year': '2018', 'player': 'own', 'key': 'k'}
        kind, url = ne.plan(item, 0, 0, current=current, seasons={1: 12, 2: 12, 3: 10})
        self.assertEqual(kind, 'play')
        self.assertIn('action=own_play&type=episode&tmdb=7&title=Some+Show&year=2018&season=3&episode=1', url)
        kind, url = ne.plan(item, 0, 0, current=dict(current, player='umbrella'), seasons={1: 12, 2: 12, 3: 10})
        self.assertIn('themoviedb.helper', url)


class Resume(unittest.TestCase):
    def test_resume_offset_ignores_the_start_and_the_end(self):
        self.assertEqual(p.resume_offset({'position': 1500, 'total': 6000}), 1500)
        self.assertEqual(p.resume_offset({'position': 30, 'total': 6000}), 0)
        self.assertEqual(p.resume_offset({'position': 5900, 'total': 6000}), 0)
        self.assertEqual(p.resume_offset({}), 0)
        self.assertEqual(p.resume_offset(None), 0)


class Entry(unittest.TestCase):
    def test_request_from_the_plugin_url(self):
        r = p.request_from_params({'type': 'movie', 'title': 'Inception', 'year': '2010', 'tmdb': '27205', 'imdb': 'tt1375666'})
        self.assertEqual((r['media_type'], r['title'], r['year'], r['purpose'], r['integrated_stream']), ('movie', 'Inception', 2010, 'stream', True))

    def test_unidentified_titles_and_other_types_are_not_taken(self):
        self.assertIsNone(p.request_from_params({'type': 'movie', 'title': ''}))
        self.assertIsNone(p.request_from_params({'type': 'episode', 'title': 'Show', 'tmdb': '1', 'season': '1'}))
        self.assertIsNone(p.request_from_params({'type': 'season', 'title': 'Show'}))

    def test_the_player_file_points_at_the_watch_plugin_and_the_bootstrap_manifest_is_unchanged(self):
        base = ROOT / 'migration/bundled-bootstrap'
        player = json.loads((base / 'resources/players/ios.own.json').read_text())
        self.assertEqual(player['plugin'], 'plugin.video.kodi.ios.watch')
        self.assertIn('plugin://plugin.video.kodi.ios.watch/?action=own_play&type=movie', player['play_movie'])
        self.assertIn('action=own_play&type=episode', player['play_episode'])
        # A pluginsource here would take over RunScript(service.kodi.ios.bootstrap, ...) and Addons.ExecuteAddon (seen on the rig): never add one.
        self.assertNotIn('pluginsource', (base / 'addon.xml').read_text())
        self.assertIn("action')=='own_play'", (ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/default.py').read_text())


class SwarmRank(unittest.TestCase):
    """Peers count, not only quality: a source with a thin swarm waits behind one with a healthy swarm (owner, 2026-12-08)."""
    def test_a_thin_1080p_waits_behind_a_healthy_720p(self):
        thin, healthy = row('a', '1080p', 3, 2), row('b', '720p', 1, 40)
        thin['live'], healthy['live'] = (1, 1), (35, 5)
        for r in (thin, healthy):
            r['cache'] = p.UNCACHED
        self.assertEqual([i['quality'] for i in p.rank([thin, healthy])], ['720p', '1080p'])

    def test_the_live_count_beats_the_sites_stale_one(self):
        stale, real = row('a', '1080p', 3, 90), row('b', '1080p', 3, 4)
        stale['live'], real['live'] = (0, 1), (30, 5)
        for r in (stale, real):
            r['cache'] = p.UNCACHED
        self.assertEqual(p.rank([stale, real])[0]['torrent_hash'], real['torrent_hash'])

    def test_stored_sources_ignore_peers_and_quality_still_leads_among_healthy(self):
        stored, other = row('a', '1080p', 3, 0), row('b', '4k', 8, 50)
        stored['cache'], other['cache'] = p.CACHED, p.UNCACHED
        self.assertEqual(p.rank([other, stored])[0]['torrent_hash'], stored['torrent_hash'])
        a, b = row('c', '1080p', 3, 10), row('d', '4k', 8, 10)
        a['live'], b['live'] = (9, 1), (8, 2)
        a['cache'] = b['cache'] = p.UNCACHED
        self.assertEqual(p.rank([a, b])[0]['quality'], '4k')


if __name__ == '__main__':
    unittest.main()
