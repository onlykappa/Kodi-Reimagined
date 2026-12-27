"""The script that puts a show page on its title block after the page has loaded (PC 2026-12-12: from Home the page opened scrolled down to the episodes)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('windows_showtop', ROOT / 'migration/windows/service.kodi.windows.bootstrap/showtop.py')
showtop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(showtop)


class Xbmc:
    def __init__(self, loaded_after, in_title=False, leave_at=None):
        self.polls, self.loaded_after, self.in_title, self.leave_at, self.built = 0, loaded_after, in_title, leave_at, []

    def getCondVisibility(self, cond):
        if cond == 'Window.IsActive(videos)':
            self.polls += 1
            return self.leave_at is None or self.polls < self.leave_at
        if cond == showtop.CONTENT:
            return self.polls > self.loaded_after
        if cond == showtop.IN_TITLE:
            return self.in_title
        return False

    def executebuiltin(self, text):
        self.built.append(text)


class Monitor:
    def waitForAbort(self, seconds):
        return False


class ShowTop(unittest.TestCase):
    def clock(self):
        t = {'now': 0.0}
        def now():
            t['now'] += 0.1
            return t['now']
        return now

    def test_a_page_that_loads_late_is_still_moved_to_play(self):
        x = Xbmc(loaded_after=30)                                   # the page appears after about 9 s
        self.assertTrue(showtop.run(x, Monitor(), self.clock(), wait=20.0))
        self.assertEqual(x.built, ['SetFocus(9001)', 'SetFocus(9002)', showtop.SETTLED])      # the cover is lifted after the scroll

    def test_a_page_already_on_the_title_block_is_left_alone(self):
        x = Xbmc(loaded_after=3, in_title=True)
        self.assertFalse(showtop.run(x, Monitor(), self.clock()))
        self.assertEqual(x.built, [showtop.SETTLED])                # nothing moved, the cover (if any) is lifted

    def test_a_page_that_never_loads_or_is_left_does_nothing(self):
        self.assertFalse(showtop.run(Xbmc(loaded_after=10 ** 6), Monitor(), self.clock(), wait=2.0))
        x = Xbmc(loaded_after=10 ** 6, leave_at=3)
        self.assertFalse(showtop.run(x, Monitor(), self.clock()))
        self.assertEqual(x.built, [])


if __name__ == '__main__':
    unittest.main()
