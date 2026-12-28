import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import install_card
import install_cards as cards
import installcard


class Words(unittest.TestCase):
    def test_one_part_from_a_new_place(self):
        spec = cards.needs('vStream', [('vStream Repository', 'github.com/Kodi-vStream')])
        self.assertEqual((spec['title'], spec['buttons']), ('vStream needs one more add-on', ['Install both', 'Not now']))
        self.assertEqual(spec['rows'], [('vStream Repository', 'From github.com/Kodi-vStream', 'New place', '')])

    def test_several_parts(self):
        spec = cards.needs('vStream', [('vStream Repository', 'github.com/x')], [('Resolver helper', 'Kodi Add-on repository')], ['Python Requests'])
        self.assertEqual((spec['title'], spec['buttons'][0], len(spec['rows'])), ('vStream needs 2 more add-ons', 'Install all', 3))

    def test_nothing_was_changed_only_when_true(self):
        self.assertEqual(cards.stopped('vStream')['foot'], 'Nothing was changed.')
        self.assertEqual(cards.stopped('vStream', ['vStream Repository'])['foot'], 'vStream Repository was added. vStream was not installed.')

    def test_a_stopped_update_keeps_the_old_version(self):
        self.assertEqual(cards.stopped('a', had=True)['body'], 'a was not updated. You still have the version you had.')
        self.assertIn('a was not updated.', cards.stopped('a', ['b'], True)['foot'])

    def test_the_turn_on_warning_keeps_cancel(self):
        self.assertEqual(install_card.focus_of(cards.zips_off()), install_card.LEFT)

    def test_every_card_has_at_most_two_buttons_and_one_close(self):
        every = [cards.done('a', [], True), cards.not_found('a', 'b', 'github.com/c'), cards.no_internet('a'), cards.no_space('a', 48, 12, 'C:'), cards.other_kodi('a'),
                 cards.not_windows('a'), cards.damaged(), cards.zips_off(), cards.stopped('a'), cards.failed('a'), cards.working(1, ['b', 'a'])]
        for spec in every:
            self.assertIn(len(spec['buttons']), (1, 2), spec['title'])
            self.assertLessEqual(spec['buttons'].count('Close'), 1)
        self.assertIn('36 MB', cards.no_space('a', 48, 12, 'C:')['body'])


class Versions(unittest.TestCase):
    def test_older_newer_or_another(self):
        self.assertIn('a newer version', cards.other_kodi('a', asked='3.1.0', have='3.0.1')['body'])
        self.assertIn('an older version', cards.other_kodi('a', asked='2.25.0', have='3.0.1')['body'])
        self.assertIn('another version', cards.other_kodi('a')['body'])


class Layout(unittest.TestCase):
    def test_only_as_high_as_what_it_shows(self):
        low = install_card.layout(cards.done('a', [], True))[0]
        high = install_card.layout(cards.needs('a', [('a Repository', 'github.com/x')], [('h', 'r')], ['p']))[0]
        self.assertLess(low, 500)
        self.assertLess(low, high)
        self.assertLess(high, 1080)

    def test_order_on_the_card(self):
        height, top = install_card.layout(cards.working(1, ['b', 'a']))
        self.assertLess(top[install_card.STEP], top[install_card.TITLE])
        height, top = install_card.layout(cards.needs('a', [('a Repository', 'github.com/x')], [], ['p']))
        self.assertLess(top[install_card.BUTTONS], top[install_card.FOOT])
        self.assertLess(top[install_card.ROW], top[install_card.HEADER])
        self.assertLess(top[install_card.HEADER], top[install_card.ROW + 1])


class Page(unittest.TestCase):
    def test_the_page_reads_what_the_card_sets(self):
        text = installcard.page()
        ET.fromstring(text.split('\n', 1)[1])
        for key in install_card.properties(cards.working(2, ['b', 'a'])):
            self.assertIn('Property(ic.%s)' % key, text, key)
        for ident in install_card.layout(cards.working(2, ['b', 'a']))[1]:
            self.assertIn('id="%d"' % ident, text)

    def test_every_button_has_its_own_id(self):
        root = ET.fromstring(installcard.page().split('\n', 1)[1])
        ids = sorted(int(c.get('id')) for c in root.iter('control') if c.get('type') == 'button')
        self.assertEqual(ids, [install_card.LEFT, install_card.RIGHT, install_card.ONE, install_card.TOP, install_card.LOW, install_card.LINK])


if __name__ == '__main__':
    unittest.main()
