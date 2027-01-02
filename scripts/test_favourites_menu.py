"""ISSUE-322 (owner, build 486): holding a favourite closed Favourites and Kodi's own menu opened over Home with "Add to
favourites". A long press on a poster opens the page's menu: Download, View Details, and Remove from Favourites last.
ISSUE-323: a failed TMDb lookup is tried again and is never reported as "not found"."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path[:0] = [str(BOOT), str(BOOT / 'resources/lib')]
sys.dont_write_bytecode = True
import favourites_page as fp      # noqa: E402
import favourites_rows as fr      # noqa: E402
import favourites_match as fm     # noqa: E402


class Menu(unittest.TestCase):
    def test_a_show_offers_download_details_and_remove_last(self):
        e = fr.imported_entry({'kind': 'tv', 'tmdb': '73223', 'title': 'Black Clover, (2017)', 'year': '2017'})
        options = fp.menu_options(e)
        self.assertEqual([o[0]['label'] for o in options], ['Download', 'View Details', 'Remove from Favourites'])
        self.assertEqual(options[0][1], 'RunScript(service.kodi.ios.bootstrap,download,kind=tvshow,tmdb=73223,title=Black Clover 2017,year=2017)')
        self.assertEqual(options[1][1], e['action'])      # the show's page, as on a tap
        self.assertEqual(options[-1][1], 'remove')
        self.assertFalse(any('favourite' in o[0]['label'].lower() and 'remove' not in o[0]['label'].lower() for o in options))

    def test_a_movie_downloads_as_a_movie(self):
        e = fr.imported_entry({'kind': 'movie', 'tmdb': '27205', 'title': 'Inception', 'year': '2010'})
        self.assertIn('kind=movie,tmdb=27205', fp.menu_options(e)[0][1])

    def test_a_show_s_details_open_its_page_once_this_one_is_closed(self):
        source = (BOOT / 'favourites_page.py').read_text()
        menu = source[source.index('def entry_menu'):source.index('def onClick')]
        self.assertLess(menu.index("if action.startswith('ActivateWindow('):"), menu.index('self.close()'))
        self.assertLess(menu.index('self.close()'), menu.index('xbmc.executebuiltin(action)'))
        film = fr.imported_entry({'kind': 'movie', 'tmdb': '27205', 'title': 'Inception', 'year': '2010'})
        self.assertIn(fp.DETAILS, [o[1] for o in fp.menu_options(film)])

    def test_a_film_s_details_open_over_this_page_without_tmdb_helper_s_window(self):
        """TMDb Helper's call_auto sends a Back of its own when the page closes: after Play there it met Kodi's waiting circle and nothing played (Android, 2027-01-01)."""
        shown, ran, closed = [], [], []

        class Window:
            def __init__(self, *a):
                pass

            def close(self):
                closed.append(1)

            def doModal(self):
                self.entry_menu(fr.imported_entry({'kind': 'movie', 'tmdb': '27205', 'title': 'Made Up', 'poster': '/m.jpg'}))

        class Item:
            def __init__(self, label, offscreen=True):
                self.said = {'label': label}
                self.tag = types.SimpleNamespace(**{'set' + name: lambda *v, _n=name: self.said.__setitem__(_n, v) for name in (
                    'MediaType', 'Title', 'UniqueIDs', 'Plot', 'Year', 'Premiered', 'Genres', 'Directors', 'Writers', 'Studios', 'Duration', 'Rating')})

            def setPath(self, path):
                self.said['path'] = path

            def setArt(self, art):
                self.said['art'] = art

            def setProperty(self, key, value):
                self.said[key] = value

            def getVideoInfoTag(self):
                return self.tag
        xbmc = types.SimpleNamespace(executebuiltin=ran.append, log=lambda *a: None, LOGINFO=1, Monitor=lambda: None, getCondVisibility=lambda what: False)
        gui = types.SimpleNamespace(getCurrentWindowId=lambda: 10000, WindowXMLDialog=Window, ListItem=Item, Dialog=lambda: types.SimpleNamespace(info=shown.append))
        addon = types.SimpleNamespace(Addon=lambda ident: types.SimpleNamespace(getAddonInfo=lambda key: str(ROOT / 'migration/windows' / ident)))
        import favourites_import_page as sheet
        import reimagined_words
        import source_match
        answers = [lambda *a: {'title': 'Made Up', 'overview': 'about', 'release_date': '2010-07-16', 'imdb_id': 'tt1'}, mock.Mock(side_effect=OSError('no network'))]
        phone = [str(ROOT / 'migration/windows/service.kodi.windows.bootstrap')] if fp.os.name != 'nt' else []
        for answer in answers:
            with mock.patch.dict(sys.modules, xbmc=xbmc, xbmcgui=gui, xbmcaddon=addon, xbmcvfs=types.SimpleNamespace()), mock.patch.object(sys, 'path', sys.path + phone), \
                    mock.patch.object(sheet, 'pick', lambda g, spec: [r['label'] for r in spec['rows']].index('View Details')), mock.patch.object(reimagined_words, 'tmdb', answer), \
                    mock.patch.object(reimagined_words, 'tmdb_language', lambda: 'en-US'), mock.patch.object(source_match, 'tmdb_key', lambda: 'k'):
                fp.run()
        self.assertEqual((ran, closed), ([], []))               # no script of TMDb Helper, and Back from the film's page leads here again
        for item in shown:
            self.assertEqual(item.said['path'], 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=27205')
            self.assertEqual((item.said['label'], item.said['tmdb_id'], item.said['MediaType']), ('Made Up', '27205', ('movie',)))
        self.assertEqual([i.said['UniqueIDs'][0] for i in shown], [{'tmdb': '27205', 'imdb': 'tt1'}, {'tmdb': '27205'}])
        self.assertEqual(shown[1].said['art'], {'poster': fr.POSTER_URL + '/m.jpg'})

    def evening(self, steps, here=True):
        """film_over with one dict a step: what is on the screen."""
        now = {}

        def wait(seconds):
            now.clear()
            now.update(steps.pop(0) if steps else {'end': True})
            return bool(now.get('end'))
        names = {'Player.HasVideo': ('video',), 'Window.IsVisible(fullscreenvideo) | System.HasActiveModalDialog': ('full', 'box'),
                 'System.HasActiveModalDialog | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)': ('box', 'circle')}
        return fp.film_over(types.SimpleNamespace(getCondVisibility=lambda what: any(now.get(n) for n in names[what])), types.SimpleNamespace(waitForAbort=wait), lambda: here)

    def test_after_the_film_the_page_comes_back_only_where_it_was_opened(self):
        film, quiet = [dict(video=1, full=1)] * 40, [{}] * 4
        self.assertTrue(self.evening(film + quiet))
        self.assertTrue(self.evening(film + [dict(circle=1), dict(box=1)] + quiet))          # a next look or a question after it is waited for
        self.assertFalse(self.evening(film + quiet, here=False))                             # they went on from there
        self.assertFalse(self.evening(film + [dict(video=1)] * 30 + quiet))                  # the film runs small while they look around: no page jumps in
        self.assertTrue(self.evening(film + [dict(video=1)] * 10 + film + quiet))            # a moment out of the picture is not that
        self.assertFalse(self.evening(film))                                                 # Kodi closes

    def test_the_page_steps_aside_when_a_film_starts_and_not_for_one_that_runs_already(self):
        for shown, closed in (([0, 0, 1], True), ([1, 1, 1], False), ([1, 0, 1], True), ([0, 0, 0], False)):
            steps, page = list(shown), types.SimpleNamespace(gone=False, film=False, getFocusId=lambda: 9702, close=lambda: None)
            xbmc = types.SimpleNamespace(getCondVisibility=lambda what: steps.pop(0))
            fp.make_way(xbmc, types.SimpleNamespace(waitForAbort=lambda s: not steps), page)
            self.assertEqual((page.film, getattr(page, 'at', None)), (closed, 9702 if closed else None), shown)
        steps, closed = [0, 1], []

        def no_ring():
            raise RuntimeError('no control has the focus')
        page = types.SimpleNamespace(gone=False, film=False, getFocusId=no_ring, close=lambda: closed.append(1))
        fp.make_way(types.SimpleNamespace(getCondVisibility=lambda what: steps.pop(0)), types.SimpleNamespace(waitForAbort=lambda s: not steps), page)
        self.assertEqual((page.film, closed), (True, [1]))                                    # it steps aside all the same

    def test_a_film_added_by_hand_leaves_the_page_to_make_way_and_a_show_closes_it(self):
        """Closed before the film started, make_way never saw it and Stop led to the page below (HOME PC, 2027-01-01)."""
        for fav, closes in (({'type': 'media', 'path': 'plugin://x/?info=play&tmdb_type=movie&tmdb_id=1', 'title': 'F'}, False),
                            ({'type': 'window', 'window': 'videos', 'windowparameter': 'plugin://x/?info=seasons&tmdb_type=tv&tmdb_id=2', 'title': 'S'}, True),
                            ({'type': 'script', 'path': 'script.x', 'title': 'P'}, True)):
            did, entry = [], fp.fr.entries([fav])[0]

            class Window:
                def __init__(self, *a):
                    self.filter = 'all'

                def setProperty(self, *a):
                    pass

                def close(self):
                    did.append('close')

                def doModal(self):
                    self.rows = [entry]
                    self.editing = False
                    self.onClick(9701)
            xbmc = types.SimpleNamespace(Monitor=lambda: None, getCondVisibility=lambda what: False, executebuiltin=did.append)
            import page_cover
            from contextlib import nullcontext
            with mock.patch.dict(sys.modules, xbmc=xbmc, xbmcgui=types.SimpleNamespace(getCurrentWindowId=lambda: 10000, WindowXMLDialog=Window), xbmcvfs=types.SimpleNamespace()), \
                    mock.patch.object(page_cover, 'covering', nullcontext):
                fp.run()
            self.assertEqual(did, (['close'] if closes else []) + [entry['action']])

    def test_the_page_opens_again_on_the_same_film(self):
        opened = []

        class Window:
            def __init__(self, *a):
                self.props = {}

            def setProperty(self, key, value):
                self.props[key] = value

            def setFocusId(self, number):
                self.ring = number

            def getFocusId(self):
                return 9702

            def close(self):
                pass

            def doModal(self):
                self.filter = 'all'
                self.onInit()
                opened.append((self.filter, getattr(self, 'ring', None)))
                if len(opened) == 1:
                    self.filter, self.film, self.at = 'movie', True, 9702
        xbmc = types.SimpleNamespace(Monitor=lambda: types.SimpleNamespace(waitForAbort=lambda s: True), getCondVisibility=lambda what: False, sleep=lambda ms: None)
        gui = types.SimpleNamespace(getCurrentWindowId=lambda: 10000, WindowXMLDialog=Window)
        import page_cover
        from contextlib import nullcontext
        with mock.patch.dict(sys.modules, xbmc=xbmc, xbmcgui=gui, xbmcvfs=types.SimpleNamespace()), mock.patch.object(fp, 'read', lambda *a: ([], 'list')), \
                mock.patch.object(page_cover, 'covering', nullcontext), mock.patch.object(fp, 'film_over', lambda *a: True):
            fp.run()
        self.assertEqual(opened, [('all', None), ('movie', 9702)])

    def returning(self, fails, first=False, closes_at=None, here=lambda waited: True):
        """Favourites with a film that is over while the screen is still sideways: Kodi does not find the page `fails` times. first: already at the first opening."""
        opened, waits, said, tried = [], [], [], []

        class Window:
            def __init__(self, *a):
                tried.append(a[0])
                if (first or len(tried) > 1) and len(tried) - (not first) <= fails:
                    raise RuntimeError('XML File for Window is missing')

            def doModal(self):
                opened.append(round(sum(waits), 2))
                self.filter, self.film, self.at = 'all', len(opened) == 1, 9701

        def wait(seconds):
            waits.append(seconds)
            return closes_at is not None and len(waits) >= closes_at
        places = lambda: 10000 if here(sum(waits)) else 10025
        xbmc = types.SimpleNamespace(Monitor=lambda: types.SimpleNamespace(waitForAbort=wait), getCondVisibility=lambda what: False, log=lambda text, level: said.append(text), LOGINFO=1)
        import page_cover
        from contextlib import nullcontext
        error = None
        with mock.patch.dict(sys.modules, xbmc=xbmc, xbmcgui=types.SimpleNamespace(getCurrentWindowId=places, WindowXMLDialog=Window), xbmcvfs=types.SimpleNamespace()), \
                mock.patch.object(page_cover, 'covering', nullcontext), mock.patch.object(fp, 'film_over', lambda *a: True):
            try:
                fp.run()
            except RuntimeError as problem:
                error = str(problem)
        return opened, len(tried), round(sum(waits), 2), error, said

    def test_the_page_waits_for_the_screen_to_turn_back_after_a_film(self):
        missing = 'XML File for Window is missing'
        opened, tried, waited, error, said = self.returning(2)
        self.assertEqual((opened, tried, waited, error), ([0, .5], 4, .5, None))              # not there twice, then it opens
        self.assertEqual(said, ['Kodi iOS favourites_page: back after the screen had turned, 0.50 s'])
        self.assertEqual(self.returning(0), ([0, 0], 2, 0, None, []))                         # a screen that is upright already: no wait, no word
        self.assertEqual(self.returning(99), ([0], 22, 5, missing, []))                       # never: 5 s, then as before
        self.assertEqual(self.returning(99, first=True), ([], 1, 0, missing, []))             # the first opening is as it was
        self.assertEqual(self.returning(99, closes_at=3), ([0], 4, .75, None, []))            # Kodi closes: at once, and no error

    def test_the_page_does_not_jump_in_where_they_went_on_while_the_screen_turned(self):
        opened, tried, waited, error, said = self.returning(99, here=lambda waited: waited < .5)
        self.assertEqual((opened, tried, waited, error, said), ([0], 3, 5, None, []))
        self.assertEqual(self.returning(1, here=lambda waited: not 0 < waited < .6)[0], [0, .75])      # one moment of another window while it turns is not that

    def test_no_page_of_ours_opens_tmdb_helper_s_own_window(self):
        files = [(name, path) for name, path in shared_files.walk() if name.startswith(('migration/bundled-bootstrap/', 'migration/import-overlays/', 'migration/windows/'))]
        self.assertGreater(len(files), 300)
        for name, path in files:
            self.assertNotRegex(path.read_text(encoding='utf-8', errors='replace'), r'call_(auto|id|path|update)=|add_(tmdb|path|query)=', name)

    def test_a_favourite_without_an_id_can_still_be_removed(self):
        e = {'title': 'Some folder', 'kind': '', 'removable': True, 'tmdb': ''}
        self.assertEqual([o[1] for o in fp.menu_options(e)], ['remove'])

    def test_one_long_press_opens_one_menu(self):
        """A phone sends Back and then the menu key for one press. The second came while the menu was open and opened another one under it: that one stood there on a black page after the
        film (Android, 2027-01-01)."""
        opened, sizes, clock = [], [], [1000.0]

        class Window:
            def __init__(self, *a):
                pass

            def setProperty(self, *a):
                pass

            def getFocusId(self):
                return 9701

            def close(self):
                opened.append('closed')

            def doModal(self):
                self.rows, self.editing = [dict(title='F', kind='movie', tmdb='1', removable=True)], False
                press = lambda code: self.onAction(types.SimpleNamespace(getId=lambda: code, getButtonCode=lambda: 0, getAmount1=lambda: 0, getAmount2=lambda: 0))

                def pick(gui, spec):
                    opened.append('menu')
                    sizes.append(len(opened))
                    if len(opened) < 5:
                        press(117)                  # Kodi hands it to this page while the menu is open
                    clock[0] += 60                  # the film's page and the film
                    return -1
                with mock.patch.dict(sys.modules, favourites_import_page=types.SimpleNamespace(pick=pick)):
                    press(10)
                    press(117)                      # or right after the menu has gone
                    sizes.append(list(opened))
                    clock[0] += 2
                    press(117)                      # a new press
        import page_cover
        from contextlib import nullcontext
        xbmc = types.SimpleNamespace(Monitor=lambda: None, getCondVisibility=lambda what: False, log=lambda *a: None, LOGINFO=1)
        with mock.patch.dict(sys.modules, xbmc=xbmc, xbmcgui=types.SimpleNamespace(getCurrentWindowId=lambda: 10000, WindowXMLDialog=Window), xbmcvfs=types.SimpleNamespace()), \
                mock.patch.object(page_cover, 'covering', nullcontext), mock.patch.object(fp.time, 'time', lambda: clock[0]):
            fp.run()
        self.assertEqual(sizes, [1, ['menu'], 2])
        self.assertEqual(opened, ['menu', 'menu'])

    def test_the_page_reads_a_long_press_as_the_menu_not_back(self):
        source = (BOOT / 'favourites_page.py').read_text()
        self.assertIn('if hold_menu.pressed(action):', source)
        self.assertLess(source.index('if hold_menu.pressed(action):'), source.index('if code in BACK:'))


class Lookups(unittest.TestCase):
    def test_a_failed_lookup_is_tried_again(self):
        calls = []

        def search(query):
            calls.append(query)
            if len(calls) < 3:
                raise TimeoutError('slow')
            return [{'id': 1, 'media_type': 'tv', 'name': 'Black Clover', 'first_air_date': '2017-10-03', 'popularity': 50}]
        with mock.patch.object(fm, 'pause', lambda s: None):
            result = fm.run([{'title': 'Black Clover', 'rank': 1, 'line': 1}], search)
        self.assertEqual(len(result['matched']), 1)
        self.assertEqual(result['missing'], [])

    def test_a_lookup_that_keeps_failing_is_not_called_not_found(self):
        def search(query):
            raise TimeoutError('slow')
        with mock.patch.object(fm, 'pause', lambda s: None):
            result = fm.run([{'title': 'Black Clover', 'rank': 1, 'line': 1}], search)
        self.assertEqual([m.get('failed') for m in result['missing']], [True])


if __name__ == '__main__':
    unittest.main()
