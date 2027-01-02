"""A remembered or a late subtitle goes only to the video it was chosen for: the same title in another cut or length, another file with the same everyday name,
and the episode that began meanwhile do not get it (Sir, 2026-12-30: "subtitles gotta match up properly")."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.BOOT), str(shared_files.LIB)]
import audio_language as al  # noqa: E402
import subtitle_match  # noqa: E402
import subtitle_memory as sm  # noqa: E402
import test_subtitle_hold as hold  # noqa: E402
import tracks  # noqa: E402
from test_audio_language import FRENCH, Kodi, audio  # noqa: E402


def srt(last=5400, step=60):
    stamp = lambda s: '%02d:%02d:%02d,000' % (s // 3600, s // 60 % 60, s % 60)
    return ''.join('%d\n%s --> %s\nHello %d\n\n' % (n, stamp(s), stamp(s + 2), n) for n, s in enumerate(range(60, last, step), 1)).encode()


def labels(**k):
    return lambda name: str(k.get(name.replace('VideoPlayer.', ''), ''))


FILM = labels(Title='A Film', Year=2000)
THEATRICAL = {'duration': 5600, 'filename': 'A.Film.2000.Theatrical.1080p.mkv'}


class Memory(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name

    def keep(self, video, data=None, label=FILM):
        path = os.path.join(self.root, 'a.srt')
        Path(path).write_bytes(srt() if data is None else data)
        sm.remember(self.root, sm.identity(label), path, 'a.srt', 'en', **({'video': video} if video else {}))

    def start(self, video, label=FILM):
        did = []
        return sm.at_start(self.root, label, video.get('filename', ''), did.append, did.append, lambda: (False, 0, False), lambda n: False, lambda text: None, video=video)

    def test_another_length_or_cut_of_the_film_does_not_get_it(self):
        self.keep(THEATRICAL)
        self.assertEqual(self.start(THEATRICAL), 'remembered')
        self.assertEqual(self.start({'duration': 5603, 'filename': 'A.Film.2000.2160p.WEB.mkv'}), 'remembered')      # another copy of the same cut
        self.assertEqual(self.start({'duration': 6900, 'filename': 'A.Film.2000.2160p.mkv'}), 'left')
        self.assertEqual(self.start({'duration': 5600, 'filename': 'A.Film.2000.Extended.1080p.mkv'}), 'left')

    def test_one_kept_before_lengths_were_kept_is_checked_by_its_own_times(self):
        self.keep(None)
        self.assertEqual(self.start(THEATRICAL), 'remembered')
        self.assertEqual(self.start({'duration': 2400, 'filename': 'a.mkv'}), 'left')
        self.keep(None, b'')
        self.assertEqual(self.start(THEATRICAL), 'left')

    def test_the_pc_checks_it_the_same_way(self):
        self.keep({'duration': 5400, 'filename': ''})
        for seconds, shown in ((5400, True), (7000, False)):
            kodi = Kodi([audio(0, 'eng')], seconds=seconds)
            one = al.Playback(self.root, kodi.rpc, FILM, lambda: FRENCH, lambda text: None, lambda path: kodi.calls.append('show'), lambda: None)
            one.key, one.video, one.root = sm.identity(FILM), {'duration': seconds}, self.root
            self.assertEqual(one._again('en'), shown)


class Names(unittest.TestCase):
    def test_everyday_file_names_do_not_make_two_films_one(self):
        key = lambda file: sm.identity(labels(), file)
        self.assertNotEqual(key('http://h/A/video.mp4'), key('http://h/B/video.mp4'))
        self.assertEqual(key('http://h/A/video.mp4?t=1'), key('http://h2/A/video.mp4|User-Agent=K'))
        self.assertEqual(key('http://h/A/A.Film.2000.mkv'), key('http://h/B/A.Film.2000.mkv'))      # a new link of the same file

    def test_two_missing_titles_are_no_match(self):
        entry = {'kind': 'episode', 'title': '', 'tvshowtitle': 'A Show', 'season': '1', 'episode': '2', 'played': time.time()}
        self.assertEqual(sm.known_from(lambda path: json.dumps({'current': 'k', 'items': {'k': entry}}), ''), {})

    def test_continue_watching_does_not_overrule_another_episode_in_kodi(self):
        known = {'show': 'A Show', 'season': '1', 'episode': '8'}
        self.assertEqual(sm.identity(labels(Title='Episode 8', Episode=8), '', known), 'tv|a show|1|8')
        self.assertNotIn('a show', sm.identity(labels(Title='Episode 3', Season=1, Episode=3), 'x.mkv', known))


class Late(unittest.TestCase):
    """A download or the check by speech that is ready when the next episode already plays."""

    def run_menu(self, scenario):
        with tempfile.TemporaryDirectory() as folder:
            fake = hold.Fake(folder)
            now = ['one.mkv']
            with patch.object(tracks, 'playing_file', side_effect=lambda xbmc: now[0]), patch.object(sm, 'playing', return_value=(folder, 'k')):
                hold.drive(lambda menu: scenario(menu, now), fake)

    def test_the_check_by_speech(self):
        def scenario(menu, now):
            applied = []
            menu.apply = lambda *a, **k: applied.append(a)
            menu.checked_video = lambda: {'heard': [('hello', 1.0)]}
            with patch('speech_check.apply', return_value=(b'moved', '')), patch('speech_check.describe', return_value=''):
                now[0] = 'two.mkv'
                menu.check_by_speech({'id': '1', 'match_speech': 'ok'}, 'a.srt', srt(), [], 'English')
            self.assertEqual(applied, [])
        self.run_menu(scenario)

    def test_a_download_from_the_menu(self):
        def scenario(menu, now):
            applied = []
            menu.apply = lambda *a, **k: applied.append(a)

            def slow(*a, **k):
                now[0] = 'two.mkv'
                return {'id': '1'}, 'a.srt', srt()
            with patch.object(subtitle_match, 'choose_download', side_effect=slow), patch.object(menu, 'check_by_speech'):
                menu.download_and_apply()
            self.assertEqual(applied, [])
        self.run_menu(scenario)

    def test_the_search_that_starts_by_itself(self):
        class Flow:
            item = video = played = search = fetch_result = lambda self, *a: [{'id': '1'}]
            apply = lambda self, *a: self.fail()
        note = types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(notification=lambda *a: None), NOTIFICATION_INFO=1)
        files = iter(['one.mkv', 'two.mkv'])
        said = []
        with patch.object(tracks, 'playing_file', side_effect=lambda xbmc: next(files)), \
                patch.object(subtitle_match, 'choose_download', return_value=({'id': '1'}, 'a.srt', srt())):
            self.assertFalse(tracks.auto_flow(Flow, None, note, said.append, 'en', 'English'))
        self.assertIn('auto: another video plays now; not put on', said)


if __name__ == '__main__':
    unittest.main()
