import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import pointer_nudge as pn  # noqa: E402


class Changed(unittest.TestCase):
    def test_only_a_changed_non_empty_result_counts(self):
        self.assertFalse(pn.changed(None, (0, 12, 0)))
        self.assertFalse(pn.changed((0, 12, 0), (0, 12, 0)))
        self.assertTrue(pn.changed((0, 12, 0), (0, 20, 0)))
        self.assertFalse(pn.changed((0, 12, 0), (0, 0, 0)))


class Run(unittest.TestCase):
    def test_nudges_once_when_the_list_changes_and_the_person_is_present(self):
        class Xbmc:
            def __init__(self):
                self.counts = [(0, 5, 0), (0, 5, 0), (0, 9, 0), (0, 9, 0)]
                self.step = 0

            def getCondVisibility(self, name):
                if name.startswith('Window.IsActive'):
                    return True
                return False                      # System.IdleTime(6) is false: input a moment ago

            def getInfoLabel(self, name):
                ident = int(name.split('(')[1].split(')')[0])
                return str(self.counts[min(self.step, len(self.counts) - 1)][(5200, 5201, 5202).index(ident)])

        class Monitor:
            def __init__(self, xbmc):
                self.xbmc = xbmc

            def waitForAbort(self, seconds):
                self.xbmc.step += 1 if self.xbmc.getInfoLabel('Container(5200).NumItems') is not None else 0
                return self.xbmc.step > 5

        xbmc = Xbmc()
        done = []
        lines = []
        pn.run(xbmc, Monitor(xbmc), lines.append, doit=lambda: done.append(1) or True)
        self.assertEqual(len(done), 1)
        self.assertEqual(len(lines), 1)


if __name__ == '__main__':
    unittest.main()
