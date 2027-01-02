"""This iPhone (1.5, approved mobile sign-in board 2b/2c): downloads saved on the phone itself, in the Kodi Downloads folder the Library already lists."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import errno
import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import device_words
import download_route as dr
import firstrun
import pc_downloads as pc


class Response(object):
    def __init__(self, data, status=200, length=None, break_at=None, begin=None):
        self.data, self.status, self.pos, self.break_at = data, status, 0, break_at
        self.headers = {'Content-Length': str(len(data) if length is None else length)}
        if begin is not None:
            self.headers['Content-Range'] = 'bytes %d-%d/%d' % (begin, begin + len(data) - 1, begin + len(data))

    def read(self, n):
        if self.break_at is not None and self.pos >= self.break_at:
            raise ConnectionResetError('the app left the screen')
        out = self.data[self.pos:self.pos + (min(n, self.break_at - self.pos) if self.break_at is not None else n)]
        self.pos += len(out)
        return out


class Phone(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.p = os.path.join(tmp.name, 'profile')
        os.makedirs(self.p)
        self.base = os.path.join(tmp.name, 'Documents', 'Kodi Downloads')
        self.phone = mock.patch.object(os, 'name', 'posix')

    def run_job(self, job, response, notes):
        def opener(url, headers, start):
            return response(start)
        return pc.run_one(self.p, pc.get(self.p, job['id']), lambda item, request: 'https://cdn.example/a.mkv', open_url=opener,
                          notify=lambda head, text: notes.append(head), base=self.base)

    def test_the_folder_is_the_one_the_library_lists(self):
        home = os.path.join(self.tmp, 'Documents', '.kodi')
        fake = types.SimpleNamespace(translatePath=lambda _: home)
        with mock.patch.dict(sys.modules, {'xbmcvfs': fake}):
            self.assertEqual(pc.phone_documents(), os.path.join(self.tmp, 'Documents'))

    def test_a_server_that_names_no_size_never_fills_the_phone(self):
        answer = Response(b'x' * 100)
        answer.headers = {}
        looks = []
        target = os.path.join(self.tmp, 'a.mkv')
        with mock.patch.object(pc, 'CHUNK', 10), mock.patch.object(pc, 'LOOK', 30), mock.patch.object(pc, 'no_room', lambda folder, need: looks.append(need) or len(looks) > 1):
            with self.assertRaises(OSError) as caught:
                pc.save('https://cdn.example/a.mkv', target, open_url=lambda *a: answer)
        self.assertEqual((caught.exception.errno, answer.pos, len(looks)), (errno.ENOSPC, 60, 2))
        self.assertFalse(os.path.exists(target))

    def test_the_words_name_the_iphone(self):
        with mock.patch.object(os, 'name', 'posix'):
            self.assertEqual(dr.label('pc'), 'This iPhone')
            self.assertEqual(firstrun.place_name('pc'), 'This iPhone')
            for windows, phone in device_words.PHONE.items():
                self.assertEqual(device_words.here(windows), phone)
                self.assertEqual(windows.count('%'), phone.count('%'))
        with mock.patch.object(os, 'name', 'nt'):
            self.assertEqual(dr.label('pc'), 'This PC')

    def test_every_iphone_line_is_in_six_languages(self):
        import json
        rows = {r[0]: r for r in json.loads((ROOT / 'scripts/phone_strings.json').read_text(encoding='utf-8'))}
        for phone in device_words.PHONE.values():
            self.assertIn(phone, rows)
            self.assertTrue(all(rows[phone][1:6]), phone)

    def test_the_iphone_is_the_place_until_another_one_is_signed_in_or_picked(self):
        self.assertTrue(dr.pc_available())
        self.assertEqual(dr.current(self.p, False, False, True), 'pc')
        self.assertEqual(dr.current(self.p, True, False, True), 'drive')       # as before 1.5 for someone signed in to Google Drive
        dr.write('pc', self.p)
        self.assertEqual(dr.current(self.p, True, True, True), 'pc')

    def test_the_picker_rows(self):
        props = firstrun.store_props('pc', False, False)
        self.assertEqual((props['st.1.tick'], props['st.1.sub'], props['st.2.sub'], props['st.2.sign'], props['st.3.sign']),
                         ('true', 'In the Kodi Downloads folder', 'Sign in to use it', 'true', 'true'))
        props = firstrun.store_props('premiumize', True, True)
        self.assertEqual((props['st.1.tick'], props['st.3.tick'], props['st.2.sub'], props['st.2.sign']), ('', 'true', 'Signed in', ''))
        row = firstrun.summary_rows({}, False, place='pc')
        with mock.patch.object(os, 'name', 'posix'):
            row = firstrun.summary_rows({}, False, place='pc')
        self.assertEqual([(r['name'], r['sub']) for r in row], [('Downloads', 'This iPhone')])

    def test_a_cut_connection_carries_on_from_the_part_file(self):
        data = b'a' * (2 * pc.CHUNK + 7)
        job = pc.add(self.p, {}, {}, 'movie', 'Sintel')
        notes = []
        with mock.patch.object(os, 'name', 'posix'), mock.patch.object(pc, 'no_room', return_value=False):
            first = self.run_job(job, lambda start: Response(data, break_at=pc.CHUNK), notes)
            self.assertEqual((first, pc.get(self.p, job['id'])['status'], notes), ('queued', 'queued', []))
            second = self.run_job(job, lambda start: Response(data[start:], status=206, begin=start), notes)
        self.assertEqual(second, 'done')
        self.assertEqual(Path(pc.get(self.p, job['id'])['path']).read_bytes(), data)

    def test_a_connection_that_never_gets_further_gives_up(self):
        job = pc.add(self.p, {}, {}, 'movie', 'Sintel')
        notes, ends = [], []
        with mock.patch.object(os, 'name', 'posix'):
            for _ in range(pc.DROPS + 1):
                ends.append(self.run_job(job, lambda start: Response(b'abc', break_at=0), notes))
        self.assertEqual(ends, ['queued'] * pc.DROPS + ['failed'])
        self.assertEqual(notes, ["Couldn't save to this iPhone"])

    def test_a_phone_without_room_says_so_and_saves_nothing(self):
        job = pc.add(self.p, {}, {}, 'movie', 'Sintel')
        notes = []
        with mock.patch.object(os, 'name', 'posix'), mock.patch.object(pc, 'no_room', return_value=True):
            self.assertEqual(self.run_job(job, lambda start: Response(b'abc'), notes), 'paused')
        self.assertEqual(notes, ["Couldn't save to this iPhone"])
        self.assertFalse(os.path.exists(os.path.join(self.base, 'Movies', 'Sintel.mkv')))
        with mock.patch.object(os, 'name', 'posix'):
            free = types.SimpleNamespace(free=pc.SPARE + 10)
            self.assertEqual((pc.no_room(self.tmp, 10, lambda _: free), pc.no_room(self.tmp, 11, lambda _: free)), (False, True))

    def test_a_phone_that_fills_up_mid_way_keeps_the_half_file(self):
        class Full(Response):
            def read(self, n):
                if self.pos:
                    raise OSError(errno.ENOSPC, 'No space left on device')
                return super().read(n)
        job = pc.add(self.p, {}, {}, 'movie', 'Sintel')
        notes = []
        with mock.patch.object(os, 'name', 'posix'), mock.patch.object(pc, 'no_room', return_value=False):
            self.assertEqual(self.run_job(job, lambda start: Full(b'a' * (pc.CHUNK * 2)), notes), 'paused')
        self.assertEqual(notes, ["Couldn't save to this iPhone"])
        self.assertEqual(sorted(os.listdir(os.path.join(self.base, 'Movies'))), ['Sintel.mkv.part', 'Sintel.mkv.part.json'])

    def test_no_link_or_key_reaches_the_notice_or_the_kept_job(self):
        def opener(url, headers, start):
            raise ValueError('unknown url type: https://cdn.example/d/SECRETKEY/a.mkv?apikey=SECRETKEY')
        job = pc.add(self.p, {}, {}, 'movie', 'Sintel')
        said = []
        with mock.patch.object(os, 'name', 'posix'):
            pc.run_one(self.p, job, lambda item, request: 'https://cdn.example/d/SECRETKEY/a.mkv', open_url=opener,
                       notify=lambda head, text: said.append(head + text), base=self.base)
        self.assertNotIn('SECRETKEY', ''.join(said))
        self.assertNotIn('SECRETKEY', Path(self.p, pc.NAME).read_text(encoding='utf-8'))

    def test_downloads_are_marked_to_stay_out_of_the_icloud_backup(self):
        job = pc.add(self.p, {}, {}, 'movie', 'Sintel')
        marked = []
        with mock.patch.object(os, 'name', 'posix'), mock.patch.object(pc, 'no_room', return_value=False), mock.patch.object(pc, 'no_backup', side_effect=marked.append):
            self.assertEqual(self.run_job(job, lambda start: Response(b'film'), []), 'done')
        self.assertEqual(marked, [self.base, os.path.join(self.base, 'Movies', 'Sintel.mkv')])     # the folder first, the file when it is whole

    def test_the_mark_is_the_systems_own_and_never_an_error(self):
        import ctypes
        with mock.patch.object(os, 'name', 'posix'):
            def missing(path):
                raise OSError(path)
            self.assertFalse(pc.no_backup(self.tmp, missing))
            calls = []
            class Call:
                def __init__(self, out):
                    self.out = out
                def __call__(self, *args):
                    calls.append(args)
                    return self.out
            cf = types.SimpleNamespace(CFURLCreateFromFileSystemRepresentation=Call(7), CFURLSetResourcePropertyForKey=Call(1), CFRelease=Call(None))
            keys = []
            with mock.patch.object(ctypes, 'c_void_p', type('P', (), {'in_dll': staticmethod(lambda lib, name: keys.append(name) or name)})):
                self.assertTrue(pc.no_backup(self.tmp, lambda path: cf))
            self.assertEqual(keys, ['kCFURLIsExcludedFromBackupKey', 'kCFBooleanTrue'])
            self.assertEqual(calls[1][:3], (7, 'kCFURLIsExcludedFromBackupKey', 'kCFBooleanTrue'))
            self.assertEqual(calls[2], (7,))

    def test_a_server_that_says_no_is_not_tried_again(self):
        import urllib.error
        with mock.patch.object(os, 'name', 'posix'):
            self.assertFalse(pc.dropped(urllib.error.HTTPError('u', 404, 'gone', {}, None)))
            self.assertFalse(pc.dropped(OSError(errno.ENOSPC, 'full')))
            self.assertFalse(pc.dropped(ValueError('no link')))
            self.assertTrue(pc.dropped(urllib.error.URLError('offline')))

    def test_a_kept_path_follows_the_app_folder_after_an_update(self):
        old = '/var/mobile/Containers/Data/Application/OLD/Documents/Kodi Downloads/Movies/Sintel.mkv'
        with mock.patch.object(os, 'name', 'posix'):
            self.assertEqual(pc.rebase(old, self.base), os.path.join(self.base, 'Movies', 'Sintel.mkv'))
            self.assertEqual(pc.rebase('/somewhere/else.mkv', self.base), '/somewhere/else.mkv')


if __name__ == '__main__':
    unittest.main()
