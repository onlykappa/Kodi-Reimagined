"""A free hosted file from the search to the player (iPhone log 2026-12-29): the server is asked gently, a pause it asks for is kept, the next file is tried, and the sources are asked
side by side. Made-up servers only, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import contextlib
import email.message
import io
import os
import socket
import ssl
import sys
import threading
import time
import types
import unittest
import urllib.error
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, HERE)
import hosted_sources as hs  # noqa: E402
import own_pipeline  # noqa: E402
import own_play  # noqa: E402
import remote_media as rm  # noqa: E402
import stremio_source as ss  # noqa: E402
import test_free_route as route  # noqa: E402

MB = 1024 * 1024
SIZE = 40 * MB
URL = 'https://files.example/film.mkv'


class Server(object):
    """Counts what it is asked; after `patience` requests it says "too many requests" until `sorry` more were refused."""
    def __init__(self, patience=99, retry='5', sorry=99):
        self.lock, self.asked, self.refused = threading.Lock(), 0, 0
        self.live = self.peak = 0
        self.patience, self.retry, self.sorry = patience, retry, sorry
        self.waited = 0.0

    def clock(self):      # the seconds the opening has chosen to wait, not the ones a busy PC needed
        return self.waited

    def wait(self, seconds):
        time.sleep(seconds)
        self.waited += seconds

    def finish(self):
        pass

    def open(self, request, timeout):
        a, b = map(int, request.get_header('Range')[6:].split('-'))
        b = min(b, SIZE - 1)
        with self.lock:
            self.asked += 1
            self.live += 1
            self.peak = max(self.peak, self.live)
            no = self.asked > self.patience and self.refused < self.sorry
            self.refused += no
        time.sleep(0.02)
        with self.lock:
            self.live -= 1
        if no:
            headers = email.message.Message()
            if self.retry:
                headers['Retry-After'] = self.retry
            raise urllib.error.HTTPError('u', 429, 'no', headers, io.BytesIO(b''))
        reply = io.BytesIO(bytes(b - a + 1))
        reply.status, reply.headers = 206, {'Content-Range': 'bytes %d-%d/%d' % (a, b, SIZE)}
        reply.getcode = lambda: 206
        return reply


class Paced(object):
    """A server with its own clock, which the opening reads too: it goes on to the next piece only when every reader has asked for its next one. So a busy PC makes the test slower, never the server
    (must_keep, 2026-12-31: with the PC at 90 % load a fast server looked slow). After `stop` bytes it stands still."""
    PATIENCE = 0.3      # real seconds a step waits for readers that are still busy; at the end of an opening nobody asks any more

    def __init__(self, rate, first=0.05, stop=None):
        self.rate, self.first, self.stop, self.now, self.line, self.sent = float(rate), first, stop, 100.0, 0.0, 0
        self.turn, self.due, self.readers, self.over = threading.Condition(), {}, set(), False

    def clock(self):
        return self.now

    def _until(self, me, when):      # with self.turn held
        self.due[me] = when
        self.turn.notify_all()
        self.turn.wait_for(lambda: self.over or self.now >= when, 30)
        del self.due[me]

    def wait(self, seconds):
        """What for_kodi waits with: the clock goes from one piece to the next, then to the end of the wait."""
        with self.turn:
            end = self.now + seconds
            while self.turn.wait_for(lambda: self.readers and all(self.due.get(r, 0) > self.now for r in self.readers), self.PATIENCE) and min(self.due.values()) <= end:
                self.now = min(self.due.values())
                self.turn.notify_all()
            self.now = max(self.now, end)
            self.turn.notify_all()

    def finish(self):
        with self.turn:
            self.over = True
            self.turn.notify_all()

    def open(self, request, timeout):
        a, b = map(int, request.get_header('Range')[6:].split('-'))
        server, left, me = self, [min(b, SIZE - 1) - a + 1], object()
        with self.turn:
            self.readers.add(me)
            self._until(me, self.now + self.first)

        class Reply(object):
            status, headers = 206, {'Content-Range': 'bytes %d-%d/%d' % (a, a + left[0] - 1, SIZE)}

            def getcode(self):
                return 206

            def read(self, n=-1):
                n = min(left[0], 65536 if n < 0 else n, 65536)
                if n <= 0:
                    return b''
                with server.turn:       # one line for all its connections
                    if server.stop is not None and server.sent >= server.stop:
                        server._until(me, server.now + 0.5)
                        server.readers.discard(me)
                        raise ConnectionError('stood still')
                    server.sent += n
                    server.line = max(server.line, server.now) + n / server.rate
                    server._until(me, server.line)
                left[0] -= n
                if not left[0]:
                    self.close()
                return bytes(n)
            read1 = read

            def close(self):
                with server.turn:
                    server.readers.discard(me)
                    server.turn.notify_all()
        return Reply()


@contextlib.contextmanager
def patient(broker):
    """The cache's own limits are seconds of this PC, and a busy one needs more of them: its answers get 10 s, its opening a minute longer. The waits that are tested run on the server's clock."""
    real = rm._call

    def call(endpoint, payload, timeout=5):
        answer = real(endpoint, payload, max(10, timeout))
        if payload.get('action') == 'open' and broker.current.opening_deadline is not None:
            broker.current.opening_deadline += 60
        return answer
    with mock.patch.object(rm, '_call', call), mock.patch.object(rm, 'DIRECT_ONLY', False), mock.patch.object(rm, '_memory_path', lambda: None):
        yield


class Home(object):
    def __init__(self, endpoint):
        self.kept = {rm.PROPERTY: endpoint}

    def getProperty(self, key):
        return self.kept.get(key, '')

    def setProperty(self, key, value):
        self.kept[key] = value


class Gentle(unittest.TestCase):
    def ask(self, server, check=None):
        broker = rm.Broker(open_url=server.open)
        self.addCleanup(broker.close)
        self.addCleanup(server.finish)      # before the broker closes: nobody is left waiting for the clock
        self.home = Home(broker.url)
        self.broker = broker
        with patient(broker):
            return rm.for_hosted(URL, self.home, wait=server.wait, clock=server.clock, check=check or (lambda *a, **k: self.fail('a second look at the server')))

    def test_the_opening_uses_few_requests_and_never_a_crowd(self):
        server = Server()
        address, why, _ = self.ask(server)
        self.assertTrue(address.startswith('http://127.0.0.1'), why)
        self.assertLessEqual(server.peak, 2)
        self.assertLessEqual(server.asked, 6)

    def test_too_many_requests_ends_it_at_once_and_nothing_more_is_asked(self):
        server = Server(patience=1, retry='60')
        self.assertEqual(self.ask(server)[:2], ('', 'limited'))
        self.assertLess(server.clock(), 2)
        time.sleep(0.4)      # one that was on its way already may still arrive
        asked = server.asked
        self.assertLessEqual(asked, 4)
        time.sleep(0.4)
        self.assertEqual(server.asked, asked, 'no try after the answer')
        self.assertEqual(rm.for_hosted(URL, self.home, check=self.fail)[:2], ('', 'limited'))      # play 2, a moment later
        self.assertEqual(server.asked, asked)
        self.assertEqual(rm.limited_left(self.home, 'https://other.example.net/a.mkv'), 0)

    def test_the_pause_is_the_servers_own(self):
        def error(code, value):
            headers = email.message.Message()
            if value:
                headers['Retry-After'] = value
            return types.SimpleNamespace(code=code, headers=headers)
        self.assertEqual([rm.limited_for(error(*x)) for x in ((429, '7'), (429, ''), (429, 'soon'), (503, '9'), (503, ''), (403, '9'), (429, '999999'))],
                         [7, rm.LIMITED_FOR, rm.LIMITED_FOR, 9, 0, 0, rm.LIMITED_MOST])

    def test_a_playing_video_waits_the_pause_out(self):
        server = Server(patience=0, retry='1', sorry=1)
        source = rm.Foreground(URL, open_url=server.open)
        self.addCleanup(source.close)
        source.be_gentle()
        began = time.monotonic()
        self.assertEqual(len(source.blocks.get('media', 0)), rm.BLOCK)
        self.assertGreaterEqual(time.monotonic() - began, 0.9)
        self.assertEqual(server.asked, 2)

    def test_other_links_are_read_as_before(self):
        source = rm.Foreground(URL, open_url=Server().open)
        self.addCleanup(source.close)
        self.assertEqual((source.gentle, source.split, source.pieces.size), (False, rm.SPLIT, rm.PIECES))

    def test_the_first_byte_look_is_one_connection_and_names_the_refusal(self):
        server, refused = Server(patience=0, retry='4'), {}
        self.assertIsNone(rm.first_byte(URL, limit=20, tries=1, open_url=server.open, refused=refused))
        self.assertEqual((server.asked, refused), (1, {'status': 429, 'limited': 4}))


class Slow(unittest.TestCase):
    """A server that sends at its own pace (iPhone log 2026-12-29, play 1)."""
    ask = Gentle.ask

    def test_the_cache_is_kept_while_the_bytes_keep_coming(self):
        with mock.patch.object(rm, 'OWN_FIRST_ANSWER', 0.6):       # 12 MB at 8 MB/s: far past the first look
            server = Paced(8 * MB)
            began = server.clock()
            address, why, _ = self.ask(server)
        self.assertTrue(address.startswith('http://127.0.0.1'), why)
        self.assertGreater(server.clock() - began, 0.8)
        self.assertFalse(rm.slow_recently(self.home, URL), 'the next try gets the cache too')

    def test_at_the_end_of_the_wait_the_cache_is_handed_over_with_the_start_in_it(self):
        with mock.patch.object(rm, 'OWN_FIRST_ANSWER', 1.5), mock.patch.object(rm.arriving, '__defaults__', tuple(2.4 if x == rm.HOSTED_MOST else x for x in rm.arriving.__defaults__)):
            server = Paced(4 * MB)
            address, why, _ = self.ask(server)      # the first 4 MB take 1 s, the whole opening 3 s: the end of the wait falls between
        self.assertTrue(address.startswith('http://127.0.0.1'), why)
        self.assertIsNone(self.broker.current.opening_deadline)
        server.finish()
        self.assertEqual(len(self.broker.current.blocks.get('media', 1)), rm.BLOCK, 'and the rest still comes')

    def test_a_server_still_sending_at_the_end_of_the_wait_is_not_asked_again(self):
        with mock.patch.object(rm, 'OWN_FIRST_ANSWER', 0.8), mock.patch.object(rm.arriving, '__defaults__', tuple(0.9 if x == rm.HOSTED_MOST else x for x in rm.arriving.__defaults__)):
            self.assertEqual(self.ask(Paced(MB // 2))[:2], (URL, ''))      # ask() fails the test if the raw link is looked at. The first block takes 8 s

    def test_a_standstill_ends_it_and_the_raw_link_is_looked_at_first(self):
        looks = []
        with mock.patch.object(rm, 'OWN_FIRST_ANSWER', 1.2), mock.patch.object(rm.arriving, '__defaults__', tuple(0.5 if x == rm.HOSTED_STILL else x for x in rm.arriving.__defaults__)):
            server = Paced(20 * MB, stop=5 * MB)
            began = server.clock()
            self.assertEqual(self.ask(server, check=lambda *a, **k: looks.append(1))[:2], ('', 'no answer'))
        self.assertLess(server.clock() - began, 4)
        self.assertEqual(looks, [1])

    def test_a_slow_opening_does_not_send_the_next_try_to_the_raw_link(self):
        server = Server()
        with mock.patch.object(rm, 'slow_recently', lambda *a, **k: True), mock.patch.object(rm, 'slow_first_block', lambda *a, **k: True):
            address, why, _ = self.ask(server)
        self.assertTrue(address.startswith('http://127.0.0.1'), why)


class SlowDebrid(unittest.TestCase):
    """A debrid link whose first block takes over two seconds (iPhone log 2026-12-29: 3.5 s waited, then the raw link anyway)."""
    def hand_over(self, server):
        broker = rm.Broker(open_url=server.open)
        self.addCleanup(broker.close)
        self.addCleanup(server.finish)      # before the broker closes: nobody is left waiting for the clock
        home, stats, began = Home(broker.url), [], server.clock()
        with patient(broker), mock.patch.object(rm, 'opening_log', lambda *a, **k: stats.append(a)):
            address = rm.for_kodi('https://x1.debrid.it/film.mkv', home, wait=server.wait, clock=server.clock, bare=True)
        return address, server.clock() - began, stats[-1][2], home

    def test_a_slow_one_goes_to_the_raw_link_as_soon_as_it_is_known(self):
        address, took, stats, home = self.hand_over(Paced(1.75 * MB, first=0.3))
        self.assertEqual(address, 'https://x1.debrid.it/film.mkv')
        self.assertLess(took, 2.2)
        self.assertTrue(rm.origin_proven(stats), 'the server has just sent data: it is not asked again')
        self.assertTrue(rm.slow_first_block(home, address), 'and the next play knows it at once')

    def test_a_fast_one_keeps_the_cache(self):
        address, took, _, _ = self.hand_over(Paced(9 * MB, first=0.3))
        self.assertTrue(address.startswith('http://127.0.0.1'))
        self.assertGreater(took, 1, 'the cache was waited for at the pace of this server')

    def test_the_pace_is_believed_only_after_a_moment(self):
        half = {'arrived': 2 * MB}
        self.assertIsNone(rm.foreseen(half, 0.9, (0.1, MB)))
        self.assertIsNone(rm.foreseen(half, 1.2, (1.0, MB)), 'the bytes have only just begun')
        self.assertIsNone(rm.foreseen(half, 1.2, None))
        self.assertIsNone(rm.foreseen(dict(half, first_block_ready=True), 1.2, (0.2, MB)))
        self.assertAlmostEqual(rm.foreseen(half, 1.2, (0.2, MB)), 3.2)


class NextFile(unittest.TestCase):
    def play(self, answers, alternatives=(), spare=None):
        found = {'url': URL, 'headers': {}, 'size': 1 << 30, 'quality': '1080p', 'alternatives': [{'url': u, 'size': 2 << 30, 'quality': '720p'} for u in alternatives]}
        if spare:
            found['spare'] = spare
        result = hs.play_result(types.SimpleNamespace(wait=lambda hold: found, stop=lambda: None), own_pipeline.Result(own_pipeline.NONE))
        seen, lines = [], []

        def look(url):
            seen.append(url)
            return answers[len(seen) - 1]
        with mock.patch.object(own_pipeline, 'line', lambda log, text: lines.append(text)):
            address = own_play.open_hosted(result, route=look)
        self.assertFalse([x for x in lines if '//' in x], 'no address in the log')
        return address, seen, result

    def test_the_first_file_plays(self):
        self.assertEqual(self.play([('http://127.0.0.1/x', '', 0)], ['https://b.example/b.mkv'])[:2], ('http://127.0.0.1/x', [URL]))

    def test_a_silent_file_hands_over_to_the_next_verified_one(self):
        address, seen, result = self.play([('', 'no answer', 0), ('ok', '', 0)], ['https://b.example/b.mkv'])
        self.assertEqual((address, seen), ('ok', [URL, 'https://b.example/b.mkv']))
        self.assertEqual((result.quality, result.item['size'], result.url), ('720p', 2.0, 'https://b.example/b.mkv'))

    def test_a_server_that_wants_a_pause_is_not_asked_for_its_other_file(self):
        shut = []
        address, seen, _ = self.play([('', 'limited', 60)], ['https://two.files.example/b.mkv'], spare=lambda hosts: shut.append(hosts) or [])
        self.assertEqual((address, seen, shut), (None, [URL], [{'files.example'}]))

    def test_the_unchecked_file_is_looked_at_only_then(self):
        looks = []

        def spare(hosts):
            looks.append(1)
            return [{'url': 'https://c.example/c.mkv', 'size': 1 << 30}]
        self.play([('ok', '', 0)], spare=spare)
        self.assertEqual(looks, [])
        self.assertEqual(self.play([('', 'no answer', 0), ('ok', '', 0)], spare=spare)[:2], ('ok', [URL, 'https://c.example/c.mkv']))

    def test_every_verified_file_is_tried_in_order_and_then_it_ends(self):
        self.assertEqual(self.play([('', 'no answer', 0)] * 3, ['https://b.example/b', 'https://c.example/c'])[:2], (None, [URL, 'https://b.example/b', 'https://c.example/c']))

    def test_a_short_pause_is_waited_out_once_with_the_same_file(self):
        began = time.monotonic()
        self.assertEqual(self.play([('', 'limited', 1), ('ok', '', 0)], ['https://b.example/b'])[:2], ('ok', [URL, URL]))
        self.assertGreaterEqual(time.monotonic() - began, 1.9)
        self.assertEqual(self.play([('', 'limited', 1), ('', 'limited', 1), ('ok', '', 0)], ['https://b.other.net/b'])[:2], ('ok', [URL, URL, 'https://b.other.net/b']))

    def test_the_play_ends_with_a_plain_word_and_kodi_gets_no_dead_address(self):
        case = route.FreeRoute('run_app')
        plain = route.te.Main.deps
        with mock.patch.object(route.te.Main, 'deps', lambda me, **more: plain(me, **dict(more, open_hosted=lambda *a, **k: None))):
            spy, calls, _ = case.run_app(found=dict(route.FOUND))
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertIn('None of the sources would start', calls['notes'][0])
        self.assertEqual((spy['search'], spy['peers'], spy['fallback']), (0, 0, 0))


class SideBySide(unittest.TestCase):
    def run_lanes(self, lanes, seconds=30, **kw):
        self.over, self.notes, began = threading.Event(), {}, time.monotonic()
        try:
            return hs._side_by_side(lanes, self.over.is_set, began + seconds, time.monotonic, lambda text: None, self.notes, **kw), time.monotonic() - began
        finally:
            self.over.set()

    def lane(self, url, seconds=0.0, calls=None):
        def work(notes):
            if calls is not None:
                calls.append(url)
            self.over.wait(seconds)
            return {'url': url} if url else None
        return work

    def test_a_slow_first_source_does_not_hold_up_the_others(self):      # plays 4 and 5: the last source had 4 of 30 seconds left
        found, took = self.run_lanes([('a', self.lane(None, 30), 0.0), ('b', self.lane(None), 0.0), ('c', self.lane('https://c.example/c'), 0.3)], seconds=30)
        self.assertEqual(found['url'], 'https://c.example/c')
        self.assertLess(took, 15)

    def test_the_approved_order_decides_between_two_ready_ones(self):
        both = threading.Barrier(2)

        def work(url):
            return lambda notes: both.wait(20) is not None and {'url': url}
        found, _ = self.run_lanes([('a', work('https://a.example/a'), 0.0), ('b', work('https://b.example/b'), 0.0)], all_of_them=True)
        self.assertEqual((found['url'], [x['url'] for x in found['alternatives']]), ('https://a.example/a', ['https://b.example/b']))

    def test_a_quick_find_never_asks_the_late_source(self):
        calls = []
        self.run_lanes([('a', self.lane('https://a.example/a', 0.1), 0.0), ('late', self.lane('https://c.example/c', 0, calls), 20.0)])
        time.sleep(0.3)
        self.assertEqual(calls, [])

    def test_the_late_source_starts_at_once_when_the_others_have_nothing(self):
        found, took = self.run_lanes([('a', self.lane(None), 0.0), ('late', self.lane('https://c.example/c'), 30.0)], seconds=40)
        self.assertTrue(found)
        self.assertLess(took, 15)

    def test_the_hard_end_holds_and_a_broken_source_is_only_its_own(self):
        def broken(notes):
            raise ValueError('x')
        found, took = self.run_lanes([('a', self.lane('https://a.example/a', 30), 0.0), ('b', broken, 0.0)], seconds=0.6)
        self.assertIsNone(found)
        self.assertLess(took, 15)      # far from the 30 s of the slow one, also on a busy PC


class Words(unittest.TestCase):
    def test_a_failed_connection_says_why_and_never_where(self):
        wrap = urllib.error.URLError
        for error, word in ((wrap(socket.gaierror(1, 'x')), 'name not found'), (wrap(ssl.SSLCertVerificationError(1, 'x')), 'certificate'), (wrap(ssl.SSLError(1, 'x')), 'secure connection broken off'),
                            (wrap(ConnectionResetError()), 'connection reset'), (wrap(ConnectionRefusedError()), 'connection refused'), (TimeoutError(), 'timeout'), (wrap('https://a.example/x'), 'other')):
            self.assertEqual(hs.reason_of(error), word)

    def test_a_refused_button_says_what_the_host_answered(self):
        def fetch(url, headers=None, byte_range=None):
            if byte_range == 'bytes=0-0':
                return {'status': 206, 'headers': {'content-type': 'video/x-matroska', 'content-range': 'bytes 0-0/%d' % (1 << 30)}}
            return {'status': 403, 'headers': {'content-type': 'text/html'}}
        why = []
        self.assertIsNone(hs.check_file(URL, 'https://a.example', fetch, 1.0, gate=True, why=why))
        self.assertEqual(why, ['the full read is refused (403): nothing said'])

    def test_a_broken_handshake_rests_sootio_only(self):
        answer = {'status': 0, 'headers': {}, 'body': '', 'error': 'URLError', 'reason': 'secure connection broken off'}
        self.addCleanup(ss._rest.clear)
        for base, asked in ((ss.CANDIDATE[0], 1), ('https://other.example', 2)):
            calls = []
            for _ in range(2):
                ss.ask((base, {}), {'media_type': 'movie', 'imdb': 'tt0063350'}, lambda *a, **k: calls.append(1) or answer)
            self.assertEqual(len(calls), asked)


class RefusingHost(unittest.TestCase):
    def setUp(self):
        hs._host_rest.clear()
        self.addCleanup(hs._host_rest.clear)
        self.lines, self.checked = [], []

    def read(self, links, now=0.0, title='', episode=0):
        rows = [{'gate': 'https://gate.example/%s%d' % (title, i), 'gb': 1.0, 'quality': '1080p', 'label': 'x'} for i in range(len(links))]
        pages = []

        def fetch(url, **kw):
            pages.append(url)
            return {'status': 200, 'headers': {}, 'body': url if url.startswith('https://gate') else ' '.join(links[int(url[-1])]) if 'button' in url else '<a class="movie-card">'}

        def check(url, referer, f, gb=0.0, gate=None, why=None):
            self.checked.append(url)
            if 'refuses' in url:
                why.append(hs.REFUSED_WORD + ' (403)')
                return None
            if 'quota' in url or 'robot' in url:
                why.append(hs.REFUSED_WORD + (' (200): quota' if 'quota' in url else ' (403): human check'))
                return None
            if 'forbids' in url or 'gone' in url:
                why.append('no video (%d)' % (403 if 'forbids' in url else 404))
                return None
            return {'url': url, 'headers': {}, 'size': 1 << 30, 'type': 'video/mp4'}
        card = {'href': '/film', 'title': 'x'}
        with mock.patch.object(hs, 'parse_cards', lambda page: [card]), mock.patch.object(hs, 'pick_card', lambda *a: card), mock.patch.object(hs, 'parse_rows', lambda *a: rows), \
                mock.patch.object(hs, 'order_rows', lambda r, s: r), mock.patch.object(hs, 'decode_gate', lambda body: body.replace('gate', 'hub')), mock.patch.object(hs, 'parse_buttons', lambda body: [('x', u) for u in body.split()]), \
                mock.patch.object(hs, 'find_button_page', lambda body: 'https://button.example/' + pages[-1][-1]), mock.patch.object(hs, 'check_file', check):
            return hs._read_site('https://site.example', {'series': False, 'titles': ['x'], 'year': 1, 'season': 0, 'episode': episode}, fetch, None, now + 99, lambda: now, self.lines.append)

    def test_a_host_that_refuses_two_files_may_send_the_third(self):
        """Coder 3, 2026-12-31: the 403 is for single files, others pass with the same request; after two of them the other rows were never opened."""
        found = self.read([['https://refuses.files.dev/1'], ['https://refuses.files.dev/2'], ['https://serves.files.dev/3']])
        self.assertEqual(found['url'], 'https://serves.files.dev/3')

    def test_four_refused_rows_end_the_walk_and_rest_the_host(self):
        rows = [['https://%s.refuses.dev/f' % x] for x in 'abcde']
        self.assertIsNone(self.read(rows))
        self.assertEqual(len(self.checked), hs.REFUSED_FILES)
        self.assertIn('row: no playable file (1 buttons): the full read is refused (403)', self.lines)
        self.read(rows, now=30.0)
        self.assertEqual(len(self.checked), hs.REFUSED_FILES, 'nothing is asked of the refused files')
        self.read(rows, now=30.0 + hs.HOST_REST_SECONDS)
        self.assertEqual(len(self.checked), 2 * hs.REFUSED_FILES)

    def test_a_host_that_says_quota_is_asked_nothing_more_for_this_title(self):
        """Sir's iPhone, 2026-12-31: four rows of one film, four quota pages, and the tap had no file."""
        for name in ('quota', 'robot'):
            with self.subTest(name):
                hs._host_rest.clear()
                self.checked[:] = []
                rows = [['https://%s.%s.dev/f' % (x, name)] for x in 'abc']
                self.assertIsNone(self.read(rows))
                self.assertEqual(len(self.checked), 1)
                self.read(rows, now=30.0)      # the second tap
                self.assertEqual(len(self.checked), 1)
                self.read(rows, now=30.0 + hs.HOST_REST_SECONDS)
                self.assertEqual(len(self.checked), 2)

    def test_a_quota_of_one_episode_does_not_block_the_next_on_the_same_page(self):
        self.assertIsNone(self.read([['https://a.quota.dev/1']], episode=1))
        self.read([['https://b.quota.dev/2']], now=20.0, title='next/', episode=2)
        self.assertEqual(len(self.checked), 2)

    def test_another_host_still_has_the_film_after_a_quota(self):
        found = self.read([['https://a.quota.dev/1', 'https://serves.files.dev/1']])
        self.assertEqual(found['url'], 'https://serves.files.dev/1')
        self.checked[:] = []
        found = self.read([['https://b.quota.dev/2', 'https://gone.files.dev/2'], ['https://c.quota.dev/3', 'https://serves.files.dev/3']], now=20.0)
        self.assertEqual((found['url'], [u for u in self.checked if 'quota' in u]), ('https://serves.files.dev/3', []))

    def test_a_refused_episode_does_not_block_the_next_one_on_the_same_host(self):
        """Laptop, 2026-12-31: the host refused both files of one episode and served the next episode in the same minute; the rest of ten minutes had blocked every title there."""
        self.assertIsNone(self.read([['https://refuses.files.dev/1'], ['https://refuses.files.dev/2']]))
        self.assertEqual(self.read([['https://serves.files.dev/3']], now=20.0, title='next/')['url'], 'https://serves.files.dev/3')

    def test_a_403_on_the_first_byte_is_a_refusal_too(self):      # PC, 2026-12-30: four rows were walked for 13 s, each one a 403
        self.assertIsNone(self.read([['https://a.forbids.dev/f'], ['https://b.forbids.dev/f'], ['https://c.forbids.dev/f'], ['https://d.forbids.dev/f'], ['https://e.forbids.dev/f']]))
        self.assertEqual(len(self.checked), hs.REFUSED_FILES)

    def test_the_log_says_in_one_fixed_word_why_a_host_refused(self):
        for body, word in (('<title>Error</title>Quota exceeded for this file', 'quota'), ('error code: 1010', 'our name'), ('<Error><Code>AccessDenied</Code><Message>Request has expired</Message>', 'link ran out'),
                           ('<Error><Code>AccessDenied</Code>', 'no access'), ('Sorry', 'other'), ('', 'nothing said')):
            self.assertEqual(hs.refusal({'status': 403, 'body': body}), word)
        self.assertEqual(hs.refusal({'headers': {'cf-mitigated': 'challenge'}}), 'human check')
        why = []
        answer = {'status': 403, 'headers': {}, 'body': 'Quota exceeded'}
        self.assertIsNone(hs.check_file('https://files.example/a.mkv', '', lambda url, **kw: answer, gate=True, why=why))
        self.assertEqual(why, ['no video (403): quota'])
        self.assertTrue(why[0].startswith(hs.REFUSALS))      # still counted as a refusal

    def test_a_file_that_is_gone_says_nothing_about_its_host(self):
        self.read([['https://%s.gone.dev/f' % x] for x in 'abcd'])
        self.assertEqual(len(self.checked), 4)
        self.assertEqual(hs._host_rest, {})

    def test_a_row_on_another_host_is_still_taken(self):
        found = self.read([['https://a.refuses.dev/f'], ['https://b.refuses.dev/f', 'https://good.example/f']])
        self.assertEqual(found['url'], 'https://good.example/f')


if __name__ == '__main__':
    unittest.main()
