"""Which Google Drive account new downloads go to (drive_target.py): the choice, the ordered list every user of the accounts takes the first of, removal, and the folder cache that must not leak between accounts."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import drive_target as dt  # noqa: E402
import driveupload as du  # noqa: E402

ACCOUNTS = {'a1': {'id': 'a1', 'name': 'Alex Rivera'}, 'b2': {'id': 'b2', 'name': "Sam's Movies"}}


class Choice(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name) / 'drive-target.json')

    def test_no_choice_means_the_first_account_as_before(self):
        self.assertEqual(dt.target_id(ACCOUNTS, self.path), 'a1')
        self.assertEqual(list(dt.ordered(lambda: dict(ACCOUNTS), self.path)()), ['a1', 'b2'])

    def test_a_chosen_account_comes_first_and_every_user_of_the_list_follows_it(self):
        dt.set_target('b2', self.path)
        got = dt.ordered(lambda: dict(ACCOUNTS), self.path)()
        self.assertEqual(list(got), ['b2', 'a1']); self.assertEqual(next(iter(got.values()))['name'], "Sam's Movies")
        self.assertEqual(dt.saved(self.path), 'b2')

    def test_a_choice_for_an_account_that_is_gone_falls_back_to_the_first(self):
        dt.set_target('zz', self.path)
        self.assertEqual(dt.target_id(ACCOUNTS, self.path), 'a1'); self.assertEqual(list(dt.ordered(lambda: dict(ACCOUNTS), self.path)()), ['a1', 'b2'])

    def test_a_broken_file_and_no_accounts_never_raise(self):
        Path(self.path).write_text('{not json')
        self.assertEqual(dt.saved(self.path), ''); self.assertEqual(dt.ordered(lambda: {}, self.path)(), {}); self.assertEqual(dt.ordered(lambda: None, self.path)(), {})

    def test_removing_the_downloads_account_moves_downloads_to_the_next_and_says_which(self):
        dt.set_target('a1', self.path)
        self.assertEqual(dt.after_removal({'b2': ACCOUNTS['b2']}, 'a1', self.path), "Sam's Movies"); self.assertEqual(dt.saved(self.path), 'b2')
        self.assertEqual(dt.after_removal({'b2': ACCOUNTS['b2']}, 'x9', self.path), '')   # another account removed: nothing moves
        self.assertEqual(dt.after_removal({}, 'b2', self.path), ''); self.assertEqual(dt.saved(self.path), '')   # the last one: the choice is forgotten

    def test_switching_drops_the_old_accounts_saved_library_lists(self):
        state = Path(self.tmp.name); (state / 'drive-library.json').write_text('{}')
        dt.switch('b2', str(state), self.path)
        self.assertFalse((state / 'drive-library.json').exists()); self.assertEqual(dt.saved(self.path), 'b2')
        dt.switch('a1', str(state), self.path)   # nothing to drop: no error
        self.assertEqual(dt.saved(self.path), 'a1')

    def test_names_and_initials(self):
        self.assertEqual((dt.name_of(ACCOUNTS['a1']), dt.initial(ACCOUNTS['a1'])), ('Alex Rivera', 'A'))
        self.assertEqual((dt.name_of({}), dt.initial({})), ('Google account', 'G'))


class Folders(unittest.TestCase):
    def test_folder_ids_found_for_one_account_are_not_used_for_another(self):
        calls = []
        def send(method, url, body, headers):
            calls.append(headers['Authorization'])
            return 200, {}, json.dumps({'files': [{'id': 'F-' + headers['Authorization']}]}).encode()
        who = ['T1']
        drive = du.Drive(lambda force=False: who[0], send)
        drive.scope = lambda: who[0]
        self.assertEqual(drive.folder(['Kodi Downloads']), 'F-Bearer T1')
        self.assertEqual(drive.folder(['Kodi Downloads']), 'F-Bearer T1'); self.assertEqual(len(calls), 1)   # remembered for the same account
        who[0] = 'T2'
        self.assertEqual(drive.folder(['Kodi Downloads']), 'F-Bearer T2')   # another downloads account: looked up again


class Told(unittest.TestCase):
    def test_the_log_names_the_downloads_account_once_and_again_when_it_changes(self):
        lines = []
        dt._told[0] = None
        found = {'a@x': {'name': 'A'}, 'b@x': {'name': 'B'}}
        dt.tell(found, 'b@x', lines.append)
        dt.tell(found, 'b@x', lines.append)
        dt.tell(found, 'a@x', lines.append)
        self.assertEqual(len(lines), 2)
        self.assertIn('2 of 2', lines[0])
        self.assertNotIn('b@x', lines[0] + lines[1])
        self.assertNotIn('B', lines[0].replace('Drive downloads account', ''))


if __name__ == '__main__':
    unittest.main()
