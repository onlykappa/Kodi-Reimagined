"""Offline Drive-account and multi-device catalogue synchronization tests."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import catalogue_drive_sync as sync
import shared_link_catalog as catalogue


class Drive:
    def __init__(self):
        self.files, self.sessions, self.calls = {}, {}, []
        self.refuse, self.empty_lists, self.bad_location = False, 0, False
        self.hide_private_properties = False

    def folder(self, parts):
        return 'catalogue_folder'

    def call(self, method, url, body=None, headers=None):
        self.calls.append((method, url))
        if self.refuse:
            return 401, {}, b'{}'
        if method == 'GET' and '?alt=media' in url:
            ident = url.split('/')[-1].split('?')[0]
            return 200, {}, self.files[ident]['data']
        if method == 'GET':
            files = []
            if self.empty_lists:
                self.empty_lists -= 1
            else:
                for ident, value in self.files.items():
                    files.append({'id': ident, 'size': len(value['data']), 'version': str(value['version']),
                                  'appProperties': {} if self.hide_private_properties else value['metadata'].get('appProperties', {}),
                                  'properties': value['metadata'].get('properties', {})})
            return 200, {}, json.dumps({'files': files}).encode()
        if method in ('POST', 'PATCH'):
            ident = url.split('/files/')[-1].split('?')[0] if method == 'PATCH' else 'id_' + str(len(self.files) + 1)
            metadata = json.loads(body)
            if ident not in self.files:
                self.files[ident] = {'metadata': metadata, 'version': 0, 'data': b''}
            else:
                self.files[ident]['metadata'].update(metadata)
            session = 'https://www.googleapis.com/session/' + ident
            self.sessions[session] = (ident, bytearray())
            return 200, {'Location': 'https://example.invalid/steal' if self.bad_location else session}, b'{}'
        if method == 'PUT':
            ident, data = self.sessions[url]
            data.extend(body)
            total = int(headers['Content-Range'].split('/')[-1])
            if len(data) == total:
                self.files[ident]['data'] = bytes(data)
                self.files[ident]['version'] += 1
                return 200, {}, json.dumps({'id': ident}).encode()
            return 308, {}, b'{}'
        raise AssertionError((method, url))


class Sync(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.a, self.b, self.c = [str(Path(temp.name) / name) for name in ('Windows', 'iOS', 'Android')]
        self.drive = Drive()

    def note(self, profile, key, source='uindex'):
        catalogue.observe(profile, [{'name': 'Example Film 2024 1080p', 'torrent_hash': key * 40, 'size': 1024}], source=source, at=time.time() - 1)

    def test_devices_union_without_overwriting_each_other(self):
        self.note(self.a, '1')
        self.note(self.b, '2', 'knaben')
        sync.synchronize(self.a, self.drive, 'account')
        sync.synchronize(self.b, self.drive, 'account')
        answer = sync.synchronize(self.a, self.drive, 'account')
        self.assertEqual((answer['count'], len(self.drive.files)), (2, 2))
        sync.synchronize(self.b, self.drive, 'account')
        self.assertEqual(catalogue.snapshot(self.a), catalogue.snapshot(self.b))

    def test_distinct_platform_oauth_apps_can_discover_the_same_private_files(self):
        self.note(self.a, '1')
        sync.synchronize(self.a, self.drive, 'account')
        # A second app cannot rely on the first app's private appProperties.
        self.drive.hide_private_properties = True
        self.assertEqual(sync.synchronize(self.b, self.drive, 'account')['count'], 1)
        metadata = next(iter(self.drive.files.values()))['metadata']
        self.assertEqual(metadata['properties'][sync.MARKER], '1')
        self.assertNotIn('permissions', metadata)

    def test_legacy_private_marker_is_migrated_even_with_unchanged_contents(self):
        self.note(self.a, '1')
        sync.synchronize(self.a, self.drive, 'account')
        item = next(iter(self.drive.files.values()))
        item['metadata']['appProperties'] = item['metadata'].pop('properties', item['metadata'].get('appProperties', {}))
        self.assertTrue(sync.synchronize(self.a, self.drive, 'account')['uploaded'])
        self.assertEqual(item['metadata']['properties'][sync.MARKER], '1')

    def test_racing_first_syncs_keep_both_device_files(self):
        self.note(self.a, '1')
        self.note(self.b, '2')
        self.drive.empty_lists = 2
        sync.synchronize(self.a, self.drive, 'account')
        sync.synchronize(self.b, self.drive, 'account')
        self.assertEqual(len(self.drive.files), 2)
        self.assertEqual(sync.synchronize(self.c, self.drive, 'account')['count'], 2)

    def test_repeat_sync_does_not_upload_unchanged_catalogue(self):
        self.note(self.a, '1')
        sync.synchronize(self.a, self.drive, 'account')
        before = len([method for method, _ in self.drive.calls if method == 'PUT'])
        self.assertFalse(sync.synchronize(self.a, self.drive, 'account')['uploaded'])
        self.assertEqual(before, len([method for method, _ in self.drive.calls if method == 'PUT']))

    def test_catalogue_contains_no_availability_or_account_data(self):
        self.note(self.a, '1')
        sync.synchronize(self.a, self.drive, 'account')
        raw = next(iter(self.drive.files.values()))['data'].decode()
        for key in ('Authorization', 'refresh_token', 'cookies', 'cached', 'seeders'):
            self.assertNotIn(key, raw)

    def test_refused_account_leaves_local_links_intact(self):
        self.note(self.a, '1')
        self.drive.refuse = True
        with self.assertRaises(sync.DriveError):
            sync.synchronize(self.a, self.drive, 'account')
        self.assertEqual(catalogue.snapshot(self.a)['count'], 1)

    def test_cancel_after_download_cannot_merge_or_upload(self):
        self.note(self.a, '1')
        sync.synchronize(self.a, self.drive, 'account')
        self.drive.calls.clear()
        with self.assertRaises(sync.Stopped):
            sync.synchronize(self.b, self.drive, 'account', keep_going=lambda: len(self.drive.calls) < 2)
        self.assertEqual(catalogue.snapshot(self.b)['count'], 0)
        self.assertEqual(len(self.drive.files), 1)

    def test_account_switch_stops_before_using_another_accounts_data(self):
        with self.assertRaises(sync.Stopped):
            sync.synchronize(self.a, self.drive, 'account', account_now=lambda: 'other' if self.drive.calls else 'account')
        self.assertEqual(len(self.drive.calls), 1)

    def test_upload_credentials_cannot_go_to_non_google_session(self):
        self.note(self.a, '1')
        self.drive.bad_location = True
        with self.assertRaises(ValueError):
            sync.synchronize(self.a, self.drive, 'account')
        self.assertFalse(any(method == 'PUT' for method, _ in self.drive.calls))

    def test_bad_remote_snapshot_does_not_block_other_devices(self):
        self.note(self.a, '1')
        sync.synchronize(self.a, self.drive, 'account')
        original = next(iter(self.drive.files.values()))
        self.drive.files['broken'] = {'data': b'not json', 'version': 1, 'metadata': original['metadata']}
        result = sync.synchronize(self.b, self.drive, 'account')
        self.assertEqual((result['bad_files'], result['count']), (1, 1))

    def test_empty_catalogue_does_not_create_an_empty_cloud_file(self):
        self.assertFalse(sync.synchronize(self.a, self.drive, 'account')['uploaded'])
        self.assertEqual(self.drive.files, {})


if __name__ == '__main__':
    unittest.main()
