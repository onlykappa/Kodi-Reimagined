"""The Download button's script (downloads/start/download.py): which film it means, and what it says when it does not start."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import types
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.BOOT / 'resources/lib'))
FILE = shared_files.path('migration/bundled-bootstrap/download.py')
spec = importlib.util.spec_from_file_location('download_start', str(FILE))
start = importlib.util.module_from_spec(spec)
spec.loader.exec_module(start)
ROW = 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=3085'


class Film(unittest.TestCase):
    def find(self, page, values=None, answer=None):
        self.asked, self.values = [], dict(values or {})

        def look(film):
            self.asked.append((film['titles'], film['year'], film['imdb']))
            return dict(film, tmdb=answer)
        return start.film_of_page(lambda label: page.get(label, ''), self.values, look)

    def test_a_search_rows_film_is_known_by_its_address(self):
        """HOME PC, 2026-12-31: "This item has no TMDb id" on a page opened from a Search result."""
        page = {'ListItem.Title': 'His Girl Friday', 'ListItem.Year': '1940', 'ListItem.FileNameAndPath': ROW}
        self.assertEqual(self.find(page, {'title': 'His Girl Friday'}), '3085')
        self.assertEqual(self.find(page), '3085')                                      # the button's words came empty too
        self.assertEqual((self.values['title'], self.values['year'], self.asked), ('His Girl Friday', '1940', []))

    def test_else_by_title_and_year(self):
        page = {'ListItem.Title': 'His Girl Friday', 'ListItem.Year': '1940'}
        self.assertEqual(self.find(page, answer='3085'), '3085')
        self.assertEqual(self.asked, [(['His Girl Friday'], 1940, None)])
        self.assertIsNone(self.find({'ListItem.Title': 'His Girl Friday'}, answer='3085'))      # a title alone may be another film
        self.assertEqual(self.asked, [])

    def test_another_focused_film_is_never_taken(self):
        page = {'ListItem.Title': 'Charade', 'ListItem.UniqueID(tmdb)': '4808', 'ListItem.IMDBNumber': 'tt0056923', 'ListItem.FileNameAndPath': ROW}
        self.assertIsNone(self.find(page, {'title': 'His Girl Friday'}, '1'))
        self.assertEqual(self.find(page, {'title': 'Charade'}), '4808')
        show = {'ListItem.Title': 'Lanterns', 'ListItem.Property(tmdb_type)': 'tv', 'ListItem.Property(tmdb_id)': '7'}
        self.assertIsNone(self.find(show, {'title': 'Lanterns'}))


class Named(unittest.TestCase):
    """A film that came with its number but no title (Android 11, 2026-12-31: "own: download result=unsupported")."""
    PAGE = {'ListItem.Title': 'Big Buck Bunny', 'ListItem.Year': '2008', 'ListItem.UniqueID(tmdb)': '10378'}

    def name(self, page, tmdb='10378', look=None, **values):
        start.name_film(lambda label: page.get(label, ''), values, tmdb, look)
        return values.get('title'), values.get('year')

    def test_the_open_page_gives_title_and_year(self):
        self.assertEqual(self.name(self.PAGE), ('Big Buck Bunny', '2008'))
        self.assertEqual(self.name(self.PAGE, title='', year='2007'), ('Big Buck Bunny', '2007'))

    def test_another_films_page_gives_nothing(self):
        self.assertEqual(self.name(self.PAGE, tmdb='4808', title='', year=''), ('', ''))
        self.assertEqual(self.name({}, title='', year='2008'), ('', '2008'))

    def test_a_page_without_a_number_still_names_it(self):
        page = {'ListItem.Title': 'Big Buck Bunny', 'ListItem.Year': '2008'}
        self.assertEqual(self.name(page, look=mock.Mock(side_effect=OSError('no line'))), ('Big Buck Bunny', '2008'))
        self.assertEqual(self.name(page, look=lambda film: dict(film, tmdb=10378)), ('Big Buck Bunny', '2008'))
        self.assertEqual(self.name(page, look=lambda film: dict(film, tmdb=1)), (None, None))

    def test_the_script_hands_the_name_on(self):
        """run() itself: the number arrives, the title does not, and the app's own download is asked with both."""
        asked = []
        xbmc = mock.MagicMock()
        xbmc.getInfoLabel = lambda label: self.PAGE.get(label, '')
        own = types.SimpleNamespace(enabled=lambda: True, start_one=lambda values: asked.append(values) or True)
        fakes = {'xbmc': xbmc, 'xbmcgui': mock.MagicMock(), 'win_dialogs': mock.MagicMock(), 'busy_hold': mock.MagicMock(), 'own_download': own,
                 'peer_download': types.SimpleNamespace(wanted=lambda: False)}
        with mock.patch.dict(sys.modules, fakes), mock.patch.object(start, 'owned_copy', lambda *a, **k: None), \
                mock.patch.object(sys, 'argv', ['download.py', 'kind=movie', 'tmdb=10378', 'title=', 'year=2008']):
            start.run()
        self.assertEqual([(a['tmdb'], a['title'], a['year']) for a in asked], [('10378', 'Big Buck Bunny', '2008')])


class Ends(unittest.TestCase):
    def cards(self, error):
        shown = []
        dialog = types.SimpleNamespace(retry=lambda *words: shown.append(words) and False)
        kodi = types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, LOGERROR=4)
        with mock.patch.dict(sys.modules, {'xbmc': kodi, 'xbmcgui': types.SimpleNamespace(Dialog=lambda: None), 'win_dialogs': types.SimpleNamespace(wrap=lambda d: dialog)}), \
                mock.patch.object(start, 'run', side_effect=error):
            start.main()
        return len(shown)

    def test_back_on_the_p2p_question_ends_in_silence(self):
        self.assertEqual(self.cards(start.dl.Canceled('P2P is not on')), 0)
        self.assertEqual(self.cards(OSError('no line')), 1)


if __name__ == '__main__':
    unittest.main()
