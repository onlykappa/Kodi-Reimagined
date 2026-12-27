import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import pvr_guard as pg  # noqa: E402


class PvrGuard(unittest.TestCase):
    def test_detects_the_stock_notice(self):
        self.assertTrue(pg.is_pvr_box('No PVR add-on enabled', '', ()))
        self.assertTrue(pg.is_pvr_box('Heading', 'Localized text', ('Localized text',)))

    def test_other_boxes_are_left_alone(self):
        self.assertFalse(pg.is_pvr_box('Playback failed', 'Could not play', ('x',)))
        self.assertFalse(pg.is_pvr_box('', '', ('',)))

    def test_run_closes_the_box_once_and_logs_no_text(self):
        class X:
            cmds = []
            def getLocalizedString(s, i):
                return 'str%d' % i
            def getCondVisibility(s, n):
                return True
            def getInfoLabel(s, n):
                return 'No PVR add-on enabled' if n.endswith('(1)') else ''
            def executebuiltin(s, c):
                s.cmds.append(c)

        class M:
            n = 0
            def waitForAbort(s, t):
                s.n += 1
                return s.n > 2
        x, lines = X(), []
        pg.run(x, M(), lines.append)
        self.assertEqual(x.cmds, ['Dialog.Close(okdialog,true)'])
        self.assertNotIn('enabled', lines[0].replace('no PVR add-on', ''))


if __name__ == '__main__':
    unittest.main()
