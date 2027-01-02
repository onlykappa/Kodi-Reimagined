"""The Library tab for running conversions says "Working" in the sense of busy (t('Working', 'busy')), apart from a link that works (Mobile lead, from the Android chat).

German needs two words: "Arbeitet" for a conversion, "Funktioniert" for a link. The link pages keep the plain t('Working').
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import sys
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
LANGS = ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language'
sys.path.insert(0, str(shared_files.LIB))
import reimagined_words as words


class WorkingBusy(unittest.TestCase):
    def test_the_library_tab_asks_for_the_busy_meaning(self):
        text = Path(shared_files.find('library_page')).read_text(encoding='utf-8')
        self.assertIn("t('Working', 'busy')", text)
        self.assertNotIn("t('Working')", text)

    def test_every_language_has_the_busy_word_under_its_own_number(self):
        for folder in sorted(LANGS.iterdir()):
            found = [(n, e, tr) for n, ctx, e, tr in words.entries(folder / 'strings.po') if (e, ctx) == ('Working', 'busy')]
            self.assertEqual(len(found), 1, folder.name)
            self.assertEqual(found[0][0], 36500)
            if folder.name != 'resource.language.en_gb':
                self.assertTrue(found[0][2], folder.name)

    def test_the_plain_word_is_still_there_for_the_links(self):
        for folder in sorted(LANGS.iterdir()):
            self.assertEqual(len([1 for n, ctx, e, tr in words.entries(folder / 'strings.po') if (e, ctx) == ('Working', '')]), 1, folder.name)

    def test_the_link_word_means_works_and_the_busy_word_means_busy(self):
        want = {'de_de': ('Funktioniert', 'Arbeitet'), 'es_es': ('Funciona', 'Trabajando'), 'fr_fr': ('Fonctionne', 'En cours'),
                'it_it': ('Funziona', 'In corso'), 'pt_pt': ('Funciona', 'A trabalhar')}
        for code, (link, busy) in want.items():
            rows = words.entries(LANGS / ('resource.language.%s' % code) / 'strings.po')
            got = {ctx: tr for n, ctx, e, tr in rows if e == 'Working'}
            self.assertEqual((got[''], got['busy']), (link, busy), code)

    def test_the_windows_library_page_asks_for_the_busy_word(self):
        sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
        import status
        text = status.summary()
        self.assertIn('$ADDON[service.kodi.windows.bootstrap 36500]', text)

    def test_no_number_is_used_twice_by_it(self):
        for folder in sorted(LANGS.iterdir()):
            numbers = [n for n, *_ in words.entries(folder / 'strings.po')]
            self.assertEqual(numbers.count(36500), 1, folder.name)


if __name__ == '__main__':
    unittest.main()
