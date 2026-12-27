import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration' / 'windows' / 'service.kodi.windows.bootstrap'))
import showtop


class Kodi:
    def __init__(self, show, placed=False):
        self.show, self.placed, self.ran = show, placed, []

    def getCondVisibility(self, condition):
        return self.placed if condition == showtop.PLACED else self.show

    def executebuiltin(self, command):
        self.ran.append(command)


class TimedFocus(unittest.TestCase):
    def test_a_show_page_gets_the_move(self):
        kodi = Kodi(True)
        self.assertTrue(showtop.focus('9002', kodi))
        self.assertEqual(kodi.ran, ['SetFocus(9002)'])

    def test_a_page_already_on_play_is_left_alone(self):
        kodi = Kodi(True, placed=True)
        self.assertFalse(showtop.focus('9001', kodi))
        self.assertEqual(kodi.ran, [])

    def test_any_other_list_keeps_its_focus(self):
        kodi = Kodi(False)
        self.assertFalse(showtop.focus('9002', kodi))
        self.assertEqual(kodi.ran, [])

    def test_no_page_moves_focus_blindly_on_a_timer(self):
        for name in ('show.py', 'column.py'):
            text = (ROOT / 'migration' / 'windows' / 'ui' / name).read_text(encoding='utf-8')
            self.assertNotRegex(text, r'AlarmClock\(KodiWin\w+,SetFocus')


if __name__ == '__main__':
    unittest.main()
