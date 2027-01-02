"""Second reading of the subtitle repairs (2026-12-30): what the app does by itself is no choice of the viewer, a forced file found out late is not the dialogue,
a release is proven only with its title, and Brazilian or Taiwanese is not answered with Portugal's or mainland Chinese."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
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
import subtitle_memory as memory  # noqa: E402
import subtitle_sources as ss  # noqa: E402
import tracks  # noqa: E402
import tv_subtitle as tv  # noqa: E402
from test_subtitle_same_video import srt  # noqa: E402

KEY = 'film|alpha|2020'


def label(**said):
    return lambda name: said.get(name.split('.')[-1], '')


class Whose(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name

    def file(self, name):
        path = os.path.join(self.root, name)
        Path(path).write_bytes(srt())
        return path

    def test_the_app_switching_on_does_not_undo_an_off(self):
        for by_app, still_off in ((True, True), (False, False)):
            memory.set_off(self.root, KEY, True)
            p = al.Playback(self.root, lambda *a: None, None, None, lambda text: None, None, None, by_app=lambda: by_app)
            p.choice, p.seen = KEY, {'audio': 0, 'subtitle': (False, None)}
            for _ in range(2):
                p._watch(1, {'currentaudiostream': {'index': 0}, 'subtitleenabled': True, 'currentsubtitle': {'index': 0}, 'subtitles': [{'index': 0, 'language': 'en'}]})
            self.assertEqual(memory.is_off(self.root, KEY), still_off)

    def test_what_was_fetched_unasked_never_replaces_the_viewers(self):
        mine, other = self.file('1.en.srt'), self.file('2.en.srt')
        memory.remember(self.root, KEY, mine)
        memory.remember(self.root, KEY, other, unasked=True)
        self.assertEqual(memory.recall(self.root, KEY)['path'], mine)
        memory.forget(self.root, KEY)
        self.assertIsNone(memory.recall(self.root, KEY))

    def test_alone_it_comes_back(self):
        other = self.file('2.en.srt')
        memory.remember(self.root, KEY, other, unasked=True)
        self.assertEqual(memory.recall(self.root, KEY)['path'], other)      # the film opened again within six hours is not searched again

    def test_the_viewers_outlive_the_unasked_ones(self):
        mine = self.file('1.en.srt')
        memory.remember(self.root, KEY, mine, now=lambda: 1)
        for n in range(memory.KEEP + 3):
            memory.remember(self.root, 'film|%d|2020' % n, self.file('x%d.srt' % n), now=lambda: 10 + n, unasked=True)
        self.assertEqual(memory.recall(self.root, KEY)['path'], mine)

    def test_everyday_titles_do_not_share_an_off(self):
        def key(title, path):
            return memory.choice_key(label(Title=title), path)
        self.assertNotEqual(key('Video', '/films/Alien/video.mp4'), key('Video', '/films/Heat/video.mp4'))
        self.assertEqual(key('1917', '/a/x.mp4'), key('1917', '/b/y.mp4'))      # a title of numbers is one


class Unasked(unittest.TestCase):
    def test_the_automatic_flow_says_that_nobody_asked(self):
        seen = []

        class Menu:
            item = played = fetch_result = None

            def search(self):
                return [{'source': 'x', 'id': '1', 'language': 'en', 'releases': ['A']}]

            def video(self):
                return {'duration': 5600, 'language': 'en'}

            def fetch_result(self, result):
                return 'a.srt', srt()

            def apply(self, result, got=None, path=None, unasked=False):
                seen.append(unasked)

        class Kodi:
            NOTIFICATION_INFO = ''

            def __getattr__(self, name):
                return lambda *a, **k: self

            def getPlayingFile(self):
                return 'x'
        self.assertTrue(tracks.auto_flow(Menu, Kodi(), Kodi(), lambda m: None, 'en', 'English'))
        self.assertEqual(seen, [True])


class Proof(unittest.TestCase):
    def test_a_file_that_turns_out_forced_is_passed_over(self):
        found = [{'source': 'x', 'id': n, 'language': 'en', 'releases': ['Film']} for n in '12']
        fetch = lambda r: ('Film.forced.en.srt' if r['id'] == '1' else 'Film.en.srt', srt())
        video = {'language': 'en', 'duration': 5600}
        self.assertEqual(sm.choose_download([dict(r) for r in found], fetch, video, dialogue=True)[0]['id'], '2')
        with self.assertRaises(sm.Mismatch):
            sm.choose_download(found[:1], fetch, video, dialogue=True)
        self.assertEqual(sm.choose_download(found[:1], fetch, video)[0]['id'], '1')      # chosen in the list by the viewer

    def test_the_same_group_is_no_proof_without_the_title(self):
        self.assertFalse(sm.same_release(['Heat.1995.BluRay-GRP.srt'], 'Casino.1995.BluRay-GRP.mkv'))
        self.assertTrue(sm.same_release(['Casino 1995 720p BluRay-GRP'], 'Casino.1995.1080p.BluRay-GRP.mkv'))
        self.assertTrue(sm.same_release(['The.Show.S01E01.720p.WEB-GRP'], 'The.Show.S01E01.1080p.WEB-GRP.mkv'))


class Country(unittest.TestCase):
    def test_another_country_does_not_answer(self):
        for track, wanted, search in (({'language': 'pt-PT'}, 'pt-BR', True), ({'language': 'zh-CN'}, 'zh-TW', True), ({'language': 'chi', 'name': 'Chinese (Simplified)'}, 'zh-TW', True),
                                      ({'language': 'por'}, 'pt-BR', False), ({'language': 'por', 'name': 'Portuguese (Brazil)'}, 'pt-BR', False), ({'language': 'pt-BR'}, 'pt', False)):
            self.assertEqual(auto.needed([track], wanted, 'en', True)[0], search, (track, wanted))

    def test_a_download_is_of_the_asked_country_and_the_list_has_both(self):
        body = '{"status":true,"subtitles":[{"url":"/1","lang":"PT","release_name":"A"},{"url":"/2","lang":"BR_PT","release_name":"B"}]}'
        found = ss.subdl_parse(body, 'pb')
        self.assertEqual([r['id'] for r in found], ['/1', '/2'])
        self.assertEqual([r['id'] for r in sm.whole(found)], ['/2'])
        self.assertEqual([r['id'] for r in sm.whole(ss.subdl_parse(body, 'pt'))], ['/1'])
        self.assertEqual([r['id'] for r in sm.whole(found[:1])], ['/1'])      # better than none; the log says so

    def test_the_tv_gets_the_country_on_screen(self):
        files = [('Film.pt-BR.srt', 1), ('Film.pt-PT.srt', 2)]
        self.assertEqual(tv.find('', 'pt-BR', files, 'Film.mkv'), 'Film.pt-BR.srt')
        self.assertIsNone(tv.find('', 'pt-BR', files[1:], 'Film.mkv'))
        self.assertEqual(tv.find('', 'zh-TW', [('Film.zh-CN.srt', 1), ('Film.zh-TW.srt', 1)], 'Film.mkv'), 'Film.zh-TW.srt')
        self.assertEqual(tv.find('', 'pt', files[1:], 'Film.mkv'), 'Film.pt-PT.srt')
        self.assertIsNone(tv.find('', 'pt', files, 'Film.mkv'))      # Kodi did not say which: no guess
        self.assertEqual(tv.find('77', 'pt-BR', [('77.pb.srt', 1)], 'Film.mkv'), '77.pb.srt')


if __name__ == '__main__':
    unittest.main()
