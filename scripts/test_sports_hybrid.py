"""Sports on the phone (owner, 2026-11-20): ESPN for every list, time, score and league; our own scrapers only for one game's sources when its page asks (The Crew and The Loop retired 2026-12-06)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import sports_espn  # noqa: E402
import sports_hybrid  # noqa: E402
import sports_model as sm  # noqa: E402

NOW = 1_794_768_300


def event(eid, away, home, start, state='pre', league_path='hockey/nhl'):
    return {'id': eid, 'date': start, 'competitions': [{'status': {'type': {'state': state}}, 'competitors': [
        {'homeAway': 'away', 'score': '0', 'team': {'id': eid + 'a', 'displayName': away, 'shortDisplayName': away.split()[-1], 'abbreviation': 'AWY'}},
        {'homeAway': 'home', 'score': '0', 'team': {'id': eid + 'h', 'displayName': home, 'shortDisplayName': home.split()[-1], 'abbreviation': 'HOM'}}]}]}


def board(*events):
    return {'events': list(events)}


class Espn(sports_espn.EspnProvider):
    """ESPN with canned answers: one NHL game tomorrow, and one UFC card with no two-team game."""
    def __init__(self):
        body = board(event('e1', 'Los Angeles Kings', 'Toronto Maple Leafs', '2026-11-20T23:00Z'))
        def fetch(url):
            if 'mma/ufc' in url:
                return {'events': [{'id': 'u1', 'name': 'UFC 1', 'date': '2026-11-21T01:00Z', 'status': {'type': {'state': 'pre'}},
                                   'competitions': [{'competitors': [{'athlete': {'displayName': 'A Fighter'}}, {'athlete': {'displayName': 'B Fighter'}}]}]}]}
            if 'hockey/nhl' in url:
                return body
            return {'events': []}
        super().__init__(fetch=fetch, clock=lambda: NOW)


def provider(own=None):
    espn = Espn()
    espn.ttl = sports_hybrid.TTL
    p = sports_hybrid.HybridProvider(espn, clock=lambda: NOW, store=(lambda: '', lambda text: None))
    p.own_sources = own
    return p


def wait_until(predicate, seconds=2.0):
    end = threading.Event()
    for _ in range(int(seconds / 0.01)):
        if predicate():
            return True
        end.wait(0.01)
    return predicate()


def own(*found):
    return lambda game, emit=None: list(found)


S1 = {'id': 's1', 'addon': 'Own', 'quality': '1080p', 'language': 'English', 'play': '{}'}


class Lists(unittest.TestCase):
    def test_games_and_leagues_come_from_espn_including_ufc(self):
        p = provider(own())
        games = p.upcoming_games()
        self.assertEqual([sm.versus(g) for g in games], ['Los Angeles Kings at Toronto Maple Leafs', 'A Fighter vs B Fighter'])
        self.assertEqual({g['league'] for g in games}, {'NHL', 'UFC'})
        self.assertIn('UFC', {l['code'] for l in p.leagues()})

    def test_lists_never_start_a_source_search(self):
        calls = []
        p = provider(lambda game, emit=None: calls.append(game) or [])
        p.upcoming_games(); p.live_games(); p.overview(); p.leagues()
        self.assertEqual(calls, [])

    def test_no_sources_until_a_page_asks(self):
        p = provider(own(S1))
        self.assertEqual(p.upcoming_games()[0]['sources'], [])


class Sources(unittest.TestCase):
    def test_a_search_finds_sources_for_that_game_and_ends_with_our_scrapers(self):
        p = provider(own(S1))
        gid = p.upcoming_games()[0]['id']
        token = p.request_game(gid)
        self.assertTrue(wait_until(lambda: not p.searching_game(gid, token)))
        self.assertFalse(p.game_search_failed(token))
        self.assertEqual([s['id'] for s in p.game(gid)['sources']], ['s1'])

    def test_sources_that_arrive_while_searching_join_the_game(self):
        def streaming(game, emit=None):
            emit([S1])
            return [S1, dict(S1, id='s2')]
        p = provider(streaming)
        gid = p.upcoming_games()[0]['id']
        token = p.request_game(gid)
        self.assertTrue(wait_until(lambda: not p.searching_game(gid, token)))
        self.assertEqual({s['id'] for s in p.game(gid)['sources']}, {'s1', 's2'})

    def test_no_scrapers_ends_the_search_empty_and_failed(self):
        p = provider(None)
        gid = p.upcoming_games()[0]['id']
        token = p.request_game(gid)
        self.assertFalse(p.searching_game(gid, token))
        self.assertTrue(p.game_search_failed(token))

    def test_a_scraper_that_cannot_answer_is_a_plain_failure_not_an_empty_list(self):
        def boom(game, emit=None):
            raise OSError('down')
        p = provider(boom)
        gid = p.upcoming_games()[0]['id']
        token = p.request_game(gid)
        self.assertTrue(wait_until(lambda: not p.searching_game(gid, token)))
        self.assertTrue(p.game_search_failed(token))
        self.assertEqual(p.game(gid)['sources'], [])

    def test_a_search_that_finds_nothing_says_none_yet_not_an_error(self):
        p = provider(own())
        gid = p.upcoming_games()[0]['id']
        token = p.request_game(gid)
        self.assertTrue(wait_until(lambda: not p.searching_game(gid, token)))
        self.assertFalse(p.game_search_failed(token))      # "none yet", not a failure
        self.assertEqual(p.game(gid)['sources'], [])

    def test_progress_is_one_step_until_it_finishes_then_silent(self):
        p = provider(own(S1))
        gid = p.upcoming_games()[0]['id']
        self.assertEqual(p.search_progress(gid), (0, 1))
        token = p.request_game(gid)
        self.assertTrue(wait_until(lambda: not p.searching_game(gid, token)))
        self.assertIsNone(p.search_progress(gid))

    def test_a_game_that_is_no_longer_listed_cannot_be_searched(self):
        p = provider(own())
        with self.assertRaises(sm.SportsUnavailable):
            p.request_game('nope')

    def test_cancel_forgets_the_search(self):
        gate = threading.Event()
        p = provider(lambda game, emit=None: gate.wait(2) and [])
        gid = p.upcoming_games()[0]['id']
        token = p.request_game(gid)
        self.assertTrue(p.searching_game(gid, token))
        p.cancel_game_search(token)
        self.assertFalse(p.searching_game(gid, token))
        gate.set()

    def test_a_game_whose_sources_are_known_is_not_searched_again(self):
        calls = []
        p = provider(lambda game, emit=None: calls.append(1) or [S1])
        gid = p.upcoming_games()[0]['id']
        token = p.request_game(gid)
        self.assertTrue(wait_until(lambda: not p.searching_game(gid, token)))
        token = p.request_game(gid)
        self.assertFalse(p.searching_game(gid, token))
        self.assertEqual(len(calls), 1)

    def test_check_now_searches_again_when_the_first_search_found_nothing(self):
        calls = []
        p = provider(lambda game, emit=None: calls.append(1) or [])
        gid = p.upcoming_games()[0]['id']
        token = p.request_game(gid)
        self.assertTrue(wait_until(lambda: not p.searching_game(gid, token)))
        p.request_game(gid)    # a plain repeat is answered at once
        self.assertEqual(len(calls), 1)
        token = p.request_game(gid, fresh=True)   # PC #132: "Check now" and a repeat open never searched again
        self.assertTrue(wait_until(lambda: not p.searching_game(gid, token)))
        self.assertEqual(len(calls), 2)

    def test_the_code_names_neither_the_crew_nor_the_loop_any_more(self):
        text = (ROOT / 'migration/bundled-bootstrap/resources/lib/sports_hybrid.py').read_text()
        for word in ('crew_sources', 'extra_sources', 'use_crew', 'loop_sources'):
            self.assertNotIn(word, text)


class Refresh(unittest.TestCase):
    def test_espn_answers_are_reused_for_eight_seconds_so_scores_stay_live(self):
        seen = []
        clock = [NOW]
        espn = sports_espn.EspnProvider(fetch=lambda url: seen.append(url) or board(), clock=lambda: clock[0])
        espn.ttl = sports_hybrid.TTL
        espn.overview()
        clock[0] = NOW + 3
        espn.overview()
        n_first = len(seen)
        clock[0] = NOW + 9
        espn.overview()
        self.assertGreater(len(seen), n_first)   # asked again after eight seconds
        self.assertLessEqual(sports_hybrid.TTL, 10)


class SharedSources(unittest.TestCase):
    """Owner, build 618: a live game's page searched again for a minute although the service's prefetch had found its sources (separate providers)."""
    def test_sources_one_provider_found_are_there_for_another(self):
        text={'v':''};read=lambda:text['v'];write=lambda value:text.__setitem__('v',value)
        a=sports_hybrid.HybridProvider(_Fake(),clock=lambda:1000.0,store=(read,write),own_sources=lambda game,emit=None:[{'id':'s1','play':'x'}])
        token=a.request_game('g1')
        for _ in range(100):
            if not a.searching_game('g1',token):break
            import time;time.sleep(.01)
        b=sports_hybrid.HybridProvider(_Fake(),clock=lambda:1010.0,store=(read,write))
        self.assertEqual([x['id'] for x in b.game('g1')['sources']],['s1'])
        self.assertFalse(b.searching_game('g1',b.request_game('g1')))      # nothing to look for: it is "done" at once
    def test_a_stale_shared_list_is_ignored_and_only_the_newest_games_are_kept(self):
        import json
        text={'v':json.dumps({'old':{'at':1.0,'sources':[{'id':'s'}]}})};read=lambda:text['v'];write=lambda value:text.__setitem__('v',value)
        p=sports_hybrid.HybridProvider(_Fake(),clock=lambda:1000.0+sports_hybrid.FOUND_TTL+5,store=(read,write))
        self.assertEqual(p.game('g1')['sources'],[])
        for n in range(sports_hybrid.FOUND_MAX+3):p._publish('g%d'%n,[{'id':'s'}])
        self.assertLessEqual(len(json.loads(text['v'])),sports_hybrid.FOUND_MAX)
    def test_a_corrupt_shared_text_never_breaks_a_page(self):
        text={'v':'{not json'};p=sports_hybrid.HybridProvider(_Fake(),store=(lambda:text['v'],lambda value:None))
        self.assertEqual(p.game('g1')['sources'],[])


class _Fake:
    def refresh(self):pass
    def game(self,gid):return {'id':gid,'state':'live','league':'NCAAB','start':1,'away':{'name':'a'},'home':{'name':'b'}}
    def live_games(self,league=None):return [self.game('g1')]
    def upcoming_games(self,league=None):return []
    def leagues(self):return []
    def overview(self):return {'updated':0}


if __name__ == '__main__':
    unittest.main()
