"""Google Drive's service stays off until an account is added, then starts without a restart (Sir, 2026-12-26)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import windows_payload as payload


def service():
    code = types.ModuleType('drive_service')
    exec(compile(payload.DRIVE_WAIT, 'service.py', 'exec'), code.__dict__)
    return code


def save(folder, *names):
    con = sqlite3.connect(str(Path(folder) / 'accounts.db'), isolation_level=None)
    con.execute('pragma journal_mode=wal')
    con.execute('create table if not exists store(key text unique, value text)')
    for name in names:
        con.execute('insert into store values(?, ?)', (name, 'json:{}'))
    con.close()


class Waits(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.folder = temp.name

    def test_signed_out_is_no_file_or_an_empty_one(self):
        self.assertFalse(service().signed_in(self.folder))
        save(self.folder)
        self.assertFalse(service().signed_in(self.folder))
        save(self.folder, 'made-up')
        self.assertTrue(service().signed_in(self.folder))

    def test_a_file_that_cannot_be_read_keeps_the_services(self):
        (Path(self.folder) / 'accounts.db').write_bytes(b'not a database, but long enough to be looked at' * 40)
        self.assertTrue(service().signed_in(self.folder))

    def test_it_goes_on_when_an_account_is_saved_and_reads_only_a_changed_file(self):
        code, looks, waits = service(), [], []
        real = code.signed_in
        code.signed_in = lambda folder: looks.append(1) or real(folder)

        def wait(seconds):
            waits.append(seconds)
            if len(waits) == 5:
                save(self.folder, 'made-up')
            return len(waits) > 9
        self.assertTrue(code.wait_for_account(self.folder, wait))
        self.assertEqual((len(waits), len(looks)), (5, 2))

    def test_closing_kodi_ends_it_with_nothing_loaded(self):
        kodi = {name: mock.MagicMock() for name in ('xbmc', 'xbmcaddon', 'xbmcvfs')}
        kodi['xbmc'].Monitor.return_value.waitForAbort.return_value = True
        kodi['xbmcvfs'].translatePath.return_value = self.folder
        before = set(sys.modules)
        with mock.patch.dict(sys.modules, kodi):
            service().main()
        self.assertFalse([m for m in set(sys.modules) - before if m.startswith('clouddrive')])

    def test_only_the_known_version_is_changed(self):
        path = Path(self.folder) / 'plugin.googledrive/service.py'
        path.parent.mkdir()
        path.write_text('# notes\n' + payload.DRIVE_START, encoding='utf-8')
        payload.drive_when_signed_in(Path(self.folder))
        payload.drive_when_signed_in(Path(self.folder))
        text = path.read_text(encoding='utf-8')
        self.assertEqual(text, '# notes\n' + payload.DRIVE_WAIT)
        path.write_text('something else', encoding='utf-8')
        with self.assertRaises(ValueError):
            payload.drive_when_signed_in(Path(self.folder))


if __name__ == '__main__':
    unittest.main()
