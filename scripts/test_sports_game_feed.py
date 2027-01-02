"""ISSUE-510: the rows under the game page's three tabs, from real ESPN summaries (scripts/fixtures/espn_*.json)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB)]
import sports_game_detail as gd
import sports_game_feed as feed

load = lambda name: json.loads((ROOT / 'scripts/fixtures' / name).read_text(encoding='utf-8'))
PRE = gd.build(load('espn_nba_pre.json'), 'basketball/nba')
NBA = gd.build(load('espn_nba_final.json'), 'basketball/nba')
NFL = gd.build(load('espn_nfl_final.json'), 'football/nfl')


def forms(rows):
    return [r['form'] for r in rows]


class Rows(unittest.TestCase):
    def test_every_tab_ends_with_the_game_information_and_the_location_last(self):
        for detail in (PRE, NBA, NFL):
            for tab in feed.TABS:
                rows = feed.rows(detail, tab, 'Today at 2:00 PM')
                self.assertLessEqual(len(rows), feed.SLOTS)
                tail = [r for r in rows if r['form'] in ('ginfo', 'info')]
                if True:
                    self.assertEqual(tail[0]['form'], 'ginfo'); self.assertIn('Location:', tail[-1]['t1']); self.assertEqual(tail[-1]['glyph'], 'pin')
                    self.assertEqual(tail[1]['glyph'], 'clock'); self.assertIn('Today at 2:00 PM', tail[1]['t1'])

    def test_a_game_not_started_shows_odds_season_stats_key_players_and_injuries(self):
        rows = feed.rows(PRE, 'stats', 'Today at 2:00 PM'); titles = [r['t1'] for r in rows if r['form'] == 'title']
        self.assertEqual(titles[:3], ['Betting Odds', 'Season Stats', 'Key Players']); self.assertIn('Injuries', titles)
        odds = [r for r in rows if r['form'] == 'odds']; self.assertEqual([r['t1'] for r in odds], ['ORL', 'WSH']); self.assertEqual(odds[0]['c5'], '−3.5[CR]−117'); self.assertEqual(odds[0]['c7'], '−173')
        stat = [r for r in rows if r['form'] == 'stat']; self.assertTrue(stat); self.assertTrue(all(0 <= int(r['pct']) <= 100 for r in stat))
        self.assertTrue(all(r['img'] == '' for r in rows))   # no picture on the phone yet: nothing is drawn, never a placeholder
        self.assertEqual([r['t1'] for r in feed.rows(PRE, 'plays')][:1], ['No plays yet'])

    def test_a_finished_basketball_game_has_line_score_team_stats_and_two_box_scores(self):
        urls = {r['photo']: '/p/%d.png' % n for n, t in enumerate(NBA['players']) for g in t['groups'] for r in g['rows']}
        rows = feed.rows(NBA, 'stats', 'Thu at 7:30 PM', urls); titles = [r['t1'] for r in rows if r['form'] == 'title']
        self.assertEqual(titles[:3], ['Betting Odds', 'Team Stats', 'Heat']) if NBA['odds'] else self.assertEqual(titles[:2], ['Team Stats', 'Heat'])
        self.assertIn('Knicks', titles)
        ls = next(r for r in rows if r['form'] == 'head' and r['c7'] == 'T'); self.assertEqual(ls['c6'], '4')
        players = [r for r in rows if r['form'] == 'row' and r['img'].startswith('/p/')]; self.assertGreaterEqual(len(players), 10)
        self.assertTrue(players[0]['t1'].count('[COLOR'), 1); self.assertEqual(players[0]['c1'].isdigit(), True)
        self.assertTrue(any(r['form'] == 'head' and r['t1'] == 'Bench' for r in rows))

    def test_team_stats_begin_with_the_current_score(self):
        for d, label, texts in ((NBA, 'Points', ('108', '105')), (NFL, 'Score', None)):
            stat = [r for r in feed.rows(d, 'stats') if r['form'] == 'stat']
            self.assertEqual(stat[0]['t1'], label)
            if texts: self.assertEqual((stat[0]['c1'], stat[0]['c2']), texts)
            self.assertNotEqual(stat[1]['t1'], label)
        self.assertEqual([r['t1'] for r in feed.rows(PRE, 'stats') if r['form'] == 'stat'][0], 'Points per Game')   # a game not started has no score row

    def test_card_positions_round_only_the_first_and_last_slot(self):
        for tab in feed.TABS:
            rows = feed.rows(NFL, tab)
            run = []
            for r in rows + [{'form': 'gap', 'pos': ''}]:
                if r['pos']:
                    run.append(r)
                    continue
                if run:
                    self.assertEqual([x['pos'] for x in run][0], 'only' if len(run) == 1 else 'first'); self.assertEqual(run[-1]['pos'], 'only' if len(run) == 1 else 'last')
                    self.assertTrue(all(x['pos'] == 'mid' for x in run[1:-1])); run = []

    def test_football_stats_have_one_table_per_category_with_team_tags(self):
        rows = feed.rows(NFL, 'stats'); titles = [r['t1'] for r in rows if r['form'] == 'title']
        for t in ('Team Stats', 'Passing', 'Rushing', 'Receiving', 'Defense'):
            self.assertIn(t, titles)
        passing = rows[[r['t1'] for r in rows].index('Passing') + 1]; self.assertEqual((passing['form'], passing['c4'], passing['c7']), ('head', 'C/ATT', 'INT'))

    def test_plays_are_drives_for_football_and_plays_for_basketball(self):
        nfl = feed.rows(NFL, 'plays'); self.assertEqual(nfl[0]['form'], 'drive'); self.assertTrue({'play', 'plays'} & set(forms(nfl))); self.assertIn('Scoring Plays', [r['t1'] for r in nfl])
        nba = feed.rows(NBA, 'plays'); self.assertEqual(nba[0]['form'], 'play'); self.assertEqual((nba[0]['t1'], nba[0]['c1']), ('End of Game', '0.0'))

    def test_standings_mark_the_two_teams_and_add_recent_form(self):
        rows = feed.rows(PRE, 'standings'); first = [r for r in rows if r['form'] == 'title'][0]['t1']; self.assertIn('Southeast', first)
        mine = [r for r in rows if r['hi'] == '1' and r['form'] == 'row']; self.assertTrue(mine)
        self.assertIn('Recent Form', [r['t1'] for r in rows]); status = [r for r in rows if r['form'] == 'status']
        self.assertTrue(any('[COLOR %s]' % feed.GREEN in r['r'] for r in status)); self.assertTrue(any(r['t1'].count('vs ') or r['t1'].count('at ') for r in status))

    def test_no_detail_says_loading_and_numbers_sit_in_the_right_hand_columns(self):
        self.assertEqual(feed.rows(None, 'stats')[0]['t1'], 'Loading the game')
        c = feed.cells(['W', 'L', 'PCT']); self.assertEqual((c['c5'], c['c6'], c['c7'], c['c1']), ('W', 'L', 'PCT', ''))
        self.assertEqual(len(feed.cells(list('abcdefghij'))), 7)

    def test_tint_lifts_a_dark_team_colour(self):
        self.assertEqual(feed.tint('ff0000'), 'FFFF0000'); self.assertNotEqual(feed.tint('0e2240'), 'FF0E2240'); self.assertEqual(feed.tint(''), 'FF8E8E93')


# The longest position and figures of every sport with key players (made up).
LONGEST = (('A. St. Brown-Williams', 'Starting Pitcher', 'Earned Run Average', '2.96, 12-5, 1.03 WHIP, 218 K'), ('J. Westbrook-Robinson', 'WR', 'Passing Yards', '412-638, 5,213 YDS, 41 TD, 17 INT'),
           ('S. Gilgeous-Alexander', 'SG', 'Points Per Game', '32.7'), ('A. Vasilevskiy', 'G', 'Goals Against Average', '2.41, .918 SV%, 38-12-6'), ('T. Alexander-Arnold', 'Midfielder', 'Goals', '21'))


class KeyPlayers(unittest.TestCase):
    """HOME PC, package 240: the position and the figures of a key player stood over each other."""

    def test_the_figures_have_a_line_of_their_own(self):
        rows = [{'name': name, 'pos': pos, 'team': 'WSH', 'cat': cat, 'value': value, 'photo': ''} for name, pos, cat, value in LONGEST]
        card = feed.key_players_card({'leaders': rows}, {})
        self.assertEqual(forms(card), ['title'] + ['leader'] * len(rows))
        for got, want in zip(card[1:], rows):
            self.assertEqual(got['r'], '')
            self.assertIn(want['name'], got['t1']); self.assertIn(want['pos'] + ' \u00b7 WSH', got['t1'])
            self.assertIn(want['cat'], got['t2']); self.assertTrue(got['t2'].endswith(want['value']))

    def test_no_two_texts_of_such_a_row_share_a_place_on_the_phone_or_the_pc(self):
        import xml.etree.ElementTree as ET, sports_game_feed_page as page, portrait
        root = ET.fromstring('<a>%s</a>' % page.slot(portrait, 0))
        for form, texts in (('leader', 2), ('status', 2)):
            group = next(g for g in root.iter('control') if (g.findtext('visible') or '').endswith('form),%s)' % form))
            boxes = {}
            for c in group.iter('control'):
                words = c.findtext('label') or ''
                if c.get('type') == 'label' and 'feed.0.' in words:
                    x, y, w, h = (int(float(c.findtext(k))) for k in ('left', 'top', 'width', 'height'))
                    boxes.setdefault(words, []).append((x, y, x + w, y + h))
            self.assertEqual(len(boxes), texts, form)
            one, two = boxes.values()
            for a in one:
                for b in two:
                    self.assertFalse(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3], (form, a, b))
            for box in one + two:
                self.assertLessEqual(box[2], page.SIDE + 972 - 30); self.assertLessEqual(box[3], page.HEIGHTS[form])


class QuarterPicker(unittest.TestCase):
    """Owner 2026-11-29: the Play-By-Play showed only the last quarter; a pill per quarter picks one."""
    def detail(self, n=60):
        plays = [{'when': w, 'clock': '%d:00' % (i % 12), 'text': '%s play %d' % (w, i), 'score': '', 'scoring': False}
                 for w, count in (('Q4', n), ('Q3', n), ('Q2', 5), ('Q1', 5), ('OT', 3)) for i in range(count)]   # newest first
        return {'kind': 'basketball', 'state': 'in', 'plays': plays, 'info': {}}

    def test_periods_and_the_default(self):
        d = self.detail()
        self.assertEqual(feed.periods(d), ['Q1', 'Q2', 'Q3', 'Q4', 'OT']); self.assertEqual(feed.current_period(d), 'OT')
        self.assertEqual(feed.periods({'kind': 'football', 'state': 'in', 'plays': []}), []); self.assertEqual(feed.periods(dict(d, state='pre')), [])

    def test_each_quarter_shows_only_its_own_plays(self):
        d = self.detail()
        for q in ('Q1', 'Q2', 'Q3', 'Q4', 'OT'):
            got = [r for r in feed.rows(d, 'plays', '', {}, None, q) if r['form'] == 'play']
            self.assertTrue(got, q); self.assertEqual({r['c2'] for r in got}, {q})
        self.assertEqual({r['c2'] for r in feed.rows(d, 'plays', '', {}, None) if r['form'] == 'play'}, {'OT'})   # opens on the latest quarter
        self.assertEqual({r['c2'] for r in feed.rows(d, 'plays', '', {}, None, 'bogus') if r['form'] == 'play'}, {'OT'})

    def test_a_long_quarter_is_cut_with_a_note_and_the_information_still_closes(self):
        d = self.detail(); d['info'] = {'venue': 'Arena', 'place': 'Town'}
        got = feed.rows(d, 'plays', '', {}, None, 'Q4')
        self.assertLessEqual(len(got), feed.SLOTS)
        self.assertEqual([r['t1'] for r in got if r['form'] == 'note'], ['Showing the latest %d of 60 plays in Q4' % feed.PLAYS_SHOWN])
        self.assertEqual(got[-1]['form'], 'info')

    def test_the_page_has_a_pill_for_each_period(self):
        import xml.etree.ElementTree as ET, sports_game_feed_page as page, portrait
        root = ET.fromstring('<w>%s</w>' % page.quarters(portrait))
        for ident in page.QTR_IDS.values():
            c = root.find(".//control[@id='%d']" % ident); self.assertIsNotNone(c, ident); self.assertGreaterEqual(int(c.findtext('height')), 118)
        self.assertEqual(list(page.QTR_IDS), list(feed.PERIODS))


if __name__ == '__main__':
    unittest.main()
