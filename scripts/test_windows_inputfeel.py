import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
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
        self.assertEqual((track.scale, track.room, track.limit), (1.5, 1280, 2952))
        with self.assertRaises(ValueError):
            f.touch_scroll.Track(1920, 1080, '0/950')

    def test_a_press_on_the_right_edge_holds_the_page_bar(self):
        """Owner 2026-12-21: holding click on the bar should drag only the bar, never highlight a show the pointer drifts over."""
        self.assertTrue(f.bar_press(2875, 0, 2880))          # on the bar (canvas 1902-1912) on the owner's 2880-wide screen
        self.assertTrue(f.bar_press(1900, 0, 1920))
        self.assertFalse(f.bar_press(2700, 0, 2880))         # a poster near the edge
        self.assertFalse(f.bar_press(100, 100, 100))         # no window

    def test_every_page_holds_the_bar_but_not_a_video_or_a_dialog(self):
        self.assertTrue(f.holds_bar(1900, 0, 1920, False))
        self.assertFalse(f.holds_bar(1900, 0, 1920, True))
        self.assertFalse(f.holds_bar(1500, 0, 1920, False))
        source = Path(f.__file__).read_text(encoding='utf-8')
        self.assertNotIn("if state['home']:\n                            hwnd", source.replace('\r\n', '\n'))

    def test_a_hover_never_moves_the_show_page_and_a_key_does(self):
        """Sir 2026-12-26: one page. The look the service takes, with Kodi stubbed: the pointer moving onto a row changes the focus but moves nothing; a key does."""
        kodi = {'Container.FolderPath': 'show/1', 'System.CurrentControlID': '9002', 'Container(60).CurrentItem': '1', 'Container(60).NumItems': '10'}

        class Xbmc:
            def getCondVisibility(self, condition):
                return condition in (f.SHOW_OPEN, 'Control.IsVisible(60)')

            def getInfoLabel(self, label):
                return kodi.get(label, '')
        import page_scroll
        page, hover, pointer, state = page_scroll.Page(), page_scroll.Hover(), [(10, 10)], {}

        def step(now, focus=None, item=None, at=None, scrolling=False):
            if focus:
                kodi['System.CurrentControlID'] = str(focus)
            if item:
                kodi['Container(60).CurrentItem'] = str(item)
            if at:
                pointer[0] = at
            self.assertTrue(f.page_look(Xbmc(), state, page, hover, pointer[0], now, scrolling, 1080))
            return page.target
        self.assertEqual(step(0), 0)
        self.assertEqual(step(1, focus=60, item=5, at=(900, 950)), 0)      # hovered row 5
        self.assertEqual(step(2, item=6), 762 + 6 * 232 - 1080 + 20)       # a key: the pointer rests
        self.assertEqual(step(3, item=3, at=(900, 700)), 1094)             # hovering back over a row moves nothing
        self.assertEqual(step(4, focus=9002), 0)                           # keys up to Play: the title block is back

    def test_a_finger_on_the_show_pages_bar_moves_the_page_and_kodi_gets_none_of_it(self):
        """Sir 2026-12-26: the bar is our picture, so a finger handed to Kodi moved nothing."""
        touch, went = f.TouchSwipe([]), []
        bar = f.FingerBar(touch)
        to = lambda y, press: went.append((y, press))
        touch.track(1900, 300)                                        # where the finger really is; the down message says something old
        self.assertTrue(bar.feed(0x201, 5, 5, True, 1833, 0, to))
        self.assertTrue(bar.feed(0x200, 1890, 600, True, 1833, .1, to))
        self.assertTrue(bar.feed(0x202, 1890, 600, True, 1833, .2, to))
        self.assertEqual(went, [(300, True), (600, False)])
        self.assertFalse(bar.held)
        touch.track(900, 300)                                         # in the middle of the page: not the bar
        self.assertFalse(bar.feed(0x201, 900, 300, True, 1833, 1, to))
        touch.track(1900, 300)
        self.assertFalse(bar.feed(0x201, 1900, 300, False, 1833, 2, to))   # not a show page: Kodi's own bar
        bar.feed(0x201, 1900, 300, True, 1833, 3, to)
        self.assertFalse(bar.lost(4))
        self.assertTrue(bar.lost(9))                                  # the up that never came
        self.assertFalse(bar.held)

    def test_a_finger_set_down_after_a_bar_drag_is_not_taken_for_the_bar(self):
        """A down message carries no real place; the bar drag's last place stood in for it (read from the code 2026-12-26)."""
        touch, went = f.TouchSwipe([]), []
        bar = f.FingerBar(touch)
        to = lambda y, press: went.append((y, press))
        touch.track(1900, 300)
        bar.feed(0x201, 5, 5, True, 1833, 0, to)
        bar.feed(0x202, 1900, 600, True, 1833, .1, to)
        del went[:]
        self.assertFalse(bar.feed(0x201, 1900, 600, True, 1833, 1, to))   # no move before this down
        self.assertEqual(touch.press(100, False, 1833), 'swallow')
        self.assertFalse(bar.feed(0x200, 900, 500, True, 1833, 1.1, to))  # it is in the middle: the page's stroke
        self.assertEqual(touch.move(900, 500), 'swallow')
        self.assertEqual((touch.state, touch.x0, touch.y0, went), ('held', 900, 500, []))
        self.assertEqual(touch.up(), ('click', 900, 500))
        self.assertFalse(bar.feed(0x201, 5, 5, True, 1833, 2, to))        # and one on the bar, again with no move before
        touch.press(100, False, 1833)
        self.assertTrue(bar.feed(0x200, 1890, 700, True, 1833, 2.1, to))
        self.assertEqual(went, [(700, True)])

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

    def test_a_stroke_on_the_show_page_moves_our_page(self):
        """The show page has no scroller of Kodi's: a swipe's track is the page's own content, and its moves go to page_scroll."""
        ts = f.touch_scroll
        track = ts.Track(1920, 1080, '0/3270', (1080,))
        self.assertEqual((track.room, track.limit), (1080, 2190))
        import page_scroll
        page = page_scroll.Page()
        page.measure('show', 10, [False] * 4, 1080)
        bar = ts.PageBar(page)
        bar.move(500)
        self.assertEqual((page.offset, page.target), (500, 500))
        bar.move(10 ** 6)
        self.assertEqual(page.offset, page.limit)

    def test_trackpad_messages_make_one_stroke_until_a_pause(self):
        ts = f.touch_scroll
        home = ts.PageTouch()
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
        home = f.touch_scroll.PageTouch()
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


class HomeStepsAsLive(unittest.TestCase):
    def test_only_the_show_page_is_scrolled_as_one_page(self):
        class Xbmc:
            def __init__(self, on):
                self.on = on

            def getCondVisibility(self, condition):
                return condition == self.on
        ts = f.touch_scroll
        self.assertFalse(ts.PageTouch().pannable(Xbmc('Window.IsActive(home)')))
        self.assertTrue(ts.PageTouch().pannable(Xbmc(ts.SHOW)))


class LongStroke(unittest.TestCase):
    def test_the_poll_looks_often_enough_while_rows_glide(self):      # a stroke under way: test_windows_swipe_hold
        self.assertLess(f.SCROLL_LOOK, .5)


class Quiet(unittest.TestCase):
    """While a page scrolls the watchers that can wait ask Kodi nothing (give_way.Scroll)."""
    def setUp(self):
        import give_way
        self.g, self.now = give_way, 100.0
        self.addCleanup(give_way._step.__setitem__, 0, None)
        case = self

        class Kodi:
            closing = False

            def waitForAbort(self, seconds=0):
                case.now += seconds
                return self.closing
        self.kodi = Kodi()
        self.clock = lambda: case.now
        self.calm = give_way.Scroll(self.kodi, self.clock)

    def test_no_scroll_no_extra_wait(self):
        self.assertFalse(self.calm.waitForAbort(.25))
        self.assertEqual(self.now, 100.25)

    def test_waits_until_the_page_rests(self):
        self.g.scrolled(self.clock)
        self.calm.waitForAbort(.1)
        self.assertGreaterEqual(self.now, 100 + self.g.SCROLL_HOLD)
        self.assertLess(self.now, 101)

    def test_never_held_for_good(self):
        wait = self.kodi.waitForAbort
        self.kodi.waitForAbort = lambda seconds=0: (wait(seconds), self.g.scrolled(self.clock))[0]
        self.calm.waitForAbort(.1)
        self.assertLess(self.now, 100 + self.g.SCROLL_LIMIT + 1)

    def test_kodi_closing_ends_it(self):
        self.g.scrolled(self.clock)
        self.kodi.closing = True
        self.assertTrue(self.calm.waitForAbort(.1))

    def test_watchers_that_move_a_list_or_act_on_back_do_not_wait(self):
        """Late, they would put a list the person is scrolling back on its first row, or answer Back too late."""
        text = (Path(f.__file__).parent / 'service.py').read_text(encoding='utf-8')
        for name in ('store_top', 'episode_start', 'back_guard', 'input_feel'):
            self.assertRegex(text, name + r'\.run(, args=)?\(xbmc, monitor, log')
        for name in ('trail', 'pointer_nudge', 'card_focus', 'pvr_guard'):
            self.assertRegex(text, name + r'\.run, args=\(xbmc, calm, log')


if __name__ == '__main__':
    unittest.main()
