"""The sooti.info fallback's rest and request budget survive a new interpreter and a restart, in one small file in the app's data folder that holds times only; and the fallback
stays what Sir allowed (2026-12-25): the two pinned configurations (sooti.info, then 111477), one request per play each, a failing server leaving exactly "nothing found", a cancel that ends at once, and no
request before a play. Made-up answers and a stand-in Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import unittest
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
LIB = str(shared_files.LIB)
sys.path.insert(0, LIB)
sys.path.insert(0, HERE)
import hosted_sources as hs  # noqa: E402
import stremio_source as ss  # noqa: E402
from test_fallback_gate import MOVIE, Kodi  # noqa: E402

DAY = 86400
FILE = 'stremio_limits.json'
ENDPOINT = ss.CANDIDATE


def reply(status=200, body='{"streams": []}', headers=None, error=''):
    return {'status': status, 'headers': headers or {}, 'body': body, 'final': '', 'error': error}


class Limits(Kodi):
    def setUp(self):
        Kodi.setUp(self)
        # Isolate this service's persisted budget and cancellation. The complete
        # Windows two-endpoint order is covered by test_fallback_gate/111477.
        endpoint = mock.patch.object(ss, 'configured_endpoints', return_value=[ss.CANDIDATE])
        endpoint.start()
        self.addCleanup(endpoint.stop)
        self.answer = reply(429, '', {'retry-after': '3600'})
        self.asked = []
        self.wall = 1800000000.0
        if hasattr(ss, 'wall'):
            patch = mock.patch.object(ss, 'wall', lambda: self.wall)
            patch.start()
            self.addCleanup(patch.stop)

    def fetch_sooti(self, url, headers=None, byte_range=None, timeout=None):
        self.asked.append(url)
        return self.answer

    def ask(self):
        """One ask of the fallback, as a new interpreter would make it: nothing kept in memory. -> True when a request went out."""
        ss._rest.clear()
        ss._budgets.clear()
        before = len(self.asked)
        ss.scan(MOVIE, fetch=self.fetch_sooti)
        return len(self.asked) > before

    def saved(self):
        with open(os.path.join(self.data, FILE), encoding='utf-8') as handle:
            return handle.read()


class Persisted(Limits):
    def test_a_rest_survives_a_new_interpreter(self):
        self.assertTrue(self.ask())
        self.answer = reply()
        self.wall += 1800
        self.assertFalse(self.ask(), 'still resting')
        self.wall += 1801
        self.assertTrue(self.ask(), 'the hour is over')

    def test_a_limit_on_a_file_is_saved_too(self):
        listing = json.dumps({'streams': [{'name': 'x', 'title': 'Old.Film.1968.720p.mkv\n3.00 GB', 'url': 'https://files.example/a.mkv'}]})
        self.answer = reply(200, listing)
        probe = lambda url, headers=None, byte_range=None, timeout=None, read=1: {'status': 429, 'headers': {'retry-after': '7200'}, 'location': '', 'body': '', 'error': ''}
        ss.scan(MOVIE, fetch=self.fetch_sooti, probe=probe, min_bytes=0)
        self.answer = reply()
        self.wall += 7000
        self.assertFalse(self.ask())

    def test_a_rest_is_never_longer_than_a_day_however_the_clock_moves(self):
        self.answer = reply(429, '', {'retry-after': str(30 * DAY)})
        self.assertTrue(self.ask())
        self.answer = reply()
        self.wall += DAY + 1
        self.assertTrue(self.ask(), 'capped at a day')
        self.answer = reply(429, '', {'retry-after': str(DAY)})
        self.assertTrue(self.ask())
        self.answer = reply()
        self.wall -= 400 * DAY      # the PC clock is set back a year and more
        self.assertTrue(self.ask(), 'a saved time from the future is not trusted')

    def test_the_request_budget_survives_a_new_interpreter(self):
        self.answer = reply()
        sent = sum(1 for _ in range(12) if self.ask())
        self.assertEqual(sent, 10, 'ten in ten minutes, whatever the interpreter')
        self.wall += 601
        self.assertTrue(self.ask())

    def test_the_file_holds_times_only(self):
        self.ask()
        self.wall += 4000
        self.answer = reply()
        self.ask()
        text = self.saved()
        for word in ('sooti', 'http', 'tt0063350', 'Old', 'Film', 'movie', 'mkv'):
            self.assertNotIn(word, text)
        data = json.loads(text)
        self.assertEqual(len(data), 1, 'one short record per address')      # setUp asks this one server alone
        for key, record in data.items():
            self.assertTrue(re.fullmatch(r'[0-9a-f]{16}', key))
            self.assertLessEqual(set(record), {'rest', 'asked'})
            self.assertTrue(all(isinstance(v, (int, float)) for v in record.get('rest', []) + record.get('asked', [])))

    def test_a_damaged_or_unwritable_file_never_breaks_a_play(self):
        self.answer = reply()
        for content in (b'', b'not json', b'[1,2]', b'{"x": 5}', b'\xff\xfe', b'{"%s": {"rest": ["a", "b"], "asked": "c"}}' % ss_key()):
            with open(os.path.join(self.data, FILE), 'wb') as handle:
                handle.write(content)
            self.assertTrue(self.ask(), repr(content))
        os.unlink(os.path.join(self.data, FILE))
        os.mkdir(os.path.join(self.data, FILE))      # a folder where the file should be: cannot be read, cannot be written
        self.assertTrue(self.ask())
        self.answer = reply(429, '', {'retry-after': '600'})
        self.assertTrue(self.ask())

    def test_our_own_sources_rests_are_not_saved(self):
        hs._rest['4khdhub'] = time.time() + 600
        self.ask()
        self.assertNotIn('4khdhub', self.saved())


class Allowed(Limits):
    """What Sir allowed, and no more. Most of this already held; these tests fail if it changes."""
    def fetch(self, url, headers=None, byte_range=None, timeout=None):
        if not url.startswith(ENDPOINT[0]):
            return Kodi.fetch(self, url, headers, byte_range, timeout)
        self.asked.append(url)
        if callable(self.answer):
            return self.answer()
        return self.answer

    def play(self, answer=None, probe=None):
        """One play through hosted_sources.start, as own_play makes it -> (result, requests to the server, seconds)."""
        ss._rest.clear()
        ss._budgets.clear()
        hs.forget_memory()
        try:
            os.unlink(os.path.join(self.data, FILE))
        except OSError:
            pass
        self.asked[:] = []
        if answer is not None:
            self.answer = answer
        started = time.monotonic()
        scan = hs.start(MOVIE, log=lambda text: None)
        found = scan.wait(hs.SCAN_SECONDS)
        return found, len(self.asked), time.monotonic() - started

    def test_only_the_reviewed_explicit_account_free_http_configuration(self):
        import sootio_http
        self.assertEqual(ss.CANDIDATE, ('https://sooti.click', sootio_http.configuration()))
        other = ss.stremio_111477
        self.assertEqual(ss.ENDPOINTS, (ss.CANDIDATE, other.ENDPOINT), 'sooti first, then 111477, and nothing else')
        self.assertEqual((other.ORIGIN, other.CONFIG), ('https://st.111477.xyz', 'https://a.111477.xyz/::sort=file-asc::limit=2'))
        self.assertTrue(other.ENDPOINT[0].startswith(other.ORIGIN + '/config/'))
        self.assertEqual(other.ENDPOINT[1], {}, 'nothing of ours is sent along')
        self.assertEqual(other.ENDPOINT[2], {'p2p_allowed': True, 'max_candidates': 2, 'filter_non_feature': True, 'workers': 1, 'site': '111477', 'plan_limit_reset_utc': True})
        self.assertIs(ss.AGGREGATE, False)
        self.assertEqual(ss.Policy().attempts, 1, 'no retries')

    def test_every_failing_server_leaves_nothing_found_after_one_request(self):
        for name, answer in (('down', reply(0, '', error='URLError')), ('rubbish', reply(200, '<html>not json')), ('wrong shape', reply(200, '{"streams": 5}')), ('429', reply(429, '')),
                             ('503', reply(503, '')), ('500', reply(500, '')), ('challenge', reply(403, 'just a moment', {'cf-mitigated': 'challenge'}))):
            with self.subTest(name):
                found, requests, seconds = self.play(answer)
                self.assertEqual((found, requests), (None, 1))
                self.assertLess(seconds, 5)

    def test_a_fetch_that_raises_is_nothing_found(self):
        def boom():
            raise OSError('x')
        self.assertEqual(self.play(boom)[:2], (None, 1))

    def held(self):
        """An answer that does not come until the test releases it."""
        release, entered = threading.Event(), threading.Event()
        self.addCleanup(release.set)

        def wait():
            entered.set()
            release.wait(20)
            return reply(200, self.listing())
        return wait, entered, release

    def listing(self):
        return json.dumps({'streams': [{'name': 'x', 'title': 'Old.Film.1968.720p.mkv\n3.00 GB', 'url': 'https://files.example/a.mkv'}]})

    def test_a_slow_server_does_not_hold_the_play_past_its_end(self):
        wait, entered, release = self.held()
        self.answer = wait
        with mock.patch.object(ss, 'verify') as verify:
            scan = hs.start(MOVIE, log=lambda text: None)
            self.assertTrue(entered.wait(5))
            started = time.monotonic()
            self.assertIsNone(scan.wait(0.5))
            self.assertLess(time.monotonic() - started, 1.5)
            scan.stop()      # own_play stops the scan when its wait ends
            release.set()
            scan._thread.join(5)
            self.assertFalse(verify.called, 'stopped: no file is checked afterwards')

    def test_a_cancel_during_the_request_ends_at_once_and_nothing_plays(self):
        wait, entered, release = self.held()
        self.answer = wait
        cancelled = threading.Event()
        with mock.patch.object(ss, 'verify') as verify:
            scan = hs.start(MOVIE, log=lambda text: None, cancel=cancelled.is_set)
            self.assertTrue(entered.wait(5))
            cancelled.set()
            started = time.monotonic()
            self.assertIsNone(scan.wait(hs.SCAN_SECONDS))
            self.assertLess(time.monotonic() - started, 1.0)
            release.set()
            scan._thread.join(5)
            self.assertFalse(verify.called)

    def test_a_cancel_during_the_file_check_ends_at_once_and_nothing_plays(self):
        release, entered = threading.Event(), threading.Event()
        self.addCleanup(release.set)

        class Opener(object):
            def open(self, request, timeout=None):
                entered.set()
                release.wait(20)
                raise OSError('closed')
        self.answer = reply(200, self.listing())
        cancelled = threading.Event()
        with mock.patch('urllib.request.build_opener', lambda *a: Opener()), mock.patch.object(hs, 'public', lambda url: True):
            scan = hs.start(MOVIE, log=lambda text: None, cancel=cancelled.is_set)
            self.assertTrue(entered.wait(5), 'the file check is under way')
            cancelled.set()
            started = time.monotonic()
            self.assertIsNone(scan.wait(hs.SCAN_SECONDS))
            self.assertLess(time.monotonic() - started, 1.0)
            scan._thread.join(5)
            self.assertFalse(scan._thread.is_alive(), 'the scan itself ends without waiting for the check')
            release.set()


class BeforeAPlay(unittest.TestCase):
    """Nothing is asked until somebody presses Play: not by importing, not by the service, not by a title page and its prefetch."""
    def test_importing_the_modules_opens_no_connection(self):
        code = ('import socket, sys\n'
                'made = []\n'
                'def no(*a, **k):\n'
                '    made.append(1)\n'
                '    raise OSError("no network")\n'
                'socket.socket.connect = socket.socket.connect_ex = socket.getaddrinfo = socket.create_connection = no\n'
                'sys.path.insert(0, %r)\n'
                'import free_http, hosted_sources, stremio_source, own_play, own_prefetch\n'
                'print(len(made))\n') % os.path.abspath(LIB)
        out = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, timeout=60)
        self.assertEqual((out.returncode, out.stdout.strip()), (0, '0'), out.stderr[-600:])

    def test_only_a_play_reaches_the_fallback(self):
        users = {'stremio_source': set(), 'hosted': set()}
        for _, path in shared_files.walk():
            text = path.read_text(encoding='utf-8', errors='replace')
            if re.search(r'(?m)^\s*(import|from) .*\bstremio_source\b', text):
                users['stremio_source'].add(path.name)
            if re.search(r'hosted_sources\.start\(|\bstart_hosted\(|\bstart_late\(|hosted_sources\.scan\(', text):
                users['hosted'].add(path.name)
        self.assertEqual(users['stremio_source'], {'hosted_sources.py', 'hosted_providers.py',
                         'sootio_http.py', 'hosted_service_address.py', 'catalogue_refresh.py', 'provider_discovery.py', 'pc_downloads.py', 'hosted_download.py', 'skip_intro.py', 'own_play.py'})
        for name in ('catalogue_refresh.py', 'provider_discovery.py', 'pc_downloads.py', 'hosted_download.py', 'skip_intro.py', 'own_play.py'):
            text = Path(LIB, name).read_text(encoding='utf-8')
            self.assertNotIn('stremio_source.scan(', text)  # these jobs import Retry-After parsing only, Skip intro and a play with hosted files only the episode's IMDb number
        self.assertEqual(users['hosted'] - {'hosted_sources.py'}, {'own_play.py', 'hosted_download.py', 'next_ahead.py', 'search_ahead.py', 'stream_spare.py'},      # a download somebody asked for is as good as a play; so is the next
                         'the lists never start it, and an open page only on Windows, by the rules in search_ahead.py (Sir, 2026-12-31)')      # episode in the last minutes of this one (Advisor 2026-12-30): one search, taken over by its play; and a film that stands still looks for another file
        with open(os.path.join(LIB, 'own_play.py'), encoding='utf-8') as handle:
            main = handle.read()
        main = main[main.index('\ndef main('):]
        self.assertEqual((main.count('start_hosted('), main.count('start_late(')), (1, 1), 'both only inside the play itself')


def ss_key():
    import hashlib
    return hashlib.sha256(ENDPOINT[0].encode('utf-8')).hexdigest()[:16].encode('ascii')


if __name__ == '__main__':
    unittest.main()
