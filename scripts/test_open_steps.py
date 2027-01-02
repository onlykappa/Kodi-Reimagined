"""The seconds from Play to the Stream or Download sheet, and to the search, are in the log step by step (Windows, 2026-12-30: up to 48 s and 27 s that no line explained)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import types
import unittest
from unittest import mock

import shared_files

sys.path.insert(0, str(shared_files.LIB))
import open_trace  # noqa: E402

WATCH = shared_files.ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py'


def ticks(*values):
    left = list(values)
    return lambda: left.pop(0)


class Line(unittest.TestCase):
    def test_each_step_the_work_and_how_busy_the_pc_was(self):
        steps = open_trace.Steps('the sheet', clock=ticks(10.0, 12.0, 20.0), worked=ticks(1.0, 1.5), busy=ticks((2.0, 100.0, 400.0), (6.0, 130.0, 440.0)))
        steps.at('copy')
        steps.at('details')
        self.assertEqual(steps.line(), 'Kodi iOS steps to the sheet: copy 2.0, details 8.0 | worked 0.5 of 10.0 s | processor 75 % busy, Kodi 10 %')

    def test_a_phone_says_only_the_steps(self):
        steps = open_trace.Steps('the search', clock=ticks(0.0, 3.0), worked=ticks(0.0, 1.0), busy=lambda: None)
        steps.at('card')
        self.assertEqual(steps.line(), 'Kodi iOS steps to the search: card 3.0 | worked 1.0 of 3.0 s')

    def test_a_short_wait_is_not_worth_a_line(self):
        steps = open_trace.Steps('the search', clock=ticks(0.0, 1.0), worked=ticks(0.0), busy=lambda: None)
        steps.at('card')
        self.assertEqual(steps.line(least=2.0), '')

    def test_the_real_clocks_answer(self):
        steps = open_trace.Steps('the sheet')
        steps.at('copy')
        self.assertIn('copy 0.', steps.line())


class Sheet(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('watch_dialog_steps', WATCH)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.said = []
        self.fakes = mock.patch.dict(sys.modules, {
            'xbmc': types.SimpleNamespace(LOGINFO=1, log=lambda text, level: self.said.append(text)),
            'xbmcvfs': types.SimpleNamespace(), 'ios_library': types.SimpleNamespace(boot_path=lambda vfs: '')})
        self.fakes.start()
        self.addCleanup(self.fakes.stop)

    def test_one_line_when_the_sheet_shows_and_none_twice(self):
        self.module._steps(new=True)
        self.module._steps('copy')
        self.module._shown()
        self.module._shown()
        self.assertEqual(len(self.said), 1)
        self.assertRegex(self.said[0], r'^Kodi iOS steps to the sheet: copy \d+\.\d, drawing \d+\.\d \| worked')

    def test_a_play_that_never_showed_a_sheet_leaves_nothing_for_the_next(self):
        self.module._steps(new=True)
        self.module._steps('copy')
        self.module._steps(new=True)
        self.module._shown()
        self.assertNotIn('copy', self.said[0])

    def test_measuring_never_stops_a_play(self):
        with mock.patch.object(open_trace, 'Steps', side_effect=OSError):
            self.module._steps(new=True)
            self.module._steps('copy')
            self.module._shown()
        self.assertEqual(self.said, [])


if __name__ == '__main__':
    unittest.main()
