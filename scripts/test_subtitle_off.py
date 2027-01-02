"""Off stays off (Sir, 2026-12-30): what the viewer switched off comes back by itself neither when the film is opened again, nor after a lost stream, nor on the
next episode, nor from a download that was still on its way. Choosing a subtitle again ends it. The real tracks.py, audio_language.py and subtitle_match.py
run against a made-up Kodi."""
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

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / 'scripts'), str(shared_files.BOOT), str(shared_files.LIB)]
sys.path.append(str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import audio_language as al  # noqa: E402
import dub_captions  # noqa: E402
import subtitle_match  # noqa: E402
import subtitle_memory as sm  # noqa: E402
import tracks  # noqa: E402
from test_audio_language import ENGLISH, FRENCH, Kodi, audio, sub  # noqa: E402

SRT = b'1\n00:01:00,000 --> 00:01:02,000\nHello\n'


def labels(**k):
    return lambda name: str(k.get(name.replace('VideoPlayer.', ''), ''))


def episode(n, show='A Show'):
    return labels(TVShowTitle=show, Season=1, Episode=n)


FILM = labels(Title='A Film', Year=2000)


class Folder(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name

    def off(self, label, file='', off=True):
        sm.set_off(self.root, sm.choice_key(label, file), off)

    def downloaded(self, label):
        path = os.path.join(self.root, 'a.srt')
        Path(path).write_bytes(SRT)
        sm.remember(self.root, sm.identity(label), path, 'a.srt', 'en')
        return path


class Start(Folder):
    def start(self, label, on=False, file='', known=None):
        did = []
        said = sm.at_start(self.root, label, file, lambda path: did.append(path), did.append, lambda: (on, 0, False), lambda index: False, lambda text: None, known)
        return said, did

    def test_a_remembered_subtitle_stays_off_after_off(self):
        path = self.downloaded(FILM)
        self.assertEqual(self.start(FILM), ('remembered', [path, True]))
        self.off(FILM)
        self.assertEqual(self.start(FILM), ('kept off', []))
        self.off(FILM, off=False)
        self.assertEqual(self.start(FILM), ('remembered', [path, True]))

    def test_kodi_switching_a_track_on_by_itself_is_undone_after_off_only(self):
        self.assertEqual(self.start(FILM, on=True), ('left', []))
        self.off(FILM)
        self.assertEqual(self.start(FILM, on=True), ('kept off', [False]))

    def test_the_next_episode_stays_off_and_another_show_is_not_touched(self):
        self.off(episode(1))
        self.assertEqual(self.start(episode(2), on=True), ('kept off', [False]))
        self.assertEqual(self.start(episode(2, 'Another Show'), on=True), ('left', []))
        self.off(episode(3), off=False)
        self.assertEqual(self.start(episode(1), on=True), ('left', []))

    def test_a_new_link_of_the_same_film_stays_off(self):
        self.off(FILM, 'http://a/one.mkv')
        self.assertEqual(self.start(FILM, True, 'http://b/two.mkv')[0], 'kept off')
        bare = labels(Title='A Film Without A Year')
        self.off(bare, 'http://a/one.mkv')
        self.assertEqual(self.start(bare, True, 'http://b/two.mkv')[0], 'kept off')

    def test_a_show_is_known_by_its_file_or_by_continue_watching(self):
        self.off(labels(), '/x/A.Show.S01E01.1080p.mkv')
        self.assertEqual(self.start(labels(), True, '/y/A.Show.S01E02.720p.mkv')[0], 'kept off')
        self.assertEqual(self.start(labels(Title='Episode 2'), True, 'http://x/1', {'show': 'A Show', 'season': '1', 'episode': '2'})[0], 'kept off')

    def test_two_shows_that_both_say_episode_one_are_not_one(self):
        self.off(labels(Title='Episode 1'), 'http://x/a.mkv')
        self.assertEqual(self.start(labels(Title='Episode 1'), True, 'http://x/b.mkv')[0], 'left')

    def test_the_phone_does_not_fetch_one_after_kept_off(self):
        self.assertIn("if result in ('remembered','kept off','chosen'):return", (shared_files.LIB / 'portrait.py').read_text(encoding='utf-8'))


class Matcher(unittest.TestCase):
    """The look every two seconds on a phone: a lost stream that opens again is a new file for Kodi."""

    def state(self, off, on=True):
        return {'streams': [{'index': 0, 'language': 'en'}, {'index': 1, 'language': 'es'}], 'current': 0, 'enabled': on, 'off': off,
                'video': {'duration': 5400, 'language': 'en'}}

    def test_it_goes_off_again_on_the_new_link(self):
        matcher, did = subtitle_match.PlaybackMatcher(), []
        for file in ('http://a/1', 'http://b/2'):
            matcher.step(file, lambda: self.state(True), did.append)
        self.assertEqual(did, [None, None])
        self.assertFalse(matcher.state['enabled'])      # so no caption for a dub is fetched either
        did.clear()
        matcher.step('http://c/3', lambda: self.state(False), did.append)
        matcher.step('http://d/4', lambda: self.state(True, on=False), did.append)
        self.assertEqual(did, [])


class Pc(Folder):
    """audio_language.py: the one that looks after subtitles on a PC."""

    def play(self, kodi, app=FRENCH, label=FILM, file='film', ticks=1):
        one = al.Playback(self.root, kodi.rpc, label, lambda: app, lambda text: None, lambda path: kodi.calls.append(('show', path)),
                          lambda: kodi.calls.append(('search', None)))
        for _ in range(ticks):
            one.tick(file)
        return one

    def test_the_next_episode_asks_for_nothing_after_off(self):
        self.off(episode(1))
        kodi = Kodi([audio(0, 'eng')], [sub(0, 'fre')])
        self.play(kodi, label=episode(2))
        self.assertEqual(kodi.calls, [])
        kodi = Kodi([audio(0, 'eng')])
        self.play(kodi, label=episode(2))
        self.assertEqual(kodi.calls, [])

    def test_kodi_switching_on_by_itself_is_undone_in_english_too(self):
        self.off(episode(1))
        for app in (FRENCH, ENGLISH):
            kodi = Kodi([audio(0, 'eng')], [sub(0, 'eng')])
            kodi.on = True
            self.play(kodi, app, episode(2))
            self.assertFalse(kodi.on, app)

    def test_off_by_a_key_is_remembered_in_every_language(self):
        for app in (FRENCH, ENGLISH):
            kodi, label = Kodi([audio(0, 'eng')], [sub(0, 'fre' if app == FRENCH else 'eng')]), episode(1, app)
            kodi.on = True
            one = self.play(kodi, app, label, ticks=8)
            self.assertFalse(sm.is_off(self.root, sm.choice_key(label)))
            kodi.on = False
            one.tick('film')
            self.assertFalse(sm.is_off(self.root, sm.choice_key(label)), 'one look is not enough: a stream may be closing')
            one.tick('film')
            self.assertTrue(sm.is_off(self.root, sm.choice_key(label)))
            kodi.on = True
            one.tick('film')
            one.tick('film')
            self.assertFalse(sm.is_off(self.root, sm.choice_key(label)))

    def test_a_removed_or_wrong_subtitle_is_no_off(self):
        kodi = Kodi([audio(0, 'eng')], [sub(0, 'eng')])
        kodi.on = True
        one = self.play(kodi, ENGLISH, ticks=8)
        one.by_app, kodi.on = lambda: True, False
        one.tick('film')
        one.tick('film')
        self.assertFalse(sm.is_off(self.root, sm.choice_key(FILM)))
        home = {}
        window = types.SimpleNamespace(setProperty=home.__setitem__, getProperty=lambda name: home.get(name, ''))
        self.assertFalse(sm.was_by_app(window))
        sm.by_app(window, lambda: 100)
        self.assertEqual([sm.was_by_app(window, lambda: n) for n in (103, 111, 99)], [True, False, False])
        self.assertEqual((shared_files.BOOT / 'tracks.py').read_text(encoding='utf-8').count(' by_app()\n'), 2)

    def test_what_the_app_switched_off_itself_is_no_choice(self):
        kodi = Kodi([audio(0, 'fre')], [sub(0, 'fre')])      # French sound: its subtitles go off
        kodi.on = True
        self.play(kodi, ticks=8)
        self.assertFalse(kodi.on)
        self.assertFalse(sm.is_off(self.root, sm.choice_key(FILM)))


class Menu(unittest.TestCase):
    """The menu itself, and a download that comes back after Off."""

    def setUp(self):
        import test_subtitle_hold as hold
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.hold, self.fake = hold, hold.Fake(temp.name)
        self.key = sm.choice_key(lambda name: '', 'Film.2019.1080p.mkv')
        self.sent = []

    def drive(self, scenario):
        with patch.object(sm, 'playing', return_value=(self.fake.folder, self.key)):
            return self.hold.drive(scenario, self.fake)

    def is_off(self):
        return sm.is_off(self.fake.folder, self.key)

    def test_off_and_on_in_the_menu_are_kept(self):
        self.drive(lambda menu: menu.pick(0))
        self.assertTrue(self.is_off())
        self.drive(lambda menu: menu.pick(1))
        self.assertFalse(self.is_off())

    def test_a_download_the_viewer_asked_for_ends_off(self):
        sm.set_off(self.fake.folder, self.key, True)

        def scenario(menu):
            menu.fetch_result = lambda result: ('Film.en.srt', SRT)
            with patch.object(menu, 'check_by_speech'), patch.object(subtitle_match, 'choose_download', return_value=({'id': '1'}, 'Film.en.srt', SRT)):
                menu.download_and_apply()
        self.drive(scenario)
        self.assertFalse(self.is_off())

    def test_the_check_by_speech_does_not_switch_it_on_again(self):
        def scenario(menu):
            applied = []
            menu.apply = lambda *a, **k: applied.append(a)
            menu.checked_video = lambda: {'heard': [('hello', 1.0)]}
            with patch('speech_check.apply', return_value=(b'moved', '')), patch('speech_check.describe', return_value=''):
                menu.check_by_speech({'id': '1', 'match_speech': 'ok'}, 'a.srt', SRT, [], 'English')
                self.assertEqual(len(applied), 1)
                menu.pick(0)
                menu.check_by_speech({'id': '1', 'match_speech': 'ok'}, 'a.srt', SRT, [], 'English')
                self.assertEqual(len(applied), 1)
        self.drive(scenario)

    def test_the_search_that_starts_by_itself_stops_at_off(self):
        applied = []

        class Flow:
            item = video = played = search = fetch_result = lambda self, *a: [{'id': '1'}]
            apply = lambda self, *a, **k: applied.append(a)
        note = types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(notification=lambda *a: None), NOTIFICATION_INFO=1, Window=lambda ident: types.SimpleNamespace(setProperty=lambda *a: None))
        with patch.object(subtitle_match, 'choose_download', return_value=({'id': '1'}, 'a.srt', SRT)):
            for off, times in ((False, 1), (True, 1)):
                tracks.auto_flow(Flow, None, note, lambda text: None, 'en', 'English', lambda: off)
                self.assertEqual(len(applied), times)

    def test_a_caption_for_a_dub_is_not_put_on_after_off(self):
        put = []
        for on, times in ((True, 1), (False, 1)):
            xbmc = types.SimpleNamespace(Player=lambda: types.SimpleNamespace(getPlayingFile=lambda: 'x', setSubtitles=put.append),
                                         getCondVisibility=lambda text, on=on: on)
            vfs = types.SimpleNamespace(translatePath=lambda path: self.fake.folder)
            with patch.dict(sys.modules, xbmcgui=types.SimpleNamespace()), patch.object(dub_captions, 'best', return_value=({'id': '1'}, 'a.srt', SRT)), \
                    patch('speech_check.for_playing', return_value=[]), patch('subtitle_sources.load_keys', return_value={}):
                dub_captions.start(xbmc, vfs, {'title': 'A Film'}, {'language': 'en'}, 'x', lambda text: None)
            self.assertEqual(len(put), times)


class WindowsPage(Folder):
    def test_its_switch_and_its_list_are_kept_too(self):
        import track_pages
        kept, sheet = [], []

        class Window:
            def setProperty(self, *a): pass
            def setFocusId(self, *a): pass
            def close(self): pass
            def doModal(self): sheet.append(self)
        gui = types.SimpleNamespace(WindowXMLDialog=type('W', (Window,), {'__init__': lambda self, *a: None}), ListItem=lambda text: None)
        xbmc = types.SimpleNamespace(sleep=lambda ms: None, getInfoLabel=lambda name: '', log=lambda *a: None, LOGINFO=1,
                                     executeJSONRPC=lambda text: json.dumps({'result': [{'playerid': 1, 'type': 'video'}] if 'GetActive' in text else {}}))
        addon = types.SimpleNamespace(Addon=lambda name: types.SimpleNamespace(getAddonInfo=lambda what: str(shared_files.BOOT)))
        with patch.dict(sys.modules, xbmc=xbmc, xbmcgui=gui, xbmcaddon=addon, xbmcvfs=types.SimpleNamespace()), \
                patch.object(sm, 'viewer', side_effect=lambda x, g, v, off, stream=None, file=None: kept.append(off)):
            track_pages.show('subtitle')
            page = sheet[0]
            page.subtitles(False)
            page.subtitles(True)
            page.rows, page.found = [(0, 'English', False)], [{'index': 0, 'name': 'English'}]
            page.up = lambda: None
            page.pick(0)
        self.assertEqual(kept, [True, False, False])


if __name__ == '__main__':
    unittest.main()
