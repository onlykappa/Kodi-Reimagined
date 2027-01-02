"""No text cut off or on top of another on the phone pages of boards mobile-13, 20, 22, 23 and 24, in any of the app's languages: measured in the narrowest place each has. The phone's canvas
is 1080 units wide on every phone, so what fits here fits the small one too."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a real engine
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.dont_write_bytecode = True
import addons_phone_page as look
import notice_help
import pages
import portrait as p
import report_phone_page
import tools_phone_page
import tools_phone_rules as rules
from notifications_skin import text_width

LANGUAGES = ('es_es', 'fr_fr', 'de_de', 'it_it', 'pt_pt')
SIZE = {name: size for name, _, size in p.FONTS}
ROOM = int((p.WIDTH - 2 * p.SIDE - 116) / 1.08)      # Kodi's [B] draws 8 % wider than the font (measured in the rig); a title stands right of the arrow back
TITLES = ('Free hosted files', 'Report a problem', 'In the file', 'What happened lately', 'System information', 'More details', 'File manager', 'Choose files', 'Pre-integrated add-ons',
          'Install from zip file', 'Downloads')
BUTTONS = ('Only problems', 'Show everything', 'Clear the list', 'More details', 'Report a problem', 'New folder', 'Choose several', 'Move here', 'Copy here', 'Cancel')


def words():
    """{English: [the five languages]} as the phones get them: the Windows lists, then the phone's own over them."""
    out = {}
    for n, code in enumerate(LANGUAGES):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language' / ('resource.language.' + code) / 'strings.po').read_text(encoding='utf-8')
        for english, said in re.findall(r'^msgid "(.+)"\nmsgstr "(.+)"$', text, re.M):
            out.setdefault(english, [english] * 5)[n] = said
    out.update({row[0]: row[1:6] for row in json.loads((ROOT / 'scripts/phone_strings.json').read_text(encoding='utf-8'))})
    return out


WORDS = words()
every = lambda english: [english] + WORDS.get(english, [])


class Fits(unittest.TestCase):
    def test_every_title_fits_without_running_along(self):
        small = SIZE['p_sub']
        for english in TITLES:
            for said in every(english):
                self.assertLessEqual(text_width(said, small, True), ROOM - 8, said)
        for place in every('This phone'):
            for folder in ['Kodi Downloads'] + every('Pictures') + every('Videos'):
                title = rules.crumb('%s › %s' % (place, folder), '/a/', '/a/'); self.assertLessEqual(text_width(title, small, True), ROOM - 8, title)
                deep = rules.crumb('%s › %s' % (place, folder), '/a/', '/a/Films/2024/Summer/'); self.assertLessEqual(text_width(deep, small, True), ROOM - 8, deep)

    def test_a_title_is_drawn_once_and_only_the_smallest_runs_along(self):
        root = ET.fromstring('<x>%s</x>' % look.fitted(p, 9170, 0, 0, 800, 108, 'A'))
        drawn = [c for c in root if c.get('type') == 'label']
        self.assertEqual([(c.findtext('font'), c.findtext('scroll')) for c in drawn], [('p_h2', 'false'), ('p_h3', 'false'), ('p_sub', 'true')])
        for first, second in ((False, False), (True, False), (True, True)):      # the words need two lines at that size
            on = [all({'9170': first, '9171': second}[i] != bool(no) for no, i in re.findall(r'(!?)Integer\.IsGreaterOrEqual\(Container\((\d+)\)', c.findtext('visible'))) for c in drawn]
            self.assertEqual(sum(on), 1)
        for copy, font in zip((c for c in root if c.get('type') == 'textbox'), ('p_h2', 'p_h3')):      # one line fits in it, two do not
            self.assertTrue(SIZE[font] * 1.3 < int(copy.findtext('height')) < SIZE[font] * 2, font)

    def test_the_pages_use_it(self):
        for xml in (tools_phone_page.page(p, pages.foot_card), report_phone_page.page(p)):
            big = [c for c in ET.fromstring(xml).iter('control') if c.get('type') == 'label' and c.findtext('font') == 'p_h2']
            self.assertTrue(big); self.assertEqual({c.findtext('scroll') for c in big}, {'false'})

    def test_two_buttons_side_by_side(self):
        half = tools_phone_page.half(p) - 40
        for english in BUTTONS:
            for said in every(english):
                self.assertLessEqual(text_width(said, SIZE['p_tab'], True), half, said)

    def test_an_event_leaves_room_for_its_time(self):
        for said in every('Yesterday') + ['28 Dez.', '18:40']:
            self.assertLessEqual(text_width(said, SIZE['p_foot']), 170 * 1.06, said)
        room = p.WIDTH - 2 * p.SIDE - 88 - 34 - tools_phone_page.VALUE
        for said in every('Not updated') + every('Updated'):
            self.assertLessEqual(text_width(said, SIZE['p_sub'], True), room, said)

    def test_no_row_of_the_list_runs_along(self):
        root = ET.fromstring(tools_phone_page.page(p, pages.foot_card))
        rows = next(c for c in root.iter('control') if c.get('id') == '50')
        self.assertEqual({c.findtext('scroll') for c in rows.iter('control') if c.get('type') == 'label'}, {'false'})

    def test_an_add_ons_setting_and_its_value_stand_side_by_side(self):
        root = ET.fromstring('<x>%s</x>' % p.settings_page.setting_templates(p, 'togglebutton', small=True))
        room = p.WIDTH - 2 * p.SIDE - 2 * p.settings_page.PAD
        for ident in ('7', '9'):
            font = next(c for c in root if c.get('id') == ident).findtext('font')
            self.assertLessEqual(text_width('Sprache und Land', SIZE[font]) + 10 + text_width('Vereinigte Staaten von Amerika', SIZE[font]), room * 1.06)

    def test_the_log_is_one_language(self):
        import report_rules
        source = (BOOT / 'resources/lib/report_rules.py').read_text(encoding='utf-8')
        self.assertIn('say = str if name in (OLD, NEW) else t', source)
        self.assertIn('10:03 no source for [COLOR FF8E8E93]a title[/COLOR]', report_rules.coloured('10:03 no source for ' + report_rules.privacy.OPEN + 'title' + report_rules.privacy.SHUT, str))


class Events(unittest.TestCase):
    def test_the_row_has_the_first_sentence_and_the_card_all(self):
        row = rules.events([{'kind': 'problem', 'title': 'Not updated', 'text': 'TMDb Helper 99.0.0\nThe last working version is back:\u00a098.0.0', 'time': 0}], explain=notice_help.explain)[0]
        self.assertEqual((row['line'], row['look']), ('TMDb Helper 99.0.0', 'red')); self.assertIn('[CR]The last working version is back:\u00a098.0.0', row['text'])
        self.assertEqual(rules.short('The copy stopped. Try again.'), 'The copy stopped')
        for whole in ('Example.film.mkv to Google Drive', 'Example 1. Part', 'Film No. 1.mkv to Google Drive'):
            self.assertEqual(rules.short(whole), whole)

    def test_system_information_opens_report_a_problem(self):
        source = (BOOT / 'tools_phone.py').read_text(encoding='utf-8')
        self.assertIn("t('Report a problem')", source); self.assertIn("BOOT%'report_page'", source)


if __name__ == '__main__':
    unittest.main()
