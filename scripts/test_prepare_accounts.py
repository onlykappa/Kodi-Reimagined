"""Preparation records belong to the Google account that listed them: another account's scan does not drop them (owner, 2026-11-30, log 16b27a52). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import drive_target as dt  # noqa: E402
import prepare_downloads as pd  # noqa: E402
import work_state  # noqa: E402


class Owners(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = self.dir + '/t.json'
        self.orig = dt.state_path
        dt.state_path = lambda: self.path

    def tearDown(self):
        dt.state_path = self.orig

    def test_before_any_switch_everything_is_mine(self):
        self.assertTrue(pd.mine({'source': {'id': 'x'}}))

    def test_the_first_switch_keeps_the_old_account_as_the_owner_of_untagged_records(self):
        dt.set_target('B', self.path, was='A')
        self.assertEqual(dt.legacy(self.path), 'A')
        self.assertFalse(pd.mine({'source': {'id': 'x'}}))             # untagged = A's, and B is chosen
        self.assertTrue(pd.mine({'source': {'id': 'y'}, 'who': 'B'}))
        dt.set_target('A', self.path, was='B')
        self.assertEqual(dt.legacy(self.path), 'A')                   # kept, not replaced
        self.assertTrue(pd.mine({'source': {'id': 'x'}}))
        self.assertFalse(pd.mine({'source': {'id': 'y'}, 'who': 'B'}))

    def test_untagged_records_are_everyones_until_the_old_account_is_known(self):
        dt.set_target('B', self.path)                                   # a choice made by a build that did not record the old account
        self.assertEqual(dt.legacy(self.path), '')
        self.assertTrue(pd.mine({'source': {'id': 'x'}}))

    def test_up_next_lists_only_the_chosen_accounts_videos(self):
        dt.set_target('B', self.path, was='A')
        jobs = {'1': {'source': {'id': '1', 'name': 'Old A.mkv'}, 'status': 'waiting'},
                '2': {'source': {'id': '2', 'name': 'New B.mkv'}, 'status': 'waiting', 'who': 'B'}}
        got = work_state._next({'jobs': jobs}, '')
        self.assertEqual([n['id'] for n in got], ['2'])


if __name__ == '__main__':
    unittest.main()
