import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import unittest.mock
from pathlib import Path
import shared_files

root = Path(__file__).resolve().parents[1] / 'migration/windows'
sys.path.insert(0, str(root / 'service.kodi.windows.bootstrap'))
sys.path.insert(0, str(root / 'ui'))
sys.path.insert(0, str(shared_files.LIB))
import tab_rows  # noqa: E402
import home  # noqa: E402


class Fake:
    def __init__(self, playing=False, filled=True, marks=(), tab='', updating=False):
        self.playing, self.filled, self.marks, self.tab, self.updating = playing, filled, set(marks), tab, updating

    def getCondVisibility(self, name):
        if name == 'Player.HasVideo':
            return self.playing
        if name == 'Window.IsActive(home)':
            return self.filled
        if name == 'Container(5004).IsUpdating':
            return self.updating
        return False

    def getInfoLabel(self, name):
        if name == 'Container(5004).NumItems':
            return '21' if self.filled else '0'
        if name == 'Window(Home).Property(Portrait.Tab)':
            return self.tab
        for tab in tab_rows.TABS:
            if name == 'Window(Home).Property(Portrait.Seen.%s)' % tab:
                return '1' if tab in self.marks else ''
        return ''


class TabRows(unittest.TestCase):
    def test_marks_clear_when_a_video_plays(self):
        out = tab_rows.step(Fake(playing=True, marks=('movies', 'tv')), {}, 10)
        self.assertEqual(out, ['ClearProperty(Portrait.Seen.movies,home)', 'ClearProperty(Portrait.Seen.tv,home)'])

    def test_nothing_loads_until_home_has_been_quiet(self):
        state, x = {}, Fake()
        self.assertEqual(tab_rows.step(x, state, 10), [])
        self.assertEqual(tab_rows.step(x, state, 10 + tab_rows.QUIET - 0.1), [])

    def test_one_tab_at_a_time_after_the_quiet_time(self):
        state, x = {}, Fake()
        tab_rows.step(x, state, 10)
        self.assertEqual(tab_rows.step(x, state, 10 + tab_rows.QUIET), ['SetProperty(Portrait.Seen.movies,1,home)'])
        x.marks.add('movies')
        self.assertEqual(tab_rows.step(x, state, 10 + tab_rows.QUIET + 1), [])
        self.assertEqual(tab_rows.step(x, state, 10 + tab_rows.QUIET + tab_rows.GAP), ['SetProperty(Portrait.Seen.tv,1,home)'])

    def test_home_not_filled_resets_the_wait(self):
        state = {}
        tab_rows.step(Fake(), state, 10)
        tab_rows.step(Fake(filled=False), state, 11)
        self.assertEqual(tab_rows.step(Fake(), state, 10 + tab_rows.QUIET), [])


    def test_the_tab_on_screen_reloads_at_once_after_a_video(self):
        """PC 2026-12-18: a game played from the TV tab and stopped; the tab showed its preview pictures over empty lists and nothing could be tapped."""
        state = {}
        tab_rows.step(Fake(playing=True, marks=('movies', 'tv'), tab='tv'), state, 10)
        self.assertEqual(tab_rows.step(Fake(tab='tv'), state, 11), ['SetProperty(Portrait.Seen.tv,1,home)'])
        self.assertEqual(tab_rows.step(Fake(tab='tv', marks=('tv',)), state, 11.5), [])             # the other tab still waits for the quiet time
        self.assertEqual(tab_rows.step(Fake(tab='home'), {}, 11), [])

    def test_a_row_that_reports_updating_with_its_items_counts_as_filled(self):
        """Same PC: Container(5004) had 21 items and still reported updating minutes later, so the tabs never reloaded."""
        state, x = {}, Fake(updating=True)
        tab_rows.step(x, state, 10)
        self.assertEqual(tab_rows.step(x, state, 10 + tab_rows.QUIET), ['SetProperty(Portrait.Seen.movies,1,home)'])


class Start:
    """Kodi's first seconds, half a second per look. lists: seconds a marked tab's rows take; away, opening, video: what stands there from which second on."""
    def __init__(self, tap=None, away=(), opening=(), video=None, lists=4.0, empty=()):
        self.now, self.marked, self.lists, self.log = 0.0, {}, lists, []
        self.tap, self.away, self.opening, self.video, self.empty = tap, away, opening, video, empty
        self.came = {'home': 0.0}

    def within(self, span):
        return bool(span) and span[0] <= self.now < span[1]

    def waitForAbort(self, seconds):
        self.now += seconds
        if self.tap and self.now >= self.tap[0]:
            self.marked.setdefault(self.tap[1], self.now)
        for tab, at in self.marked.items():
            if tab not in self.came and not self.within(self.away):      # Kodi fetches nothing behind another page
                self.came[tab] = max(at, self.now)
        return self.now > 200

    def getCondVisibility(self, name):
        if name == 'Player.HasVideo':
            return self.video is not None and self.now >= self.video
        if name.startswith('Window.IsActive(home)'):
            return not self.within(self.away)
        ident = int(name.split('Container(')[1].split(')')[0])
        tab = next(tab for tab in tab_rows.ROWS if ident == tab_rows.HERO[tab] or ident in tab_rows.ROWS[tab])
        if tab in self.empty or tab not in self.came or ident % 1000 > 9:
            return False
        return self.now - self.came[tab] >= self.lists * (ident % 1000) / 9.0

    def getInfoLabel(self, name):
        if name.endswith('(%s)' % tab_rows.OPENING):
            return '1' if self.within(self.opening) else ''
        return '1' if name[len('Window(Home).Property(Portrait.Seen.'):-1] in self.marked else ''

    def executebuiltin(self, command, wait=False):
        self.marked[command.split('Seen.')[1].split(',')[0]] = self.now

    def run(self):
        tab_rows.first_tabs(self, self, self.log.append, clock=lambda: self.now)
        return self.marked


class FirstTabs(unittest.TestCase):
    """HOME PC 2026-12-31: with all 29 lists at once the settings search opened in 5.4 and 6.2 s, without the hidden tabs' 21 in 2.2 s."""
    def test_home_then_movies_then_tv(self):
        start = Start()
        marks = start.run()
        self.assertTrue(4.0 <= marks['movies'] <= 4 + tab_rows.SETTLED + 1, marks)
        self.assertTrue(marks['movies'] + 4 <= marks['tv'] <= marks['movies'] + 4 + tab_rows.SETTLED + 1, marks)
        self.assertEqual(len(start.log), 2)
        self.assertFalse(tab_rows._first[0])

    def test_a_tapped_tab_comes_first_and_alone(self):
        marks = Start(tap=(2.0, 'tv')).run()
        self.assertEqual(marks['tv'], 2.0)
        self.assertGreaterEqual(marks['movies'], 6.0)

    def test_another_page_has_kodi_for_itself(self):
        marks = Start(away=(3.0, 30.0)).run()
        self.assertGreaterEqual(marks['movies'], 30.0)
        self.assertGreaterEqual(Start(opening=(3.0, 12.0)).run()['movies'], 12.0)

    def test_a_tab_tapped_and_left_again_is_not_joined_by_the_other_when_home_is_back(self):
        marks = Start(tap=(2.0, 'movies'), away=(2.0, 90.0)).run()
        self.assertGreaterEqual(marks['tv'], 94.0)

    def test_an_empty_tab_or_home_holds_nobody_up_for_ever(self):
        marks = Start(empty=('movies',)).run()
        self.assertLessEqual(marks['tv'] - marks['movies'], tab_rows.TAB_LIMIT + 1)
        self.assertLessEqual(Start(empty=('home',)).run()['movies'], tab_rows.TAB_LIMIT + 1)

    def test_a_video_ends_it_and_step_leaves_the_marks_alone_until_then(self):
        self.assertEqual(Start(video=2.0).run(), {})
        state, x = {}, Fake()
        with unittest.mock.patch.object(tab_rows, '_first', [True]):
            tab_rows.step(x, state, 10)
            self.assertEqual(tab_rows.step(x, state, 40), [])
        self.assertEqual(tab_rows.step(x, state, 40), ['SetProperty(Portrait.Seen.movies,1,home)'])

    def test_the_rows_are_homes_own(self):
        page = home.home_xml(True)
        for tab, rows in tab_rows.ROWS.items():
            self.assertEqual(tab_rows.HERO[tab], home.HEROES[tab])
            self.assertEqual(rows[0], home.HEROES[tab] + 1001)
            self.assertIn('id="%d"' % rows[2], page)


class Gate(unittest.TestCase):
    def test_hidden_tab_rows_have_no_source_until_seen(self):
        """Seen alone gates them (owner 2026-12-17): tab_rows.first_tabs marks both tabs right after Home's own rows, so the rows have a source before any tab is opened."""
        text = ('<variable name="Portrait_Cache_Row_movies_3"><value condition="Skin.HasSetting(Portrait.FirstCover)"></value></variable>'
                '<variable name="Portrait_Cache_Row_home_1"><value condition="Skin.HasSetting(Portrait.FirstCover)"></value></variable>')
        out = home.lazy_tab_rows(text)
        self.assertIn('Portrait.Seen.movies', out)
        self.assertEqual(out.count('Portrait.Seen'), 1)   # the home row is left alone
        self.assertNotIn('Portrait.Tab', out)             # not gated on the open tab: the rows load before it is opened
        load = home.home_xml(True)
        self.assertEqual(load.count('SetProperty(Portrait.Seen.'), load.count('onclick>SetProperty(Portrait.Seen.'))   # Home's onload marks none: 21 hidden lists at once (2026-12-31)
        self.assertIn('SetProperty(Portrait.Warm,1,home)', load)   # their columns are drawn all the same, so the rows fetch as soon as tab_rows.first_tabs marks them
        self.assertEqual(home.lazy_tab_rows(out), out)


class Collect(unittest.TestCase):
    """Continue Watching empty after a start: hidden behind the previews before its answer came."""
    def times(self, x, worth=True, until=40):
        state, out = {}, []
        for tick in range(until * 2):
            out += [(tick / 2, c.split('(')[0]) for c in tab_rows.collect(x, state, tick / 2, lambda: worth)]
        return out

    def test_waiting_rows_are_let_in_a_second_at_a_time(self):
        out = self.times(Fake())
        self.assertEqual([t for t, c in out if c == 'SetProperty'], list(tab_rows.COLLECT_AT))
        self.assertEqual([t for t, c in out if c == 'ClearProperty'], [t + tab_rows.COLLECT_FOR for t in tab_rows.COLLECT_AT])

    def test_not_before_home_filled_nor_behind_a_video_nor_for_nothing(self):
        self.assertEqual(self.times(Fake(filled=False)), [])
        self.assertEqual(self.times(Fake(playing=True)), [])
        self.assertEqual(self.times(Fake(), worth=False), [])

    def test_an_open_moment_always_closes(self):
        state = {'collect_until': 5.0}
        self.assertEqual(tab_rows.collect(Fake(playing=True), state, 6, lambda: True), ['ClearProperty(Portrait.Collect,home)'])

    def test_the_page_lets_only_a_waiting_row_in(self):
        self.assertEqual(home.COLLECT, 'Window(Home).Property(%s)' % tab_rows.COLLECT)
        rule = home.above_preview(5001, 0, 3, [5001, 5002, 5003, 5004], 'shown')
        self.assertIn('Portrait.Preview.5004.0.poster', rule)
        self.assertTrue(rule.endswith('+ [String.IsEmpty(%s) | !Container(5001).IsUpdating]]' % home.COLLECT))
        self.assertEqual(rule.count('['), rule.count(']'))
        self.assertEqual(home.above_preview(5004, 3, 3, [5001, 5002, 5003, 5004], 'shown'), 'shown')


class FirstAnswer(unittest.TestCase):
    """Continue Watching came 10 to 16 s after Home though its list was ready after 2 to 6 (laptop, 2026-12-31)."""
    def start(self, ready=4.0, cards=25, shown_after=0.3, already=False):
        now, gate, seen = [0.0], [], []

        class Kodi:
            def getInfoLabel(_, name):
                if 'Property(' in name:
                    return str(cards) if now[0] >= ready else ''
                open_at = next((t for t, c in reversed(gate) if c == 'SetProperty'), None)
                there = already or (open_at is not None and now[0] >= open_at + shown_after)
                return str(cards) if there else '0'

            def executebuiltin(_, command):
                gate.append((round(now[0], 1), command.split('(')[0]))
                self.assertIn(tab_rows.COLLECT, command)

        class Monitor:
            def waitForAbort(_, seconds):
                now[0] += seconds
                return False
        there = tab_rows.first_answer(Kodi(), Monitor(), seen.append, clock=lambda: now[0])
        return there, gate

    def test_the_row_is_let_in_when_its_list_is_ready_and_not_before(self):
        there, gate = self.start()
        self.assertTrue(there)
        self.assertEqual([c for _, c in gate], ['SetProperty', 'ClearProperty'])
        self.assertAlmostEqual(gate[0][0], 4.0, delta=0.2)
        self.assertLess(gate[1][0], 5.0)

    def test_nothing_is_moved_for_an_empty_list_a_row_that_is_there_or_no_answer(self):
        for case in ({'cards': 0}, {'already': True}, {'ready': 999}):
            with self.subTest(case):
                self.assertEqual(self.start(**case), (False, []))

    def test_the_gate_closes_when_the_row_never_comes(self):
        there, gate = self.start(shown_after=99)
        self.assertFalse(there)
        self.assertEqual([c for _, c in gate], ['SetProperty', 'ClearProperty'])

    def test_both_sides_use_the_same_name_and_the_service_starts_it_after_the_previews(self):
        base = Path(__file__).resolve().parents[1] / 'migration'
        listing = (base / 'import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_continue.py').read_text(encoding='utf-8')
        self.assertIn("LISTED='%s'" % tab_rows.LISTED, listing)
        service = (root / 'service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertLess(service.index('tab_preview.publish('), service.index('tab_rows.first_answer'))
        self.assertLess(service.index('tab_rows.first_answer'), service.index('hash_files=False)'))


class Row:
    """One row of Home as Kodi keeps it: the cursor stays on its card when another comes in before it."""
    def __init__(self, *cards):
        self.cards, self.at, self.ring, self.home = list(cards), 1, False, True

    def getCondVisibility(self, name):
        return self.ring if name == 'Control.HasFocus(5001)' else self.home if name.startswith('Window.IsActive(home)') else False

    def getInfoLabel(self, name):
        if name.endswith('.CurrentItem'):
            return str(self.at if self.cards else 0)
        return self.cards[0] if self.cards else ''

    def comes(self, card):
        self.cards = [card] + [c for c in self.cards if c != card]
        self.at += 1

    def look(self, state, now):
        out = tab_rows.front(self, state, now, [5001])
        for command in out:
            self.at += int(command.split(',')[1].rstrip(')'))
        return out


class RowFront(unittest.TestCase):
    def test_a_film_just_watched_is_seen_first(self):
        row, state = Row('A', 'B'), {}
        self.assertEqual(row.look(state, 0), [])
        row.home = False
        self.assertEqual(row.look(state, 1), [])
        row.comes('C')
        row.home = True
        self.assertEqual((row.look(state, 900), row.at), (['Control.Move(5001,-1)'], 1))
        self.assertEqual(row.look(state, 900.5), [])

    def test_the_cursor_may_follow_a_moment_after_the_cards_and_the_row_may_be_empty_between(self):
        row, state = Row('A', 'B'), {}
        row.look(state, 0)
        row.cards = []
        self.assertEqual(row.look(state, 1), [])
        row.cards = ['C', 'A', 'B']
        self.assertEqual(row.look(state, 2), [])
        row.at = 2
        self.assertEqual(row.look(state, 2.5), ['Control.Move(5001,-1)'])

    def test_a_row_somebody_moved_stays_and_the_ring_is_never_moved(self):
        row, state = Row('A', 'B', 'C', 'D'), {}
        row.look(state, 0)
        row.at = 3
        self.assertEqual(row.look(state, 1), [])
        row.ring = True
        row.comes('E')
        self.assertEqual(row.look(state, 2), [])
        row.ring = False
        self.assertEqual((row.look(state, 2.5), row.at), ([], 4))

    def test_the_rows_with_the_newest_first_are_read_from_the_page(self):
        page = ''.join('<control type="list" id="%d"><itemlayout><control type="label"/></itemlayout><content target="videos">%s</content></control>' % row for row in (
            (5001, 'plugin://plugin.video.kodi.ios.watch/?action=continue&amp;type=all'), (5002, 'videodb://recentlyaddedmovies/'), (5011, 'plugin://plugin.video.kodi.ios.watch/?action=here&amp;stamp=1')))
        self.assertEqual(tab_rows.newest_first(page), [5001, 5011])


if __name__ == '__main__':
    unittest.main()
