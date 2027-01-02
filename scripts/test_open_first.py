"""While a title is being opened the rows of the page behind it wait: Kodi runs every script under one lock, so each row that loads takes its time from the opening."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a running engine
import importlib.util
import sys
import time
import types
import unittest
from unittest import mock

import shared_files  # noqa: E402

sys.path.insert(0, str(shared_files.LIB))

WATCH = shared_files.ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch'
ROW = ['plugin://plugin.video.kodi.ios.watch/', '7', '?action=cached&key=r1', 'resume:false']
FIRST = 'KodiIOS.OpenFirst'


class Home(dict):
    def getProperty(self, name):
        return self.get(name, '')

    def setProperty(self, name, value):
        self[name] = value

    def clearProperty(self, name):
        self.pop(name, None)


class Rows(unittest.TestCase):
    def setUp(self):
        self.home, self.now, self.waited, self.end_at, self.abort = Home(), 1000.0, 0.0, None, False
        me = self

        class Monitor(object):
            def waitForAbort(self, seconds):
                me.now += seconds
                me.waited += seconds
                if me.end_at is not None and me.waited >= me.end_at:
                    me.home.clearProperty(FIRST)
                return me.abort
        fakes = mock.patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(Monitor=Monitor, log=lambda *a: None, LOGINFO=1), 'xbmcgui': types.SimpleNamespace(Window=lambda number: self.home)})
        fakes.start()
        self.addCleanup(fakes.stop)
        spec = importlib.util.spec_from_file_location('watch_default_first', WATCH / 'default.py')
        self.default = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.default)

    def test_the_rows_of_a_films_own_page_wait_as_well(self):
        """Laptop, 2026-12-31: TMDb Helper's rows of the page began after Play, and the sheet took 8.1 s for 1.2 s of work."""
        sys.path.insert(0, str(shared_files.ROOT / 'migration/windows'))
        import showcache

        def ask(params):
            self.waited = 0.0
            with mock.patch.object(time, 'time', lambda: self.now):
                showcache.opening_first(params)
            return round(self.waited, 1)
        self.assertEqual(ask('info=crew&tmdb_type=movie&tmdb_id=1'), 0)
        ask('info=play&tmdb_type=movie&tmdb_id=1')
        self.assertEqual(float(self.home[FIRST]), self.now + 8)
        for params in ('info=discover&tmdb_type=movie', 'info=seasons&tmdb_type=tv&tmdb_id=1', 'info=episodes&tmdb_type=tv&tmdb_id=1&season=1', 'info=search', ''):
            self.assertEqual(ask(params), 0, params)
        self.home.clearProperty(FIRST)      # the sheet can be read, or was closed: the next row does not wait at all
        self.assertEqual(ask('info=crew&tmdb_type=movie&tmdb_id=1'), 0)
        self.home[FIRST], self.end_at = str(self.now + 8), 1.5
        self.assertAlmostEqual(ask('info=recommendations&tmdb_type=movie&tmdb_id=1'), 1.5, delta=.15)
        self.end_at, self.home[FIRST] = None, str(self.now + 15)
        self.assertAlmostEqual(ask('info=videos&tmdb_type=movie&tmdb_id=1'), 4, delta=.15)
        for params in ('info=crew&tmdb_type=movie&tmdb_id=1', 'info=videos&tmdb_type=movie&tmdb_id=1'):      # a row that waited is loaded as ever: False sends it on to TMDb Helper's own build
            self.home[FIRST] = str(self.now + 15)
            with mock.patch.object(time, 'time', lambda: self.now), mock.patch.object(showcache, '_read', side_effect=IOError), mock.patch.object(showcache, 'direct', return_value=None), \
                    mock.patch.object(showcache, '_path', return_value='nowhere'), mock.patch.object(showcache, '_miss'):
                self.assertFalse(showcache.serve(['plugin://plugin.video.themoviedb.helper/', '7', '?' + params]))
        self.home[FIRST], self.abort = str(self.now + 15), True
        self.assertLessEqual(ask('info=cast&tmdb_type=movie&tmdb_id=1'), .2)

    def wait(self, argv=ROW):
        with mock.patch.object(time, 'time', lambda: self.now):
            self.default.behind_the_opening(argv)
        return round(self.waited, 1)

    def test_nothing_is_opened_nothing_waits(self):
        self.assertEqual(self.wait(), 0)
        self.home[FIRST] = '999'       # an opening that is long over, or a Kodi that was killed in one
        self.assertEqual(self.wait(), 0)
        self.home[FIRST] = 'no number'
        self.assertEqual(self.wait(), 0)

    def test_a_row_waits_until_the_card_is_there(self):
        self.home[FIRST], self.end_at = '1008', 1.5
        self.assertAlmostEqual(self.wait(), 1.5, delta=.15)

    def test_a_row_never_waits_long(self):
        self.home[FIRST] = '1030'
        self.assertAlmostEqual(self.wait(), 4, delta=.15)

    def test_continue_watching_waits_too_and_what_a_person_asked_for_never(self):
        self.home[FIRST] = '1030'
        for query in ('?action=own_play&tmdb=1', '?action=continue_hide&key=1', '?action=library', ''):
            self.assertEqual(self.wait(ROW[:2] + [query]), 0, query)
        self.assertGreater(self.wait(ROW[:2] + ['?action=continue&type=all&stamp=']), 0)

    def test_a_library_page_goes_before_the_rows_too(self):
        """HOME PC, 2026-12-31: in the first minute after a start "Nothing here yet" came after 8 and 12 s, Home's rows were loading beside it."""
        gui = sys.modules['xbmcgui']
        with mock.patch.object(time, 'time', lambda: self.now):
            over = self.default.page_first(gui)
        self.assertEqual(float(self.home[FIRST]), 1008)
        self.end_at = 99
        self.assertGreater(self.wait(), 0)
        over()
        self.assertNotIn(FIRST, self.home)
        self.home[FIRST] = str(self.now + 15)      # a film is being opened: it keeps the word, before and after
        held = self.home[FIRST]
        with mock.patch.object(time, 'time', lambda: self.now):
            self.default.page_first(gui)()
        self.assertEqual(self.home[FIRST], held)
        self.home.clear()
        over = self.default.page_first(gui)
        self.home[FIRST] = held                    # tapped while the page was loading
        over()
        self.assertEqual(self.home[FIRST], held)

    def test_kodi_closing_ends_the_wait(self):
        self.home[FIRST], self.abort = '1030', True
        self.assertLess(self.wait(), .2)

    def test_the_row_waits_before_it_loads_anything(self):
        source = (WATCH / 'default.py').read_text(encoding='utf-8')
        self.assertLess(source.index("if __name__=='__main__':behind_the_opening(sys.argv)"), source.index('from ios_words'))
        cached = source.index("startswith('?action=cached&key='):\n")
        for load in ('import parse_qs', 'import choices'):      # not needed for a row, 329 of them in one evening
            self.assertGreater(source.index(load), cached)


class Opening(unittest.TestCase):
    def setUp(self):
        self.home = Home()
        fakes = mock.patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(LOGINFO=1, log=lambda *a: None), 'xbmcgui': types.SimpleNamespace(Window=lambda number: self.home), 'xbmcvfs': types.SimpleNamespace(),
                                              'ios_library': types.SimpleNamespace(boot_path=lambda vfs: '')})
        fakes.start()
        self.addCleanup(fakes.stop)
        spec = importlib.util.spec_from_file_location('watch_dialog_first', WATCH / 'resources/lib/ios_watch_dialog.py')
        self.dialog = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.dialog)

    def left(self):
        return float(self.home.get(FIRST) or 0) - time.time()

    def test_from_play_until_the_sheet_is_drawn(self):
        with mock.patch.object(self.dialog, '_fast_local', lambda *a: False), mock.patch.object(self.dialog, 'fast_stream', lambda *a: False), mock.patch.object(self.dialog, 'episode_tap', lambda *a: False):
            self.dialog.fast_copy(1, {'tmdb_type': 'movie', 'tmdb_id': '1'})
        self.assertTrue(5 < self.left() <= 10)
        self.dialog._shown()
        self.assertNotIn(FIRST, self.home)

    def test_a_menu_that_never_came_lets_the_rows_go(self):
        self.home[FIRST] = str(time.time() + 9)
        with mock.patch.object(self.dialog, '_choose_player', lambda player: None):
            self.dialog.choose_player(object())
        self.assertNotIn(FIRST, self.home)

    def test_our_own_play(self):
        import open_trace
        open_trace.begin(self.home)
        self.assertTrue(10 < self.left() <= 15.01)
        open_trace.mark(self.home, 'ready')      # the card can be read: the rows may load while the person thinks
        self.assertNotIn(FIRST, self.home)
        open_trace.mark(self.home, 'pick')
        self.assertTrue(5 < self.left() <= 15.01)
        open_trace.rows_may_load(self.home)
        self.assertNotIn(FIRST, self.home)

    def test_the_end_of_our_own_play_always_lets_them_go(self):
        source = (shared_files.LIB / 'own_play.py').read_text(encoding='utf-8')
        main = source[source.index('def main('):source.index('def _main(')]
        self.assertIn('open_trace.rows_may_load(', main[main.rindex('result = _main(argv, deps)'):])


if __name__ == '__main__':
    unittest.main()
