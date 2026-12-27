"""Version 1.1: the Library page lists the Premiumize cloud with Google Drive and the phone (ios_library.pm_rows, cloud_entries, merge_*, downloaded_rows)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.dont_write_bytecode = True
import drivelibrary as lib
import ios_library as page
import premiumize_library as pm

MOVIES = [{'title': 'The Killer', 'year': '2023', 'season': '', 'episode': '', 'id': 'v1', 'name': 'The.Killer.2023.mkv', 'size': 5}]
SHOWS = [{'title': 'Breaking Bad', 'year': '2008', 'id': 'pm:breakingbad', 'name': 'Breaking Bad'}]
EPS = [{'title': 'Breaking Bad', 'year': '', 'season': '1', 'episode': '1', 'id': 'e1', 'name': 'S01E01.mkv', 'size': 5}]


def fake_listing(kind, state_dir, folder=None, **kw):
    return ((EPS if folder else (MOVIES if kind == 'movie' else SHOWS)), 'premiumize')


class Hooks(unittest.TestCase):
    def setUp(self):
        for name in ('listing',):
            patcher = patch.object(pm, name, fake_listing)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.art = lambda kind, title, year, key, cache, get, cached_only=False: {'poster': 'p.jpg', 'fanart': 'f.jpg', 'plot': 'x'}

    def lib(self):
        class L(object):
            artwork = staticmethod(self.art)
            play_url = staticmethod(lib.play_url)
            show_details = staticmethod(lambda *a, **k: {})
            season = staticmethod(lambda *a, **k: {})
        return L

    def test_movies_play_through_pm_play_and_are_labelled_premiumize(self):
        rows = page.pm_rows('movie', self.lib(), '/x', {}, '', None)
        path, label, art, info, folder = rows[0]
        self.assertEqual((label, info['source'], folder), ('The Killer', 'premiumize', False))
        self.assertEqual(parse_qs(urlsplit(path).query)['action'], ['pm_play'])

    def test_a_show_opens_the_merged_page_by_name(self):
        path, label, art, info, folder = page.pm_rows('tv', self.lib(), '/x', {}, '', None)[0]
        q = parse_qs(urlsplit(path).query)
        self.assertEqual((q['show'], q['merge'], folder), (['Breaking Bad'], ['1'], True))

    def test_a_movie_on_drive_and_in_premiumize_is_one_card_and_a_show_in_both_is_one_page(self):
        movie = lambda src, path: (path, 'The Killer', {}, {'mediatype': 'movie', 'year': '2023', 'source': src}, False)
        kept = page.merge_movies([movie('drive', 'D'), movie('premiumize', 'P')])
        self.assertEqual([r[0] for r in kept], ['D'])
        rows = [('d', 'Breaking Bad', {}, {'mediatype': 'tvshow', 'source': 'drive'}, True), ('p', 'Breaking Bad', {}, {'mediatype': 'tvshow', 'source': 'premiumize'}, True)]
        merged = page.merge_shows(rows)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0][3]['source'], 'multi')
        only = page.merge_shows([rows[1], ('q', 'Other', {}, {'mediatype': 'tvshow', 'source': 'premiumize'}, True)])
        self.assertEqual([r[3]['source'] for r in only], ['premiumize', 'premiumize'])

    def test_the_show_page_lists_cloud_episodes_with_their_play_link(self):
        with patch.object(lib, 'listing', lambda *a, **k: ([], None)):
            cloud = page.cloud_entries({'show': 'Breaking Bad'}, lib, '/x')
        self.assertEqual([(e['id'], e.get('_pm')) for e in cloud], [('e1', True)])
        rows = page.downloaded_rows({'show': 'Breaking Bad'}, lib, '/x', [], {}, '', cloud)
        route = rows[0][0]
        self.assertEqual(parse_qs(urlsplit(route).query)['action'], ['pm_play'])
        self.assertEqual(rows[0][3]['source'], 'premiumize')

    def test_the_long_press_never_offers_remove_for_a_cloud_row(self):
        import ios_remove
        self.assertIsNone(ios_remove.target('plugin://x?action=pm_play&id=1', 'The Killer', {'source': 'premiumize', 'mediatype': 'movie'}))
        self.assertIsNone(ios_remove.target('plugin://x', 'Show', {'source': 'multi', 'mediatype': 'tvshow'}))


if __name__ == '__main__':
    unittest.main()
