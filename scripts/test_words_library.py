"""The Library page and the Search page's pills in every language (1.3): a condition compares an id, never the words shown."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from html import unescape
from pathlib import Path
import re
import sys
import unittest
import xml.etree.ElementTree as ET
import shared_files

ROOT = Path(__file__).resolve().parents[1]
for part in ('migration/windows/ui', 'migration/bundled-bootstrap/resources/lib'):
    sys.path.insert(0, str(shared_files.path(part)))
import hubs
import notifications_skin
import portrait
import reimagined_words as words
import reimagined_wordsui as wordsui

WORDS = {code: {number: text or source for number, _, source, text in words.entries(wordsui.LANGUAGE_DIR / code / 'strings.po')} for code in words.NATIVE}
ADDON = re.compile(r'\$ADDON\[%s (\d+)\]' % re.escape(wordsui.ADDON))


def shown(text, code):
    return ADDON.sub(lambda m: WORDS[code][int(m[1])], unescape(text))


class LibraryPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original = '<window type="window" id="1103"><defaultcontrol always="true">1</defaultcontrol><controls></controls></window>'
        cls.page = wordsui.translate_page(hubs.library_xml(portrait.library_window(original)))
        cls.root = ET.fromstring(cls.page)

    def test_no_condition_reads_a_shown_word(self):
        for text in re.findall(r'<visible>([^<]*)</visible>', self.page):
            self.assertNotIn('ListItem.Label', text)

    def test_every_row_has_its_picture_name_and_second_line_by_its_id(self):
        items = {i.find('property').text: i for i in self.root.iter('item')}
        self.assertEqual(sorted(items), sorted(hubs.HUB_ID.values()))
        for label, (_colour, name, sub) in hubs.ROW_LOOK.items():
            mine = [c for c in self.root.iter('control') if c.findtext('visible') == 'String.IsEqual(ListItem.Property(hub),%s)' % hubs.HUB_ID[label]]
            self.assertEqual(len(mine), 12, label)                                                # colour, name, second line; plain and focused; both lists
            self.assertEqual([c.findtext('label') for c in mine if c.get('type') == 'label'], [wordsui.X(name), wordsui.X(sub)] * 4)

    def test_nothing_on_the_page_stays_english(self):
        left = [c.findtext('label') for c in list(self.root.iter('control')) + list(self.root.iter('item')) if re.search('[A-Za-z]{2}', ADDON.sub('', re.sub(r'\$(INFO|VAR)\[.*\]', '', c.findtext('label') or '')))]
        self.assertEqual([x for x in left if x != 'TV'], [])

    def test_the_words_fit_in_every_language(self):
        for control in self.root.iter('control'):
            text, size = control.findtext('label') or '', {'wd_s_row': 28, 'wd_s_sub': 18, 'wd_s_cap': 15, 'wd_s_title': 56, 'p_tab': 27}.get(control.findtext('font'))
            if size and text.startswith('$ADDON'):
                for code in words.NATIVE:
                    self.assertLessEqual(notifications_skin.text_width(shown(text, code), size, control.findtext('font') != 'wd_s_sub'), int(control.findtext('width')), (shown(text, code), code))

    def test_the_search_pills_fit_their_word_in_every_language(self):
        for word, least in (('All', 76), ('Movies', 114), ('TV Shows', 128)):
            pill = max(least, wordsui.widest(word, 20) + 40)
            for code in words.NATIVE:
                self.assertLessEqual(notifications_skin.text_width(shown(wordsui.X(word), code), 20, True) + 24, pill, (word, code))

class GenrePages(unittest.TestCase):
    def test_the_page_a_genre_tile_opens_is_headed_in_the_chosen_language(self):
        page = hubs.search_xml(portrait.search_window('<window type="window" id="1105"><controls></controls></window>'))
        titles = [t.text for t in ET.fromstring(page).iter('onclick') if (t.text or '').startswith('SetProperty(Portrait.Title,')]
        self.assertGreater(len(titles), 14)
        for title in titles:
            self.assertRegex(title, r'^SetProperty\(Portrait\.Title,\$ADDON\[%s \d+\],home\)$' % re.escape(wordsui.ADDON))
            for code in words.NATIVE:
                self.assertNotRegex(shown(title, code)[len('SetProperty(Portrait.Title,'):-len(',home)')], r'[,()"]', code)      # any of these would cut the click short


if __name__ == '__main__':
    unittest.main()
