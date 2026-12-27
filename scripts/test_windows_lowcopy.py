import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import own_pipeline as p  # noqa: E402


def row(name, quality='1080p', cache=None, gb=4):
    return {'name': name, 'quality': quality, 'cache': cache or p.CACHED, 'size_gb': gb, 'seeders': 10}


class CinemaAndScreenerCopies(unittest.TestCase):
    """Windows puts a CAM / TS / telecine / screener copy after every other source and keeps it only when nothing else exists."""

    def order(self, rows, os_name='nt'):
        with mock.patch.object(p, '_os_name', types.SimpleNamespace(name=os_name)), mock.patch.object(p, 'size_gb', lambda i: i['size_gb']):
            return [i['name'] for i in p.rank(rows)]

    def test_tags_that_mean_a_cinema_or_screener_copy(self):
        for name in ('Film.2024.HDCAM.x264', 'Film 2024 CAMRip', 'Film.2024.HDTS.XviD', 'Film.2024.TELESYNC.1080p', 'Film.2024.TS.x264', 'Film.2024.HD-TC', 'Film.2024.DVDSCR',
                     'Film.2024.R5.DVDRip', 'Film.2024.SCREENER', 'Film.2024.WORKPRINT', 'Film.2024.CAM'):
            self.assertTrue(p.LOW_COPY.search(name), name)

    def test_whole_tags_only_so_other_words_are_left_alone(self):
        for name in ('Film.2024.1080p.BluRay.x264.DTS-HD.MA', 'Camp.Rock.2008.1080p', 'Film.2024.1080p.WEBRip.TS3', 'Scream.1996.1080p', 'Film.2024.2160p.WEB-DL.DDP5.1.Atmos'):
            self.assertFalse(p.LOW_COPY.search(name), name)

    def test_a_stored_cam_goes_after_a_proper_release_the_service_must_fetch(self):
        rows = [row('Film.2024.2160p.HDCAM', '4k', p.CACHED, 12), row('Film.2024.720p.WEB-DL', '720p', p.UNCACHED, 1)]
        self.assertEqual(self.order(rows), ['Film.2024.720p.WEB-DL', 'Film.2024.2160p.HDCAM'])

    def test_it_is_still_offered_when_nothing_else_exists(self):
        self.assertEqual(self.order([row('Film.2024.HDTS')]), ['Film.2024.HDTS'])

    def test_other_systems_keep_the_old_order(self):
        rows = [row('Film.2024.2160p.HDCAM', '4k', p.CACHED, 12), row('Film.2024.720p.WEB-DL', '720p', p.UNCACHED, 1)]
        self.assertEqual(self.order(rows, 'posix'), ['Film.2024.2160p.HDCAM', 'Film.2024.720p.WEB-DL'])


if __name__ == '__main__':
    unittest.main()
