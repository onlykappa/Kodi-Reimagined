"""A swipe on the show page lasts as long as the finger does: nothing is asked of Kodi mid-stroke, so what was read before it must not go stale."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import time
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
BOOT = Path(__file__).resolve().parents[1] / 'migration' / 'windows' / 'service.kodi.windows.bootstrap'
sys.path.insert(0, str(BOOT))
import touch_scroll


class Kodi:
    def __init__(self):
        self.front, self.asked = True, []

    def getCondVisibility(self, cond):
        self.asked.append(cond)
        return self.front


class Hold(unittest.TestCase):
    def setUp(self):
        self.kodi, self.touch = Kodi(), touch_scroll.HomeTouch()
        self.touch.snapshot = (touch_scroll.SHOW_BAR, '0/3000', time.perf_counter() - 2)

    def fresh(self):
        return self.touch.snapshot and time.perf_counter() - self.touch.snapshot[2] < .5

    def test_a_held_snapshot_stays_fresh_on_the_show_page(self):
        self.touch.hold(self.kodi)
        self.assertTrue(self.fresh())
        self.assertEqual(self.touch.snapshot[:2], (touch_scroll.SHOW_BAR, '0/3000'))

    def test_the_page_is_asked_about_rarely_not_every_time(self):
        for _ in range(5):
            self.touch.hold(self.kodi)
        self.assertEqual(self.kodi.asked, [touch_scroll.SHOW])

    def test_leaving_the_page_or_a_card_ends_the_stroke(self):
        self.touch.hold(self.kodi)
        self.kodi.front = False                       # SHOW is false on another window and under a modal card
        self.touch.asked -= touch_scroll.HOLD_ASK
        self.touch.hold(self.kodi)
        self.assertIsNone(self.touch.snapshot)        # drive()'s valid() is false from here
        self.kodi.front = True
        self.touch.hold(self.kodi)
        self.assertIsNone(self.touch.snapshot)        # and it does not come back inside the same stroke
        self.assertIn('!System.HasModalDialog', touch_scroll.SHOW)

    def test_any_other_page_and_no_page_are_left_alone(self):
        self.touch.snapshot = None
        self.touch.hold(self.kodi)
        self.assertIsNone(self.touch.snapshot)
        old = (9900, 'x', 1.0)
        self.touch.snapshot = old
        self.touch.hold(self.kodi)
        self.assertEqual((self.touch.snapshot, self.kodi.asked), (old, []))

    def test_the_poll_holds_it_mid_stroke(self):
        source = (BOOT / 'input_feel.py').read_text(encoding='utf-8')
        self.assertRegex(source, r"if state\['show'\] and \(scroll\.active or state\['page_bar'\]\):\s+if scroll\.active:\s+try:\s+scroll\.hold\(xbmc\)")


if __name__ == '__main__':
    unittest.main()
