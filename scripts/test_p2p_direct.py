"""A P2P film starts from its opening pieces and goes on through p2p_direct.Film. A pretend engine that gives a file piece by piece and a pretend Kodi, both on this PC only; no
swarm, no tracker, no Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import http.client
import http.server
import os
import re
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.parse
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB), str(ROOT / 'migration/windows'), str(Path(__file__).resolve().parent)]
import backup_playback as bp  # noqa: E402
import p2p_direct as pd  # noqa: E402
import p2p_guard  # noqa: E402
import source_contract as sc  # noqa: E402

PIECE = 256 * 1024
SIZE = 40 * PIECE - 1000


def vint(n, width):
    return (n | 1 << 7 * width).to_bytes(width, 'big')


def mkv(size, tags_at=None, cues_at=None):
    """The front of an mkv whose list says where its tags and its seek table are."""
    head = b'\x1aE\xdf\xa3' + vint(4, 1) + b'abcd' + b'\x18\x53\x80\x67' + vint(size - 100, 8)
    base, seeks = len(head), b''
    for ident, at in ((b'\x12\x54\xc3\x67', tags_at), (b'\x1c\x53\xbb\x6b', cues_at)):
        if at is not None:
            inner = b'\x53\xab' + vint(4, 1) + ident + b'\x53\xac' + vint(8, 1) + (at - base).to_bytes(8, 'big')
            seeks += b'\x4d\xbb' + vint(len(inner), 1) + inner
    head += b'\x11\x4d\x9b\x74' + vint(len(seeks), 8) + seeks + b'\x1f\x43\xb6\x75' + vint(size - 200, 8)
    return head


import p2p_files


class Engine:
    """/files/<path> as Elementum serves it: nothing before the first piece is on the disk, a missing piece makes the reader wait and is hurried with the next two.
    short: as the real one, the file is only as long as what is on the disk until it is made its full length, and a request past that is refused at once."""
    def __init__(self, front=b'', size=SIZE, at=0, path='Show/Film [1].mkv', begin=(), short=False, piece=PIECE):
        self.short, self.full_length, self.piece = short, False, piece
        self.front, self.size, self.at, self.path = front, size, at, path
        self.have, self.hurry, self.asked, self.lock = set(begin), [], [], threading.Lock()
        self.added, self.stopped, self.refuse = [], False, False
        me = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                try:
                    me.serve(self)
                except OSError:
                    pass
        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.server.handle_error = lambda *a: None
        self.base = 'http://127.0.0.1:%d' % self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.05}, daemon=True).start()

    def data(self, begin, end):
        return bytes(self.front[n] if n < len(self.front) else (n * 7 + n // 251) % 256 for n in range(begin, end))

    def serve(self, request):
        path = urllib.parse.unquote(request.path)
        begin, last = (int(n) for n in re.match(r'bytes=(\d+)-(\d+)', request.headers['Range']).groups())
        with self.lock:
            self.asked.append((begin, last + 1))
        if path != '/files/' + self.path or not self.have or self.refuse:
            request.send_error(404)
            return
        if self.short and not self.full_length and begin >= (max(self.have) + 1) * self.piece - self.at:
            request.send_error(416)
            return
        sent = False
        while begin <= last:
            piece = (self.at + begin) // self.piece
            while piece not in self.have:
                with self.lock:
                    self.hurry += [p for p in (piece, piece + 1, piece + 2) if p not in self.hurry and p * self.piece < self.at + self.size]
                if self.stopped:
                    return
                time.sleep(0.02)
            if not sent:
                sent = True
                request.send_response(206)
                request.end_headers()
            end = min(last + 1, (piece + 1) * self.piece - self.at)
            request.wfile.write(self.data(begin, end))
            begin = end

    def detail(self, **more):
        return dict({'path': self.path, 'at': self.at, 'piece': self.piece, 'size': self.size, 'videos': 1}, **more)

    def row(self):
        inside = [p for p in self.have]
        return {'id': 'x', 'size': self.size, 'progress': min(100.0, 100.0 * len(inside) * self.piece / self.size), 'rate': 500000.0, 'seeders': 3, 'peers': 2, 'known': 60, 'seeders_known': 50, 'status': 'Downloading'}

    def close(self):
        self.stopped = True
        self.server.shutdown()
        self.server.server_close()


class Base(unittest.TestCase):
    def engine(self, *args, **more):
        engine = Engine(*args, **more)
        self.addCleanup(engine.close)
        return engine

    def film(self, engine, **more):
        film = pd.Film(engine.base, engine.detail(), **more)
        self.addCleanup(film.close)
        return film

    def later(self, seconds, work):
        timer = threading.Timer(seconds, work)
        timer.daemon = True
        timer.start()
        return timer


class Opening(Base):
    def load(self, engine, each=0.05, pieces=None, resume=0, limit=20, stopped=lambda: False, detail=None, row=None, seconds=0, on_disk=None):
        """The engine gets `pieces` one after another."""
        seen = []

        def arrive():
            for piece in pieces if pieces is not None else range(40):
                time.sleep(each)
                engine.have.add(piece)
        threading.Thread(target=arrive, daemon=True).start()
        got = pd.load_opening(row or engine.row, lambda: engine.added.append(1), lambda: None, detail or engine.detail, engine.base, seconds, stopped, lambda: limit,
                              lambda elapsed, numbers: seen.append(numbers), resume=resume, on_disk=on_disk)
        return got, seen

    def test_only_the_first_whole_pieces_are_waited_for_never_the_end(self):
        engine = self.engine(mkv(SIZE))
        _got, seen = self.load(engine, pieces=range(4))
        self.assertEqual(seen[-1]['need'], 4 * PIECE)      # 1 MB in pieces of 256 kB
        self.assertEqual(seen[-1]['loaded'], 4 * PIECE)
        self.assertTrue(all(end <= 4 * PIECE for _b, end in engine.asked))

    def test_how_much_the_opening_is(self):
        detail = {'size': 5 << 30, 'at': 100, 'piece': 4 << 20}
        self.assertEqual(len(pd.opening(detail, 6600)[1]), 2)      # 6 s of 5 GB over 110 min: 4.9 MB, two pieces of 4 MB
        self.assertEqual(len(pd.opening(dict(detail, size=300 << 20), 1320)[1]), 1)      # the pack of 2026-12-26: one piece of 4 MB, not four
        self.assertEqual(pd.opening(dict(detail, at=(4 << 20) - 10, size=300 << 20), 1320), ((4 << 20) + 10, {0, 1}))
        self.assertEqual(pd.for_race(dict(detail, size=300 << 20, path='x', need=1, head=1), 1320)['need'], 4 << 20)

    def test_tags_at_the_end_are_fetched_early_and_only_then(self):
        engine = self.engine(mkv(SIZE, tags_at=SIZE - 3000, cues_at=SIZE - 90000))
        _got, seen = self.load(engine, pieces=[0, 1, 2, 3, 39], each=0.5)
        self.assertEqual(seen[-1]['need'], 5 * PIECE)
        self.assertIn(39, engine.hurry)
        self.assertNotIn(20, engine.hurry)

    def in_order(self, front, grow=True, each=0.2, limit=4):
        """An engine that fetches from the front on, except what a read is waiting for; its file is only as long as what is in it."""
        engine = self.engine(front, short=True)

        def arrive():
            while not engine.stopped and len(engine.have) < 40:
                time.sleep(each)
                engine.have.add(next((p for p in engine.hurry + list(range(40)) if p not in engine.have), 0))

        def grown(known, make):
            engine.full_length = grow and (make or bool(engine.have))
            if engine.full_length:
                engine.have.add(-1)      # the file is there, with nothing in it: -1 is no piece of it
            return engine.full_length
        threading.Thread(target=arrive, daemon=True).start()
        said, seen = self.said, self.seen = [], []
        pd.load_opening(lambda: dict(engine.row(), status='Downloading'), lambda: None, lambda: None, engine.detail, engine.base, 0, lambda: False, lambda: limit,
                        lambda elapsed, numbers: seen.append(numbers), mark=lambda text, **more: said.append((text, more)), grow=grown)
        return engine

    def mp4(self, index_back):
        ftyp = (24).to_bytes(4, 'big') + b'ftyp' + bytes(16)
        return ftyp + (1).to_bytes(4, 'big') + b'mdat' + (SIZE - 24 - index_back).to_bytes(8, 'big') + bytes(99)

    def test_the_start_is_asked_for_alone_and_the_end_the_moment_the_first_piece_says_so(self):
        engine = self.in_order(mkv(SIZE, tags_at=SIZE - 3000, cues_at=SIZE - 90000), each=0.3)
        self.assertEqual(engine.asked[0], (0, 4 * PIECE))
        self.assertTrue(all(begin < 4 * PIECE for begin, _end in engine.asked[:1]))
        self.assertLess(engine.hurry.index(0), engine.hurry.index(39))

    def test_an_end_that_is_needed_comes_first_and_not_after_the_whole_file(self):
        for front in (mkv(SIZE, tags_at=SIZE - 3000, cues_at=SIZE - 90000), self.mp4(90000)):
            engine = self.in_order(front)
            self.assertIn(39, engine.have)
            self.assertLess(len(engine.have), 20)
            self.assertEqual(self.seen[-1]['need'], 5 * PIECE)
            self.assertEqual([text for text, _more in self.said if text in ('first part there', 'end part there')].count('end part there'), 1)

    def test_a_longer_index_than_the_part_asked_early_is_fetched_whole(self):
        engine = self.in_order(self.mp4(3 * PIECE), limit=8)
        self.assertTrue({36, 37, 38, 39} <= engine.have)      # the file ends 1000 bytes short of 40 pieces
        self.assertEqual(self.seen[-1]['need'], 8 * PIECE)

    def test_an_end_that_is_not_needed_is_not_waited_for(self):
        ftyp = (24).to_bytes(4, 'big') + b'ftyp' + bytes(16)
        for front in (mkv(SIZE), ftyp + (3000).to_bytes(4, 'big') + b'moov' + bytes(3000)):
            engine = self.engine(front)
            _got, seen = self.load(engine, pieces=range(4))      # the last piece never comes
            self.assertEqual((seen[-1]['need'], seen[-1]['loaded']), (4 * PIECE, 4 * PIECE))
            self.assertNotIn(39, engine.have)

    def test_a_refused_end_is_said_once_and_asked_ever_less_often(self):
        with self.assertRaises(sc.Outcome):
            self.in_order(mkv(SIZE, tags_at=SIZE - 3000, cues_at=SIZE - 90000), grow=False, each=0.3, limit=4)
        self.assertEqual([more['why'] for text, more in self.said if text == 'the end was refused'], ['the engine answered 416'])

    def test_eight_megabyte_pieces_take_both_parts_when_the_end_is_needed(self):
        big = 8 << 20
        size = 40 * big
        engine = self.engine(mkv(size, tags_at=size - 3000, cues_at=size - 90000), size=size, piece=big, begin=(0, 39))
        said = []
        got = pd.load_opening(lambda: engine.row(), lambda: None, lambda: None, engine.detail, engine.base, 0, lambda: False, lambda: 20, lambda elapsed, numbers: said.append(numbers))
        self.assertEqual(got['piece'], big)
        self.assertEqual((said[-1]['need'], said[-1]['loaded']), (2 * big, 2 * big))

    def test_the_seek_table_is_fetched_when_the_film_goes_on_where_it_was_left(self):
        front = mkv(SIZE, cues_at=30 * PIECE)
        self.assertEqual(pd.index_parts(front, SIZE, PIECE), [])
        self.assertEqual(pd.index_parts(front, SIZE, PIECE, resume=True), [(30 * PIECE, 30 * PIECE + pd.LOOK)])

    def test_where_an_mp4_and_an_avi_keep_their_index(self):
        ftyp, big = (24).to_bytes(4, 'big') + b'ftyp' + bytes(16), 5 << 30
        self.assertEqual(pd.index_parts(ftyp + (1).to_bytes(4, 'big') + b'mdat' + (big - 3000024).to_bytes(8, 'big') + bytes(99), big, PIECE), [(big - 3000000, big)])
        self.assertEqual(pd.index_parts(ftyp + (3000).to_bytes(4, 'big') + b'moov' + bytes(3000), big, PIECE), [])
        self.assertEqual(pd.index_parts(ftyp + (PIECE * 2).to_bytes(4, 'big') + b'moov' + bytes(3000), big, PIECE), [(PIECE, PIECE * 2 + 24)])      # longer than the opening
        avi = b'RIFF' + bytes(4) + b'AVI ' + b'LIST' + (8).to_bytes(4, 'little') + b'hdrl' + bytes(4) + b'LIST' + (9000000).to_bytes(4, 'little') + b'movi' + bytes(50)
        self.assertEqual(pd.index_parts(avi, 9100000, PIECE), [(28 + 8 + 9000000, 9100000)])
        for odd in (b'', b'\x1aE\xdf\xa3', b'\x1aE\xdf\xa3' + bytes(40), os.urandom(500), mkv(SIZE, tags_at=SIZE - 9)[:60]):
            pd.index_parts(odd, SIZE, PIECE)      # never an error

    def test_what_is_not_known_yet_is_none_and_it_is_added_once(self):
        engine = self.engine(mkv(SIZE))
        states = iter([None, None])
        rows = lambda: next(states, engine.row())
        details = iter([None, None, None])
        _got, seen = self.load(engine, pieces=range(4), row=rows, detail=lambda: next(details, engine.detail()))
        self.assertEqual(engine.added, [1])
        self.assertEqual((seen[0]['need'], seen[0]['loaded'], seen[0]['connected']), (None, None, None))
        self.assertTrue(all(n['loaded'] < n['need'] for n in seen[:-1] if n['need']))

    def test_cancel_too_slow_a_pack_without_it_and_a_name_that_is_not_plain(self):
        engine = self.engine(mkv(SIZE))
        for more, kind in (({'stopped': lambda: True}, sc.CANCELED), ({'limit': 0.3, 'pieces': []}, sc.TIMEOUT), ({'detail': lambda: {'videos': 3, 'missing': True}}, sc.UNSUPPORTED)):
            with self.assertRaises(sc.Outcome) as caught:
                self.load(engine, **more)
            self.assertEqual(caught.exception.kind, kind)
        with self.assertRaises(pd.NotThisWay):
            self.load(engine, detail=lambda: engine.detail(path=None))

    def test_an_engine_that_has_the_pieces_but_not_the_file_ends_this_way(self):
        engine = self.engine(mkv(SIZE), begin=range(40))
        engine.refuse = True
        with patch.object(pd, 'NO_FILE', 1), self.assertRaises(pd.NotThisWay):
            self.load(engine, pieces=[], on_disk=lambda detail: detail['need'])      # really on the disk, and still not handed over

    def test_an_engine_that_says_loaded_when_nothing_is_there_is_not_believed(self):
        # Sir's round 9 (2026-12-26): the engine's figure said the opening was there, the card showed 99 %, and after 15 s the version was given up on
        engine = self.engine(mkv(SIZE))
        engine.refuse = True
        seen, row = [], lambda: dict(engine.row(), progress=100.0, status='Downloading')
        with patch.object(pd, 'NO_FILE', 1), self.assertRaises(pd.source_contract.Outcome) as caught:
            pd.load_opening(row, lambda: None, lambda: None, engine.detail, engine.base, 0, lambda: False, lambda: 3, lambda elapsed, numbers: seen.append(numbers),
                            on_disk=lambda detail: 0)
        self.assertEqual(caught.exception.kind, pd.source_contract.TIMEOUT)      # its own time ran out, not "the engine does not give the file"
        self.assertTrue(all(not numbers['loaded'] for numbers in seen), seen[-1])


class Kodi:
    """Reads an address as Kodi's curl does: follows the way round, and gives up after `patience` seconds without a byte."""
    def __init__(self, url, patience=1.5):
        self.parts, self.patience, self.rounds = urllib.parse.urlsplit(url), patience, 0

    def open(self, begin):
        for _n in range(pd.ROUNDS):
            self.connection = http.client.HTTPConnection(self.parts.netloc, timeout=self.patience)
            self.connection.request('GET', self.parts.path, headers={'Range': 'bytes=%d-' % begin})
            answer = self.connection.getresponse()
            if answer.status != 302:
                return answer
            self.rounds += 1
        raise OSError('sent round too often')

    def read(self, begin, count):
        return self.open(begin).read(count)


@unittest.skipUnless(os.name == 'nt', 'the engine on the PC')
class FullLength(unittest.TestCase):
    def test_a_half_written_file_gets_its_length_without_a_byte_written_and_keeps_what_is_there(self):
        with tempfile.TemporaryDirectory() as folder:
            os.mkdir(os.path.join(folder, 'Show'))
            full = os.path.join(folder, 'Show', 'Film [1].mkv')
            self.assertFalse(p2p_files.reach(folder, 'Show/Film [1].mkv', 1 << 30))      # no file yet: nothing is made
            self.assertFalse(os.path.exists(full))
            with open(full, 'wb') as engine:      # held open for writing, as the engine holds it
                engine.write(b'front' * 1000)
                engine.flush()
                self.assertTrue(p2p_files.reach(folder, 'Show/Film [1].mkv', 1 << 30))
                self.assertEqual(os.path.getsize(full), 1 << 30)
                self.assertTrue(os.stat(full).st_file_attributes & 0x200)      # sparse: the gap takes no room
                engine.seek((1 << 30) - 3)
                engine.write(b'end')
            with open(full, 'rb') as back:
                self.assertEqual(back.read(5000), b'front' * 1000)
                back.seek((1 << 30) - 3)
                self.assertEqual(back.read(), b'end')
            self.assertTrue(p2p_files.reach(folder, 'Show/Film [1].mkv', 100))      # already longer: left as it is
            self.assertEqual(os.path.getsize(full), 1 << 30)

    def test_a_file_the_engine_has_not_written_yet_is_made_and_counts_as_nothing_there(self):
        with tempfile.TemporaryDirectory() as folder:
            full = os.path.join(folder, 'Show', 'Film.mkv')
            self.assertFalse(p2p_files.reach(os.path.join(folder, 'gone'), 'Show/Film.mkv', 1 << 30, make=True))      # no download folder: none is made
            self.assertTrue(p2p_files.reach(folder, 'Show/Film.mkv', 1 << 30, make=True))
            self.assertTrue(os.stat(full).st_file_attributes & 0x200)
            detail = {'path': 'Show/Film.mkv', 'size': 1 << 30, 'at': 0, 'piece': 4 << 20, 'need': 8 << 20, 'head': 4 << 20}
            self.assertEqual(p2p_files.Present(folder)(detail), 0)      # an empty length is not data: the race must not pick it
            self.assertEqual(os.path.getsize(full), 1 << 30)


class Playing(Base):
    def test_every_part_comes_as_it_is_in_the_file(self):
        engine = self.engine(mkv(SIZE), begin=range(40))
        film = self.film(engine)
        for begin, count in ((0, SIZE), (5, 100), (SIZE - 3000, 3000), (PIECE * 3 - 5, PIECE + 10)):
            self.assertEqual(Kodi(film.url).read(begin, count), engine.data(begin, begin + count))
        answer = Kodi(film.url).open(100)
        self.assertEqual((answer.status, answer.getheader('Content-Range'), answer.getheader('Content-Type')), (206, 'bytes 100-%d/%d' % (SIZE - 1, SIZE), 'video/x-matroska'))
        connection = http.client.HTTPConnection(urllib.parse.urlsplit(film.url).netloc)
        connection.request('GET', '/other/film.mkv')
        self.assertEqual(connection.getresponse().status, 404)

    def test_a_seek_into_nothing_waits_longer_than_kodi_would_and_goes_on(self):
        engine = self.engine(mkv(SIZE), begin=range(4))
        film = self.film(engine, answer=0.5)
        self.later(3, lambda: engine.have.update(range(20, 24)))      # twice as long as this Kodi waits for a byte
        kodi = Kodi(film.url)
        self.assertEqual(kodi.read(20 * PIECE + 7, 1000), engine.data(20 * PIECE + 7, 20 * PIECE + 1007))
        self.assertGreaterEqual(kodi.rounds, 3)

    def test_after_a_seek_the_pieces_ahead_of_the_player_come_first(self):
        engine = self.engine(mkv(SIZE), begin=range(4))
        film = self.film(engine, answer=5)
        threading.Thread(target=lambda: Kodi(film.url, 9).read(20 * PIECE, 100), daemon=True).start()
        time.sleep(2)
        self.assertEqual(sorted(engine.hurry), list(range(20, 40)))      # 12 MB ahead, or to the end of the file; nothing of the gap before it
        engine.have.update(range(40))

    def test_a_missing_piece_in_the_middle_does_not_end_the_film(self):
        engine = self.engine(mkv(SIZE), begin=range(4))
        film = self.film(engine, drip_every=0.4)
        self.later(4, lambda: engine.have.update(range(40)))
        self.assertEqual(Kodi(film.url).read(0, 6 * PIECE), engine.data(0, 6 * PIECE))

    def reader(self, film):
        """Kodi reading the film from its front on a thread of its own -> what it has got so far."""
        got = bytearray()

        def read():
            try:
                answer = Kodi(film.url, 20).open(0)
                while True:
                    data = answer.read1(65536)
                    if not data:
                        return
                    got.extend(data)
            except (OSError, http.client.HTTPException, ValueError):
                pass
        threading.Thread(target=read, daemon=True).start()
        return got

    def until(self, there, seconds=10):
        end = time.monotonic() + seconds
        while not there():
            self.assertLess(time.monotonic(), end, 'it never came')
            time.sleep(0.02)

    def test_while_a_piece_is_missing_and_nothing_is_left_to_play_whole_pictures_go_out(self):
        """Laptop, 2026-12-31: a piece needed 24 s. Kodi's reader gives up when ONE picture takes it 20 s, and 8 bytes every 2 s never make one: the film ended by itself."""
        engine = self.engine(mkv(SIZE), begin=range(20))
        film = self.film(engine, drip_every=0.2, seconds=100)      # 3 s of it: about 314 kB
        got = self.reader(film)
        self.until(lambda: film.missing() > 1)
        kept = 20 * PIECE - len(got)
        self.assertGreater(kept, 250000)
        before = len(got)
        time.sleep(0.7)
        self.assertLess(len(got) - before, 100)      # Kodi still has film to play: only its line is kept awake
        film.hungry, before, began = True, len(got), time.monotonic()
        self.until(lambda: len(got) - before > 3000)
        time.sleep(1)
        a_portion = kept * 0.2 / pd.PATIENCE
        self.assertLess(len(got) - before, (time.monotonic() - began + 0.4) / 0.2 * a_portion * 1.2)      # and not all at once: it has to last
        engine.have.update(range(40))
        self.until(lambda: len(got) == SIZE)
        self.assertEqual(bytes(got), engine.data(0, SIZE))
        self.assertEqual(film.missing(), 0.0)

    def test_what_is_kept_back_lasts_longer_than_the_card_waits_and_gives_a_second_of_film_in_twenty(self):
        import stream_recovery
        self.assertGreater(pd.PATIENCE, stream_recovery.PEER_SECONDS)
        self.assertGreaterEqual(pd.SPARE_SECONDS * 20 / pd.PATIENCE, 0.75)
        for size, seconds in ((600 << 20, 600), (60 << 30, 7200)):
            engine = self.engine(mkv(SIZE), begin=range(1))
            film = pd.Film(engine.base, dict(engine.detail(), size=size), seconds=seconds)
            self.addCleanup(film.close)
            self.assertEqual(film.spare, min(pd.SPARE_MOST, int(size * 3 / seconds)))

    def test_a_start_and_a_skip_are_not_held_up_by_what_is_kept_back(self):
        engine = self.engine(mkv(SIZE), begin=range(4))
        film = self.film(engine, seconds=100)
        got = self.reader(film)
        self.until(lambda: film.missing())
        self.assertGreater(len(got), 4 * PIECE * 0.8)

    def test_back_while_a_read_never_returns_ends_it_and_the_traffic_within_half_a_second(self):
        for begin in (20 * PIECE, 3 * PIECE):      # after a seek, and in the middle of a read
            engine = self.engine(mkv(SIZE), begin=range(4))
            playing, paused = [True], []
            film = self.film(engine, playing=lambda: playing[0], closing=lambda: paused.append(time.monotonic()), drip_every=0.4)
            film.started, ended = True, []

            def read():      # Kodi's reading thread: its closing waits until this returns
                try:
                    Kodi(film.url, 60).open(begin).read()
                except (OSError, http.client.HTTPException):
                    pass
                ended.append(time.monotonic())
            reader = threading.Thread(target=read, daemon=True)
            reader.start()
            time.sleep(1.2)
            self.assertEqual((ended, paused), ([], []))
            pressed = time.monotonic()
            playing[0] = False      # Kodi's player says so from the press on, while its main thread hangs in the close
            reader.join(3)
            self.assertLess(ended[0] - pressed, 0.5)
            self.assertEqual(len(paused), 1)
            self.assertLess(paused[0] - pressed, 0.5)
            began = time.monotonic()
            film.close()
            self.assertLess(time.monotonic() - began, 0.3)

    def test_a_read_ends_when_the_engine_was_shut_and_when_kodi_hangs(self):
        for more in ({'go_on': lambda: False}, {'kodi_answers': lambda: False}):
            engine = self.engine(mkv(SIZE), begin=range(4))
            film = self.film(engine, **more)
            began = time.monotonic()
            with self.assertRaises((OSError, http.client.HTTPException)):
                answer = Kodi(film.url, 20).open(20 * PIECE)
                raise OSError(answer.status)
            self.assertLess(time.monotonic() - began, 4)

    def test_the_pulse_hears_a_main_thread_that_hangs(self):
        hang, now = threading.Event(), [0.0]
        pulse = pd.Pulse(hang.wait, clock=lambda: now[0])
        self.assertTrue(pulse())
        now[0] = pd.STUCK - 0.1
        self.assertTrue(pulse())
        now[0] = pd.STUCK + 0.1
        self.assertFalse(pulse())
        hang.set()
        time.sleep(0.1)
        self.assertTrue(pulse())

    def test_every_way_of_leaving_ends_a_read_whose_piece_never_comes(self):
        """Next Episode, Stop, Back and another film: Kodi says it no longer plays. Quit and a shut engine: go_on. A main thread that hangs: the probe. Mid-film and at its start."""
        for way in ('playing', 'go_on', 'kodi_answers', 'close'):
            for begin in (0, 20 * PIECE):      # 0: bytes were given and the next piece is missing; further on: no byte yet
                engine, left = self.engine(mkv(SIZE), begin=range(4)), threading.Event()
                flags = {'playing': lambda: not left.is_set(), 'go_on': lambda: not left.is_set(), 'kodi_answers': lambda: not left.is_set()}
                film = self.film(engine, **({way: flags[way]} if way in flags else {}))
                film.started = True
                self.later(1.0, film.close if way == 'close' else left.set)
                began = time.monotonic()
                try:
                    Kodi(film.url, 20).open(begin).read()
                except (OSError, http.client.HTTPException, ValueError):
                    pass
                self.assertLess(time.monotonic() - began, 1.0 + (2.5 if way == 'kodi_answers' else 1.0), (way, begin))

    def test_a_request_after_the_close_is_answered_or_refused_at_once(self):
        engine = self.engine(mkv(SIZE), begin=range(4))
        film = self.film(engine)
        film.close()
        began = time.monotonic()
        try:
            self.assertEqual(Kodi(film.url, 20).open(0).status, 404)
        except (OSError, http.client.HTTPException):
            pass
        self.assertLess(time.monotonic() - began, 3)      # Windows takes about 2 s to refuse a closed port

    def test_the_probe_never_waits_inside_kodi(self):
        done, posted = {}, []
        now = [0.0]

        def post(line):
            posted.append(line)      # one argument only: a second one would make Kodi wait with Python locked
        ask = pd.probe(post, done.get, over=lambda: now[0] > 1, sleep=lambda s: now.__setitem__(0, now[0] + s))
        ask()      # never done: it gives up when told to, and returns
        self.assertRegex(posted[0], r'^SetProperty\(KodiIOS\.P2PPulse\.[0-9a-f]+,1,home\)$')

        # two ask at once and Kodi does both lines only later, together: each still sees its own answer
        queue, shown = [], {}

        def kodi(seconds):
            for line in queue[:]:
                queue.remove(line)
                verb, inside = line[:-1].split('(', 1)
                if verb == 'SetProperty':
                    shown[inside.split(',')[0]] = '1'
        first = pd.probe(queue.append, shown.get, sleep=kodi, over=lambda: False)
        second_name = 'KodiIOS.P2PPulse.other'
        queue.append('SetProperty(%s,1,home)' % second_name)
        first()
        self.assertEqual(shown.get(second_name), '1')
        lib = os.path.dirname(pd.__file__)
        for name in os.listdir(lib):
            if name.startswith('p2p_') and name.endswith('.py') or name == 'provider_fallback_hooks.py':
                with open(os.path.join(lib, name), encoding='utf-8') as handle:
                    self.assertNotRegex(handle.read(), r'executebuiltin\([^\n]*, ?True\)', name)

    def test_closing_leaves_no_read_behind(self):
        engine = self.engine(mkv(SIZE), begin=range(4))
        film = self.film(engine)
        threading.Thread(target=lambda: Kodi(film.url, 9).open(20 * PIECE), daemon=True).start()
        time.sleep(1.5)
        film.close()
        time.sleep(0.8)
        self.assertEqual([t.name for t in threading.enumerate() if t.name in ('p2p-pull', 'p2p-film')], [])


    def test_a_film_that_is_only_being_opened_never_shuts_the_engine(self):
        engine = self.engine(mkv(SIZE), begin=range(4))      # Kodi gave up opening it: the old way still needs the engine
        playing, shut = [True], []
        film = self.film(engine, playing=lambda: playing[0], closing=lambda: shut.append(1))
        self.assertFalse(film._over())
        playing[0] = False
        self.assertTrue(film._over())
        time.sleep(0.2)
        self.assertEqual(shut, [])


class Home(dict):
    def getProperty(self, key):
        return self.get(key, '')

    def setProperty(self, key, value):
        self[key] = value

    def clearProperty(self, key):
        self.pop(key, None)


class Player:
    """Kodi's player: it plays once it has read the front of the file."""
    def __init__(self, opens=True):
        self.opens, self.calls, self.at, self.described, self.describe = opens, [], 0.0, None, None

    def play(self, url, headers, resume=0):
        self.calls.append((url, headers, resume))
        self.described = self.describe and self.describe(url)
        if '127.0.0.1' in url and self.opens:
            self.first = Kodi(url).read(0, 1000)
        self.running = self.opens or 'plugin://' in url

    def time(self):
        self.at += 0.7
        return self.at if self.calls and self.running else 0.0

    def stop(self):
        self.running = False


class Handing(Base):
    def test_the_guard_knows_the_film_and_forgets_it_at_the_end(self):
        engine, home = self.engine(mkv(SIZE), begin=range(40)), Home()
        film, player = self.film(engine), Player()
        self.assertEqual(pd.play(bp.Playback(player), ('files', 'x'), film, home, lambda url: 'titled', 90, None), 'playing')
        url, headers, resume = player.calls[0]
        self.assertEqual((player.first, headers, resume, player.described), (engine.data(0, 1000), {'redirect-limit': '200'}, 90, 'titled'))
        self.assertTrue(p2p_guard.from_engine(url + '|redirect-limit=200', home))
        self.assertTrue(p2p_guard.from_engine('http://127.0.0.1:18220/files/x', Home()))
        self.assertFalse(p2p_guard.from_engine('http://127.0.0.1:5/drive/x', home))
        pd.end(film, home)
        self.assertFalse(p2p_guard.from_engine(url, home))

    def test_the_vpn_watch_stops_this_kind_of_film_too(self):
        home, stopped = Home({pd.FILE: 'http://127.0.0.1:5/abc/'}), []
        player = types.SimpleNamespace(isPlaying=lambda: True, getPlayingFile=lambda: 'http://127.0.0.1:5/abc/film.mkv|redirect-limit=200', stop=lambda: self.fail('Player.stop() froze Kodi with such a film up'))
        guard = p2p_guard.build(types.SimpleNamespace(Player=lambda: player, executebuiltin=stopped.append), types.SimpleNamespace(Window=lambda n: home), lambda k: '', lambda k, v: None, lambda: [], lambda text: None)
        with patch('p2p_engine_rest.rest', lambda **k: True):
            guard.stop()
        self.assertEqual(stopped, ['PlayerControl(Stop)'])

    def test_kodi_that_does_not_open_it_goes_the_old_way(self):
        engine, home = self.engine(mkv(SIZE), begin=range(40)), Home()
        film = self.film(engine)
        with patch.object(pd, 'OPEN_WAIT', 0.5), patch.object(pd, 'OPEN_WAIT_BUSY', 0.5), self.assertRaises(pd.NotThisWay):
            pd.play(bp.Playback(Player(opens=False)), ('files', 'x'), film, home, None, 0, None)
        self.assertTrue(film.closed.is_set())
        self.assertEqual(home, {})


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class Whole(Base):
    """provider_fallback_hooks.direct with the real rules, race and film: the gate, the add, the start, the end."""
    NAME = 'Example.Show.S01E02.1080p.WEB'

    def go(self, singles=1, opens=True, vpn=lambda: True, way=True, gate=None):
        import p2p_engine_rest as er
        import p2p_race
        import peer_download
        import provider_fallback_hooks as hooks
        import hashlib
        from test_p2p_stream_files import bencode
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, down, torrents = (Path(tmp.name) / n for n in ('state', 'down', 'torrents'))
        for folder in (state, down, torrents):
            folder.mkdir()
        engine = self.engine(mkv(SIZE), path=self.NAME + '.mkv')
        events, listed, kodi = [], {}, Player(opens)

        class Api(peer_download.Engine):
            def __init__(self, base):
                pass

            def torrents(self):
                return [dict(engine.row(), id=h) for h in listed]

            def start(self, magnet, whole=True):
                h = magnet.split('btih:')[1][:40]
                events.append(('add', h, whole))
                listed[h] = True
                (torrents / (h + '.torrent')).write_bytes(blob)
                engine.have.update(range(8))
        info = {b'name': (self.NAME + '.mkv').encode(), b'length': SIZE, b'piece length': PIECE}
        ident, blob = hashlib.sha1(bencode(info)).hexdigest(), bencode({b'info': info})
        rows = [{'provider': 'local', 'name': self.NAME, 'torrent_hash': ident, 'magnet': 'magnet:?xt=urn:btih:' + ident, 'seeders': 20, 'quality': '1080p', 'size': SIZE, 'live': (9, 1)}]
        home = Home()
        self.watch = {}

        def call(route, *a, **k):
            events.append((route,))
            if route.startswith('delete/'):
                listed.pop(route[7:47], None)
            return True

        def asked(stream=False):
            events.append(('gate',))
            if gate:
                gate()
        settings = {'download_path': str(down), 'torrents_path': str(torrents)}
        mods = {'xbmcgui': types.SimpleNamespace(Window=lambda n: home, DialogProgress=lambda: types.SimpleNamespace(create=lambda *a: None, update=lambda *a: None, close=lambda: None,
                                                                                                                       iscanceled=lambda: False),
                                                 Dialog=lambda: types.SimpleNamespace(yesno=lambda *a, **k: False, notification=lambda *a: None), NOTIFICATION_WARNING=1),
                'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, getInfoLabel=lambda k: '', sleep=lambda ms: None, getCondVisibility=lambda c: False,
                                              Monitor=lambda: types.SimpleNamespace(abortRequested=lambda: False), Player=lambda: types.SimpleNamespace(isPlaying=lambda: True),
                                              executebuiltin=lambda *a: None),
                'xbmcvfs': types.SimpleNamespace(translatePath=lambda p: str(state) if p.startswith('special://profile') else p),
                'xbmcaddon': types.SimpleNamespace(Addon=lambda ident=None: types.SimpleNamespace(getSetting=lambda key: settings.get(key, ''), setSetting=lambda k, v: None)),
                'elementum_download': types.SimpleNamespace(_torrent_gate=asked, ENGINE=engine.base),
                'swarm_scan': types.SimpleNamespace(scan=lambda rows, **k: {}, apply=lambda rows, found: (1, 0, 1), rescue=lambda rows: (0, 0), report=lambda: '', trackers_of=lambda rows: ()),
                'debrid_account': types.SimpleNamespace(shared_health=lambda: None), 'peer_window': None,
                'own_play': types.SimpleNamespace(remember=lambda values, log=None, keep=True: (keep and events.append(('continue', values['title'], values['episode']))) or 0, play_item=lambda url, values: values['type'],
                                                  person_cancelled=lambda: None)}
        request = {'media_type': 'episode', 'title': 'Example Show', 'show_title': 'Example Show', 'season': 1, 'episode': 2, 'tmdb': '1', 'profile': {}}
        with patch.dict(sys.modules, mods), patch.object(bp, 'KodiPlayer', lambda: kodi), patch.object(peer_download, 'Engine', Api), patch.object(er, 'call', call), \
                patch.object(er, 'wake', lambda *a, **k: True), patch.object(er, 'rest_if_idle', lambda *a, **k: True), patch.object(er, 'gone_watch', lambda: None), \
                patch.object(er, 'watch', lambda xbmc, log, **k: self.watch.update(k)), patch.object(er, 'vpn_confirmed', vpn), patch.object(pd, 'DIRECT', way), \
                patch.object(pd, 'OPEN_WAIT', 1), patch.object(pd, 'OPEN_WAIT_BUSY', 1):
            answer = hooks.direct({'candidates': rows, 'candidate': dict(rows[0])}, request)
            if self.watch.get('done'):
                self.at_end = dict(home)
                self.watch['done']()
        self.home, self.ident = home, ident
        return answer, events, kodi

    def test_it_is_added_behind_the_gate_plays_from_its_file_and_is_removed_at_the_end(self):
        answer, events, kodi = self.go()
        names = [e[0] for e in events]
        self.assertIs(answer, True)
        self.assertLess(names.index('gate'), names.index('add'))
        self.assertIn(('add', self.ident, False), events)      # one file of it, never "all"
        self.assertTrue(kodi.calls[0][0].startswith('http://127.0.0.1:') and kodi.calls[0][0].endswith(self.NAME + '.mkv'))
        self.assertEqual((len(kodi.calls), kodi.described), (1, 'episode'))
        self.assertIn(('continue', 'Example Show', 2), events)
        self.assertIn(pd.FILE, self.at_end)
        self.assertNotIn(pd.FILE, self.home)
        self.assertTrue(names[-1].startswith('delete/') or any(n.startswith('delete/' + self.ident) for n in names))

    def test_when_kodi_does_not_open_it_the_engines_own_way_follows_once_with_the_same_torrent(self):
        answer, events, kodi = self.go(opens=False)
        self.assertIs(answer, True)
        self.assertEqual(len(kodi.calls), 2)
        self.assertIn('plugin.video.elementum/play', kodi.calls[1][0])
        self.assertIn(self.ident, kodi.calls[1][0])
        self.assertEqual(len([e for e in events if e[0] == 'add']), 1)

    def test_without_a_vpn_nothing_is_added_and_nothing_is_played(self):
        answer, events, kodi = self.go(vpn=lambda: False)
        self.assertEqual((answer, [e for e in events if e[0] == 'add'], kodi.calls), (False, [], []))

    def test_one_constant_goes_back_to_the_old_way(self):
        answer, events, kodi = self.go(way=False)
        self.assertEqual((len(kodi.calls), 'plugin.video.elementum/play' in kodi.calls[0][0], [e for e in events if e[0] == 'add']), (1, True, []))


if __name__ == '__main__':
    unittest.main()
