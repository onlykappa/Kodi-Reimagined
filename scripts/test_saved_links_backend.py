"""Saved-link choices, one-off jobs and board data; fake Drive, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import catalogue_drive_sync as sync
import catalogue_sync_worker as worker
import saved_links_backend as backend
import shared_link_catalog as catalogue


class SavedLinks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile = self.temp.name

    def test_legacy_flag_migrates_both_choices_and_preserves_unknown_fields(self):
        for legacy in (False, True):
            sync.save(self.profile, 'catalogue-sync-settings.json', {'enabled': legacy, 'owner_field': 7})
            value = sync.settings(self.profile)
            self.assertEqual((value['save_to_drive'], value['save_automatically']), (legacy, legacy))
            self.assertEqual(value['owner_field'], 7)
            self.assertEqual(sync.read(self.profile, 'catalogue-sync-settings.json')['save_to_drive'], legacy)

    def test_automatic_counts_only_while_drive_saving_is_on(self):
        for drive in (False, True):
            for auto in (False, True):
                value = backend.configure(self.profile, drive, auto)
                self.assertEqual(value['enabled'], drive and auto)
                self.assertEqual((value['save_to_drive'], value['save_automatically']), (drive, auto))

    def test_upgrade_does_not_replay_a_legacy_sync_now_timestamp(self):
        sync.save(self.profile, 'catalogue-sync-settings.json', {'enabled': False, 'requested': 12345})
        instance = worker.Worker(self.profile, object(), lambda: 'account')
        instance.step()
        self.assertIsNone(instance.thread)
        backend.save_now(self.profile)
        with mock.patch.object(sync, 'synchronize', return_value={'bad_files': 0}) as save:
            instance.step()
            instance.thread.join(2)
        save.assert_called_once()
        self.assertFalse(sync.settings(self.profile)['save_to_drive'])
        self.assertFalse(sync.settings(self.profile)['save_automatically'])

    def test_save_now_preserves_every_combination_of_choices(self):
        for drive in (False, True):
            for automatic in (False, True):
                backend.configure(self.profile, drive, automatic)
                backend.save_now(self.profile)
                value = sync.settings(self.profile)
                self.assertEqual((value['save_to_drive'], value['save_automatically']), (drive, automatic))

    def test_stop_removes_pending_manual_save_without_changing_choices(self):
        backend.configure(self.profile, False, False)
        backend.save_now(self.profile)
        backend.stop_save(self.profile)
        instance = worker.Worker(self.profile, object(), lambda: 'account')
        instance.step()
        self.assertIsNone(instance.thread)
        backend.save_now(self.profile)
        with mock.patch.object(sync, 'synchronize', return_value={'bad_files': 0}):
            instance.step()
            instance.thread.join(2)
        self.assertIsNotNone(instance.thread)

    def test_legacy_success_time_survives_subsequent_sign_in_failure(self):
        sync.save(self.profile, 'catalogue-sync-progress.json', {'status': 'synced', 'at': 80})
        backend.save_now(self.profile)
        instance = worker.Worker(self.profile, object(), lambda: '', clock=lambda: 100)
        instance.step()
        value = backend.get_state(self.profile, False, now=100)
        self.assertEqual((value['state'], value['last_successful_save']), ('sign-in-needed', 80))

    def test_one_off_runs_with_both_choices_off_and_never_enables_them(self):
        backend.configure(self.profile, False, False)
        before = sync.settings(self.profile)
        backend.save_now(self.profile)
        instance = worker.Worker(self.profile, object(), lambda: 'account', clock=lambda: 100)
        with mock.patch.object(sync, 'synchronize', return_value={'bad_files': 0}) as save:
            instance.step()
            instance.thread.join(2)
            self.assertEqual(save.call_count, 1)
            instance.step()
            restarted = worker.Worker(self.profile, object(), lambda: 'account', clock=lambda: 200)
            restarted.step()
            self.assertIsNone(restarted.thread)
        after = sync.settings(self.profile)
        self.assertEqual([before[k] for k in ('save_to_drive', 'save_automatically')],
                         [after[k] for k in ('save_to_drive', 'save_automatically')])
        self.assertEqual(backend.get_state(self.profile, True, now=100)['last_successful_save'], 100)

    def test_drive_on_automatic_off_does_not_start_until_save_now(self):
        backend.configure(self.profile, True, False)
        instance = worker.Worker(self.profile, object(), lambda: 'account')
        instance.step()
        self.assertIsNone(instance.thread)
        backend.save_now(self.profile)
        with mock.patch.object(sync, 'synchronize', return_value={'bad_files': 0}):
            instance.step()
            instance.thread.join(2)
        self.assertTrue(sync.settings(self.profile)['save_to_drive'])
        self.assertFalse(sync.settings(self.profile)['save_automatically'])

    def test_stop_cancels_manual_save_and_keeps_existing_local_links(self):
        entered, release = threading.Event(), threading.Event()
        catalogue.observe(self.profile, [{'torrent_hash': '1' * 40, 'name': 'Example Film', 'size': 1}], source='uindex')
        def saving(profile, drive, account, keep_going, *args):
            entered.set()
            release.wait(2)
            if not keep_going():
                raise sync.Stopped()
            return {'bad_files': 0}
        backend.save_now(self.profile)
        instance = worker.Worker(self.profile, object(), lambda: 'account')
        with mock.patch.object(sync, 'synchronize', side_effect=saving):
            instance.step()
            try:
                self.assertTrue(entered.wait(2))
                backend.stop_save(self.profile)
            finally:
                release.set()
                instance.thread.join(3)
        self.assertEqual(backend.get_state(self.profile, True)['state'], 'stopped')
        self.assertEqual(catalogue.snapshot(self.profile)['count'], 1)

    def test_state_exposes_progress_account_and_preserves_last_success_on_failure(self):
        sync.save(self.profile, 'catalogue-sync-progress.json',
                  {'running': True, 'at': 100, 'stage': 'Reading saved sources', 'done': 1, 'total': 3, 'last_success': 90})
        value = backend.get_state(self.profile, True, now=101)
        self.assertEqual((value['state'], value['progress']['done'], value['last_successful_save']), ('saving', 1, 90))
        self.assertTrue(value['has_google_drive_account'])
        sync.update(self.profile, 'catalogue-sync-progress.json', lambda row: row.update(running=False, status='drive-unavailable'))
        value = backend.get_state(self.profile, False, now=102)
        self.assertEqual((value['state'], value['last_successful_save']), ('drive-unavailable', 90))

    def test_import_counts_new_links_and_export_returns_written_path(self):
        source = str(Path(self.profile) / 'source')
        at = time.time() - 10
        catalogue.observe(source, [{'torrent_hash': '2' * 40, 'name': 'Example Film', 'size': 1}], source='uindex', at=at)
        filename = str(Path(self.profile) / 'Kodi-shared-links-v1.json')
        exported = backend.export_links(source, filename)
        self.assertEqual(exported['path'], filename)
        self.assertTrue(Path(exported['path']).is_file())
        self.assertEqual(backend.import_links(self.profile, filename)['new_links'], 1)
        self.assertEqual(backend.import_links(self.profile, filename)['new_links'], 0)
        status = backend.get_state(self.profile, False)
        self.assertEqual(status['unique_links'], 1)
        self.assertEqual(status['last_import_added'], 0)
        self.assertGreater(status['last_import_at'], 0)

    def test_the_page_finds_a_signed_in_drive_account_by_itself(self):
        """It asked the app's own Accounts page for Drive's list, got an error and said "No Google Drive account yet" to everyone (2026-12-31)."""
        import setup_state
        kodi = {'xbmcaddon': mock.MagicMock(), 'xbmcvfs': mock.MagicMock()}
        for found, expected in (([{'id': 'made up'}], True), ([], False)):
            with mock.patch.dict(sys.modules, kodi), mock.patch.object(setup_state, 'drive_accounts', return_value=found):
                self.assertIs(backend.get_state(self.profile)['has_google_drive_account'], expected)


if __name__ == '__main__':
    unittest.main()
