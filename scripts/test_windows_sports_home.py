"""Windows desktop Sports home (approved board round 3b): one Live Now box with the count, Leagues a plain tile, Refresh beside Edit, Finished today."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap'))
import sports as ctl  # noqa: E402

spec = importlib.util.spec_from_file_location('windows_sports', ROOT / 'migration/windows/ui/sports.py')
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)

NOW = 1763316000
OVERVIEW = {'updated': NOW, 'live': 8, 'live_sports': ['Basketball'], 'next': NOW + 3600, 'more_today': 3, 'leagues': 18, 'finished_today': 21}


class Props(unittest.TestCase):
    def props(self, **over):
        overview = dict(OVERVIEW, **over)
        return ctl.desk_props(ctl.props_for(overview, NOW, 0), overview, NOW, 0)

    def test_live_now_is_one_box_with_the_count(self):
        p = self.props()
        self.assertEqual((p['live.title'], p['live.detail']), ('8 games on', 'Tap to see them all'))
        self.assertEqual(self.props(live=1)['live.title'], '1 game on')

    def test_nothing_live_still_opens_live_now(self):
        p = self.props(live=0, live_sports=[])
        self.assertEqual(p['live.title'], 'Nothing live right now')
        self.assertTrue(p['live.detail'].endswith('Tap to open anyway.'))

    def test_leagues_tile_and_finished_today(self):
        p = self.props()
        self.assertEqual(p['lg.d1'], '18 leagues · pick one to see only its games')
        self.assertEqual(p['fin.count'], '21 games')

    def test_updating_does_not_show_last_seen_games_as_live(self):
        old = ctl.DESK
        ctl.DESK = True
        try:
            p = ctl.props_updating(self.props())
        finally:
            ctl.DESK = old
        self.assertEqual((p['live.mode'], p['sub']), ('idle', 'Updating…'))


class UpcomingTile(unittest.TestCase):
    GAME = {'state': 'upcoming', 'start': NOW + 3600 * 6 + 37 * 60, 'away': {'name': 'Detroit Red Wings', 'short': 'Red Wings', 'code': 'DET'},
            'home': {'name': 'Washington Capitals', 'short': 'Capitals', 'code': 'WSH'}, 'league': 'NHL', 'sport': 'Hockey'}

    def props(self, **over):
        overview = dict(OVERVIEW, next_game=self.GAME, today_left=14, **over)
        return ctl.desk_props(ctl.props_for(overview, NOW, 0), overview, NOW, 0)

    def test_tile_names_the_next_game_and_counts_today(self):
        p = self.props()
        self.assertTrue(p['up.d1'].startswith('Next: Red Wings v Capitals \u00b7 '))
        self.assertEqual(p['up.d2'], 'Today 14 games \u00b7 in 6 h 37 min')

    def test_nothing_left_today_says_when(self):
        p = ctl.desk_props(ctl.props_for(dict(OVERVIEW, next_game=dict(self.GAME, start=NOW + 86400 + 3600), today_left=0), NOW, 0),
                           dict(OVERVIEW, next_game=dict(self.GAME, start=NOW + 86400 + 3600), today_left=0), NOW, 0)
        self.assertEqual(p['up.d2'], 'Next tomorrow')

    def test_updating_dims_and_says_last_seen(self):
        old = ctl.DESK
        ctl.DESK = True
        try:
            p = ctl.props_updating(self.props())
        finally:
            ctl.DESK = old
        self.assertEqual(p['dim'], 'true')
        self.assertTrue(p['live.detail'].startswith('Last seen '))
        self.assertTrue(p['live.detail'].endswith('\u00b7 8 games'))
        self.assertEqual(self.props()['dim'], '')

    def test_event_card_has_a_league_badge(self):
        text = ui.xml()
        self.assertIn('event.code', text)
        old = ctl.DESK
        ctl.DESK = True
        try:
            props = ctl.next_props([{'state': 'upcoming', 'start': NOW + 3600, 'league': 'F1', 'away': {'name': 'Grand Prix'}, 'home': {'name': ''}, 'title': 'Grand Prix'}], NOW, 0)
        finally:
            ctl.DESK = old
        self.assertEqual(props['next.0.event.code'], 'F1')

    def test_home_is_static_and_fits_one_screen(self):
        """Owner 2026-12-17: the home never scrolls. The list's content (every group's height) must fit the visible height, with no scroll time."""
        root = ET.fromstring(ui.xml().split('\n', 1)[1])
        lst = next(c for c in root.iter('control') if c.get('id') == str(ctl.sp.LIST))
        self.assertEqual(lst.findtext('scrolltime'), '0')
        groups = [g for g in lst if g.tag == 'control']
        h = lambda g: int(g.findtext('height') or 0)
        empty = [g for g in groups if g.findtext('visible') == ui.u.has('next.empty')]   # "No more games today" replaces the three cards
        cards = [g for g in groups if g.findtext('visible') == ui.u.has('next.0.lines')]
        base = sum(h(g) for g in groups if g not in empty and g not in cards)
        self.assertLessEqual(base + max(sum(map(h, empty)), sum(map(h, cards))), int(lst.findtext('height')))

    def test_page_draws_second_line_and_dim(self):
        text = ui.xml()
        self.assertIn('up.until', text)
        self.assertIn('Property(dim)', text)


class Page(unittest.TestCase):
    def test_no_back_or_refresh_button_and_finished_row(self):
        text = ui.xml()
        root = ET.fromstring(text)
        ids = [c.get('id') for c in root.iter('control') if c.get('id')]
        self.assertNotIn(str(ctl.sp.REFRESH), ids)      # a tab now: games and scores update by themselves (board pages-03)
        self.assertNotIn(str(ctl.sp.BACK), ids)
        self.assertNotIn('hdr_refresh.png', text)
        self.assertIn('fin.count', text)
        self.assertEqual(len(ids), len(set(ids)))


    def test_only_a_card_that_opens_something_draws_an_arrow(self):
        row = ET.fromstring('<r>%s</r>' % ui.bottom_row())
        finished = [g for g in row if 'fin.count' in (g.findtext('visible') or '')]
        self.assertNotIn('chevron', ET.tostring(finished[0], encoding='unicode'))     # a plain count (Sir 2026-12-27)
        channels = [g for g in row if 'live.channels' in (g.findtext('visible') or '')]
        self.assertIn('chevron', ET.tostring(channels[0], encoding='unicode'))

if __name__ == '__main__':
    unittest.main()
