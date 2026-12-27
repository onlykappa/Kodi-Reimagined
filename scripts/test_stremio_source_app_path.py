"""Subtitles and headers from a Stremio-protocol source through the application's own play path: own_play.main on the free route (nobody signed in, no peers), the same
code that hands every hosted file to Kodi. Fake Kodi modules record what the app gives the player; the source and its files are in-memory fixtures. No network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'migration', 'bundled-bootstrap', 'resources', 'lib'))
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

    def run_app(self, deps_more, p2p_on=False):
        import importlib
        mods, calls = self.kodi()
        saved = {k: sys.modules.get(k) for k in mods}
        sys.modules.update(mods)
        lines = []
        try:
            import own_play
            importlib.reload(own_play)
            deps = te.Main('run_main').deps(**dict({'search': te.search_of([]), 'pool': [], 'log': lines.append}, **deps_more))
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
