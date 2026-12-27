import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration' / 'bundled-bootstrap' / 'resources' / 'lib'))
import burnt_subs as b
import own_pipeline


class Burnt(unittest.TestCase):
    def test_flags(self):
        for n in ('Alvin.2007.2160p.HC.CHS.x265', 'Movie 2007 1080p HardSub', 'Movie.2007.Hardcoded.Korean.Subs', 'Movie 2007 1080p CHT-ENG', u'阿尔文 2007 2160p', 'Movie 2007 Chinese Subtitles'):
            self.assertTrue(b.burnt(n), n)

    def test_clean_names_pass(self):
        for n in ('Alvin and the Chipmunks 2007 1080p BluRay x264', 'The Chinese Zodiac 2012 1080p', 'Movie 2007 1080p WEB-DL DDP5.1 Subbed', 'Church 2007 1080p', ''):
            self.assertFalse(b.burnt(n), n)

    def test_without_keeps_all_when_none_clean(self):
        rows = [{'name': 'a HC'}, {'name': 'b CHS'}]
        self.assertEqual(b.without(rows), rows)

    def test_rank_drops_burnt_when_others_exist(self):
        rows = [{'name': 'Alvin 2160p HC CHS', 'quality': '4k', 'cache': 'cached', 'size': 2.3e9}, {'name': 'Alvin 1080p BluRay', 'quality': '1080p', 'cache': 'cached', 'size': 2.7e9}]
        self.assertEqual([r['name'] for r in own_pipeline.rank(rows)], ['Alvin 1080p BluRay'])


if __name__ == '__main__':
    unittest.main()
