"""One record of what the person chose (viewer_choice.py), read by everything that switches sound or subtitles by itself: at the start, on a fresh link, in the next
episode, after a slow search (review H07, 2026-12-30). Only a press writes it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.BOOT), str(shared_files.LIB)]
import audio_language as al  # noqa: E402
import subtitle_match as match  # noqa: E402
import subtitle_memory as memory  # noqa: E402
import test_subtitle_hold as hold  # noqa: E402
import tracks  # noqa: E402
import viewer_choice as choice  # noqa: E402
from test_audio_language import ENGLISH, FRENCH, Kodi, audio, sub  # noqa: E402
from test_subtitle_same_video import srt  # noqa: E402


def episode(n):
    return lambda name: {'TVShowTitle': 'A Show', 'Season': '1', 'Episode': str(n)}.get(name.replace('VideoPlayer.', ''), '')


AUDIO = [audio(0, 'eng', default=True), audio(1, 'jpn'), audio(2, 'fre')]
SUBS = [sub(0, 'fre'), sub(1, 'spa'), sub(2, 'spa', 'Forced', forced=True)]


class Folder(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name

    def file(self, name='7.en.srt'):
        path = os.path.join(self.root, name)
        Path(path).write_bytes(srt())
        return path

    def play(self, kodi, n=1, app=FRENCH, pressed=lambda: True, by_app=lambda: False):
        one = al.Playback(self.root, kodi.rpc, episode(n), lambda: app, lambda text: None, lambda path: kodi.calls.append(('show', path)),
                          lambda: kodi.calls.append(('search', None)), by_app=by_app, pressed=pressed)
        for _ in range(6):
            one.tick('file%d' % n)
        return one

    def shown(self, kodi):
        return kodi.current, kodi.sub if kodi.on else None


class Pc(Folder):
    def test_japanese_with_spanish_comes_back_in_the_next_episode_by_language(self):
        for app in (FRENCH, ENGLISH):
            with self.subTest(app=app), tempfile.TemporaryDirectory() as self.root:
                kodi = Kodi(AUDIO, SUBS)
                one = self.play(kodi, app=app)
                kodi.current = 1
                one.tick('file1'), one.tick('file1')
                kodi.sub, kodi.on = 1, True
                one.tick('file1'), one.tick('file1')
                later = Kodi([audio(0, 'jpn'), audio(1, 'eng', default=True)], [sub(0, 'spa', 'Forced', forced=True), sub(1, 'fre'), sub(2, 'spa')], current=1)
                self.play(later, 2, app)
                self.assertEqual(self.shown(later), (0, 2))
                self.assertNotIn(('search', None), later.calls)

    def test_an_audio_change_says_nothing_about_subtitles_and_the_other_way_round(self):
        kodi = Kodi(AUDIO, SUBS)
        one = self.play(kodi, app=ENGLISH)
        kodi.current = 1
        one.tick('file1'), one.tick('file1')
        entry = choice.of(self.root, 'tv|a show')
        self.assertEqual((entry['audio']['language'], entry.get('subtitle')), ('jpn', None))

    def test_without_a_press_nothing_is_written_and_off_wins(self):
        choice.subtitle_off(self.root, 'tv|a show')
        kodi = Kodi(AUDIO, SUBS)
        one = self.play(kodi, app=ENGLISH, pressed=lambda: False)
        kodi.sub, kodi.on, kodi.current = 1, True, 2      # Kodi by itself
        one.tick('file1'), one.tick('file1')
        self.assertFalse(kodi.on)
        entry = choice.of(self.root, 'tv|a show')
        self.assertEqual((entry['subtitle'], entry.get('audio')), ({'off': True}, None))

    def test_a_lost_stream_goes_on_with_the_same_sound_and_subtitle(self):
        """stream_recovery.py plays the film again from another link by itself: other file, other order of tracks, nobody presses anything. PC and phone."""
        film = {'VideoPlayer.Title': 'A Film', 'VideoPlayer.Year': '2000'}
        for subtitles in (True, False):      # a phone leaves the subtitle to subtitle_memory.at_start, which reads the same plan
            for off in (False, True):
                with self.subTest(pc=subtitles, off=off), tempfile.TemporaryDirectory() as self.root:
                    kodi, pressed = Kodi(AUDIO, SUBS), [True]
                    one = al.Playback(self.root, kodi.rpc, lambda name: film.get(name, ''), lambda: ENGLISH, lambda text: None, lambda path: None, lambda: None,
                                      subtitles=subtitles, pressed=lambda: pressed[0])

                    def play(link, times, opens):
                        for _ in range(times):
                            one.tick(link, opens)
                    play('https://one.invalid/a.mkv', 6, 1)
                    choice.audio(self.root, one.choice, AUDIO[1])
                    if off:
                        choice.subtitle_off(self.root, one.choice)
                    else:
                        choice.subtitle(self.root, one.choice, SUBS[1])
                    before, pressed[0] = choice.of(self.root, one.choice), False
                    kodi.on, kodi.current = not kodi.on, 0      # the stream goes away under it
                    play('https://one.invalid/a.mkv', 1, 1)
                    play('', 3, 1)
                    kodi.audios, kodi.subs = [audio(0, 'eng', default=True), audio(1, 'fre'), audio(2, 'jpn')], [sub(0, 'fre'), sub(1, 'spa', 'Forced', forced=True), sub(2, 'spa')]
                    kodi.current, kodi.sub, kodi.on = 0, 0, True
                    play('https://two.invalid/other-name.mkv', 6, 2)
                    self.assertEqual(kodi.current, 2)
                    if subtitles:
                        self.assertEqual(self.shown(kodi)[1], None if off else 2)
                    else:
                        self.assertEqual(memory.plan(self.root, one.choice, one.key, kodi.subs, one.video)[:2], ('off',) if off else ('track', 2))
                    self.assertEqual(choice.of(self.root, one.choice), before)

    def test_the_same_link_opened_again_is_a_new_start(self):
        choice.subtitle_off(self.root, 'tv|a show')
        kodi = Kodi(AUDIO, SUBS)
        one = self.play(kodi, app=ENGLISH, pressed=lambda: False)
        choice.audio(self.root, 'tv|a show', AUDIO[1])
        kodi.sub, kodi.on, kodi.current = 1, True, 0
        for _ in range(5):
            one.tick('file1', 1)
        self.assertEqual(self.shown(kodi), (1, None))

    def test_a_chosen_commentary_or_hearing_impaired_track_is_not_corrected(self):
        choice.audio(self.root, 'tv|a show', audio(1, 'fre', 'Commentaire'))
        kodi = Kodi([audio(0, 'fre'), audio(1, 'fre', 'Commentaire')], [])
        self.play(kodi)
        self.assertEqual(kodi.current, 1)

    def test_a_new_app_language_leaves_a_subtitle_setting_chosen_by_hand(self):
        kodi = Kodi(AUDIO, SUBS)
        self.play(kodi)
        kodi = Kodi(AUDIO, SUBS)
        kodi.settings['locale.subtitlelanguage'] = 'Spanish'
        kodi.sub, kodi.on = 1, True
        self.play(kodi, app='resource.language.de_de')
        self.assertEqual(self.shown(kodi)[1], 1)

    def test_a_choice_is_seen_while_the_search_runs(self):
        kodi = Kodi([audio(0, 'jpn')], [sub(0, 'spa')])
        one = self.play(kodi)
        self.assertIn(('search', None), kodi.calls)
        kodi.on = True
        one.tick('file1'), one.tick('file1')
        self.assertEqual(choice.of(self.root, 'tv|a show')['subtitle']['language'], 'spa')

    def test_the_pc_watcher_knows_a_press_by_kodis_own_clock(self):
        text = (shared_files.LIB / 'audio_language.py').read_text(encoding='utf-8')
        self.assertIn('getGlobalIdleTime() <= PRESSED', text)


class Loop(Folder):
    def test_the_real_loop_keeps_a_press_and_starts_again_when_the_link_is_opened_again(self):
        kodi, turns, players = Kodi(AUDIO, SUBS), [], []

        class Player:
            def __init__(self): players.append(self)
            def isPlayingVideo(self): return True
            def getPlayingFile(self): return 'file'
        idle = [60]
        xbmc = types.SimpleNamespace(Player=Player, getInfoLabel=episode(1), getGlobalIdleTime=lambda: idle[0], executebuiltin=lambda text: None,
                                     executeJSONRPC=lambda text: json.dumps({'result': kodi.rpc(json.loads(text)['method'], json.loads(text)['params'])}))
        gui = types.SimpleNamespace(Window=lambda n: types.SimpleNamespace(getProperty=lambda name: '', setProperty=lambda *a: None))
        vfs = types.SimpleNamespace(File=lambda path: types.SimpleNamespace(read=lambda: '{}', close=lambda: None))

        def wait(seconds):
            turns.append(seconds)
            if len(turns) == 7:
                kodi.current, idle[0] = 1, 1      # pressed: Japanese
            if len(turns) == 10:
                kodi.current, idle[0] = 0, 60      # the stream is opened again, Kodi begins with English
                players[-1].onAVStarted()
            return len(turns) > 14
        with patch.object(al.reimagined_words, 'current', return_value=ENGLISH):
            al.watch(xbmc, gui, vfs, wait, self.root, lambda text: None)
        self.assertEqual(choice.of(os.path.join(self.root, 'subtitles'), 'tv|a show')['audio']['language'], 'jpn')
        self.assertEqual(kodi.current, 1)


class Plan(Folder):
    def test_the_very_track_in_the_same_video_and_the_language_elsewhere(self):
        choice.subtitle(self.root, 'k', sub(3, 'spa', 'Two'), 'one')
        entry = choice.of(self.root, 'k')
        self.assertEqual(choice.subtitle_plan(entry, [sub(1, 'spa', 'One'), sub(3, 'spa', 'Two')], 'one'), ('track', 3))
        self.assertEqual(choice.subtitle_plan(entry, [sub(1, 'spa'), sub(3, 'fre')], 'two'), ('track', 1))
        self.assertEqual(choice.subtitle_plan(entry, [sub(2, 'spa', 'Forced', forced=True)], 'two'), ('missing', 'es'))
        self.assertEqual(choice.subtitle_plan(entry, [sub(1, 'spa'), sub(4, 'spa')], 'two', lambda s: s['index'] == 4), ('track', 4))
        self.assertIsNone(choice.subtitle_plan({}, SUBS))

    def test_a_chosen_file_belongs_to_its_video(self):
        path = self.file()
        choice.subtitle(self.root, 'k', {'language': 'en'}, 'one', file=path)
        entry = choice.of(self.root, 'k')
        self.assertEqual(choice.subtitle_plan(entry, [], 'one'), ('file', path))
        self.assertEqual(choice.subtitle_plan(entry, [sub(0, 'eng')], 'two'), ('track', 0))
        choice.forget_file(self.root, 'k', path)
        self.assertIsNone(choice.subtitle_plan(choice.of(self.root, 'k'), [], 'one'))

    def test_two_hundred_other_films_do_not_push_it_out(self):
        choice.subtitle_off(self.root, 'k')
        for n in range(200):
            choice.subtitle_off(self.root, str(n))
        self.assertTrue(memory.is_off(self.root, 'k'))


class Phone(Folder):
    def start(self, streams=(), on=False, current=0, zero=False, n=1):
        did = []
        result = memory.at_start(self.root, episode(n), 'x', did.append, did.append, lambda: (on, current, False), lambda index: zero, lambda text: None,
                                 streams=list(streams), choose=lambda index: did.append(('track', index)))
        return result, did

    def test_a_newer_choice_from_the_film_beats_an_old_download(self):
        memory.remember(self.root, 'tv|a show|1|1', self.file())
        self.assertEqual(self.start()[0], 'remembered')
        choice.subtitle(self.root, 'tv|a show', SUBS[1], 'tv|a show|1|1')
        self.assertEqual(self.start(SUBS), ('chosen', [('track', 1)]))
        self.assertEqual(self.start(SUBS, on=True, current=1), ('chosen', []))

    def test_a_chosen_track_is_not_taken_off_for_its_cues(self):
        choice.subtitle(self.root, 'tv|a show', SUBS[1], 'tv|a show|1|1')
        self.assertEqual(self.start(SUBS, on=True, current=1, zero=True), ('chosen', []))

    def test_the_next_episode_without_that_language_is_searched_for_it(self):
        choice.subtitle(self.root, 'tv|a show', SUBS[1], 'tv|a show|1|1')
        self.assertEqual(self.start(SUBS[:1], n=2), ('missing es', []))

    def test_the_matcher_does_not_change_a_chosen_language(self):
        did, matcher = [], match.PlaybackMatcher()
        state = {'streams': [{'index': 0, 'language': 'en'}, {'index': 1, 'language': 'es'}], 'current': 1, 'enabled': True, 'chosen': True,
                 'video': {'duration': 5400, 'language': 'en'}}
        matcher.step('x', lambda: dict(state), did.append)
        self.assertEqual(did, [])
        matcher.step('y', lambda: dict(state, chosen=False), did.append)
        self.assertEqual(did, [0])

    def test_the_phone_hands_its_tracks_over(self):
        text = (shared_files.LIB / 'portrait.py').read_text(encoding='utf-8')
        self.assertIn("if result in ('remembered','kept off','chosen'):return", text)
        self.assertIn("choose=lambda index:", text)


class Menu(Folder):
    KEY, VIDEO = 'film|film|2019', 'film|film|2019'

    def drive(self, scenario):
        self.fake = hold.Fake(self.root)
        with patch.object(memory, 'playing', return_value=(self.root, self.KEY)), patch.object(memory, 'video_now', return_value=self.VIDEO):
            hold.drive(scenario, self.fake)
        return choice.of(self.root, self.KEY)

    def test_a_pressed_row_is_the_choice(self):
        entry = self.drive(lambda menu: menu.pick(1))
        self.assertEqual((entry['subtitle']['index'], entry['subtitle_video']), (self.fake.current, self.VIDEO))

    def test_a_download_that_was_asked_for_is_and_one_nobody_asked_for_is_not(self):
        for unasked, kept in ((True, False), (False, True)):
            entry = self.drive(lambda menu: menu.apply({'id': '1', 'language': 'en'}, ('a.srt', srt()), unasked=unasked))
            self.assertEqual(bool(entry.get('subtitle', {}).get('file')), kept)

    def test_a_press_while_a_download_runs_wins(self):
        applied = []

        def scenario(menu):
            menu.apply = lambda *a, **k: applied.append(a)

            def fetch(result):
                choice.subtitle(self.root, self.KEY, sub(1, 'spa'))
                return 'a.srt', srt()
            menu.fetch_result = fetch
            menu.search = lambda: [{'source': 'x', 'id': '1', 'language': 'en', 'releases': ['A']}]
            menu.download_and_apply()
        self.drive(scenario)
        self.assertEqual(applied, [])


if __name__ == '__main__':
    unittest.main()
