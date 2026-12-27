"""Source searching runs only while a Sports page is open (owner, build 1037 logs 00858c55 and dad8d2b8)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import sports_presence as presence  # noqa: E402
import sports_sources_prefetch as prefetch  # noqa: E402


class Home:
    def __init__(self):
        self.p = {}

    def getProperty(self, key):
        return self.p.get(key, '')

    def setProperty(self, key, value):
        self.p[key] = value

    def clearProperty(self, key):
        self.p.pop(key, None)


class Presence(unittest.TestCase):
    def test_open_while_a_page_is_up(self):
        home = Home()
        self.assertFalse(presence.is_open(home))
        presence.enter(home)
        presence.enter(home)
        self.assertTrue(presence.is_open(home))
        presence.leave(home, 10)
        self.assertTrue(presence.is_open(home))        # one page is still up
        presence.leave(home, 20)
        self.assertFalse(presence.is_open(home))
        self.assertEqual(home.getProperty(presence.CLOSED_AT), '20')
        presence.enter(home)
        self.assertTrue(presence.is_open(home))        # resumes when a page opens again
        self.assertEqual(home.getProperty(presence.CLOSED_AT), '')

    def test_never_below_zero_and_bad_values(self):
        home = Home()
        presence.leave(home, 1)
        self.assertEqual(presence.count(home), 0)
        home.setProperty(presence.OPEN, 'x')
        self.assertEqual(presence.count(home), 0)

    def test_old_card_is_closed_once(self):
        home, said = Home(), []

        class X:
            @staticmethod
            def executebuiltin(text):
                said.append(text)
        self.assertFalse(presence.close_stale_card(X, home))
        home.setProperty(presence.CARD, '13007')
        self.assertTrue(presence.close_stale_card(X, home))
        self.assertEqual(said, ['Dialog.Close(13007,true)'])
        self.assertFalse(presence.close_stale_card(X, home))


class Provider:
    def __init__(self):
        self.cancelled = []

    def request_game(self, gid):
        return 'tok'

    def searching_game(self, gid, token):
        return not self.cancelled

    def cancel_game_search(self, token):
        self.cancelled.append(token)

    def game(self, gid):
        return {'sources': []}


class Pause(unittest.TestCase):
    def test_a_running_search_stops_when_the_page_closes_and_is_asked_again_later(self):
        provider, said = Provider(), []
        ticks = [0]

        def paused():
            ticks[0] += 1
            return ticks[0] > 2
        look = prefetch.Prefetch(lambda: provider, log=said.append, sleep=lambda s: None, paused=paused)
        look.attempts['g1'] = 0
        look._search(provider, {'id': 'g1', 'league': 'NBA'})
        self.assertEqual(provider.cancelled, ['tok'])
        self.assertNotIn('g1', look.attempts)           # so the next page opening searches it again
        self.assertTrue(any('paused' in line for line in said))

    def test_not_paused_by_default(self):
        provider = Provider()
        done = [0]

        def searching(gid, token):
            done[0] += 1
            return done[0] < 3
        provider.searching_game = searching
        look = prefetch.Prefetch(lambda: provider, sleep=lambda s: None)
        look._search(provider, {'id': 'g1'})
        self.assertEqual(provider.cancelled, [])


if __name__ == '__main__':
    unittest.main()
