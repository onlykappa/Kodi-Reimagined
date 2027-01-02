"""The subtitle of this very episode (Sir, 2026-12-30: "subtitles gotta match up properly"): the season counts, a special of season 0 is an episode, and a file for two
episodes is not the one for the first."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.BOOT), str(shared_files.LIB)]
import subtitle_match as sm  # noqa: E402
import subtitle_memory  # noqa: E402
import subtitle_sources as ss  # noqa: E402
import test_subtitle_hold as hold  # noqa: E402
import track_menu as tm  # noqa: E402

VIDEO = {'season': 1, 'episode': 1, 'duration': 2400, 'language': 'en'}


def subdl(**k):
    return json.dumps({'subtitles': [dict({'url': '/a.zip', 'lang': 'en'}, **k)]})


def opensubtitles(*names):
    return json.dumps({'data': [{'attributes': {'language': 'en', 'files': [{'file_id': n, 'file_name': name} for n, name in enumerate(names, 1)]}}]})


class Season(unittest.TestCase):
    def test_subdls_own_season_counts(self):
        self.assertEqual(ss.subdl_parse(subdl(season=1, episode=3), 'en', 2, 3), [])
        self.assertTrue(ss.subdl_parse(subdl(season=2, episode=3), 'en', 2, 3)[0]['episode_match'])
        self.assertTrue(ss.subdl_parse(subdl(episode=3), 'en', 2, 3)[0]['episode_match'])      # it does not always say one
        self.assertEqual(len(ss.subdl_parse(subdl(season=0, episode=0), 'en', 2, 3)), 1)

    def test_a_special_is_asked_for_as_an_episode(self):
        self.assertIn('series/tt1:0:1', ss.free_url('tt1', 0, 1))
        self.assertIn('season_number=0', ss.subdl_url('k', 'en', 'A Show', None, 0, 1))
        self.assertIn('season_number=0', ss.os_url('en', 'A Show', None, 0, 1))
        self.assertIn('seasons=0', tm.search_url('en', 'A Show', None, 0, 1))
        self.assertTrue(ss.subdl_parse(subdl(season=0, episode=1), 'en', 0, 1)[0]['episode_match'])
        self.assertEqual(ss.subdl_parse(subdl(season=0, episode=2), 'en', 0, 1), [])
        self.assertIn('movie/tt1', ss.free_url('tt1'))

    def test_the_menu_looks_for_the_special(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = hold.Fake(folder)
            fake.item = {'title': 'A Special', 'showtitle': 'A Show', 'season': 0, 'episode': 1, 'file': 'x.mkv', 'uniqueid': {}}
            hold.FIND_CALLS.clear()
            hold.drive(lambda menu: menu.search(), fake)
        self.assertEqual(hold.FIND_CALLS[0][3:7], ('A Show', None, 0, 1))

    def test_continue_watching_keeps_season_zero(self):
        entry = {'kind': 'episode', 'title': 'A Special', 'tvshowtitle': 'A Show', 'season': 0, 'episode': 1, 'played': time.time()}
        self.assertEqual(subtitle_memory.known_from(lambda path: json.dumps({'current': 'k', 'items': {'k': entry}}), 'A Special')['season'], '0')


class Files(unittest.TestCase):
    def test_of_several_files_the_one_for_this_episode_is_taken(self):
        self.assertEqual([r['id'] for r in ss.os_parse(opensubtitles('Show.S01E02.srt', 'Show.S01E01.srt'), 'en', 1, 1)], ['2'])
        self.assertEqual(ss.os_parse(opensubtitles('Show.S01E02.srt', 'Show.S01E03.srt'), 'en', 1, 1), [])
        self.assertEqual([r['id'] for r in ss.os_parse(opensubtitles('anything.srt'), 'en', 1, 1)], ['1'])

    def test_half_a_film_is_not_offered(self):
        self.assertEqual(ss.os_parse(opensubtitles('Film.CD1.srt', 'Film.CD2.srt'), 'en'), [])


class TwoInOne(unittest.TestCase):
    def test_a_file_for_two_episodes_is_not_the_first_ones(self):
        for name in ('Show.S01E01E02.en.srt', 'Show.S01E01-E02.en.srt', 'Show S01E01-02.en.srt'):
            self.assertEqual(sm.assess({'filename': name}, VIDEO)['why'], 'episode', name)
            self.assertFalse(sm.assess({'filename': name}, dict(VIDEO, filename='Show.S01E01-E02.1080p.mkv'))['rejected'], name)
        for name in ('Show.S01E01-10bit.en.srt', 'Show.S01E01-1080p.en.srt', 'Show.S01E01.Extended.en.srt', 'Show.S01E01-720p.en.srt', 'Show.S01E01.en.srt'):
            self.assertFalse(sm.assess({'filename': name}, VIDEO)['rejected'], name)
        self.assertEqual(sm.assess({'filename': 'Show.S01E01.en.srt'}, dict(VIDEO, filename='Show.S01E01E02.mkv'))['why'], 'episode')


if __name__ == '__main__':
    unittest.main()
