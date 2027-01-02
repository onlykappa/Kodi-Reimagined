"""own_download (DEC-103 step b): find -> check -> rank -> the quality card -> the Drive queue, for a movie, an episode and a season. Doubles only: no site, no Kodi, no AllDebrid."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import own_pipeline as p  # noqa: E402
import own_download as d  # noqa: E402
import download_route  # noqa: E402

download_route.pc_available = lambda: False      # these tests are about the Google Drive route; on a Windows host This PC would otherwise be a place too

GB = 1 << 30


def row(h, quality, gb, seeders=9, site='a', name='Release.%s'):
    return {'provider': 'local', 'site': site, 'torrent_hash': h * 40, 'quality': quality, 'size': int(gb * GB), 'seeders': seeders, 'name': name % quality}



class CardLine(unittest.TestCase):
    def test_the_season_card_says_how_far_the_search_is(self):
        subs = []

        class Sheet(object):
            def set_sub(self, text):
                subs.append(text)
        how = {'sheet': Sheet()}
        requests = {n: {'media_type': 'episode', 'title': 'S', 'season': 1, 'episode': n} for n in (1, 2)}
        d.start_season({'type': 'episode', 'title': 'S', 'tmdb': '1', 'season': '1'}, [1, 2], deps={
            'chooser': (None, lambda: None, how), 'request_for': lambda n: requests[n], 'search': lambda r, cancel=None, timeout=0, on_early=None: ('ok', [], {}),
            'pool': [], 'cancel': lambda: False})
        self.assertEqual(subs[0], 'Season 1 \u00b7 Searching 0 of 2')
        self.assertIn('Season 1 \u00b7 Searching 2 of 2', subs)


class PickMatchesTheCard(unittest.TestCase):
    def test_an_episode_downloads_the_single_file_its_card_showed_not_the_pack_ranked_first(self):
        pack = dict(row('a', '1080p', 9.2), name='Breaking.Bad.Season.1.1080p.BluRay')
        single = dict(row('b', '1080p', 1.1), name='Breaking.Bad.S01E03.1080p')
        self.assertIs(d.pick_for([pack, single], '1080p', True)[0], single)
        film = [dict(row('a', '1080p', 9.2), name='Charade.1963.Remux'), dict(row('b', '1080p', 1.1), name='Charade.1963.x265')]
        self.assertIs(d.pick_for(film, '1080p', False)[0], film[0])      # a film keeps the ranking
        self.assertIs(d.pick_for([pack], '1080p', True)[0], pack)      # a pack alone is still downloaded

    def test_a_film_downloads_its_own_file_not_the_collection_ranked_first(self):
        collection = dict(row('a', 'sd', 62.4), name='Night.of.the.Living.Dead.Collection.480p')
        heavy = dict(row('c', 'sd', 55.2), name='Moon.2009.480p')
        film = dict(row('b', 'sd', 1.3), name='Night.of.the.Living.Dead.1968.480p')
        self.assertIs(d.pick_for([collection, film], 'sd', False)[0], film)
        self.assertIs(d.pick_for([heavy, film], 'sd', False)[0], film)
        self.assertIs(d.pick_for([collection], 'sd', False)[0], collection)      # only a collection: still what there is
        blade = dict(row('d', 'sd', 2.2), name='Blade.Runner.2049.2017.480p')
        other = dict(row('e', 'sd', 1.4), name='Blade.Runner.2049.2017.480p.x265')
        self.assertIs(d.pick_for([blade, other], 'sd', False, {'title': 'Blade Runner 2049', 'year': '2017'})[0], blade)      # its title's year is not a second film


class SeasonCardSizes(unittest.TestCase):
    def test_a_season_card_adds_up_single_episodes_not_packs_ranked_first(self):
        def ep(n):
            pack = dict(row('a', '1080p', 40), name='Breaking.Bad.Season.1.Complete.1080p')
            single = dict(row('b', '1080p', 1.5), name='Breaking.Bad.S01E0%d.1080p' % n)
            return [pack, single]
        cards = d.season_cards({1: ep(1), 2: ep(2)})
        self.assertEqual(round(cards[0]['size'] / float(1 << 30), 1), 3.0)
        self.assertEqual(cards[0]['episodes'], 2)

    def test_the_card_of_free_hosted_files_says_gigabytes(self):
        """PC, 2026-12-31: "14364565979.0 GB". Their sizes are in GB already; our own search's are in bytes."""
        import own_pipeline
        for provider, each in (('hosted', 6.7), ('local', int(6.7 * (1 << 30)))):
            rows = {n: [dict(row('c', '1080p', 1), name='Show.S01E0%d.1080p' % n, provider=provider, size=each)] for n in (1, 2)}
            self.assertAlmostEqual(own_pipeline.size_gb(d.season_cards(rows)[0]), 13.4, 1)


class SurveyOrder(unittest.TestCase):
    def test_episodes_are_searched_together_and_read_back_in_order(self):
        import threading
        import time as _t
        seen, lock = [], threading.Lock()

        def search(request, cancel=None, timeout=0, on_early=None):
            with lock:
                seen.append(threading.current_thread().name)
            _t.sleep(0.05)
            return 'ok', [], {}
        requests = {n: {'media_type': 'episode', 'title': 'S', 'season': 1, 'episode': n} for n in range(1, 7)}
        started = _t.monotonic()
        out = d.run_season(requests, search, [], lambda *a, **k: None)
        self.assertLess(_t.monotonic() - started, 0.25)       # six 50 ms searches, three at a time
        self.assertGreater(len(set(seen)), 1)
        self.assertEqual(out.kind, d.NONE)

class Service(object):
    def __init__(self, cached=()):
        self.name, self.label, self._cached = 'debrid', 'AllDebrid', set(cached)

    def make(self):
        outer = self

        class Client(object):
            def cached(self, hashes):
                return {h: True for h in hashes if h in outer._cached}
        return type('Api', (), {'client': Client()})()


def movie(**more):
    return dict({'media_type': 'movie', 'title': 'Dune', 'year': '2021', 'tmdb': '438631'}, **more)


def episode(n, season=1):
    return {'media_type': 'episode', 'title': 'Show', 'show_title': 'Show', 'tmdb': '1399', 'season': str(season), 'episode': str(n)}


def searching(rows_for):
    """search_fn(request, cancel=, timeout=) -> (outcome, rows, report); rows_for(request) -> the rows."""
    def search(request, cancel=None, timeout=0):
        rows = rows_for(request)
        return ('ok' if rows else 'empty'), list(rows), {'a': 'ok'}
    return search


class Recorder(object):
    def __init__(self):
        self.calls, self.said = [], []

    def queue(self, item, request, quality):
        self.calls.append((item['torrent_hash'][0], request.get('episode'), quality))
        return {'hash': item['torrent_hash'], 'quality': quality}

    def note(self, title, text):
        self.said.append((title, text))


class OneTitle(unittest.TestCase):
    def setUp(self):
        self.r = Recorder()
        self.rows = [row('a', '4k', 12), row('b', '1080p', 3.2), row('c', '720p', 1.4)]
        self.pool = [Service(cached=['b' * 40, 'c' * 40])]

    def go(self, choose=None, request=None, pool=None, rows=None, **more):
        return d.run(request or movie(), searching(lambda r: self.rows if rows is None else rows), self.pool if pool is None else pool, self.r.queue,
                     choose=choose, note=self.r.note, **more)

    def test_the_tapped_quality_is_queued(self):
        out = self.go(choose=lambda ranked: '720p')
        self.assertEqual((out.kind, out.quality, out.wanted), (d.QUEUED, '720p', '720p'))
        self.assertEqual(self.r.calls, [('c', None, '720p')])

    def test_without_a_card_best_match_is_queued_and_no_quality_is_pinned(self):
        out = self.go()
        self.assertEqual(out.kind, d.QUEUED)
        self.assertEqual(self.r.calls[0][0], 'b')           # cached first, as Stream ranks
        self.assertEqual(self.r.calls[0][2], '')

    def test_cancel_queues_nothing(self):
        out = self.go(choose=lambda ranked: p.CANCEL)
        self.assertEqual((out.kind, self.r.calls), (d.CANCELED, []))

    def test_a_quality_nothing_has_is_dropped_noted_and_not_pinned(self):
        out = self.go(choose=lambda ranked: 'sd')
        self.assertEqual((out.kind, out.quality, out.wanted), (d.QUEUED, '1080p', 'sd'))
        self.assertEqual(self.r.calls[0][2], '')            # the Drive check must not demand a quality that does not exist
        self.assertEqual(self.r.said[0][0], 'No SD version')

    def test_nothing_found(self):
        self.assertEqual((self.go(rows=[]).kind, self.r.calls), (d.NONE, []))

    def test_a_search_that_raises_fails_closed(self):
        def boom(request, cancel=None, timeout=0):
            raise OSError('x')
        out = d.run(movie(), boom, self.pool, self.r.queue)
        self.assertEqual((out.kind, out.why, self.r.calls), (d.FAILED, 'search_error', []))

    def test_no_service_leaves_it_to_todays_route(self):
        out = self.go(pool=[])
        self.assertEqual((out.kind, self.r.calls), (d.NO_SERVICE, []))
        self.assertIsNotNone(out.item)

    def test_a_row_without_a_hash_is_never_queued(self):
        direct = dict(row('z', '1080p', 3), torrent_hash='')
        self.assertEqual(self.go(rows=[direct]).kind, d.NONE)
        out = self.go(rows=[direct, row('b', '720p', 1)])
        self.assertEqual((out.kind, self.r.calls[-1][0]), (d.QUEUED, 'b'))

    def test_a_queue_that_raises_is_a_failure_not_a_crash(self):
        def bad(item, request, quality):
            raise ValueError('http://secret')
        out = d.run(movie(), searching(lambda r: self.rows), self.pool, bad)
        self.assertEqual((out.kind, out.why), (d.FAILED, 'queue'))

    def test_a_card_that_raises_means_best_match(self):
        def broken(ranked):
            raise RuntimeError('window')
        self.assertEqual(self.go(choose=broken).kind, d.QUEUED)

    def test_the_log_never_carries_a_hash_or_a_name(self):
        lines = []
        self.go(choose=lambda ranked: '1080p', log=lines.append)
        text = '\n'.join(lines)
        self.assertNotIn('b' * 40, text)
        self.assertNotIn('Release.', text)
        self.assertTrue(any('download result=queued' in l for l in lines))


class Season(unittest.TestCase):
    def setUp(self):
        self.r = Recorder()
        self.pool = [Service(cached=[c * 40 for c in 'abcdef'])]
        self.have = {1: [row('a', '1080p', 1.0), row('b', '720p', .5)],
                     2: [row('c', '1080p', 1.1), row('d', '720p', .6)],
                     3: [row('e', '720p', .5)]}          # episode 3 has no 1080p; episode 4 has nothing at all
        self.requests = {n: episode(n) for n in (1, 2, 3, 4)}

    def go(self, choose=None, **more):
        return d.run_season(self.requests, searching(lambda r: self.have.get(int(r['episode']), [])), self.pool, self.r.queue, choose=choose, note=self.r.note, **more)

    def test_the_card_is_asked_once_with_the_seasons_totals(self):
        asked = []

        def choose(cards):
            asked.append({p.bucket_of(c['quality']): (round(c['size'] / GB, 1), c['episodes']) for c in cards})
            return '1080p'
        self.go(choose=choose)
        self.assertEqual(len(asked), 1)
        self.assertEqual(asked[0]['1080p'], (2.1, 2))        # two episodes have it, 1.0 + 1.1 GB
        self.assertEqual(asked[0]['720p'], (1.6, 3))

    def test_every_episode_gets_the_quality_asked_or_the_best_it_has(self):
        out = self.go(choose=lambda cards: '1080p')
        self.assertEqual(out.kind, d.QUEUED)
        self.assertEqual(sorted(self.r.calls), [('a', '1', '1080p'), ('c', '2', '1080p'), ('e', '3', '')])
        self.assertEqual(out.missing, [4])                  # nothing found for episode 4 is reported, not hidden
        self.assertEqual(len(self.r.said), 1)               # one note for the dropped quality, not one per episode

    def test_episodes_already_on_drive_are_skipped_without_a_search(self):
        searched = []

        def search(request, cancel=None, timeout=0):
            searched.append(request['episode'])
            return 'ok', list(self.have.get(int(request['episode']), [])), {}
        out = d.run_season(self.requests, search, self.pool, self.r.queue, choose=lambda c: '720p', skip=[1, 2])
        self.assertEqual(sorted(searched), ['3', '4'])
        self.assertEqual(out.kind, d.QUEUED)

    def test_cancel_on_the_card_queues_nothing(self):
        out = self.go(choose=lambda cards: p.CANCEL)
        self.assertEqual((out.kind, self.r.calls), (d.CANCELED, []))

    def test_cancelling_during_the_search_stops_before_any_queueing(self):
        n = {'v': 0}

        def cancel():
            n['v'] += 1
            return n['v'] > 2
        out = self.go(cancel=cancel)
        self.assertEqual((out.kind, self.r.calls), (d.CANCELED, []))

    def test_a_failing_episode_does_not_stop_the_others(self):
        def queue(item, request, quality):
            if request['episode'] == '2':
                raise OSError('x')
            return self.r.queue(item, request, quality)
        out = d.run_season(self.requests, searching(lambda r: self.have.get(int(r['episode']), [])), self.pool, queue, choose=lambda c: '720p')
        self.assertEqual((out.kind, out.failed), (d.QUEUED, [2]))
        self.assertEqual(len(self.r.calls), 2)

    def test_no_service_and_nothing_found(self):
        self.assertEqual(self.go(choose=None, ).kind, d.QUEUED)
        out = d.run_season(self.requests, searching(lambda r: []), self.pool, self.r.queue)
        self.assertEqual((out.kind, out.missing), (d.NONE, [1, 2, 3, 4]))
        out = d.run_season(self.requests, searching(lambda r: self.have.get(int(r['episode']), [])), [], self.r.queue)
        self.assertEqual(out.kind, d.NO_SERVICE)

    def test_progress_and_the_summary(self):
        seen = []
        out = self.go(choose=lambda c: '1080p', progress=lambda done, total: seen.append((done, total)))
        self.assertEqual(seen[-1], (4, 4))
        heading, text = d.season_summary('Show', 1, out)
        self.assertEqual(heading, 'Show season 1')
        self.assertEqual(text, '3 episodes queued in 1080p · not found yet: E04')


class RealQueue(unittest.TestCase):
    """make_queue writes real jobs through debrid_drive.queue (a temp profile): named for the show, filed by season and episode from the request."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        self.told = []

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_job_carries_the_cached_service_and_the_delete_after_upload_flag(self):
        import debrid_drive
        queue = d.make_queue(self.p)
        cached = dict(row('a', '1080p', 3), cache='cached', cache_service='torbox')
        plain = dict(row('b', '720p', 1), cache='uncached', cache_service='')
        a = queue(cached, movie(), '')
        b = queue(plain, movie(), '')
        self.assertEqual((a['prefer'], a['cleanup']), ('torbox', True))
        self.assertEqual(b.get('prefer', ''), '')
        self.assertTrue(b['cleanup'])
        self.assertEqual(debrid_drive.load(self.p)['jobs'][0]['cleanup'], True)

    def test_a_movie_and_an_episode_are_filed_right_and_never_twice(self):
        import debrid_drive
        queue = d.make_queue(self.p, notice=lambda a, b: self.told.append((a, b)))
        m = queue(row('a', '1080p', 3), movie(), '1080p')
        e = queue(row('b', '720p', 1, name='Show.S01E02.%s'), episode(2), '')
        again = queue(row('c', '1080p', 1, name='Show.S01E02.other.%s'), episode(2), '')       # a second version of the same episode
        jobs = debrid_drive.load(self.p)['jobs']
        self.assertEqual(len(jobs), 2)
        self.assertEqual((m['kind'], m['title'], m['season']), ('movie', 'Dune', ''))
        self.assertEqual((e['kind'], e['title'], e['season'], e['episode'], e['show_tmdb']), ('episode', 'Show', '1', '2', '1399'))
        self.assertEqual(again['hash'], e['hash'])          # the existing job stands in for it
        self.assertEqual(m['quality'], '1080p')
        self.assertEqual(self.told[0], ('Queued for Google Drive', 'Dune · AllDebrid → Drive → Prepare'))
        self.assertEqual(self.told[1][1].split(' · ')[0], 'Show')  # season/episode label follows

    def test_uploads_paused_is_said(self):
        queue = d.make_queue(self.p, notice=lambda a, b: self.told.append((a, b)), paused=lambda: True)
        queue(row('a', '1080p', 3), movie(), '')
        self.assertEqual(self.told[0][0], 'Queued · uploads paused')


class Glue(unittest.TestCase):
    """start_one / start_season: what download.py calls. True = handled here; False = carry on with Elementum's route exactly as before."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.told, self.closed = [], []
        self.pool = [Service(cached=[c * 40 for c in 'abcdef'])]

    def tearDown(self):
        self.tmp.cleanup()

    def deps(self, rows_for, answer='1080p', **more):
        state = {'sheet': None}
        return dict({'pool': self.pool, 'search': searching(rows_for), 'profile': self.tmp.name, 'notice': lambda a, b: self.told.append((a, b)),
                     'chooser': ((lambda ranked: answer), (lambda: self.closed.append(1)), state)}, **more)

    def test_one_movie_is_queued_and_the_card_closes(self):
        import debrid_drive
        ok = d.start_one({'type': 'movie'}, self.deps(lambda r: [row('a', '1080p', 3), row('b', '720p', 1)], request=movie()))
        self.assertTrue(ok)
        self.assertEqual(self.closed, [1])
        self.assertEqual(len(debrid_drive.load(self.tmp.name)['jobs']), 1)
        self.assertEqual(self.told[0][0], 'Queued for Google Drive')

    def test_no_service_carries_on_with_elementum_and_still_closes_the_card(self):
        # nothing found WITH a service signed in is handled by the blank card (scripts/test_download_fallback.py), no longer by this hand-back
        self.assertFalse(d.start_one({'type': 'movie'}, self.deps(lambda r: [], request=movie(), pool=[])))
        self.assertFalse(d.start_one({'type': 'movie'}, self.deps(lambda r: [row('a', '1080p', 3)], request=movie(), pool=[])))
        self.assertEqual(self.closed, [1, 1])

    def test_cancel_on_the_card_is_handled_and_queues_nothing(self):
        import debrid_drive
        ok = d.start_one({'type': 'movie'}, self.deps(lambda r: [row('a', '1080p', 3)], answer=p.CANCEL, request=movie()))
        self.assertTrue(ok)
        self.assertEqual(debrid_drive.load(self.tmp.name)['jobs'], [])

    def test_a_crash_inside_never_escapes_and_hands_back_to_elementum(self):
        def boom(request, cancel=None, timeout=0):
            raise RuntimeError('x')
        self.assertFalse(d.start_one({'type': 'movie'}, self.deps(lambda r: [], request=movie(), search=boom)))
        self.assertEqual(self.closed, [1])

    def test_a_season_queues_each_episode_and_tells_once(self):
        import debrid_drive
        have = {1: [row('a', '1080p', 1)], 2: [row('b', '1080p', 1)], 3: []}
        deps = self.deps(lambda r: have.get(int(r['episode']), []), request_for=episode)
        ok = d.start_season({'title': 'Show', 'season': '1', 'tmdb': '1399'}, [1, 2, 3, 4], owned=[4], deps=deps)
        self.assertTrue(ok)
        jobs = debrid_drive.load(self.tmp.name)['jobs']
        self.assertEqual(sorted((j['season'], j['episode']) for j in jobs), [('1', '1'), ('1', '2')])
        self.assertEqual(self.told, [('Show season 1', '2 episodes queued in 1080p \u00b7 not found yet: E03')])
        self.assertEqual(self.closed, [1])

    def test_a_season_with_nothing_and_no_service_hands_back_to_elementum(self):
        deps = self.deps(lambda r: [], request_for=episode, pool=[])
        self.assertFalse(d.start_season({'title': 'Show', 'season': '1', 'tmdb': '1399'}, [1, 2], deps=deps))

    def test_an_episode_whose_request_cannot_be_built_is_left_out_not_fatal(self):
        deps = self.deps(lambda r: [row('a', '1080p', 1)], request_for=lambda n: None if n == 2 else episode(n))
        self.assertEqual(sorted(d.season_requests({'title': 'Show'}, [1, 2, 3], deps)), [1, 3])


class Switch(unittest.TestCase):
    def test_off_by_default_and_on_when_the_skin_setting_is_on(self):
        import p2p_switch
        from unittest import mock
        with mock.patch.object(p2p_switch, 'windows', lambda: True):      # the switch is the PC's
            self.assertFalse(d.enabled(lambda cond: False))
            seen = []
            self.assertTrue(d.enabled(lambda cond: seen.append(cond) or True))
            self.assertIn(d.SWITCH, seen[0])

    def test_a_phone_always_downloads_with_the_app_itself(self):
        import p2p_switch
        from unittest import mock
        with mock.patch.object(p2p_switch, 'windows', lambda: False):
            self.assertTrue(d.enabled(lambda cond: False))


if __name__ == '__main__':
    unittest.main()
