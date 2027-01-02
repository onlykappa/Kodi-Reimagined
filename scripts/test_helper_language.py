"""TMDb Helper follows Kodi's language on the phones too (Mobile lead; plan "The language on phones"): helper_language.py is shared, Windows calls it from its page,
and the phones' service looks at each start and now and then whether Kodi's language changed."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import helper_language as hl


def kodi(language):
    state = {'language': language}
    return types.SimpleNamespace(executeJSONRPC=lambda request: json.dumps({'result': {'value': state['language']}}), log=lambda *a: None, LOGWARNING=2), state


class Follow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / 'seen.json')
        self.given = []

    def tearDown(self):
        self.tmp.cleanup()

    def look(self, xbmc):
        return hl.follow_once(xbmc, self.path, lambda x, target: self.given.append(target) or True)

    def test_a_new_language_reaches_tmdb_helper_once(self):
        xbmc, state = kodi('resource.language.de_de')
        self.assertTrue(self.look(xbmc))
        self.assertFalse(self.look(xbmc))
        self.assertEqual(self.given, ['resource.language.de_de'])

    def test_a_later_change_is_followed_and_back_to_english_too(self):
        xbmc, state = kodi('resource.language.de_de')
        self.look(xbmc)
        state['language'] = 'resource.language.fr_fr'
        self.look(xbmc)
        state['language'] = 'resource.language.en_gb'
        self.look(xbmc)
        self.assertEqual(self.given, ['resource.language.de_de', 'resource.language.fr_fr', 'resource.language.en_gb'])

    def test_english_from_the_start_changes_nothing(self):
        xbmc, state = kodi('resource.language.en_gb')
        self.assertFalse(self.look(xbmc))
        self.assertEqual(self.given, [])
        with open(self.path) as handle:
            self.assertEqual(json.load(handle)['language'], 'resource.language.en_gb')

    def test_a_note_that_cannot_be_written_is_kept_in_memory_so_nothing_is_applied_again(self):
        blocker = Path(self.tmp.name) / 'file'
        blocker.write_text('x')
        self.path = str(blocker / 'seen.json')      # a folder cannot be made under a file: the note cannot be written
        xbmc, state = kodi('resource.language.de_de')
        self.assertTrue(self.look(xbmc))
        self.assertFalse(self.look(xbmc))
        self.assertFalse(self.look(xbmc))
        self.assertEqual(self.given, ['resource.language.de_de'])
        state['language'] = 'resource.language.fr_fr'
        self.assertTrue(self.look(xbmc))
        self.assertEqual(self.given, ['resource.language.de_de', 'resource.language.fr_fr'])

    def test_english_from_the_start_with_no_note_possible_is_not_applied_either(self):
        blocker = Path(self.tmp.name) / 'file'
        blocker.write_text('x')
        self.path = str(blocker / 'seen.json')
        xbmc, state = kodi('resource.language.en_gb')
        self.assertFalse(self.look(xbmc))
        state['language'] = 'resource.language.de_de'
        self.assertTrue(self.look(xbmc))
        self.assertFalse(self.look(xbmc))
        self.assertEqual(self.given, ['resource.language.de_de'])

    def test_a_failed_change_is_tried_again_at_the_next_look(self):
        xbmc, state = kodi('resource.language.es_es')
        self.assertFalse(hl.follow_once(xbmc, self.path, lambda x, target: False))
        self.assertTrue(self.look(xbmc))

    def test_no_answer_from_kodi_changes_nothing_and_writes_nothing(self):
        """German, then a failed question (error, empty value), then German again: TMDb Helper is given German once, never English in between (Mobile lead)."""
        replies = iter([json.dumps({'result': {'value': 'resource.language.de_de'}}), 'not json', json.dumps({'error': {'code': -1}}),
                        json.dumps({'result': {'value': ''}}), json.dumps({'result': {'value': 'resource.language.de_de'}})])
        xbmc = types.SimpleNamespace(executeJSONRPC=lambda request: next(replies), log=lambda *a: None, LOGWARNING=2)
        self.assertTrue(self.look(xbmc))
        for _ in range(3):
            self.assertFalse(self.look(xbmc))
        self.assertFalse(self.look(xbmc))
        self.assertEqual(self.given, ['resource.language.de_de'])
        with open(self.path) as handle:
            self.assertEqual(json.load(handle)['language'], 'resource.language.de_de')

    def test_no_answer_on_the_very_first_look_writes_no_file(self):
        xbmc = types.SimpleNamespace(executeJSONRPC=lambda request: 'not json', log=lambda *a: None, LOGWARNING=2)
        self.assertFalse(self.look(xbmc))
        self.assertFalse(Path(self.path).exists())
        self.assertEqual(self.given, [])

    def test_watch_looks_until_kodi_closes(self):
        xbmc, state = kodi('resource.language.it_it')
        waits = []
        monitor = types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=lambda s: waits.append(s) or len(waits) >= 2)
        hl.watch(xbmc, monitor, self.path, 7, lambda x, target: self.given.append(target) or True)
        self.assertEqual((self.given, waits), (['resource.language.it_it'], [7, 7]))

    def test_the_numbers_are_those_windows_had(self):
        self.assertEqual(hl.HELPER_LANGUAGE['resource.language.de_de'], 11)
        import reimagined_language as windows
        self.assertIs(windows.forget_genres, hl.forget_genres)
        self.assertEqual(windows.STAMP, hl.STAMP)

    def test_the_phones_service_starts_the_look_off_windows(self):
        text = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertIn('threading.Thread(target=helper_language.watch,args=(xbmc,monitor),daemon=True).start()', text)
        self.assertLess(text.index("if os.name!='nt':   # inside an outside add-on"), text.index('helper_language.watch'))


if __name__ == '__main__':
    unittest.main()
