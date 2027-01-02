"""A subtitle must be for the version that plays (Sir, 2026-12-30): another film of the name or another cut is refused when the names say so, another speed goes behind,
and where nothing proves the timing the menu says "Timing not checked" and keeps the subtitle."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.BOOT), str(shared_files.LIB)]
import subtitle_match as sm  # noqa: E402
import subtitle_sources as ss  # noqa: E402
import test_subtitle_hold as hold  # noqa: E402

CUES = [(i, i + 2) for i in range(10, 7100, 30)]
FILM = {'filename': 'Alpha.2020.Extended.1080p.BluRay.x264-GRP.mkv', 'title': 'Alpha', 'duration': 7200, 'fps': 23.976, 'language': 'en'}


def assess(name, video=FILM, **k):
    return sm.assess(dict({'releases': [name] if isinstance(name, str) else name, 'language': 'en', 'cues': CUES}, **k), video)


class Names(unittest.TestCase):
    def test_a_film_of_another_year_is_another_film(self):
        self.assertEqual(assess('Alpha.1984.1080p')['why'], 'film')
        self.assertEqual(assess('Alpha.2021.1080p')['why'], '')      # the services are often a year off
        self.assertEqual(assess(['Alpha.1984', 'Alpha.2020'])['why'], '')
        self.assertEqual(assess('2001.A.Space.Odyssey.srt', {'filename': 'x.mkv', 'title': '2001: A Space Odyssey', 'year': 1968, 'duration': 7200})['why'], '')
        self.assertEqual(assess('Show.2015.S01E01', {'filename': 'Show.S01E01.2020.mkv', 'season': 1, 'episode': 1, 'duration': 7200})['why'], '')

    def test_a_picture_size_or_a_built_in_track_name_is_no_year(self):
        self.assertEqual(assess('Alpha.1920x1080.WEB')['why'], '')
        self.assertEqual(assess('Alpha.2048p.WEB')['why'], '')
        for name in ('English (2005 translation)', "Director's Cut commentary"):
            self.assertEqual(sm.assess({'name': name, 'language': 'en'}, FILM)['why'], '', name)

    def test_another_cut_is_refused_only_when_both_names_say_one(self):
        self.assertEqual(assess("Alpha.2020.Director's.Cut.1080p")['why'], 'cut')
        self.assertEqual(assess('Alpha.2020.Theatrical.1080p')['why'], 'cut')
        self.assertEqual(assess('Alpha.2020.EXTENDED.2160p')['why'], '')
        self.assertEqual(assess(['Alpha.2020.Theatrical', 'Alpha.2020.Extended'])['why'], '')
        silent = dict(FILM, filename='Alpha.2020.1080p.mkv')
        self.assertFalse(assess('Alpha.2020.Extended', silent)['rejected'])
        self.assertGreater(assess('Alpha.2020.1080p', silent)['score'], assess('Alpha.2020.Extended', silent)['score'])

    def test_another_speed_goes_behind(self):
        self.assertGreater(assess('Alpha', fps=23.976)['score'], assess('Alpha', fps=25)['score'])
        for same in (24, 29.97, 0, None):      # one clock, or not known
            self.assertEqual(assess('Alpha', fps=23.976)['score'], assess('Alpha', fps=same)['score'], same)


class Said(unittest.TestCase):
    def test_the_menu_claims_only_what_is_known(self):
        self.assertEqual((assess('Alpha.2020')['reason'], assess('Alpha.2020')['timing_checked'], assess('Alpha.2020')['rejected']), ('Timing not checked', False, False))
        for name in ('Alpha.2020.Extended.1080p.BluRay.x264-GRP', 'Alpha 2020 Extended BluRay 720p-GRP'):
            self.assertEqual((assess(name)['reason'], assess(name)['timing_checked']), ('Timing fits this video', True), name)
        self.assertEqual(assess('Alpha.2020.Extended.1080p.WEB.x264-GRP')['reason'], 'Timing not checked')
        self.assertEqual(assess('Alpha.2020.Extended.1080p.BluRay.x264-GRP', fps=25)['reason'], 'Timing not checked')
        self.assertGreater(assess('Alpha.2020.Extended.1080p.BluRay.x264-GRP')['score'], assess('Alpha.2020')['score'])

    def test_an_episode_is_claimed_only_with_its_number(self):
        video = {'season': 1, 'episode': 1, 'duration': 7200, 'language': 'en'}
        self.assertEqual(assess('Show.S01E01', video)['reason'], 'Matches this episode')
        self.assertEqual((assess('Generic', video)['reason'], assess('Generic', video)['rejected']), ('Timing not checked', False))

    def test_a_file_counted_in_pictures_needs_a_speed(self):
        rows = '\n'.join('{%d}{%d}Hello' % (n * 1000, n * 1000 + 50) for n in range(1, 170)).encode()      # 25 a second: 6760 s, 50 a second: 3380 s
        no_speed = sm.assess({'filename': 'a.sub', 'data': rows}, {'duration': 3400})
        self.assertEqual((no_speed['rejected'], no_speed['reason']), (False, 'Timing not checked'))
        self.assertTrue(sm.assess({'filename': 'a.sub', 'data': rows}, {'duration': 3400, 'fps': 25})['rejected'])


class Carried(unittest.TestCase):
    def test_the_service_and_the_player_say_the_speed(self):
        body = json.dumps({'data': [{'attributes': {'language': 'en', 'fps': 25.0, 'files': [{'file_id': 1}]}}]})
        self.assertEqual(ss.os_parse(body, 'en')[0]['fps'], 25.0)
        with tempfile.TemporaryDirectory() as folder:
            def scenario(menu):
                video = menu.video()
                self.assertEqual((video['title'], video['year'], video['fps']), ('Film', 2019, 0))
            hold.drive(scenario, hold.Fake(folder))


if __name__ == '__main__':
    unittest.main()
