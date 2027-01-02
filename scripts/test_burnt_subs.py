import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, unittest
from pathlib import Path
import shared_files
sys.path.insert(0, str(shared_files.BOOT / 'resources' / 'lib'))
import burnt_subs as b
import own_pipeline


class Burnt(unittest.TestCase):
    def test_flags(self):
        for n in ('Alvin.2007.2160p.HC.CHS.x265', 'Movie 2007 1080p HardSub', 'Movie.2007.Hardcoded.Korean.Subs', 'Movie 2007 1080p CHT-ENG', u'阿尔文 2007 2160p', 'Movie 2007 Chinese Subtitles'):
            self.assertTrue(b.burnt(n), n)

    def test_clean_names_pass(self):
        for n in ('Alvin and the Chipmunks 2007 1080p BluRay x264', 'The Chinese Zodiac 2012 1080p', 'Movie 2007 1080p WEB-DL DDP5.1 Subbed', 'Church 2007 1080p', ''):
            self.assertFalse(b.burnt(n), n)

    def test_the_short_marks_of_anime_groups(self):
        for name in ('[Sub] Bleach - 12 [GB][1080p]', '[X][Bleach][12][BIG5][1080P]', 'Bleach 12 GB_JP 1080p', 'Bleach 12 [CHT]', 'Bleach.12.CHS&JPN'):
            self.assertTrue(b.burnt(name), name)
        for name in ('Bleach 12 1.4 GB 1080p', 'Bleach 12 [1.4GB]', 'Great.Britain.GB.News.1080p'):
            self.assertFalse(b.burnt(name), name)

    def test_without_keeps_all_when_none_clean(self):
        rows = [{'name': 'a HC'}, {'name': 'b CHS'}]
        self.assertEqual(b.without(rows), rows)

    def test_burnt_only_where_a_quality_has_nothing_else_and_behind_every_clean_file(self):
        row = lambda name, quality, size=2.3: {'name': name, 'quality': quality, 'cache': 'cached', 'size': size, 'provider': 'x'}
        rows = [row('Alvin 2160p HC CHS', '4k'), row('Alvin 1080p HC CHS', '1080p'), row('Alvin 1080p BluRay', '1080p'), row('Alvin 720p CHT', '720p', 1.1)]
        ranked = [r['name'] for r in own_pipeline.rank(rows)]
        self.assertEqual(ranked[0], 'Alvin 1080p BluRay')
        self.assertEqual(sorted(ranked[1:]), ['Alvin 2160p HC CHS', 'Alvin 720p CHT'])      # the only 4K and the only 720p stay on the card; the burnt 1080p goes


if __name__ == '__main__':
    unittest.main()
