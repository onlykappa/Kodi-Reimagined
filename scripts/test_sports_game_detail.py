"""ISSUE-510: the game page's detail (odds, line score, stats, players with photos, plays, standings, form, info) from ESPN's summary. Real summaries, trimmed (scripts/fixtures/espn_*.json)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import sports_game_detail as gd

FIX = ROOT / 'scripts/fixtures'
load = lambda name: json.loads((FIX / name).read_text(encoding='utf-8'))


class Basketball(unittest.TestCase):
    def setUp(self):
        self.pre = gd.build(load('espn_nba_pre.json'), 'basketball/nba')
        self.final = gd.build(load('espn_nba_final.json'), 'basketball/nba')

    def test_sides_and_state(self):
        self.assertEqual((self.pre['state'], self.pre['kind'], self.pre['away']['abbr'], self.pre['home']['abbr']), ('pre', 'basketball', 'ORL', 'WSH'))
        self.assertEqual((self.final['state'], self.final['away']['abbr'], self.final['home']['abbr']), ('post', 'MIA', 'NY'))
        self.assertTrue(self.final['away']['logo'].startswith('https://a.espncdn.com/'))

    def test_odds_have_both_sides_spread_total_and_moneyline(self):
        rows = self.pre['odds']['rows']
        self.assertEqual([r['team'] for r in rows], ['ORL', 'WSH'])
        self.assertEqual((rows[0]['spread'], rows[1]['spread']), ('−3.5', '+3.5'))          # the away team is the favourite
        self.assertEqual((rows[0]['total'], rows[1]['total']), ('O 218.5', 'U 218.5'))
        self.assertEqual((rows[0]['moneyline'], rows[1]['moneyline']), ('−173', '+145'))
        self.assertEqual(self.pre['odds']['provider'], 'DraftKings')

    def test_a_game_not_started_has_season_stats_and_no_game_parts(self):
        self.assertTrue(self.pre['season_stats']); labels = [r['label'] for r in self.pre['season_stats']]
        self.assertIn('Points per Game', labels); self.assertEqual((self.pre['players'], self.pre['plays'], self.pre['linescore'], self.pre['team_stats']), ([], [], None, []))

    def test_a_finished_game_has_line_score_team_stats_players_plays(self):
        ls = self.final['linescore']; self.assertEqual(ls['head'][-1], 'T'); self.assertEqual([r['total'] for r in ls['rows']], ['108', '105'])
        self.assertEqual(len(ls['head']), len(ls['rows'][0]['cells']) + 1)
        stats = {r['label']: r for r in self.final['team_stats']}
        self.assertEqual(stats['Assists']['a_text'], '26'); self.assertEqual(stats['Assists']['b_text'], '29')                   # the away team's figures on the left
        self.assertEqual(stats['Blocks']['a'], 3.0)
        teams = self.final['players']; self.assertEqual([t['team'] for t in teams], ['MIA', 'NY'])
        starters = teams[0]['groups'][0]['rows']; self.assertEqual(len(starters), 5)
        self.assertEqual(teams[0]['head'], ['MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TO']); self.assertEqual(len(starters[0]['cells']), 7)
        self.assertTrue(all(r['photo'].startswith('https://a.espncdn.com/combiner/i?img=/i/headshots/nba/players/full/') for r in starters))
        bench = teams[0]['groups'][1]['rows']; self.assertTrue(bench)
        minutes = [int(r['cells'][0]) for r in bench]; self.assertEqual(minutes, sorted(minutes, reverse=True))                    # the bench by minutes
        plays = self.final['plays']; self.assertLessEqual(len(plays), gd.MAX_PLAYS); self.assertEqual(plays[0]['text'], 'End of Game')
        self.assertTrue(plays[0]['when'].startswith('Q'))

    def test_injuries_standings_form_and_info(self):
        inj = self.pre['injuries']; self.assertTrue(inj); self.assertTrue(all(r['status'] and r['name'] for r in inj))
        self.assertTrue(any(r['photo'] for r in inj))
        st = self.pre['standings']; self.assertTrue(st); self.assertEqual(st[0]['head'], ['W', 'L', 'PCT', 'GB', 'STRK'])
        mine = [r for g in st for r in g['rows'] if r['mine']]; self.assertTrue(mine)
        pct = [float(r['cells'][2]) for r in st[0]['rows']]; self.assertEqual(pct, sorted(pct, reverse=True))       # best first
        self.assertEqual([r['rank'] for r in st[0]['rows']], list(range(1, len(st[0]['rows']) + 1)))
        self.assertTrue(any(r['logo'].endswith('.png') for r in st[0]['rows']))
        fm = self.pre['form']; self.assertEqual([f['team'] for f in fm], ['ORL', 'WSH']); self.assertTrue(all(set(f['results']) <= set('WL') and f['games'] for f in fm))
        self.assertRegex(fm[0]['games'][0]['when'], r'^(vs|at) [A-Z]+$'); self.assertRegex(fm[0]['games'][0]['result'], r'^[WL] \d+–\d+$')
        i = self.pre['info']; self.assertEqual((i['venue'], i['place']), ('Capital One Arena', 'Washington, DC')); self.assertTrue(i['tv'])

    def test_leaders_are_the_teams_best_with_photos(self):
        lead = self.pre['leaders']; self.assertTrue(lead); self.assertEqual(lead[0]['team'], 'ORL'); self.assertTrue(all(r['name'] and r['value'] and r['cat'] for r in lead))
        self.assertLessEqual(len([r for r in lead if r['team'] == 'ORL']), 3); self.assertTrue(any(r['photo'] for r in lead))

    def test_pictures_lists_each_address_once(self):
        urls = gd.pictures(self.final); self.assertEqual(len(urls), len(set(urls))); self.assertTrue(all(u.startswith('https://a.espncdn.com/') for u in urls))
        self.assertTrue(any('headshots' in u for u in urls)); self.assertTrue(any('teamlogos' in u for u in urls))


class Football(unittest.TestCase):
    def setUp(self):
        self.d = gd.build(load('espn_nfl_final.json'), 'football/nfl')

    def test_team_stats_players_drives_and_scoring(self):
        d = self.d; self.assertEqual((d['state'], d['kind'], d['away']['abbr'], d['home']['abbr']), ('post', 'football', 'GB', 'LAR'))
        stats = {r['label']: r for r in d['team_stats']}
        self.assertEqual(stats['Total Yards']['a_text'], '244'); self.assertEqual(stats['Possession']['a'], 19 * 60 + 20); self.assertIn('3rd Down', stats)
        self.assertEqual(stats['Penalties']['a_text'], '8-78'); self.assertEqual(stats['Penalties']['a'], 8.0)
        self.assertEqual([t['title'] for t in d['players']], ['Passing', 'Rushing', 'Receiving', 'Defense'])
        passing = d['players'][0]; self.assertEqual(passing['head'], ['C/ATT', 'YDS', 'TD', 'INT']); self.assertEqual([r['team'] for r in passing['rows']], ['GB', 'LAR'])
        self.assertTrue(all(r['photo'].startswith('https://a.espncdn.com/combiner/i?img=/i/headshots/nfl/') for r in passing['rows']))
        self.assertTrue(d['drives']); drive = d['drives'][0]; self.assertTrue(drive['team'] and drive['plays'] is not None)
        self.assertTrue(d['scoring']); self.assertRegex(d['scoring'][0]['score'], r'^GB \d+ – LAR \d+$')

    def test_odds_with_a_home_favourite(self):
        rows = self.d['odds']['rows']; self.assertEqual((rows[0]['spread'], rows[1]['spread']), ('+2.5', '−2.5'))

    def test_a_summary_without_two_sides_gives_nothing(self):
        self.assertIsNone(gd.build({}, 'football/nfl')); self.assertIsNone(gd.build(None, 'football/nfl'))
        self.assertIsNone(gd.build({'header': {'competitions': [{'competitors': [{'homeAway': 'home'}]}]}}, 'football/nfl'))


class Fetch(unittest.TestCase):
    def test_fetch_caches_and_never_raises(self):
        gd.forget(); body = load('espn_nba_pre.json'); calls = []
        get = lambda url: calls.append(url) or body
        first = gd.fetch('basketball/nba', '1', get, now=100.0)
        self.assertEqual(first['away']['abbr'], 'ORL'); gd.fetch('basketball/nba', '1', get, now=150.0); self.assertEqual(len(calls), 1)    # cached
        gd.fetch('basketball/nba', '1', get, now=100.0 + gd.TTL_OTHER + 1); self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=1')
        def boom(url): raise OSError('x')
        self.assertIsNone(gd.fetch('basketball/nba', '2', boom, now=1.0)); self.assertIsNone(gd.fetch('basketball/nba', '3', lambda url: {}, now=1.0))
        gd.forget()

    def test_signed_and_money(self):
        self.assertEqual((gd.signed(3.5), gd.signed(-2.5), gd.signed(0), gd.signed('x')), ('+3.5', '−2.5', '0', ''))
        self.assertEqual((gd.money(124), gd.money(-148), gd.money(None)), ('+124', '−148', ''))


class Saved(unittest.TestCase):
    def test_a_kept_detail_comes_back_and_old_games_are_dropped(self):
        import tempfile
        d = gd.build(load('espn_nba_pre.json'), 'basketball/nba')
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(gd.saved(tmp, 'basketball/nba', '1'))
            gd.keep(tmp, 'basketball/nba', '1', d); self.assertEqual(gd.saved(tmp, 'basketball/nba', '1'), d)
            old = gd.KEEP; gd.KEEP = 2
            try:
                for n in (2, 3, 4): gd.keep(tmp, 'basketball/nba', str(n), d)
            finally: gd.KEEP = old
            self.assertIsNone(gd.saved(tmp, 'basketball/nba', '1')); self.assertIsNotNone(gd.saved(tmp, 'basketball/nba', '4'))
            self.assertIsNone(gd.saved('/nonexistent/x', 'a', 'b'))


if __name__ == '__main__':
    unittest.main()
