"""Version 1.3: the chosen language and the track that plays. Kodi picks; audio_language fills two gaps; English changes nothing."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.append(str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import audio_language as al

FRENCH = 'resource.language.fr_fr'
ENGLISH = 'resource.language.en_gb'


def audio(index, language, name='', default=False, impaired=False, channels=6):
    return {'index': index, 'language': language, 'name': name, 'isdefault': default, 'isimpaired': impaired, 'channels': channels}


def sub(index, language, name='', forced=False):
    return {'index': index, 'language': language, 'name': name, 'isforced': forced, 'isdefault': False, 'isimpaired': False}


class Kodi:
    def __init__(self, audios, subs=(), current=0, seconds=5400, setting='default'):
        self.audios, self.subs, self.current, self.seconds = list(audios), list(subs), current, seconds
        self.sub, self.on, self.calls = 0, False, []
        self.settings = {'locale.audiolanguage': setting, 'locale.subtitlelanguage': 'default', 'subtitles.languages': ['French']}

    def rpc(self, method, params):
        if method == 'Settings.GetSettingValue':
            return {'value': self.settings[params['setting']]}
        if method == 'Player.GetActivePlayers':
            return [{'playerid': 1, 'type': 'video'}]
        if method == 'Player.GetProperties':
            return {'audiostreams': self.audios, 'currentaudiostream': self.audios[self.current], 'subtitles': self.subs,
                    'currentsubtitle': self.subs[self.sub] if self.subs else {}, 'subtitleenabled': self.on,
                    'totaltime': {'hours': self.seconds // 3600, 'minutes': self.seconds % 3600 // 60, 'seconds': self.seconds % 60}}
        self.calls.append((method, params))
        if method == 'Player.SetAudioStream':
            self.current = params['stream']
        if method == 'Player.SetSubtitle':
            self.on = params['subtitle'] != 'off'
            self.sub = params['subtitle'] if self.on else self.sub
        return 'OK'


def playback(root, kodi, app=FRENCH):
    labels = {'VideoPlayer.Title': 'A Film', 'VideoPlayer.Year': '2000'}
    return al.Playback(root, kodi.rpc, lambda name: labels.get(name, ''), lambda: app, lambda text: None,
                       lambda path: kodi.calls.append(('show', path)), lambda: kodi.calls.append(('search', None)))


class Choice(unittest.TestCase):
    def test_the_kodi_setting_says_which_language(self):
        self.assertEqual('fr', al.wanted('default', FRENCH))
        self.assertEqual('de', al.wanted('German', FRENCH))
        self.assertEqual('', al.wanted('original', FRENCH))
        self.assertEqual('', al.wanted('mediadefault', FRENCH))

    def test_commentary_gives_way_to_the_normal_track(self):
        streams = [audio(0, 'fre', 'Commentaire du réalisateur', default=True), audio(1, 'fre'), audio(2, 'eng')]
        self.assertEqual(1, al.better_audio(streams, 0, 'fr'))
        self.assertIsNone(al.better_audio(streams, 1, 'fr'))

    def test_another_language_in_use_is_left_as_it_is(self):
        streams = [audio(0, 'eng'), audio(1, 'fre')]
        self.assertIsNone(al.better_audio(streams, 0, 'fr'))       # Kodi would have chosen French: this was chosen by hand

    def test_audio_in_the_language_means_no_subtitles_but_the_forced_ones(self):
        subs = [sub(0, 'fre'), sub(1, 'fre', 'Forced', forced=True)]
        self.assertEqual(1, al.subtitle('fr', subs, 0, True, 'fr'))
        self.assertEqual('off', al.subtitle('fr', subs[:1], 0, True, 'fr'))
        self.assertIsNone(al.subtitle('fr', subs[:1], 0, False, 'fr'))

    def test_audio_in_another_language_means_subtitles_in_the_chosen_one(self):
        subs = [sub(0, 'eng'), sub(1, 'fre', 'Forced', forced=True), sub(2, 'fre')]
        self.assertEqual(2, al.subtitle('ja', subs, 0, False, 'fr'))
        self.assertEqual('missing', al.subtitle('ja', subs[:2], 0, False, 'fr'))

    def test_a_track_without_a_language_is_not_guessed_about(self):
        self.assertIsNone(al.subtitle('', [sub(0, 'fre')], 0, False, 'fr'))


class Playing(unittest.TestCase):
    def run_one(self, kodi, app=FRENCH):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'subtitles'
            playback(str(root), kodi, app).tick('a.mkv')
        return kodi.calls

    def test_english_changes_nothing(self):
        kodi = Kodi([audio(0, 'eng', 'Commentary'), audio(1, 'eng')], [sub(0, 'eng')])
        self.assertEqual([], self.run_one(kodi, ENGLISH))

    def test_a_trailer_is_left_alone(self):
        self.assertEqual([], self.run_one(Kodi([audio(0, 'eng')], [sub(0, 'fre')], seconds=150)))

    def test_subtitles_from_the_file_first(self):
        kodi = Kodi([audio(0, 'jpn')], [sub(0, 'eng'), sub(1, 'fre')])
        self.assertEqual([('Player.SetSubtitle', {'playerid': 1, 'subtitle': 1, 'enable': True})], self.run_one(kodi))

    def test_else_the_search(self):
        self.assertEqual([('search', None)], self.run_one(Kodi([audio(0, 'jpn')])))

    def test_a_subtitle_setting_chosen_by_hand_stays(self):
        kodi = Kodi([audio(0, 'jpn')], [sub(0, 'fre')])
        kodi.settings['locale.subtitlelanguage'] = 'none'
        self.assertEqual([], self.run_one(kodi))

    def test_a_change_by_hand_is_kept(self):
        with tempfile.TemporaryDirectory() as root:
            kodi = Kodi([audio(0, 'jpn')], [sub(0, 'fre')])
            one = playback(root, kodi)
            for _ in range(al.SETTLE + 2):
                one.tick('a.mkv')                   # our own change is not a hand change
            self.assertIsNone(al.by_hand(root, 'film|a film|2000'))
            kodi.on = False                         # the viewer turns subtitles off
            one.tick('a.mkv')
            self.assertIs(False, al.by_hand(root, 'film|a film|2000'))
            kodi.calls.clear()
            playback(root, kodi).tick('b.mkv')      # the same film from a new link
            self.assertEqual([], kodi.calls)

    def run_ticks(self, root, kodi, app, file='a.mkv'):
        kodi.calls.clear()
        one = playback(root, kodi, app)
        for _ in range(al.SETTLE + 2):
            one.tick(file)
        return one

    def test_a_new_app_language_replaces_the_tracks_kodi_remembered(self):
        with tempfile.TemporaryDirectory() as root:
            kodi = Kodi([audio(0, 'eng', default=True), audio(1, 'ger'), audio(2, 'fre')], [sub(0, 'ger', forced=True)], current=1)
            self.run_ticks(root, kodi, 'resource.language.de_de')
            kodi.current, kodi.on = 1, True                     # Kodi brings the German tracks back for this file
            self.run_ticks(root, kodi, FRENCH)
            self.assertEqual((2, False), (kodi.current, kodi.on))
            kodi.current, kodi.on = 2, False
            kodi.settings['locale.audiolanguage'] = 'mediadefault'
            self.run_ticks(root, kodi, ENGLISH)
            self.assertEqual((0, False), (kodi.current, kodi.on))
            kodi.current = 1                                    # the same language again: whatever Kodi has stays
            self.run_ticks(root, kodi, ENGLISH)
            self.assertEqual([], kodi.calls)

    def test_subtitles_switched_off_after_the_audio_stay_off(self):
        with tempfile.TemporaryDirectory() as root:
            kodi = Kodi([audio(0, 'fre'), audio(1, 'eng')], [sub(0, 'fre', forced=True)])
            one = self.run_ticks(root, kodi, FRENCH)
            kodi.current = 1
            one.tick('a.mkv')
            kodi.on = False
            one.tick('a.mkv')
            self.assertIs(False, al.by_hand(root, 'film|a film|2000'))
            kodi.on = True                                      # Kodi puts the forced line back
            self.run_ticks(root, kodi, FRENCH)
            self.assertEqual((1, False), (kodi.current, kodi.on))


if __name__ == '__main__':
    unittest.main()
