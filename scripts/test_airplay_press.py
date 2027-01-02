"""One press of Play on TV counts once (Sir, 2027-01-01: "if i press it too many time it bug"): nothing showed for 5.5 s, the icon was pressed three times, and three sends ran at once."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import shared_files

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(shared_files.LIB))
import playontv_ui as pt  # noqa: E402


class Home(object):
    def __init__(self):
        self.props = {}

    def getProperty(self, key):
        return self.props.get(key, '')

    def setProperty(self, key, value):
        self.props[key] = value

    def clearProperty(self, key):
        self.props.pop(key, None)


class OnePress(unittest.TestCase):
    """start() without a video playing is the AirPlay test: a made-up one stands for everything a press begins."""
    def setUp(self):
        self.home, self.ran, self.go = Home(), [], threading.Event()
        kodi = types.SimpleNamespace(Player=lambda: types.SimpleNamespace(isPlayingVideo=lambda: False), log=lambda *a: None, LOGINFO=1)
        for patcher in (mock.patch.dict(sys.modules, {'xbmc': kodi, 'xbmcgui': types.SimpleNamespace(Window=lambda ident: self.home)}), mock.patch.object(pt, 'test', self.sending)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(self.go.set)

    def sending(self):
        self.ran.append(1)
        self.go.wait(10)

    def press(self):
        script = threading.Thread(target=pt.start, daemon=True)
        script.start()
        return script

    def until(self, true):
        end = time.monotonic() + 5
        while not true() and time.monotonic() < end:
            time.sleep(0.01)
        self.assertTrue(true())

    def test_three_presses_begin_one_send(self):
        first = self.press()
        self.until(lambda: self.ran)
        for again in (self.press(), self.press()):
            again.join(2)
            self.assertFalse(again.is_alive())
        self.assertEqual(self.ran, [1])
        self.go.set()
        first.join(5)
        self.assertEqual(self.home.props, {})      # it ended: the next press counts
        self.press().join(5)
        self.assertEqual(self.ran, [1, 1])

    def test_a_send_that_failed_leaves_nothing_behind(self):
        with mock.patch.object(pt, 'test', side_effect=ValueError):
            self.assertRaises(ValueError, pt.start)
        self.assertEqual(self.home.props, {})

    def test_a_script_kodi_ended_does_not_block_the_icon(self):
        self.go.set()
        self.home.setProperty(pt.PILL + 'press', '%d' % (time.time() - pt.ALIVE - 1))
        pt.start()
        self.assertEqual(self.ran, [1])

    def test_a_long_wait_on_the_card_still_counts(self):
        with mock.patch.object(pt, 'ALIVE', 1.0), mock.patch.object(pt, 'PRESS_BEAT', 0.05), mock.patch.object(pt.time, 'time', lambda real=time.time: real()):
            self.press()
            self.until(lambda: self.ran)
            time.sleep(2.5)
            self.press().join(2)
        self.assertEqual(self.ran, [1])

    def test_once_the_film_is_on_the_tv_a_press_opens_its_page_and_after_stop_it_counts_at_once(self):
        with mock.patch.object(pt, 'PRESS_BEAT', 0.02):
            self.press()
            self.until(lambda: self.ran)
            self.home.setProperty(pt.PILL + 'beat', '%d' % time.time())
            self.until(lambda: not self.home.getProperty(pt.PILL + 'press'))
            self.press().join(2)
            self.assertEqual((self.ran, self.home.getProperty(pt.PILL + 'open')), ([1], '1'))
            self.home.clearProperty(pt.PILL + 'beat')      # Stop: the first script still cleans up
            self.press()
            self.until(lambda: len(self.ran) == 2)


if __name__ == '__main__':
    unittest.main()
