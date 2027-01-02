"""The storage card's room figures (approved mockup docs/design/drive-storage-mockups.html): Google's answer, the saved copy, and the card's text. No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.dont_write_bytecode = True
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.path.insert(0, str(BOOT))
import drive_storage as ds  # noqa: E402
import library_files as lf  # noqa: E402
import library_manager as lm  # noqa: E402

GB = 1024 ** 3


class Fake:
    def __init__(self, status=200, body=''):
        self.status, self.body, self.calls = status, body, 0

    def call(self, method, url, body=None, headers=None):
        self.calls += 1
        return self.status, {}, self.body


ANSWER = json.dumps({'storageQuota': {'limit': str(15 * GB), 'usage': str(3 * GB), 'usageInDrive': '1'}})


class Room(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(ds.parse(ANSWER), {'usage': 3 * GB, 'limit': 15 * GB})
        self.assertEqual(ds.parse('{}'), {})
        self.assertEqual(ds.parse('nope'), {})
        self.assertEqual(ds.parse(json.dumps({'storageQuota': {'usage': '5'}})), {'usage': 5, 'limit': 0})   # no limit: an account without a fixed size

    def test_saved_per_account_and_asked_at_most_every_ten_minutes(self):
        with tempfile.TemporaryDirectory() as d:
            drive = Fake(body=ANSWER)
            got = ds.refresh(d, drive, 'a', now=1000, name='Alex')
            self.assertEqual((got['usage'], got['name']), (3 * GB, 'Alex'))
            ds.refresh(d, drive, 'a', now=1100)
            self.assertEqual(drive.calls, 1)
            ds.refresh(d, drive, 'a', now=1000 + ds.TTL + 1)
            self.assertEqual(drive.calls, 2)
            self.assertEqual(ds.cached(d, 'b'), {})          # another account's figures are never used
            ds.forget(d)
            self.assertEqual(ds.held(d), {})

    def test_a_failed_answer_keeps_the_old_figures(self):
        with tempfile.TemporaryDirectory() as d:
            ds.save(d, 'a', {'usage': 1, 'limit': 2}, now=1)
            self.assertEqual(ds.refresh(d, Fake(status=403), 'a', now=10 ** 6)['usage'], 1)

    def card(self, used, limit, ours, name='Alex'):
        store = lf.storage([{'size': ours}], [], None, {'usage': used, 'limit': limit, 'name': name})
        return lm.room_props(store)

    def test_the_card_says_used_of_total_with_the_free_space(self):
        from unittest import mock
        phone = mock.patch.object(lm.wide_page, 'wide', lambda: False)      # the PC page has no room for the account name
        phone.start()
        self.addCleanup(phone.stop)
        p = self.card(3 * GB, 15 * GB, 185 * 1024 ** 2)
        self.assertEqual(p['store.line'], '185 MB of 15 GB')
        self.assertIn('Kodi 185 MB', p['store.legend'])
        self.assertEqual(p['store.free'], '12 GB free · Alex')
        self.assertEqual((p['store.quota'], p['store.low']), ('1', ''))
        self.assertTrue(0 < p['store.pct'] <= p['store.pct2'] <= 100)

    def test_under_two_gb_free_turns_the_line_orange_and_points_to_settings(self):
        p = self.card(int(13.8 * GB), 15 * GB, 185 * 1024 ** 2)
        self.assertEqual(p['store.low'], '1')
        self.assertIn('Settings', p['store.free'])

    def test_no_figure_keeps_the_old_wording(self):
        store = lf.storage([{'size': 5}], [], None, None)
        p = lm.room_props(store)
        self.assertEqual(p['store.quota'], '')
        self.assertIn('not available', p['store.free'])
        self.assertNotIn('store.line', p)


class Sync(unittest.TestCase):
    def test_a_loader_until_the_new_accounts_scan_has_finished(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(lm.syncing(d, 0, now=100))               # no switch made
            lm.mark_syncing(d, now=100)
            self.assertTrue(lm.syncing(d, 0, now=110))                # scan not done yet
            self.assertTrue(lm.syncing(d, 50, now=110))               # the last scan ended before the switch
            self.assertFalse(lm.syncing(d, 105, now=110))             # a scan finished after it
            self.assertFalse(lm.syncing(d, 0, now=110))               # and the mark is gone
            lm.mark_syncing(d, now=100)
            self.assertFalse(lm.syncing(d, 0, now=100 + lm.SYNC_MAX + 1))   # never longer than two minutes

    def test_terabytes(self):
        self.assertEqual(lm._size(5120 * GB), '5 TB')
        self.assertEqual(lm._size(1536 * GB), '1.5 TB')
        self.assertEqual(lm._size(15 * GB), '15 GB')


if __name__ == '__main__':
    unittest.main()
