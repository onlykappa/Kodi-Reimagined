"""Every language is seen and named rightly in the subtitle menu, the services and the matcher (Sir, 2026-12-30: "subtitle options for english and other languages")."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.BOOT), str(shared_files.LIB)]
import audio_language as al  # noqa: E402
import auto_subtitles as auto  # noqa: E402
import subtitle_match as sm  # noqa: E402
import subtitle_sources as ss  # noqa: E402
import track_menu as tm  # noqa: E402

KODI = 'Portuguese (Brazil)'      # the name in Kodi's own list


def os_body(code):
    return json.dumps({'data': [{'attributes': {'language': code, 'files': [{'file_id': 1}]}}]})


def subdl_body(**said):
    return json.dumps({'subtitles': [dict({'url': '/a.zip'}, **said)]})


def free_body(*codes):
    return json.dumps({'subtitles': [{'url': 'https://subs5.strem.io/%s' % c, 'lang': c} for c in codes]})


class Codes(unittest.TestCase):
    def test_codes_and_names_of_every_kind(self):
        for value, code in (('ukr', 'uk'), ('Vietnamese', 'vi'), ('tha', 'th'), ('ind', 'id'), ('per', 'fa'), ('fas', 'fa'), ('hrv', 'hr'), ('slo', 'sk'), ('en-US', 'en'),
                            ('en_GB', 'en'), ('Farsi/Persian', 'fa'), ('eng', 'en'), ('nob', 'no'), ('und', ''), ('', ''), ('web', ''), ('Greek, Modern', 'el')):
            self.assertEqual(sm.language(value), code, value)

    def test_brazil_and_taiwan_are_their_own(self):
        for value in ('pt-BR', 'pob', 'pb', 'BR_PT', KODI, 'Brazillian Portuguese'):
            self.assertEqual(sm.language(value), 'pb', value)
        self.assertEqual((sm.language('pt-PT'), sm.language('por')), ('pt', 'pt'))
        self.assertNotEqual(sm.language('zh-Hant'), sm.language('zh-Hans'))
        self.assertEqual({sm.base(v) for v in ('pt-BR', 'por')}, {'pt'})

    def test_hindi_and_hearing_impaired_are_told_apart(self):
        self.assertEqual(sm._file_language('Movie.hi.srt'), 'hi')
        self.assertEqual(sm._file_language('Movie.en.hi.srt'), 'en')
        self.assertEqual(sm._file_language('Show.S01E01.WEB.HI.srt'), '')
        self.assertFalse(sm.assess({'filename': 'show.s01e01.hi.srt', 'language': 'en'}, {'language': 'en'})['rejected'])

    def test_a_word_of_the_title_is_no_language(self):
        self.assertEqual(sm._file_language('What.It.Is.srt'), '')
        self.assertEqual(sm._file_language('Film.uk.srt'), 'uk')


class Services(unittest.TestCase):
    def test_what_a_service_says_is_understood(self):
        self.assertTrue(ss.os_parse(os_body('spa'), 'es'))
        self.assertTrue(ss.subdl_parse(subdl_body(lang='japanese'), 'ja'))
        self.assertTrue(ss.subdl_parse(subdl_body(lang='german'), 'de'))      # its first letters are 'ge'
        self.assertFalse(ss.subdl_parse(subdl_body(lang='estonian'), 'es'))
        self.assertFalse(ss.os_parse(os_body('spl'), 'es'))

    def test_brazil_is_asked_for_and_comes_first(self):
        self.assertIn('BR_PT', ss.subdl_url('k', 'pb', 'A Film'))
        self.assertIn('pt-br', ss.os_url('pb', 'A Film'))
        found = ss.free_parse(free_body('por', 'pob', 'eng'), 'pb')
        self.assertEqual([r['language'] for r in found], ['pb', 'pt'])
        self.assertEqual([r['language'] for r in ss.free_parse(free_body('pob', 'por'), 'pt')], ['pt', 'pb'])
        exact, near = [sm.assess({'language': c}, {'language': 'pb'}) for c in ('pb', 'pt')]
        self.assertEqual((exact['rejected'], near['rejected']), (False, False))
        self.assertGreater(exact['score'], near['score'])


class Menu(unittest.TestCase):
    def rows(self, *streams):
        return [r['label'] for r in tm.subtitle_rows([dict({'name': ''}, index=n, **s) for n, s in enumerate(streams)], None, False, {'language': 'en', 'duration': 5400})[1:]]

    def test_every_language_of_the_file_has_its_row_with_a_name(self):
        self.assertEqual(sorted(self.rows({'language': 'eng'}, {'language': 'ukr'}, {'language': 'vie'}, {'language': 'por'}, {'language': 'pob'})),
                         ['English', 'Portuguese', 'Portuguese (BR)', 'Ukrainian', 'Vietnamese'])
        self.assertEqual(sorted(self.rows({'language': 'eng'}, {'language': 'xho'})), ['English', 'XHO'])      # not in our table: shown by its code, not hidden

    def test_other_languages_stay_in_an_app_that_is_not_english(self):
        with patch.object(sm, 't', side_effect=lambda text: 'Andere Sprache' if text == 'Different language' else text):
            self.assertEqual(sorted(self.rows({'language': 'eng'}, {'language': 'spa'})), ['English', 'Spanish'])


class Playing(unittest.TestCase):
    def test_brazilian_counts_as_portuguese_for_sound_and_for_what_is_there(self):
        self.assertEqual(al.wanted('default', 'resource.language.pt_br'), 'pt')
        self.assertTrue(auto.usable({'language': 'pob', 'name': ''}, 'pt'))
        self.assertTrue(auto.needed([], KODI, 'eng', False)[0])
        streams = [{'index': 0, 'language': 'pt-BR', 'name': 'Commentary'}, {'index': 1, 'language': 'pt-BR', 'name': ''}]
        self.assertEqual(al.better_audio(streams, 0, 'pt'), 1)


if __name__ == '__main__':
    unittest.main()
