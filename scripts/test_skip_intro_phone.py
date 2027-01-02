"""The phones' Skip intro button (board v1.5/player-02, approved 2026-12-30, screens 4a to 4e): where it stands, what it stays away from, and what a press does."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a real engine
import re
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.BOOT / 'resources/lib'))
sys.dont_write_bytecode = True
import player_osd as osd  # noqa: E402
import portrait  # noqa: E402
import skip_intro_phone as s  # noqa: E402
from notifications_skin import text_width  # noqa: E402

CLICKS = ['SetProperty(KodiIOS.SkipIntroDone,1,home)', 'PlayerControl(SeekPercentage($INFO[Window(Home).Property(KodiIOS.SkipIntro)]))', 'ClearProperty(KodiIOS.SkipIntro,home)']
VIDEO = osd.safe_inset('<window><controls><control type="label" id="10"><label>x</label></control></controls></window>')
WORDS = ('Skip intro', 'Intro überspringen', 'Saltar intro', "Passer l'intro", 'Salta intro', 'Saltar introdução')
NOTES = ('Skipped the intro', 'Intro übersprungen', 'Intro saltada', 'Intro passée', 'Intro saltata', 'Introdução saltada')


def by_id(root, ident):
    found = [c for c in root.iter('control') if c.get('id') == str(ident)]
    assert len(found) == 1, (ident, len(found))
    return found[0]


class Phone(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(sys.modules, {'skip_intro': types.SimpleNamespace(clicks=lambda: list(CLICKS))})
        patch.start()
        self.addCleanup(patch.stop)
        self.osd, self.video = ET.fromstring(s.controls(osd.window())), ET.fromstring(s.video_window(VIDEO))

    def test_the_same_place_in_both_windows(self):
        both = [[by_id(root, ident * 10).findtext(k) for k in ('right', 'top', 'width', 'height')] for root, ident in ((self.osd, s.BUTTON), (self.video, s.ALONE))]
        self.assertEqual(both[0], both[1])
        self.assertEqual(both[0], ['150', '688', '560', '112'])

    def test_clear_of_the_bar_and_of_forward_ten(self):
        bar = [g for g in self.osd.iter('control') if any(c.get('id') == '7131' for c in g)][0]
        self.assertLessEqual(s.TOP + s.HEIGHT, int(bar.findtext('top')) - 56)       # the phone's bar takes touches 56 above itself
        self.assertGreater(s.TOP, 520 + osd.SKIP_TAP // 2)

    def test_a_press_runs_the_shared_commands_unchanged(self):
        # The button keeps the focus when it goes: a press on it is then a tap on the video, never a note without a jump (rig, 2026-12-30: two quick taps).
        first, *press = by_id(self.video, s.ALONE).findall('onclick'); shown = by_id(self.video, s.ALONE).findtext('enable')
        self.assertEqual((first.text, first.get('condition')), ('Action(leftclick)', '![%s]' % shown))
        self.assertEqual([c.text for c in press], CLICKS); self.assertTrue(all(c.get('condition').startswith(shown) for c in press))
        ours = [c.text for c in by_id(self.osd, s.BUTTON).findall('onclick')]
        self.assertEqual(ours, list(osd.ARM) + ['SetFocus(7112)'] + CLICKS)         # the controls stay three more seconds, the ring goes to Play
        by_id(self.osd, 7112)

    def test_a_tap_beside_the_button_reaches_kodi_as_before(self):
        behind = by_id(self.video, s.BEHIND)
        self.assertEqual([c.text for c in behind.findall('onclick')], ['Action(leftclick)'])
        self.assertEqual([behind.findtext(k) for k in ('left', 'top', 'right', 'bottom')], ['0'] * 4)
        order = [c.get('id') for c in self.video.iter('control')]
        self.assertLess(order.index(str(s.BEHIND)), order.index(str(s.ALONE)))      # the later one lies on top

    def test_commands_with_a_condition(self):
        text = s.button(osd, [('String.IsEqual(a,b) + !c', 'Action(X)'), ('', 'Action(Y)')], s.BUTTON, s.UP)
        self.assertEqual([(c.get('condition'), c.text) for c in ET.fromstring(text).iter('onclick')], [('String.IsEqual(a,b) + !c', 'Action(X)'), (None, 'Action(Y)')])

    def test_shows_on_any_place_and_never_while_a_tv_starts(self):
        for root, ident in ((self.osd, s.BUTTON), (self.video, s.ALONE)):
            seen = by_id(root, ident * 10).findtext('visible')
            self.assertIn('!String.IsEmpty(Window(Home).Property(KodiIOS.SkipIntro))', seen)
            self.assertIn('String.IsEmpty(Window(Home).Property(KodiIOS.TV.Starting))', seen)

    def test_a_tap_where_the_button_was_does_not_find_it(self):
        for root, ident in ((self.osd, s.BUTTON), (self.video, s.ALONE)):
            self.assertEqual(by_id(root, ident).findtext('enable'), by_id(root, ident * 10).findtext('visible'))

    def test_never_drawn_twice_on_top_of_each_other(self):
        for ident in (s.ALONE * 10, s.NOTE_ALONE):
            self.assertIn(osd.HIDE_CONDITION, by_id(self.video, ident).findtext('visible'))

    def test_every_control_over_the_video_has_its_own_number(self):
        """Kodi hides number 0 (= no number), 10, 11 and 12 there when a video starts."""
        ours = [c for top in (s.BEHIND * 10, s.ALONE * 10, s.NOTE_ALONE) for c in by_id(self.video, top).iter('control')]
        numbers = [int(c.get('id') or 0) for c in ours]
        self.assertFalse({0, 10, 11, 12} & set(numbers), numbers)
        self.assertEqual(len(set(numbers)), len(numbers))

    def test_makes_room_for_continue_watching_and_the_dragged_bar(self):
        seen = by_id(self.osd, s.BUTTON * 10).findtext('visible')
        self.assertIn('!' + osd.PANEL, seen)
        self.assertIn('![Player.Seeking + Control.HasFocus(7131)]', seen)

    def test_a_long_title_ends_before_the_button(self):
        whole, short = by_id(self.osd, s.TITLE).findall('control')
        self.assertEqual(whole.findtext('right'), '150')
        self.assertGreater(int(short.findtext('right')), 150 + s.WIDEST)
        middle = lambda c: int(c.findtext('top')) + int(c.findtext('height')) / 2
        self.assertEqual(middle(whole), middle(short))
        self.assertLess(int(short.findtext('height')), 2 * 45)
        self.assertEqual(whole.findtext('label'), short.findtext('label'))
        self.assertEqual(whole.findtext('visible'), '![%s]' % short.findtext('visible'))
        self.assertEqual(by_id(self.osd, s.TITLE).findtext('visible'), '!' + osd.PANEL)

    def test_the_words_fit_in_every_language(self):
        size = {'font_huge_bold': 43, 'font_midi_bold': 32}      # Fuse's own fonts: the p_ ones exist on the upright pages only
        for name in size:
            self.assertIn('<font>%s</font>' % name, s.video_window(VIDEO))
        self.assertNotIn('<font>p_', s.video_window(VIDEO))
        for word in WORDS:
            self.assertLessEqual(text_width(word, size['font_huge_bold'], True) + 5 * .3 * size['font_huge_bold'] + 100, s.WIDEST, word)
        for word in NOTES:
            self.assertLess(text_width(word, size['font_midi_bold'], True), s.NOTE_SIZE[0] - 96, word)

    def test_the_note_is_clear_of_the_icons(self):
        self.assertGreaterEqual(int(by_id(self.osd, s.NOTE).findtext('top')), 110 + 75)
        self.assertLess(int(by_id(self.osd, s.NOTE).findtext('top')) + s.NOTE_SIZE[1], 520 - osd.SKIP_TAP // 2)

    def test_twice_is_the_same_as_once(self):
        made = s.controls(osd.window())
        self.assertEqual(s.controls(made), made)
        made = s.video_window(VIDEO)
        self.assertEqual(s.video_window(made), made)
        self.assertEqual(re.sub(r'\s+', '', VIDEO.replace('</controls></window>', '')), re.sub(r'\s+', '', made[:made.index('<control type="group" id="%d0"' % s.BEHIND)]))

    def test_unknown_text_and_a_missing_shared_part_change_nothing(self):
        self.assertEqual([s.controls(''), s.video_window(None), s.video_window('<window />')], ['', None, '<window />'])
        with mock.patch.dict(sys.modules, {'skip_intro': None}):
            self.assertEqual(s.video_window(VIDEO), VIDEO)
            self.assertEqual(s.controls(osd.window()), osd.window())

    def test_every_texture_is_made(self):
        for size in (112, 96):
            self.assertIn(size, portrait.CAPSULES)

    def test_the_words_are_found_by_the_translation(self):
        import page_words
        said = page_words.translate(s.video_window(VIDEO), {('Skip intro', ''): 31001, ('Skipped the intro', ''): 31002})
        self.assertIn('<label>$ADDON[service.kodi.ios.bootstrap 31001]%s</label>' % s.ROOM_FOR_GLYPH, said)
        self.assertIn('<label>$ADDON[service.kodi.ios.bootstrap 31002]</label>', said)


if __name__ == '__main__':
    unittest.main()
