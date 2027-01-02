import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(shared_files.LIB))
import phone_words  # noqa: E402
import reimagined_words as words  # noqa: E402


class PhoneWords(unittest.TestCase):
    def test_the_six_languages_go_to_the_phone_and_its_settings_labels_keep_their_numbers(self):
        own = {n: e for n, _, e, _ in words.entries(phone_words.PHONE)}
        with tempfile.TemporaryDirectory() as addon:
            phone_words.install(addon)
            files = sorted(Path(addon).glob('resources/language/*/strings.po'))
            self.assertEqual(len(files), 6)
            for path in files:
                rows = words.entries(path)
                numbers = [n for n, _, _, _ in rows]
                self.assertEqual(len(numbers), len(set(numbers)), path.parent.name)
                by = {n: e for n, _, e, _ in rows}
                self.assertEqual({n: by[n] for n in own}, own)
                windows = {(e, c) for _, c, e, _ in words.entries(phone_words.WINDOWS / path.parent.name / 'strings.po')}
                self.assertTrue(windows <= {(e, c) for _, c, e, _ in rows})

    def test_a_number_never_changes_its_meaning(self):
        """After an update Kodi still shows the pages it read, with the old build's numbers (Sir's iPhone, build 1388: every phone word was three rows off)."""
        given = {n: (english, ctx) for n, english, ctx in json.loads(phone_words.NUMBERS.read_text(encoding='utf-8'))}
        now = phone_words.numbers()
        self.assertGreater(len(given), 350)
        self.assertEqual({n: (word, now.get(n)) for n, word in given.items() if now.get(n) != word}, {},
                         'a row of phone_strings.json was moved, changed or taken out: put it back in its place and add the new one at the end')
        self.assertEqual(sorted(set(now) - set(given)), [], 'new numbers: run python scripts/phone_words.py')

    def test_a_row_at_the_top_is_found_and_one_at_the_end_is_not_a_fault(self):
        rows = json.loads(phone_words.EXTRA.read_text(encoding='utf-8'))
        given = {n: (english, ctx) for n, english, ctx in json.loads(phone_words.NUMBERS.read_text(encoding='utf-8'))}
        new = ['A word only this test has'] * 6
        with tempfile.TemporaryDirectory() as temp:
            table = Path(temp) / 'phone_strings.json'
            with mock.patch.object(phone_words, 'EXTRA', table):
                for changed, moved in (([new] + rows, True), (rows + [new], False)):
                    table.write_text(json.dumps(changed), encoding='utf-8')
                    now = phone_words.numbers()
                    self.assertEqual(any(now.get(n) != word for n, word in given.items()), moved)
                self.assertEqual(now[phone_words.EXTRA_ID + len(rows)], (new[0], ''))

    def test_a_word_windows_gets_later_keeps_the_phones_number(self):
        number, english = next((n, e) for n, e, ctx in json.loads(phone_words.NUMBERS.read_text(encoding='utf-8')) if n >= phone_words.EXTRA_ID and not ctx)
        with tempfile.TemporaryDirectory() as temp:
            lists = Path(temp) / 'language'
            shutil.copytree(phone_words.WINDOWS, lists)
            with open(lists / 'resource.language.en_gb/strings.po', 'a', encoding='utf-8') as handle:
                handle.write('\nmsgctxt "#39900"\nmsgid %s\nmsgstr ""\n' % phone_words._quote(english))
            with mock.patch.object(phone_words, 'WINDOWS', lists):
                self.assertEqual(phone_words.numbers()[number], (english, ''))

    def test_a_missing_language_stops_the_packing(self):
        with tempfile.TemporaryDirectory() as temp:
            lists, addon = Path(temp) / 'language', Path(temp) / 'addon'
            shutil.copytree(phone_words.WINDOWS, lists)
            with mock.patch.object(phone_words, 'WINDOWS', lists):
                phone_words.install(addon)
                for code in ('en_gb', 'pt_pt'):
                    shutil.rmtree(lists / ('resource.language.' + code))
                    with self.assertRaisesRegex(FileNotFoundError, code):
                        phone_words.install(Path(temp) / ('addon-' + code))
                    self.assertFalse((Path(temp) / ('addon-' + code)).exists())

    def test_a_phone_reads_its_own_add_on(self):
        self.assertIn(words.ADDON, ('service.kodi.windows.bootstrap', 'service.kodi.ios.bootstrap'))
        source = (shared_files.LIB / 'reimagined_words.py').read_text(encoding='utf-8')
        self.assertNotIn("os.name != 'nt'", source)


if __name__ == '__main__':
    unittest.main()
