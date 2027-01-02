import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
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


class NeverAnotherPage(unittest.TestCase):
    """Sir 2026-12-26: "the backup version must never show". An empty list is asked for again where it is, and only once it is no longer loading."""
    def run_watch(self, updating_60, polls=12, away=()):
        calls, now = [], [0.0]

        class Monitor:
            n = at = 0

            def waitForAbort(self, seconds):
                self.n += 1
                Monitor.at = self.n
                now[0] += seconds
                return self.n > polls

        class Xbmc:
            def getInfoLabel(self, label):
                return {'Container(50).NumItems': '3', 'Container(60).NumItems': '0', 'Container(50).ListItem.Episode': '9',
                        'Container(50).ListItem.FolderPath': 'plugin://x/?info=episodes'}.get(label, '')

            def getCondVisibility(self, condition):
                if condition == 'Container(60).IsUpdating':
                    return updating_60
                if condition == 'Window.IsActive(videos)':
                    return Monitor.at not in away
                return condition != 'Container.IsUpdating'

            def executebuiltin(self, text):
                calls.append(text)
        sw.run(Xbmc(), Monitor(), lambda line: None, clock=lambda: now[0])
        return calls

    def test_an_empty_list_is_asked_for_again_in_place_once(self):
        self.assertEqual(self.run_watch(False), ['SetProperty(KodiWinReload,1,videos)'])

    def test_the_same_show_opened_again_is_asked_for_again_if_it_is_empty_again(self):
        """Seen in Kodi 2027-01-01: asked for once, the same show came up empty on its next opening and stayed so for as long as it was looked at (26 s)."""
        self.assertEqual(self.run_watch(False, polls=24, away=(12,)), ['SetProperty(KodiWinReload,1,videos)', 'SetProperty(KodiWinReload,2,videos)'])
        self.assertEqual(len(self.run_watch(False, polls=60)), 1)        # never over and over while the page stays open

    def test_a_list_still_loading_is_left_alone(self):
        self.assertEqual(self.run_watch(True), [])


class PlainList(unittest.TestCase):
    """Sir 2026-12-26: "we just need to remove that plain list". A show's listing drawn without its kind is asked for again until it is the show page."""
    SEASONS = 'plugin://plugin.video.themoviedb.helper/?info=seasons&tmdb_type=tv&tmdb_id=1'

    def kodi(self, **now):
        state = dict({'videos': True, 'updating': False, 'dialog': False, 'content': '', 'rows': '20', 'path': self.SEASONS, 'set': ''}, **now)
        calls = []

        class Xbmc:
            def getCondVisibility(self, condition):
                if condition == 'Window.IsActive(videos)':
                    return state['videos']
                if condition == 'Container.IsUpdating | System.HasActiveModalDialog':
                    return state['updating'] or state['dialog']
                return state['content'] in ('seasons', 'episodes')

            def getInfoLabel(self, label):
                return {'Container.FolderPath': state['path'], 'Container.NumItems': state['rows']}.get(label, state['set'])

            def executebuiltin(self, text):
                calls.append(text)
        return Xbmc(), state, calls

    def look(self, xbmc, bare, seconds, start=0):
        for n in range(start, start + seconds):
            sw.mend(xbmc, bare, lambda line: None, float(n))

    def test_stop_while_loading_leaves_the_list_bare_and_it_is_asked_for_again_once(self):
        xbmc, state, calls = self.kodi(dialog=True)      # the loading card is up, Stop is pressed
        bare = sw.Bare()
        self.look(xbmc, bare, 3)
        self.assertEqual(calls, [])
        state['dialog'] = False                          # the card goes, the list behind it has no kind
        self.look(xbmc, bare, 2, 3)
        self.assertEqual(calls, ['Container.Refresh'])
        state['updating'] = True
        self.look(xbmc, bare, 3, 5)
        state.update(updating=False, content='seasons')
        self.look(xbmc, bare, 10, 8)
        self.assertEqual(calls, ['Container.Refresh'])

    def test_a_list_that_stays_bare_is_opened_again_and_at_last_shown_not_left_blank(self):
        xbmc, _state, calls = self.kodi()                # Not now, Back, a cancelled start: whatever left it so
        self.look(xbmc, sw.Bare(), 30)
        self.assertEqual(calls[0], 'Container.Refresh')
        self.assertRegex(calls[1], r'^Container\.Update\(".*info=seasons.*&reload=\d+",replace\)$')
        self.assertEqual(calls[2:], ['SetProperty(KodiWinBare,1,videos)'])

    def test_the_new_address_does_not_start_the_count_again(self):
        xbmc, state, calls = self.kodi()
        bare = sw.Bare()
        self.look(xbmc, bare, 7)
        state['path'] = self.SEASONS + '&reload=7'
        self.look(xbmc, bare, 30, 7)
        self.assertEqual(len(calls), 3)

    def test_a_good_page_loading_and_other_lists_are_left_alone(self):
        for now in ({'content': 'seasons'}, {'content': 'episodes'}, {'updating': True}, {'rows': '0'}, {'videos': False},
                    {'path': 'plugin://plugin.video.themoviedb.helper/?info=popular&tmdb_type=tv'}, {'path': 'plugin://plugin.video.youtube/?info=seasons'}):
            xbmc, _state, calls = self.kodi(**now)
            self.look(xbmc, sw.Bare(), 20)
            self.assertEqual(calls, [], now)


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
