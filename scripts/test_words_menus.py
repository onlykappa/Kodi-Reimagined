"""The long-press menu in every language (1.3): what a condition compares never depends on the words shown, English is as the phone's rule draws it."""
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
import contextmenu as menu
import notifications_skin
import portrait
import reimagined_words as words
import reimagined_wordsui as wordsui

WORDS = {code: {number: text or source for number, _, source, text in words.entries(wordsui.LANGUAGE_DIR / code / 'strings.po')} for code in words.NATIVE}
# Kodi's own words for a few rows as they could read in another language, with the characters that would break a condition they were put into.
KODI = {117: 'L\u00f6schen', 208: 'Abspielen', 10004: 'Einstellungen', 12021: 'Von Anfang an', 14076: 'Zu Favoriten hinzuf\u00fcgen', 14077: 'Aus Favoriten entfernen',
        15015: 'Entfernen', 16103: 'Als gesehen markieren', 16104: 'Als ungesehen markieren', 19033: 'Informationen', 15213: 'Abspielen mit [Player], + mehr | ...'}
ADDON = re.compile(r'\$ADDON\[%s (\d+)\]' % re.escape(wordsui.ADDON))


def shown(text, code, kodi):
    """What a label reads in this language."""
    text = ADDON.sub(lambda m: WORDS[code][int(m[1])], unescape(text))
    return re.sub(r'\$LOCALIZE\[(\d+)\]', lambda m: kodi.get(int(m[1]), '#' + m[1]), text)


def split(text, mark):
    """`text` cut at this operator outside of every bracket."""
    out, depth, part = [], 0, ''
    for c in text:
        depth += (c in '[(') - (c in '])')
        if c == mark and depth == 0:
            out.append(part)
            part = ''
        else:
            part += c
    return out + [part]


def true(condition, labels, kodi, home=()):
    """Kodi's reading of a condition over Control.GetLabel, as far as the menu uses it. A comparison of two controls is made on their texts, not on the condition."""
    condition = condition.strip()
    for mark, join in (('|', any), ('+', all)):
        parts = split(condition, mark)
        if len(parts) > 1:
            return join([true(x, labels, kodi, home) for x in parts])
    if condition.startswith('!'):
        return not true(condition[1:], labels, kodi, home)
    if condition.startswith('[') and condition.endswith(']'):
        return true(condition[1:-1], labels, kodi, home)
    found = re.match(r'String\.(IsEqual|Contains|StartsWith)\((Control\.GetLabel\((\d+)\)|[^,]+),(.*)\)$', condition)
    if not found:
        return False
    if not found[3]:
        return found[2] in home
    here, other = labels.get(int(found[3]), '').lower(), found[4]
    control = re.match(r'Control\.GetLabel\((\d+)\)$', other)
    other = (labels.get(int(control[1]), '') if control else re.sub(r'\$LOCALIZE\[(\d+)\]', lambda m: kodi.get(int(m[1]), '#' + m[1]), other)).lower()
    return {'IsEqual': here == other, 'Contains': other in here, 'StartsWith': here.startswith(other)}[found[1]]


class LongPressMenu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = wordsui.translate_page(menu.in_every_language(menu.wrap(portrait.context_menu('<window type="dialog"><onload>AlarmClock(Refocus,SetFocus(1001),00:00,silent)</onload></window>'))))
        cls.text = wordsui.translate_page(menu.variables())
        cls.root = ET.fromstring(cls.page)
        cls.variables = {v.get('name'): [(x.get('condition'), x.text) for x in v] for v in ET.fromstring(cls.text.split('\n', 1)[1])}
        cls.phone = {v.get('name'): [(x.get('condition'), x.text) for x in v] for v in ET.fromstring('<a>%s</a>' % portrait.ctx_variables())}

    def draw(self, rows, code, kodi, home=()):
        """[(the word, its glyph, red)] for these rows in this language."""
        labels = {1001 + n: text for n, text in enumerate(rows)}
        labels.update({int(c.get('id')): shown(c.findtext('label'), code, kodi) for c in self.root.iter('control') if c.get('id', '').isdigit() and int(c.get('id')) >= menu.KNOWN_LABEL and c.get('type') == 'label'})
        def value(name, table):
            for condition, text in table[name]:
                if condition is None or true(condition, labels, kodi, home):
                    inner = re.match(r'\$VAR\[(\w+)\]$', text)
                    if inner:
                        return value(inner[1], self.phone)
                    own = re.match(r'\$INFO\[Control\.GetLabel\((\d+)\)\]$', text)
                    return labels[int(own[1])] if own else shown(text, code, kodi)
        out = []
        for n in range(len(rows)):
            name = '$VAR[Windows_Ctx_Label_%d]' % n
            white, red = [c for c in self.root.iter('control') if c.findtext('label') == name]
            self.assertEqual(red.findtext('textcolor'), 'FFFF453A')
            cond = [c.findtext('visible').split(' + ', 1)[1] for c in (white, red)]
            self.assertNotEqual(true(cond[0], labels, kodi, home), true(cond[1], labels, kodi, home), rows[n])          # drawn once, never twice, never not at all
            glyphs = [c for c in self.root.iter('control') if c.findtext('texture') == '$VAR[Windows_Ctx_Icon_%d]' % n]
            self.assertEqual([true(g.findtext('visible').split(' + ', 2)[2], labels, kodi, home) for g in glyphs],
                             [true(x, labels, kodi, home) for x in cond])
            out.append((value('Windows_Ctx_Label_%d' % n, self.variables), value('Windows_Ctx_Icon_%d' % n, self.variables).rsplit('/', 1)[1], true(cond[1], labels, kodi, home)))
        return out

    def test_every_row_kodi_or_the_app_can_list_looks_in_english_as_the_phone_draws_it(self):
        kodi = dict(menu.KODI_ROWS)
        rows = list(dict.fromkeys(english for _, english in menu.KNOWN)) + ['Resume from 00:11:53', 'Play from beginning', 'Browse Umbrella', 'Add to a list', 'Season 2', 'Play in Japanese (English subtitles)', 'Download']
        for text in rows:
            labels = {1001: text}
            glyph = next((icon for condition, icon in self.phone['Portrait_Ctx_Icon_0'] if condition is None or true(condition, labels, kodi)))
            red = true(menu.phone_red(1001), labels, kodi)
            self.assertEqual(self.draw([text], words.ENGLISH, kodi), [('Details' if text == 'Information' else text, glyph.rsplit('/', 1)[1], red)], text)

    def test_the_rows_of_a_film_in_german(self):
        rows = ['Entfernen', 'Fortsetzen bei 00:11:53', KODI[12021], KODI[19033], KODI[16103], KODI[16104], KODI[14076], KODI[14077], KODI[117], KODI[10004], KODI[15213], 'Download', 'Etwas Fremdes']
        code = next(c for c in words.NATIVE if 'de_de' in c)
        self.assertEqual(self.draw(rows, code, KODI), [
            ('Entfernen', 'circle-xmark-regular.png', True), ('Fortsetzen bei 00:11:53', 'clock-rotate-left.png', False), (KODI[12021], 'play.png', False), ('Details', 'circle-info.png', False),
            (KODI[16103], 'eye.png', False), (KODI[16104], 'eye-slash.png', False), (KODI[14076], 'star.png', False), (KODI[14077], 'star.png', True), (KODI[117], 'trash.png', True),
            (KODI[10004], 'gear.png', False), (KODI[15213], 'play.png', False), ('Laden', 'circle-down.png', False), ('Etwas Fremdes', 'ellipsis.png', False)])

    def test_the_apps_own_destructive_rows_are_red_in_every_language(self):
        for code in words.NATIVE:
            texts = [shown(wordsui.X(word), code, {}) for word in ('Remove', 'Remove from Continue Watching', 'Refresh Library')]
            self.assertEqual([(glyph, red) for _, glyph, red in self.draw(texts, code, {})], [('circle-xmark-regular.png', True), ('circle-xmark-regular.png', True), ('ellipsis.png', False)], code)

    def test_details_and_episodes_are_in_the_chosen_language(self):
        for code in words.NATIVE:
            for home, word in (((), 'Details'), (('Window(Home).Property(Portrait.MenuShow)',), 'Episodes')):
                self.assertEqual(self.draw(['Informationen'], code, KODI, home)[0][0], shown(wordsui.X(word), code, {}), code)

    def test_a_row_nobody_knows_is_never_guessed(self):
        self.assertEqual(self.draw(['Titel ausblenden', 'Quelle'], next(c for c in words.NATIVE if 'de_de' in c), KODI), [('Titel ausblenden', 'ellipsis.png', False), ('Quelle', 'ellipsis.png', False)])

    def test_the_compared_texts_are_off_the_screen_and_have_ids_of_their_own(self):
        group = next(c for c in self.root.find('controls') if c.findtext('left') == '-3000')
        self.assertEqual(len(list(group.iter('control'))) - 1, len(menu.KNOWN))
        ids = [c.get('id') for c in self.root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for whole in [e.get('condition') or '' for x in (self.root, ET.fromstring(self.text.split('\n', 1)[1])) for e in x.iter()] + [v.text or '' for v in self.root.iter('visible')]:
            self.assertNotIn('$ADDON', whole)                                               # Kodi fills in $ADDON in a label, never in a condition

    def test_the_apps_words_fit_the_row(self):
        for word in ('Details', 'Episodes', 'Download', 'Choose source', 'Remove', 'Remove from Continue Watching', 'Refresh Library'):
            for code in words.NATIVE:
                self.assertLessEqual(notifications_skin.text_width(shown(wordsui.X(word), code, {}), 44), 914 - 2 * 48 - 100, (word, code))


if __name__ == '__main__':
    unittest.main()
