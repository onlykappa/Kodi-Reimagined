"""ISSUE-512: a race weekend on the game page: results with driver photos, the schedule, standings (real ESPN F1 scoreboard and standings, trimmed)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import sports_event_detail as ed
import sports_game_feed as feed

load = lambda name: json.loads((ROOT / 'scripts/fixtures' / name).read_text(encoding='utf-8'))
BOARD, TABLE = load('espn_f1_scoreboard.json'), load('espn_f1_standings.json')
D = ed.build(BOARD, TABLE, BOARD['events'][0]['id'])


class Detail(unittest.TestCase):
    def test_sessions_orders_standings_and_information(self):
        self.assertEqual((D['kind'], D['info']['venue'], D['info']['place']), ('racing', 'Lusail International Circuit', 'Lusail, Qatar'))
        self.assertEqual([s['name'] for s in D['sessions']][-2:], ['Qualifying', 'Race'])
        qual = D['sessions'][-2]; self.assertEqual(len(qual['order']), 22); self.assertTrue(all(r['photo'].startswith('https://a.espncdn.com/combiner/i?img=/i/headshots/rpm/') for r in qual['order']))
        self.assertEqual(D['sessions'][-1]['order'], [])                      # the race has not run: no order, nothing invented
        self.assertEqual((D['drivers'][0]['rank'], D['drivers'][0]['points']), (1, '402')); self.assertEqual(len(D['drivers']), ed.MAX_STANDING); self.assertTrue(D['teams'])

    def test_another_event_gives_nothing_and_fetch_never_raises(self):
        self.assertIsNone(ed.build(BOARD, TABLE, 'nope')); self.assertIsNone(ed.build(None, None, '1'))
        def boom(url): raise OSError('x')
        self.assertIsNone(ed.fetch('racing/f1', '1', boom, now=1.0))

    def test_pictures_are_once_each(self):
        urls = ed.pictures(D); self.assertEqual(len(urls), len(set(urls))); self.assertTrue(urls)


class OpenF1(unittest.TestCase):
    def detail(self):
        d = ed.build(BOARD, TABLE, BOARD['events'][0]['id'])
        files = {'sessions?': 'openf1_sessions.json', 'drivers?': 'openf1_drivers.json', 'session_result': 'openf1_result.json', 'stints': 'openf1_stints.json', 'weather': 'openf1_weather.json'}
        ed.enrich(d, lambda url: load(next(f for k, f in files.items() if k in url)))
        return d

    def test_team_tyre_time_and_conditions_are_added_to_the_latest_session(self):
        d = self.detail(); q = d['sessions'][-2]
        self.assertEqual([(r['team'], r['tyre'], r['time']) for r in q['order'][:2]], [('Mercedes', 'S', '1:21.695'), ('Mercedes', 'S', '1:21.823')])
        self.assertEqual(d['weather']['Air Temp'], '71.8\u00b0F'); self.assertEqual(d['weather']['Pressure'], '1,017.8 mbar'); self.assertEqual(d['weather']['Direction'], '328\u00b0 NW')
        self.assertNotIn('team', d['sessions'][0]['order'][0])                      # an earlier session keeps the plain order

    def test_formats(self):
        self.assertEqual((ed.lap_text(82.557), ed.lap_text(59.9), ed.lap_text(None)), ('1:22.557', '59.900', ''))
        self.assertEqual(ed.result_time({'duration': 5400.5, 'gap_to_leader': 0}, True), '1:30:00.500'); self.assertEqual(ed.result_time({'gap_to_leader': 1.5}, True), '+1.500')
        self.assertEqual(ed.result_time({'gap_to_leader': '+1 LAP'}, True), '+1 LAP'); self.assertEqual(ed.result_time({'dnf': True}, True), 'DNF')

    def test_a_session_that_is_on_gives_the_live_map_its_session_and_the_weekend_keys(self):
        import copy
        board = copy.deepcopy(BOARD); board['events'][0]['competitions'][3]['status']['type']['state'] = 'in'
        d = ed.build(board, TABLE, board['events'][0]['id'])
        files = {'sessions?': 'openf1_sessions.json', 'drivers?': 'openf1_drivers.json', 'session_result': 'openf1_result.json', 'stints': 'openf1_stints.json', 'weather': 'openf1_weather.json'}
        ed.enrich(d, lambda url: load(next(f for k, f in files.items() if k in url)))
        self.assertEqual((d['map']['key'], d['map']['name'], d['map']['circuit']), (11424, 'Qualifying', 150)); self.assertEqual(d['map']['keys'][0], 11428)
        self.assertIsNone(self.detail()['map'])                                      # nothing on: no map

    def test_openf1_not_answering_leaves_the_espn_data(self):
        d = ed.build(BOARD, TABLE, BOARD['events'][0]['id'])
        def boom(url): raise OSError('x')
        ed.enrich(d, boom); self.assertIsNone(d['weather']); self.assertNotIn('team', d['sessions'][-2]['order'][0])

    def test_rows_show_driver_forms_and_the_conditions_card(self):
        rows = feed.rows(self.detail(), 'stats', 'Today'); drivers = [r for r in rows if r['form'] == 'driver']
        self.assertEqual((len(drivers), drivers[0]['t2'], drivers[0]['c3']), (22, 'Mercedes', '1:21.695')); self.assertIn('Track Conditions', [r['t1'] for r in rows])
        cond = [r for r in rows if r['form'] == 'cond']; self.assertEqual((cond[0]['c1'], cond[0]['c4'], cond[1]['c3']), ('Air Temp', '71.8\u00b0F', 'Direction'))


class Rows(unittest.TestCase):
    def test_results_show_the_latest_session_in_full_and_the_information_closes_the_tab(self):
        rows = feed.rows(D, 'stats', 'Today at 10:00 AM'); titles = [r['t1'] for r in rows if r['form'] == 'title']
        self.assertEqual(titles[:2], ['Qualifying', 'Practice 3'])
        drivers = [r for r in rows if r['form'] == 'row']; self.assertGreaterEqual(len(drivers), 22 + 5); self.assertEqual(drivers[0]['c7'], '1')
        self.assertEqual([r['form'] for r in rows if r['form'] in ('ginfo', 'info')][0], 'ginfo')
        self.assertEqual(rows[[r['form'] for r in rows].index('ginfo')]['t1'], 'Race Information'); self.assertIn('Location:', rows[-1]['t1'])
        self.assertLessEqual(len(rows), feed.SLOTS)

    def test_schedule_and_standings(self):
        rows = feed.rows(D, 'plays', '', None, lambda start: 'DAY'); status = [r for r in rows if r['form'] == 'sched']
        self.assertEqual([r['t1'] for r in status][-1], 'Race'); self.assertEqual(status[-1]['r'], 'DAY')
        rows = feed.rows(D, 'standings'); self.assertEqual([r['t1'] for r in rows if r['form'] == 'title'][:2], ['Drivers', 'Constructors'])

    def test_labels_and_no_results(self):
        self.assertEqual(feed.labels(D)['stats'], 'Results'); self.assertEqual(feed.labels(None)['stats'], 'Stats')
        empty = dict(D, sessions=[], drivers=[], teams=[]); self.assertEqual(feed.rows(empty, 'stats')[0]['t1'], 'No results yet')


if __name__ == '__main__':
    unittest.main()
