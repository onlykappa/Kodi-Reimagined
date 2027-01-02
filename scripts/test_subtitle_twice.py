"""No subtitle is offered twice (Sir, 2026-12-30: "just no duplicates"). The same release from two services, or twice from one, is one row; the others stay behind it
and are tried when the first cannot be read or does not fit."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.BOOT), str(shared_files.LIB)]
import subtitle_match as sm  # noqa: E402
import subtitle_sources as ss  # noqa: E402
from test_subtitle_same_video import srt  # noqa: E402

VIDEO = {'duration': 5600, 'language': 'en'}


def result(source, ident, *releases, impaired=False):
    return {'source': source, 'id': ident, 'releases': list(releases), 'language': 'en', 'impaired': impaired}


class List(unittest.TestCase):
    def ids(self, *results):
        return [r['id'] for r in sm.distinct(list(results))]

    def test_one_release_is_one_row(self):
        self.assertEqual(self.ids(result('subdl', '1', 'A.Film.2000.1080p.WEB-GRP'), result('opensubtitles', '2', 'A Film 2000 1080p WEB GRP.srt'),
                                  result('opensubtitles', '3', 'A.Film.2000.2160p.WEB-GRP')), ['1', '3'])
        self.assertEqual(self.ids(result('free', '1', 'x'), result('free', '1', 'y')), ['1'])

    def test_what_differs_or_says_nothing_stays(self):
        self.assertEqual(self.ids(result('a', '1', 'A.Film'), result('a', '2', 'A.Film', impaired=True)), ['1', '2'])
        self.assertEqual(self.ids(result('a', '1'), result('a', '2'), result('b', '1')), ['1', '2', '1'])
        self.assertEqual(self.ids(result('a', '1', 'A.Film'), dict(result('a', '2', 'A.Film'), language='es')), ['1', '2'])

    def test_every_service_goes_through_it(self):
        def parsed(name):
            return lambda *a, **k: [result(name, name, 'A.Film.2000-GRP')]
        with patch.object(ss, 'subdl_parse', parsed('subdl')), patch.object(ss, 'os_parse', parsed('opensubtitles')):
            found = ss.find(lambda url, headers: b'', {'subdl': 'a', 'opensubtitles': 'b'}, 'en', 'A Film', 2000)
        self.assertEqual(len(found), 1)
        self.assertEqual([r['source'] for r in found[0]['also']], ['opensubtitles'])


class Choice(unittest.TestCase):
    def test_the_same_one_elsewhere_is_tried_when_the_first_fails(self):
        rows = sm.distinct([result('subdl', '1', 'A.Film-GRP'), result('opensubtitles', '2', 'A.Film-GRP')])

        def fetch(r):
            if r['source'] == 'subdl':
                raise OSError('gone')
            return 'A.Film.en.srt', srt()
        self.assertEqual(sm.choose_download(rows, fetch, VIDEO)[0]['id'], '2')

    def test_two_records_without_a_number_are_not_mixed_up(self):
        first, second = [dict(result('x', None, name)) for name in ('one', 'two')]
        chosen, _, _ = sm.choose_download([first, second], lambda r: ('a.srt', srt(300) if r['releases'] == ['one'] else srt()), VIDEO)
        self.assertIs(chosen, second)
        self.assertEqual((first['match_rejected'], second['match_rejected']), (True, False))

    def test_equal_text_has_one_mark(self):
        renumbered = srt().replace(b'\n', b'\r\n')
        self.assertEqual(sm.fingerprint(srt(), 'a.srt'), sm.fingerprint(renumbered, 'b.srt'))
        self.assertNotEqual(sm.fingerprint(srt(), 'a.srt'), sm.fingerprint(srt(step=61), 'a.srt'))
        self.assertEqual(sm.fingerprint(b'', 'a.srt'), '')

    def test_two_names_for_one_text_become_one_row_once_both_were_read(self):
        rows = [result('a', '1', 'one'), result('a', '2', 'two'), result('a', '3', 'three')]
        sm.choose_download(rows, lambda r: ('a.srt', srt(2600) if r['id'] != '3' else srt()), VIDEO)
        self.assertEqual([r['id'] for r in sm.distinct(rows)], ['1', '3'])


if __name__ == '__main__':
    unittest.main()
