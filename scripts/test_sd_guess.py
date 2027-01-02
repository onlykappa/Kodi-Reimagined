"""The SD button and files whose name says no resolution (PC, 2026-12-30: an 8.4 GB "SD" file was 3840x2160)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a running engine
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import own_pipeline as o  # noqa: E402
import provider_fallback  # noqa: E402

GB = 1 << 30


def row(name, size, cache=o.CACHED):
    item = provider_fallback.normalize({'name': name, 'size': size * GB, 'torrent_hash': name, 'seeders': 5}, 'local')
    item['cache'] = cache
    return item


class Guess(unittest.TestCase):
    unnamed, dvd = row('Phony.2014.BluRay.x265', 8.4), row('Phony.2014.DVDRip.XviD', 1.4)

    def names(self, rows, **kw):
        return [r['name'] for r in o.rank(rows, **kw)]

    def test_a_big_file_with_no_resolution_is_not_offered_as_sd(self):
        full = row('Phony.2014.1080p.WEB', 9)
        self.assertEqual(self.names([self.unnamed, full, self.dvd]), [full['name'], self.dvd['name']])

    def test_it_is_only_used_when_there_is_nothing_else(self):
        self.assertEqual(self.names([self.unnamed]), [self.unnamed['name']])
        self.assertEqual(self.names([self.unnamed, row('Phony.2014.480p', 1, o.UNCACHED)]), ['Phony.2014.480p'])

    def test_the_card_says_so_then_and_does_not_call_it_sd(self):
        import stream_quality as q
        cards = q.model(o.rank([self.unnamed]))
        box = next(c for c in cards if c['found'])
        self.assertEqual((box['key'], box['label'], box['tag'], box['kind']), ('sd', '?', 'UNKNOWN', 'warn'))
        self.assertEqual(q.props(cards, 'T', '')['hint'], 'The quality of this file is not known')
        self.assertEqual(q.props(cards, 'T', '', tapped='sd')['hint'], 'Opening\u2026')
        self.assertEqual(next(c for c in q.model(o.rank([self.dvd])) if c['found'])['label'], 'SD')

    def test_the_file_inside_says_it_when_the_release_does_not(self):
        inside = provider_fallback.normalize({'name': 'Phony 2014 BluRay', 'file_name': 'phony.2014.1080p.mkv', 'size': 8 * GB, 'torrent_hash': 'x', 'quality': 'SD'}, 'local')
        self.assertEqual(inside['quality'], '1080p')
        self.assertFalse(o.unknown_quality({'name': 'Phony 2014', 'file_name': 'phony.dvdrip.avi', 'quality': 'sd', 'size': 4 * GB}))

    def test_small_ones_and_dvds_stay(self):
        self.assertFalse(o.unknown_quality(row('Phony.2014.BRRip', 1.4)))
        self.assertFalse(o.unknown_quality(row('Phony.2014.DVD9', 7.9)))
        self.assertTrue(o.unknown_quality(row('Phony.S01.Complete', 20), episode=True))        # the weight of the whole pack says nothing
        self.assertFalse(o.unknown_quality(row('Phony.S01.480p', 20), episode=True))
        self.assertTrue(o.unknown_quality(row('Phony.2014.BRRip', 0)))
        self.assertTrue(o.unknown_quality(row('Phony.S01E02.WEB', 4), episode=True))
        self.assertFalse(o.unknown_quality({'name': '', 'quality': 'sd', 'size': 9 * GB}))      # a hosted file has no name; its site said SD

    def test_the_length_decides_when_it_is_known(self):
        long_film = row('Phony.2014.WEB', 3.4)
        self.assertFalse(o.unknown_quality(long_film, fit={'runtime': 3 * 3600}))
        self.assertTrue(o.unknown_quality(long_film, fit={'runtime': 2 * 3600}))

    def test_names_that_do_say_it_another_way(self):
        self.assertEqual(row('Phony.2014.UHD.BluRay', 50)['quality'], '4k')
        self.assertEqual(row('Phony.2014.UHD.BluRay.1080p', 12)['quality'], '1080p')
        self.assertEqual(row('Phony.2014.1080i.HDTV', 12)['quality'], '1080p')


if __name__ == '__main__':
    unittest.main()
