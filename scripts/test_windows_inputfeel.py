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

    def test_blocked_tap_is_a_click_at_the_finger(self):
        # Owner 2026-12-21: on the player and other pop-ups a tap registered but Play/Pause and Back did nothing. A passed-through touch button message
        # carries the pointer's last position, so Kodi clicked there. The tap is now replayed at the finger, as on the pages.
        t, out = self.make()
        self.assertEqual(t.down(10, 10, 100, True), 'swallow')
        self.assertEqual(t.move(12, 13), 'swallow')
        self.assertEqual(t.up(), ('click', 10, 10))
        self.assertEqual(out, [])

    def test_blocked_drag_is_a_real_press_and_release_at_the_finger(self):
        t, out = self.make()
        self.assertEqual(t.down(10, 10, 100, True), 'swallow')
        self.assertEqual(t.move(10, 400), ('press', 10, 10))     # a seek bar or slider still gets a drag
        self.assertEqual(t.move(10, 500), 'pass')
        self.assertEqual(t.up()[0], 'release')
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


class DirectHomeSwipe(unittest.TestCase):
    def test_home_vertical_never_emits_focus_or_click(self):
        out = []
        t = f.TouchSwipe(out)
        t.continuous = True
        t.track(1200, 1600)
        t.press(230, False, 2750)
        for y in [1300, 650, 75, 750, 1650]:
            self.assertEqual(t.move(1190, y), 'swallow')
        self.assertEqual((t.axis, t.up(), out), ('v', 'swallow', []))

    def test_horizontal_still_moves_by_row_step(self):
        out = []
        t = f.TouchSwipe(out)
        t.continuous = True
        t.down(700, 350, 100, False)
        t.move(480, 315)
        self.assertEqual((t.axis, out), ('h', ['Right', 'Right']))

    def test_screen_scale_and_knob_without_screen_scan(self):
        track = f.touch_scroll.Track(2880, 1920, '665/4232')
        self.assertEqual((track.scale, track.room, track.limit, track.y(665)), (1.5, 1160, 3072, 698))
        with self.assertRaises(ValueError):
            f.touch_scroll.Track(1920, 1080, '0/950')

    def test_home_redraws_every_frame_only_while_a_stroke_scrolls_it(self):
        """PresentMon 2026-12-21: Home drew ~10 frames a second during a swipe; a full-canvas pulse shown only during a stroke kept it at 45-50 on the owner's #196."""
        import importlib.util, xml.etree.ElementTree as ET
        spec = importlib.util.spec_from_file_location('windows_home_ui', Path(__file__).resolve().parents[1] / 'migration/windows/ui/home.py')
        home = importlib.util.module_from_spec(spec); spec.loader.exec_module(home)
        node = ET.fromstring(home.touch_keepalive())
        self.assertEqual(node.findtext('visible'), '!String.IsEmpty(Window(Home).Property(Windows.TouchScroll))')   # set by touch_scroll only during a stroke
        self.assertEqual((node.findtext('width'), node.findtext('height')), ('1920', '1280'))                           # the whole canvas, also on 3:2
        self.assertEqual(node.find('animation').get('pulse'), 'true')
        self.assertEqual(node.find('texture').get('colordiffuse'), '01FFFFFF')
        self.assertIn(home.touch_keepalive(), home.home_xml(fixture=True))

    def test_a_press_on_the_right_edge_holds_the_page_bar(self):
        """Owner 2026-12-21: holding click on the bar should drag only the bar, never highlight a show the pointer drifts over."""
        self.assertTrue(f.bar_press(2875, 0, 2880))          # on the bar (canvas 1902-1912) on the owner's 2880-wide screen
        self.assertTrue(f.bar_press(1900, 0, 1920))
        self.assertFalse(f.bar_press(2700, 0, 2880))         # a poster near the edge
        self.assertFalse(f.bar_press(100, 100, 100))         # no window

    def test_the_mouse_door_waits_for_the_pointer_to_really_move(self):
        """Owner 2026-12-21: a tap that opened a show left the pointer over the mouse door and the page jumped to the first episode."""
        live = f.PointerLive()
        self.assertIsNone(live.update('show/1', (500, 900), 9))          # page opens with the pointer resting where the tap left it
        self.assertIsNone(live.update('show/1', (503, 902), 9))          # a few pixels of jitter is not a move
        self.assertIsNone(live.update('show/1', (900, 400), .1))         # a finger moved it: re-anchor, still not live
        self.assertIsNone(live.update('show/1', (900, 400), 2))
        self.assertTrue(live.update('show/1', (950, 420), 2))            # the mouse or trackpad moved it
        self.assertIsNone(live.update('show/1', (10, 10), 2))            # stays live on this page
        self.assertFalse(live.update('show/2', (10, 10), 2))             # the next show starts closed again
        self.assertIsNone(live.update(None, (300, 300), 2))
        self.assertEqual(f.POINTER_LIVE, 'Windows.PointerLive')

    def test_the_canvas_is_the_one_the_skin_declares(self):
        """Owner 2026-12-20 (#196, 3:2 screen): the package declared only 1080, so the scroller's 1280 guess dragged the bar to the wrong place at the end of a swipe."""
        ts = f.touch_scroll
        only = '<res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" />'
        both = only + '<res aspect="3:2" default="false" folder="1080i" width="1920" height="1280" /><res aspect="9:16" folder="portrait" width="1080" height="1920" />'
        self.assertEqual(ts.declared(only), (1080,))
        self.assertEqual(ts.declared(both), (1080, 1280))
        self.assertEqual(ts.declared(''), (1080,))
        self.assertEqual(ts.Track(2880, 1920, '665/4232', ts.declared(only)).scale, 1920 / 1080)
        self.assertEqual(ts.Track(2880, 1920, '665/4232', ts.declared(both)).scale, 1.5)

    def test_show_page_track_uses_the_page_and_its_bar(self):
        """The show page's grouplist is the canvas high and its bar 9990 runs from y 130 to 10 above the bottom (ui/show.py): 1080 / 940 on 16:9, 1280 / 1140 on 3:2."""
        ts = f.touch_scroll
        track = ts.Track(1920, 1080, '0/3270', (1080,), ts.SHOW_LESS, ts.SHOW_BAR_LESS)
        self.assertEqual((track.room, track.limit, track.x), (1080, 2190, 1907))
        self.assertEqual(track.y(0), round(130 + 540 * 940 / 3270))           # the nib's centre at the top
        self.assertEqual(track.y(2190), round(130 + 2730 * 940 / 3270))       # and at the bottom: the bar's end less half a nib
        self.assertEqual(track.y(2190) + round(1080 * 940 / 3270 / 2), 130 + 940)
        tall = ts.Track(2880, 1920, '0/3270', (1080, 1200, 1280), ts.SHOW_LESS, ts.SHOW_BAR_LESS)   # owner's 3:2 screen
        self.assertEqual((tall.room, tall.limit, tall.scale), (1280, 1990, 1.5))
        self.assertEqual(tall.y(1990), round((130 + (1990 + 640) * 1140 / 3270) * 1.5))
        home = ts.Track(2880, 1920, '0/3870', (1080, 1200, 1280))                                    # Home is unchanged: the canvas less its header
        self.assertEqual(home.room, 1160)

    def test_trackpad_messages_make_one_stroke_until_a_pause(self):
        ts = f.touch_scroll
        home = ts.HomeTouch()
        home.wheel(1, -40, 0)
        home.wheel(1, -40, .01)
        first = home.queue.get_nowait()
        self.assertTrue(first.wheel)
        self.assertEqual(first.points[-1][1], -80 * ts.WHEEL_PX)                # wheel down: the page goes up, as a finger moving up
        home.wheel(1, 30, .01 + ts.WHEEL_END + .05)                             # after a pause: a new stroke, the old one ends without glide
        second = home.queue.get_nowait()
        self.assertIsNot(first, second)
        self.assertIsNotNone(first.lift)
        self.assertEqual(first.velocity(), 0)
        self.assertEqual(second.points[-1][1], 30 * ts.WHEEL_PX)

    def test_a_trackpad_stroke_ends_on_its_own(self):
        from unittest.mock import Mock
        ts = f.touch_scroll
        stroke = ts.Stroke(1, 0)
        stroke.wheel = True
        stroke.add(.01, -120)
        clock = iter([.02, .05, .2, .21]).__next__
        result = ts.drive(stroke, ts.Track(1920, 1080, '500/4000', (1080,)), Mock(), lambda: True, lambda: None, clock)
        self.assertIsNotNone(stroke.lift)
        self.assertEqual(result[-1], 620)

    def test_flick_eases_and_stop_tap_cancels(self):
        home = f.touch_scroll.HomeTouch()
        home.press(1, 0)
        home.move(-70, .03)
        home.move(-170, .06)
        home.release(.063)
        stroke = home.queue.get_nowait()
        self.assertTrue(home.queue.empty())
        self.assertLess(stroke.sample(.1)[0], -170)
        self.assertTrue(stroke.sample(3)[1])
        self.assertTrue(home.press(1, .15))
        self.assertTrue(stroke.cancelled)
        self.assertFalse(home.press(1, .18))

    def test_rapid_lift_keeps_distance_and_closes(self):
        from unittest.mock import Mock
        ts = f.touch_scroll
        gesture = ts.Stroke(1, 0)
        gesture.add(.015, -42)
        gesture.lift = .1  # finger stationary before lift, no momentum
        track = ts.Track(2880, 1920, '10/3870')
        bar = Mock()
        result = ts.drive(gesture, track, bar, lambda: True, self.fail, lambda: .11)
        bar.move.assert_called_once_with(38)
        bar.close.assert_called_once()
        self.assertEqual(result[-1], 38)

    def test_layout_offset_is_reversible_and_keeps_total(self):
        from unittest.mock import Mock
        ts = f.touch_scroll
        col = ts.Column.__new__(ts.Column)
        col.lead, col.tail, col.bar = Mock(), Mock(), Mock()
        col.track = ts.Track(2880, 1920, '10/3870')
        col.shift, col.valid = 0, lambda: False
        col.move(400)
        col.lead.setPosition.assert_called_with(0, -411)
        col.tail.setPosition.assert_called_with(0, 369)
        col.close()
        col.lead.setPosition.assert_called_with(0, -21)
        col.tail.setPosition.assert_called_with(0, -21)
        col.bar.move.assert_not_called()


if __name__ == '__main__':
    unittest.main()
