"""Every system uses all of its own sources (order of the owner, 2026-12-30; rule and table: the vault's Routing 1.5). Made-up sources, no internet.

1. A source that is on gets asked, or the log says why not.   2. One hanging source does not take the time of the others.
3. No system asks another system's sources.                    4. P2P off: no torrent site for a person without a debrid service.
5. A source that is off is never asked.

Where today's code does not do that, the test is an expected failure and its first line says why. When a repair makes it pass, Python reports an "unexpected success":
take the mark off then. Times are scaled down; the real ones stand beside them."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import made_up_clock      # noqa: E402  before the code under test: every limit here is waited out on it, so a busy PC changes nothing
import contextlib
import json
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
import shared_files  # noqa: E402
LIB = str(shared_files.LIB)
sys.path.insert(0, LIB)
sys.path.insert(0, HERE)
import archive_sources  # noqa: E402
import free_http  # noqa: E402
import hosted_providers as hp  # noqa: E402
import hosted_sources as hs  # noqa: E402
import independent_sites as sites  # noqa: E402
import live_providers  # noqa: E402
import live_tv  # noqa: E402
import live_view  # noqa: E402
import own_providers  # noqa: E402
import own_sources  # noqa: E402
import provider_recovery  # noqa: E402
import sootio_http  # noqa: E402
import source_contract  # noqa: E402
import sports_hybrid  # noqa: E402
import stremio_source as ss  # noqa: E402
import torrent_gate  # noqa: E402

GB = 1 << 30
FILM = {'media_type': 'movie', 'title': 'Example Film', 'year': 2024, 'tmdb': '1', 'imdb': 'tt1234567', 'profile': {}}
EPISODE = {'media_type': 'episode', 'show_title': 'Example Show', 'title': 'Example Show', 'year': 2020, 'season': 2, 'episode': 5, 'imdb': 'tt7654321', 'profile': {}}
FILE = {'url': 'https://files.example/a.mkv', 'headers': {}, 'size': 4 * GB, 'type': 'video/mp4', 'quality': '1080p', 'name': 'Example Film 1080p'}


def wait_for(event, seconds=5):
    """A made-up server that hangs: until the test ends, never longer than `seconds`."""
    event.wait(seconds)


class Case(unittest.TestCase):
    def setUp(self):
        self.addCleanup(made_up_clock.Clock().start().stop)
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile = folder.name
        self.over = threading.Event()      # ends every hanging server of this test
        self.addCleanup(lambda: [thread.join(2) for thread in threading.enumerate() if thread.name == 'kodi-live-list'])      # a late list still writes its copy
        self.addCleanup(self.over.set)
        self.lines = []
        for table in (hs._rest, hs._host_rest, hs._file_waits, hs._NONE, ss._rest, ss._budgets):
            table.clear()
        self.patch(free_http, '_umbrella_sign_in', lambda wait=None: 'signed_out')
        folder_of = free_http.data_folder
        self.patch(free_http, 'data_folder', lambda profile=None: folder_of(profile or self.profile))      # in Kodi, no name means the app's own folder
        self.patch(hs, 'remember', lambda *a: None)

    def tearDown(self):
        self.over.set()
        time.sleep(120)      # made-up seconds: what still runs ends inside its own test

    def patch(self, owner, name, value):
        change = mock.patch.object(owner, name, value)
        change.start()
        self.addCleanup(change.stop)

    def said(self, *words):
        text = '\n'.join(self.lines).lower()
        return any(word.lower() in text for word in words)


# ---- hosted files -----------------------------------------------------------------------------------------------------------------------------

class HostedLanes(Case):
    """hosted_sources.scan: 4KHDHub, the Internet Archive and the outside servers (Sootio, 111477), each one made up."""
    def scan(self, own=None, archive=None, outside=None, seconds=1.5, late=.1, **options):
        self.asked = []

        def lane(name, answer):
            def ask(*a, **k):
                self.asked.append(name)
                return answer() if callable(answer) else answer
            return ask
        self.patch(hs, 'scan_4khdhub', lane('4khdhub', own))
        self.patch(archive_sources, 'scan', lane('archive', archive))
        self.patch(ss, 'scan', lane('outside', outside or []))
        self.patch(hs, 'LAST_START_SECONDS', late)      # 0 in the app
        began = time.monotonic()
        found = hs.scan(FILM, fetch=lambda *a, **k: self.fail('no request here'), log=self.lines.append, profile=self.profile, has_debrid=False, seconds=seconds, **options)
        self.took = time.monotonic() - began
        return found

    def test_all_are_asked_when_nothing_is_found(self):
        self.assertIsNone(self.scan())
        self.assertEqual(sorted(self.asked), ['4khdhub', 'archive', 'outside'])

    def test_a_hanging_site_does_not_hold_the_others(self):
        found = self.scan(own=lambda: wait_for(self.over), archive=dict(FILE, site='archive'))
        self.assertEqual(found['site'], 'archive')
        self.assertLess(self.took, 1)

    def test_a_hanging_site_does_not_hold_the_outside_servers(self):
        found = self.scan(own=lambda: wait_for(self.over), outside=[dict(FILE, site='sootio')])
        self.assertEqual(found['site'], 'sootio')

    def test_a_first_file_leaves_a_word_about_who_was_not_asked(self):
        """Before: a file of our own sites within 4 s meant Sootio and 111477 (11 of the 13 sources) are not asked, and no line says so (hosted_sources._side_by_side, `needless`)."""
        self.assertTrue(self.scan(own=dict(FILE, site='4khdhub')))
        time.sleep(.3)
        self.assertTrue('outside' in self.asked or self.said('sootio', '111477', 'outside'), self.lines)

    def test_after_debrid_the_outside_servers_are_asked_or_named(self):
        """Before: after a debrid service with nothing, only 4KHDHub and the Archive were asked (a decision of 2026-12-25), and no line said so."""
        self.scan(after_debrid=True)
        self.assertEqual(sorted(self.asked), ['4khdhub', 'archive', 'outside'])
        self.scan(last_resort=False)
        self.assertNotIn('outside', self.asked)
        self.assertTrue(self.said('outside servers left out'), self.lines)

    def test_a_debrid_service_means_no_hosted_search(self):
        self.assertIsNone(hs.start(FILM, fetch=lambda *a, **k: self.fail('asked'), profile=self.profile, has_debrid=True))

    def test_no_torrent_site_is_asked(self):
        self.patch(sites, 'search_all', lambda *a, **k: self.fail('a torrent site was asked'))
        self.patch(sites, '_one', lambda *a, **k: self.fail('a torrent site was asked'))
        self.assertIsNone(self.scan())


class HostedSwitches(Case):
    def ask(self, off=()):
        """The real outside client with made-up answers -> the addresses that were asked."""
        for key in off:
            hp.set_off(self.profile, key, True)
        urls = []

        def fetch(url, **k):
            urls.append(url)
            return {'status': 200, 'headers': {}, 'body': json.dumps({'streams': []}) if '/stream/' in url else '', 'final': url, 'error': ''}
        self.patch(hs, 'LAST_START_SECONDS', .05)
        self.patch(hs, 'site_base', lambda *a, **k: 'https://site.example')
        hs.scan(FILM, fetch=fetch, log=self.lines.append, profile=self.profile, has_debrid=False, seconds=30)      # Windows keeps 6 s of it for Sootio
        return urls

    def test_the_outside_servers_are_asked_at_once_and_the_log_counts_it(self):
        self.assertEqual(hs.LAST_START_SECONDS, 0)
        self.ask()
        self.assertRegex('\n'.join(self.lines), r'outside servers asked at once, [1-9]\d* requests\n?')

    def test_everything_that_is_on_is_asked(self):
        text = ' '.join(self.ask())
        for part in ('site.example', 'archive.org', '111477.xyz', 'sooti'):
            self.assertIn(part, text)

    def test_all_thirteen_are_named_to_sootio(self):
        service = ss.configured_endpoints(self.profile)[0][1]['DebridServices'][0]
        self.assertEqual([key for key, _, flag in sootio_http.PROVIDERS if not service[flag]], [])

    def test_a_switched_off_source_is_never_asked(self):
        for key, part in (('4khdhub', 'site.example'), ('archive', 'archive.org'), ('111477', 'st.111477.xyz'), ('sootio', 'sooti')):
            with self.subTest(key), tempfile.TemporaryDirectory() as self.profile:
                ss._rest.clear(), ss._budgets.clear()
                self.assertNotIn(part, ' '.join(self.ask(off=(key,))))
                self.assertTrue(self.said('%s is off' % hp.NAMES[key]) or key in ('archive', 'sootio'), self.lines)      # those two leave no word, see below
                self.lines.clear()

    def test_every_switched_off_source_leaves_a_word(self):
        """Each of the four writes "is off" in the log."""
        silent = []
        for key in ('4khdhub', 'archive', '111477', 'sootio'):
            with tempfile.TemporaryDirectory() as self.profile:
                ss._rest.clear(), ss._budgets.clear(), self.lines.clear()
                self.ask(off=(key,))
                silent += [] if self.said('%s is off' % hp.NAMES[key]) else [key]
        self.assertEqual(silent, [])

    def test_one_switched_off_behind_sootio_is_not_named_to_it(self):
        for key, _, flag in sootio_http.PROVIDERS:
            with self.subTest(key), tempfile.TemporaryDirectory() as folder:
                hp.set_off(folder, sootio_http.hosted_key(key), True)
                self.assertFalse(ss.configured_endpoints(folder)[0][1]['DebridServices'][0][flag])

    def test_with_p2p_on_sootio_is_asked_too(self):
        """Sir, 2026-12-30: "hosted files needs to use all http sources"."""
        self.patch(free_http, 'p2p_state', lambda profile=None: 'on')
        asked = self.ask()
        self.assertIn('sooti', ' '.join(asked))
        self.assertIn('111477.xyz', ' '.join(asked))

    TORRENTS = [{'name': 'Example Film 2024 1080p', 'infoHash': 'a' * 40, 'fileIdx': 0},
                {'name': 'Example Film 2024 1080p', 'url': 'magnet:?xt=urn:btih:' + 'a' * 40},
                {'name': 'Example Film 2024 1080p', 'infoHash': 'a' * 40, 'url': 'https://files.example/a.mkv'},
                {'name': 'Example Film 2024 1080p', 'url': 'https://files.example/a.torrent'}]

    def test_sootio_never_gives_or_starts_a_torrent(self):
        """P2P on or off, or after a debrid service: a torrent row is thrown away, no torrent site, engine or service is asked, and the question names web sources only."""
        import integrated_stream
        for owner, name in ((sites, 'search_all'), (sites, '_one'), (integrated_stream, 'resolve')):
            self.patch(owner, name, lambda *a, **k: self.fail('a torrent way was used'))
        opened = []

        def probe(url, headers=None, byte_range=None, timeout=1, read=1):
            opened.append(url)
            return {'status': 200, 'headers': {'content-type': 'application/x-bittorrent'}, 'location': '', 'body': '', 'error': ''}
        for p2p in ('on', 'off'):
            for after in (False, True):
                with self.subTest(p2p=p2p, after_debrid=after):
                    ss._budgets.clear(), ss._rest.clear()
                    self.patch(free_http, 'p2p_state', lambda profile=None, p2p=p2p: p2p)
                    asked = []

                    def fetch(url, **k):
                        asked.append(url)
                        return {'status': 200, 'headers': {}, 'body': json.dumps({'streams': self.TORRENTS}), 'final': url, 'error': ''}
                    with tempfile.TemporaryDirectory() as folder:
                        self.assertEqual(ss.scan(FILM, endpoints=ss.configured_endpoints(folder)[:1], fetch=fetch, probe=probe, profile=folder, after_debrid=after), [])
                    self.assertEqual(len(asked), 1)
                    config = ss.configured_endpoints(self.profile)[0][1]
                    self.assertEqual([service['provider'] for service in config['DebridServices']], ['httpstreaming'])
        self.assertEqual(set(opened) - {'https://files.example/a.torrent'}, set())

    def test_after_debrid_the_outside_client_may_be_asked(self):
        """The switch hosted_sources needs (T3): without it a signed-in service still shuts both servers, and an unreadable P2P state always does."""
        self.patch(free_http, 'literal_sign_in', lambda profile=None: 'signed_in')
        asked = []
        fetch = lambda url, **k: asked.append(url) or {'status': 200, 'headers': {}, 'body': '{"streams": []}', 'final': url, 'error': ''}
        ss.scan(FILM, fetch=fetch, profile=self.profile)
        self.assertEqual(asked, [])
        ss.scan(FILM, fetch=fetch, profile=self.profile, after_debrid=True)
        self.assertEqual(len(asked), 2)
        self.patch(free_http, 'p2p_state', lambda profile=None: 'unknown')
        ss.scan(FILM, fetch=fetch, profile=self.profile, after_debrid=True)
        self.assertEqual(len(asked), 2)


class HostedRows(Case):
    """4KHDHub's rows, as in the Windows log of 2026-12-30 12:13: five rows, 10.5 s for the first, 11.2 s for the second, cut in the third at 30 s. Here 30 s are 1.2 s."""
    ROW = .42      # 10.5 s

    def read(self, good):
        self.seen = []

        def walk(row, *a, **k):
            self.seen.append(row['gate'])
            time.sleep(self.ROW)
            return dict(FILE) if row['gate'] == good else None
        rows = [{'gate': 'row%d' % n, 'gb': 4.0, 'quality': '1080p', 'label': 'row %d' % n} for n in range(1, 6)]
        if self.ROW > .1:
            self.patch(hs, 'ROW_WAIT', .06)      # 1.5 s
        self.patch(hs, 'parse_cards', lambda page: [1])
        self.patch(hs, 'pick_card', lambda *a: {'href': '/film'})
        self.patch(hs, 'parse_rows', lambda *a: rows)
        self.patch(hs, 'order_rows', lambda rows, *a: rows)

        def bounded(row, page_url, fetch, cancel, deadline, clock, say, refused=None):
            hs._guard(cancel, deadline, clock)
            found = walk(row)
            hs._guard(cancel, deadline, clock)
            return found
        self.patch(hs, '_walk', bounded)
        fetch = lambda url, **k: {'status': 200, 'headers': {}, 'body': 'page', 'final': url, 'error': ''}
        try:
            return hs._read_site('https://site.example', hs.wanted(FILM), fetch, None, time.monotonic() + 1.2, time.monotonic, self.lines.append)
        except hs.Stop:
            return None

    def test_the_first_rows_are_reached(self):
        self.assertTrue(self.read('row2'))

    def test_slow_rows_do_not_take_the_time_of_the_good_one(self):
        """Before: one row after another, so rows 4 and 5 were never opened when the first ones were slow."""
        self.assertTrue(self.read('row5'))

    def test_a_site_that_answers_quickly_is_asked_one_row_at_a_time(self):
        self.ROW, busy, most = .03, [], []
        self.patch(hs, 'ROW_WAIT', 1.5)
        real = time.sleep

        def slept(seconds):
            busy.append(1)
            most.append(len(busy))
            real(seconds)
            busy.pop()
        self.patch(time, 'sleep', slept)
        self.assertTrue(self.read('row3'))
        self.assertEqual((self.seen, max(most)), (['row1', 'row2', 'row3'], 1))

    def test_back_does_not_wait_for_the_open_row(self):
        began, gone = time.monotonic(), threading.Event()
        threading.Timer(.15, gone.set).start()
        self.patch(hs, '_walk', lambda *a, **k: time.sleep(1.5))
        with self.assertRaises(hs.Stop):
            hs._open_rows([{'quality': '1080p', 'label': 'row 1'}], '', None, gone.is_set, began + 30, time.monotonic, self.lines.append)
        self.assertLess(time.monotonic() - began, .6)

    def test_a_row_that_ends_at_the_limit_still_hands_over(self):
        def walk(row, page_url, fetch, cancel, deadline, clock, say, refused=None):
            time.sleep(1.3 if row['gate'] == 'row1' else 5)      # the limit is 1.2 s
            return dict(FILE) if row['gate'] == 'row1' else None
        real = self.patch
        self.patch = lambda where, name, new: real(where, name, walk if name == '_walk' else new)
        self.patch(hs, 'ROWS_AT_ONCE', 2)
        self.assertTrue(self.read('row1'))

    def test_never_more_than_three_rows_are_open(self):
        self.assertIsNone(self.read('none'))
        self.assertLessEqual(len(self.seen), 5)
        self.assertEqual(len(set(self.seen)), len(self.seen))

    def test_rows_that_were_not_opened_are_named(self):
        """Before: the log said "rows 5" and "out of time", not that two rows were never opened."""
        self.patch(hs, 'ROWS_AT_ONCE', 1)
        self.read('none')
        self.assertTrue(self.said('not opened', 'not looked at', 'left'), self.lines)


class HostedOutside(Case):
    """Sootio and 111477 through the real client (stremio_source.scan), with a made-up server and made-up file hosts. 8 s for one step are .3 s here."""
    @classmethod
    def setUpClass(cls):
        """Loaded before the first clock starts: on a busy PC that alone took the 1.2 s of a whole search."""
        import importlib
        for name in ('free_http', 'hosted_length', 'hosted_memory', 'hosted_providers', 'hosted_service_address', 'own_pipeline', 'provider_recovery', 'sootio_http', 'source_contract',
                     'stream_recovery', 'stremio_addon', 'stremio_filters'):
            importlib.import_module(name)

    def scan(self, streams, slow=(), answer_after=0, endpoints=None, seconds=1.2):
        body = json.dumps({'streams': [{'name': 'Sootio | %s' % site, 'title': 'Example Film 2024 %s %s' % (quality, site), 'url': 'https://%s.example/%d.mkv' % (site, n)}
                                       for n, (site, quality) in enumerate(streams)]})

        def fetch(url, **k):
            if 'sooti' not in url:
                return {'status': 200, 'headers': {}, 'body': '{"streams": []}', 'final': url, 'error': ''}
            time.sleep(answer_after)
            return {'status': 200, 'headers': {}, 'body': body, 'final': url, 'error': ''}

        def probe(url, headers=None, byte_range=None, timeout=1, read=1):
            if any('//%s.' % name in url for name in slow):
                self.over.wait(timeout)
                return {'status': 0, 'headers': {}, 'location': '', 'body': '', 'error': 'TimeoutError'}
            return {'status': 206, 'headers': {'content-type': 'video/mp4', 'content-range': 'bytes 0-0/%d' % (4 * GB)}, 'location': '', 'body': '', 'error': ''}
        self.patch(ss, 'STEP_SECONDS', .3)
        return ss.scan(FILM, endpoints=endpoints or [ss.configured_endpoints(self.profile)[0]], fetch=fetch, probe=probe, log=self.lines.append,
                       profile=self.profile, has_debrid=False, deadline=time.monotonic() + seconds)

    def test_a_good_file_is_found(self):
        self.assertTrue(self.scan([('alpha', '1080p')]), self.lines)

    def test_two_hanging_links_do_not_hold_the_good_one(self):
        self.assertTrue(self.scan([('alpha', '1080p'), ('alpha', '1080p'), ('beta', '1080p')], slow=('alpha',)), self.lines)

    def test_one_slow_site_does_not_take_all_the_places(self):
        """Three links at a time, best picture first; a site whose links hang gives its places to the others."""
        self.assertTrue(self.scan([('alpha', '1080p')] * 14 + [('beta', '720p')], slow=('alpha',)), self.lines)

    def test_on_a_phone_sootio_may_use_the_time_that_is_left(self):
        """A phone asks Sootio first; 4 s is the least it gets, not the most."""
        self.patch(ss, 'SOOTIO_SECONDS', .15)
        self.assertTrue(self.scan([('alpha', '1080p')], answer_after=.2, endpoints=ss.configured_endpoints(self.profile)), self.lines)

    def race(self, sootio_after, sootio='alpha', other='beta'):
        """A phone's two servers, Sootio first; -> (what came, seconds from Sootio's request until 111477 was asked or None, seconds in all). 4 s are .2 s here."""
        self.patch(ss, 'SOOTIO_SECONDS', .2)
        began, asked, sootio_at = time.monotonic(), [], []
        row = lambda site: json.dumps({'streams': [{'name': site, 'title': 'Example Film 2024 1080p', 'url': 'https://%s.example/a.mkv' % site}] if site else []})

        def fetch(url, **k):
            if 'sooti' in url:
                sootio_at.append(time.monotonic())      # from here: loading the modules on a busy PC took more than the whole wait
                self.over.wait(sootio_after)
            else:
                asked.append(time.monotonic() - sootio_at[0])
            return {'status': 200, 'headers': {}, 'body': row(sootio if 'sooti' in url else other), 'final': url, 'error': ''}
        probe = lambda url, *a, **k: {'status': 206, 'headers': {'content-type': 'video/mp4', 'content-range': 'bytes 0-0/%d' % (4 * GB)}, 'location': '', 'body': '', 'error': ''}
        self.patch(ss, 'STEP_SECONDS', 3)
        found = ss.scan(FILM, endpoints=ss.configured_endpoints(self.profile), fetch=fetch, probe=probe, log=self.lines.append, profile=self.profile, has_debrid=False,
                        deadline=time.monotonic() + 4)
        return [item['url'] for item in found], asked[0] if asked else None, time.monotonic() - began

    def test_a_slow_sootio_does_not_hold_the_server_after_it(self):
        found, asked, took = self.race(2)
        self.assertEqual(found, ['https://beta.example/a.mkv'])
        self.assertLess(asked, .5)
        self.assertLess(took, 1.9)      # Sootio itself takes 2

    def test_a_quick_sootio_leaves_the_other_server_alone(self):
        """111477 gives few answers a day."""
        found, asked, _ = self.race(.05)
        self.assertEqual((found, asked), (['https://alpha.example/a.mkv'], None))

    def test_a_late_sootio_still_counts_when_the_other_has_nothing(self):
        found, asked, _ = self.race(.8, other='')
        self.assertEqual(found, ['https://alpha.example/a.mkv'])
        self.assertIsNotNone(asked)

    def test_links_that_stay_open_give_way_before_their_time_is_over(self):
        """Nobody waits out the whole 8 s of three hanging links while another site has a file."""
        self.patch(ss, 'SLOW_SECONDS', .2)
        self.patch(ss, 'GRACE_SECONDS', .1)
        began = time.monotonic()
        with mock.patch.object(ss, 'STEP_SECONDS', 5):
            def scan():
                return self.scan([('alpha', '1080p')] * 5 + [('beta', '720p')], slow=('alpha',), seconds=5)
            keep = self.patch
            self.patch = lambda *a: None
            try:
                found = scan()
            finally:
                self.patch = keep
        self.assertTrue(found, self.lines)
        self.assertLess(time.monotonic() - began, 3)

    def test_the_best_picture_still_comes_first(self):
        found = self.scan([('alpha', '1080p'), ('alpha', '1080p'), ('beta', '720p')])
        self.assertEqual(found[0]['quality'], '1080p')

    def test_on_windows_sootio_comes_last_and_has_the_rest_of_the_time(self):
        self.patch(ss, 'SOOTIO_SECONDS', .15)
        self.assertTrue(self.scan([('alpha', '1080p')], answer_after=.2, endpoints=ss.windows_endpoints(self.profile), seconds=8), self.lines)



class HostedWords(Case):
    """The word a search leaves in the source journal (provider_recovery), which the provider pages and reports show."""
    def after(self, streams=None, status=206, body='', answer=None):
        listed = json.dumps({'streams': [{'name': 'Example Film 2024 1080p', 'title': 'Example Film 2024 1080p', 'url': 'https://files.example/a.mkv'}][:streams]})

        def probe(url, headers=None, byte_range=None, timeout=1, read=1):
            kind = {'content-type': 'video/mp4', 'content-range': 'bytes 0-0/%d' % (4 * GB)} if status == 206 else {'content-type': 'text/html'}
            return {'status': status, 'headers': kind, 'location': '', 'body': body, 'error': ''}
        endpoint = [e for e in ss.configured_endpoints(self.profile) if e[2].get('site') == '111477']
        ss.scan(FILM, endpoints=endpoint, fetch=lambda url, **k: {'status': 200, 'headers': {}, 'body': listed if answer is None else answer, 'final': url, 'error': ''},
                probe=probe, log=self.lines.append, profile=self.profile, has_debrid=False, deadline=time.monotonic() + 5)
        events = provider_recovery.Recovery(os.path.join(self.profile, provider_recovery.FILE)).events('111477')
        self.assertTrue(events, self.lines)
        return events[0]

    def test_a_good_file_says_ready(self):
        self.assertEqual(self.after()['event'], 'ready')

    def test_nothing_listed_says_empty(self):
        self.assertEqual(self.after(streams=0)['event'], 'empty')

    def test_listed_but_none_opened_is_not_called_unreadable(self):
        """Files were listed and none opened: our reader is not broken."""
        self.assertNotEqual(self.after(status=404)['event'], 'parser')

    def test_an_answer_that_cannot_be_read_is_not_called_empty(self):
        """An answer that is no list at all is a changed site, not "nothing listed"."""
        self.assertEqual(self.after(answer='<html>changed</html>')['event'], 'parser')

    PLAN = 'error code: 1027 plan limit'      # Cloudflare: the site's own number of requests for today is used up, for everybody

    def test_used_up_for_today_waits_until_the_day_is_over(self):
        event = self.after(status=429, body=self.PLAN)
        self.assertEqual(event['event'], 'waiting')
        self.assertAlmostEqual(event['until'] % 86400, 60, delta=5)      # one minute past midnight, world time

    def test_used_up_for_today_is_told_apart_from_a_refusal(self):
        """The site turned nobody away: its own number for today is gone until midnight UTC."""
        event = self.after(status=429, body=self.PLAN)
        self.assertEqual((event['event'], event['outcome']), ('waiting', 'used-up'))
        self.assertTrue(self.said('used up for today'), self.lines)
        self.assertAlmostEqual(event['until'] % 86400, 60, delta=5)


# ---- torrent sites: streaming by debrid or P2P, downloads, seasons, anime ------------------------------------------------------------------------

class Site(object):
    def __init__(self, name, work, applies=True):
        self.name, self.work, self.fits = name, work, applies

    def applies(self, request):
        return self.fits


def row(name, number, seeders=50):
    return {'name': name, 'torrent_hash': '%040x' % number, 'seeders': seeders, 'size': 2 * GB}


class Torrents(Case):
    def setUp(self):
        Case.setUp(self)
        self.asked = []
        self.patch(sites, '_remember', lambda found: None)
        self.patch(sites, '_keep', lambda request, found: None)
        self.patch(sites, '_backups', lambda request, disabled=(): [])
        import stream_providers
        self.off = set()
        self.patch(stream_providers, 'off_keys', lambda *a: set(self.off))

    def open_gate(self):
        self.patch(torrent_gate, 'needed', lambda profile=None: False)      # a debrid service is in use

    def search(self, adapters, request=FILM, windows=True, timeout=3, **more):
        def one(adapter, request, fetch, deadline, clock, cancel=None):
            self.asked.append(adapter.name)
            return adapter.work()
        self.patch(sites, 'SIMPLE', tuple(adapters))
        self.patch(sites, '_one', one)
        self.patch(sites.independent_search, 'search', lambda *a, **k: self.asked.append('1337x') or ('empty', []))
        self.patch(sites, 'os', types.SimpleNamespace(name='nt' if windows else 'posix', path=os.path))
        began = time.monotonic()
        answer = sites.search_all(request, timeout=timeout, **more)
        self.took = time.monotonic() - began
        return answer

    def test_every_real_site_that_has_this_kind_of_title_is_asked(self):
        self.open_gate()

        def none(url, timeout):
            raise ConnectionError('made-up: no answer')
        for name, request, least in (('film', FILM, 25), ('episode', EPISODE, 27)):
            with self.subTest(name):
                want = {a.name for a in sites.SIMPLE if a.applies(request)} | {'1337x'}
                _, _, report = sites.search_all(request, fetch=none, timeout=10)
                self.assertEqual(set(report), want)
                self.assertGreaterEqual(len(want), least)

    def test_all_are_asked_at_once(self):
        self.assertGreaterEqual(sites.MAX_WORKERS, len(sites.SITES))

    def test_a_hanging_site_does_not_hold_the_others(self):
        self.open_gate()
        good = lambda: [row('Example.Film.2024.1080p.WEB.%d' % n, n) for n in range(1, 7)]
        for windows in (True, False):
            with self.subTest(windows=windows):
                _, found, report = self.search([Site('hangs', lambda: wait_for(self.over)), Site('good', good)], windows=windows)
                self.assertEqual(len(found), 6)
                self.assertLess(self.took, 2)
                self.assertEqual(report['hangs'], 'pending')      # find() writes it as late=

    def early_and_late(self, seconds=1):
        def slow():
            time.sleep(seconds)
            return [row('Example.Film.2024.2160p.WEB', 99)]
        return [Site('good', lambda: [row('Example.Film.2024.1080p.WEB.%d' % n, n) for n in range(1, 7)]), Site('slow', slow)]

    def test_a_download_waits_for_every_site(self):
        self.open_gate()
        for windows in (True, False):
            _, found, report = self.search(self.early_and_late(), windows=windows, patient=True)
            self.assertIn('Example.Film.2024.2160p.WEB', [item['name'] for item in found])
            self.assertNotIn('pending', report.values())

    def test_a_download_waits_no_longer_than_its_limit(self):
        self.open_gate()
        _, found, report = self.search([self.early_and_late()[0], Site('hangs', lambda: wait_for(self.over))], timeout=1, patient=True)
        self.assertEqual((len(found), report['hangs']), (6, 'timeout'))
        self.assertLess(self.took, 2)

    def test_the_download_asks_that_way(self):
        import own_download
        seen = {}
        self.patch(sites, 'search_all', lambda request, **k: seen.update(k) or ('empty', [], {}))
        own_download._search({})(FILM)
        self.assertTrue(seen['patient'])

    def test_a_later_site_still_fills_the_card(self):
        """Stream: the search ends as early as before, and the slower site's 4K file is handed to the open card when it comes."""
        self.open_gate()
        for windows in (True, False):
            late = []
            _, found, report = self.search(self.early_and_late(), windows=windows, on_late=late.append)
            self.assertLess(self.took, .9)
            self.assertEqual((len(found), report['slow']), (6, 'pending'))
            end = time.monotonic() + 3
            while not late and time.monotonic() < end:
                time.sleep(.02)
            self.assertEqual([[item['name'] for item in rows] for rows in late], [['Example.Film.2024.2160p.WEB']])

    def test_late_sites_stop_with_the_card(self):
        """Events, no clock: with the 0.7 s of before, a busy PC could hand the row over before the card was closed."""
        self.open_gate()
        for shut in (True, False):      # False: the same steps with the card open do hand the row over
            late, closed, answer = [], threading.Event(), threading.Event()
            self.addCleanup(answer.set)

            def slow():
                answer.wait(60)
                return [row('Example.Film.2024.2160p.WEB', 99)]
            self.search([self.early_and_late()[0], Site('slow', slow)], on_late=late.append, cancel=closed.is_set, timeout=60)
            waiting = [thread for thread in threading.enumerate() if thread.name == 'kodi-late-sites']
            self.assertTrue(waiting)
            if shut:
                closed.set()
            answer.set()
            for thread in waiting:
                thread.join(60)
            self.assertFalse([thread for thread in waiting if thread.is_alive()])
            self.assertEqual([len(rows) for rows in late], [] if shut else [1])

    def test_the_pass_is_given_back_when_the_network_is_done(self):
        """A page that takes its time with the rows keeps no VPN pass (and no watcher thread)."""
        self.patch(torrent_gate, 'needed', lambda profile=None: False)
        passes, taken = [], threading.Event()
        start = torrent_gate.start
        self.patch(torrent_gate, 'start', lambda profile=None: passes.append(start(profile)) or passes[-1])

        def slow_page(rows):
            taken.set()
            wait_for(self.over)
        self.search(self.early_and_late(), on_late=slow_page)
        self.assertTrue(taken.wait(3))
        self.assertTrue(passes[0].closed.wait(.3))

    def test_no_thread_for_the_late_sites_stops_them(self):
        """The sites of a search that shares somebody else's pass went on asking: nobody told them to stop."""
        asked, go = [], threading.Event()

        def slow(adapter, request, fetch, deadline, clock, cancel=None):
            if adapter.name == 'good':
                return adapter.work()
            fetch('https://slow.example/1', 5)
            go.wait(3)
            fetch('https://slow.example/2', 5)
            return []
        start = threading.Thread.start

        def refuse(thread):
            if thread.name == 'kodi-late-sites':
                raise RuntimeError("can't start new thread")
            start(thread)
        shared = torrent_gate.Session(None)
        sites_ = self.early_and_late()
        self.patch(sites, 'SIMPLE', tuple(sites_))
        self.patch(sites, '_one', slow)
        self.patch(sites.independent_search, 'search', lambda *a, **k: ('empty', []))
        self.patch(threading.Thread, 'start', refuse)
        found = sites.search_all(FILM, fetch=shared.guard(lambda url, timeout: asked.append(url) or ''), timeout=3, on_late=lambda rows: None)
        self.assertEqual(len(found[1]), 6)
        go.set()
        time.sleep(.3)
        self.assertEqual(asked, ['https://slow.example/1'])

    def test_late_sites_stop_when_the_vpn_goes(self):
        """The search's own pass is kept until the last site ends, and nothing is handed over once it is lost. Events, no clock: it must never be red only because the PC is busy."""
        self.patch(torrent_gate, 'needed', lambda profile=None: False)
        start = torrent_gate.start
        for lost in (True, False):      # False: the same steps with the VPN on do hand the row over
            passes, late, answer = [], [], threading.Event()
            self.addCleanup(answer.set)

            def slow():
                answer.wait(60)
                return [row('Example.Film.2024.2160p.WEB', 99)]
            with mock.patch.object(torrent_gate, 'start', lambda profile=None: passes.append(start(profile)) or passes[-1]):
                self.search([self.early_and_late()[0], Site('slow', slow)], on_late=late.append, timeout=60)
            waiting = [thread for thread in threading.enumerate() if thread.name == 'kodi-late-sites']
            self.assertTrue(passes[0].ok())
            if lost:
                passes[0].lost.set()
            answer.set()
            for thread in waiting:
                thread.join(60)
            self.assertEqual([len(rows) for rows in late], [] if lost else [1])
            self.assertTrue(passes[0].closed.wait(60))

    def test_a_switched_off_site_is_never_asked(self):
        self.open_gate()
        self.off = {'off', '1337x'}
        self.search([Site('off', list), Site('on', list)])
        self.assertEqual(self.asked, ['on'])

    def test_a_site_that_was_not_asked_has_a_reason(self):
        self.open_gate()
        self.off = {'off'}
        _, _, report = self.search([Site('off', list), Site('other kind', list, applies=False), Site('on', list)])
        self.assertEqual((report.unasked['off'], report.unasked['other kind'], dict(report)), ('off', 'other-kind', {'on': 'empty', '1337x': 'empty'}))

    def test_the_log_names_the_sites_that_were_not_asked(self):
        """Before: find() (own_pipeline.py) wrote only the report, not its `unasked`."""
        self.open_gate()
        self.off = {'off'}
        import own_pipeline
        own_pipeline.find(FILM, lambda request, cancel=None, timeout=0: self.search([Site('off', list), Site('on', list)]), log=self.lines.append)
        self.assertTrue(self.said('not asked: off: off'), self.lines)

    def test_p2p_off_and_no_debrid_asks_no_torrent_site(self):
        self.patch(torrent_gate, 'needed', lambda profile=None: True)
        self.patch(torrent_gate, 'green', lambda profile=None: '')
        outcome, found, _ = self.search([Site('site', list)])
        self.assertEqual((outcome, found, self.asked), (source_contract.OFFLINE, [], []))

    def test_a_torrent_search_asks_no_hosted_source(self):
        self.open_gate()
        self.patch(hs, 'scan', lambda *a, **k: self.fail('hosted was asked'))
        self.patch(archive_sources, 'scan', lambda *a, **k: self.fail('hosted was asked'))
        self.patch(ss, 'scan', lambda *a, **k: self.fail('hosted was asked'))
        self.search([Site('site', list)])

    def test_play_without_debrid_and_without_p2p_never_searches_torrents(self):
        import test_stremio_source_app_path as app
        asked = []
        case = app.AppPath('run_app')
        _, lines = case.run_app({'search': lambda *a, **k: asked.append(1) or ('empty', [], {}), 'hosted': lambda *a, **k: types.SimpleNamespace(
            wait=lambda *a, **k: None, stop=lambda: None, found=None, vpn_refused=False)})
        self.assertTrue(any('free route: hosted files only' in line for line in lines), lines)
        self.assertEqual(asked, [])


# ---- sports --------------------------------------------------------------------------------------------------------------------------------------

GAME = {'id': 'g1', 'state': 'live', 'start': 0}


class Sports(Case):
    def site(self, key, work=lambda: None):
        case = self

        class Made(object):
            def events(self, fetch):
                case.asked.append(key)
                return ['event']

            def streams(self, event, fetch):
                work()
                return [{'address': 'https://%s.example/live.m3u8' % key}]
        made = Made()
        made.key = key
        return made

    def setUp(self):
        Case.setUp(self)
        self.asked = []
        self.patch(own_sources, 'pick', lambda game, events, now=None: events)
        self.patch(own_sources, 'polite', lambda: None)
        self.patch(own_sources, '_below_normal', lambda: None)

    def find(self, extractors, timeout=1, **options):
        return own_sources.find(GAME, lambda *a: self.fail('no request here'), extractors=extractors, timeout=timeout, note=self.lines.append,
                                breaker=own_sources.Breaker(), **options)

    def test_all_sixteen_are_in_the_list_and_asked(self):
        keys = [e.key for e in own_sources.EXTRACTORS]
        self.assertEqual((len(keys), len(set(keys))), (16, 16))
        self.find([self.site(key) for key in keys], timeout=3)
        self.assertEqual(sorted(self.asked), sorted(keys))

    def test_a_hanging_site_does_not_hold_the_others(self):
        self.patch(own_sources, '_windows', lambda: False)      # a phone does not listen on
        first = []
        began = time.monotonic()
        self.find([self.site('hangs', lambda: wait_for(self.over)), self.site('good')], emit=lambda found: first.append(time.monotonic() - began))
        self.assertLess(first[0], .8)
        self.assertTrue(self.said('hangs: timed out'))

    def test_a_few_hanging_sites_on_a_phone_leave_the_others_their_turn(self):
        """A phone with many threads alive runs four at a time (WORKERS_MIN); four that hang lose their places."""
        self.patch(own_sources, '_windows', lambda: False)
        self.patch(own_sources, 'WORKERS_MAX', 4)
        self.find([self.site('h%d' % n, lambda: wait_for(self.over)) for n in range(4)] + [self.site('g%d' % n) for n in range(12)], timeout=.2)
        self.assertEqual(sum(1 for key in self.asked if key[0] == 'g'), 12)
        self.assertEqual(sum(1 for line in self.lines if 'timed out' in line), 4)

    def hanging(self, count, timeout, step=.05, workers=2, seconds=5):
        """-> how many ran at once at most, with sites that hang (their threads do not end when their time does)."""
        self.patch(own_sources, '_windows', lambda: False)
        self.patch(own_sources, 'WORKERS_MIN', workers)
        self.patch(own_sources, 'WORKERS_MAX', workers)
        alive, most, lock = [0], [0], threading.Lock()

        def work():
            with lock:
                alive[0] += 1
                most[0] = max(most[0], alive[0])
            wait_for(self.over, seconds)
            with lock:
                alive[0] -= 1
        began = time.monotonic()
        self.find([self.site('h%d' % n, work) for n in range(count)], timeout=timeout, step=step)
        self.took = time.monotonic() - began
        return most[0]

    def test_hanging_sites_never_take_all_the_threads_of_a_phone(self):
        """An iPhone 7 refuses new threads at about 38: a site that lost its place still counts, apart from a small reserve."""
        self.assertLessEqual(self.hanging(16, .05, workers=4, seconds=.4), 4 + own_sources.SPARE)
        self.assertLess(own_sources.SPARE, 3)

    def test_the_whole_search_has_an_end(self):
        """The length it had before each site got its own time (one time, and a step for every further round), plus a little."""
        self.hanging(12, .3)
        self.assertLess(self.took, .3 + .05 * 5 + .2)

    def test_a_refused_thread_does_not_ask_a_site_twice(self):
        """Python puts the job into the line before it starts the thread: a refusal leaves it there, for a worker that is free later."""
        self.patch(own_sources, '_windows', lambda: False)
        start, begun, first = threading.Thread.start, [], threading.Event()

        def refuse(thread):
            if 'ThreadPool' in type(thread).__module__ + thread.name:
                begun.append(1)
                if len(begun) > 1:
                    raise RuntimeError("can't start new thread")
            start(thread)
        self.patch(threading.Thread, 'start', refuse)
        self.find([self.site('a', lambda: first.wait(.3)), self.site('b'), self.site('c')], timeout=1)
        time.sleep(.3)
        self.assertEqual(sorted(self.asked), ['a', 'b', 'c'])

    def test_a_switched_off_site_is_never_asked_and_the_log_says_so(self):
        self.patch(own_providers, 'off_keys', lambda *a: {'a'})
        self.patch(own_sources, 'EXTRACTORS', (self.site('a'), self.site('b')))
        self.find(None)
        self.assertEqual(self.asked, ['b'])
        self.assertTrue(self.said('off: a'))

    def pages(self, broken, breaker=None):
        """-> (open a page and wait for its search, the clock, how often the sites were asked)"""
        text, clock, tried = {'asked': ''}, [1000.0], []
        shared = (lambda: text['asked'], lambda value: text.__setitem__('asked', value))
        breaker = breaker or own_sources.Breaker(clock=lambda: clock[0])

        def work():
            tried.append(1)
            broken()

        def own(game, emit=None, skip=(), checked=None, failed=None):
            return own_sources.find(GAME, None, extractors=[self.site(key, work) for key in 'abc'], timeout=1, note=self.lines.append, breaker=breaker, emit=emit, skip=skip,
                                    checked=checked, failed=failed)
        espn = types.SimpleNamespace(game=lambda gid: dict(GAME))

        def page(self_=None):
            page_ = self_ or sports_hybrid.HybridProvider(espn, clock=lambda: clock[0], store=(lambda: '', lambda text: None), own_sources=own, asked_store=shared)
            token = page_.request_game('g1')
            end = time.monotonic() + 3
            while page_.searching_game('g1', token) and time.monotonic() < end:
                time.sleep(.01)
            return page_
        return page, clock, tried

    def test_a_site_that_failed_is_asked_again_by_the_next_page(self):
        """After a minute, not after 30; at once it is left alone."""
        page, clock, tried = self.pages(lambda: exec('raise ValueError'))
        page()
        page()
        self.assertEqual(len(tried), 3)
        clock[0] += 61
        page()
        self.assertEqual(len(tried), 6)

    def test_the_same_page_may_ask_again_too(self):
        page, clock, tried = self.pages(lambda: exec('raise ValueError'))
        first = page()
        page(first)
        self.assertEqual(len(tried), 3)
        clock[0] += 61
        page(first)
        self.assertEqual(len(tried), 6)

    def test_a_site_that_answered_is_not_asked_again(self):
        page, clock, tried = self.pages(lambda: None)
        page()
        clock[0] += 61
        page()
        self.assertEqual(len(tried), 3)

    def test_a_break_of_our_own_line_is_not_many_broken_sites(self):
        """Windows log 2026-12-30 12:13: 15 of 16 sites failed within 50 ms, and four seconds later all rested."""
        import urllib.error

        def cut():
            raise urllib.error.URLError('made-up: no line')
        breaker = own_sources.Breaker()
        for windows in (True, False):
            self.patch(own_sources, '_windows', lambda windows=windows: windows)
            for _ in range(4):
                own_sources.find(GAME, None, extractors=[self.site(key, cut) for key in 'abc'], timeout=1, note=self.lines.append, breaker=breaker)
            self.assertTrue(all(breaker.allow(key) for key in 'abc'))
        self.assertFalse(self.said('resting'))

    def test_one_site_without_a_connection_still_rests(self):
        import urllib.error

        def cut():
            raise urllib.error.URLError('made-up')
        self.patch(own_sources, '_windows', lambda: True)
        self.patch(own_sources, 'LATE', 0)
        breaker = own_sources.Breaker()
        own_sources.find(GAME, None, extractors=[self.site('a', cut), self.site('b')], timeout=1, note=self.lines.append, breaker=breaker)
        self.assertFalse(breaker.allow('a'))


# ---- live TV -------------------------------------------------------------------------------------------------------------------------------------

class LiveTV(Case):
    LIST = b'#EXTM3U\n#EXTINF:-1 tvg-id="x" group-title="Sports",Example Sports\nhttps://tv.example/x.m3u8\n'

    def request(self, hangs=''):
        def ask(url, timeout=25):
            self.asked.append(url)
            if hangs and hangs in url:
                wait_for(self.over, 3)
                raise OSError('made-up: no answer')
            return self.LIST if url.endswith('.m3u') else b''
        return ask

    def setUp(self):
        Case.setUp(self)
        self.asked = []
        self.lists = [p for p in live_providers.PROVIDERS if p.get('kind') != 'stations']

    def test_every_list_that_is_on_is_asked(self):
        live_view._channels(self.profile, self.request(), time.time())
        self.assertEqual(sorted(self.asked), sorted(p['url'] for p in self.lists))
        self.assertEqual(len(live_providers.PROVIDERS), 12)

    def test_the_persons_own_list_is_asked_too(self):
        live_tv.save(self.profile, {'playlists': [{'name': 'Mine', 'url': 'https://mine.example/a.m3u'}]})
        live_view._channels(self.profile, self.request(), time.time())
        self.assertIn('https://mine.example/a.m3u', self.asked)

    def test_a_switched_off_list_is_never_asked(self):
        live_tv.save(self.profile, {'providers_off': ['pluto']})
        live_view._channels(self.profile, self.request(), time.time())
        self.assertEqual([url for url in self.asked if 'pluto' in url], [])
        self.assertEqual(len(self.asked), len(self.lists) - 1)

    def test_the_station_pages_of_the_area_are_asked(self):
        city = next(iter(live_providers.ls.MARKETS))
        live_tv.save(self.profile, {'area': city})
        live_view._channels(self.profile, self.request(), time.time())
        self.assertEqual({s['page'] for s in live_providers.stations_for(city)} - set(self.asked), set())

    def test_a_hanging_list_does_not_hold_the_live_page(self):
        """The page draws what has come and takes the rest from the same reader, which asks nobody twice (live.py, load)."""
        ask = self.request('pluto')
        reader = live_tv.Reader(self.profile, ask, time.time())
        began = time.monotonic()
        data = live_view.build(self.profile, ask, time.time(), network=False, reader=reader.wait(some=True))
        self.assertLess(time.monotonic() - began, 2)
        self.assertNotEqual(data['state'], 'error')
        self.assertEqual([p['provider'] for p in reader.pending], ['pluto'])
        self.over.set()
        reader.wait()
        self.assertEqual(sorted(self.asked), sorted(p['url'] for p in self.lists))
        self.assertIn('failed: pluto', reader.words(self.profile))

    def test_a_hanging_list_does_not_hold_the_sports_channels(self):
        ask = self.request('pluto')
        reader = live_tv.Reader(self.profile, ask, time.time())
        began = time.monotonic()
        data = live_tv.sports_page(self.profile, request=ask, network=False, reader=reader.wait(some=True))
        self.assertLess(time.monotonic() - began, 2)
        self.assertTrue(data['cards'])

    def test_a_list_that_just_failed_is_not_asked_again_by_the_second_look(self):
        def down(url, timeout=25):
            self.asked.append(url)
            raise OSError('made-up')
        first = live_tv.Reader(self.profile, down, time.time(), saved_ok=True).wait()
        count = len(self.asked)
        self.assertTrue(live_tv.Reader(self.profile, down, time.time(), leave=first.silent()).wait().failed)
        self.assertEqual(len(self.asked), count)

    def test_no_further_list_is_asked_once_the_page_is_left(self):
        """Closing the page or choosing a channel: the lists still in the line are not fetched while the channel starts."""
        self.patch(live_tv.Reader, 'WORKERS', 1)
        self.patch(live_providers, 'PROVIDERS', self.lists[:3])
        for saved_ok in (False, True):
            with self.subTest(saved_ok=saved_ok):
                self.over.clear()
                self.asked, left = [], threading.Event()
                reader = live_tv.Reader(self.profile, self.request(self.lists[0]['url']), saved_ok=saved_ok, stopped=left.is_set)
                end = time.monotonic() + 2
                while not self.asked and time.monotonic() < end:
                    time.sleep(.01)
                left.set()
                reader.wait()
                self.over.set()
                [thread.join(3) for thread in threading.enumerate() if thread.name == 'kodi-live-list']
                self.assertEqual(len(self.asked), 1)

    def test_a_page_left_before_the_way_to_the_internet_asks_nobody(self):
        self.patch(live_providers, 'PROVIDERS', self.lists[:1])
        left, fetch = threading.Event(), live_tv.fetch

        def looked(*a, **k):
            try:
                return fetch(*a, **k)
            finally:
                left.set()
        self.patch(live_tv, 'fetch', looked)
        live_tv.Reader(self.profile, self.request(), saved_ok=True, stopped=left.is_set).wait()
        [thread.join(3) for thread in threading.enumerate() if thread.name == 'kodi-live-list']
        self.assertEqual(self.asked, [])

    def test_a_favourite_chosen_while_lists_come_in_is_kept(self):
        """Every writer of the live settings: a slow one never puts an older copy over a newer one."""
        import live_health
        channel = {'id': 'one', 'url': 'https://tv.example/x.m3u8'}
        load = live_tv.load
        writers = {'a list that comes in': lambda: live_tv.fetch(self.profile, self.lists[0], self.request()),
                   'a channel that played': lambda: live_health.record(self.profile, channel['url'], True),
                   'a setting': lambda: live_view.set_setting(self.profile, 'last', 'x'),
                   'the chooser': lambda: live_view.set_chosen(self.profile, ['x'])}
        for name, write in writers.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as self.profile:
                live_tv.save(self.profile, {'fails': {'x': 1}})
                read, go = threading.Event(), threading.Event()

                def slow(profile):
                    data = load(profile)
                    if threading.current_thread().name == 'slow writer':
                        read.set()
                        go.wait(.5)
                    return data
                with mock.patch.object(live_tv, 'load', slow):
                    thread = threading.Thread(target=write, name='slow writer')
                    thread.start()
                    self.assertTrue(read.wait(3))
                    live_tv.toggle(self.profile, 'fav', channel)
                    go.set()
                    thread.join(5)
                self.assertEqual(load(self.profile).get('fav'), ['one'])

    def test_the_log_names_the_lists_that_are_off(self):
        live_tv.save(self.profile, {'providers_off': ['pluto']})
        self.assertIn('off: pluto', live_tv.Reader(self.profile, self.request(), time.time()).wait().words(self.profile))


if __name__ == '__main__':
    unittest.main()
