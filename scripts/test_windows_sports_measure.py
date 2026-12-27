import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import sports_measure as sm  # noqa: E402
import sports_source_check as check  # noqa: E402
import sports_source_probe as probe  # noqa: E402


class Store:
    def __init__(self):
        self.data = {}

    def get(self, game):
        return dict(self.data.get(game, {}))

    def put(self, game, key, result):
        self.data.setdefault(game, {})[key] = result


def source(n, kind='url'):
    return {'id': 's%d' % n, 'addon': 'a%d' % n, 'play': json.dumps({'e': kind, 'u': 'http://x/%d.m3u8' % n})}


class Measure(unittest.TestCase):
    def test_every_checkable_stale_source_is_measured_not_just_three(self):
        store, calls = Store(), []

        def resolve(src):
            calls.append(src['id'])
            return 'http://x/%s' % src['id'], {}

        def fetch(*a, **k):
            raise OSError('no network in the test')   # each probe records a dead result; the point is that all are tried
        sources = [source(n) for n in range(8)]
        measured, took = sm.measure_game('g', sources, store, resolve, fetch, threading.Event(), lambda t: None, clock=iter(range(1000)).__next__)
        self.assertEqual(sorted(calls), sorted(s['id'] for s in sources))
        self.assertEqual(measured, 8)

    def test_fresh_results_are_not_measured_again(self):
        store = Store()
        sources = [source(n) for n in range(3)]
        for s in sources[:2]:
            store.put('g', check.source_key(s), {'state': check.WORKING, 'height': 720, 'kbps': 3000, 'ratio': 3, 'at': 10 ** 12})
        now = lambda: 10 ** 12
        self.assertEqual(sm.wanted(sources, store.get('g'), now, probe, check) and [s['id'] for s in sm.wanted(sources, store.get('g'), now, probe, check)], ['s2'])

    def test_sources_that_need_playing_are_left_alone(self):
        self.assertEqual(sm.wanted([source(1, kind='TheCrewRoute')], {}, lambda: 0, probe, check), [])

    def test_stop_ends_the_run_early(self):
        store, calls = Store(), []
        stop = threading.Event()

        def resolve(src):
            calls.append(src['id'])
            stop.set()
            return 'http://x', {}
        sm.measure_game('g', [source(n) for n in range(6)], store, resolve, lambda *a, **k: (_ for _ in ()).throw(OSError()), stop, lambda t: None)
        self.assertLess(len(calls), 6)


if __name__ == '__main__':
    unittest.main()


class Wiring(unittest.TestCase):
    def test_the_service_entry_point_starts_without_a_name_error(self):
        """run() once ended in NameError (parallel undefined) and the prefetch silently never started."""
        import types
        from unittest import mock
        logs = []
        xbmc, xbmcgui, xbmcvfs = mock.MagicMock(), mock.MagicMock(), mock.MagicMock()
        xbmcvfs.translatePath.side_effect = lambda p: str(ROOT / 'scripts')
        monitor = mock.Mock()
        monitor.waitForAbort.return_value = True
        fakes = {'xbmc': xbmc, 'xbmcgui': xbmcgui, 'xbmcvfs': xbmcvfs, 'xbmcaddon': mock.MagicMock()}
        sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap'))
        with mock.patch.dict(sys.modules, fakes):
            import sports_prefetch
            sports_prefetch.run(xbmc, xbmcgui, monitor, ROOT / 'migration' / 'x', logs.append)
        self.assertTrue(any('started' in line for line in logs), logs)
        self.assertFalse(any('not started' in line for line in logs), logs)
