"""Stop ends all traffic at once: session paused and engine locked within a second of the press, whatever the try is doing. No Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import engine_net  # noqa: E402
import p2p_engine_rest  # noqa: E402
import p2p_race  # noqa: E402
import p2p_stop  # noqa: E402
import swarm_scan  # noqa: E402
sys.path.insert(0, str(ROOT / 'scripts'))
import test_p2p_engine_pause  # noqa: E402


class Home(dict):
    def getProperty(self, key):
        return self.get(key, '')

    def setProperty(self, key, value):
        self[key] = value

    def clearProperty(self, key):
        self.pop(key, None)


class Stop(unittest.TestCase):
    def attempt(self, home=None, answers=True, rows=()):
        self.calls, self.settings, self.pressed, self.closed = [], {'disable_dht': 'false'}, [], []
        get, put = (lambda k: self.settings.get(k, '')), self.settings.__setitem__

        def call(route):
            self.calls.append((route, time.monotonic()))
            return answers

        def shut():
            p2p_stop.shut((get, put), rows=lambda: list(rows), call=call)
        return p2p_stop.Attempt(home if home is not None else Home(), lambda: bool(self.pressed), shut, lambda: engine_net.locked(get), lambda: self.closed.append(time.monotonic()))

    def test_a_press_while_the_try_is_blocked_pauses_locks_and_closes_within_a_second(self):
        for answers in (True, False):
            attempt = self.attempt(answers=answers)
            began = time.monotonic()
            self.pressed.append(1)
            time.sleep(0.6)      # the try itself is stuck in something else
            self.assertEqual(self.calls[0][0], 'pause')
            self.assertLess(self.calls[0][1] - began, 1.0)
            self.assertTrue(engine_net.locked(lambda k: self.settings.get(k, '')))
            self.assertTrue(self.closed and attempt.stopped() and p2p_stop.HALTED.is_set())
            attempt.finish()

    def test_something_that_opens_the_engine_again_after_the_press_is_shut_again(self):
        attempt = self.attempt()
        self.pressed.append(1)
        time.sleep(0.4)
        self.settings['disable_dht'] = 'false'
        time.sleep(0.4)
        self.assertEqual(self.settings['disable_dht'], 'true')
        attempt.finish()

    def test_a_download_is_paused_by_itself_and_never_removed(self):
        attempt = self.attempt(rows=[{'id': 'd' * 40}])
        self.pressed.append(1)
        time.sleep(0.4)
        attempt.finish()
        self.assertIn('pause/%s' % ('d' * 40), [c[0] for c in self.calls])
        self.assertFalse([c for c in self.calls if 'delete' in c[0]])

    def test_an_older_try_never_shuts_the_engine_under_a_new_one(self):
        home = Home()
        old = self.attempt(home)
        self.pressed.append(1)
        time.sleep(0.4)
        calls = self.calls
        new = self.attempt(home)
        self.assertFalse(p2p_stop.HALTED.is_set())
        old.finish()
        self.assertEqual(len(calls), 1)
        new.finish()

    def test_after_the_press_no_scan_packet_is_sent(self):
        sent = []

        class Sock:
            def sendto(self, data, target):
                sent.append(data)

            def recvfrom(self, size):
                raise OSError

            def settimeout(self, value):
                pass

            def close(self):
                pass
        p2p_stop.HALTED.set()
        try:
            swarm_scan.scrape_one('udp://t.invalid:80', ['a' * 40], 1.0, make_socket=lambda *a: Sock())
        finally:
            p2p_stop.HALTED.clear()
        self.assertEqual(sent, [])

    def test_two_adds_that_never_list_do_not_hold_the_stop(self):
        class Forever:
            def is_alive(self):
                return True

            def join(self, timeout=None):
                time.sleep(timeout or 0)
        p2p_race._REMOVING.update({'a' * 40: Forever(), 'b' * 40: Forever()})
        began = time.monotonic()
        p2p_race.settle(timeout=1)
        self.assertLess(time.monotonic() - began, 1.3)
        p2p_race._REMOVING.clear()

    def test_a_film_closed_early_is_a_stop_and_one_that_ran_out_is_not(self):
        for at, want in ((100, ['stopped', 'done']), (1300, ['done', 'idle'])):
            seen, ticks = [], iter([True, True, False])
            p2p_engine_rest.rest_when_done(lambda: next(ticks), lambda s: False, done=lambda: seen.append('done'), idle=lambda: seen.append('idle') or True,
                                           position=lambda: (at, 1380), stopped=lambda: seen.append('stopped'))
            self.assertEqual(seen, want)

    def test_on_the_phone_stop_pauses_and_locks_nothing(self):
        settings, calls = {'disable_dht': 'false'}, []
        with patch.object(p2p_stop.os, 'name', 'posix'):
            p2p_stop.shut((lambda k: settings.get(k, ''), settings.__setitem__), rows=lambda: [], call=calls.append)
        self.assertEqual((settings, calls), ({'disable_dht': 'false'}, ['pause']))

    def test_an_old_film_closed_after_a_new_try_started_shuts_nothing(self):
        home, shut = Home(), []
        old = self.attempt(home)
        old.finish()
        old.film_closed(lambda: shut.append('old'))
        new = self.attempt(home)
        new.finish()
        old.film_closed(lambda: shut.append('late'))
        self.assertEqual(shut, ['old'])


class Card(test_p2p_engine_pause.Stream):
    def test_after_stop_the_card_does_not_come_back(self):
        def during():
            self.kw['show']('')
            before = len(self.cards)
            p2p_stop.HALTED.set()
            self.kw['show']('Streaming from peers')
            self.assertEqual(len(self.cards), before)
            p2p_stop.HALTED.clear()
            self.kw['show']('Streaming from peers')
            self.assertEqual(len(self.cards), before + 1)
        self.direct(self.pretend(), None, during=during)


if __name__ == '__main__':
    unittest.main()
