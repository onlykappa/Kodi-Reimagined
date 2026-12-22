import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import show_watch as sw  # noqa: E402


class Decide(unittest.TestCase):
    def test_episodes_present_is_ok(self):
        self.assertEqual(sw.decide(0, 3, 9, False, False), 'ok')

    def test_waits_for_the_seasons_and_the_list(self):
        self.assertEqual(sw.decide(0, 0, 0, False, False), 'wait')
        self.assertEqual(sw.decide(2, 3, 0, False, False), 'wait')
        self.assertEqual(sw.decide(9, 3, 0, True, False), 'wait')

    def test_recovers_once_after_the_wait(self):
        self.assertEqual(sw.decide(4, 3, 0, False, False), 'wait')          # PC #122: a big season gets longer than 3 s (it fills in 7.5 s)
        self.assertEqual(sw.decide(7, 3, 0, False, False), 'wait')
        self.assertEqual(sw.decide(9, 3, 0, False, False), 'recover')    # PC #133: was 20 s of nothing
        self.assertEqual(sw.decide(30, 3, 0, False, True), 'wait')

    def test_a_small_season_recovers_early_a_big_one_keeps_the_wait(self):
        self.assertEqual(sw.decide(1, 3, 0, False, False, 9), 'wait')
        self.assertEqual(sw.decide(2.5, 3, 0, False, False, 9), 'recover')    # build 152 rerun: Severance S1 (9) and Game of Thrones S1 (10) took 8 s for nothing
        self.assertEqual(sw.decide(2.5, 3, 0, False, False, 830), 'wait')     # PC #122: a big season is not fetched twice at once
        self.assertEqual(sw.decide(9, 3, 0, False, False, 830), 'recover')
        self.assertEqual(sw.decide(2.5, 3, 0, False, False, 0), 'wait')       # count unknown: the old wait
        self.assertEqual(sw.decide(2.5, 3, 0, True, False, 9), 'wait')        # still updating: never early
        self.assertEqual(sw.decide(2.5, 3, 0, False, True, 9), 'wait')        # already recovered once


class TopGuard(unittest.TestCase):
    def run_guard(self, stuck_pattern):
        steps, calls = [], []

        class Monitor:
            def __init__(self):
                self.n = 0

            def waitForAbort(self, seconds):
                self.n += 1
                return self.n > len(stuck_pattern) + 2

        class Xbmc:
            def __init__(self):
                self.i = 0

            def getCondVisibility(self, cond):
                v = stuck_pattern[self.i] if self.i < len(stuck_pattern) else False
                self.i += 1
                return v

            def executebuiltin(self, text):
                calls.append(text)
        sw.top_guard(Xbmc(), Monitor(), steps.append, poll=0, step=0)
        return calls, steps

    def test_focus_resting_on_the_hidden_list_moves_to_back_then_play(self):
        calls, steps = self.run_guard([True, True, False])
        self.assertEqual(calls, ['SetFocus(9001)', 'SetFocus(9002)'])
        self.assertEqual(len(steps), 1)

    def test_a_single_check_is_not_enough(self):
        calls, _ = self.run_guard([True, False, True, False])
        self.assertEqual(calls, [])


class OpenTop(unittest.TestCase):
    def run_open(self, steps):
        """steps: one (path, window, header, episodes) per poll"""
        calls, logs, it = [], [], iter(steps)
        cur = [None]

        class Monitor:
            n = 0

            def waitForAbort(self, seconds):
                Monitor.n += 1
                if Monitor.n > len(steps):
                    return True
                cur[0] = steps[Monitor.n - 1]
                return False

        class Xbmc:
            def getInfoLabel(self, label):
                return cur[0][0]

            def getCondVisibility(self, cond):
                path, window, header, episodes = cur[0]
                if cond == 'Window.IsActive(videos)':
                    return window
                return header if 'Control.HasFocus(9001)' in cond else episodes

            def executebuiltin(self, text):
                calls.append(text)
        sw.open_top(Xbmc(), Monitor(), logs.append, poll=0, step=0)
        return calls

    def test_a_page_that_opens_on_the_episodes_is_sent_to_the_title_block_once(self):
        calls = self.run_open([('a', True, False, False), ('a', True, False, True), ('a', True, False, True), ('a', True, False, True)])
        self.assertEqual(calls, ['SetFocus(9001)', 'SetFocus(9002)'])

    def test_a_person_who_reached_the_title_block_first_is_left_alone(self):
        self.assertEqual(self.run_open([('a', True, False, False), ('a', True, True, False), ('a', True, False, True)]), [])

    def test_a_new_page_gets_the_move_again(self):
        calls = self.run_open([('a', True, False, True), ('a', True, False, False), ('b', True, False, False), ('b', True, False, True), ('b', True, False, True)])
        self.assertEqual(calls, ['SetFocus(9001)', 'SetFocus(9002)'] * 2)


if __name__ == '__main__':
    unittest.main()
