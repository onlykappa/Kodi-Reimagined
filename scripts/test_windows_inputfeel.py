import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import input_feel as f  # noqa: E402


class Wheel(unittest.TestCase):
    def test_mouse_notches_all_pass(self):
        w = f.WheelFilter()
        self.assertTrue(all(w.feed(-120, t) for t in (0, 5, 10, 15)))

    def test_touchpad_swipe_is_a_few_rows_not_one_per_message(self):
        w = f.WheelFilter()
        passed = sum(w.feed(-12, t * 8) for t in range(100))   # 100 messages of 12 units over 800 ms
        self.assertEqual(passed, 4)
        self.assertLess(passed, 100 // 10)

    def test_rows_are_rate_limited(self):
        w = f.WheelFilter(step=100, gap=110)
        self.assertEqual([w.feed(-60, t) for t in (0, 1, 2, 3)], [False, True, False, False])
        self.assertTrue(w.feed(-60, 200))

    def test_direction_change_restarts(self):
        w = f.WheelFilter(step=100, gap=0)
        self.assertFalse(w.feed(-60, 0))
        self.assertFalse(w.feed(60, 1))
        self.assertTrue(w.feed(60, 2))


class Touch(unittest.TestCase):
    def make(self):
        out = []
        return f.TouchSwipe(out), out

    def test_tap_becomes_a_click_at_the_touch_point(self):
        t, out = self.make()
        self.assertEqual(t.down(100, 200, 160, False), 'swallow')
        self.assertEqual(t.move(105, 204), 'swallow')
        self.assertEqual(t.up(), ('click', 100, 200))
        self.assertEqual(out, [])

    def test_drag_up_moves_down_one_row_per_step(self):
        t, out = self.make()
        t.down(500, 900, 100, False)
        for y in range(890, 480, -10):
            self.assertEqual(t.move(500, y), 'swallow')
        self.assertEqual(out, ['Down'] * 4)
        self.assertEqual(t.up(), 'swallow')

    def test_drag_down_and_sideways(self):
        t, out = self.make()
        t.down(500, 500, 100, False)
        t.move(500, 750)
        self.assertEqual(out, ['Up', 'Up'])
        t.up()
        t2, out2 = self.make()
        t2.down(500, 500, 100, False)
        t2.move(250, 505)
        self.assertEqual(out2, ['Right', 'Right'])

    def test_blocked_touch_passes_everything(self):
        t, out = self.make()
        self.assertEqual(t.down(10, 10, 100, True), 'pass')
        self.assertEqual(t.move(10, 400), 'pass')
        self.assertEqual(t.up(), 'pass')
        self.assertEqual(out, [])

    def test_long_press_goes_to_the_finger_before_the_right_click(self):
        t, _ = self.make()
        t.down(40, 60, 100, False)
        self.assertEqual(t.right_down(), ('move', 40, 60))
        self.assertEqual(t.up(), 'swallow')

    def test_touch_signature(self):
        self.assertTrue(f.touch_event(0xFF515780))
        self.assertFalse(f.touch_event(0xFF515700))   # pen
        self.assertFalse(f.touch_event(0))

    def test_injected_touch_events_are_seen_but_plain_moves_and_our_clicks_are_not(self):
        self.assertTrue(f.relevant(0x200, 0x1, 0xFF515790))     # touch move, as logged on the PC
        self.assertTrue(f.relevant(0x201, 0x1, 0xFF515791))     # touch down
        self.assertTrue(f.relevant(0x20A, 0x0, 0))              # touchpad wheel
        self.assertFalse(f.relevant(0x20A, 0x1, 0))             # injected wheel
        self.assertFalse(f.relevant(0x200, 0x0, 0))             # plain mouse move
        self.assertFalse(f.relevant(0x201, 0x1, 0))             # our replayed click

    def test_the_down_uses_the_last_move_position_not_the_stale_one_of_the_button_message(self):
        t, out = self.make()
        t.move(1045, 79)                              # real finger position, logged just before the down
        self.assertEqual(t.press(100, False), 'swallow')   # the button message itself said (2072, 1260): never used
        self.assertEqual(t.up(), ('click', 1045, 79))

    def test_drag_origin_is_the_tracked_position(self):
        t, out = self.make()
        t.track(500, 900)
        t.press(100, False)
        t.move(500, 790)
        self.assertEqual(out, ['Down'])

    def test_touch_at_the_right_edge_passes_through(self):
        t, _ = self.make()
        t.track(2800, 500)
        self.assertEqual(t.press(100, False, right_limit=2750), 'pass')

    def test_input_struct_has_the_size_sendinput_accepts(self):
        import ctypes
        _, INPUT = f.input_structs()
        self.assertEqual(ctypes.sizeof(INPUT), 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)


if __name__ == '__main__':
    unittest.main()
