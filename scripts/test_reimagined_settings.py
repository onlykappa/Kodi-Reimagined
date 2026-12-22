"""Reimagined settings (Version 1.1, board reimagined-settings-mockups.html, Option A + Screen 3): the move table, the page's rows on both apps, search and the quick switch."""
import sys
import tempfile
import unittest
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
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
            self.assertIn(label, windows, label)
            self.assertIn(label, phone, label)

    def test_a_row_moved_to_reimagined_is_on_the_page_and_off_settings_home(self):
        home_windows = [r[0] for r in win.right_rows(ALL)]
        home_phone = [r[1] for g in settings_page.ROOT for r in g]
        page = [rs.label(k) for _, keys in rs.rows('win') for k in keys]
        for label, old, new in rs.MOVES:
            if new == 'reimagined':
                self.assertIn(label, page, label)
                self.assertNotIn(label, home_windows, label)
                self.assertNotIn(label, home_phone, label)
            elif new == 'home':
                self.assertIn(label, home_windows, label)

    def test_the_kodi_list_is_kodis_own_pages_only(self):
        self.assertEqual([r[0] for r in win.right_rows(ALL)], list(rs.KODI_PAGES))
        self.assertEqual([r[1] for r in settings_page.ROOT[1]], ['Skin', 'Interface', 'Customisation', 'Player', 'Media', 'System', 'Services', 'Profiles', 'Add-ons'])
        self.assertEqual(settings_page.ROOT_HEADINGS, {1: 'Kodi'})

    def test_the_four_groups_and_the_debrid_row_first(self):
        self.assertEqual([h for h, _ in rs.rows('phone')], ['Watching', 'Library & storage', 'App', 'Help'])
        self.assertEqual(rs.rows('win', lambda cap: True)[0][1][:4], ['debrid', 'streaming', 'providers', 'upscale'])
        self.assertEqual(dict(rs.rows('win'))['Help'], ['export', 'files', 'events', 'info'])
        self.assertIn('recovery', dict(rs.rows('phone'))['Help'])
        self.assertNotIn('recovery', dict(rs.rows('win'))['Help'])
        self.assertNotIn('AirPlay', ' '.join(rs.label(k) for k in rs.ITEMS))

    def test_windows_drops_what_the_capability_table_says_it_lacks(self):
        table = dict(ALL, preparation_conversion={'status': 'unsupported'})
        labels = [row[1][0] for _, items in win.reimagined_rows(table) for row in items]
        self.assertNotIn('AI Upscale', labels)
        self.assertIn('Streaming', labels)

    def test_one_new_badge_and_only_on_the_card(self):
        self.assertEqual([r for g in settings_page.ROOT for r in g if r[6] and isinstance(r[6], tuple)][0][1], 'Reimagined settings')
        self.assertEqual(win.xml(ALL).count('[B]NEW[/B]'), 1)
        self.assertNotIn('NEW', win.reimagined_xml(ALL))

    def test_ids_are_unique_and_the_library_row_id_is_what_back_returns_to(self):
        ids = [n for _, items in settings_page.reimagined_groups() for n, _ in items]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(dict((k, n) for _, items in settings_page.reimagined_groups() for n, k in items)['library'], 9709)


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
        for label in ('Streaming', 'Providers', 'Library status', 'AI Upscale', 'Where downloads go', 'Premiumize cloud', 'Debrid service', 'Information'):
            self.assertIn(label, labels, label)


class Values(unittest.TestCase):
    def test_the_card_and_the_row_name_the_service_in_use(self):
        self.assertEqual(rs.card_line(SIGNED, debrid_choice.REALDEBRID), 'Real-Debrid in use \u00b7 streaming, storage & more')
        self.assertIn('\u25cf Real-Debrid in use', rs.debrid_value(SIGNED, debrid_choice.REALDEBRID))
        self.assertEqual(rs.card_line(SIGNED, debrid_choice.REALDEBRID, short=True), 'Real-Debrid in use \u00b7 streaming & more')      # Windows: the card is narrow
        self.assertEqual(rs.card_line({k: False for k in SIGNED}, debrid_choice.DEFAULT), 'Streaming, library, storage & more')
        self.assertEqual(rs.debrid_value(SIGNED, debrid_choice.OFF), 'None in use')
        self.assertEqual(rs.debrid_value({k: False for k in SIGNED}, debrid_choice.DEFAULT), 'Not signed in')

    def test_storage_values(self):
        self.assertEqual((rs.drive_value(0), rs.drive_value(1), rs.drive_value(2)), ('Not signed in', '1 account', '2 accounts'))
        self.assertEqual((rs.premiumize_value(False, ''), rs.premiumize_value(True, '12.4 GB'), rs.premiumize_value(True, '')), ('Not signed in', '12.4 GB used', 'Signed in'))
        got = rs.values(SIGNED, debrid_choice.REALDEBRID, 'Google Drive', 1, True, '0 MB')
        self.assertEqual(sorted(got), ['KodiIOS.Rv.card', 'KodiIOS.Rv.debrid', 'KodiIOS.Rv.drive', 'KodiIOS.Rv.premiumize', 'KodiIOS.Rv.where'])


class QuickSwitch(unittest.TestCase):
    def test_signed_in_services_first_each_with_its_premium_date_and_the_one_in_use_marked(self):
        spec, keys = rs.switch_spec(SIGNED, debrid_choice.REALDEBRID, {'realdebrid': 'premium until 6 Jan 2027', 'alldebrid': 'premium until 29 Dec 2026'})
        self.assertEqual(keys, ['alldebrid', 'realdebrid', 'premiumize', 'torbox'])
        by = {k: r for k, r in zip(keys, spec['rows'])}
        self.assertEqual((by['realdebrid']['tag'], by['realdebrid']['detail']), ('In use', 'Premium until 6 Jan 2027'))
        self.assertEqual(by['alldebrid']['tag'], 'Use this')
        self.assertEqual((by['torbox']['tag'], by['torbox']['detail']), ('Sign in', 'Not signed in'))
        self.assertEqual((spec['link'], spec['button']), ('Manage in Accounts \u203a', 'Done'))

    def test_a_tap_makes_that_service_the_one_in_use_and_turns_the_others_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = tmp + '/'
            debrid_choice.write(debrid_choice.REALDEBRID, profile)
            told = []
            self.assertTrue(rs.make_current('alldebrid', SIGNED, debrid_choice.REALDEBRID, profile, lambda *a: told.append(a)))
            self.assertEqual(debrid_choice.read(profile), debrid_choice.ALLDEBRID)
            self.assertEqual(ds.active(SIGNED, debrid_choice.read(profile)), 'alldebrid')      # one at a time (DEC-103)
            self.assertEqual(told[0][:2], ('info', 'AllDebrid is now in use'))

    def test_the_rule_is_the_debrid_services_pages_not_a_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = tmp + '/'
            for key in ('alldebrid', 'realdebrid', 'premiumize'):
                debrid_choice.write(debrid_choice.REALDEBRID, profile)
                quick = rs.make_current(key, SIGNED, debrid_choice.REALDEBRID, profile)
                page_word = ds.toggle(key, SIGNED, debrid_choice.REALDEBRID)
                if key == 'realdebrid':
                    self.assertFalse(quick)          # already in use: nothing changes (the page's switch would turn it off, the quick switch never does)
                else:
                    self.assertEqual(debrid_choice.read(profile), page_word)

    def test_a_service_not_signed_in_is_not_made_current(self):
        self.assertFalse(rs.make_current('torbox', SIGNED, debrid_choice.REALDEBRID))


if __name__ == '__main__':
    unittest.main()
