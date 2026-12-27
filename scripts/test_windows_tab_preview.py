import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1] / 'migration/windows'
sys.path.insert(0, str(root / 'service.kodi.windows.bootstrap'))
import tab_preview  # noqa: E402

INCLUDES = ('<includes><variable name="Portrait_Cache_Hero_movies"><value condition="x"></value>'
            '<value condition="y">plugin://plugin.video.kodi.ios.watch/?action=cached&amp;key=hero.1102</value><value>plugin://tmdb</value></variable>'
            '<variable name="Portrait_Cache_Row_movies_3"><value condition="a">plugin://plugin.video.kodi.ios.watch/?action=cached&amp;key=rm3</value></variable>'
            '<variable name="Portrait_Cache_Row_home_5"><value>plugin://plugin.video.kodi.ios.watch/?action=cached&amp;key=rh5</value></variable>'
            '<variable name="Other"><value>plugin://x/?action=cached&amp;key=nope</value></variable></includes>')
HOME = ('<window><controls>'
        '<control type="list" id="14000"><content target="videos">$VAR[Portrait_Cache_Hero_movies]</content></control>'
        '<control type="group"><control type="list" id="15003"><content target="videos">$VAR[Portrait_Cache_Row_movies_3]</content></control></control>'
        '<control type="list" id="5004"><content target="videos">$VAR[Portrait_Cache_Row_home_5]</content></control>'
        '<control type="list" id="15002"><content target="videos">videodb://movies/titles/</content></control>'
        '<control type="list" id="15009"><content target="videos">$VAR[Other]</content></control>'
        '</controls></window>')
HERO = [{'label': 'Avengers: Doomsday', 'info': {'genre': "['Science Fiction', 'Action']", 'year': '2026', 'mpaa': 'PG-13', 'plot': 'Heroes.'},
         'art': {'fanart': 'image://https%3a%2f%2fimg%2ff.jpg/', 'poster': 'image://p/'}}]
ROW = [{'label': 'One', 'art': {'poster': 'image://one/'}}, {'label': 'No art', 'art': {}}, {'label': 'Two', 'art': {'poster': 'image://two/'}}]


class Window:
    def __init__(self):
        self.values = {}

    def setProperty(self, name, value):
        self.values[name] = value


class TabPreview(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.skin = base / 'skin'
        self.skin.mkdir()
        (self.skin / 'Home.xml').write_text(HOME, encoding='utf-8')
        (self.skin / 'Includes_Portrait.xml').write_text(INCLUDES, encoding='utf-8')
        self.profile = base / 'profile'
        listings = self.profile / tab_preview.LISTINGS
        listings.mkdir(parents=True)
        for key, items in (('hero.1102', HERO), ('rm3', ROW), ('rh5', ROW[:1])):
            (listings / (key + '.json')).write_text(json.dumps({'format': 1, 'key': key, 'items': items}), encoding='utf-8')

    def test_each_list_is_matched_to_its_saved_copy_from_the_built_page(self):
        self.assertEqual(tab_preview.list_keys(HOME, INCLUDES), {14000: 'hero.1102', 15003: 'rm3', 5004: 'rh5'})   # videodb and other add-ons are not saved copies

    def test_the_hero_gets_its_first_items_picture_title_line_and_plot(self):
        values = tab_preview.hero_properties(14000, HERO[0])
        self.assertEqual(values['Portrait.Preview.14000.fanart'], 'image://https%3a%2f%2fimg%2ff.jpg/')    # the same address the hero draws: its cached copy
        self.assertEqual(values['Portrait.Preview.14000.label'], 'Avengers: Doomsday')
        self.assertEqual(values['Portrait.Preview.14000.sub'], 'Science Fiction / Action  ·  2026  ·  PG-13')   # as the hero shows Genre, Year, MPAA
        self.assertEqual(values['Portrait.Preview.14000.plot'], 'Heroes.')
        self.assertEqual(tab_preview.hero_properties(1, {'art': {'landscape': 'L'}})['Portrait.Preview.1.fanart'], 'L')

    def test_a_row_gets_its_first_posters_and_clears_the_rest(self):
        values = tab_preview.row_properties(15003, ROW, posters=3)
        self.assertEqual([values['Portrait.Preview.15003.%d.poster' % n] for n in range(3)], ['image://one/', 'image://two/', ''])   # an item with no poster is skipped
        self.assertEqual([values['Portrait.Preview.15003.%d.label' % n] for n in range(3)], ['One', 'Two', ''])

    def test_publish_sets_them_on_home_and_says_so(self):
        window, logs = Window(), []
        values = tab_preview.publish(window, str(self.skin), str(self.profile), logs.append)
        self.assertEqual(window.values, values)
        self.assertEqual(window.values['Portrait.Preview.14000.label'], 'Avengers: Doomsday')
        self.assertEqual(window.values['Portrait.Preview.15003.0.poster'], 'image://one/')
        self.assertEqual(window.values['Portrait.Preview.5004.0.label'], 'One')
        self.assertEqual(len(values), 4 + 2 * 2 * tab_preview.POSTERS)
        self.assertTrue(logs[0].startswith('Kodi Windows tab previews: 3 lists, 1 heroes, %d values in' % len(values)))

    def test_a_missing_or_broken_copy_or_skin_file_sets_nothing_for_it_and_never_raises(self):
        (self.profile / tab_preview.LISTINGS / 'rm3.json').write_text('not json', encoding='utf-8')
        window, logs = Window(), []
        tab_preview.publish(window, str(self.skin), str(self.profile), logs.append)
        self.assertNotIn('Portrait.Preview.15003.0.poster', window.values)
        (self.skin / 'Home.xml').unlink()
        window, logs = Window(), []
        self.assertEqual(tab_preview.publish(window, str(self.skin), str(self.profile), logs.append), {})
        self.assertEqual(logs, ['Kodi Windows tab previews: not set (FileNotFoundError)'])

    def test_it_uses_the_page_strings_and_poster_count(self):
        sys.path.insert(0, str(root / 'ui'))
        import importlib.util
        spec = importlib.util.spec_from_file_location('wh_preview', str(root / 'ui/home.py'))
        home = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(home)
        self.assertEqual(tab_preview.POSTERS, home.PREVIEW_POSTERS)
        self.assertEqual(home.PREVIEW % (14000, 'label'), 'Window(Home).Property(%s14000.label)' % tab_preview.PREFIX)
        self.assertEqual(tuple(sorted(home.HEROES.values())), tab_preview.HEROES)

    def test_the_first_screen_pictures_are_fetched_at_once_heroes_first_each_once(self):
        """Owner 2026-12-18 (fresh profile): 'still slow to open upon first open': no preview picture had been downloaded yet."""
        values = {'Portrait.Preview.15004.0.poster': 'image://https%3a%2f%2fb/', 'Portrait.Preview.15003.1.poster': 'image://https%3a%2f%2fa2/',
                  'Portrait.Preview.15003.0.poster': 'image://https%3a%2f%2fa1/', 'Portrait.Preview.5004.0.poster': 'image://https%3a%2f%2fa1/',
                  'Portrait.Preview.14000.fanart': 'image://https%3a%2f%2fhero/', 'Portrait.Preview.14000.label': 'Title',
                  'Portrait.Preview.15003.2.poster': '', 'Portrait.Preview.15003.3.poster': 'special://skin/x.png', 'Portrait.Preview.15003.4.poster': 'https://plain/p.jpg'}
        self.assertEqual(tab_preview.first_pictures(values), ['image://https%3a%2f%2fhero/', 'image://https%3a%2f%2fa1/', 'image://https%3a%2f%2fa2/',
                                                              'https://plain/p.jpg', 'image://https%3a%2f%2fb/'])
        opened, logs = [], []

        class Handle:
            def close(self):
                pass

        def open_file(path):
            opened.append(path)
            if 'b/' in path:
                raise OSError('offline')
            return Handle()
        got = tab_preview.warm(values, open_file, lambda: False, logs.append, workers=1)
        self.assertEqual(opened[-1], 'image://https%3a%2f%2fb/')
        self.assertIn('image://https%3A%2F%2Fplain%2Fp.jpg/', opened)    # a plain address goes through Kodi's image:// form (that caches it)
        self.assertEqual(got, 4)
        self.assertTrue(logs[0].startswith('Kodi Windows tab previews: 4 first-screen pictures in the picture cache in'))
        self.assertTrue(logs[0].endswith(', 1 failed'))
        opened.clear()
        self.assertEqual(tab_preview.warm(values, open_file, lambda: True, logs.append), 0)   # a video plays: nothing fetched
        self.assertEqual(opened, [])

    def test_the_service_publishes_them_first(self):
        text = (root / 'service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        run = text[text.index('def run():'):]
        self.assertIn('tab_preview.publish(xbmcgui.Window(10000)', run)
        self.assertLess(run.index('tab_preview.publish'), run.index('elementum_stale.clear'))
        self.assertLess(run.index('target=tab_preview.warm'), run.index('elementum_stale.clear'))   # and their pictures straight after


if __name__ == '__main__':
    unittest.main()
