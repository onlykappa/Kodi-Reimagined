import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))


class LiveOrder(unittest.TestCase):
    def games(self, clocks):
        return [{'id': 'a', 'league': 'NBA', 'start': 10, 'clock': clocks[0]}, {'id': 'b', 'league': 'NHL', 'start': 5, 'clock': 1},
                {'id': 'c', 'league': 'NBA', 'start': 7, 'clock': clocks[1]}]

    def test_desktop_order_ignores_clocks_and_sources(self):
        try:
            import sports_live
        except Exception as error:
            self.skipTest('xbmc not importable: %r' % (error,))
        with mock.patch.object(sports_live.os, 'name', 'nt'):
            one = [g['id'] for g in sports_live.grouped(self.games((9, 1)))]
            two = [g['id'] for g in sports_live.grouped(list(reversed(self.games((1, 9)))))]
        self.assertEqual(one, two)
        self.assertEqual(one, ['b', 'c', 'a'])


if __name__ == '__main__':
    unittest.main()
