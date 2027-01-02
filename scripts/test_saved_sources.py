"""Shared Settings routes, menu actions and asynchronous sync scheduling."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
from pathlib import Path
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.BOOT))
sys.path.insert(0, str(shared_files.LIB))
import saved_sources
import catalogue_drive_sync as sync
import catalogue_sync_worker as worker
import reimagined_settings
import settings_page
import types


class Sources(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = temp.name

    def test_settings_has_no_row_for_the_old_screen(self):      # Providers has the Saved links card instead (board v1.2/settings-34)
        for platform in ('win', 'phone'):
            self.assertNotIn('saved_sources', [key for _, keys in reimagined_settings.rows(platform) for key in keys])
        self.assertNotIn('saved_sources', reimagined_settings.WINDOWS_ACTION)
        self.assertNotIn('saved_sources', settings_page.REIMAGINED_ACTION)

    def test_script_entry_routes_to_real_page_instead_of_recovery(self):
        spec = importlib.util.spec_from_file_location('bootstrap_entry_for_test', shared_files.BOOT / 'default.py')
        entry = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(entry)
        path, args = entry.target(['default.py', 'saved_sources'])
        self.assertTrue(path.endswith('saved_sources.py'))

    def test_new_page_uses_existing_duplicate_open_and_app_lock_guards(self):
        import page_guard
        self.assertIn('saved_sources', page_guard.IOS_PAGES)
        self.assertIn('saved_sources', page_guard.LOCKED)

    def test_browser_tools_remain_available_but_not_exposed_on_saved_links_feature(self):
        windows = dict(saved_sources.menu(self.profile, windows=True, include_browser=True))
        feature = dict(saved_sources.menu(self.profile, windows=True))
        mobile = dict(saved_sources.menu(self.profile, windows=False))
        self.assertIn('scan', windows)
        self.assertIn('setup', windows)
        self.assertNotIn('scan', feature)
        self.assertNotIn('setup', feature)
        self.assertNotIn('scan', mobile)
        self.assertNotIn('setup', mobile)
        for key in ('automatic', 'sync', 'stop', 'import', 'export', 'status'):
            self.assertIn(key, mobile)

    @unittest.skipUnless(os.name == 'nt', 'Scan is on the PC only')
    def test_scan_entry_uses_real_gate_and_selected_five_page_cap(self):
        import browser_catalogue_scan
        import torrent_gate
        dialogs = mock.Mock()
        # Main menu: Scan, then five pages; leave the menu afterwards.
        dialogs.Dialog.return_value.select.side_effect = [0, 1, -1]
        modules = {'xbmc': types.SimpleNamespace(Monitor=lambda: mock.Mock(abortRequested=lambda: False)),
                   'xbmcgui': dialogs, 'xbmcvfs': types.SimpleNamespace(translatePath=lambda value: self.profile)}
        with mock.patch.dict(sys.modules, modules), \
                mock.patch.object(saved_sources.browser_native_bridge, 'existing', return_value=object()), \
                mock.patch.object(saved_sources, '_job', side_effect=lambda title, work, *args: {'result': work(lambda: False, lambda value: None)}), \
                mock.patch.object(browser_catalogue_scan, 'run', return_value={'pages': 5, 'unique_hashes': 468, 'reason': 'page-cap'}) as scan:
            saved_sources.run(include_browser=True)
        self.assertEqual(scan.call_args[0], (self.profile, 5))
        self.assertIs(scan.call_args[1]['permitted'], torrent_gate.may_search)

    def test_sync_is_opt_in_and_settings_match_on_next_open(self):
        self.assertFalse(sync.settings(self.profile)['enabled'])
        sync.settings(self.profile, enabled=True)
        self.assertTrue(dict(saved_sources.menu(self.profile))['automatic'].endswith('On'))

    def test_unsigned_account_reports_setup_without_starting_network(self):
        sync.settings(self.profile, enabled=True)
        instance = worker.Worker(self.profile, object(), lambda: '')
        instance.step()
        self.assertIsNone(instance.thread)
        self.assertEqual(sync.read(self.profile, 'catalogue-sync-progress.json')['status'], 'sign-in-needed')

    def test_sync_interval_and_sync_now_use_one_background_worker(self):
        sync.settings(self.profile, enabled=True)
        instance = worker.Worker(self.profile, object(), lambda: 'account', clock=lambda: 100)
        with mock.patch.object(sync, 'synchronize', return_value={'bad_files': 0}) as run:
            instance.step()
            instance.thread.join(2)
            instance.step()
            self.assertEqual(run.call_count, 1)
            sync.settings(self.profile, requested=101)
            instance.step()
            instance.thread.join(2)
            self.assertEqual(run.call_count, 2)

    def test_stop_reaches_running_sync_without_spawning_another(self):
        entered, release = threading.Event(), threading.Event()
        observed = []

        def slow(profile, drive, account, keep_going, *args):
            entered.set()
            release.wait(2)
            observed.append(keep_going())
            return {'bad_files': 0}

        sync.settings(self.profile, enabled=True)
        instance = worker.Worker(self.profile, object(), lambda: 'account')
        with mock.patch.object(sync, 'synchronize', side_effect=slow) as run:
            try:
                instance.step()
                self.assertTrue(entered.wait(2))
                instance.step()
                self.assertEqual(run.call_count, 1)
                sync.settings(self.profile, stop=1)
            finally:
                release.set()
                instance.thread.join(3)
        self.assertEqual(observed, [False])

    def test_drive_job_cannot_switch_credentials_when_account_order_changes(self):
        accounts = {'one': {'access_tokens': {'access_token': 'A', 'date': time.time(), 'expires_in': 3600}},
                    'two': {'access_tokens': {'access_token': 'B', 'date': time.time(), 'expires_in': 3600}}}
        selected = [accounts]
        sent = []
        client = worker.account_client('one', lambda: selected[0], lambda value: None,
            lambda value: None, lambda method, url, body, headers: (sent.append(headers['Authorization']) or (200, {}, b'{}')))
        selected[0] = {'two': accounts['two'], 'one': accounts['one']}
        client.call('GET', 'https://www.googleapis.com/drive/v3/files')
        self.assertEqual(sent, ['Bearer A'])


if __name__ == '__main__':
    unittest.main()
