"""The file a hosted film goes on with when its host holds it back (stream_spare.py), and who is asked last afterwards. No network: made-up servers."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a running engine
import sys
import threading
import time
import types
import unittest
from unittest import mock

import shared_files  # noqa: E402

sys.path.insert(0, str(shared_files.LIB))
import hosted_shelf  # noqa: E402
import hosted_sources  # noqa: E402
import stream_spare as s  # noqa: E402
import stremio_source  # noqa: E402

GB = 1 << 30


def file(host, quality='1080p', gb=2.0):
    return {'url': 'https://dl.%s/f.mkv' % host, 'quality': quality, 'size': gb * GB}


class Home(dict):
    def getProperty(self, name):
        return self.get(name, '')

    def setProperty(self, name, value):
        self[name] = value


LINK = {'url': 'https://dl.slow.example/f.mkv', 'asked': 'a', 'host': 'slow.example', 'quality': '1080p', 'file': file('slow.example'), 'lost_hosts': [],
        'values': {'action': 'own_play', 'type': 'movie', 'tmdb': '1', 'title': 'Made up', 'lost_step': '2'}}


class Scan:
    """A search that finds `files`, 0.05 s apart."""
    def __init__(self, files):
        self.shelf, self.files, self.stopped = hosted_shelf.Shelf(5), files, False
        self.shelf.lanes = 1
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        for item in self.files:
            time.sleep(0.05)
            self.shelf.add(item)
        self.shelf.lanes = 0

    def wait(self, seconds, check=None):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not self.shelf.files and self.shelf.looking():
            time.sleep(0.01)
        return self.shelf.files[0] if self.shelf.files else None

    def stop(self):
        self.stopped = True


class Find(unittest.TestCase):
    def find(self, files, link=LINK, home=None, opens=lambda item, timeout: True):
        self.asked, self.scan = [], Scan(files)

        def start(*what):
            self.asked.append(what)
            return self.scan
        return s.find(link, lambda: False, home=home, start=start, opens=opens, sleep=lambda n: time.sleep(0.01))

    def test_the_same_quality_from_another_host(self):
        got = self.find([file('other.example', '720p'), file('slow.example'), file('good.example')])
        self.assertEqual(got['url'], 'https://dl.good.example/f.mkv')
        self.assertTrue(self.scan.stopped)
        values, quality, leave, _stop, _log = self.asked[0]
        self.assertEqual((quality, leave), ('1080p', ['slow.example']))
        self.assertNotIn('lost_step', values)

    def test_another_quality_is_never_taken(self):
        self.assertIsNone(self.find([file('other.example', '720p'), file('big.example', '2160p')]))

    def test_a_much_bigger_one_only_when_nothing_else_is_there(self):
        self.assertEqual(self.find([file('big.example', gb=29), file('good.example', gb=2.2)])['url'], 'https://dl.good.example/f.mkv')
        self.assertEqual(self.find([file('big.example', gb=29)])['url'], 'https://dl.big.example/f.mkv')

    def test_what_the_play_had_checked_goes_first(self):
        link = dict(LINK, others=[file('gone.example'), file('known.example')])
        got = self.find([], link, opens=lambda item, timeout: 'known' in item['url'])
        self.assertEqual((got['url'], self.asked), ('https://dl.known.example/f.mkv', []))

    def test_hosts_that_were_slow_before_are_left_out_too(self):
        home = Home()
        s.note_slow(home, 'good.example')
        self.assertIsNone(self.find([file('good.example')], home=home))

    def test_an_unknown_quality_asks_nothing(self):
        self.assertIsNone(self.find([file('good.example')], dict(LINK, quality='')))
        self.assertEqual(self.asked, [])


class Memory(unittest.TestCase):
    def test_half_an_hour_each(self):
        home, now = Home(), [1000.0]
        clock = lambda: now[0]
        s.note_slow(home, 'a.example', clock)
        now[0] += 1000
        s.note_slow(home, 'b.example', clock)
        s.note_slow(home, '', clock)
        self.assertEqual(s.slow(home, clock), ['a.example', 'b.example'])
        now[0] += 900
        self.assertEqual(s.slow(home, clock), ['b.example'])
        home.setProperty(s.SLOW, 'broken')
        self.assertEqual(s.slow(home, clock), [])


class OneLook(unittest.TestCase):
    def until(self, true):
        end = time.monotonic() + 5
        while not true() and time.monotonic() < end:
            time.sleep(0.01)
        self.assertTrue(true())

    def test_it_is_made_once_and_a_dropped_one_says_nothing(self):
        calls, now, go = [], [0.0], threading.Event()

        def look(link, stop):
            calls.append(link['url'])
            go.wait(5)
            return None if stop() else file('good.example')
        spare = s.Spare(look, clock=lambda: now[0])
        spare.start(LINK)
        spare.start(LINK)
        self.until(lambda: calls)
        go.set()
        self.until(lambda: spare.found(LINK))
        self.assertIsNone(spare.found(dict(LINK, asked='another play')))
        self.assertEqual(len(calls), 1)
        spare.drop()
        self.assertIsNone(spare.found(LINK))

    def test_a_look_without_internet_is_no_answer(self):
        for line in ([True, True], [True, False], [False, True], [False, False]):      # before it and after it
            said, answers = [], list(line)
            spare = s.Spare(lambda link, stop: None, log=said.append, offline=lambda: answers.pop(0))
            spare.start(LINK)
            self.until(lambda: len(said) == 2)
            self.assertEqual(spare.nothing(LINK), not any(line), line)
        spare = s.Spare(lambda link, stop: file('good.example'), offline=lambda: True)      # it found one all the same
        spare.start(LINK)
        self.until(lambda: spare.found(LINK))
        spare = s.Spare(lambda link, stop: None, offline=lambda: 1 / 0)
        spare.start(LINK)
        self.until(lambda: spare.at and not spare.running)
        self.assertFalse(spare.nothing(LINK))

    def test_nothing_found_is_not_asked_again_at_once(self):
        calls, now, lines = [], [0.0], []
        spare = s.Spare(lambda link, stop: calls.append(1), clock=lambda: now[0], log=lines.append)
        self.assertFalse(spare.nothing(LINK))      # not looked yet
        for at, count in ((0, 1), (60, 1), (s.AGAIN + 1, 2)):
            now[0] = at
            spare.start(LINK)
            self.until(lambda: len(calls) == count and not spare.running)
        self.assertTrue(spare.nothing(LINK))
        self.assertFalse(spare.nothing(dict(LINK, asked='another play')))
        self.assertFalse([line for line in lines if 'example' in line])

    def test_a_look_that_fails_is_no_file(self):
        spare = s.Spare(lambda link, stop: 1 / 0)
        spare.start(LINK)
        self.until(lambda: not spare.running)
        self.assertIsNone(spare.found(LINK))


class AskedLast(unittest.TestCase):
    """111477 held a film back: the others go first for a while, and for that very film it is not asked at all."""
    ENDPOINTS = [('https://one.example', {}, {'site': '111477', 'p2p_allowed': True}), ('https://two.example', {}, {'site': 'sootio', 'p2p_allowed': True})]

    def lanes(self, request, answer=None):
        import free_http
        import hosted_providers
        turns, began = [], time.monotonic()

        def scan(asked, **options):
            sites = [e[2]['site'] for e in options['endpoints']]
            turns.append((sites, time.monotonic() - began))
            return [dict(file('x.example'), site=sites[0], kind='http')] if sites and sites[0] == answer else []
        with mock.patch.object(free_http, 'check', lambda *a: (free_http.OK, '')), mock.patch.object(free_http, 'p2p_state', lambda *a: 'off'), \
                mock.patch.object(hosted_providers, 'is_on', lambda name, *a: name in ('111477', 'sootio')), mock.patch.object(stremio_source, 'windows_endpoints', lambda *a: self.ENDPOINTS), \
                mock.patch.object(stremio_source, 'configured_endpoints', lambda *a: self.ENDPOINTS), mock.patch.object(stremio_source, 'scan', scan), \
                mock.patch.dict(sys.modules, {'archive_sources': types.SimpleNamespace(scan=lambda *a, **k: None)}), mock.patch.object(hosted_sources, 'SLOW_START_SECONDS', 0.6):
            hosted_sources._scan(dict({'media_type': 'movie', 'title': 'Made Up', 'year': 2001, 'tmdb': '1'}, **request), lambda *a, **k: {'status': 0}, None, None, time.monotonic, 5, time.monotonic,
                                 None, False, windows=True)
        return turns

    def test_one_lane_as_ever(self):
        self.assertEqual([sites for sites, _ in self.lanes({})], [['111477', 'sootio']])

    def test_after_a_hold_back_it_waits_for_the_others(self):
        turns = self.lanes({'slow_hosts': ['111477.xyz']})
        self.assertEqual([sites for sites, _ in turns], [['sootio'], ['111477']])
        self.assertEqual([sites for sites, _ in self.lanes({'slow_hosts': ['workers.dev']})], [['sootio'], ['111477']], 'where its films really come from')
        self.assertEqual([sites for sites, _ in self.lanes({'slow_hosts': ['111477.xyz']}, 'sootio')], [['sootio']], 'not asked when another one had the film')
        self.assertEqual([sites for sites, _ in self.lanes({'slow_hosts': ['other.example']})], [['111477', 'sootio']])

    def test_for_the_lost_film_itself_it_is_not_asked(self):
        import free_http
        asked = []
        with mock.patch.object(free_http, 'http_only_check', lambda *a: (free_http.OK, '')), mock.patch.object(free_http, 'fallback_check', lambda *a: (free_http.OK, '')), \
                mock.patch.object(stremio_source, 'ask', lambda endpoint, *a: (asked.append(endpoint[2]['site']), ([], []))[1]):
            for leave in ([], ['111477.xyz'], ['workers.dev']):
                asked.append(leave)
                stremio_source.scan({'media_type': 'movie', 'imdb': 'tt0000001', 'leave_hosts': leave}, endpoints=self.ENDPOINTS[:1], fetch=lambda *a, **k: {}, has_debrid=False)
        self.assertEqual(asked, [[], '111477', ['111477.xyz'], ['workers.dev']])


if __name__ == '__main__':
    unittest.main()
