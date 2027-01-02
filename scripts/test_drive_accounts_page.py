"""The Google Drive account pages (owner-approved docs/design/drive-accounts-mockups.html): the properties they are filled with, the layouts, and the places that open them. No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.dont_write_bytecode = True
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.path.insert(0, str(BOOT))
import accounts  # noqa: E402
import drive_target as dt  # noqa: E402
import portrait  # noqa: E402
import settings_page as sp  # noqa: E402

TWO = {'a1': {'id': 'a1', 'name': 'Alex Rivera', 'drives': [{'id': 'D1'}]}, 'b2': {'id': 'b2', 'name': "Sam's Movies"}}


class Props(unittest.TestCase):
    def test_the_list_marks_the_downloads_account_and_shows_the_choice_only_with_two_accounts(self):
        props, ids = dt.list_properties(TWO, '/nonexistent/x.json')
        self.assertEqual(ids, ['a1', 'b2']); self.assertEqual(props['rows'], '3'); self.assertEqual(props['multi'], '1'); self.assertEqual(props['dl.value'], 'Alex Rivera')
        self.assertEqual((props['acct.1.sub'], props['acct.2.sub']), ('Downloads go here', 'Tap to manage'))
        self.assertEqual((props['acct.1.initial'], props['acct.2.initial']), ('A', 'S')); self.assertEqual(props['acct.3.name'], '')
        one, _ = dt.list_properties({'a1': TWO['a1']}, '/nonexistent/x.json')
        self.assertEqual((one['rows'], one['multi'], one['acct.1.sub']), ('2', '', 'Downloads go here'))
        none, _ = dt.list_properties({}, '/nonexistent/x.json')
        self.assertEqual((none['rows'], none['multi']), ('1', ''))   # only Add an account

    def test_one_accounts_page_says_whether_it_is_the_downloads_account(self):
        a = dt.account_properties(TWO, 'a1', '/nonexistent/x.json'); b = dt.account_properties(TWO, 'b2', '/nonexistent/x.json')
        self.assertEqual((a['here'], a['name'], a['multi']), ('1', 'Alex Rivera', '1'))
        self.assertEqual((b['here'], b['other'], b['initial']), ('', 'Alex Rivera', 'S'))
        self.assertEqual(dt.drive_id(TWO['a1']), 'D1'); self.assertEqual(dt.drive_id(TWO['b2']), 'b2')

    def test_no_more_accounts_than_slots_are_listed(self):
        many = {'x%d' % i: {'id': 'x%d' % i, 'name': 'Account %d' % i} for i in range(9)}
        props, ids = dt.list_properties(many, '/nonexistent/x.json')
        self.assertEqual(len(ids), dt.SLOTS); self.assertEqual(props['rows'], str(dt.SLOTS + 1))


class Layout(unittest.TestCase):
    def pages(self):
        return {'list': sp.drive_accounts_page(portrait), 'one': sp.drive_account_page(portrait)}

    def test_both_pages_are_well_formed_and_have_the_buttons_the_script_handles(self):
        pages = self.pages()
        for name, text in pages.items():
            ET.fromstring(text)
        ids = lambda text: {int(i) for i in re.findall(r'<control type="(?:button|grouplist)" id="(\d+)"', text)}
        self.assertTrue({9001, 9611, 9612, 9613, 9614, 9615, 9616, 9620, 9630} <= ids(pages['list']))
        self.assertTrue({9001, 9002, 9611, 9612, 9613} <= ids(pages['one']))

    def test_no_text_is_cut_with_dots_and_nothing_old_is_left_on_the_account_page(self):
        for text in self.pages().values():
            self.assertNotIn('...', text.replace('Noop', ''))
        one = self.pages()['one']
        self.assertNotIn('Shared with me', one); self.assertNotIn('Starred', one)   # removed for good (owner, 2026-11-30)

    def test_every_tappable_row_is_at_least_the_minimum_hit_height(self):
        for text in self.pages().values():
            for height in re.findall(r'<control type="button" id="\d+"><left>[-\d]+</left><top>[-\d]+</top><width>\d+</width><height>(\d+)</height>', text):
                self.assertGreaterEqual(int(height), 118)

    def test_the_pages_are_registered_with_the_portrait_files(self):
        files = sp.files(portrait, lambda name: '<window></window>')
        self.assertIn(portrait.FOLDER + '/IOSDriveAccounts.xml', files); self.assertIn(portrait.FOLDER + '/IOSDriveAccount.xml', files)


class Entry(unittest.TestCase):
    def test_the_accounts_page_and_the_settings_row_open_the_list(self):
        self.assertEqual(accounts.DRIVE.split('  #')[0].strip(), 'RunScript(service.kodi.ios.bootstrap,drive_accounts_page)')
        drive = next(s for s in accounts.SERVICES if s.get('drive'))
        self.assertEqual(drive['manage'], accounts.DRIVE)
        self.assertIn('drive_accounts_page', (BOOT / 'resources/lib/settings_page.py').read_text(encoding='utf-8'))
        self.assertIn("'drive_accounts_page'", (BOOT / 'default.py').read_text(encoding='utf-8'))

    def test_the_script_uses_the_downloads_account_helpers(self):
        text = (BOOT / 'drive_accounts_page.py').read_text(encoding='utf-8')
        for needle in ('drive_target.switch', 'drive_target.after_removal', 'remove_account', '_add_account', 'choice_sheet.choose'):
            self.assertIn(needle, text)


if __name__ == '__main__':
    unittest.main()
