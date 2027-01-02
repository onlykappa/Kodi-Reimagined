"""Reimagined settings (Version 1.1, board reimagined-settings-mockups.html, Option A + Screen 3): the move table, the page's rows on both apps, search and the quick switch."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from unittest import mock
import importlib.util
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import debrid_choice
import debrid_services as ds
import reimagined_settings as rs
import settings_page
import settings_search


def load_windows_settings():
    spec = importlib.util.spec_from_file_location('windows_settings_r', ROOT / 'migration/windows/ui/settings.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


win = load_windows_settings()
ALL = {k: {'status': 'supported'} for k in win.NAMES}
SIGNED = {'alldebrid': True, 'torbox': False, 'realdebrid': True, 'premiumize': True}
WIN_NAME = {rs.ITEMS[k][0]: name for k, name in rs.WINDOWS_LABEL.items()}   # 1.2 board 12: Favourites is 'Import favourites list' on the PC
PHONE_ONLY = {rs.label(k) for k, item in rs.ITEMS.items() if item[4] == 'phone'}   # e.g. AI Upscale: gone from the PC (1.2 board 12, owner 2026-12-23)


class MoveTable(unittest.TestCase):
    """Nothing is lost: every row the old Settings had is somewhere in the new one."""

    def where(self, label):
        windows = [row[1][0] for _, items in win.reimagined_rows(ALL) for row in items] + [r[0] for r in win.right_rows(ALL)]
        phone = [rs.label(k) for _, keys in rs.rows('phone') for k in keys] + [r[1] for g in settings_page.ROOT for r in g]
        return windows, phone

    def test_every_row_in_the_table_is_where_the_table_says(self):
        windows, phone = self.where('')
        for label, old, new in rs.MOVES:
            if new == 'hidden':
                self.assertNotIn(label, windows)
                self.assertNotIn(label, phone)
                continue
            if label not in PHONE_ONLY:
                self.assertIn(WIN_NAME.get(label, label), windows, label)
            if label != 'Favourites':      # board mobile-11: the PC's row only; a phone reaches them under Library
                self.assertIn(label, phone, label)

    def test_a_row_moved_to_reimagined_is_on_the_page_and_off_settings_home(self):
        home_windows = [r[0] for r in win.right_rows(ALL)]
        home_phone = [r[1] for g in settings_page.ROOT for r in g]
        page = [rs.label(k) for _, keys in rs.rows('win') for k in keys]
        phone_page = [rs.label(k) for _, keys in rs.rows('phone') for k in keys]
        for label, old, new in rs.MOVES:
            if new == 'reimagined':
                self.assertIn(label, phone_page if label in PHONE_ONLY else page, label)
                self.assertNotIn(label, home_windows, label)
                self.assertNotIn(label, home_phone, label)
            elif new == 'home':
                self.assertIn(label, home_windows, label)

    def test_the_kodi_list_is_kodis_own_pages_only(self):
        # Version 1.2 Set 2 boards 3 and 5: the PC list ends with our Live TV page and Games (Coming soon), after Kodi's own pages.
        self.assertEqual([r[0] for r in win.right_rows(ALL)], list(rs.KODI_PAGES) + ['Live TV', 'Games'])
        self.assertEqual(win.right_rows(ALL)[-1][1], 'Coming soon')
        self.assertEqual([r[1] for r in settings_page.ROOT[1]], ['Skin', 'Interface', 'Customisation', 'Player', 'Media', 'System', 'Services', 'Profiles', 'Add-ons'])
        self.assertEqual(settings_page.ROOT_HEADINGS, {1: 'Kodi'})

    def test_the_four_groups_and_the_debrid_row_first(self):
        self.assertEqual([h for h, _ in rs.rows('phone')], ['Watching', 'Library & storage', 'App', 'Help'])
        self.assertEqual(rs.rows('win', lambda cap: True)[0][1], ['debrid', 'streaming', 'providers', 'p2p'])        # 1.2 board 12: no AI Upscale on the PC; 1.3: P2P
        self.assertEqual(rs.rows('phone')[0][1], ['debrid', 'streaming', 'providers', 'p2p', 'upscale'])     # board mobile-11; AI Upscale says Coming soon
        self.assertIn('favourites', dict(rs.rows('win'))['App'])     # kept: on the PC its manager has no other way in (asked of the owner)
        self.assertEqual(dict(rs.rows('win'))['Help'], ['report', 'export', 'files', 'events', 'info'])      # board settings-31, choice A
        self.assertIn('recovery', dict(rs.rows('phone'))['Help'])
        self.assertNotIn('recovery', dict(rs.rows('win'))['Help'])
        self.assertNotIn('AirPlay', ' '.join(rs.label(k) for k in rs.ITEMS))

    def test_the_old_saved_sources_row_is_gone(self):      # Providers has the Saved links card instead (board v1.2/settings-34)
        for platform in ('win', 'phone'):
            self.assertFalse(any('saved_sources' in keys for _, keys in rs.rows(platform)), platform)

    def test_windows_drops_what_the_capability_table_says_it_lacks(self):
        table = dict(ALL, preparation_conversion={'status': 'unsupported'})
        labels = [row[1][0] for _, items in win.reimagined_rows(table) for row in items]
        self.assertNotIn('AI Upscale', labels)
        self.assertIn('Streaming', labels)

    def test_new_badge_only_on_the_card(self):
        self.assertEqual([r for g in settings_page.ROOT for r in g if r[6] and isinstance(r[6], tuple)][0][1], 'Reimagined settings')
        self.assertEqual(win.xml(ALL).count('[B]NEW[/B]'), 1)
        self.assertEqual(win.reimagined_xml(ALL).count('[B]NEW[/B]'), 0)          # Sir 2026-12-24: it cut "Pre-integrated add-ons"

    def test_ids_are_unique_and_the_boards_left_off_rows_are_gone(self):
        ids = [n for _, items in settings_page.reimagined_groups() for n, _ in items]
        self.assertEqual(len(ids), len(set(ids)))
        keys = {k for _, items in settings_page.reimagined_groups() for _, k in items}
        self.assertFalse(keys & {'library', 'favourites', 'activity'})      # board mobile-11


class Search(unittest.TestCase):
    def test_every_page_row_is_found_in_its_new_place(self):
        for windows in (False, True):
            found = {e[0]: e for e in settings_page.reimagined_entries(windows)}
            for _, keys in rs.rows('win' if windows else 'phone'):
                for key in keys:
                    self.assertIn(rs.label(key), found)
                    self.assertTrue(found[rs.label(key)][2])
        self.assertEqual({e[1] for e in settings_page.reimagined_entries(True)}, {'Reimagined settings \u203a %s' % h for h, _ in rs.rows('win')})

    def test_the_search_index_has_them(self):
        labels = [e[0] for e in settings_search.page_entries(settings_page)]
        for label in ('Streaming', 'Providers', 'Library status', 'Where downloads go', 'Premiumize cloud', 'Debrid service', 'Information'):
            self.assertIn(label, labels, label)
        import os
        with mock.patch.object(os, 'name', 'posix'):
            self.assertIn('AI Upscale', [e[0] for e in settings_search.page_entries(settings_page)])     # the phone still finds it
        self.assertNotIn('AI Upscale', [e[0] for e in settings_page.reimagined_entries(True)])             # the PC does not


class Values(unittest.TestCase):
    def test_the_card_and_the_row_name_the_service_in_use(self):
        self.assertEqual(rs.card_line(SIGNED, debrid_choice.REALDEBRID), 'Real-Debrid in use \u00b7 streaming, storage & more')
        self.assertIn('\u25cf Real-Debrid in use', rs.debrid_value(SIGNED, debrid_choice.REALDEBRID))
        self.assertIn('\u25cf Real-Debrid[/COLOR]', rs.debrid_value(SIGNED, debrid_choice.REALDEBRID, phone=True))
        self.assertEqual(rs.card_line(SIGNED, debrid_choice.REALDEBRID, short=True), 'Real-Debrid in use \u00b7 streaming & more')      # Windows: the card is narrow
        self.assertEqual(rs.card_line({k: False for k in SIGNED}, debrid_choice.DEFAULT), 'Streaming, library, storage & more')
        self.assertEqual(rs.debrid_value(SIGNED, debrid_choice.OFF), 'None in use')
        self.assertEqual(rs.debrid_value({k: False for k in SIGNED}, debrid_choice.DEFAULT), 'Not signed in')

    def test_storage_values(self):
        self.assertEqual((rs.drive_value(0), rs.drive_value(1), rs.drive_value(2)), ('Not signed in', '1 account', '2 accounts'))
        self.assertEqual((rs.premiumize_value(False, ''), rs.premiumize_value(True, '12.4 GB'), rs.premiumize_value(True, '')), ('Not signed in', '12.4 GB used', 'Signed in'))
        got = rs.values(SIGNED, debrid_choice.REALDEBRID, 'Google Drive', 1, True, '0 MB')
        self.assertEqual(sorted(got), ['KodiIOS.Rv.card', 'KodiIOS.Rv.debrid', 'KodiIOS.Rv.drive', 'KodiIOS.Rv.premiumize', 'KodiIOS.Rv.where'])

if __name__ == '__main__':
    unittest.main()
