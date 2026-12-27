import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import time
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1] / 'migration'
sys.path.insert(0, str(root / 'windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(root / 'import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
import ios_search  # noqa: E402
import show_warm  # noqa: E402

TV = 'plugin://plugin.video.themoviedb.helper/?info=seasons&tmdb_type=tv&tmdb_id=%s'


class Ids(unittest.TestCase):
    def test_the_first_tv_results_in_order_without_repeats(self):
        found = [('movie', 'MOVIES', [{'file': 'plugin://x/?tmdb_id=1'}]),
                 ('tv', 'TV SHOWS', [{'file': TV % 10}, {'file': TV % 11}, {'file': TV % 10}, {'file': TV % 12}, {'file': TV % 13}])]
        self.assertEqual(ios_search.tv_ids(found), '10,11,12')

    def test_no_tv_results_gives_nothing(self):
        self.assertEqual(ios_search.tv_ids([('movie', 'MOVIES', [{'file': 'x'}]), ('tv', 'TV SHOWS', [])]), '')
        self.assertEqual(ios_search.tv_ids(None), '')


class FakeWindow:
    def __init__(self):
        self.value = ''

    def getProperty(self, name):
        return self.value


class Watcher(unittest.TestCase):
    def test_a_settled_search_warms_each_show_once(self):
        asked, lock = [], threading.Lock()

        class Monitor:
            def __init__(self):
                self.stop = False

            def abortRequested(self):
                return self.stop

            def waitForAbort(self, seconds):
                time.sleep(0.01)
                return self.stop

        class Xbmc:
            def getCondVisibility(self, name):
                return False

        window = FakeWindow()
        monitor = Monitor()
        sys.modules['xbmcgui'] = type(sys)('xbmcgui')
        sys.modules['xbmcgui'].Window = lambda number: window

        def rpc(path):
            with lock:
                asked.append(path)
            return []
        import tempfile
        with tempfile.TemporaryDirectory() as profile:
            logs = []
            thread = threading.Thread(target=show_warm.search_warm, args=(Xbmc(), monitor, profile, rpc, logs.append), kwargs={'settle': 0.05}, daemon=True)
            thread.start()
            window.value = '5'          # a letter typed: results still changing
            time.sleep(0.02)
            window.value = '7,8'
            time.sleep(1.0)
            monitor.stop = True
            thread.join(3)
        self.assertEqual(asked, [show_warm.SEASONS % '7', show_warm.SEASONS % '8'])   # best match first, one after another
        self.assertTrue(any('2 shows from the search results' in line for line in logs))


if __name__ == '__main__':
    unittest.main()
