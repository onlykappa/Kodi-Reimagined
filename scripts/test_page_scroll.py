"""The show page scrolls as one page (Sir 2026-12-26): where the service puts it (page_scroll) and how it is laid out (ui/show.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for part in ('migration/windows/service.kodi.windows.bootstrap', 'migration/windows/ui', 'migration/bundled-bootstrap/resources/lib'):
    sys.path.insert(0, str(ROOT / part))
import page_scroll  # noqa: E402
import show  # noqa: E402

ALL = [True] * 4


class Scrolling(unittest.TestCase):
    def setUp(self):
        self.page = page_scroll.Page()
        self.page.measure('a', 13, ALL, 1080)

    def test_the_page_ends_after_the_last_row_under_every_episode(self):
        self.assertEqual(self.page.content, 762 + 13 * 232 + sum(show.below_heights()) + 20)
        self.page.by(10 ** 6)
        self.assertEqual(self.page.target, self.page.content - 1080)
        self.page.by(-10 ** 6)
        self.assertEqual(self.page.target, 0)

    def test_keys_keep_the_row_in_sight_and_go_on_to_the_rows_below(self):
        self.page.follow(60, 13, ALL, False)
        bottom = 762 + 13 * 232
        self.assertEqual(self.page.target, bottom - 1080 + 20)
        self.page.follow(5304, 13, ALL, False)
        self.assertEqual(self.page.target, self.page.limit)
        self.page.follow(61, 13, ALL, False)
        self.assertEqual(self.page.target, 0)

    def test_a_swipe_is_not_undone_by_the_focus_it_left_behind(self):
        self.page.follow(60, 1, ALL, False)
        self.page.to(900)
        self.page.follow(60, 1, ALL, False)
        self.assertEqual(self.page.offset, 900)

    def test_another_show_starts_at_the_top_and_a_loading_list_keeps_the_place(self):
        self.page.to(900)
        self.page.measure('a', 0, ALL, 1080)
        self.assertEqual(self.page.offset, 900)
        self.page.measure('b', 13, ALL, 1080)
        self.assertEqual(self.page.offset, 0)

    def test_the_bar_drags_from_end_to_end(self):
        self.page.drag(0)
        self.assertEqual(self.page.offset, 0)
        self.page.drag(2000)
        self.assertEqual(self.page.offset, self.page.limit)
        top, height = self.page.thumb()
        self.assertEqual(top + height, 1070)


class NeverThrown(unittest.TestCase):
    def setUp(self):
        self.page = page_scroll.Page()
        self.page.measure('a', 8, ALL, 1080)
        self.page.to(1300)

    def test_a_row_lighting_up_in_or_after_a_stroke_leaves_the_page(self):
        """Seen 2026-12-26: at 1300, row 1 lighting up sent the page to 0 and row 8 to 1546."""
        for item in (1, 8, 2):
            self.page.follow(60, item, ALL, True)
            self.assertEqual(self.page.target, 1300)

    def test_keys_bring_a_row_into_sight_and_a_row_in_sight_moves_nothing(self):
        self.page.follow(60, 6, ALL, False)                  # row 6 (1910 to 2142) is wholly in sight at 1300
        self.assertEqual(self.page.target, 1300)
        self.page.follow(60, 2, ALL, False)                  # row 2 is above the screen
        self.assertEqual(self.page.target, 762 + 232 - 40)
        self.page.follow(60, 1, ALL, False)
        self.assertEqual(self.page.target, 0)

    def test_the_drawing_asks_kodi_only_for_what_changed(self):
        import input_feel

        class Window:
            def __init__(self):
                self.calls = []

            def getControl(self, ident):
                return self

            def __getattr__(self, name):
                return lambda *args: self.calls.append(name)
        window = Window()
        draw = input_feel.PageDraw(window)
        draw.draw(self.page)
        del window.calls[:]
        draw.draw(self.page)
        self.assertEqual(window.calls, [])
        for step in range(1, 6):
            self.page.to(1300 - step)
            draw.draw(self.page, moving=True)
        self.assertEqual(window.calls, ['setPosition'] * 5)  # one call a step while the page moves


class SteadyBar(unittest.TestCase):
    def test_the_bar_keeps_one_length(self):
        """Sir 2026-12-26: "the drag bar changes sizes alot". Loading and a hand on the page change nothing; another season changes it once."""
        page = page_scroll.Page()
        page.measure('a', 0, [False] * 4, 1080)
        self.assertEqual(page.limit, 0)                       # no bar before the first episodes
        page.measure('a', 7, ALL, 1080)
        thumb = page.thumb()
        page.measure('a', 0, [False] * 4, 1080)               # a season loading
        self.assertEqual(page.thumb(), thumb)
        page.measure('a', 13, ALL, 1080, held=True)
        self.assertEqual(page.thumb(), thumb)
        page.measure('a', 13, ALL, 1080)
        self.assertNotEqual(page.thumb(), thumb)

    def test_the_rows_are_counted_by_their_place_not_by_whether_they_are_drawn(self):
        import input_feel
        self.assertIn('Container(9531)', input_feel.ROW_THERE % (5301, 5301, 9531, 9531))
        self.assertNotIn('IsVisible', input_feel.ROW_THERE)


class Grab(unittest.TestCase):
    def test_taking_the_thumb_does_not_jump_the_page(self):
        """Board settings-21 bar: a press on the thumb keeps its place; a press beside it brings the thumb there. The thumb is never under 120."""
        page = page_scroll.Page()
        page.measure('a', 200, ALL, 1080)
        page.to(page.limit // 2)
        top, height = page.thumb()
        self.assertEqual(height, 120)
        before = page.offset
        page.grab(top + 10)
        page.drag(top + 10)
        self.assertAlmostEqual(page.offset, before, delta=page.limit / 100)
        page.grab(1060)
        page.drag(1060)
        self.assertGreater(page.offset, before)


class Layout(unittest.TestCase):
    def test_the_service_and_the_page_agree_and_nothing_slides_by_itself(self):
        self.assertEqual((page_scroll.LIST_TOP, list(page_scroll.BELOW), page_scroll.ROW_H), (show.LIST_TOP, show.below_heights(), show.ROW_H))
        import episode_fit
        self.assertEqual((episode_fit.LIST_TOP, episode_fit.ROWS_AT), (show.LIST_TOP, show.ROWS_GROUP))
        page = show.show_list(ET.fromstring(show.p.video_nav('<window/>')))
        self.assertEqual((page.get('type'), page.get('id'), page.findtext('left')), ('group', '9900', str(page_scroll.LEFT)))
        self.assertEqual([a for a in page.findall('animation') if a.get('effect') == 'slide'], [])
        root = ET.fromstring('<window><controls/></window>')
        root.find('controls').append(page)
        show.add_bars(root)
        self.assertEqual(show.find(root, page_scroll.BAR).get('type'), 'image')
        self.assertIsNone(show.find(page, 60).find('pagecontrol'))
        for ident in (60, 52):     # seen in Kodi 2026-12-26: a list laid out 928 high scrolled inside itself after its 4th row, whatever its height was set to later
            self.assertEqual(show.find(page, ident).findtext('height'), str(show.BODY_HEIGHT))


if __name__ == '__main__':
    unittest.main()
