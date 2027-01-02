#!/usr/bin/env python3
"""Check for updates on a phone (board mobile-09): only a newer iPhone file with a checksum is offered, a half or wrong file never stays, and the page has every screen.
The downloads here are small made-up files; nothing goes to the network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import portrait                # noqa: E402
import updates                 # noqa: E402
import updates_phone_page      # noqa: E402

DATA = b'a small made-up iPhone file' * 100
SHA = hashlib.sha256(DATA).hexdigest()


def release(number, name='Kodi.ipa', digest=True, **more):
    asset = dict({'name': name, 'size': len(DATA)}, **({'digest': 'sha256:' + SHA} if digest else {}))
    return dict({'tag_name': 'build-%d' % number, 'assets': [asset]}, **more)


def writes(data):
    def stream(path):
        path.write_bytes(data)
        return len(data)
    return stream


class Finding(unittest.TestCase):
    def test_only_a_newer_iphone_file_with_a_checksum(self):
        found = [release(10), release(12, 'Kodi.apk'), release(13, 'Setup.exe'), release(14, digest=False), release(9), release(15, draft=True)]
        self.assertEqual(updates.newest(found, 8)['number'], 10)
        self.assertIsNone(updates.newest(found, 10))      # never an older one, never the same one
        self.assertIsNone(updates.newest(found, None))
        self.assertEqual(updates.newest([release(14, digest=False, body='sha256: ' + SHA)], 8)['sha256'], SHA)

    def test_no_answer_is_never_up_to_date(self):
        self.assertTrue(updates.unsure([release(14, digest=False)], 8))
        self.assertTrue(updates.unsure([release(8)], None))
        self.assertFalse(updates.unsure([release(8), release(9, 'Kodi.apk', digest=False), release(9, digest=False, draft=True)], 8))
        self.assertFalse(updates.unsure([], 8))

    def test_notes_and_name(self):
        body = '## New\n- **Sports** opens fast\n  - and stays\n## Install\n- tap here\n'
        self.assertEqual(updates.page_notes(body), '\u2022 [B][COLOR FFFFFFFF]Sports[/COLOR][/B] opens fast\n      \u2022 and stays')
        self.assertEqual(updates.short_name('Kodi Reimagined: Version 1.6'), 'Version 1.6')


class Downloading(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / 'Kodi Updates'
        self.update = updates.newest([release(10)], 8)

    def left(self):
        return sorted(p.name for p in self.folder.iterdir())

    def test_a_good_file_stays(self):
        dest, how = updates.fetch_checked(writes(DATA), self.update, self.folder)
        self.assertEqual((how, dest.read_bytes(), self.left()), ('done', DATA, ['Kodi.ipa']))

    def test_a_half_or_wrong_file_never_stays(self):
        for data in (DATA[:50], bytes(len(DATA))):
            self.assertEqual(updates.fetch_checked(writes(data), self.update, self.folder), (None, 'failed'))
            self.assertEqual(self.left(), [])

    def test_stopping_and_a_broken_line_leave_nothing(self):
        def stopped(path):
            path.write_bytes(DATA[:10])

        def broken(path):
            path.write_bytes(DATA[:10])
            raise OSError('gone')
        self.assertEqual(updates.fetch_checked(stopped, self.update, self.folder), (None, 'stopped'))
        self.assertEqual(updates.fetch_checked(broken, self.update, self.folder), (None, 'failed'))
        self.assertEqual(self.left(), [])


class Page(unittest.TestCase):
    def test_every_screen_has_its_buttons_and_nothing_leaves_the_screen(self):
        root = ET.fromstring(updates_phone_page.page(portrait).split('?>', 1)[1])
        buttons = {int(c.get('id')): c for c in root.iter('control') if c.get('type') == 'button'}
        for ident in (updates.CHECK_AGAIN, updates.CLOSE, updates.DOWNLOAD, updates.LATER, updates.CANCEL, updates.TRY_AGAIN, updates.DONE):
            button = buttons[ident]
            self.assertLessEqual(int(button.findtext('top')) + int(button.findtext('height')), portrait.HEIGHT)
            self.assertIsNotNone(button.find('visible'))
        self.assertEqual({c.get('id') for c in root.iter('control') if c.get('type') in ('progress', 'grouplist')}, {str(updates.BAR), str(updates.NOTES)})
        self.assertEqual(updates.PAGE, updates_phone_page.WINDOW)


if __name__ == '__main__':
    unittest.main()
