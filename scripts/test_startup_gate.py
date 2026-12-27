import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migration', 'bundled-bootstrap', 'resources', 'lib'))
import startup_gate as g


class Gate(unittest.TestCase):
    def test_waits_for_set_up_then_the_quiet_time(self):
        ticks = []
        ready = lambda: len(ticks) >= 5
        self.assertTrue(g.settled(lambda s: ticks.append(s) or False, ready, lambda: None, delay=3))
        self.assertEqual(len(ticks), 7)   # ready from the 5th second, then 3 quiet seconds

    def test_a_sports_page_opened_a_moment_ago_holds_the_work_back(self):
        ticks = []
        age = lambda: 10 if len(ticks) < 20 else 200   # a Sports page was opened 10 s ago, then left alone
        self.assertTrue(g.settled(lambda s: ticks.append(s) or False, lambda: True, age, delay=2))
        self.assertEqual(len(ticks), 21)   # held until the 20th second, then 2 quiet seconds

    def test_it_starts_anyway_after_the_limit(self):
        ticks = []
        self.assertTrue(g.settled(lambda s: ticks.append(s) or False, lambda: False, lambda: None, delay=5, limit=30))
        self.assertEqual(len(ticks), 30)

    def test_an_ending_app_never_starts_the_work(self):
        ran = []
        g.after(lambda s: True, lambda: True, lambda: None, 1, lambda: ran.append(1))()
        self.assertEqual(ran, [])

    def test_after_passes_its_arguments_through(self):
        got = []
        g.after(lambda s: False, lambda: True, lambda: None, 1, lambda *a, **k: got.append((a, k)))(1, 2, x=3)
        self.assertEqual(got, [((1, 2), {'x': 3})])


class Calm(unittest.TestCase):
    class Real:
        def __init__(self, ending_at=None):
            self.waits, self.ending_at = [], ending_at
        def waitForAbort(self, t=0):
            self.waits.append(t)
            return self.ending_at is not None and len(self.waits) >= self.ending_at
        def abortRequested(self):
            return False

    def test_a_wait_is_held_while_a_sports_page_is_open(self):
        open_for = [3]
        def focus():
            open_for[0] -= 1
            return open_for[0] >= 0
        real = self.Real()
        self.assertFalse(g.Calm(real, focus).waitForAbort(20))
        self.assertEqual(real.waits, [20, 0.5, 0.5, 0.5])   # its own wait, then held until the page closed

    def test_no_hold_when_no_sports_page_is_open(self):
        real = self.Real()
        self.assertFalse(g.Calm(real, lambda: False).waitForAbort(5))
        self.assertEqual(real.waits, [5])

    def test_the_hold_is_bounded_so_the_work_is_never_stopped_for_good(self):
        real = self.Real()
        g.Calm(real, lambda: True, limit=3, step=0.5).waitForAbort(1)
        self.assertEqual(len(real.waits), 1 + 6)

    def test_an_ending_app_wakes_a_held_wait_and_the_monitor_calls_pass_through(self):
        real = self.Real(ending_at=3)
        self.assertTrue(g.Calm(real, lambda: True).waitForAbort(1))
        self.assertFalse(g.Calm(real, lambda: True).abortRequested())

    def test_every_sports_window_is_named_in_the_condition(self):
        import re
        pages = sorted(re.findall(r"^WINDOW\w* *= *'(IOSSports\w*\.xml)'", ''.join(open(os.path.join(os.path.dirname(g.__file__), n), encoding='utf-8').read() for n in os.listdir(os.path.dirname(g.__file__)) if n.startswith('sports_') and n.endswith('_page.py')), re.M))
        self.assertTrue(pages)
        for page in pages:
            self.assertIn(page, g.SPORTS_WINDOWS)


class SportsNow(unittest.TestCase):
    def test_open_or_just_opened_counts(self):
        class W:
            def __init__(self, seen):self.seen = seen
            def getProperty(self, key):return self.seen
        self.assertTrue(g.sports_now(lambda: True, W(''), lambda: 100))
        self.assertTrue(g.sports_now(lambda: False, W('97'), lambda: 100))      # asked 3 s ago, skin still loading
        self.assertFalse(g.sports_now(lambda: False, W('80'), lambda: 100))     # long ago
        self.assertFalse(g.sports_now(lambda: False, W(''), lambda: 100))
        self.assertFalse(g.sports_now(lambda: False, W('x'), lambda: 100))      # never raises


if __name__ == '__main__':
    unittest.main()
