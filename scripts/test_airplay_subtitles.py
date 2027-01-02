"""Subtitles on the TV over AirPlay (Sir, 2026-12-30): the one a person sees in Kodi goes along, from the film itself or a file; off stays off; when it cannot
go, nothing goes in its place. No TV and no network: a made-up Kodi that numbers its tracks as Kodi 21.3 was measured to do, and made-up subtitle files."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import json
import os
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.dont_write_bytecode = True
sys.path[:0] = [str(BOOT / 'resources/lib'), str(BOOT)]
import airplay
import tv_subtitle as tv
import test_play_on_tv_network as sends

# The film's own tracks, in the order they lie in it: (codec, language, title, more)
FILM = (('subrip', 'ger', '', {}), ('hdmv_pgs_subtitle', 'eng', 'English PGS', {}), ('subrip', 'eng', '', {}),
        ('subrip', 'eng', 'English SDH', {'isimpaired': True}), ('subrip', 'eng', '', {'isforced': True}))
GERMAN, PICTURE, PLAIN, SDH, FORCED = range(5)
CUES = '1\n00:00:01,000 --> 00:00:04,000\n%s\n\n2\n01:00:05,000 --> 01:00:08,500\n<i>%s</i>\nsecond line\n\n'


def cues(word):
    return CUES % (word, word)


class Kodi:
    LOGINFO, ISO_639_1, ISO_639_2 = 1, 0, 2

    def __init__(self, root, beside=(), later=(), on=True, playing='https://files.example/film.mkv', delay='0.000 s'):
        self.root, self.on, self.playing, self.delay, self.now = root, on, playing, delay, 0
        own = [dict({'language': lang, 'name': title}, **more) for _, lang, title, more in FILM]
        files = lambda names: [{'language': lang, 'name': (stem + ' (External)').strip()} for stem, lang in names]
        self.tracks = [dict(one, index=n) for n, one in enumerate(files(beside) + own + files(later))]
        self.shift = len(beside)

    def choose(self, own=None, outside=None):
        self.now = own + self.shift if own is not None else next(s['index'] for s in self.tracks if s['name'] == (outside + ' (External)').strip())
        return self

    def executeJSONRPC(self, text):
        asked = json.loads(text)
        if asked['method'] == 'Player.GetActivePlayers':
            return json.dumps({'result': [{'playerid': 1, 'type': 'video'}]})
        return json.dumps({'result': {'subtitleenabled': self.on, 'currentsubtitle': self.tracks[self.now], 'subtitles': self.tracks}})

    def Player(self):
        return types.SimpleNamespace(getPlayingFile=lambda: self.playing)

    def getInfoLabel(self, name):
        return self.delay if name == 'Player.SubtitleDelay' else ''

    def convertLanguage(self, code, fmt):
        return {'eng': ('en', '', 'eng'), 'ger': ('de', '', 'ger'), 'ara': ('ar', '', 'ara'), 'jpn': ('ja', '', 'jpn')}.get(code, ('', '', ''))[fmt]


def framework(ordinal, file):
    """What kr_remux.c does with the three values: the position of the track in the film, the file's text, or None (nothing on the TV)."""
    if ordinal == -1:
        return None
    if ordinal == -2:
        assert file, 'automatic without a file lets the framework choose by itself'
        return Path(file).read_text(encoding='utf-8') if not file.endswith(tv.PICTURES) else file
    assert not file, 'a track of the film never travels with a file'
    return ordinal if ordinal < len(FILM) else None


class Case(unittest.TestCase):
    def setUp(self):
        keep = tempfile.TemporaryDirectory()
        self.addCleanup(keep.cleanup)
        self.root = Path(keep.name)
        self.menu = self.path(airplay.SUB_DIRS[0])
        self.menu.mkdir(parents=True)

    def path(self, special):
        return self.root / special.split('//')[1]

    def download(self, name, data):
        (self.menu / name).write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))

    def send(self, kodi):
        said = []
        lib = types.SimpleNamespace(kodi_airplay_subtitles=lambda *a: said.append(a))
        with mock.patch.dict(sys.modules, {'tracks': types.SimpleNamespace(file_roots=lambda *a: [str(self.root / 'Documents')])}):
            self.told = airplay.send_subtitles(lib, kodi, types.SimpleNamespace(translatePath=lambda p: str(self.path(p))))
        self.assertEqual(len(said), 1)
        self.language = said[0][2].decode()
        return framework(said[0][0], said[0][1].decode())


class TheFilmsOwn(Case):
    def test_each_track_goes_out_as_itself(self):
        """Four English ones: plain, SDH, forced and pictures. The number decides, never the language."""
        for track in (GERMAN, PICTURE, PLAIN, SDH, FORCED):
            for beside in ((), (('', 'eng'),), (('', 'eng'), ('', 'ger'))):
                for later in ((), (('4021', 'eng'),)):
                    kodi = Kodi(self.root, beside, later).choose(own=track)
                    self.assertEqual(self.send(kodi), track, (track, beside, later))
                    self.assertEqual(self.told, {'kind': 'own', 'sent': True, 'why': ''})

    def test_the_language_goes_along_in_every_spelling(self):
        self.send(Kodi(self.root).choose(own=GERMAN))
        self.assertEqual(self.language, 'ger|de')

    def test_a_downloaded_file_lying_around_changes_nothing(self):
        self.download('4021.en.srt', cues('downloaded'))
        self.assertEqual(self.send(Kodi(self.root, later=[('4021', 'eng')]).choose(own=PLAIN)), PLAIN)

    def test_the_framework_counts_as_the_app_does(self):
        pick = re.search(r'^int kr_subs_pick.*?^}', (ROOT / 'migration/airplay-ios/remux/src/kr_subs.c').read_text(encoding='utf-8'), re.S | re.M).group(0)
        self.assertIn('codec_type != AVMEDIA_TYPE_SUBTITLE) continue;\n            if (k++ == ordinal) return kr_subs_supported', pick)   # every subtitle counts, pictures too


class Off(Case):
    def test_off_is_nothing_on_the_tv(self):
        self.download('4021.en.srt', cues('downloaded'))
        for kodi in (Kodi(self.root, later=[('4021', 'eng')], on=False).choose(own=PLAIN), Kodi(self.root, later=[('4021', 'eng')], on=False).choose(outside='4021')):
            self.assertIsNone(self.send(kodi))
            self.assertEqual(self.told, {'kind': 'off', 'sent': False, 'why': ''})

    def test_when_kodi_does_not_say_it_is_off_too(self):
        for props in (None, {}, {'subtitleenabled': True}, {'subtitleenabled': True, 'currentsubtitle': {}, 'subtitles': []},
                      {'subtitleenabled': True, 'currentsubtitle': {'index': 7, 'language': 'eng'}, 'subtitles': [{'index': 0}]}):
            self.assertEqual(tv.hand_over(tv.chosen(props), [], '', ''), (-1, '', 'unknown'), props)

    def test_an_older_framework_is_left_alone(self):
        self.assertIsNone(airplay.send_subtitles(types.SimpleNamespace(), None, None))


class AFile(Case):
    def test_a_download_from_our_own_menu_reaches_the_tv(self):
        """Until today it never did: Kodi calls it '4021 (External)' and the file is '4021.en.srt' in a folder nobody looked in."""
        self.download('4021.en.srt', cues('the right one'))
        self.download('77.en.srt', cues('from another film'))
        self.assertIn('the right one', self.send(Kodi(self.root, later=[('4021', 'eng')]).choose(outside='4021')))
        self.assertEqual(self.told, {'kind': 'download', 'sent': True, 'why': ''})

    def test_a_file_beside_the_film_in_the_right_language(self):
        folder = self.root / 'Documents'
        folder.mkdir()
        for lang, word in (('eng', 'english beside'), ('ger', 'deutsch daneben')):
            (folder / ('film.%s.srt' % lang)).write_text(cues(word), encoding='utf-8')
        for lang, word in (('eng', 'english beside'), ('ger', 'deutsch daneben')):
            kodi = Kodi(self.root, beside=[('', lang)], playing=str(folder / 'film.mkv')).choose(outside='')
            self.assertIn(word, self.send(kodi))

    def test_a_file_added_by_hand(self):
        folder = self.root / 'Documents'
        folder.mkdir()
        (folder / 'My.Own.Lines.en.srt').write_text(cues('by hand'), encoding='utf-8')
        self.assertIn('by hand', self.send(Kodi(self.root, later=[('My.Own.Lines', 'eng')]).choose(outside='My.Own.Lines')))

    def test_a_missing_or_doubtful_file_sends_nothing(self):
        self.download('77.en.srt', cues('another film'))
        self.assertIsNone(self.send(Kodi(self.root, later=[('4021', 'eng')]).choose(outside='4021')))
        self.assertEqual(self.told['why'], 'no_file')
        self.assertIsNone(tv.find('lines', 'eng', [('/a/lines.one.srt', 1), ('/a/lines.two.srt', 2)]))
        self.assertIsNone(tv.find('lines', 'eng', [('/a/lines.de.srt', 1)]))
        self.assertIsNone(tv.find('', 'eng', [('/a/other.en.srt', 1)], '/a/film.mkv'))

    def test_a_file_without_lines_says_so(self):
        self.download('4021.en.srt', 'not a subtitle')
        self.assertIsNone(self.send(Kodi(self.root, later=[('4021', 'eng')]).choose(outside='4021')))
        self.assertEqual(self.told['why'], 'format')

    def test_the_file_on_the_phone_is_never_changed(self):
        self.download('4021.en.srt', cues('mine'))
        before = (self.menu / '4021.en.srt').read_bytes()
        self.send(Kodi(self.root, later=[('4021', 'eng')], delay='2.000 s').choose(outside='4021'))
        self.assertEqual((self.menu / '4021.en.srt').read_bytes(), before)

    def test_the_next_episode_brings_its_own(self):
        self.download('1.en.srt', cues('episode one'))
        self.download('2.en.srt', cues('episode two'))
        self.assertIn('episode one', self.send(Kodi(self.root, later=[('1', 'eng')]).choose(outside='1')))
        second = self.send(Kodi(self.root, later=[('2', 'eng')]).choose(outside='2'))
        self.assertIn('episode two', second)
        self.assertNotIn('episode one', second)
        self.assertIsNone(self.send(Kodi(self.root, on=False).choose(own=PLAIN)))      # the third has none on: the old one does not stay

    def test_another_one_chosen_and_sent_again(self):
        self.download('1.en.srt', cues('english'))
        kodi = Kodi(self.root, later=[('1', 'eng')])
        self.assertIn('english', self.send(kodi.choose(outside='1')))
        self.assertEqual(self.send(kodi.choose(own=GERMAN)), GERMAN)
        kodi.on = False
        self.assertIsNone(self.send(kodi))


class Readable(Case):
    def test_accents_and_other_scripts(self):
        for lang, code, word, codec in (('ger', 'de', 'Größe, Übung', 'cp1252'), ('por', 'pt', 'Não, ação', 'cp1252'), ('ara', 'ar', 'مرحبا', 'cp1256'), ('jpn', 'ja', 'こんにちは', 'cp932'),
                                        ('rus', 'ru', 'Привет', 'cp1251'), ('pol', 'pl', 'Zażółć', 'cp1250'), ('gre', 'el', 'Γειά', 'cp1253'), ('kor', 'ko', '안녕', 'cp949')):
            for written in ('utf-8', 'utf-8-sig', 'utf-16', codec):
                self.download('9.%s.srt' % code, cues(word).encode(written))
                self.assertIn(word, self.send(Kodi(self.root, later=[('9', lang)]).choose(outside='9')), (lang, written))
                (self.menu / ('9.%s.srt' % code)).unlink()

    def test_two_lines_and_italics_stay(self):
        self.download('9.en.srt', cues('leaning'))
        text = self.send(Kodi(self.root, later=[('9', 'eng')]).choose(outside='9'))
        self.assertIn('<i>leaning</i>\nsecond line', text)

    def test_styled_subtitles_become_plain_ones(self):
        self.download('9.en.ass', '[Events]\nFormat: Layer, Start, End, Style, Text\nDialogue: 0,0:00:01.00,0:00:04.00,Main,{\\b1}Hello\\Nthere\n')
        self.assertIn('00:00:01,000 --> 00:00:04,000\nHello\nthere', self.send(Kodi(self.root, later=[('9', 'eng')]).choose(outside='9')))


class InTime(Case):
    def times(self, delay):
        self.download('9.en.srt', cues('word'))
        return re.findall(r'(\S+) -->', self.send(Kodi(self.root, later=[('9', 'eng')], delay=delay).choose(outside='9')))

    def test_the_shift_set_in_kodi_goes_along(self):
        self.assertEqual(self.times('0.000 s'), ['00:00:01,000', '01:00:05,000'])
        self.assertEqual(self.times('2.500 s'), ['00:00:03,500', '01:00:07,500'])
        self.assertEqual(self.times('-0.500 s'), ['00:00:00,500', '01:00:04,500'])
        self.assertEqual(self.times(''), ['00:00:01,000', '01:00:05,000'])

    def test_pause_and_skip_are_the_frameworks_and_its_own_tests_hold_them(self):
        native = (ROOT / 'migration/airplay-ios/remux/tests/test_remux.c').read_text(encoding='utf-8')
        for name in ('test_extsub', 'test_burn_video', 'test_seek_target_and_empty_window', 'test_subtitle_retention'):
            self.assertGreaterEqual(native.count(name + '('), 2, name)      # written and called


class OneLine(unittest.TestCase):
    """One send, one line: read from the log, with nothing private in it. The receiver is the made-up one of test_play_on_tv_network."""
    TITLE = 'Quorra Unseen'

    def line(self, handed=None, **more):
        case = sends.ConnectionTests()
        case.setUp()
        self.addCleanup(case.tearDown)
        real, plain = sends.controller.airplay.send_subtitles, sends.patch.object
        def patched(target, name, *args, **kwargs):
            if name == 'send_subtitles':
                kwargs = {'return_value': handed}
            return plain(target, name, *args, **kwargs)
        with tempfile.TemporaryDirectory() as profile, mock.patch.object(sends, 'patch', wraps=sends.patch) as patch:
            patch.object, patch.dict = patched, sends.mock_dict
            out = case.exercise(profile, **more)
        self.assertIs(sends.controller.airplay.send_subtitles, real)
        found = [text for text in out.logs if '"component":"tv"' in text and '"event":"send"' in text]
        self.assertEqual(len(found), 1, found)
        self.assertNotRegex(found[0], r'192\.|127\.|http|file\.mp4|Fixture')
        return json.loads(found[0][found[0].index('{'):])

    def test_it_plays(self):
        said = self.line({'kind': 'own', 'sent': True, 'why': ''}, received=3)
        self.assertEqual({k: said.get(k) for k in ('way', 'outcome', 'reason', 'format', 'sub', 'sub_sent', 'sub_why')},
                         {'way': 'airplay', 'outcome': 'playing', 'reason': '', 'format': 'MP4', 'sub': 'own', 'sub_sent': True, 'sub_why': ''})
        self.assertIsNotNone(said['first_s'])

    def test_it_does_not_and_why(self):
        for more, outcome, reason in (({}, 'failed', 'no_answer'), ({'cancel': 2}, 'aborted', ''), ({'failed': True}, 'failed', 'no_answer')):
            said = self.line({'kind': 'download', 'sent': False, 'why': 'no_file'}, **more)
            self.assertEqual((said['outcome'], said['reason'], said['sub'], said['sub_sent'], said['sub_why'], said.get('first_s')),
                             (outcome, reason, 'download', False, 'no_file', None), more)

    def test_a_start_that_ends_at_once_is_not_called_playing(self):
        said = self.line({'kind': 'own', 'sent': True, 'why': ''}, received=1, failed=True)
        self.assertEqual((said['outcome'], said['reason']), ('failed', 'stopped'))
        self.assertIsNotNone(said['first_s'])      # the picture was there for a moment

    def test_a_crash_writes_one_too(self):
        said = self.line(raise_log=True, received=3)
        self.assertEqual((said['outcome'], said['reason']), ('failed', 'error'))

    def test_only_fixed_words_get_in(self):
        import send_log
        logs = []
        with mock.patch.object(send_log, 'subtitle', return_value=self.TITLE):
            line = send_log.Send(types.SimpleNamespace(LOGINFO=1, log=lambda text, *a: logs.append(text)), 'airplay', 'https://host.example/%s.mkv|Cookie=1' % self.TITLE)
        line.subtitle({'kind': self.TITLE, 'sent': True, 'why': self.TITLE})
        line.end(self.TITLE, self.TITLE)
        line.end('playing')
        self.assertEqual(len(logs), 1)
        self.assertNotRegex(logs[0], 'Quorra|host|Cookie')


sends.mock_dict = sends.patch.dict

if __name__ == '__main__':
    unittest.main()
