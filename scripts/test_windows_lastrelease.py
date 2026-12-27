import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import last_release as lr  # noqa: E402
import own_pipeline as p  # noqa: E402
import own_play  # noqa: E402


def row(name, quality='1080p', gb=3):
    return {'name': name, 'quality': quality, 'cache': p.CACHED, 'size_gb': gb, 'seeders': 10}


class GroupOf(unittest.TestCase):
    def test_names(self):
        self.assertEqual([lr.group_of(n) for n in ('Show.S01E01.1080p.WEB-DL.DDP5.1.H.264-NTb.mkv', '[SubsPlease] Show - 01 (1080p) [ABCD1234].mkv', 'Show.S01E01.1080p.WEB-DL',
                                                    'Show.S01E01.720p.HDTV.x264-LOL[eztv]', 'Show S01E01 2160p WEB-DL DV H265-FLUX', 'Film.2024.1080p.BluRay.x264-DTS', '', None)],
                         ['ntb', 'subsplease', '', 'lol', 'flux', '', '', ''])


class Store(unittest.TestCase):
    def test_put_then_get_and_expiry(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertTrue(lr.put(folder, '1396', 'Show.S01E01.1080p.WEB-DL-NTb.mkv', now=lambda: 1000))
            self.assertEqual(lr.get(folder, '1396', now=lambda: 2000), 'ntb')
            self.assertEqual(lr.get(folder, '1396', now=lambda: 1000 + lr.KEEP_SECONDS + 1), '')
            self.assertEqual(lr.get(folder, '999', now=lambda: 2000), '')

    def test_a_name_with_no_group_keeps_the_old_one(self):
        with tempfile.TemporaryDirectory() as folder:
            lr.put(folder, '1', 'S.1080p-NTb', now=lambda: 1)
            self.assertFalse(lr.put(folder, '1', 'S.1080p.WEB-DL', now=lambda: 2))
            self.assertEqual(lr.get(folder, '1', now=lambda: 3), 'ntb')

    def test_a_broken_file_or_folder_is_no_preference(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, lr.FILE).write_text('{oops', encoding='utf-8')
            self.assertEqual(lr.get(folder, '1'), '')
            self.assertTrue(lr.put(folder, '1', 'S.1080p-NTb'))
        self.assertEqual((lr.get('', '1'), lr.put('', '1', 'S-NTb')), ('', False))

    def test_the_store_is_capped(self):
        with tempfile.TemporaryDirectory() as folder:
            for i in range(lr.MAX_SHOWS + 5):
                lr.put(folder, str(i), 'S.1080p-NTb', now=lambda i=i: 1000 + i)
            data = json.load(open(os.path.join(folder, lr.FILE)))
            self.assertEqual((len(data), '0' in data, str(lr.MAX_SHOWS + 4) in data), (lr.MAX_SHOWS, False, True))


class Tiebreak(unittest.TestCase):
    def order(self, rows, os_name='nt', fit=None):
        with mock.patch.object(p, '_os_name', types.SimpleNamespace(name=os_name)), mock.patch.object(p, 'size_gb', lambda i: i['size_gb']):
            return [i['name'] for i in p.rank(rows, fit=fit)]

    def test_the_same_group_wins_between_equal_files_even_when_smaller(self):
        rows = [row('S.S01E02.1080p.WEB-DL-FLUX', gb=4), row('S.S01E02.1080p.WEB-DL-NTb', gb=3)]
        self.assertEqual(self.order(rows, fit={'last': 'ntb'}), ['S.S01E02.1080p.WEB-DL-NTb', 'S.S01E02.1080p.WEB-DL-FLUX'])
        self.assertEqual(self.order(rows, fit={}), ['S.S01E02.1080p.WEB-DL-FLUX', 'S.S01E02.1080p.WEB-DL-NTb'])

    def test_it_never_beats_a_better_resolution(self):
        rows = [row('S.S01E02.2160p.WEB-DL-FLUX', '4k', 8), row('S.S01E02.1080p.WEB-DL-NTb', '1080p', 3)]
        self.assertEqual(self.order(rows, fit={'last': 'ntb'})[0], 'S.S01E02.2160p.WEB-DL-FLUX')

    def test_it_never_beats_a_stored_source(self):
        a, b = row('S.S01E02.1080p-FLUX'), row('S.S01E02.1080p-NTb')
        b['cache'] = p.UNCACHED
        self.assertEqual(self.order([b, a], fit={'last': 'ntb'})[0], 'S.S01E02.1080p-FLUX')

    def test_other_systems_ignore_it(self):
        rows = [row('S.S01E02.1080p.WEB-DL-FLUX', gb=4), row('S.S01E02.1080p.WEB-DL-NTb', gb=3)]
        self.assertEqual(self.order(rows, 'posix', {'last': 'ntb'})[0], 'S.S01E02.1080p.WEB-DL-FLUX')


class Wiring(unittest.TestCase):
    def test_the_fit_carries_the_last_group_on_windows_only(self):
        with mock.patch.object(own_play, 'display_hdr', lambda: None):
            with mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name='nt')):
                self.assertEqual(own_play.connection_fit({'media_type': 'episode'}, last='ntb')['last'], 'ntb')
                self.assertNotIn('last', own_play.connection_fit({'media_type': 'episode'}))
            with mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name='posix')):
                self.assertNotIn('last', own_play.connection_fit({'media_type': 'episode'}, last='ntb'))


if __name__ == '__main__':
    unittest.main()
