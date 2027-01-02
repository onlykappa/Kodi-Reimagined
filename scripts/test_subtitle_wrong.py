"""A subtitle found wrong goes off the screen, and does not keep the right one from being fetched (Sir, 2026-12-30: "subtitles gotta match up properly").
One that is only in another language was chosen by somebody: it stays."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.BOOT), str(shared_files.LIB)]
import audio_language as al  # noqa: E402
import auto_subtitles as auto  # noqa: E402
import subtitle_match as sm  # noqa: E402
import test_subtitle_hold as hold  # noqa: E402
from test_audio_language import FRENCH, Kodi, audio, sub  # noqa: E402

VIDEO = {'season': 1, 'episode': 1, 'duration': 2400, 'language': 'en'}
WRONG = {'index': 0, 'name': 'Show.S01E02.en.srt', 'language': 'en'}


class OnScreen(unittest.TestCase):
    def step(self, *streams, video=VIDEO, on=True):
        did = []
        sm.PlaybackMatcher().step('film', lambda: {'enabled': on, 'current': 0, 'streams': list(streams), 'video': dict(video)}, did.append)
        return did

    def test_another_episodes_subtitle_goes_off(self):
        self.assertEqual(self.step(WRONG), [None])
        self.assertEqual(self.step(WRONG, on=False), [])

    def test_the_right_one_takes_its_place_when_there_is_one(self):
        self.assertEqual(self.step(WRONG, {'index': 1, 'name': 'Show.S01E01.en.srt', 'language': 'en'}), [1])

    def test_another_language_stays_and_so_does_one_nobody_can_judge(self):
        self.assertEqual(self.step({'index': 0, 'name': '', 'language': 'es'}), [])
        self.assertEqual(self.step({'index': 0, 'name': '', 'language': 'en'}), [])


class Fetching(unittest.TestCase):
    def test_a_wrong_one_does_not_count_as_there(self):
        self.assertFalse(auto.usable({'language': 'en', 'match_rejected': True}, 'en'))
        self.assertTrue(auto.usable({'language': 'en', 'name': ''}, 'en'))
        with tempfile.TemporaryDirectory() as root:
            started = []
            said = auto.consider(root, 'k', 2400, [WRONG], 'en', 'ja', False, lambda index: None, lambda: started.append(1), lambda text: None, video=VIDEO)
            self.assertEqual((said, started), ('started', [1]))

    def test_a_pc_fetches_one_too(self):
        labels = {'VideoPlayer.TVShowTitle': 'Show', 'VideoPlayer.Season': '1', 'VideoPlayer.Episode': '1'}
        kodi = Kodi([audio(0, 'eng')], [sub(0, 'fre', 'Show.S01E02.fr.srt')])
        with tempfile.TemporaryDirectory() as root:
            al.Playback(root, kodi.rpc, lambda name: labels.get(name, ''), lambda: FRENCH, lambda text: None, None, lambda: kodi.calls.append('search')).tick('film')
        self.assertEqual(kodi.calls, ['search'])

    def test_the_phone_hands_over_what_plays(self):
        self.assertIn('said,video=video)', (shared_files.LIB / 'portrait.py').read_text(encoding='utf-8'))


class Menu(unittest.TestCase):
    def open(self, current, subs=None):
        with tempfile.TemporaryDirectory() as folder:
            fake = hold.Fake(folder)
            fake.current = current
            if subs is not None:
                fake.subs = subs
            hold.drive(lambda menu: None, fake)
            return fake.enabled, fake.current

    def test_opening_the_menu_leaves_a_chosen_language_alone(self):
        self.assertEqual(self.open(1), (True, 1))      # Spanish is on, English is the language for downloads
        self.assertEqual(self.open(1, [{'index': 1, 'language': 'spa', 'name': 'Spanish'}]), (True, 1))
        self.assertEqual(self.open(0), (True, 0))


if __name__ == '__main__':
    unittest.main()
