"""Option A of the season selector (owner, 2026-11-28): the "Season ⌄" link, its menu sheet and the script that fills and acts on it (ISSUE-516)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.dont_write_bytecode = True
sys.path[:0] = [str(BOOT / 'resources/lib'), str(BOOT)]
import portrait
import pages
import season_menu as sm


def files():
    return portrait.portrait_files(ROOT / 'nonexistent-skin', ROOT / 'nonexistent-profile') if False else None


def answer(*seasons):
    return {'result': {'files': [{'file': 'plugin://x/?season=%d' % n, 'label': label, 'season': n} for n, label in seasons]}}


class Script(unittest.TestCase):
    ARCS = answer((1, 'Romance Dawn'), (2, 'Orange Town'), (3, 'Syrup Village'), (4, 'Gaimon'))

    def test_the_seasons_are_listed_in_the_folders_order_first_season_at_the_top(self):
        rows = sm.rows(self.ARCS); self.assertEqual([r['label'] for r in rows], ['Romance Dawn', 'Orange Town', 'Syrup Village', 'Gaimon']); self.assertEqual(rows[2]['season'], 3)
        self.assertEqual(sm.rows(None), []); self.assertEqual(sm.rows({'result': {'files': [{'label': 'no path'}, {'file': 'p', 'label': ''}]}}), [])
        self.assertIsNone(sm.rows({'result': {'files': [{'file': 'p', 'label': 'Specials'}]}})[0]['season'])

    def test_the_shown_season_is_found_by_position_on_a_seasons_page_and_by_number_on_an_episodes_page(self):
        rows = sm.rows(self.ARCS)
        self.assertEqual((sm.shown(rows, 'seasons', index='3'), sm.shown(rows, 'seasons', index='99'), sm.shown(rows, 'seasons', index='x')), (2, 3, 0))
        self.assertEqual((sm.shown(rows, 'tmdb', season='4'), sm.shown(rows, 'library', season='2'), sm.shown(rows, 'tmdb', season='9'), sm.shown(rows, 'tmdb', season='')), (3, 1, 0, 0))

    def test_a_pick_moves_the_seasons_page_or_goes_up_and_across(self):
        rows = sm.rows(self.ARCS)
        self.assertEqual(sm.after('seasons', rows, 3), ['SetFocus(50,4,absolute)', 'Control.Move(50,-1)'])
        self.assertEqual(sm.after('tmdb', rows, 1), ['Action(ParentDir)', 'Container.Update("plugin://x/?season=2")'])
        one = [{'label': 'Orange Town', 'path': 'plugin://plugin.video.kodi.ios.watch/?action=onepace&season=2', 'season': 2}]
        self.assertEqual(sm.after('library', one, 0), ['Container.Update("plugin://plugin.video.kodi.ios.watch/?action=onepace&season=2")'])   # ISSUE-507: no ParentDir for One Pace

    def test_the_script_asks_kodi_for_the_pages_own_folder_index_and_season(self):
        labels = {'Container(50).FolderPath': 'plugin://x/?action=onepace', 'Container(50).CurrentItem': '5', 'Container(52).ListItem.Season': '3',
                  'Container(52).ListItem.Property(KodiIOS.SeasonsPath)': 'plugin://lib/?show=A', 'Container(52).ListItem.Property(tvshow.tmdb_id)': '1399'}
        get = lambda k: labels.get(k, '')
        self.assertEqual(sm.context('seasons', get), ('plugin://x/?action=onepace', '5', ''))
        self.assertEqual(sm.context('library', get), ('plugin://lib/?show=A', '', '3'))
        self.assertEqual(sm.context('tmdb', get), ('plugin://plugin.video.themoviedb.helper/?info=seasons&tmdb_type=tv&tmdb_id=1399', '', '3'))
        self.assertEqual(sm.context('tmdb', lambda k: '')[0], '')   # no id, no request (build 615 log)

    def test_run_does_nothing_for_a_bad_call_or_a_show_with_one_season(self):
        class Kodi:
            logged = []
            def executeJSONRPC(self, text): return __import__('json').dumps(answer((1, 'Only')))
            def log(self, *a): self.logged.append(a)
            def sleep(self, ms): pass
            LOGINFO = 1
            def getInfoLabel(self, k): return ''
            def executebuiltin(self, b): raise AssertionError(b)
        self.assertIsNone(sm.run(['mode=nope', 'path=x'], Kodi(), object())); self.assertIsNone(sm.run(['mode=seasons'], Kodi(), object()))   # the page gave no folder
        self.assertIsNone(sm.run(['mode=seasons', 'path=plugin://x'], Kodi(), object()))


class Skin(unittest.TestCase):
    def test_the_menu_sheet_has_a_scrolling_list_a_tick_and_a_way_out(self):
        class P:   # the portrait module is the generator's page object
            pass
        xml = pages.season_menu_sheet(portrait)
        root = ET.fromstring(xml)
        lst = root.find(".//control[@id='%d']" % pages.MENU_LIST); self.assertEqual(lst.get('type'), 'list')
        self.assertEqual(int(lst.findtext('height')), pages.MENU_ROWS * 124)   # seven whole rows: no row is cut at the bottom while it rests
        self.assertIn("ListItem.Property(on)", xml); self.assertIn('check.png', xml)
        self.assertIn('Container(%d).HasNext' % pages.MENU_LIST, xml)   # a fade and a chevron while more rows are below
        self.assertIsNotNone(root.find(".//control[@id='%d']" % pages.MENU_DONE)); self.assertIsNotNone(root.find(".//control[@id='9099']"))
        self.assertIn(pages.SEASON_MENU, pages.HANDMADE)

    def test_the_script_is_a_page_the_link_can_run(self):
        spec = importlib.util.spec_from_file_location('boot_default', BOOT / 'default.py'); d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)
        self.assertIn('season_menu', d.PAGES); self.assertEqual(sm.WINDOW, pages.SEASON_MENU); self.assertEqual(sm.LIST, pages.MENU_LIST)


if __name__ == '__main__':
    unittest.main()
