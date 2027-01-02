"""Every sentence only Android says is in all six languages (migration/android/words.py). Builds the Android copy of the sources and compares."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import importlib.util
import json
import re
import sys
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/android'), str(shared_files.LIB)]
import android_payload  # noqa: E402
import reimagined_words  # noqa: E402
import words  # noqa: E402

CODES = ('en_gb',) + words.CODES
# Changed by Android, holding a space, and never read by a person: conditions, XML, addresses, built-ins and log lines.
UNREAD = re.compile(r'System\.Platform|<|^String\.|^\^|^===|^upscale measurement|settings values|^refused$|^StartAndroidActivity|^Notification\(|^Kodi Reimagined$')
# Sentences of pages Android does not open: AirPlay and its check, the iPhone's update page, AI Upscale ("Coming soon", switched off).
NOT_ON_ANDROID = ('airplay_flow.py', 'airplay_recover.py', 'upscale_page.py', 'upscale_queue.py', 'updates.py', 'updates_phone_page.py')
ALSO_NOT = ("Only this phone's player connected: the TV never asked",)


def texts(path):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    notes = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    return {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in notes}


APPLE_WORD = re.compile(r'iPhone|iOS|AirPlay|AirDrop|Apple|Safari|Files|Share|Screen Mirroring')


class Words(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.copy = Path(cls.tmp.name) / 'source'
        android_payload.android_copy(ROOT, cls.copy)
        # the lists as the app gets them: the copy's phone_words.py merges Windows' words, Android's and the phone table
        spec = importlib.util.spec_from_file_location('copy_phone_words', cls.copy / 'scripts/phone_words.py')
        merged = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(merged)
        cls.rows, cls.lists = {}, {}
        for code in CODES:
            path = Path(cls.tmp.name) / (code + '.po')
            path.write_text(merged.merged('resource.language.' + code), encoding='utf-8')
            cls.rows[code] = reimagined_words.entries(path)
            cls.lists[code] = {english: translated for _, ctx, english, translated in cls.rows[code] if not ctx}

    def said(self):
        """{sentence: file} of what Android says that the iPhone does not."""
        out = {}
        for folder in android_payload.SHARED:
            for path in shared_files.path(folder).rglob('*.py'):
                if path.name in NOT_ON_ANDROID:
                    continue
                for text in texts(self.copy / shared_files.name_of(path)) - texts(path):
                    out[text] = path.name
        for path in (ROOT / 'migration/android/bootstrap').glob('*.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', '')) in ('t', '_say') and node.args and isinstance(node.args[0], ast.Constant):
                    out[node.args[0].value] = path.name
                if isinstance(node, ast.Assign) and path.name == 'android_tv.py' and isinstance(node.value, ast.Constant) and ' ' in str(node.value.value):
                    out[node.value.value] = path.name
        return {text: name for text, name in out.items() if ' ' in text.strip() and not UNREAD.search(text) and text not in ALSO_NOT and not text.startswith((' \u00b7 ', '/storage/'))}   # a folder, and the end of a row already listed whole

    def test_every_android_sentence_is_in_every_language(self):
        said = self.said()
        self.assertGreater(len(said), 100)
        for code in CODES:
            missing = sorted((name, text) for text, name in said.items() if text not in self.lists[code] or (code != 'en_gb' and not self.lists[code][text]))
            self.assertEqual(missing, [], code)

    def test_filled_in_places_match_and_no_apple_words(self):
        places = re.compile(r'%[0-9.]*[dsf]')
        for row in words.WORDS + words.LATER:
            for translated in row[1:]:
                self.assertEqual(places.findall(translated), places.findall(row[0]), row[0])
                self.assertNotRegex(translated, r'iPhone|AirPlay(?!.*Roku)|Safari|\biOS\b')

    def test_the_phone_table_reads_android_in_every_language(self):
        """The iPhone's own words reach Android with "phone" for "iPhone", once each."""
        import phone_words              # the checkout's, so the iPhone's own list
        for code in CODES:
            twice = lambda rows: {k for k in [(e, c) for _, c, e, _ in rows] if [(e, c) for _, c, e, _ in rows].count(k) > 1}
            path = Path(self.tmp.name) / 'iphone.po'
            path.write_text(phone_words.merged('resource.language.' + code), encoding='utf-8')
            self.assertEqual(sorted(twice(self.rows[code]) - twice(reimagined_words.entries(path))), [], code)
            self.assertEqual([t for e, t in self.lists[code].items() if 'iPhone' in t and 'iPhone' not in e], [], code)
        for english in ('This phone', 'Saving to This phone', 'Download it to This phone as well?', 'Download › Kodi Updates'):
            self.assertTrue(all(self.lists[code].get(english) for code in words.CODES), english)
        self.assertEqual(self.lists['de_de']['Saved to this phone'], 'Auf diesem Telefon gesichert')
        import transfers_page                   # History's second line, with Android's longer word for the phone
        from notifications_skin import text_width
        for code in words.CODES:
            say = self.lists[code]
            with patch.object(transfers_page, 't', lambda english: say.get(english) or english):
                room = transfers_page.SUB_W[0 if transfers_page.phone(None)['act.long'] else 1]
            for word in ('stopped', "couldn't finish"):
                line = say['This phone \u00b7 %s at %d%%'] % (say[word], 100)
                self.assertLessEqual(text_width(line, 35), room - 5, line)
            self.assertLessEqual(text_width(say['This phone'] + ' \u00b7 ' + say['The file is not there any more'], 35), transfers_page.SUB_W[2] - 5, code)
        for code, phone in zip(words.CODES, ('teléfono', 'téléphone', 'Telefon', 'telefono', 'telemóvel')):      # the line of a running download, long and short
            for english in ('This phone', 'Saving to This phone'):
                self.assertIn(phone, self.lists[code][english], code)
                self.assertNotIn('iPhone', self.lists[code][english], code)

    def test_every_word_has_the_same_number_as_on_the_iphone(self):
        rows = json.loads((ROOT / 'scripts/phone_strings.json').read_text(encoding='utf-8'))
        android = json.loads((self.copy / 'scripts/phone_strings.json').read_text(encoding='utf-8'))
        self.assertEqual(len(android), len(rows))
        self.assertEqual([(a[0], b[0]) for a, b in zip(rows, android) if a[0] != b[0] and b[0] and not APPLE_WORD.search(a[0])], [])

    def test_a_row_the_table_already_has_stays_and_comes_once(self):
        """"This iPhone" becomes "This phone", which the table also has as a row of its own (boards 19 and 24): that one stays, wherever it stands."""
        own, theirs = ['This phone', 'a', 'b', 'c', 'd', 'e'], ['This iPhone'] + ['iPhone'] * 5
        for rows in ([own, theirs], [theirs, own]):
            with tempfile.TemporaryDirectory() as folder:
                table = Path(folder) / 'scripts/phone_strings.json'
                table.parent.mkdir()
                table.write_text(json.dumps(rows + [[r[0]] + ['iPhone'] * 5 for r in words.ANEW] + [theirs + ['menu']]), encoding='utf-8')
                words.reword(folder, [('This iPhone', 'This phone')])
                found = [r for r in json.loads(table.read_text(encoding='utf-8')) if r[0] == 'This phone']
                self.assertEqual([r for r in found if len(r) == 6], [own])
                self.assertEqual(json.loads(table.read_text(encoding='utf-8')).index([''] * 6), rows.index(theirs))      # its place stays, so no later number moves
                self.assertEqual([r[6] for r in found if len(r) > 6], ['menu'])      # the same words in another place are another row

    def test_no_translation_names_what_android_does_not_have(self):
        """The English was reworded and four translations went on about AirDrop and AirPlay (found 2026-12-28)."""
        apple = re.compile(r'iPhone|\biOS\b|AirPlay|AirDrop|Apple TV(?!\+)|Safari|Screen Mirroring')
        for code in words.CODES:
            self.assertEqual([(e, said) for e, said in self.lists[code].items() if apple.search(said) and not apple.search(e)], [], code)
        for row in words.ANEW:
            self.assertEqual(len(row), 6)
            self.assertFalse([said for said in row if apple.search(said)])
            self.assertEqual([self.lists[code].get(row[0]) for code in words.CODES], list(row[1:]))

    def test_the_build_looks_for_the_words_in_the_finished_app(self):
        folder = Path(self.tmp.name) / 'app/addons/service.kodi.ios.bootstrap/resources/language'
        for code in CODES:
            (folder / ('resource.language.' + code)).mkdir(parents=True, exist_ok=True)
            shutil.copy(Path(self.tmp.name) / (code + '.po'), folder / ('resource.language.' + code) / 'strings.po')
        app = Path(self.tmp.name) / 'app'
        words.check(app)
        italian = folder / 'resource.language.it_it/strings.po'
        whole = italian.read_text(encoding='utf-8')
        for spoiled in (whole.replace('msgstr %s\n' % words._quote(words.WORDS[0][4]), 'msgstr ""\n'), whole + '\nmsgctxt "#49999"\nmsgid "On the TV"\nmsgstr "Con AirPlay"\n', ''):
            italian.write_text(spoiled, encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'it_it'):
                words.check(app)

    def test_the_table_holds_nothing_unused_and_nothing_twice(self):
        phone = json.loads((self.copy / 'scripts/phone_strings.json').read_text(encoding='utf-8'))
        self.assertEqual(sorted({row[0] for row in words.WORDS} & {row[0] for row in phone}), [])
        english = [row[0] for row in words.WORDS]
        self.assertEqual(len(english), len(set(english)))
        self.assertEqual(sorted(set(english) - set(self.said())), [])


if __name__ == '__main__':
    unittest.main()
