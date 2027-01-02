import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from html import unescape
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(shared_files.LIB)]
import page_words  # noqa: E402
import phone_words  # noqa: E402
import reimagined_words as words  # noqa: E402
import test_portrait  # noqa: E402

# the same in every language (names, units), or written to the log only
SAME = {'Kodi', 'Kodi iOS Reimagined', 'MediaFusion', 'REPORTED', 'min', '[COLOR', 'PLAYING at %.0f s', 'Q%s %s', 'Real-Debrid %s %s: %s (%s)',
        'Drive sign-in refresh: HTTP %s, trying again in a few minutes', 'Drive copy native: %.1f MB piece in %.1f s (deadline %.0f s); confirmed %.1f%%',
        'Drive copy: %.1f MB read in %.1f s (%.2f MB/s from the source), sent in %.1f s (%.2f MB/s to Google Drive), %.1f%% done',
        'Drive copy native: Drive kept %.1f MB more from an earlier piece', 'Kodi iOS Drive upload',
        'introdb.app', 'simkl.com', 'This product uses the TMDB API but is not endorsed or certified by TMDB.',      # Credits: two addresses, and the sentence TMDB prescribes word for word
        "Premiumize \u00b7 couldn't finish at"}      # transfers_page.CLOUD: drawn only when the row's own line is the English one; the other languages have theirs in phone_strings.json
PATHS = re.compile(r'://|&amp;')


class PhoneLanguage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addon = tempfile.TemporaryDirectory()
        phone_words.install(cls.addon.name)
        cls.languages = {path.parent.name: words.entries(path) for path in Path(cls.addon.name).glob('resources/language/*/strings.po')}
        cls.ids = page_words.numbers(Path(cls.addon.name) / 'resources/language' / words.ENGLISH / 'strings.po')
        cls.known = {english for english, _ in cls.ids}

    @classmethod
    def tearDownClass(cls):
        cls.addon.cleanup()

    def test_every_word_of_the_list_is_in_the_five_other_languages(self):
        extra = json.loads(phone_words.EXTRA.read_text(encoding='utf-8'))
        self.assertTrue(all(len(row) in (6, 7) and all(row[:6]) for row in extra))
        for code, rows in self.languages.items():
            numbers = [number for number, _, _, _ in rows]
            self.assertEqual(len(numbers), len(set(numbers)), code)
            have = {(english, ctx): translated for _, ctx, english, translated in rows}
            for row in extra:
                key = (row[0], row[6] if len(row) > 6 else '')
                self.assertIn(key, have, code)
                if code != words.ENGLISH:
                    self.assertTrue(have[key], (code, key))
                    self.assertEqual(re.findall(r'%[sd]', have[key]), re.findall(r'%[sd]', row[0]), (code, key))

    def test_no_page_of_the_phone_keeps_a_word_in_english_only(self):
        case = test_portrait.PortraitTests('test_every_xml_parses')
        case.setUp()
        try:
            left = {}
            for name, data in page_words.pages(case.files, self.ids).items():
                if not name.endswith('.xml'):
                    continue
                xml = data.decode('utf-8', 'surrogateescape')
                found = [unescape(m[4]).strip() for m in page_words._LABEL.finditer(xml)]
                for match in page_words._MIXED.finditer(xml):
                    if '$' in match[3]:
                        found += [page_words._EDGES.match(part).group(2) for part in page_words._TOKEN.split(match[3])[0::2]]
                for word in found:
                    if re.search(r'[A-Za-z]{2}', word) and not word.startswith('$') and word not in self.known and word not in SAME and not PATHS.search(word):
                        left.setdefault(word, set()).add(name.rsplit('/', 1)[-1])
            self.assertEqual(left, {})
        finally:
            case.tearDown()

    def test_no_word_said_by_the_phone_code_is_missing(self):
        left = set()
        for path in (shared_files.BOOT).rglob('*.py'):
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                if (isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', '')) == 't' and node.args
                        and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str) and node.args[0].value not in self.known | SAME):
                    left.add('%s: %s' % (path.name, node.args[0].value))
        soon = ast.literal_eval(re.search(r'^PAGES = (.*)$', (shared_files.BOOT / 'coming_soon.py').read_text(encoding='utf-8'), re.M)[1])
        left |= {'coming_soon.py: %s' % word for pair in soon.values() for word in pair if word not in self.known}
        self.assertEqual(sorted(left), [])

    def test_long_words_still_fit_their_button_or_row(self):
        """Every one-line label and button of fixed width, in the longest language. text_width reads a little wide, so up to 6 % over is taken as fitting."""
        import notifications_skin
        import portrait
        sizes = {font[0]: (font[2], 'Bold' in font[1]) for font in portrait.FONTS}
        tables = {code: {number: translated or english for number, _, english, translated in rows} for code, rows in self.languages.items() if code != words.ENGLISH}
        case = test_portrait.PortraitTests('test_every_xml_parses')
        case.setUp()
        try:
            over = {}
            for name, data in page_words.pages(case.files, self.ids).items():
                if not name.startswith('portrait/') or not name.endswith('.xml'):
                    continue
                for control in ElementTree.fromstring(data).iter('control'):
                    label, width, font = (control.findtext(tag) or '' for tag in ('label', 'width', 'font'))
                    if (control.get('type') not in ('label', 'button', 'radiobutton', 'togglebutton') or '$ADDON[' not in label or not width.isdigit()
                            or font not in sizes or '$INFO' in label or '$VAR' in label):
                        continue
                    size, bold = sizes[font]
                    height = control.findtext('height') or ''
                    lines = max(1, int(height) // int(size * 1.25)) if height.isdigit() and control.findtext('wrapmultiline') == 'true' else 1
                    for code, table in tables.items():
                        said = re.sub(r'\$ADDON\[\S+ (\d+)\]', lambda m: table[int(m[1])], label)
                        upper = '[UPPERCASE]' in said
                        said = re.sub(r'\[/?[A-Z]+[^\]]*\]', '', said)
                        need = notifications_skin.text_width(said.upper() if upper else said, size, bold)
                        if need > int(width) * lines * 1.06:
                            over[(said, code[-5:])] = (name.rsplit('/', 1)[-1], int(need), int(width) * lines)
            self.assertEqual(over, {})
        finally:
            case.tearDown()

    def test_the_pages_end_above_the_foot_of_a_home_button_phone(self):
        """1920 units there, 2090 on the others: buttons and lists of the update, trailer and person pages must be inside the shorter one."""
        case = test_portrait.PortraitTests('test_every_xml_parses')
        case.setUp()
        try:
            over = []

            def walk(element, y, page):
                for child in element:
                    if child.tag == 'controls':
                        walk(child, y, page)
                    if child.tag != 'control':
                        continue
                    top, height = child.findtext('top') or '0', child.findtext('height') or ''
                    top = y + (int(top) if top.lstrip('-').isdigit() else 0)
                    if child.get('type') in ('button', 'list', 'grouplist', 'label', 'textbox') and height.isdigit() and top + int(height) > 1930:
                        over.append((page, child.get('type'), child.get('id'), top + int(height)))
                    if child.get('type') != 'grouplist':
                        walk(child, top, page)
            for page in ('IOSPhoneUpdates', 'IOSTrailer', 'IOSPerson', 'IOSComingSoon'):
                walk(ElementTree.fromstring(case.files['portrait/%s.xml' % page]), 0, page)
            self.assertEqual(over, [])
        finally:
            case.tearDown()

    def test_no_button_of_any_page_ends_below_a_home_button_phones_screen(self):
        """Every page, not only the four above: the quality card, the season, bell and reminder sheets, the selection bar and the question list were placed from the top of the tall
        screen, so their last button was cut off on the shorter one (rig, 2026-12-28). A sheet belongs on the bottom edge (portrait.bottom_anchored, or <bottom>)."""
        portrait = test_portrait.portrait
        case = test_portrait.PortraitTests('test_every_xml_parses')
        with mock.patch.object(portrait, 'ON_PC', False):      # as on the phone; Windows reshapes the pages itself
            case.setUp()
        try:
            over = []

            def walk(element, y, page, real=lambda at: at):
                for child in element:
                    if child.tag == 'controls':
                        walk(child, y, page, real)
                    if child.tag != 'control' or child.findtext('bottom') is not None:
                        continue
                    top, height = child.findtext('top') or '0', child.findtext('height') or ''
                    top = y + (int(top) if top.lstrip('-').isdigit() else 0)
                    if child.get('type') == 'button' and height.isdigit() and int(height) < 400 and real(top + int(height)) > 1930:      # taller ones are the area around a sheet
                        over.append((page, child.get('id'), real(top + int(height))))
                    small = next((a for a in child.findall('animation') if a.get('effect') == 'zoom' and a.get('condition') == 'String.IsEqual(Skin.AspectRatio,9:16)'), None)
                    seen = real
                    if small is not None:      # drawn smaller on exactly this screen: where the button is seen, not where it is written
                        middle, part = int(small.get('center').split(',')[1]), int(small.get('end')) / 100
                        seen = lambda at, middle=middle, part=part, real=real: real(middle + (at - middle) * part)
                    if child.get('type') != 'grouplist':
                        walk(child, top, page, seen)
            pages = [name for name in case.files if name.startswith('portrait/') and name.endswith('.xml')]
            self.assertGreater(len(pages), 50)
            for page in pages:
                walk(ElementTree.fromstring(case.files[page]), 0, page)
            self.assertEqual(over, [])
        finally:
            case.tearDown()

    def test_the_providers_page_fits_a_home_button_phone_with_five_menu_rows(self):
        import providers_phone_page as page
        under = page.Y0 + page.HEAD + 5 * page.MENU_ROW + 20 + page.BUTTON + 36 + 20
        for end in (under + 4 * page.ROW + 24 + 160, under + 70 + 5 * page.FIVE_ROW + 16 + 112 - page.MENU_ROW):      # the two tiles; "view all links" under five rows
            self.assertLess(page.Y0 + (end - page.Y0) * page.SHORT_ZOOM / 100, 1920)
        third = under + 4 * page.ROW + 24 + 160 + 24 + 140 - page.Y0      # Saved links under the two tiles (board mobile-19)
        self.assertLess(page.Y0 + third * page.SHORT_ZOOM * page.FULL_ZOOM / 10000, 1920)
        self.assertLess(page.Y0 + third * page.FULL_ZOOM / 100, 2050)
        self.assertLess(page.Y0 + (third - page.MENU_ROW) * page.SHORT_ZOOM / 100, 1920)      # with four rows

    def test_a_new_word_in_the_list_makes_the_pages_be_built_again(self):
        # The pages carry word numbers: same code with one word added must not keep the old pages.
        import portrait
        with tempfile.TemporaryDirectory() as folder:
            listing = Path(folder) / 'strings.po'
            listing.write_text('msgctxt "#32000"\nmsgid "Back"\nmsgstr ""\n', encoding='utf-8')
            with mock.patch.object(page_words, 'LIST', str(listing)):
                before = portrait.fingerprint(Path(folder) / 'skin', Path(folder) / 'profile')
                self.assertEqual(before, portrait.fingerprint(Path(folder) / 'skin', Path(folder) / 'profile'))
                with listing.open('a', encoding='utf-8') as handle:
                    handle.write('\nmsgctxt "#32001"\nmsgid "Done"\nmsgstr ""\n')
                self.assertNotEqual(before, portrait.fingerprint(Path(folder) / 'skin', Path(folder) / 'profile'))

    def test_another_package_draws_the_pages_again_and_the_same_one_does_not(self):
        """Whichever file changed in it: the hand-kept list had missed person_phone_page, trailer_phone_page and tablet."""
        import portrait
        with tempfile.TemporaryDirectory() as folder:
            number, drawn = Path(folder) / 'build.json', []
            skin, profile = Path(folder) / 'skin', Path(folder) / 'profile'
            with mock.patch.object(portrait, 'PACKAGE', number), mock.patch.object(portrait, 'refresh', lambda *_: drawn.append(1) or []):
                for text, times in ((None, 1), (None, 1), ('{"build": 1390}', 2), ('{"build": 1390}', 2), ('{"build": 1391}', 3), ('{"build": 1391}', 3)):
                    if text:
                        number.write_text(text, encoding='utf-8')
                    portrait.refresh_if_needed(skin, profile)
                    self.assertEqual(len(drawn), times, text)
        self.assertEqual(portrait.PACKAGE, Path(portrait.__file__).resolve().parents[2] / 'build.json')      # where the builder writes it: beside the add-on's addon.xml

    def test_a_page_is_translated_only_with_the_full_list(self):
        xml = b'<window><controls><control type="label"><label>Back</label></control></controls></window>'
        self.assertEqual(page_words.pages({'portrait/a.xml': xml}, {})['portrait/a.xml'], xml)
        self.assertEqual(page_words.numbers(phone_words.PHONE), {})        # the source tree's own short list: the tests keep reading English
        self.assertIn(b'$ADDON[service.kodi.ios.bootstrap ', page_words.pages({'portrait/a.xml': xml}, self.ids)['portrait/a.xml'])


if __name__ == '__main__':
    unittest.main()
