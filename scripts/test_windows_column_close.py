import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import touch_scroll as ts  # noqa: E402


class Close(unittest.TestCase):
    """Seen 2026-12-26: a swipe on Home ended at one place and the next started far from it: the one press of the bar had not been taken."""
    def run_close(self, takes_on):
        presses, moves = [], []

        class Bar:
            def move(self, offset):
                self.target = offset

            def close(self):
                if getattr(self, 'target', None) is not None:
                    presses.append(self.target)
                    self.target = None

        class Xbmc:
            def getCondVisibility(self, condition):
                return True

            def getInfoLabel(self, label):
                if label.startswith('Control.GetLabel'):
                    return '%d/3000' % (500 if len(presses) >= takes_on else 100)
                return ts.TAB

        column = ts.Column.__new__(ts.Column)
        column.bar, column.xbmc, column.valid, column.ident = Bar(), Xbmc(), lambda: True, 9900
        column.track = type('T', (), {'native': 100})()
        column.shift = -400
        column.move = lambda offset: moves.append((offset, len(presses)))
        old, ts.TABS = ts.TABS, {ts.TAB: 9900}
        try:
            column.close()
        finally:
            ts.TABS = old
        return presses, moves

    def test_pressed_again_until_kodi_has_the_place_and_only_then_the_rows_go_back(self):
        presses, moves = self.run_close(2)
        self.assertEqual(presses, [500, 500])
        self.assertEqual(moves, [(100, 2)])

    def test_three_presses_at_most(self):
        self.assertEqual(self.run_close(9)[0], [500, 500, 500])


if __name__ == '__main__':
    unittest.main()
