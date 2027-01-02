"""own_pipeline / own_play: the awkward cases (review of the own movie and TV pipeline). Host only: no site, no Kodi. Each test names the case."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'scripts'))
import own_pipeline as p  # noqa: E402
from test_own_pipeline import Service, row  # noqa: E402


def search_of(rows):
    return lambda request, cancel=None, timeout=0: ('ok', list(rows), {})


class Cache(unittest.TestCase):
    def test_a_service_that_cannot_check_keeps_rows_the_other_one_says_are_not_cached(self):
        # AllDebrid has no availability call, TorBox does: "not cached at TorBox" says nothing about AllDebrid, so the row must stay playable in the quick pass.
        rows = [row('a', '1080p', 2, 5)]
        p.check(rows, [Service('debrid'), Service('torbox', cached=set())], log=lambda t: None)
        self.assertEqual(rows[0]['cache'], p.UNCHECKED)

    def test_a_row_without_a_hash_is_not_called_uncached(self):
        rows = [dict(row('a', '1080p', 2, 5), torrent_hash='')]
        p.check(rows, [Service('torbox', cached=set())], log=lambda t: None)
        self.assertNotEqual(rows[0]['cache'], p.UNCACHED)

    def test_no_hashes_at_all_asks_nobody(self):
        asked = []

        class Spy(Service):
            def make(self):
                api = Service.make(self)
                real = api.client.cached
                api.client.cached = lambda hashes: asked.append(list(hashes)) or real(hashes)
                return api
        rows = [dict(row('a', '1080p', 2, 5), torrent_hash='')]
        p.check(rows, [Spy('torbox', cached=set())], log=lambda t: None)
        self.assertEqual(asked, [])


class Logs(unittest.TestCase):
    def test_a_long_odd_release_name_and_a_magnet_never_reach_a_log_line(self):
        name = 'Secret.Release.Name.' + 'x' * 400 + '.1080p'
        rows = [dict(row('a', '1080p', 2, 5), name=name, site='Some Site/with spaces')]
        lines = []
        calls = []

        def resolve_fn(item, request, token, cancel=None, timeout=0):
            calls.append(timeout)
            raise OSError('https://host/path?token=SECRET ' + item['magnet'])
        pool = [Service('torbox', cached={'a' * 40})]
        p.run({'media_type': 'movie'}, search_of(rows), pool, 'TOKEN', resolve_fn, log=lines.append)
        text = '\n'.join(lines)
        for secret in ('Secret.Release', 'SECRET', 'TOKEN', 'magnet', 'a' * 40, 'https://'):
            self.assertNotIn(secret, text)


class Race(unittest.TestCase):
    """When no source is stored, the service fetches several at once (2026-12-08, owner: every source fast, not only the stored ones)."""
    def test_the_group_is_the_best_seeded_in_the_top_quality(self):
        rows = [dict(row(c, q, 2, n), cache=p.UNCACHED) for c, q, n in (('a', '1080p', 1), ('b', '1080p', 300), ('c', '720p', 900), ('d', '1080p', 0), ('e', '1080p', 40))]
        self.assertEqual([i['torrent_hash'][0] for i in p.race_group(rows)], ['b', 'e', 'd'])
        self.assertEqual([i['torrent_hash'][0] for i in p.race_group(rows, skip={p._key(rows[1])})], ['e', 'd', 'a'])

    def test_a_short_quality_is_topped_up_from_the_rest(self):
        rows = [dict(row(c, q, 2, 5), cache=p.UNCACHED) for c, q in (('a', '1080p'), ('b', '720p'), ('c', '720p'))]
        self.assertEqual([i['torrent_hash'][0] for i in p.race_group(rows)], ['a', 'b', 'c'])

    def test_the_first_link_wins_and_the_others_are_told_to_stop(self):
        import threading
        rows = [dict(row(c, '1080p', 2, n), cache=p.UNCACHED) for c, n in (('a', 5), ('b', 80), ('c', 30))]
        stopped = []

        def resolve_fn(item, request, token, cancel=None, timeout=0):
            h = item['torrent_hash'][0]
            if h == 'e':
                return ''
            if h == 'b':
                return 'https://cdn/b.mkv'
            while not cancel():
                threading.Event().wait(0.01)
            stopped.append(h)
            import provider_fallback
            raise provider_fallback.Canceled('stop')
        r = p.resolve(rows, {}, 't', resolve_fn, prepare=True, log=lambda t: None)
        self.assertEqual((r.kind, r.url), (p.PLAY, 'https://cdn/b.mkv'))
        for _ in range(100):
            if len(stopped) == 2:
                break
            threading.Event().wait(0.02)
        self.assertEqual(sorted(stopped), ['a', 'c'])

    def test_nothing_ready_in_time_moves_to_peers_and_the_fetches_go_on(self):
        import threading
        rows = [row(c, '1080p', 2, 9) for c in 'ab']
        old = p.RACE_SECONDS
        p.RACE_SECONDS = 0.3
        release, seen = threading.Event(), []
        try:
            def resolve_fn(item, request, token, cancel=None, timeout=0):
                release.wait(2)
                seen.append(cancel())          # still allowed to run after the hand-over
                raise TimeoutError('slow')
            flags, lines = [], []
            result = p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached=set())], 't', resolve_fn, preparing=flags.append, log=lines.append)
            release.set()
        finally:
            p.RACE_SECONDS = old
        self.assertEqual((result.kind, result.why), (p.NO_SERVICE, 'slow_fetch'))
        self.assertEqual(len(result.candidates), 2)
        self.assertEqual(flags[-1], False)
        self.assertTrue(any('go on and the play moves to peers' in t for t in lines))
        threading.Event().wait(0.2)
        self.assertEqual(seen, [False, False])

    def test_a_chosen_quality_that_is_only_fetchable_falls_to_a_stored_row_of_another_quality_before_peers(self):
        # (Sir, 2026-12-30: only a smaller one; the qualities of the log are swapped here.) PC log 2026-12-12: 720p chosen, every 720p row unstored on the service (zero seeders), a stored 1080p sat unused and the play waited 104 s.
        import threading
        rows = [row(c, '1080p', 1, 9 - i) for i, c in enumerate('abc')] + [row('d', '720p', 2, 5)]
        old = (p.RACE_SECONDS, p.RACE_STORED_SECONDS)
        p.RACE_SECONDS = p.RACE_STORED_SECONDS = 0.3
        release, lines = threading.Event(), []
        try:
            def resolve_fn(item, request, token, cancel=None, timeout=0):
                if item['torrent_hash'] == 'd' * 40:
                    return 'https://h/720.mkv'
                release.wait(2)
                raise TimeoutError('slow')
            pool = [Service('debrid', cached={'d' * 40})]
            result = p.run({'media_type': 'movie'}, search_of(rows), pool, 't', resolve_fn, choose=lambda ranked: '1080p', log=lines.append)
            release.set()
        finally:
            p.RACE_SECONDS, p.RACE_STORED_SECONDS = old
        self.assertEqual(result.kind, p.PLAY)
        self.assertEqual((result.quality, result.wanted), ('720p', '1080p'))
        self.assertTrue(any('still fetching' in t and 'another quality' in t for t in lines))

    def test_a_chosen_quality_the_service_does_not_hold_is_asked_together_and_raced_briefly_when_another_quality_is_stored(self):
        # PC log 2026-12-12, second run: three unchecked 720p rows waited 8.4 s each in turn, then a 30 s race, 64 s in all, with stored 1080p unused.
        # The first probe covers eight rows; ten 720p rows leave three nobody asked about.
        import threading
        hashes = 'abcdefghij'
        rows = [row(c, '1080p', 1, 20 - i) for i, c in enumerate(hashes)] + [row('z', '720p', 2, 5)]
        old = (p.RACE_STORED_SECONDS, p.RACE_SECONDS)
        p.RACE_STORED_SECONDS, p.RACE_SECONDS = 0.3, 30
        release, lines, asked, waits = threading.Event(), [], [], []
        try:
            def resolve_fn(item, request, token, cancel=None, timeout=0):
                waits.append(timeout)
                if item['torrent_hash'] == 'z' * 40:
                    return 'https://h/720.mkv'
                release.wait(2)
                raise TimeoutError('slow')
            def probe(item, request, token):
                asked.append(item['torrent_hash'][0])
                return item['torrent_hash'][0] == 'z'
            result = p.run({'media_type': 'movie'}, search_of(rows), [Service('debrid')], 't', resolve_fn, choose=lambda ranked: '1080p', log=lines.append, probe=probe)
            release.set()
        finally:
            p.RACE_STORED_SECONDS, p.RACE_SECONDS = old
        self.assertEqual(result.kind, p.PLAY)
        self.assertEqual((result.quality, result.wanted), ('720p', '1080p'))
        self.assertEqual(sorted(asked), sorted(hashes + 'z'))            # every 720p row was asked about, none twice
        self.assertNotIn(p.UNCHECKED_SECONDS, waits)                     # none was waited for on its own
        self.assertTrue(any('prepare state=preparing race' in t and 'first=0s' in t for t in lines))    # the race was the short one

    def test_the_chosen_quality_keeps_the_long_race_when_nothing_else_is_stored(self):
        import threading
        rows = [row(c, '720p', 1, 9 - i) for i, c in enumerate('abc')] + [row('d', '1080p', 2, 5)]
        old = (p.RACE_STORED_SECONDS, p.RACE_SECONDS)
        p.RACE_STORED_SECONDS, p.RACE_SECONDS = 0.1, 1.2
        release, lines = threading.Event(), []
        try:
            def resolve_fn(item, request, token, cancel=None, timeout=0):
                release.wait(2)
                raise TimeoutError('slow')
            p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached=set())], 't', resolve_fn, choose=lambda ranked: '720p', log=lines.append, probe=lambda i, r, t: False)
            release.set()
        finally:
            p.RACE_STORED_SECONDS, p.RACE_SECONDS = old
        self.assertTrue(any('prepare state=preparing race' in t and 'first=1s' in t for t in lines))

    def test_a_chosen_quality_that_is_only_fetchable_still_goes_to_peers_when_nothing_is_stored(self):
        import threading
        rows = [row(c, '720p', 1, 9 - i) for i, c in enumerate('abc')] + [row('d', '1080p', 2, 5)]
        old = p.RACE_SECONDS
        p.RACE_SECONDS = 0.3
        release = threading.Event()
        try:
            def resolve_fn(item, request, token, cancel=None, timeout=0):
                release.wait(2)
                raise TimeoutError('slow')
            result = p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached=set())], 't', resolve_fn, choose=lambda ranked: '720p', log=lambda t: None)
            release.set()
        finally:
            p.RACE_SECONDS = old
        self.assertEqual((result.kind, result.why), (p.NO_SERVICE, 'slow_fetch'))

    def test_a_peerless_title_fails_fast_when_every_fetch_is_refused(self):
        rows = [row(c, '1080p', 2, 9) for c in 'ab']

        def resolve_fn(item, request, token, cancel=None, timeout=0):
            raise RuntimeError('could not fetch')
        result = p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached=set())], 't', resolve_fn, log=lambda t: None)
        self.assertEqual(result.kind, p.FAILED)


class Kick(unittest.TestCase):
    def test_nothing_stored_starts_the_best_group_before_the_sheet_answers(self):
        import threading
        rows = [row(c, '1080p', 2, n) for c, n in (('a', 3), ('b', 90), ('c', 40), ('d', 1))]
        started, order = [], []
        gate = threading.Event()

        def choose(ranked):
            order.append('sheet')
            gate.wait(1)
            return p.CANCEL

        def kick(item, request, token):
            started.append(item['torrent_hash'][0])
            if len(started) == 3:
                gate.set()
        result = p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached=set())], 't', lambda *a, **k: '', choose=choose, kick=kick, log=lambda t: None)
        self.assertEqual(result.kind, p.CANCELED)
        self.assertEqual(sorted(started), ['a', 'b', 'c'])           # width 3, the best-seeded three of the best quality

    def test_a_stored_title_starts_nothing(self):
        rows = [row('a', '1080p', 2, 5)]
        started = []
        p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached={'a' * 40})], 't', lambda *a, **k: 'https://h/v.mkv', kick=lambda *a: started.append(a), log=lambda t: None)
        self.assertEqual(started, [])


class PeerCheck(unittest.TestCase):
    """Owner, log 1fecf60d: every source was uncached with no peers, yet the sheet offered 1080p and the play then found nobody. Sources nobody shares are not offered."""
    class Scan:
        def __init__(self, nobody):
            self.nobody = nobody

        def scan(self, items):
            return {i['torrent_hash']: ((0, 0) if i['torrent_hash'][0] in self.nobody else (4, 2)) for i in items}

        def apply(self, items, found):
            import swarm_scan
            return swarm_scan.apply(items, found)

    def test_a_quality_nobody_shares_is_not_offered(self):
        rows = [row('a', '1080p', 2, 1), row('b', '720p', 1, 1)]
        offered = []
        p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached=set())], 't', lambda *a, **k: '', choose=lambda ranked: offered.append([i['quality'] for i in ranked]) or p.CANCEL,
              scan=self.Scan({'a'}), log=lambda t: None)
        self.assertEqual(offered, [['720p']])

    def test_a_swarm_only_the_dht_knows_is_offered(self):
        rows = [row('a', '1080p', 2, 1), row('b', '720p', 1, 1)]
        offered, rescued = [], []

        class WithDht(self.Scan):
            def rescue(self, items):
                rescued.append([i['torrent_hash'][0] for i in items if i.get('dead')])
                import dht_peers
                return dht_peers.rescue(items, find=lambda h, t: {1, 2, 3} if h[0] == 'a' else set())
        p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached=set())], 't', lambda *a, **k: '', choose=lambda ranked: offered.append([i['quality'] for i in ranked]) or p.CANCEL,
              scan=WithDht({'a', 'b'}), log=lambda t: None)
        self.assertEqual((rescued, offered), ([['a', 'b']], [['1080p']]))

    def test_nobody_anywhere_is_no_peers_and_never_reaches_the_sheet(self):
        rows = [row('a', '1080p', 2, 1), row('b', '720p', 1, 1)]
        asked = []
        result = p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached=set())], 't', lambda *a, **k: '', choose=lambda r: asked.append(1),
                       scan=self.Scan({'a', 'b'}), log=lambda t: None)
        self.assertEqual((result.kind, result.why, asked), (p.NONE, 'no_peers', []))

    def test_a_stored_source_means_no_check_and_a_failing_check_keeps_everything(self):
        rows = [row('a', '1080p', 2, 1)]
        called = []

        class Spy(self.Scan):
            def scan(self, items):
                called.append(1)
                raise OSError('x')
        p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached={'a' * 40})], 't', lambda *a, **k: 'https://h/v.mkv', scan=Spy(set()), log=lambda t: None)
        self.assertEqual(called, [])
        offered = []
        p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached=set())], 't', lambda *a, **k: '', choose=lambda r: offered.append(len(r)) or p.CANCEL, scan=Spy(set()), log=lambda t: None)
        self.assertEqual(offered, [1])


class Failures(unittest.TestCase):
    def test_a_cancel_during_the_preparing_wait_stops_and_does_not_try_again(self):
        rows = [row('a', '1080p', 2, 5), row('b', '720p', 1, 5)]
        state = {'n': 0}

        def resolve_fn(item, request, token, cancel=None, timeout=0):
            state['n'] += 1
            if timeout == p.PREPARE_SECONDS:
                import provider_fallback
                raise provider_fallback.Canceled('stop')
            raise OSError('x')
        flags = []
        result = p.run({'media_type': 'movie'}, search_of(rows), [Service('torbox', cached=set())], 't', resolve_fn, preparing=flags.append)
        self.assertEqual(result.kind, p.CANCELED)
        self.assertEqual(flags[-1], False)                       # the progress box is always closed

    def test_both_services_down_ends_as_failed_not_an_exception(self):
        rows = [row('a', '1080p', 2, 5)]
        pool = [Service('debrid'), Service('torbox', cached=set(), boom=True)]

        def resolve_fn(item, request, token, cancel=None, timeout=0):
            raise OSError('down')
        result = p.run({'media_type': 'movie'}, search_of(rows), pool, 't', resolve_fn)
        self.assertIn(result.kind, (p.FAILED, p.NONE))

    def test_an_empty_search_with_services_signed_in_is_none(self):
        result = p.run({'media_type': 'movie'}, search_of([]), [Service('torbox', cached=set())], 't', lambda *a, **k: 'x')
        self.assertEqual((result.kind, result.why), (p.NONE, 'no_sources'))

    def test_a_search_that_raises_is_none_not_an_exception(self):
        # independent_sites.search_all catches per site, but a failure above it must still not escape to the phone as a traceback with no play result.
        def boom(request, cancel=None, timeout=0):
            raise RuntimeError('search broke')
        result = p.run({'media_type': 'movie'}, boom, [Service('torbox', cached=set())], 't', lambda *a, **k: 'x')
        self.assertEqual(result.kind, p.FAILED)

    def test_the_best_row_with_no_service_comes_back_for_the_peer_offer(self):
        rows = [row('a', '720p', 1, 5), row('b', '1080p', 2, 5)]
        result = p.run({'media_type': 'movie'}, search_of(rows), [], '', lambda *a, **k: 'x')
        self.assertEqual((result.kind, result.item['quality']), (p.NO_SERVICE, '1080p'))


class Requests(unittest.TestCase):
    def test_movie_without_a_year_and_episode_without_a_tmdb_id_do_not_raise(self):
        for values in ({'type': 'movie', 'title': 'Heat'}, {'type': 'episode', 'title': 'Show', 'season': '1', 'episode': '2'},
                       {'type': 'episode', 'title': 'Show', 'season': '0', 'episode': '1', 'tmdb': '5'},
                       {'type': 'episode', 'title': 'Show', 'absolute': '54', 'tmdb': '5', 'anime': '1'},
                       {'type': 'movie', 'title': ''}, {'type': 'bogus', 'title': 'x'}):
            try:
                p.request_from_params(values)
            except Exception as error:   # noqa: BLE001
                self.fail('%r raised %s' % (values, type(error).__name__))

    def test_a_failing_enrich_and_a_failing_offset_are_survived(self):
        def boom(exp):
            raise OSError('tmdb down')
        request = p.request_from_params({'type': 'episode', 'title': 'Show', 'season': '2', 'episode': '9', 'tmdb': '5', 'year': '2017'}, enrich=boom, offset=boom)
        self.assertIsNotNone(request)
        self.assertNotIn('absolute_base', request)


def fake_kodi():
    calls = {'notes': [], 'resolved': [], 'builtins': []}
    xbmc = types.ModuleType('xbmc')
    xbmc.LOGINFO = 1
    xbmc.log = lambda *a, **k: None
    xbmc.executebuiltin = lambda text: calls['builtins'].append(text)

    class Monitor(object):
        def abortRequested(self):
            return False
    xbmc.Monitor = Monitor
    xbmc.Player = lambda: types.SimpleNamespace(play=lambda *a, **k: None)
    gui = types.ModuleType('xbmcgui')
    gui.NOTIFICATION_INFO = 'info'
    gui.ListItem = lambda path='': types.SimpleNamespace(path=path, getVideoInfoTag=lambda: types.SimpleNamespace(
        **{n: (lambda *a, **k: None) for n in ('setMediaType', 'setTvShowTitle', 'setSeason', 'setEpisode', 'setTitle', 'setYear', 'setUniqueIDs', 'setIMDBNumber')}),
        setProperty=lambda *a: None)
    gui.Dialog = lambda: types.SimpleNamespace(notification=lambda title, text, *a: calls['notes'].append(text))
    plug = types.ModuleType('xbmcplugin')
    plug.setResolvedUrl = lambda handle, ok, item: calls['resolved'].append((handle, ok))
    return {'xbmc': xbmc, 'xbmcgui': gui, 'xbmcplugin': plug}, calls


class Main(unittest.TestCase):
    def run_main(self, argv, deps):
        import importlib
        mods, calls = fake_kodi()
        saved = {k: sys.modules.get(k) for k in mods}
        sys.modules.update(mods)
        try:
            import own_play
            importlib.reload(own_play)
            error = None
            try:
                result = own_play.main(argv, deps)
            except Exception as caught:   # noqa: BLE001
                result, error = None, caught
            return result, calls, error
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v

    def deps(self, **more):
        base = {'search': search_of([row('a', '1080p', 2, 5)]), 'pool': [Service('torbox', cached={'a' * 40})], 'token': 't',
                'resolve': lambda item, request, token, cancel=None, timeout=0: 'https://x/y.mkv', 'peers': lambda *a: None, 'fallback': lambda v: None,
                'enrich': None, 'offset': lambda exp: None, 'cancel': lambda: False, 'preparing': lambda on: None, 'log': lambda t: None,
                'hosted': lambda request, cancel=None, log=None: None}      # the hosted scan is never really started by these tests (it would ask real sites)
        base.update(more)
        return base

    ARGV = ['plugin://x/', '7', '?action=own_play&type=movie&title=Heat&year=1995&tmdb=949']

    def test_the_log_says_whether_the_handle_was_answered(self):
        lines = []
        self.run_main(self.ARGV, self.deps(log=lines.append))
        self.assertTrue(any('done: handle=yes resolved=yes' in t for t in lines))

    def test_the_peers_route_gets_every_ranked_row_not_only_the_top_one(self):
        got = []
        rows = [row('a', '1080p', 2, 5), row('b', '1080p', 2, 9)]
        import unittest.mock as mock
        switch = types.ModuleType('p2p_switch')      # the peers route is the P2P-on mode: with P2P off and no service the free HTTP route runs instead (test_free_route.py)
        switch.path = lambda profile=None: ''
        switch.on = lambda profile=None: True
        switch.peers = lambda profile=None: False      # the module's own answer where no switch file exists (path ''): no quality card question here
        with mock.patch.dict(sys.modules, {'p2p_switch': switch}):
            self.run_main(self.ARGV, self.deps(pool=[], search=search_of(rows), peers=lambda selected, request, cancel: got.append(selected)))
        self.assertEqual(len(got), 1)
        self.assertEqual(len(got[0]['candidates']), 2)
        self.assertIs(got[0]['candidate'], got[0]['candidates'][0])

    def test_a_cancel_shows_no_empty_notice(self):
        result, calls, error = self.run_main(self.ARGV, self.deps(cancel=lambda: True))
        self.assertIsNone(error)
        self.assertNotIn('', calls['notes'])

    def test_any_failure_inside_the_pipeline_still_resolves_the_handle_and_opens_the_fallback(self):
        opened = []

        def boom(request, cancel=None, timeout=0):
            raise RuntimeError('search broke')
        result, calls, error = self.run_main(self.ARGV, self.deps(search=boom, fallback=opened.append))
        self.assertIsNone(error)                                  # nothing escapes to Kodi
        self.assertEqual(calls['resolved'], [(7, False)])         # the handle is answered (no dead spinner / black screen)
        self.assertEqual(len(opened), 1)                          # and the usual choose-source sheet opens

    def test_nothing_found_the_open_card_says_so_and_no_stream_download_sheet_follows(self):
        # Build 1062 on the phone: the card sat on "Finding sources", then the app hopped back to the Stream/Download question.
        import unittest.mock as mock
        events, opened = [], []

        class Card(object):
            def __init__(self):
                self.state = {}

            def cancelled(self):
                return False

            def end(self, kind):
                events.append(('end', kind))

            def wait_closed(self, *a, **k):
                events.append(('wait',))

            def close(self):
                events.append(('close',))
        card = Card()
        def chooser(*a, **k):
            return (lambda ranked: None), (lambda: events.append(('close',))), {'how': 'picked', 'sheet': card, 'begin': lambda: None}
        mods, calls = fake_kodi()
        saved = {k: sys.modules.get(k) for k in mods}
        sys.modules.update(mods)
        try:
            import importlib
            import own_play
            importlib.reload(own_play)
            with mock.patch.object(own_play, 'make_chooser', chooser):
                own_play.main(self.ARGV, self.deps(search=search_of([]), fallback=opened.append))
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        self.assertEqual(opened, [])                                   # no hop back to the choose-source sheet
        self.assertEqual([e[0] for e in events], ['end', 'wait', 'close'])
        self.assertEqual(events[0], ('end', 'none'))
        self.assertEqual(calls['resolved'], [(7, False)])             # the handle is still answered, after the card was read
        self.assertEqual(calls['notes'], [])                          # and no second message on top

    def test_a_row_the_pipeline_cannot_even_read_still_answers_the_handle(self):
        opened = []
        result, calls, error = self.run_main(self.ARGV, self.deps(search=search_of([None]), fallback=opened.append))
        self.assertIsNone(error)
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertEqual(len(opened), 1)

    def test_a_play_item_that_cannot_be_tagged_still_plays_the_link(self):
        mods, calls = fake_kodi()
        mods['xbmcgui'].ListItem = lambda path='': types.SimpleNamespace(path=path, getVideoInfoTag=lambda: (_ for _ in ()).throw(RuntimeError('tag')),
                                                                         setProperty=lambda *a: None)
        saved = {k: sys.modules.get(k) for k in mods}
        sys.modules.update(mods)
        try:
            import importlib
            import own_play
            importlib.reload(own_play)
            error = None
            try:
                own_play.main(self.ARGV, self.deps())
            except Exception as caught:   # noqa: BLE001
                error = caught
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        self.assertIsNone(error)
        self.assertEqual(calls['resolved'], [(7, True)])

    def test_the_fallback_log_line_is_not_written_when_there_was_no_tmdb_id_to_open(self):
        lines = []
        argv = ['plugin://x/', '7', '?action=own_play&type=movie&title=Heat&year=1995']
        deps = self.deps(search=search_of([]), log=lines.append)
        deps.pop('fallback')
        result, calls, error = self.run_main(argv, deps)
        self.assertEqual(calls['builtins'], [])
        self.assertFalse(any('choose-source sheet opened' in t for t in lines))


class ContinueStore(unittest.TestCase):
    def test_the_entry_is_saved_even_when_the_add_on_folder_does_not_exist_yet(self):
        # On a profile that never ran the watch add-on the first entry was lost and the log still said "recorded".
        import importlib
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            place = lambda path: str(Path(home, path.split('://', 1)[-1]))
            vfs = types.ModuleType('xbmcvfs')
            vfs.translatePath = place
            vfs.exists = lambda path: Path(place(path)).exists()
            vfs.mkdirs = lambda path: Path(place(path)).mkdir(parents=True, exist_ok=True) or True
            kodi = types.ModuleType('xbmcaddon')
            kodi.Addon = lambda ident='': types.SimpleNamespace(getAddonInfo=lambda key: str(ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch'))
            saved = {k: sys.modules.get(k) for k in ('xbmcvfs', 'xbmcaddon')}
            sys.modules.update(xbmcvfs=vfs, xbmcaddon=kodi)
            try:
                import own_play
                importlib.reload(own_play)
                lines = []
                own_play.remember({'type': 'movie', 'title': 'Heat', 'year': '1995', 'tmdb': '949'}, lines.append)
            finally:
                for k, v in saved.items():
                    if v is None:
                        sys.modules.pop(k, None)
                    else:
                        sys.modules[k] = v
            self.assertTrue(any('continue: recorded' in t for t in lines), lines)
            kept = [f.read_text(encoding='utf-8') for f in Path(home).rglob('continue.json')]
            self.assertEqual(len(kept), 1)
            self.assertIn('949', kept[0])

    def test_a_link_answered_to_kodi_starts_at_the_saved_place(self):
        # PC, 2026-12-30: the remembered link was dead, the fresh one was found with "resume=3651s" and played from 0. Of an add-on's answer Kodi (CPluginDirectory::GetPluginResult) takes
        # over the details; the StartOffset property is not among them, a resume point with a length is.
        import own_play
        import unittest.mock as mock

        class Tag(object):
            point = None

            def setResumePoint(self, position, total=0):
                Tag.point = (position, total)

            def __getattr__(self, name):
                return lambda *a, **k: None

        class Item(object):
            def __init__(self, *a, **k):
                self.tag = Tag()

            def getVideoInfoTag(self):
                return self.tag

            def __getattr__(self, name):
                return lambda *a, **k: None
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(ListItem=Item)}), mock.patch.object(own_play, 'info_for', lambda *a, **k: {}):
            for offset, total, want in ((3651, 7200, (3651, 7200)), (3651, 0, (3651, 3652)), (0, 7200, None)):
                Tag.point = None
                own_play.play_item('https://x/y', {'type': 'movie', 'title': 'Heat'}, offset, total)
                self.assertEqual(Tag.point, want)

    def test_the_length_goes_along_with_the_place(self):
        import own_play
        import unittest.mock as mock
        entry = {'position': 3651, 'total': 7200}
        module = types.SimpleNamespace(record=lambda *a, **k: 'movie:949', load=lambda read: {'items': {'movie:949': entry}})
        place = {}
        with mock.patch.object(own_play, '_continue', lambda: (module, None, None)), mock.patch.object(own_play, 'art_for', lambda v: {}):
            self.assertEqual(own_play.remember({'type': 'movie', 'title': 'Heat', 'tmdb': '949'}, lambda text: None, place=place), 3651)
        self.assertEqual(place, {'total': 7200})
        source = (shared_files.LIB / 'own_play.py').read_text(encoding='utf-8')
        self.assertIn("remember(values, deps.get('log'), place=place)", source)
        self.assertIn("play_item(url, values, offset, place.get('total') or 0)", source)


if __name__ == '__main__':
    unittest.main()
