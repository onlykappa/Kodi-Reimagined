"""Subtitles and headers from a Stremio-protocol source through the application's own play path: own_play.main on the free route (nobody signed in, no peers), the same
code that hands every hosted file to Kodi. Fake Kodi modules record what the app gives the player; the source and its files are in-memory fixtures. No network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import types
import unittest
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, HERE)
import hosted_sources as hs  # noqa: E402
import stremio_source as ss  # noqa: E402
import test_own_pipeline_edges as te  # noqa: E402
import test_stremio_source as ts  # noqa: E402


class AppPath(unittest.TestCase):
    def kodi(self):
        mods, calls = te.fake_kodi()
        calls.update(played=[], resolved_items=[], subtitles=[])

        def list_item(path=''):
            item = types.SimpleNamespace(path=path, setProperty=lambda *a: None,
                                         getVideoInfoTag=lambda: types.SimpleNamespace(**{n: (lambda *a, **k: None) for n in ('setMediaType', 'setTvShowTitle', 'setSeason', 'setEpisode', 'setTitle', 'setYear',
                                                                                                                                   'setUniqueIDs', 'setIMDBNumber')}))
            item.setSubtitles = lambda urls: calls['subtitles'].append(list(urls))
            return item
        mods['xbmcgui'].ListItem = list_item
        mods['xbmc'].Player = lambda: types.SimpleNamespace(play=lambda url, item=None, *a: calls['played'].append((url, item)))
        mods['xbmcplugin'].setResolvedUrl = lambda handle, ok, item: calls['resolved'].append((handle, ok)) or calls['resolved_items'].append(item)
        return mods, calls

    def run_app(self, deps_more, p2p_on=False, without=()):
        import importlib
        mods, calls = self.kodi()
        saved = {k: sys.modules.get(k) for k in mods}
        sys.modules.update(mods)
        lines = []
        try:
            import own_play
            importlib.reload(own_play)
            deps = te.Main('run_main').deps(**dict({'search': te.search_of([]), 'pool': [], 'log': lines.append}, **deps_more))
            for name in without:
                deps.pop(name)
            switch = types.ModuleType('p2p_switch')
            switch.path = lambda profile=None: ''
            switch.on = lambda profile=None: p2p_on
            with mock.patch.dict(sys.modules, {'p2p_switch': switch}):
                own_play.main(te.Main.ARGV, deps)
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        return calls, lines

    def found(self):
        world = ts.World([ts.good_answer()], ts.good_files())
        with mock.patch.dict(sys.modules, {'p2p_switch': None}):
            return ss.scan(ts.MOVIE, endpoints=[ts.ENDPOINT], fetch=world.fetch, probe=world.probe, has_debrid=False, min_bytes=0, workers=8)

    def starter(self, results, started):
        def start(request, cancel=None, log=None):
            started.append(1)
            return types.SimpleNamespace(wait=lambda hold: results[0] if results else None, stop=lambda: None)
        return start

    def test_the_picked_file_reaches_the_player_with_its_headers_and_subtitles(self):
        results, started = self.found(), []
        self.assertTrue(results)
        calls, lines = self.run_app({'hosted': self.starter(results, started)})
        self.assertEqual(started, [1])
        self.assertEqual(calls['subtitles'], [[s['url'] for s in results[0]['subtitles']]], 'setSubtitles got the source\'s subtitle files')
        self.assertTrue(any('subtitles: 1 file(s) handed to the player' in line for line in lines), lines)
        self.assertTrue(calls['resolved'] and calls['resolved'][0] == (7, True), calls['resolved'])
        item = calls['resolved_items'][0]
        self.assertEqual(item.path, results[0]['url'], 'a file with no required header opens as its plain address')
        self.assertTrue(all('http' not in line for line in lines if line.startswith('subtitles')))

    def light(self, signed_in, take):
        """The play as the app itself makes it: nothing is handed in but the hosted scan. The torrent search and the services' tools cannot be loaded at all."""
        import debrid_pick
        import debrid_token
        results = self.found()
        prefetch = types.ModuleType('own_prefetch')
        prefetch.take, prefetch.Store = take, lambda folder: None
        shut = {} if signed_in else {'independent_sites': None, 'integrated_stream': None, 'swarm_scan': None, 'p2p_offer': None}
        with mock.patch.dict(sys.modules, dict(shut, own_prefetch=prefetch)), \
                mock.patch.object(debrid_pick, 'signed_in', lambda profile=None: signed_in), mock.patch.object(debrid_pick, 'services', lambda **more: []), \
                mock.patch.object(debrid_token, 'get', lambda profile=None: ''):
            return self.run_app({'hosted': self.starter(results, []), 'choose': None}, without=('search', 'pool', 'token', 'resolve')) + (results,)

    def test_with_hosted_files_alone_no_torrent_tool_is_loaded(self):      # laptop, 2026-12-31: 1.2 s of making ready before the first server was asked
        def never(*a, **k):
            raise AssertionError('the saved torrent searches were read')
        calls, lines, results = self.light(False, never)
        self.assertEqual(calls['resolved'], [(7, True)], lines)
        self.assertEqual(calls['resolved_items'][0].path, results[0]['url'])
        self.assertFalse([line for line in lines if 'saved search' in line], lines)

    def test_with_a_service_everything_is_made_ready_as_before(self):
        asked = []
        self.light(True, lambda *a, **k: asked.append(1))
        self.assertEqual(asked, [1])

    def test_only_a_certain_answer_takes_the_short_way(self):
        import own_play
        import free_http
        for signed, route, short in ((False, 'free', True), (True, 'free', False), (False, 'hosted_first', False), (False, '', False)):
            with mock.patch.object(free_http, 'route', lambda profile=None, has_debrid=None: route):
                self.assertEqual(own_play.only_hosted(lambda: signed), short, (signed, route))

        def broken():
            raise OSError
        self.assertFalse(own_play.only_hosted(broken))

    def test_a_required_header_travels_in_the_address_the_player_opens(self):
        results = [r for r in self.found() if r['headers']]
        self.assertTrue(results, 'the fixture has a file that needs a Referer header')
        calls, _ = self.run_app({'hosted': self.starter(results, [])})
        self.assertEqual(calls['resolved_items'][0].path, 'https://files.example/headers.mp4|Referer=https%3A%2F%2Fr.example%2F')
        self.assertEqual(calls['subtitles'], [], 'a file with no subtitle files hands none over')

    def test_signed_in_never_starts_the_source(self):
        results = self.found()
        started = []
        rows = [te.row('a', '1080p', 2, 5)]      # debrid delivers: no request goes to the hosted sources (one that ended with nothing may start them afterwards: test_after_debrid.py)
        calls, _ = self.run_app({'pool': [te.Service('torbox', cached={'a' * 40})], 'search': te.search_of(rows), 'hosted': self.starter(results, started)}, p2p_on=False)
        self.assertEqual(started, [], 'the free pathway is closed')
        self.assertEqual(calls['subtitles'], [])

    def test_p2p_on_tries_the_hosted_file_first_and_its_subtitles_still_arrive(self):
        results, started = self.found(), []
        calls, lines = self.run_app({'hosted': self.starter(results, started)}, p2p_on=True)
        self.assertEqual(started, [1])
        self.assertEqual(calls['subtitles'], [[s['url'] for s in results[0]['subtitles']]])
        self.assertTrue(any('hosted first' in line for line in lines), lines)


if __name__ == '__main__':
    unittest.main()
