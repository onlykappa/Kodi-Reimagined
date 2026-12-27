"""Premiumize cloud row, page rules, account details, Library switch and Browse My Files (Version 1.1)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import accounts
import more_token
import premiumize_account as pa
import premiumize_cloud_ui as ui
import premiumize_library as pl

SVC = {s['key']: s for s in accounts.SERVICES}


def states(**signed):
    out = []
    for s in accounts.SERVICES:
        on = bool(signed.get(s['key']))
        out.append({'signed': on, 'text': '', 'button': '' if on else 'Sign In', 'action': ''})
    return out


class Row(unittest.TestCase):
    def test_signed_out_it_says_sign_in_and_opens_the_key_sheet(self):
        st = accounts.status(SVC['premiumize'], True, lambda k: '', own=lambda k: False)
        self.assertEqual((st['signed'], st['button'], st['text']), (False, 'Sign In', 'Not signed in'))
        self.assertIn('more_signin_page,premiumize', st['action'])

    def test_signed_in_it_shows_the_kept_line_and_opens_the_cloud_page(self):
        st = accounts.status(SVC['premiumize'], True, lambda k: '', own=lambda k: k == 'premiumize', pm_line='Account 4821 \u00b7 12.4 GB used')
        self.assertEqual((st['signed'], st['text'], st['button']), (True, 'Account 4821 \u00b7 12.4 GB used', ''))
        self.assertIn('premiumize_cloud_page', st['action'])
        self.assertEqual(accounts.status(SVC['premiumize'], True, lambda k: '', own=lambda k: True)['text'], 'Signed in')

    def test_it_sits_in_storage_and_history_after_google_drive(self):
        self.assertEqual(SVC['premiumize']['section'], accounts.STORAGE)
        keys = [s['key'] for s in accounts.SERVICES if s['section'] == accounts.STORAGE]
        self.assertEqual(keys, ['drive', 'premiumize'])      # Trakt moved to Watch history with Simkl (board docs/design/simkl-mockups.html, screen 1)
        self.assertEqual([s['key'] for s in accounts.SERVICES if s['section'] == accounts.WATCH], ['trakt', 'simkl'])

    def test_properties_carry_the_row(self):
        props = accounts.properties(states(premiumize=True), 'Kodi', debrid=True)
        n = [i for i, s in enumerate(accounts.SERVICES, 1) if s['key'] == 'premiumize'][0]
        self.assertEqual((props['acct.%d.name' % n], props['acct.%d.signed' % n]), ('Premiumize cloud', 'true'))


class Count(unittest.TestCase):
    def test_four_services_with_debrid_services_as_one(self):
        self.assertEqual(accounts.summary(states(), debrid=False), '0 of 5 services signed in')
        self.assertEqual(accounts.summary(states(alldebrid=True, torbox=True, drive=True)), '2 of 5 services signed in')      # two debrid rows are one service

    def test_real_debrid_alone_counts_as_debrid_services(self):
        self.assertEqual(accounts.summary(states(drive=True), debrid=True), '2 of 5 services signed in')

    def test_premiumize_counts_twice_once_as_debrid_and_once_as_cloud(self):
        self.assertEqual(accounts.summary(states(premiumize=True), debrid=True), '2 of 5 services signed in')
        self.assertEqual(accounts.summary(states(premiumize=True, drive=True, trakt=True), debrid=True), '4 of 5 services signed in')


class Account(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/'

    def test_sizes(self):
        self.assertEqual([pa.size_text(n) for n in (0, 4.2e8, 12.4e9, 1.2e12, 250e9)], ['0 MB', '420 MB', '12.4 GB', '1.2 TB', '250 GB'])

    def test_the_line_is_signed_in_until_premiumize_answers_then_account_and_used(self):
        self.assertEqual(pa.line(self.p), 'Signed in')
        calls = []
        self.assertTrue(pa.refresh(self.p, lambda: calls.append(1) or {'customer_id': 4821, 'space_used': 12.4e9, 'premium_until': 1800000000}, now=1000))
        self.assertEqual(pa.line(self.p), 'Account 4821 \u00b7 12.4 GB used \u00b7 <1% of fair use')
        self.assertTrue(pa.until_text(self.p).startswith('premium until '))

    def test_it_asks_again_only_when_the_kept_answer_is_old(self):
        calls = []
        look = lambda: calls.append(1) or {'customer_id': 1, 'space_used': 1e9}
        pa.refresh(self.p, look, now=1000)
        self.assertFalse(pa.refresh(self.p, look, now=1000 + pa.KEEP - 1))
        self.assertTrue(pa.refresh(self.p, look, now=1000 + pa.KEEP + 1))
        self.assertEqual(len(calls), 2)

    def test_a_failed_lookup_keeps_what_was_there_and_forget_clears_it(self):
        pa.refresh(self.p, lambda: {'customer_id': 7, 'space_used': 2e9}, now=1)

        def broken():
            raise OSError('offline')
        self.assertFalse(pa.refresh(self.p, broken, now=99999))
        self.assertEqual(pa.line(self.p), 'Account 7 \u00b7 2.0 GB used \u00b7 <1% of fair use')
        pa.forget(self.p)
        self.assertEqual(pa.line(self.p), 'Signed in')

    def test_no_total_is_ever_made_up_and_fair_use_is_a_percent(self):
        pa.refresh(self.p, lambda: {'customer_id': 9, 'space_used': 0, 'limit_used': 6.8e-05}, now=1)
        self.assertEqual(pa.line(self.p), 'Account 9 \u00b7 0 MB used \u00b7 <1% of fair use')
        pa.refresh(self.p, lambda: {'customer_id': 9, 'space_used': 300e9, 'limit_used': 0.123}, now=2, force=True)
        self.assertEqual(pa.line(self.p), 'Account 9 \u00b7 300 GB used \u00b7 12% of fair use')
        self.assertNotIn(' of 1 TB', pa.line(self.p))

    def test_free_account(self):
        pa.refresh(self.p, lambda: {'customer_id': 1, 'space_used': 0, 'premium_until': 0}, now=1)
        self.assertEqual(pa.until_text(self.p), 'free account')


class Page(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/'
        more_token.save('premiumize', {'access': 'K', 'method': 'apikey'}, self.p)

    def test_four_rows_library_on_by_default_and_the_downloads_place(self):
        props = ui.props(self.p, drive_signed=True)
        self.assertEqual([props['row.%d.name' % n] for n in range(1, 5)], ['Show in Library', 'Browse My Files', 'Where downloads go', 'Sign out'])
        self.assertEqual([props['row.%d.kind' % n] for n in range(1, 5)], ['switch', 'chevron', 'chevron', 'danger'])
        self.assertEqual((props['row.1.on'], props['row.3.value']), ('on', 'Google Drive'))
        self.assertEqual(props['card.name'], 'Premiumize cloud')

    def test_on_windows_the_saved_this_pc_place_shows_not_google_drive(self):
        import os
        import download_route
        real = os.name
        try:
            os.name = 'nt'
            download_route.write('pc', self.p)
            props = ui.props(self.p, drive_signed=True)
            self.assertEqual(props['row.3.value'], 'This PC')
        finally:
            os.name = real

    def test_only_premiumize_signed_in_downloads_go_to_premiumize(self):
        self.assertEqual(ui.props(self.p, drive_signed=False)['row.3.value'], 'Premiumize cloud')

    def test_the_library_switch_hides_and_shows_the_cloud(self):
        self.assertTrue(pl.shown(self.p))
        self.assertFalse(ui.flip_library(self.p))
        self.assertFalse(pl.shown(self.p))
        self.assertEqual(ui.props(self.p)['row.1.on'], 'off')
        self.assertEqual(pl.listing('movie', self.p, profile=self.p), ([], None))        # hidden: nothing from the cloud
        self.assertEqual(pl.refresh_stale(self.p, profile=self.p), [])                      # and no scanning while it is hidden
        self.assertTrue(ui.flip_library(self.p))

    def test_the_sign_out_confirm_says_everywhere(self):
        spec = ui.sign_out_spec()
        self.assertIn('everywhere', spec['sub'])
        self.assertTrue(spec['rows'][0]['danger'])


class Browse(unittest.TestCase):
    def test_folders_first_then_only_videos_each_in_name_order(self):
        class Api(object):
            def call(self_, method, path):
                self.assertEqual((method, path), ('GET', '/api/folder/list?id=F%201'))
                return {'content': [{'type': 'file', 'id': 'a', 'name': 'b movie.mkv', 'size': '5000'}, {'type': 'file', 'id': 'n', 'name': 'notes.txt'},
                                    {'type': 'folder', 'id': 'z', 'name': 'Zed'}, {'type': 'file', 'id': 'c', 'name': 'A movie.mp4', 'size': 7},
                                    {'type': 'folder', 'id': 'y', 'name': 'alpha'}]}
        rows = pl.folder_items(Api(), 'F 1')
        self.assertEqual([(r['kind'], r['name']) for r in rows], [('folder', 'alpha'), ('folder', 'Zed'), ('video', 'A movie.mp4'), ('video', 'b movie.mkv')])

    def test_the_root_has_no_id(self):
        class Api(object):
            def call(self_, method, path):
                self.assertEqual(path, '/api/folder/list')
                return {'content': []}
        self.assertEqual(pl.folder_items(Api()), [])


if __name__ == '__main__':
    unittest.main()
