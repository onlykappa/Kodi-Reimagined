"""The source checker (sports_source_check.py): playlists, timing, Working/Slow/Not working, 3-best stop, saved progress, duplicates."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import sports_source_check as sc

MASTER = "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=3000000,RESOLUTION=1280x720,FRAME-RATE=30\nlow.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=9500000,RESOLUTION=1920x1080,FRAME-RATE=59.94\nhigh.m3u8\n"
MEDIA = "#EXTM3U\n#EXTINF:2.0,\nseg1.ts\n#EXTINF:2.0,\nseg2.ts\n#EXTINF:2.0,\nseg3.ts\n"


class FakeNet:
    """fetch(url, headers, timeout, max_bytes) -> (status, bytes, seconds). `speed`: seconds a 2 s segment takes."""
    def __init__(self, pages=None, speed=1.0, dead=()):
        self.pages = pages if pages is not None else {}
        self.speed, self.dead, self.calls = speed, set(dead), []
        self.lock = threading.Lock()

    def __call__(self, url, headers, timeout, max_bytes):
        with self.lock:
            self.calls.append(url)
        if any(d in url for d in self.dead):
            raise ConnectionError('down')
        if url in self.pages:
            return 200, self.pages[url].encode(), .05
        if url.endswith('.ts'):
            return 200, b'x' * 250000, self.speed
        return 404, b'', .05


def stream(host, speed=1.0):
    return {'http://%s/index.m3u8' % host: MASTER, 'http://%s/high.m3u8' % host: MEDIA}, speed


class Probe(unittest.TestCase):
    def test_master_playlist_picks_the_best_picture_and_reads_its_numbers(self):
        v = sc.parse_master(MASTER, 'http://h/index.m3u8')
        self.assertEqual([x['height'] for x in v], [1080, 720])
        self.assertEqual(v[0]['uri'], 'http://h/high.m3u8')
        pages, speed = stream('h')
        m = sc.probe(FakeNet(pages, 1.0), 'http://h/index.m3u8')
        self.assertTrue(m['ok'])
        self.assertEqual((m['height'], m['fps'], m['kbps']), (1080, 60, 9500))
        self.assertAlmostEqual(m['ratio'], 2.0, places=1)   # 4 s of video in 2 s

    def test_classes_by_how_fast_the_video_arrives(self):
        pages, _ = stream('h')
        for speed, state in ((1.0, sc.WORKING), (3.0, sc.SLOW), (9.0, sc.DEAD)):
            self.assertEqual(sc.probe_result(FakeNet(pages, speed), 'http://h/index.m3u8', {}, lambda: 0)['state'], state, speed)

    def test_dead_host_and_empty_playlist_are_not_working_and_never_raise(self):
        self.assertEqual(sc.probe_result(FakeNet({}, dead=['h']), 'http://h/index.m3u8', {}, lambda: 0)['state'], sc.DEAD)
        self.assertEqual(sc.probe_result(FakeNet({'http://h/a.m3u8': '#EXTM3U\n'}), 'http://h/a.m3u8', {}, lambda: 0)['why'], 'the playlist has no video')
        self.assertEqual(sc.probe_result(FakeNet({}), 'http://h/missing', {}, lambda: 0)['state'], sc.DEAD)


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name) / 'checks.json')
        self.now = [1000.0]
        self.pages = {}
        self.resolved = []

    def sources(self, n):
        return [{'id': 's%d' % i, 'addon': 'Crew %d' % i} for i in range(n)]

    def checker(self, hosts, **kw):
        net = FakeNet(self.pages, kw.pop('speed', 1.0), kw.pop('dead', ()))
        def resolve(source):
            self.resolved.append(source['id'])
            host = hosts.get(source['id'], 'dead%s' % source['id'])
            return None if host is None else ('http://%s/index.m3u8' % host, {})
        for host in set(h for h in hosts.values() if h):
            pages, _ = stream(host)
            self.pages.update(pages)
        store = sc.Store(self.path, lambda: self.now[0])
        return sc.Checker(store, resolve, net, lambda: self.now[0], **kw), store, net

    def test_stops_after_three_working_so_the_rest_are_never_opened(self):
        hosts = {'s%d' % i: 'h%d' % i for i in range(10)}
        checker, store, net = self.checker(hosts)
        snap = checker.run('g', self.sources(10), threading.Event())
        self.assertGreaterEqual(snap['found'], 3)
        self.assertLess(len(self.resolved), 10)
        self.assertTrue(snap['finished'])
        self.assertIsNotNone(snap['best'])

    def test_progress_is_saved_and_a_second_run_picks_up_where_the_first_stopped(self):
        hosts = {'s%d' % i: 'h%d' % i for i in range(8)}
        checker, store, net = self.checker(hosts, target=8)
        stop = threading.Event()
        seen = []
        def on_update(snap):
            seen.append(snap['checked'])
            if snap['checked'] >= 3:
                stop.set()   # the person leaves the page
        checker.run('g', self.sources(8), stop, on_update)
        first = len(self.resolved)
        self.assertGreaterEqual(first, 3)
        # a new Checker over the same file (the app was closed): the saved ones are not asked again
        checker2, store2, _ = self.checker(hosts, target=8)
        self.resolved.clear()
        snap = checker2.run('g', self.sources(8), threading.Event())
        self.assertEqual(snap['checked'], 8)
        self.assertLessEqual(len(self.resolved), 8 - 3 + 2)
        self.assertTrue(all(s not in self.resolved for s in ['s0']))   # s0 was done before the stop

    def test_old_results_are_checked_again_and_dead_ones_rest(self):
        hosts = {'s0': 'h0'}
        checker, store, _ = self.checker(hosts, target=1)
        checker.run('g', self.sources(1), threading.Event())
        self.assertEqual(len(self.resolved), 1)
        self.now[0] += sc.FRESH + 1
        checker.run('g', self.sources(1), threading.Event())
        self.assertEqual(len(self.resolved), 2)
        self.assertTrue(sc.fresh({'state': sc.DEAD, 'at': 1000, 'tries': 2}, 1000 + sc.DEAD_FRESH + 5))   # rests longer after two dead results
        self.assertFalse(sc.fresh({'state': sc.DEAD, 'at': 1000, 'tries': 1}, 1000 + sc.DEAD_FRESH + 5))

    def test_a_source_that_cannot_be_checked_without_playing_is_marked_and_skipped_for_a_while(self):
        checker, store, _ = self.checker({'s0': None, 's1': 'h1'}, target=1)
        snap = checker.run('g', self.sources(2), threading.Event())
        self.assertEqual(store.get('g')['s0']['state'], sc.UNTESTED)
        self.assertEqual(snap['found'], 1)

    def test_busy_or_a_play_tap_stops_the_run_and_marks_nothing_dead(self):
        for error in (sc.Busy('playing'), InterruptedError('a newer play request replaced this queue')):
            net = FakeNet({})
            store = sc.Store(self.path, lambda: self.now[0])
            def resolve(source, error=error):
                raise error
            snap = sc.Checker(store, resolve, net, lambda: self.now[0], target=3).run('g%s' % type(error).__name__, self.sources(3), threading.Event())
            self.assertEqual(snap['checked'], 0)   # nothing recorded: the sources were not at fault

    def test_two_sources_behind_one_address_are_measured_once(self):
        checker, store, net = self.checker({'s0': 'same', 's1': 'same'}, target=5)
        checker.run('g', self.sources(2), threading.Event())
        self.assertEqual(store.get('g')['s0']['state'], store.get('g')['s1']['state'])
        self.assertEqual(sum(1 for c in net.calls if c.endswith('index.m3u8')), 1)

    def test_a_resolver_that_raises_marks_the_source_and_the_run_goes_on(self):
        net = FakeNet({})
        pages, _ = stream('ok')
        net.pages.update(pages)
        def resolve(source):
            if source['id'] == 's0':
                raise RuntimeError('boom')
            return 'http://ok/index.m3u8', {}
        store = sc.Store(self.path, lambda: self.now[0])
        snap = sc.Checker(store, resolve, net, lambda: self.now[0], target=1).run('g', self.sources(2), threading.Event())
        self.assertEqual(store.get('g')['s0']['state'], sc.DEAD)
        self.assertEqual(snap['found'], 1)

    def test_best_is_the_sharpest_working_source_and_history_orders_the_checks(self):
        checker, store, _ = self.checker({'s0': 'h0', 's1': 'h1'}, target=2, history=lambda s: 5 if s['id'] == 's1' else 0)
        self.assertEqual([s['id'] for s in checker.order(self.sources(2))], ['s1', 's0'])
        store.put('g', 's0', {'state': sc.SLOW, 'height': 1080, 'kbps': 9000, 'ratio': .8})
        store.put('g', 's1', {'state': sc.WORKING, 'height': 720, 'kbps': 3000, 'ratio': 1.4})
        self.assertEqual(checker.snapshot('g', self.sources(2))['best'], 's1')   # working beats a sharper but slow one

    def test_the_file_is_small_and_only_keeps_recent_games(self):
        store = sc.Store(self.path, lambda: self.now[0])
        for n in range(30):
            self.now[0] += 1
            store.put('game%d' % n, 'k', {'state': sc.WORKING})
        self.assertLessEqual(len(json.load(open(self.path))), sc.KEEP_GAMES)




class FakeWindow:
    def __init__(self):
        self.props = {}
    def setProperty(self, k, v):
        self.props[k] = v
    def getProperty(self, k):
        return self.props.get(k, '')
    def clearProperty(self, k):
        self.props.pop(k, None)


class Resolve(unittest.TestCase):
    ROUTE = 'plugin://plugin.video.the-loop/?mode=play&url=abc'

    def make(self, router, busy=False):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap'))
        import sports_source_probe as sp
        world = {'playing': busy, 'stopped': 0}
        window = FakeWindow()

        class Player:
            def isPlaying(self):
                return world['playing']
            def stop(self):
                world['stopped'] += 1
                world['playing'] = False

        class Xbmc:
            Player = staticmethod(lambda: Player())
            @staticmethod
            def getInfoLabel(label):
                return {'Player.Process(videoheight)': '1080', 'Player.Process(videofps)': '60', 'VideoPlayer.VideoBitrate': '8000'}.get(label, '')

        class Gui:
            Window = staticmethod(lambda ident: window)
        resolver = sp.Resolver(Xbmc, Gui, router=router, play=True)
        source = {'id': 'x', 'addon': 'Loop TV', 'play': json.dumps({'e': 'TheLoopRoute', 'l': {'address': self.ROUTE}})}
        return resolver, source, world, window, sp

    def test_a_source_that_plays_is_working_with_its_measured_picture_and_the_player_is_stopped(self):
        seen = {}
        def router(queue, log, **kw):
            seen.update(queue=queue, kw=kw, flag=window.props.get(sp.FLAG))
            return True
        resolver, source, world, window, sp = self.make(router)
        result = resolver(source)
        self.assertEqual((result['state'], result['height'], result['fps'], result['kbps']), (sc.WORKING, 1080, 60, 8000))
        self.assertEqual(world['stopped'], 1)
        self.assertEqual(len(seen['queue']), 1)
        self.assertEqual(seen['queue'][0]['addon'], 'Loop TV')
        self.assertTrue(seen['kw']['auto_pick'])   # Crew's quality picker is answered by the app's own code, not left on screen
        self.assertTrue(seen['flag'])
        self.assertNotIn(sp.FLAG, window.props)

    def test_a_source_that_does_not_play_is_not_working_and_stops_the_player(self):
        def router(queue, log, **kw):
            raise RuntimeError('native queue exhausted')
        resolver, source, world, window, sp = self.make(router)
        result = resolver(source)
        self.assertEqual((result['state'], result['why']), (sc.DEAD, 'would not play'))
        self.assertEqual(world['stopped'], 1)

    def test_a_timeout_is_not_working(self):
        def router(queue, log, **kw):
            raise InterruptedError('native sports opening timed out')
        resolver, source, world, window, sp = self.make(router)
        self.assertEqual(resolver(source)['why'], 'no picture in time')

    def test_a_persons_own_play_tap_ends_the_run_and_is_never_stopped(self):
        def router(queue, log, **kw):
            raise InterruptedError('a newer play request replaced this queue')
        resolver, source, world, window, sp = self.make(router)
        with self.assertRaises(InterruptedError):
            resolver(source)
        self.assertEqual(world['stopped'], 0)

    def test_nothing_is_opened_while_a_video_is_playing(self):
        calls = []
        resolver, source, world, window, sp = self.make(lambda *a, **k: calls.append(1), busy=True)
        with self.assertRaises(sc.Busy):
            resolver(source)
        self.assertEqual(calls, [])
        self.assertEqual(world['stopped'], 0)

    def test_without_play_a_crew_or_loop_source_is_never_opened(self):
        def router(queue, log, **kw):
            raise AssertionError('the page check must not play a source')
        resolver, source, world, window, sp = self.make(router)
        quiet = sp.Resolver(resolver.xbmc, resolver.xbmcgui, router=router)
        self.assertIsNone(quiet(source))
        self.assertFalse(sp.checkable(source))


if __name__ == '__main__':
    unittest.main()
