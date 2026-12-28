import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1] / 'migration/windows'
sys.path.insert(0, str(root / 'service.kodi.windows.bootstrap'))
sys.path.insert(0, str(root / 'ui'))
sys.path.insert(0, str(root.parent / 'bundled-bootstrap/resources/lib'))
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


class Gate(unittest.TestCase):
    def test_hidden_tab_rows_have_no_source_until_seen(self):
        """Seen alone gates them (owner 2026-12-17): Home marks both tabs seen as it loads, so the rows have a source before any tab is opened."""
        text = ('<variable name="Portrait_Cache_Row_movies_3"><value condition="Skin.HasSetting(Portrait.FirstCover)"></value></variable>'
                '<variable name="Portrait_Cache_Row_home_1"><value condition="Skin.HasSetting(Portrait.FirstCover)"></value></variable>')
        out = home.lazy_tab_rows(text)
        self.assertIn('Portrait.Seen.movies', out)
        self.assertEqual(out.count('Portrait.Seen'), 1)   # the home row is left alone
        self.assertNotIn('Portrait.Tab', out)             # not gated on the open tab: the rows load before it is opened
        load = home.home_xml(True)
        self.assertEqual(load.count('SetProperty(Portrait.Seen.'), 2 + load.count('onclick>SetProperty(Portrait.Seen.'))   # Home's onload marks both tabs
        self.assertIn('!Window.Previous(fullscreenvideo)', load)   # but not when coming back from a stream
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


if __name__ == '__main__':
    unittest.main()
