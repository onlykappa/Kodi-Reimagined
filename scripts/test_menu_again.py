"""Kodi's own menu for a held row (hold_menu.kodi_menu). A phone sends two actions for one long press, and that menu closes on the second: now and then there was no menu, and the next
Cancel closed the page (Upscaling, 1 of 3 in the small Kodi, 2027-01-01)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
import shared_files

sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import hold_menu as hm


class Kodi:
    """`answers`: what each menu returns and how long it stood."""
    def __init__(self, *answers):
        self.answers, self.now, self.shown, self.said = list(answers), 100.0, [], []

    def contextmenu(self, labels):
        self.shown.append(labels)
        pick, stood = self.answers.pop(0)
        self.now += stood
        return pick

    def menu(self):
        return hm.kodi_menu(self, ('Pause', 'Cancel'), clock=lambda: self.now, log=self.said.append)


class MenuAgain(unittest.TestCase):
    def test_closed_by_its_own_press_it_opens_once_more(self):
        kodi = Kodi((-1, .1), (1, 3))
        self.assertEqual(kodi.menu(), 1)
        self.assertEqual(kodi.shown, [['Pause', 'Cancel']] * 2)
        self.assertEqual(kodi.said, ['nothing chosen after 0.10 s, opened once more'])

    def test_never_twice(self):
        kodi = Kodi((-1, .1), (-1, .1))
        self.assertEqual((kodi.menu(), len(kodi.shown)), (-1, 2))

    def test_a_real_cancel_stays_one(self):
        for stood in (hm.AGAIN, 1.5, 30):
            kodi = Kodi((-1, stood))
            self.assertEqual((kodi.menu(), len(kodi.shown)), (-1, 1))
            self.assertEqual(len(kodi.said), stood < 2)      # how long it stood, for the phones' number

    def test_a_choice_is_never_asked_again(self):
        for stood in (.05, 5):
            kodi = Kodi((0, stood))
            self.assertEqual((kodi.menu(), len(kodi.shown), kodi.said), (0, 1, []))

    def phone(self, windows, *answers):
        kodi, cards = Kodi(*answers), []

        class Card:
            def __init__(self, *args):
                cards.append(self)
            setProperty = setFocusId = lambda self, *args: None
            doModal = close = lambda self: None
        gui = types.SimpleNamespace(Dialog=lambda: kodi, WindowXMLDialog=Card)
        pick = hm.pick('T', '', [('Pause', 'pause')], xbmcgui=gui, xbmc=types.SimpleNamespace(getCondVisibility=lambda text: windows),
                       xbmcvfs=types.SimpleNamespace(exists=lambda path: True), path='')
        return pick, len(kodi.shown), len(cards)

    def test_library_and_notifications_get_it_on_the_phones_and_the_card_of_windows_opens_once(self):
        self.assertEqual(self.phone(False, (-1, 0), (0, 1)), (0, 2, 0))
        self.assertEqual(self.phone(True), (-1, 0, 1))

    def test_the_held_rows_of_upscaling_use_it(self):
        text = (shared_files.BOOT / 'upscale_settings.py').read_text(encoding='utf-8')
        self.assertEqual(text.count('menus.kodi_menu(dialog, labels)'), 2)
        self.assertEqual(text.count('dialog.contextmenu('), 1)      # Move to Top / Up / Down: a tap, which sends one action


if __name__ == '__main__':
    unittest.main()
