"""Forced (signs and foreign lines only) and hard-of-hearing subtitles keep their mark from the service to the list, and a forced one is never put on as if it were
the whole dialogue (Sir, 2026-12-30: "subtitles gotta match up properly")."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.BOOT), str(shared_files.LIB)]
import auto_subtitles as auto  # noqa: E402
import subtitle_match as sm  # noqa: E402
import subtitle_sources as ss  # noqa: E402
import test_subtitle_hold as hold  # noqa: E402
import track_menu as tm  # noqa: E402
from test_subtitle_same_video import srt  # noqa: E402

VIDEO = {'duration': 5600, 'language': 'en'}
FORCED = srt(3000, 700)


def result(ident, name, **k):
    return dict({'source': 'free', 'id': ident, 'releases': [name], 'language': 'en', 'impaired': False}, **k)


class Marks(unittest.TestCase):
    def test_the_free_service_says_it_in_the_name_only(self):
        def kinds(name):
            body = json.dumps({'subtitles': [{'lang': 'eng', 'url': 'https://x.strem.io/a.srt', 'subtitleFileName': name}]})
            found = ss.free_parse(body, 'en')[0]
            return found['impaired'], found['forced']
        self.assertEqual(kinds('Film.English.SDH.srt'), (True, False))
        self.assertEqual(kinds('Film.WEB.HI.srt'), (True, False))
        self.assertEqual(kinds('Film.English.Forced.srt'), (False, True))
        self.assertEqual(kinds('Film.English.Signs.and.Songs.srt'), (False, True))
        self.assertEqual(kinds('Say.Hi.Again.srt'), (False, False))

    def test_the_other_two_say_it_in_a_field_or_the_name(self):
        def os_kind(**k):
            return ss.os_parse(json.dumps({'data': [{'attributes': dict({'language': 'en', 'files': [{'file_id': 1}]}, **k)}]}), 'en')[0]['forced']
        self.assertEqual((os_kind(foreign_parts_only=True), os_kind(release='Film.Forced'), os_kind()), (True, True, False))
        found = ss.subdl_parse(json.dumps({'subtitles': [{'url': '/1', 'lang': 'EN', 'release_name': 'Film.FORCED.1080p'}, {'url': '/2', 'lang': 'EN', 'release_name': 'Film.SDH'}]}), 'en')
        self.assertEqual([(r['forced'], r['impaired']) for r in found], [(True, False), (False, True)])

    def test_a_word_of_the_title_is_no_mark(self):
        for name in ('Forced.March.2013.1080p.WEB.srt', 'The.Forced.Show.S01E02.720p.srt', 'CC.The.Story.2001.srt'):
            self.assertEqual((sm.forced({'releases': [name]}), sm.impaired({'releases': [name]})), (False, False), name)
        self.assertTrue(sm.forced({'releases': ['Forced.March.2013.1080p.Forced.srt']}))

    def test_the_list_shows_it(self):
        rows = tm.result_rows([result('1', 'A', forced=True), result('2', 'B', impaired=True), result('3', 'C')])
        self.assertEqual([r['tag'] for r in rows], ['FORCED', 'SDH', ''])


class Whole(unittest.TestCase):
    def test_a_forced_track_is_not_the_dialogue(self):
        for track in ({'forced': True, 'name': 'English'}, {'name': 'Signs & Songs'}, {'filename': 'x.en.forced.srt', 'name': ''}, {'isforced': True}):
            self.assertFalse(auto.usable(dict({'language': 'en'}, **track), 'en'), track)
        streams = [{'index': 0, 'language': 'en', 'name': 'Signs & Songs'}, {'index': 1, 'language': 'en', 'name': ''}]
        self.assertEqual(sm.preferred(streams, None, True, VIDEO), 1)
        self.assertEqual(sm.preferred(streams[:1], 0, True, VIDEO), 0)      # with nothing else it stays

    def test_the_button_never_puts_a_forced_one_on_but_the_list_may(self):
        rows = [result('1', 'A.Forced', forced=True), result('2', 'B')]
        for found, picked, wanted in ((rows, None, ['2']), (rows[:1], None, []), (rows, rows[0], ['1'])):
            with tempfile.TemporaryDirectory() as folder:
                def scenario(menu):
                    applied = []
                    menu.apply = lambda r, got=None, path=None: applied.append(r['id'])
                    menu.search = lambda: [dict(r) for r in found]
                    menu.fetch_result = lambda r: ('a.srt', FORCED if r['id'] == '1' else srt())
                    with patch.object(menu, 'check_by_speech'):
                        menu.download_and_apply(dict(picked) if picked else None)
                    self.assertEqual(applied, wanted)
                hold.drive(scenario, hold.Fake(folder))


if __name__ == '__main__':
    unittest.main()
