"""Download and apply takes the best of what it read, not the first that is not wrong (Sir, 2026-12-30: "subtitles gotta match up properly"), and spends few downloads:
one is enough when its name proves it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.LIB)]
import subtitle_match as sm  # noqa: E402
from test_subtitle_same_video import srt  # noqa: E402

EPISODE = {'season': 1, 'episode': 1, 'duration': 2400, 'language': 'en'}
FILM = {'filename': 'Alpha.2020.1080p.BluRay-GRP.mkv', 'duration': 2400, 'language': 'en'}


class Choice(unittest.TestCase):
    def pick(self, names, video=EPISODE, source='subdl', releases=None, **more):
        asked = []
        results = [dict({'source': source, 'id': str(n), 'language': 'en', 'releases': [releases[n]] if releases else []}, **more) for n in range(len(names))]

        def fetch(result):
            asked.append(result['id'])
            return names[int(result['id'])], srt(2300)
        return sm.choose_download(results, fetch, video)[0]['id'], asked

    def test_a_better_one_behind_a_plain_one_is_found(self):
        self.assertEqual(self.pick(['Generic.en.srt', 'Show.S01E01.en.srt', 'x.srt']), ('1', ['0', '1']))

    def test_one_that_is_proven_ends_the_search(self):
        self.assertEqual(self.pick(['Show.S01E01.en.srt', 'Show.S01E01.b.en.srt'])[1], ['0'])
        self.assertEqual(self.pick(['a.srt', 'b.srt'], FILM, releases=['Alpha.2020.1080p.BluRay-GRP', 'Alpha.2020'])[1], ['0'])

    def test_nothing_proven_costs_two_downloads_and_the_first_stays(self):
        self.assertEqual(self.pick(['a.srt', 'b.srt', 'c.srt'], FILM), ('0', ['0', '1']))

    def test_a_service_with_a_small_daily_number_is_asked_once(self):
        self.assertEqual(self.pick(['a.srt', 'b.srt'], FILM, source='opensubtitles'), ('0', ['0']))

    def test_the_times_of_the_file_that_came_count(self):
        with self.assertRaises(sm.Mismatch):
            sm.choose_download([{'source': 'x', 'id': '1', 'language': 'en', 'cues': [(n, n + 2) for n in range(10, 2300, 30)]}], lambda r: ('a.srt', srt(9000)), FILM)

    def test_one_proof_said_three_times_is_one(self):
        once, often = [sm.assess({'language': 'en', 'releases': ['Show.S01E01'] * n}, EPISODE)['score'] for n in (1, 3)]
        self.assertEqual(once, often)


if __name__ == '__main__':
    unittest.main()
