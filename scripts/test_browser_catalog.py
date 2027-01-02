"""Offline retention tests: metadata remains while availability proof expires."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import datetime
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import shared_files
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(shared_files.LIB))
from test_browser_page_results import payload, NOW
import browser_page_results as imports
import browser_catalog as catalog


class Catalog(unittest.TestCase):
    def test_schema_failure_closes_connection_before_error_escapes(self):
        for steps in ([catalog.sqlite3.DatabaseError('damaged fixture')],
                      [None, catalog.sqlite3.DatabaseError('damaged index fixture')]):
            with self.subTest(steps=len(steps)):
                connection = mock.Mock()
                connection.execute.side_effect = steps
                with mock.patch.object(catalog.sqlite3, 'connect', return_value=connection):
                    with self.assertRaises(catalog.sqlite3.DatabaseError):
                        catalog.connect(self.profile)
                connection.close.assert_called_once_with()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = temp.name

    def test_disappearing_from_next_scan_does_not_delete_a_hash(self):
        imports.import_scan(self.profile, payload(), now=NOW)
        second = payload()
        second['checked_at'] = datetime.datetime.fromtimestamp(NOW + 30, datetime.timezone.utc).isoformat()
        second['rows'][0]['torrent_hash'] = '2' * 40
        second['rows'][0]['name'] = 'Another release'
        imports.import_scan(self.profile, second, now=NOW + 30)
        self.assertEqual(catalog.stats(self.profile)['total_unique_hashes'], 2)
        self.assertEqual(len(catalog.matching_rows(self.profile, {'title': 'Ubuntu'}, now=NOW + 30)), 1)

    def test_duplicates_across_imports_are_one_record(self):
        for _ in range(3):
            imports.import_scan(self.profile, payload(), now=NOW)
        self.assertEqual(catalog.stats(self.profile)['total_unique_hashes'], 1)

    def test_older_import_does_not_overwrite_newer_observation(self):
        latest = payload()
        latest['checked_at'] = datetime.datetime.fromtimestamp(NOW + 30, datetime.timezone.utc).isoformat()
        latest['rows'][0]['seeders'] = 17
        imports.import_scan(self.profile, latest, now=NOW + 30)
        imports.import_scan(self.profile, payload(), now=NOW + 30)
        row = catalog.matching_rows(self.profile, {'title': 'Ubuntu'}, now=NOW + 30)[0]
        self.assertEqual((row['browser_first_seen'], row['browser_last_seen'], row['seeders']), (NOW, NOW + 30, 17))

    def test_stale_metadata_is_retained_without_fake_live_peers(self):
        imports.import_scan(self.profile, payload(), now=NOW)
        row = catalog.matching_rows(self.profile, {'title': 'Ubuntu'}, now=NOW + 86400)[0]
        self.assertEqual((row['seeders'], row['seeders_known'], row['browser_metadata_only']), (0, False, True))
        self.assertFalse(row.get('cached'))
        self.assertIsNone(imports.check_record(self.profile, now=NOW + 86400))

    def test_stopped_import_does_not_add_history(self):
        data = payload()
        data['stop_reason'] = 'stopped'
        self.assertFalse(imports.import_scan(self.profile, data, now=NOW))
        self.assertEqual(catalog.stats(self.profile)['total_unique_hashes'], 0)


if __name__ == '__main__':
    unittest.main()
