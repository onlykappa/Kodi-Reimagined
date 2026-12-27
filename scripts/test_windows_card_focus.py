import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('card_focus', ROOT / 'migration/windows/service.kodi.windows.bootstrap/card_focus.py')
card_focus = importlib.util.module_from_spec(spec); spec.loader.exec_module(card_focus)


class CardWithoutFocus(unittest.TestCase):
    def go(self, control, *true):
        xbmc = SimpleNamespace(getCondVisibility=lambda text: text in true, getInfoLabel=lambda text: control)
        return card_focus.stuck(xbmc)

    def test_the_button_drawn_as_chosen_is_chosen_again(self):
        self.assertEqual(self.go('', card_focus.CARD, 'Control.HasFocus(9120)'), 9120)
        self.assertEqual(self.go('', card_focus.CARD), 9121)

    def test_a_question_is_never_put_on_yes_by_itself(self):
        no = 'Control.IsVisible(9120)'
        self.assertEqual(self.go('', card_focus.CARD, card_focus.YESNO, no), 9120)
        self.assertIsNone(self.go('', card_focus.CARD, card_focus.YESNO))                                  # No is not there: nothing is chosen
        self.assertEqual(self.go('', card_focus.CARD, card_focus.YESNO, no, 'Control.HasFocus(9121)'), 9121)   # the person's own choice stays

    def test_a_card_with_focus_a_progress_box_and_no_card_are_left(self):
        self.assertIsNone(self.go('9121', card_focus.CARD))
        self.assertIsNone(self.go('', card_focus.CARD, card_focus.PROGRESS))
        self.assertIsNone(self.go(''))

    def test_it_acts_only_when_two_looks_agree(self):
        did, looks = [], iter([False, False, False, True])
        xbmc = SimpleNamespace(getCondVisibility=lambda text: text == card_focus.CARD, getInfoLabel=lambda text: '', executebuiltin=did.append)
        card_focus.run(xbmc, SimpleNamespace(waitForAbort=lambda s: next(looks)), lambda text: None)
        self.assertEqual(did, ['SetFocus(9121)'])


if __name__ == '__main__':
    unittest.main()
