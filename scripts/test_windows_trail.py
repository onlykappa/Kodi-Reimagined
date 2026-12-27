import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import trail  # noqa: E402


class FakeXbmc:
    def __init__(self, states):
        self.states = list(states)
        self.current = self.states[0]

    def getInfoLabel(self, name):
        return {'System.CurrentWindow': self.current[0], 'System.CurrentControlID': self.current[1], 'Container.CurrentItem': '1', 'Container.NumItems': '40'}.get(name, '')

    def getCondVisibility(self, name):
        if name == 'Window.IsActive(videos)':
            return self.current[0] == 'Videos'
        return name == 'System.HasActiveModalDialog' and self.current[2]


class FakeMonitor:
    def __init__(self, xbmc):
        self.xbmc = xbmc
        self.ticks = 0

    def waitForAbort(self, seconds):
        self.ticks += 1
        if self.xbmc.states:
            self.xbmc.current = self.xbmc.states.pop(0)
            return False
        return True


class Trail(unittest.TestCase):
    def test_logs_each_change_once_and_only_ids(self):
        xbmc = FakeXbmc([('Settings', '9001', False), ('Settings', '9001', False), ('Settings', '9611', False), ('Settings', '9611', True)])
        monitor = FakeMonitor(xbmc)
        lines = []
        clock = iter(range(1000)).__next__
        trail.run(xbmc, monitor, lines.append, clock=lambda: clock() * 1.0)
        self.assertEqual(len(lines), 3)
        self.assertIn('focus 9611', lines[1])
        self.assertIn('a dialog on top', lines[2])

    def test_a_videos_window_line_says_which_item_of_how_many_without_a_title(self):
        xbmc = FakeXbmc([('Videos', '53', False)])
        lines = []
        trail.run(xbmc, FakeMonitor(xbmc), lines.append, clock=lambda: 1.0)
        self.assertIn('item 1 of 40, playable 0', lines[0])


if __name__ == '__main__':
    unittest.main()
