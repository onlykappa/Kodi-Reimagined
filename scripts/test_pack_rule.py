"""Streaming on a phone never fetches a season pack or a film collection; only a stored pack that has the episode is offered, as that one file. Made-up rows, services and clocks; no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import alldebrid
import integrated_stream
import own_pipeline as p
import pack_rule
import provider_fallback
import source_match
import stream_quality

GB = 1 << 30


def episode(season=2, number=48, **more):
    return provider_fallback.request_from_expected(source_match.expected('episode', ['Example Show'], season=season, episode=number, **more), 'stream')


def film(title='Example Film', year=2001):
    return provider_fallback.request_from_expected(source_match.expected('movie', [title], year=year), 'stream')


def row(h, name, quality='1080p', gb=1, seeders=5):
    return {'provider': 'local', 'site': 'a', 'torrent_hash': h * 40, 'quality': quality, 'size': gb * GB, 'seeders': seeders, 'name': name, 'magnet': 'magnet:?xt=urn:btih:' + h * 40}


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


class Service:
    name, label = 'debrid', 'AllDebrid'

    def __init__(self, stored=(), inside=None):
        self.stored, self.asked, self.added, self.inside = set(stored), [], [], inside or {}

    def make(self):
        def cached(hashes):
            self.asked += hashes
            return {h: True for h in hashes if h[0] in self.stored}

        def add(digest):
            self.added.append(digest[0])
            return digest[0], digest[0] in self.stored
        return SimpleNamespace(cached=cached, CHECK_LIMIT=12, add=add, files=lambda ident: self.inside.get(ident, []))


class Phone(unittest.TestCase):
    def setUp(self):
        for target in (patch.object(pack_rule, 'phone', lambda: True), patch.dict(integrated_stream._cooling, clear=True)):
            target.start()
            self.addCleanup(target.stop)


class Names(Phone):
    def test_episodes(self):
        exp = source_match.expected('anime', ['Example Show'], season=2, episode=5, absolute=17)
        anime = provider_fallback.request_from_expected(exp, 'stream')
        for request, name, pack in (
                (episode(), 'Example.Show.S02E48.1080p', False), (episode(), 'Example Show 2x48 720p', False), (episode(), 'Example.Show.S02E47-E48.1080p', False),
                (episode(), 'Example.Show.S02E48-1080p', False), (episode(), 'Example Show S02 Pack/Example.Show.S02E48.mkv', False),
                (episode(), 'Example Show Season 2 Episode 48 720p', False),
                (episode(), 'Example.Show.S02.1080p', True), (episode(), 'Example Show Season 2', True), (episode(), 'Example Show Complete Series', True),
                (episode(), 'Example.Show.S01-S05.1080p', True), (episode(), 'Example.Show.S02E41-E50.1080p', True), (episode(), 'Example.Show.S02E41-S02E50', True), (episode(), 'Example.Show.S02E41-50', True),
                (anime, '[Group] Example Show - 17 [1080p]', False), (anime, '[Group] Example Show S2 - 05 [1080p]', False), (anime, '[Group] Example Show 001-024 [1080p]', True),
                (anime, '[Group] Example Show 01 ~ 24 [1080p]', True)):
            with self.subTest(name):
                self.assertEqual(pack_rule.whole(row('a', name), request), pack)

    def test_long_anime_and_dated_shows(self):
        for season, number in ((21, 1100), (21, 209), (22, 12)):      # TMDb goes on counting, or starts again
            request = provider_fallback.request_from_expected(source_match.expected('anime', ['One Piece'], season=season, episode=number, absolute=1100, show_year=1999), 'stream')
            for name in ('[Group] One Piece - 1100 [1080p]', 'One Piece Episode 1100 1080p', 'One.Piece.E1100.1080p', '[Group] One Piece - 1100 (1920x1080 x264 10-bit)'):
                with self.subTest(name, season=season, number=number):
                    self.assertTrue(provider_fallback.verified([row('a', name)], request, 'local'))
                    self.assertFalse(pack_rule.whole(row('a', name), request))
        daily = provider_fallback.request_from_expected(source_match.expected('episode', ['The Daily Show'], season=31, episode=30, show_year=1996), 'stream')
        self.assertFalse(pack_rule.whole(row('a', 'The.Daily.Show.S31E30.2026.03.04.1080p'), daily))
        self.assertFalse(provider_fallback.verified([row('a', 'The Daily Show 2026.03.04 1080p')], daily, 'local'))      # a date alone was never accepted by the search

    def test_the_card_knows_a_long_show_by_its_number(self):
        """Laptop, 2026-12-31: "Detective Conan - 1100" was taken for a season, so the box showed a file of 0.5 GB that was not stored, and the stored one of 1.4 GB played."""
        import own_pipeline as p
        import stream_quality as q
        request = provider_fallback.request_from_expected(source_match.expected('anime', ['One Piece'], season=21, episode=1100, absolute=1100, show_year=1999), 'stream')
        stored, small, season = row('a', '[Group] One Piece - 1100 [1080p]', gb=1.4), row('b', 'One.Piece.S21E1100.1080p', gb=.5), row('c', '[Group] One Piece 1001-1100 [1080p]', gb=90)
        rows = p.find(request, lambda *a, **k: ('ok', [dict(stored), dict(small), dict(season)], {}))[0]
        self.assertEqual([q.is_pack(i, True) for i in rows], [False, False, True])
        for item, state in zip(rows, (p.CACHED, p.UNCACHED, p.UNCACHED)):
            item['cache'] = state
        self.assertEqual(q.model(rows, episode=True, play=True)[1]['size'], q.gb_text(1.4))

    def test_a_box_stands_for_the_file_that_is_started(self):
        import own_pipeline as p
        import stream_quality as q
        pack, single = dict(row('a', 'Example.Show.S02.1080p', gb=30), cache=p.CACHED), dict(row('b', 'Example.Show.S02E48.1080p', gb=2), cache=p.UNCACHED)
        self.assertIs(q.best_of([pack, single], True, None, True)['1080p'], pack)      # stored: it plays at once, and the box says that it is a pack
        self.assertIs(q.best_of([pack, single], True)['1080p'], single)      # a download takes the single file
        self.assertIs(q.best_of([pack, dict(single, cache=p.CACHED)], True, None, True)['1080p']['cache'], p.CACHED)
        self.assertEqual(q.best_of([pack, dict(single, cache=p.CACHED)], True, None, True)['1080p']['torrent_hash'], single['torrent_hash'])
        self.assertIs(q.best_of([dict(pack, cache=p.UNCACHED), single], True, None, True)['1080p'], single)

    def test_a_show_with_other_numberings(self):
        import anime_match
        exp = source_match.expected('anime', ['Bleach'], tmdb='30984', season=2, episode=48, absolute=414)
        exp['numbering'] = anime_match.alternatives('30984', 2, 48, {1: 366, 2: 50})
        request = provider_fallback.request_from_expected(exp, 'stream')
        for name, pack in (('Bleach S17E48', False), ('Bleach Thousand-Year Blood War - 48', False), ('Bleach The Calamity - 08', False), ('Bleach - 414', False),
                           ('Bleach S17 1080p', True), ('Bleach Thousand-Year Blood War 01-50', True)):
            with self.subTest(name):
                self.assertTrue(source_match.check(name, exp)[0])
                self.assertEqual(pack_rule.whole(row('a', name), request), pack)

    def test_films(self):
        for request, name, pack in (
                (film(), 'Example.Film.2001.1080p', False), (film(), 'Example Film Trilogy 2001-2005 1080p', True), (film(), 'Example Film Collection 1080p', True),
                (film(), 'Example.Film.2001.Criterion.Collection.1080p', False), (film('The Example Saga: Dawn', 2009), 'The.Example.Saga.Dawn.2009.1080p', False)):
            with self.subTest(name):
                self.assertEqual(pack_rule.whole(row('a', name), request), pack)


class Play(Phone):
    def play(self, rows, request, stored=(), choose=None, resolve=None, clock=None, inside=None, **more):
        self.service, self.shown, self.tried = Service(stored, inside), [], []

        def pick(ranked):
            self.shown += ranked
            return choose

        def link(item, request_, token, cancel=None, timeout=0):
            self.tried.append(item['torrent_hash'][0])
            return resolve(item, timeout) if resolve else 'https://h/v'
        search = lambda request_, cancel=None, timeout=0: ('ok', [dict(r) for r in rows], {'a': 'ok'})
        return p.run(request, search, [self.service], 't', link, choose=pick, clock=clock or Clock(), log=lambda text: None, refused=p.Refusals('x'), **more)

    PACKS = [row('a', 'Example.Show.S02.1080p', gb=70, seeders=9), row('b', 'Example Show Season 2', 'sd', 10)]

    def files(self, first, last, size=GB):
        return [('Example.Show.S02E%02d.mkv' % n, size, 'L%d' % n) for n in range(first, last + 1)]

    def test_packs_that_are_not_stored_end_at_once_and_none_is_fetched(self):
        result = self.play(self.PACKS, episode(), kick=self.fail, probe=self.fail)
        self.assertEqual((result.kind, result.why), (p.NONE, 'no_sources'))
        self.assertEqual((sorted(h[0] for h in self.service.asked), self.service.added, self.shown, self.tried), (['a', 'b'], [], [], []))

    def test_a_stored_pack_without_the_episode_is_not_offered(self):
        result = self.play(self.PACKS, episode(), stored=('b',), inside={'b': self.files(1, 47)})
        self.assertEqual((result.kind, self.shown, self.tried), (p.NONE, [], []))

    def test_a_stored_pack_with_the_episode_is_offered_as_that_file(self):
        result = self.play(self.PACKS, episode(), stored=('b',), inside={'b': self.files(1, 50)})
        self.assertEqual((result.kind, self.tried), (p.PLAY, ['b']))
        cards = {c['key']: c for c in stream_quality.model(self.shown, episode=True)}
        self.assertEqual((cards['1080p']['found'], cards['sd']['found'], cards['sd']['size']), (False, True, stream_quality.gb_text(1.0)))

    def test_a_stored_single_episode_means_no_pack_is_asked_about(self):
        self.play(self.PACKS + [row('c', 'Example.Show.S02E48.720p', '720p')], episode(), stored=('b', 'c'))
        self.assertEqual((self.service.asked, self.service.added, self.tried), (['c' * 40], [], ['c']))

    def test_no_pack_is_asked_about_during_a_cooldown_and_only_a_few_ever(self):
        many = [row('%x' % n, 'Example.Show.S02.%s' % n) for n in range(12)]
        self.play(many, episode())
        self.assertEqual(len(self.service.asked), 3)
        integrated_stream.cooled('debrid')
        self.play(many, episode())
        self.assertEqual(self.service.asked, [])

    def test_the_page_saves_the_file_and_an_old_answer_does_not_bring_the_pack_back(self):
        import tempfile
        import own_prefetch as pf
        values = {'type': 'episode', 'tmdb': '1', 'season': '2', 'episode': '48', 'title': 'Example Show'}
        with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, {'swarm_scan': SimpleNamespace(scan=lambda rows: None)}):
            clock = Clock()
            clock.now = 1000
            store = pf.Store(folder, clock)
            service = Service(('b',), {'b': self.files(1, 50)})
            search = lambda request, cancel=None, timeout=0: ('ok', [dict(r) for r in self.PACKS], {'a': 'ok'})
            self.assertTrue(pf.prefetch(values, store, lambda v: dict(episode(), imdb='tt1'), search, [service], lambda: False, lambda text: None, refused=p.Refusals('x')))
            rows = pf.take(values, store)
            self.assertEqual([(r['torrent_hash'][0], r['size'], r['file']) for r in rows], [('b', GB, True)])
            self.assertEqual(pack_rule.streamable(rows, episode()), rows)
            clock.now += pf.RECHECK + 1
            self.assertIsNone(pf.take(values, store, request=episode()))      # an old list of packs only: searched again

    def test_a_single_episode_is_offered_and_the_pack_quality_stays_grey(self):
        rows = [row('a', 'Example.Show.S02.2160p', '4k', 70), row('b', 'Example.Show.S02E48.1080p', '1080p', 1)]
        result = self.play(rows, episode(), stored=('a', 'b'))
        self.assertEqual((result.kind, self.tried, self.service.asked), (p.PLAY, ['b'], ['b' * 40]))
        cards = {c['key']: c for c in stream_quality.model(self.shown, episode=True)}
        self.assertEqual((cards['4k']['found'], cards['1080p']['found'], cards['1080p']['top']), (False, True, True))
        self.assertNotIn('Season', cards['1080p']['size'])

    def test_a_collection_is_not_offered_for_its_film(self):
        rows = [row('a', 'Example Film Collection 1080p', gb=30), row('b', 'Example.Film.2001.720p', '720p', 3)]
        self.assertEqual((self.play(rows, film(), stored=('a', 'b')).kind, self.tried), (p.PLAY, ['b']))

    def test_on_windows_the_same_for_a_film_and_an_episode_may_come_out_of_its_season(self):
        with patch.object(pack_rule, 'phone', lambda: False):
            result = self.play([row('a', 'Example Film Collection 1999-2004 1080p', gb=40), row('b', 'Example.Film.2001.720p')], film(), stored=('a', 'b'), choose=p.CANCEL)
            self.assertEqual([i['torrent_hash'][0] for i in self.shown], ['b'])
            self.play([row('a', 'Example.Show.S02.1080p', gb=70)], episode(), stored=('a',), choose=p.CANCEL)
            self.assertEqual([i['torrent_hash'][0] for i in self.shown], ['a'])

    def test_a_stored_collection_gives_the_film_itself_not_the_largest_file(self):
        rows = [row('a', 'Example Film 2001-2005 Trilogy 1080p', gb=30)]
        films = [('Set/Example.Film.2.2004.mkv', 9 * GB, 'two'), ('Set/Example.Film.2001.mkv', 2 * GB, 'one'), ('Set/Other.2009.mkv', 8 * GB, 'x')]
        result = self.play(rows, film(), stored=('a',), inside={'a': films})
        self.assertEqual((result.kind, result.item['size']), (p.PLAY, 2 * GB))
        api = SimpleNamespace(add=lambda digest: (1, True), files=lambda ident: films, unlock=lambda link: ('https://h/' + link, '', 1))
        self.assertEqual(integrated_stream.resolve(result.item, dict(film(), streaming=True), 't', api=api), 'https://h/one')
        self.assertEqual(self.play(rows, film(), stored=('a',), inside={'a': films[:1] + films[2:]}).kind, p.NONE)

    def test_a_stored_pack_plays_before_a_single_that_must_be_fetched(self):
        rows = self.PACKS + [row('c', 'Example.Show.S02E48.1080p')]
        result = self.play(rows, episode(), stored=('b',), inside={'b': self.files(1, 50)})
        self.assertEqual((result.kind, self.tried), (p.PLAY, ['b']))

    def test_what_is_not_stored_is_taken_off_the_account_again(self):
        import json
        calls = []

        def request(method, url, data=None, headers=None, timeout=30):
            calls.append((url.split('?')[0].rsplit('/', 1)[-1], data))
            magnets = [{'hash': h, 'ready': False, 'id': n} for n, h in enumerate((data or {}).get('magnets[]') or [])]
            return json.dumps({'status': 'success', 'data': {'magnets': magnets}}).encode()
        client = alldebrid.AllDebrid('t', request=request)
        service = SimpleNamespace(name='debrid', label='AllDebrid', make=lambda: client)
        with patch('threading.Thread', lambda target, daemon=None, args=(): SimpleNamespace(start=lambda: target(*args), join=lambda *a: None)):
            got = pack_rule.stored_packs([dict(i) for i in self.PACKS], dict(episode(), streaming=True), [service], lambda rows: p.check(rows, [service], log=lambda text: None))
        self.assertEqual(got, [])
        self.assertEqual([name for name, _ in calls], ['upload', 'delete', 'delete'])

    def real_debrid(self, ready=(), mine=(), last=50):
        import more_stream
        account, calls = {n: dict(i, id=n) for n, i in enumerate(mine, 100)}, []

        class Client:
            sleep = staticmethod(lambda seconds: None)
            torrents = lambda self: list(account.values())
            info = lambda self, ident: account[int(ident)]

            def add_magnet(self, magnet):
                h = magnet[-40:]
                calls.append('add ' + h[0])
                account[len(calls)] = {'id': len(calls), 'hash': h, 'status': 'downloaded' if h[0] in ready else 'downloading',
                                       'files': [{'selected': 1, 'path': '/Example.Show.S02E%02d.mkv' % n, 'bytes': GB} for n in range(1, last + 1)], 'links': ['L%d' % n for n in range(1, last + 1)]}
                return str(len(calls))

            def delete(self, ident):
                calls.append('delete ' + account.pop(int(ident))['hash'][0])
        service = SimpleNamespace(name='realdebrid', label='Real-Debrid', make=lambda: more_stream.RealDebridApi(Client()), down=lambda: False, failover=lambda error: False)
        return service, account, calls

    def packs_there(self, service, rows=None, pool=None):
        pool = pool or [service]
        return pack_rule.stored_packs([dict(r) for r in rows or self.PACKS], dict(episode(), streaming=True), pool, lambda found: p.check(found, pool, log=lambda text: None))

    def test_real_debrid_a_ready_pack_is_offered_and_nothing_stays_in_the_account(self):
        service, account, calls = self.real_debrid(ready='b')
        got = self.packs_there(service)
        self.assertEqual([(i['torrent_hash'][0], i['size'], i['cache'], i['cache_service']) for i in got], [('b', GB, p.CACHED, 'realdebrid')])
        self.assertEqual((account, sorted(calls)), ({}, ['add a', 'add b', 'delete a', 'delete b']))
        self.assertEqual(pack_rule.streamable(got, episode()), got)

    def test_real_debrid_two_packs_at_most_and_none_beside_a_single_episode(self):
        service, account, calls = self.real_debrid()
        self.assertEqual(self.packs_there(service, [row('%x' % n, 'Example.Show.S02.%s' % n) for n in range(6)]), [])
        self.assertEqual((account, len([c for c in calls if c.startswith('add')])), ({}, 2))
        del calls[:]
        self.packs_there(service, self.PACKS + [row('c', 'Example.Show.S02E48.1080p')])
        self.assertEqual(calls, [])

    def test_real_debrid_a_pack_without_the_episode_is_removed(self):
        service, account, calls = self.real_debrid(ready='ab', last=47)
        self.assertEqual((self.packs_there(service), account), ([], {}))

    def test_real_debrid_the_persons_own_torrents_are_never_added_or_removed(self):
        files = {'files': [{'selected': 1, 'path': '/Example.Show.S02E48.mkv', 'bytes': GB}], 'links': ['L']}
        mine = [dict(files, hash='a' * 40, status='downloading'), dict(files, hash='B' * 40, status='downloaded')]
        service, account, calls = self.real_debrid(mine=mine)
        self.assertEqual([i['torrent_hash'][0] for i in self.packs_there(service)], ['b'])
        self.assertEqual((calls, len(account)), ([], 2))

    def test_real_debrid_a_list_that_cannot_be_read_means_no_look(self):
        import more_stream
        service, account, calls = self.real_debrid(ready='ab')
        client = service.make().client
        client.torrents = lambda: (_ for _ in ()).throw(more_stream.Busy('x'))
        service.make = lambda: more_stream.RealDebridApi(client)
        self.assertEqual((self.packs_there(service), calls), ([], []))

    def test_a_pack_is_played_only_where_it_is_ready(self):
        service, account, calls = self.real_debrid(ready='b')
        first = SimpleNamespace(name='torbox', label='TorBox', make=lambda: SimpleNamespace(cached=lambda hashes: {}, add=self.fail), down=lambda: False, failover=lambda error: False)
        got = self.packs_there(service, pool=[first, service])
        make = service.make

        def playing():
            api = make()
            api.unlock = lambda link: ('https://h/' + link, '', 1)
            return api
        service.make = playing
        self.assertEqual(integrated_stream.resolve(got[0], dict(episode(), streaming=True), 't', pool=[first, service]), 'https://h/rd:L48')

    def test_a_saved_list_with_packs(self):
        saved = [dict(row('a', 'Example.Show.S02.1080p'), cache=p.UNCHECKED, file=True), dict(row('b', 'Example.Show.S02E48.720p', '720p'), cache=p.CACHED)]
        self.assertEqual((self.play([], episode(), saved=saved).kind, self.tried), (p.PLAY, ['b']))

    def test_the_pc_and_downloads_keep_every_row(self):
        import own_download
        rows = [row('a', 'Example.Show.S02.1080p')]
        with patch.object(pack_rule, 'phone', lambda: False):
            self.assertEqual((self.play(rows, episode(), stored=('a',)).kind, self.tried), (p.PLAY, ['a']))
        import inspect
        self.assertNotIn('pack_rule', inspect.getsource(own_download))

    def test_one_end_for_the_whole_play(self):
        clock, limits = Clock(), []

        def slow(item, timeout):
            limits.append(timeout)
            clock.now += timeout
            raise TimeoutError()
        rows = [row(h, 'Example.Show.S02E48.%s' % q, q) for h, q in zip('abcdef', ('1080p', '1080p', '1080p', '720p', '720p', '720p'))]
        result = self.play(rows, episode(), stored='abcdef', choose='1080p', resolve=slow, clock=clock)
        self.assertNotEqual(result.kind, p.PLAY)
        self.assertLessEqual(clock.now, p.PHONE_SECONDS)
        self.assertEqual(len(self.tried), len(set(self.tried)))

    def test_rows_the_check_answered_are_not_added_again_to_look(self):
        asked = []
        rows = [row('a', 'Example.Show.S02E48.1080p')]
        self.play(rows, episode(), probe=lambda *a: asked.append(1))
        self.assertEqual(asked, [])


class Cooldown(Phone):
    class Api:
        def __init__(self, adds, code=None):
            self.adds, self.code = adds, code

        def add(self, digest):
            self.adds.append(digest)
            if self.code:
                raise alldebrid.Problem('x', self.code)
            return 1, True

        def files(self, ident):
            return [('Example.Show.S02E48.mkv', 1, 'L')]

        def unlock(self, link):
            return 'https://h/' + link, '', 1

    def service(self, name, adds, code=None):
        import debrid_account
        return SimpleNamespace(name=name, label=name, make=lambda: self.Api(adds, code), down=lambda: False, outcome=debrid_account.outcome_for,
                               failover=lambda e: debrid_account.outcome_for(e) in __import__('debrid_pick').FAILOVER)

    def test_the_first_answer_ends_the_adds_and_the_other_service_goes_on(self):
        one, two = [], []
        pool = [self.service('debrid', one, alldebrid.COOLDOWN), self.service('torbox', two)]
        request = dict(episode(), streaming=True)
        for h in 'abc':
            self.assertEqual(integrated_stream.resolve(row(h, 'Example.Show.S02E48.1080p'), request, 't', pool=pool), 'https://h/L')
        self.assertEqual((len(one), len(two)), (1, 3))
        with self.assertRaises(alldebrid.Busy) as caught:
            integrated_stream.resolve(row('d', 'Example.Show.S02E48.1080p'), request, 't', pool=pool[:1])
        self.assertEqual(caught.exception.code, alldebrid.COOLDOWN)
        self.assertEqual(len(one), 1)

    def test_a_download_adds_as_before(self):
        one = []
        for h in 'ab':
            with self.assertRaises(alldebrid.Problem):
                integrated_stream.resolve(row(h, 'Example.Show.S02E48.1080p'), episode(), 't', pool=[self.service('debrid', one, alldebrid.COOLDOWN)])
        self.assertEqual(len(one), 2)

    def test_other_problems_do_not_stop_the_adds(self):
        one = []
        for h in 'ab':
            with self.assertRaises(alldebrid.Problem):
                integrated_stream.resolve(row(h, 'Example.Show.S02E48.1080p'), dict(episode(), streaming=True), 't', pool=[self.service('debrid', one, 'MAGNET_INVALID_URI')])
        self.assertEqual(len(one), 2)

    def test_the_answer_to_the_check_counts_too(self):
        import json
        body = json.dumps({'status': 'success', 'data': {'magnets': [{'error': {'code': alldebrid.COOLDOWN, 'message': 'x'}}]}}).encode()
        client = alldebrid.AllDebrid('t', request=lambda *a, **k: body)
        p.check([row('a', 'Example.Show.S02E48.1080p')], [SimpleNamespace(name='debrid', label='AllDebrid', make=lambda: client)], log=lambda text: None)
        self.assertIn('debrid', integrated_stream._cooling)

    def test_why_a_file_was_not_found_is_in_the_log_without_names(self):
        lines = []
        api = self.Api([])
        api.files = lambda ident: [('Example.Show.S02E47.mkv', 1, 'L')]
        with self.assertRaises(ValueError):
            integrated_stream.resolve(row('a', 'Example.Show.S02E48.1080p'), episode(), 't', api=api, log=lines.append)
        said = [x for x in lines if 'no file in it is the episode asked for (1 files)' in x]
        self.assertTrue(said)
        self.assertNotIn('Example', ' '.join(lines))


if __name__ == '__main__':
    unittest.main()
