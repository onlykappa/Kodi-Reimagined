"""A1 (Sir, 2026-12-28, three AirPlay logs): Apple's converter gives a silent read up after 4 s and asks the phone's helper again. The helper kept the first request to the film's
server running and its bytes went to nobody: 24 of 98 reads in one log, 47 s for 10 s of film. A pretend server here is just as slow, a pretend reader just as impatient (a tenth of the time)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import array, http.client, sys, threading, time, unittest, urllib.parse
from pathlib import Path
import shared_files
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import cast_lead  # noqa: E402
import remote_media as remote

MB = 1024 * 1024
SIZE = 160 * MB
LINK = 'https://node.alldebrid.com/dl/abc/film.mkv'


def body(start, count):
    """Every 4 bytes hold their own place in the film, so a byte from the wrong place shows."""
    first = start // 4; raw = array.array('I', range(first, (start + count) // 4 + 2)).tobytes()
    return raw[start - first * 4:start - first * 4 + count]


class Server:
    """The film's server: `delay` seconds to the first byte, `rate` bytes a second, `places` connections, a refusal now and then."""
    def __init__(self, delay=0.6, rate=40 * MB, places=2, refuse=()):
        self.delay, self.rate, self.places, self.refuse = delay, rate, places, set(refuse)
        self.lock = threading.Lock(); self.open = self.most = self.sent = self.asked = 0; self.starts = []; self.whole = False
    def __call__(self, request, timeout):
        start, end = [int(x) for x in request.get_header('Range')[6:].split('-')]
        with self.lock:
            self.asked += 1; number = self.asked; self.open += 1; self.most = max(self.most, self.open); crowd = self.open > self.places; self.starts.append(start)
        if crowd or number in self.refuse:
            with self.lock: self.open -= 1
            raise ConnectionError('refused')
        return Answer(self, start, end)


class Answer:
    def __init__(self, server, start, end):
        self.server, self.at, self.end, self.closed = server, start, end, False
        self.status = 200 if server.whole else 206
        self.headers = {'Content-Range': 'bytes %d-%d/%d' % (start, end, SIZE)} if not server.whole else {'Content-Length': str(SIZE)}
        self.ready = time.monotonic() + server.delay
    def getcode(self): return self.status
    def read(self, size):
        while self.ready - time.monotonic() > .001:
            if self.closed: raise OSError('closed')
            time.sleep(.005)
        size = min(size, 128 * 1024, self.end - self.at + 1)
        if size <= 0: return b''
        self.ready = time.monotonic() + size / self.server.rate
        data = body(self.at, size); self.at += size
        with self.server.lock: self.server.sent += size
        return data
    def close(self):
        with self.server.lock:
            if not self.closed: self.closed = True; self.server.open -= 1


class Shared(Server):
    """`rate` is what the link gives to all together: whoever reads waits his turn, a connection nobody reads takes nothing. `kodi` bytes are read beside them, as Kodi's paused
    player fills its memory."""
    def __init__(self, kodi=0, **more):
        super().__init__(places=9, **more); self.free = 0.0; self.kodi = 0; self.over = False
        if kodi: threading.Thread(target=self.fill, args=(kodi,), daemon=True).start()
    def turn(self, size):
        with self.lock: self.free = max(self.free, time.monotonic() - .05) + size / self.rate; return self.free      # .05: this PC wakes up late, the link did not stand still
    def fill(self, most):
        while self.kodi < most and not self.over:
            time.sleep(max(0, self.turn(64 * 1024) - time.monotonic())); self.kodi += 64 * 1024
    def __call__(self, request, timeout):
        answer = super().__call__(request, timeout); answer.__class__ = Turns; return answer


class Turns(Answer):
    def read(self, size):
        size = min(size, 64 * 1024, self.end - self.at + 1)
        if size <= 0: return b''
        ready = max(self.ready, time.monotonic()); time.sleep(max(0, ready - time.monotonic())); ready = self.server.turn(size)
        while ready - time.monotonic() > .001:
            if self.closed: raise OSError('closed')
            time.sleep(min(.005, max(0, ready - time.monotonic())))
        data = body(self.at, size); self.at += size
        with self.server.lock: self.server.sent += size
        return data


class Case(unittest.TestCase):
    def source(self, server, tv=True):
        source = remote.Foreground(LINK, open_url=server); self.addCleanup(self.shut, source)
        source.blocks.sizes['media'] = SIZE; source.answered_size = SIZE
        if tv: source.for_tv(remote.CAST_AHEAD)
        return source
    def shut(self, source):
        try: source.close()
        except Exception: pass
    def read(self, source, start, count, patience=.4, tries=30):
        """Like kr_source.c: nothing for `patience` seconds, hang up and ask again from where it was. Returns (bytes, hang-ups)."""
        url = urllib.parse.urlsplit(source.media_url); got = b''; gave_up = 0
        while len(got) < count and gave_up < tries:
            link = http.client.HTTPConnection(url.hostname, url.port, timeout=patience)
            try:
                link.request('GET', url.path, headers={'Range': 'bytes=%d-%d' % (start + len(got), start + count - 1)}); answer = link.getresponse()
                while len(got) < count:
                    part = answer.read1(65536)
                    if not part: break
                    got += part
            except OSError: gave_up += 1
            finally: link.close()
        return got, gave_up
    def settle(self, check, seconds=3.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not check(): time.sleep(.02)
        return check()


class Impatient(Case):
    def test_a_second_ask_joins_the_first_and_nothing_is_fetched_for_nobody(self):
        server = Server(delay=1.0); source = self.source(server); began = time.monotonic()
        got, gave_up = self.read(source, 40 * MB, MB)
        self.assertEqual(got, body(40 * MB, MB)); self.assertGreaterEqual(gave_up, 1)
        self.assertEqual(server.starts, [40 * MB], 'one request to the server, however often the reader asked')
        self.assertLess(time.monotonic() - began, 2.0)
    def test_reading_on_never_waits_for_the_server_again(self):
        server = Server(delay=.6); source = self.source(server); self.read(source, 20 * MB, MB)
        began = time.monotonic(); at = 21 * MB
        for _ in range(12):
            got, gave_up = self.read(source, at, MB); self.assertEqual((got == body(at, MB), gave_up), (True, 0)); at += MB
        self.assertEqual(server.asked, 1); self.assertLess(time.monotonic() - began, 10.0)      # asked once and no silence over 0.4 s say it; the clock only catches a hang (a busy PC took 4.5 s)
    def test_two_readers_side_by_side_share_one_connection(self):
        server = Server(delay=.6); source = self.source(server); out = {}
        ts = [threading.Thread(target=lambda i=i: out.__setitem__(i, self.read(source, 30 * MB + i * MB, MB))) for i in range(3)]
        [t.start() for t in ts]; [t.join() for t in ts]
        for i in range(3): self.assertEqual(out[i][0], body(30 * MB + i * MB, MB))
        self.assertLessEqual(server.asked, 2); self.assertLessEqual(server.most, 2)
    def test_refusals_are_got_over_without_a_crowd(self):
        server = Server(delay=.5, refuse=(1, 2, 4)); source = self.source(server)
        got, _ = self.read(source, 60 * MB, 2 * MB); self.assertEqual(got, body(60 * MB, 2 * MB)); self.assertLessEqual(server.most, 2)
    def test_a_whole_file_answer_is_never_taken_for_the_asked_place(self):
        server = Server(delay=.05); server.whole = True; source = self.source(server)
        got, _ = self.read(source, 50 * MB, 256 * 1024, tries=3); self.assertEqual(got, b'')


class Dropping(unittest.TestCase):
    """A server that cuts off inside a piece: that piece is thrown away, so it counts as a failed try."""
    def lead(self, cuts):
        asked = []
        class Half:
            def __init__(self, at): self.at, self.gave = at, False
            def read(self, size):
                if self.gave: raise ConnectionResetError('cut')
                self.gave = len(asked) <= cuts
                return body(self.at, size // 2 if self.gave else size)
            def close(self): pass
        lead = cast_lead.Lead(lambda at, until: asked.append(at) or Half(at), SIZE); lead.PAUSE = .01; lead.WAIT = 2.0; self.addCleanup(lead.close)
        return lead, asked

    def test_one_that_always_does_is_given_up(self):
        lead, asked = self.lead(cuts=10 ** 9)
        self.assertEqual(lead.read(0), b'')
        self.assertEqual(len(asked), lead.TRIES)

    def test_one_that_recovers_goes_on(self):
        lead, asked = self.lead(cuts=3)
        self.assertEqual(lead.read(0), body(0, cast_lead.SLICE))


class Bounds(Case):
    def test_a_far_seek_does_not_wait_for_the_old_reader(self):
        server = Server(delay=.3, rate=4 * MB); source = self.source(server)
        for at in (10 * MB, 60 * MB): self.read(source, at, MB)
        began = time.monotonic(); got, _ = self.read(source, 120 * MB, 256 * 1024)
        self.assertEqual(got, body(120 * MB, 256 * 1024)); self.assertLess(time.monotonic() - began, 1.2); self.assertLessEqual(server.most, 2)
    def test_the_place_is_free_before_the_new_reader_takes_it(self):
        """A server with two places refuses a third, even for the moment the old connection needs to close."""
        now, most, lock = [0], [0], threading.Lock()
        class Slow:
            def __init__(self, at):
                self.at, self.shut = at, threading.Event()
                with lock: now[0] += 1; most[0] = max(most[0], now[0])
            def read(self, size):
                if self.at % (8 * MB): self.shut.wait(20)      # its first piece came, then nothing: only closing ends it
                if self.shut.is_set(): raise OSError('closed')
                data = body(self.at, size); self.at += size; return data
            def close(self):
                if self.shut.is_set(): return
                time.sleep(.15)
                with lock: now[0] -= 1
                self.shut.set()
        lead = cast_lead.Lead(lambda at, until: Slow(at), SIZE); self.addCleanup(lead.close)
        for at in (0, 40 * MB, 80 * MB, 120 * MB): self.assertEqual(lead.read(at), body(at, cast_lead.SLICE))
        self.assertEqual(most[0], 2)
    def test_a_resting_reader_gives_its_place_back_first_too(self):
        """Found by the Android chat: a reader with nothing to do was closed on a thread nobody waited for, so three were open for a moment."""
        server = Server(delay=.01, rate=2000 * MB)
        class Slow(Answer):
            def close(self): time.sleep(.05); super().close()
        def opened(at, until):
            answer = server(urllib.request.Request(LINK, headers={'Range': 'bytes=%d-%d' % (at, SIZE - 1)}), 5); answer.__class__ = Slow; return answer
        lead = cast_lead.Lead(opened, SIZE); self.addCleanup(lead.close)
        for at in (10, 60, 120, 20, 90): self.assertEqual(lead.read(at * MB), body(at * MB, cast_lead.SLICE)); time.sleep(.1)
        self.assertEqual((server.most, server.asked), (2, 5))
    def test_memory_and_the_lead_stay_bounded(self):
        server = Server(delay=.02, rate=2000 * MB); source = self.source(server); at = 0
        while at < 100 * MB: got, _ = self.read(source, at, MB); self.assertTrue(got == body(at, MB), at); at += MB
        lead = source.lead; self.settle(lambda: server.sent > at + lead.LEAD // 2, 5)
        self.assertLessEqual(lead.held(), lead.KEEP); self.assertLessEqual(lead.KEEP, 60 * MB)
        self.assertLessEqual(server.sent, at + lead.LEAD + 2 * MB); self.assertGreater(server.sent, at + lead.LEAD // 2)
    def test_one_look_far_away_does_not_pull_a_whole_lead(self):   # the film's index at its end
        server = Server(delay=.02, rate=2000 * MB); source = self.source(server); self.read(source, 100 * MB, 256 * 1024); time.sleep(.4)
        self.assertLessEqual(server.sent, 6 * MB)
    def test_closing_leaves_no_thread_and_no_connection(self):
        before = set(threading.enumerate()); server = Server(delay=30); source = self.source(server)
        t = threading.Thread(target=lambda: self.read(source, 40 * MB, MB, tries=1)); t.start(); time.sleep(.2); self.assertEqual(server.open, 1)
        source.close(); t.join()
        self.assertTrue(self.settle(lambda: server.open == 0)); self.assertTrue(self.settle(lambda: not [x for x in threading.enumerate() if x not in before]), threading.enumerate())
    def test_after_the_send_the_memory_is_free_and_a_later_read_still_works(self):
        server = Server(delay=.05); source = self.source(server); self.read(source, 40 * MB, MB)
        real = remote._BROKER[0]; self.addCleanup(remote._BROKER.__setitem__, 0, real); remote._BROKER[0] = type('B', (), {'current': source})()
        import airplay; airplay.cast_ended(); self.assertEqual(source.lead.held(), 0); self.assertTrue(self.settle(lambda: server.open == 0))
        self.assertTrue(self.read(source, 60 * MB, MB)[0] == body(60 * MB, MB))
    def test_kodis_own_player_keeps_its_own_way(self):
        server = Server(delay=.05); source = self.source(server, tv=False); got, _ = self.read(source, 40 * MB, MB)
        self.assertEqual(got, body(40 * MB, MB)); self.assertIsNone(source.lead)


def ebml(ident, payload): return bytes.fromhex(ident) + (0x0100000000000000 | len(payload)).to_bytes(8, 'big') + payload


class HeadStart(Case):
    """A4: the four logs began with one piece ready, and the first slow minute emptied the TV."""
    CUES = {10: 5 * MB, 240: 70 * MB, 250: 75 * MB, 260: 78 * MB}
    def film(self):
        head = ebml('1a45dfa3', b'') + bytes.fromhex('18538067') + (0x0100000000000000 | SIZE).to_bytes(8, 'big') + ebml('1549a966', ebml('2ad7b1', (1000000).to_bytes(4, 'big')))
        base = head.index(bytes.fromhex('18538067')) + 12
        cues = ebml('1c53bb6b', b''.join(ebml('bb', ebml('b3', (s * 1000).to_bytes(4, 'big')) + ebml('b7', ebml('f1', (at - base).to_bytes(5, 'big')))) for s, at in self.CUES.items()))
        real = body
        def made(start, count):
            data = bytearray(real(start, count))
            for at, piece in ((0, head), (SIZE - len(cues), cues)):
                a, b = max(at, start), min(at + len(piece), start + count)
                if a < b: data[a - start:b - start] = piece[a - at:b - at]
            return bytes(data)
        globals()['body'] = made; self.addCleanup(globals().__setitem__, 'body', real)
    def test_it_is_read_from_the_piece_the_tv_begins_with(self):
        self.film(); server = Server(delay=.05, rate=400 * MB); source = self.source(server)
        source.head_start(257.0, 1600.0); self.assertTrue(self.settle(lambda: source.head_start(257.0, 1600.0).get('ahead', 0) >= source.start.get('need', 1), 8), source.start)
        self.assertEqual(source.start['at'], 70 * MB)   # 257 s less one piece: the cue before 245 s
        self.assertAlmostEqual(source.start['need'], SIZE / 1600 * 87, delta=2)
        asked = server.asked; got, gave_up = self.read(source, 75 * MB, MB); self.assertEqual((got == body(75 * MB, MB), gave_up, server.asked), (True, 0, asked))
        self.assertLessEqual(server.most, 2)
    def test_the_head_start_begins_soon_on_a_slow_link_kodi_reads_too(self):
        # log 13cfa992 (Sir, 2027-01-01): 4 MB from the front, then 2 MB from the end, one after the other, on a link the paused player went on reading: "0.0 of 38.0 MB after 17 s".
        # Ten times as fast here: 6 MB/s in all, shared by whoever reads, the film takes 4.8 MB/s.
        self.film(); server = Shared(delay=.05, rate=6 * MB, kodi=72 * MB); self.addCleanup(setattr, server, 'over', True)
        source = remote.Foreground(LINK, open_url=server); self.addCleanup(self.shut, source); source.for_tv(remote.CAST_AHEAD)
        began = time.monotonic(); ask = lambda: source.head_start(257.0, SIZE / (4.8 * MB))
        source_ready = self.settle(lambda: ask().get('ahead', 0) > 0, 8); took = time.monotonic() - began
        self.assertTrue(source_ready, source.start); self.assertLess(took, .6)            # six seconds of Sir's time
        self.assertEqual(source.start['at'], 70 * MB); self.assertLessEqual(server.most, 2)      # beside Kodi's own
        got, gave_up = self.read(source, 0, MB, patience=2); self.assertEqual((got == body(0, MB), gave_up), (True, 0))       # the front is still there for the converter
    def test_kodis_own_player_and_other_servers_have_none(self):
        self.assertEqual(self.source(Server(), tv=False).head_start(5, 100)['state'], 'not used')
    def wait(self, rows):
        import cast_cache
        rows = iter(rows); clock = []; said = []
        def ask():
            try: return next(rows)
            except StopIteration: return self.last
        out = cast_cache.wait_for_lead(ask, lambda s: clock.append(s) and False, said.append); self.assertEqual(len(said), 1); return out, len(clock)
    def test_a_fast_source_starts_at_once_a_slow_one_gets_time_and_a_dead_one_does_not_hold_the_tv(self):
        mb = MB; row = lambda ahead: {'at': 0, 'need': 27 * mb, 'rate': .3 * mb, 'ahead': int(ahead * mb)}
        self.last = row(0)
        self.assertEqual(self.wait([{'state': 'looking'}] + [row(4 * i) for i in range(20)]), ('fast enough', 3))
        self.assertEqual(self.wait([row(.5 * i) for i in range(80)]), ('enough', 20))      # 0.5 MB/s: all of it would need 54 s, 33 s of film are there
        self.assertEqual(self.wait([row(.2 * i) for i in range(80)]), ('timeout', 20))     # slower than the film
        self.assertEqual(self.wait([dict(row(.7 * i), rate=.4 * mb) for i in range(80)]), ('enough', 20))       # 35 s of film are there: nobody is held longer for the rest
        out, seconds = self.wait([dict(row(1.2 * max(0, i - 15)), rate=.4 * mb) for i in range(80)]); self.assertEqual(out, 'enough'); self.assertLessEqual(seconds, 45)   # it began late and is coming
        self.assertEqual(self.wait([dict(row(1.5 * max(0, i - 22)), again=True) for i in range(80)])[0], 'enough')      # asked again at 17 s, it comes at 22 s: not given up at 20
        self.assertEqual(self.wait([row(0)]), ('timeout', 20)); self.assertEqual(self.wait([{'state': 'not used'}]), ('not used', 0))



class Silent(Server):
    """A film server that gives bytes to `places` connections and leaves every other one without a word, for as long as it is open (log 32bb906a, Sir, 2027-01-01). One that was read to its end
    still counts until the phone closes it. Ten of its seconds are one here."""
    def __init__(self, places, **more):
        super().__init__(delay=.05, rate=200 * MB, places=places, **more); self.silent = 0; self.kodi = None; self.cuts = 0
    def paused_player(self):
        """Kodi's own player: paused, its memory full, its connection open and unread."""
        with self.lock: self.open += 1
        self.kodi = True
    def cut(self, *rest):      # what quiet_link does to the player's connection; the player opens a new one when it reads on
        with self.lock:
            self.cuts += 1
            if self.kodi: self.open -= 1; self.kodi = None
    def __call__(self, request, timeout):
        start, end = [int(x) for x in request.get_header('Range')[6:].split('-')]
        with self.lock:
            self.asked += 1; self.open += 1; self.most = max(self.most, self.open); self.starts.append(start); crowd = self.open > self.places
        if not crowd: return Answer(self, start, end)
        time.sleep(timeout / 10)
        with self.lock: self.open -= 1; self.silent += 1
        raise TimeoutError('timed out')


class OneLink(Case):
    """The film's index lies in the last 2 MB, not in the last 512 KB, and Kodi's paused player holds a connection: both sends of log 32bb906a stood at "0.0 of 38.0 MB"."""
    INDEX = SIZE - 1500 * 1024
    CUES = HeadStart.CUES
    def film(self, named=False):
        HeadStart.film(self); made = globals()['body']; cues = None
        whole = made(SIZE - 4096, 4096); cut = whole.rindex(bytes.fromhex('1c53bb6b')); cues = whole[cut:]
        head = made(0, 64); head = head[:head.index(bytes.fromhex('1549a966'))]; base = len(head)
        if named: head += ebml('114d9b74', ebml('4dbb', ebml('53ab', bytes.fromhex('1c53bb6b')) + ebml('53ac', (self.INDEX - base).to_bytes(8, 'big'))))
        head += ebml('1549a966', ebml('2ad7b1', (1000000).to_bytes(4, 'big'))); plain = self.plain
        def moved(start, count):
            data = bytearray(plain(start, count))
            for at, piece in ((0, head), (self.INDEX, cues)):
                a, b = max(at, start), min(at + len(piece), start + count)
                if a < b: data[a - start:b - start] = piece[a - at:b - at]
            return bytes(data)
        globals()['body'] = moved
    def setUp(self): self.plain = body
    def begun(self, places, named=False):
        self.film(named); server = Silent(places); server.paused_player()
        source = remote.Foreground(LINK, open_url=server); self.addCleanup(self.shut, source); source.for_tv(remote.CAST_AHEAD); source.others = server.cut
        ask = lambda: source.head_start(257.0, 1600.0); began = time.monotonic()
        self.settle(lambda: ask().get('ahead', 0) >= source.start.get('need', 1 << 60), 2.0)      # the card gives it 20 s
        return server, source, ask(), time.monotonic() - began
    def test_the_place_gets_its_bytes_with_two_connections_or_one(self):
        for places in (2, 1):
            for named in (False, True):
                with self.subTest(places=places, named=named):
                    server, source, answer, took = self.begun(places, named)
                    self.assertEqual(answer.get('at'), 70 * MB, answer); self.assertGreaterEqual(answer['ahead'], answer['need'])
                    self.assertEqual(server.silent, 0, server.starts)      # nobody was left waiting at all
                    got, gave_up = self.read(source, 70 * MB, MB, patience=3); self.assertEqual((got == body(70 * MB, MB), gave_up), (True, 0))
                    self.assertEqual(server.starts.count(self.INDEX // cast_lead.SLICE * cast_lead.SLICE), named)      # the film's own list says where its index is: one look, not two
                    self.assertEqual(server.most, 1)
    def test_a_server_with_one_place_gives_the_converter_the_front_and_the_film(self):
        server, source, answer, took = self.begun(1)
        for at in (0, 75 * MB, 2 * MB, 90 * MB, 110 * MB):
            got, gave_up = self.read(source, at, MB, patience=3); self.assertEqual((at, got == body(at, MB)), (at, True))
        self.assertEqual(source.lead.places, 1)
    def test_a_player_that_comes_back_is_closed_again_and_the_place_asked_again(self):
        # the hold begins only when the player has its eight seconds: 11 s after the first send began
        self.film(); server = Silent(1); server.paused_player(); gone = server.cut; times = []
        def cut():
            times.append(1); gone()
            if len(times) < 4: server.paused_player()
        source = remote.Foreground(LINK, open_url=server); self.addCleanup(self.shut, source); source.for_tv(remote.CAST_AHEAD); source.others = cut
        ask = lambda: source.head_start(257.0, 1600.0)
        self.assertTrue(self.settle(lambda: ask().get('ahead', 0) >= source.start.get('need', 1 << 60), 8), (source.start, server.starts)); self.assertGreater(server.silent, 0)
    def test_a_server_that_answers_only_small_asks_gets_small_asks(self):
        # the same log: four small asks were answered, with as many connections open as at the fifth, for all 1.7 GB, which was not
        self.film()
        class Wary(Silent):
            def __call__(self, request, timeout):
                start, end = [int(x) for x in request.get_header('Range')[6:].split('-')]
                if end - start > 20 * MB: self.silent += 1; time.sleep(timeout / 10); raise TimeoutError('timed out')
                return super().__call__(request, timeout)
        server = Wary(3); source = self.source(server); ask = lambda: source.head_start(257.0, 300.0)
        self.assertTrue(self.settle(lambda: ask().get('ahead', 0) >= source.start.get('need', 1 << 60), 8), (source.start, server.starts))
        self.assertEqual((server.silent, source.start['need']), (1, 38 * MB)); self.assertEqual([x for x in server.starts if x >= 70 * MB and x < 110 * MB], [70 * MB, 86 * MB, 102 * MB])
        got, gave_up = self.read(source, 85 * MB, 2 * MB, patience=3); self.assertEqual((got == body(85 * MB, 2 * MB), gave_up), (True, 0))      # over the seam
    def test_a_reader_at_the_film_s_end_gives_its_place_back_at_once(self):
        server = Server(delay=.01, rate=400 * MB); source = self.source(server); lead = source._lead(SIZE)
        lead.read(SIZE - MB); self.assertTrue(self.settle(lambda: server.sent >= MB and server.open == 0, 2)); self.assertGreater(lead.IDLE, 2)
        for at in range(SIZE - MB, SIZE, cast_lead.SLICE): self.assertEqual(lead.read(at), body(at, cast_lead.SLICE))
        self.assertEqual(server.asked, 1)
    def test_the_log_says_of_each_connection_how_it_ended_and_nothing_of_the_address(self):
        server = Silent(1); server.paused_player(); source = self.source(server); said = []; source._say = said.append
        self.assertRaises(TimeoutError, source._link, 0, MB); server.cut(); source._link(4 * MB, 5 * MB).close()
        self.assertRegex(said[0], r'^Kodi iOS Play on TV: film link 1, 1\.0 MB from 0\.0 MB on: no answer \(TimeoutError: timed out\) after \d+\.\d s$')
        self.assertRegex(said[1], r'film link 2, 1\.0 MB from 4\.0 MB on: answered 206 after'); self.assertNotIn('alldebrid', ' '.join(said))


if __name__ == '__main__': unittest.main()
