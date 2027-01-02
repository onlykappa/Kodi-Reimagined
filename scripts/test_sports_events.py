"""ISSUE-508: a race or a tournament (no second side) shows its league's logo where team crests go: in Up next and on the game page."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import copy
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path[:0] = [str(BOOT), str(BOOT / 'resources/lib')]
import sports_game as game_page
import sports_game_page as page
import sports_logos as logos
import sports_model as sm
import sports_rows as rows
import portrait  # noqa: F401

NOW = 1794768300
PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 300


def events():
    provider = sm.Sample(now=NOW, events=True)
    return {g['league']: g for g in provider.upcoming if g['id'].startswith('espn:')}, provider


class Rows(unittest.TestCase):
    def test_an_event_is_told_from_a_two_team_game_and_has_its_league_logo(self):
        found, provider = events()
        self.assertTrue(rows.is_event(found['F1'])); self.assertTrue(rows.is_event(found['PGA'])); self.assertFalse(rows.is_event(provider.game('epl-1')))
        self.assertEqual(rows.league_url(found['F1'], False), 'https://a.espncdn.com/i/teamlogos/leagues/500/f1.png')
        self.assertIn('combiner/i?img=', rows.league_url(found['F1'])); self.assertEqual(rows.league_url({'league': 'NOPE'}), '')
        self.assertEqual(rows.crest_urls([found['F1']]), [rows.league_url(found['F1'])])
        self.assertEqual(len(rows.crest_urls([provider.game('epl-1')])), 2)

    def test_an_event_row_is_a_centred_stack_with_the_logo_title_and_time(self):
        found, _ = events()
        game = found['F1']; url = rows.league_url(game)
        props = rows.row_props(game, NOW, 0, {url: '/p/f1.png'})
        self.assertEqual((props['lines'], props['event.logo'], props['title']), ('2', '/p/f1.png', 'Qatar Airways Qatar Grand Prix'))
        self.assertTrue(props['evline'].startswith('F1 · [B][COLOR FFFFFFFF]') and props['evline'].endswith('[/COLOR][/B]'))
        self.assertEqual(rows.row_props(game, NOW, 0, {})['event.logo'], '')          # logo not on the phone yet: the neutral ring
        two = rows.row_props(sm.Sample(now=NOW).game('epl-1'), NOW, 0, {}); self.assertEqual((two['lines'], two['evline'], two['event.logo']), ('1', '', ''))
        for key in ('evline', 'event.logo'): self.assertIn(key, rows.KEYS)

    def test_the_row_draws_the_logo_title_and_line_at_the_games_row_height(self):
        text = (BOOT / 'resources/lib/sports_upcoming_page.py').read_text()
        self.assertIn("u.P(key + 'event.logo')", text); self.assertIn("u.P(key + 'evline')", text); self.assertIn("u.P(key + 'title')", text)
        self.assertNotIn('p.textbox(p.SIDE + 43, 36', text)


class GamePage(unittest.TestCase):
    def test_the_model_marks_an_event_and_gives_it_the_league_logo_and_the_circuit(self):
        found, provider = events()
        game = found['F1']
        props, _ = game_page.model(game, NOW, 0, crests={rows.league_url(game, False): '/p/f1-big.png'})
        self.assertEqual((props['event'], props['away.crest'], props['event.sub']), ('true', '/p/f1-big.png', 'Lusail International Circuit'))
        self.assertEqual((props['away.name'], props['hero.lines']), ('Qatar Airways Qatar Grand Prix', '2'))
        withplace = dict(game, venue=('Lusail International Circuit', 'Lusail, Qatar'))   # ESPN's venue is (name, place): the page printed "('', '')" (owner screenshot IMG_0764)
        self.assertEqual(game_page.model(withplace, NOW, 0)[0]['event.sub'], 'Lusail International Circuit \u00b7 Lusail, Qatar')
        self.assertEqual(game_page.model(dict(game, venue=('', '')), NOW, 0)[0]['event.sub'], '')
        team, _ = game_page.model(copy.deepcopy(provider.game('epl-1')), NOW, 0)
        self.assertEqual((team['event'], team['event.sub']), ('', ''))
        live = copy.deepcopy(game); live['state'] = 'live'; live['clock'] = 'Lap 12'
        self.assertIn('LIVE', game_page.model(live, NOW, 0)[0]['when'])

    def test_the_page_draws_an_event_hero_apart_from_the_team_hero(self):
        xml = page.page(portrait); ET.fromstring(xml)
        self.assertIn('Window().Property(event),true', xml); self.assertIn('Window().Property(event.sub)', xml)
        self.assertIn('!String.IsEqual(Window().Property(event),true)', xml)

    def test_the_leagues_logo_is_kept_like_a_crest(self):
        url = 'https://a.espncdn.com/i/teamlogos/leagues/500/f1.png'
        with tempfile.TemporaryDirectory() as tmp:
            kept = logos.crest(tmp, url, lambda address: PNG)
            self.assertTrue(kept.endswith('.png')); self.assertEqual(logos.crests(tmp, [url, ''], lambda address: b''), {url: kept})


if __name__ == '__main__':
    unittest.main()
