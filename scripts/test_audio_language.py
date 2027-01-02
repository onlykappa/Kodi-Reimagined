"""Version 1.3: the chosen language and the track that plays. Kodi picks; audio_language fills two gaps; English changes nothing."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.append(str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import audio_language as al
import viewer_choice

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


class OwnSound(unittest.TestCase):
    """Laptop tester 2026-12-30: Breaking Bad came with Italian marked default and English beside it; Italian played."""
    def play(self, audios, spoken, app=ENGLISH, current=0, setting='mediadefault', subs=(), choice=None):
        kodi = Kodi(audios, subs, current=current, setting=setting)
        kodi.settings['locale.subtitlelanguage'] = 'original' if app == ENGLISH else 'default'
        with tempfile.TemporaryDirectory() as root:
            one = playback(root, kodi, app)
            one.spoken = lambda: spoken
            with mock.patch.object(viewer_choice, 'of', return_value=choice or {}):
                one.tick('a.mkv')
        return kodi.current

    def test_a_dub_nobody_asked_for_gives_way(self):
        show = [audio(0, 'ita', default=True), audio(1, 'eng', 'Commentary'), audio(2, 'eng')]
        self.assertEqual(2, self.play(show, 'en'))
        self.assertEqual(2, self.play(show, 'en', FRENCH, setting='default'))                 # no French in the file: the original, not Italian
        self.assertEqual(2, self.play(show, 'ja'))                                           # its own sound is not in the file: the person's language
        self.assertEqual(1, self.play([audio(0, 'ita'), audio(1, 'jpn'), audio(2, 'eng')], 'ja'))      # as other Japanese shows: the original

    def test_what_stays(self):
        self.assertEqual(0, self.play([audio(0, 'jpn'), audio(1, 'eng')], 'ja'))
        self.assertEqual(0, self.play([audio(0, 'eng'), audio(1, 'jpn')], 'ja'))              # a dub in the person's language
        self.assertEqual(0, self.play([audio(0, 'ita'), audio(1, 'eng')], ''))                # the title's language is not known
        self.assertEqual(0, self.play([audio(0, ''), audio(1, 'eng')], 'en'))
        self.assertEqual(0, self.play([audio(0, 'ita'), audio(1, 'spa')], 'en'))
        self.assertEqual(0, self.play([audio(0, 'ita'), audio(1, 'eng')], 'en', setting='Italian'))      # asked for in the settings
        self.assertEqual(0, self.play([audio(0, 'ita'), audio(1, 'eng')], 'en', choice={'audio': {'lang': 'it'}}))

    def test_the_language_comes_from_the_saved_facts_of_what_plays(self):
        import json
        items = {'f': {'kind': 'movie', 'tmdb_id': '5', 'title': 'A Film'}, 's': {'kind': 'episode', 'tmdb_id': '7', 'tvshowtitle': 'A Show', 'title': 'Pilot'}}
        facts = {'film:5': {'spoken': 'ko'}, 'show:7': {'spoken': 'en'}, 'show:5': {'spoken': 'xx'}}

        def said(current, **labels):
            texts = {al.subtitle_memory.STORE: json.dumps({'items': items, 'current': current}), al.FACTS: json.dumps(facts)}
            return al.spoken_in(texts.get, lambda name: labels.get(name.split('.')[1], ''))
        self.assertEqual('ko', said('f', Title='a film'))
        self.assertEqual('en', said('s', Title='Pilot', TVShowTitle='A Show'))
        self.assertEqual('', said('f', Title='Another'))
        self.assertEqual('', said('s', Title='A Show'))
        self.assertEqual('', said(None, Title='A Film'))
        self.assertEqual('', al.spoken_in(lambda name: 'broken', lambda name: ''))


class Riff(unittest.TestCase):
    """Sir, Windows 2027-01-01: a film file whose first and default sound is a comedy commentary; it played over the film."""
    NAMES = ('2.0 Riff - AAC-LC stereo', '5.1 Movie - AAC-LC 5.1', '2.0 Movie - AAC-LC stereo')

    def film(self, language='eng', names=NAMES):
        return [audio(n, language, name, default=n == 0, channels=6 if '5.1' in name else 2) for n, name in enumerate(names)]

    def play(self, audios, app=ENGLISH, setting='mediadefault', root=None, file='a.mkv', subtitles=True, ticks=1, current=0):
        kodi = Kodi(audios, current=current, setting=setting)
        kodi.settings['locale.subtitlelanguage'] = 'original' if app == ENGLISH else 'default'
        with tempfile.TemporaryDirectory() as own:
            one = playback(root or own, kodi, app)
            one.subtitles = subtitles
            for _ in range(ticks):
                one.tick(file)
        return kodi, one

    def test_the_film_s_own_sound_plays(self):
        for app, setting, language, subtitles in ((ENGLISH, 'mediadefault', 'eng', True), (ENGLISH, 'original', 'eng', False), (ENGLISH, 'default', 'eng', True),
                                                  (ENGLISH, 'mediadefault', '', True), (FRENCH, 'default', 'eng', True), (FRENCH, 'default', 'fre', False)):
            with self.subTest(app=app, setting=setting, language=language):
                self.assertEqual(1, self.play(self.film(language), app, setting, subtitles=subtitles)[0].current)

    def test_a_film_with_no_other_sound_keeps_it(self):
        for names in (self.NAMES[:1], ('RiffTrax', '2.0 Riff')):
            for app in (ENGLISH, FRENCH):
                for language in ('eng', 'fre', ''):
                    kodi = self.play(self.film(language, names), app, 'default')[0]
                    self.assertEqual((0, []), (kodi.current, [c for c in kodi.calls if c[0] == 'Player.SetAudioStream']))
        self.assertEqual(0, self.play([audio(0, 'eng', 'Riff', default=True), audio(1, 'spa')])[0].current)      # the only one in its language

    def test_one_chosen_by_hand_stays(self):
        with tempfile.TemporaryDirectory() as root:
            kodi, one = self.play(self.film(), root=root, ticks=al.SETTLE + 2)
            self.assertEqual(1, kodi.current)
            kodi.current = 0                        # the person wants the riff after all
            for _ in range(5):
                one.tick('a.mkv')
            self.assertEqual(0, kodi.current)
            for file in ('a.mkv', 'b.mkv'):         # the same film again, and from a new link
                for began in (0, 1):
                    self.assertEqual(0, self.play(self.film(), root=root, file=file, current=began)[0].current)

    def test_one_chosen_by_hand_in_an_older_version_stays(self):
        with tempfile.TemporaryDirectory() as root:
            al._keep(root, al.INDEX, 'film|a film|2000', False)
            self.assertEqual(0, self.play(self.film(), root=root)[0].current)

    def test_whole_words_only(self):
        for name in ('Riff', '2.0 RIFF', 'RiffTrax', 'English (Rifftrax) 2.0', 'AAC_Riff_2.0', 'Riff Trax'):
            self.assertTrue(al.EXTRA.search(name), name)
        for name in ('Sheriff', 'Tariff', 'Riffraff', 'Griffin', 'Riffian', 'Stereo'):
            self.assertFalse(al.EXTRA.search(name), name)


class Playing(unittest.TestCase):
    def run_one(self, kodi, app=FRENCH):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'subtitles'
            playback(str(root), kodi, app).tick('a.mkv')
        return kodi.calls

    def test_english_changes_nothing(self):
        kodi = Kodi([audio(0, 'eng', 'Commentary'), audio(1, 'eng')], [sub(0, 'eng')])
        self.assertEqual([], self.run_one(kodi, ENGLISH))

    def test_a_foreign_film_in_english_gets_what_is_missing(self):
        """A PC did not look at all in English: a Japanese film without English subtitles stayed without (2026-12-30)."""
        def one(audios, subs, setting='default', on=False):
            kodi = Kodi(audios, subs)
            kodi.on = on
            kodi.settings.update({'subtitles.languages': ['English'], 'locale.subtitlelanguage': setting})
            return self.run_one(kodi, ENGLISH)
        search = [('search', None)]
        self.assertEqual(search, one([audio(0, 'jpn')], []))
        self.assertEqual(search, one([audio(0, 'jpn')], [sub(0, 'fre'), sub(1, 'eng', 'Forced', forced=True)])[1:])      # the forced one is on until it comes
        self.assertEqual([('Player.SetSubtitle', {'playerid': 1, 'subtitle': 0, 'enable': True})], one([audio(0, 'jpn')], [sub(0, 'eng')]))
        self.assertEqual([], one([audio(0, 'eng')], []))                    # nothing is wanted
        self.assertEqual(search, one([audio(0, 'eng')], [], 'English'))     # asked for all the time
        self.assertEqual([], one([audio(0, 'jpn')], [], 'none'))

    def in_english(self, audios, subs, on=None, setting='original', app=ENGLISH):
        """Kodi as it is after installing (subtitle setting 'original'), with track `on` put on by Kodi itself -> what we did."""
        kodi = Kodi(audios, subs)
        kodi.on, kodi.sub = on is not None, on or 0
        kodi.settings.update({'subtitles.languages': ['English'], 'locale.subtitlelanguage': setting})
        return [c[1]['subtitle'] if c[0] == 'Player.SetSubtitle' else c[0] for c in self.run_one(kodi, app)]

    def test_the_spanish_film_with_33_subtitles(self):
        """Laptop tester 2026-12-30: the sound names no language, Chinese is marked default, English is number 9. Chinese came on and stayed."""
        codes = 'chi chi ara bul cze dan dut fin fre eng ger gre heb hin hun ind ita jpn kor may nor pol por por rum rus slo spa swe tha tur ukr vie'.split()
        subs = [dict(sub(n, code), isdefault=code == 'chi' and n == 1, isimpaired=code == 'spa') for n, code in enumerate(codes)]
        self.assertEqual((len(subs), codes[9]), (33, 'eng'))
        self.assertEqual([9], self.in_english([audio(0, '')], subs, on=1))
        self.assertEqual([9], self.in_english([audio(0, 'spa')], subs, on=1))
        self.assertEqual([9], self.in_english([audio(0, '')], subs))                  # nothing was on
        self.assertEqual([], self.in_english([audio(0, '')], subs, on=9))             # it is on already
        self.assertEqual([], self.in_english([audio(0, '')], subs, on=1, setting='none'))
        self.assertEqual([8], self.in_english([audio(0, '')], subs, on=1, setting='default', app=FRENCH))

    def test_the_full_one_before_the_forced_one(self):
        subs = [sub(0, 'chi'), sub(1, 'eng', 'Forced', forced=True), sub(2, 'eng')]
        self.assertEqual([2], self.in_english([audio(0, '')], subs, on=0))
        self.assertEqual([1], self.in_english([audio(0, '')], subs[:2], on=0))
        self.assertEqual([1, 'search'], self.in_english([audio(0, 'spa')], subs[:2], on=0))

    def test_none_is_better_than_another_language(self):
        self.assertEqual(['off'], self.in_english([audio(0, '')], [sub(0, 'chi')], on=0))
        self.assertEqual(['off', 'search'], self.in_english([audio(0, 'spa')], [sub(0, 'chi')], on=0))
        self.assertEqual(['off'], self.in_english([audio(0, 'eng')], [sub(0, 'chi'), sub(1, 'eng')], on=0))
        self.assertEqual([], self.in_english([audio(0, '')], [sub(0, '')], on=0))     # nobody can say which language it is

    def test_english_sound_needs_none(self):
        subs = [sub(0, 'chi'), sub(1, 'eng')]
        for sound in (audio(0, 'eng'), audio(0, '', 'English 5.1')):
            self.assertEqual([], self.in_english([sound], subs))
            self.assertEqual([], self.in_english([sound], subs, on=1))

    def test_off_stays_off(self):
        with tempfile.TemporaryDirectory() as root:
            kodi = Kodi([audio(0, '')], [sub(0, 'chi'), sub(1, 'eng')])
            kodi.settings['locale.subtitlelanguage'] = 'original'
            player = playback(root, kodi, ENGLISH)
            viewer_choice.subtitle_off(root, 'film|a film|2000')
            player.tick('a.mkv')
            self.assertEqual([], kodi.calls)

    def test_the_phones_ask_the_same_choice(self):
        text = shared_files.find('portrait').read_text(encoding='utf-8')
        self.assertIn('auto_subtitles.pick(', text)
        self.assertRegex(text, r'picked=bool\(viewer_choice\.of\(root,')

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

    def test_a_sound_picked_in_the_own_language_leaves_kodis_subtitle_behind(self):
        """Laptop tester 2026-12-30: Bleach's Japanese sound got English subtitles, English sound was picked by hand; at the next start Kodi brought both back."""
        for forced, app, stays in ((False, ENGLISH, False), (True, ENGLISH, True), (False, FRENCH, False)):
            with self.subTest(forced=forced, app=app), tempfile.TemporaryDirectory() as root:
                mine = 'eng' if app == ENGLISH else 'fre'
                kodi = Kodi([audio(0, 'jpn'), audio(1, mine)], [sub(0, mine, forced=forced)])
                kodi.settings.update({'subtitles.languages': ['English'], 'locale.subtitlelanguage': 'original' if app == ENGLISH else 'default'})
                one = self.run_ticks(root, kodi, app)
                self.assertTrue(kodi.on)
                kodi.current = 1
                one.tick('a.mkv')
                one.tick('a.mkv')                                   # seen twice
                self.assertIn('audio', viewer_choice.of(root, 'film|a film|2000'))
                kodi.current, kodi.on = 0, True                     # the next start: Kodi's own memory of the file
                one = self.run_ticks(root, kodi, app)
                self.assertEqual((1, stays), (kodi.current, kodi.on))
                if stays:
                    continue
                kodi.on = True                                      # turned on by hand: from now on they stay
                one.tick('a.mkv')
                one.tick('a.mkv')
                self.run_ticks(root, kodi, app)
                self.assertTrue(kodi.on)

    def test_a_change_by_hand_is_kept(self):
        with tempfile.TemporaryDirectory() as root:
            kodi = Kodi([audio(0, 'jpn')], [sub(0, 'fre')])
            one = playback(root, kodi)
            for _ in range(al.SETTLE + 2):
                one.tick('a.mkv')                   # our own change is not a hand change
            self.assertEqual({}, viewer_choice.of(root, 'film|a film|2000'))
            kodi.on = False                         # the viewer turns subtitles off
            one.tick('a.mkv')
            one.tick('a.mkv')                       # seen twice
            self.assertEqual({'off': True}, viewer_choice.of(root, 'film|a film|2000')['subtitle'])
            kodi.calls.clear()
            playback(root, kodi).tick('b.mkv')      # the same film from a new link
            self.assertEqual([], kodi.calls)

    def test_an_off_kept_by_version_1_4_still_counts(self):
        with tempfile.TemporaryDirectory() as root:
            al._keep(root, al.INDEX, 'film|a film|2000', False)
            kodi = Kodi([audio(0, 'jpn')], [sub(0, 'fre')])
            kodi.on = True
            self.run_ticks(root, kodi, FRENCH)
            self.assertFalse(kodi.on)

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
            one.tick('a.mkv')
            kodi.on = False
            one.tick('a.mkv')
            one.tick('a.mkv')                       # seen twice
            self.assertEqual({'off': True}, viewer_choice.of(root, 'film|a film|2000')['subtitle'])
            kodi.on = True                                      # Kodi puts the forced line back
            self.run_ticks(root, kodi, FRENCH)
            self.assertEqual((1, False), (kodi.current, kodi.on))


class OnAPhone(unittest.TestCase):
    """Version 1.5: the audio track follows Kodi's language; the subtitles stay with the phone's own memory (subtitle_memory, auto_subtitles)."""
    def play(self, root, kodi, app=FRENCH, ticks=1):
        one = playback(root, kodi, app)
        one.subtitles = False
        for _ in range(ticks):
            one.tick('a.mkv')
        return one

    def test_commentary_gives_way_and_subtitles_are_not_touched(self):
        with tempfile.TemporaryDirectory() as root:
            kodi = Kodi([audio(0, 'fre', 'Commentaire'), audio(1, 'fre')], [sub(0, 'fre')])
            kodi.on = True
            self.play(root, kodi)
            self.assertEqual([('Player.SetAudioStream', {'playerid': 1, 'stream': 1})], kodi.calls)
            other = Kodi([audio(0, 'jpn')], [sub(0, 'fre')])
            self.play(root, other)
            self.assertEqual([], other.calls)

    def test_a_subtitle_change_is_no_track_changed_by_hand_but_an_audio_change_is(self):
        with tempfile.TemporaryDirectory() as root:
            kodi = Kodi([audio(0, 'fre'), audio(1, 'fre')], [sub(0, 'fre')])
            one = self.play(root, kodi, ticks=al.SETTLE + 2)
            kodi.on = True                          # the phone's own memory puts a subtitle on
            one.tick('a.mkv')
            one.tick('a.mkv')
            self.assertEqual({}, viewer_choice.of(root, 'film|a film|2000'))
            kodi.current = 1
            one.tick('a.mkv')
            one.tick('a.mkv')
            self.assertEqual(1, viewer_choice.of(root, 'film|a film|2000')['audio']['index'])

    def test_the_audio_setting_follows_the_language_until_someone_chooses(self):
        with tempfile.TemporaryDirectory() as root:
            box = {'value': 'mediadefault'}

            def rpc(method, params):
                if method == 'Settings.GetSettingValue':
                    return dict(box)
                box['value'] = params['value']
                return True
            self.assertFalse(al.follow_kodi(root, rpc, ENGLISH))
            self.assertTrue(al.follow_kodi(root, rpc, FRENCH))
            self.assertEqual('default', box['value'])
            self.assertTrue(al.follow_kodi(root, rpc, ENGLISH))      # English gives back what was there
            self.assertEqual('mediadefault', box['value'])
            al.follow_kodi(root, rpc, FRENCH)
            box['value'] = 'mediadefault'                            # put back by hand: it stays, at every start
            self.assertFalse(al.follow_kodi(root, rpc, FRENCH))
            box['value'] = 'Japanese'
            self.assertFalse(al.follow_kodi(root, rpc, FRENCH))
            self.assertFalse(al.follow_kodi(root, rpc, ENGLISH))
            self.assertEqual('Japanese', box['value'])

    def test_the_phone_runs_it_for_the_audio_only(self):
        text = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertIn('log,subtitles=False)', text)


if __name__ == '__main__':
    unittest.main()
