"""Windows: a P2P film starts from its opening pieces (Sir, 2026-12-26: "see if it can find and start the smallest piece first, have it open video, then have it build faster than it
plays, then if someone seeks it sits there and focuses on that timing"). DIRECT = False goes back to the engine's own /play.

The engine's /play always waits for the front AND the end of the file. Its plain file address (/files/<path>) does not: a read of a piece that is not there waits, and gives that
piece and the next two a deadline. So: the torrent is added as in the race, the opening pieces are read here, and only then does Kodi open the film. Some files keep something
Kodi reads while opening at their end (an mp4's index, an mkv's tags, an avi's index): the first piece tells, and only those pieces are fetched as well.

Kodi does not read the engine itself but Film below, a small server on this PC only. Reason: Kodi gives up a read after 20 s without a byte, and ends the film. Film never lets
that happen: a request whose first piece is late is sent round again (302 to the same address, which starts Kodi's 20 s anew), and in the middle of a read a few held-back bytes
are handed out one by one. (Both tried with the libcurl of the Kodi 21.3 test copy.) After a seek the engine only hurries three pieces, so Film asks for some more ahead of the player.

Nothing here adds a torrent, asks a tracker or opens the engine: the caller does, behind the gate. Plain Python; Kodi's parts are injected."""
import http.client
import http.server
import os
import queue
import re
import secrets
import socket
import threading
import time
import urllib.parse

import source_contract
from p2p_leave import FILE, LEAVE, is_ours, probe

DIRECT = True                 # False: the old way (/play), to compare
OPEN_SECONDS = 6              # the opening: this much of the film at its own speed,
OPEN_LEAST, OPEN_MOST = 1 << 20, 8 << 20      # but never less or more than this, then rounded to whole pieces
LOOK = 256 * 1024             # bytes from the front that say where the index is
PART_MOST = 24 << 20          # an index at the end bigger than this is left to Kodi
AGAIN_MOST = 4.0              # seconds at most between two asks for a part the engine refuses (each ask sets its read-ahead anew)
RESUME_EVERY = 3              # seconds between two wake-ups of a version that reads as paused
NO_FILE = 15                  # seconds the engine may refuse the file's address with the pieces there, then the old way is tried
OPEN_WAIT, OPEN_WAIT_BUSY = 45, 90      # seconds Kodi gets to show the picture; the longer one while it is still being given data
ANSWER = 8                    # seconds a request may wait for its first byte before it is sent round again (Kodi gives up at 20)
ROUNDS = 200                  # how often Kodi may be sent round for one request
KEEP, DRIP, DRIP_EVERY = 4096, 8, 2.0      # bytes held back; how many of them go out, and how often, while a piece is missing
SPARE_SECONDS, SPARE_MOST = 3.0, 24 << 20   # so much film is kept back once enough was given, for a piece that is missing while Kodi has nothing left to play: Kodi's reader of the
PATIENCE = 75                 # film gives up when one picture or sound takes it about 20 s (laptop, 2026-12-31: a piece that needed 24 s, and the film ended by itself). In portions it lasts this long
AHEAD_BYTES, AHEAD_MOST = 12 << 20, 8      # how far ahead of a missing piece others are asked for, in steps of three pieces
JUMP = 1 << 20                # a read that begins further than this from the last byte given is a skip; the wait of a skip ends when this much of it was given
STUCK = 3.0                   # seconds Kodi's main thread may not answer while a read waits: it is closing the film, so the read is ended
CHUNK = 65536


class NotThisWay(Exception):
    """The film cannot be opened from its file address: the caller goes the old way once, with the same torrent."""


def wanted():
    return DIRECT and os.name == 'nt'


def opening(detail, seconds):
    """-> (how many bytes from the file's front are needed to open it, the pieces they lie in)."""
    size, at, piece = detail['size'], detail['at'], detail['piece']
    enough = min(size, max(OPEN_LEAST, min(OPEN_MOST, int(size / seconds * OPEN_SECONDS) if seconds else 0)))
    first, last = at // piece, (at + enough - 1) // piece
    return min(size, (last + 1) * piece - at), set(range(first, last + 1))


def pieces(detail, span):
    """The pieces the bytes span = (from, to) of the file lie in."""
    return set(range((detail['at'] + span[0]) // detail['piece'], (detail['at'] + span[1] - 1) // detail['piece'] + 1))


def for_race(detail, seconds):
    """The race's numbers when only the opening is waited for."""
    if not detail or detail.get('missing') or not detail.get('path'):
        return detail      # as /play needs it
    _bytes, pieces = opening(detail, seconds)
    return dict(detail, need=len(pieces) * detail['piece'], head=len(pieces) * detail['piece'])


# ---- what Kodi reads at the end while it opens a file --------------------------------------------------------------------------------------------------------------

def _vint(data, at, keep):
    first = data[at]
    length = next(n for n in range(1, 9) if first & (0x80 >> (n - 1)))
    value = first if keep else first & (0xFF >> length)
    for byte in data[at + 1:at + length]:
        value = value << 8 | byte
    if at + length > len(data):
        raise IndexError
    return value, at + length, not keep and value == (1 << 7 * length) - 1


def _mkv(head, resume):
    _ident, at, _u = _vint(head, 0, True)
    size, at, _u = _vint(head, at, False)
    at += size
    ident, at, _u = _vint(head, at, True)
    if ident != 0x18538067:
        return []
    _size, base, _u = _vint(head, at, False)
    at, found = base, []
    while at < len(head) - 12:
        ident, at, _u = _vint(head, at, True)
        size, at, endless = _vint(head, at, False)
        if ident == 0x1F43B675 or endless:      # the pictures begin: no list after this one is read while opening
            break
        if ident == 0x114D9B74:
            end = at + size
            while at < end:
                _seek, at, _u = _vint(head, at, True)
                inner, at, _u = _vint(head, at, False)
                stop, what, where = at + inner, None, None
                while at < stop:
                    key, at, _u = _vint(head, at, True)
                    length, at, _u = _vint(head, at, False)
                    value = int.from_bytes(head[at:at + length], 'big')
                    at += length
                    if key == 0x53AB:
                        what = value
                    elif key == 0x53AC:
                        where = value
                if where is not None and what != 0x1F43B675 and (resume or what != 0x1C53BB6B):      # the seek table is read at the first seek, not while opening
                    found.append((base + where, base + where + LOOK))
        else:
            at += size
    return found


def _mp4(head, size):
    at = 0
    while at + 16 <= len(head):
        length, kind = int.from_bytes(head[at:at + 4], 'big'), head[at + 4:at + 8]
        if length == 1:
            length = int.from_bytes(head[at + 8:at + 16], 'big')
        if kind == b'moov':
            return [(at, at + length)]
        if length < 8:
            return []
        at += length
        if kind == b'mdat':
            return [(at, size)]
    return []


def _avi(head, size):
    at = 12
    while at + 12 <= len(head):
        length = int.from_bytes(head[at + 4:at + 8], 'little')
        end = at + 8 + length + length % 2
        if head[at:at + 4] == b'LIST' and head[at + 8:at + 12] == b'movi':
            return [(end, size)]
        at = end
    return []


def index_parts(head, size, have, resume=False):
    """-> [(from, to)]: the bytes beyond the first `have` that Kodi reads while it opens this file, as its first bytes say. Unknown or odd: none, Kodi then waits for them itself."""
    try:
        if head[:4] == b'\x1aE\xdf\xa3':
            found = _mkv(head, resume)
        elif head[4:8] in (b'ftyp', b'moov', b'mdat', b'free', b'wide', b'skip'):
            found = _mp4(head, size)
        elif head[:4] == b'RIFF' and head[8:12] == b'AVI ':
            found = _avi(head, size)
        else:
            found = []
    except (IndexError, StopIteration, ValueError):
        return []
    out = []
    for begin, end in found:
        begin, end = max(begin, have), min(end, size)
        if have <= begin < end and end - begin <= PART_MOST:
            out.append((begin, end))
    return out


# ---- reading the engine's file --------------------------------------------------------------------------------------------------------------------------------------

def address(path):
    return '/files/' + '/'.join(urllib.parse.quote(part, safe='') for part in path.split('/'))


class Pull:
    """One read of the engine's file, on its own thread: a missing piece keeps that thread waiting, never the one who asked. get() -> bytes, b'' at the end, None when nothing has
    come yet; raises OSError when the engine refused or broke off."""
    def __init__(self, base, path, begin, end):
        self.base, self.path, self.begin, self.end = base, path, begin, end      # end: the byte after the last one
        self.chunks, self.closed, self.connection = queue.Queue(16), threading.Event(), None
        threading.Thread(target=self._run, name='p2p-pull', daemon=True).start()

    def _put(self, item):
        while not self.closed.is_set():
            try:
                self.chunks.put(item, timeout=0.5)
                return
            except queue.Full:
                pass

    def _run(self):
        left = self.end - self.begin
        try:
            self.connection = http.client.HTTPConnection(urllib.parse.urlsplit(self.base).netloc)
            self.connection.request('GET', address(self.path), headers={'Range': 'bytes=%d-%d' % (self.begin, self.end - 1)})
            self.socket = self.connection.sock
            if self.closed.is_set():      # closed while it was still connecting
                raise OSError('closed')
            answer = self.connection.getresponse()
            if answer.status != 206 and not (answer.status == 200 and self.begin == 0):
                raise OSError('the engine answered %d' % answer.status)
            while left > 0 and not self.closed.is_set():
                data = answer.read1(min(CHUNK, left))
                if not data:
                    raise OSError('the engine broke off')
                left -= len(data)
                self._put(data)
            self._put(b'')
        except Exception as error:
            self._put(error if isinstance(error, OSError) else OSError(type(error).__name__))
        finally:
            try:
                self.connection.close()
            except Exception:
                pass

    def get(self, timeout=0.0):
        try:
            item = self.chunks.get(timeout=timeout) if timeout else self.chunks.get_nowait()
        except queue.Empty:
            return None
        if isinstance(item, OSError):
            raise item
        return item

    def close(self):
        self.closed.set()
        try:
            self.socket.shutdown(socket.SHUT_RDWR)
            socket.close(self.socket.detach())      # Windows leaves a waiting recv asleep after a shutdown alone (tried); closing the handle itself wakes it
        except (AttributeError, OSError, ValueError):
            pass


# ---- before Kodi opens it -------------------------------------------------------------------------------------------------------------------------------------------

def load_opening(row, add, resume_it, detail, base, seconds, stopped, limit, report, resume=0, clock=time.monotonic, sleep=time.sleep, mark=lambda text, **more: None,
                 grow=lambda known, make: False, on_disk=None):
    """Waits until the opening pieces of the wanted file are there. row() -> the engine's line for this torrent or None (raises when it does not answer). add(): gives it to the
    engine, behind the gate. resume_it(): it was paused. detail() -> p2p_files.details of the wanted file or None. limit() -> seconds this version may take (p2p_rules.Patience).
    report(elapsed, numbers): for the card: need and loaded (bytes of the opening, whole pieces), speed (bytes a second over the last three readings), connected, known; what is
    not known is None. late: the end of the file is needed too, and that turned out when the rest was there.
    grow(detail, may_make): the engine's file is made its full length (p2p_files.reach), so that its end can be asked for while it is still short on the disk. The end is
    asked for the moment the first piece says it is needed, not before: a waiting read makes the engine hurry its piece and the next two, and a later piece before an
    earlier one, so an end asked for with the front would come first, with two pieces of the next episode in a season pack (engine source, 2026-12-26).
    -> the detail. Raises Outcome (canceled, timeout, unsupported: a pack without the episode) or NotThisWay."""
    began, asked, again, resume_at, known, ready_since = clock(), False, False, 0.0, None, None
    listed, missing = False, 0
    pulls, head, need, parts, looked, chosen_since = {}, bytearray(), None, [], False, None
    refused = {}      # key -> (ask again at, times)
    front = done_front = 0
    got, silent, looked_at, rates, late = None, True, None, [], False
    ended = set()
    grown, told = False, False
    try:
        while True:
            if stopped():
                raise source_contract.Outcome(source_contract.CANCELED)
            elapsed = clock() - began
            if looked_at is None or elapsed - looked_at >= 0.9:      # the engine's list once a second
                looked_at = elapsed
                try:
                    got, silent = row(), False
                except Exception:
                    got, silent = None, True
                listed, missing = listed or got is not None, missing + 1 if listed and got is None and not silent else 0
                if missing >= 2:      # it was in the engine and two looks do not find it: nothing more will come
                    mark('the torrent is gone', waited_s=round(elapsed, 1))
                    raise source_contract.Outcome(source_contract.TIMEOUT)
                if got:
                    rates = (rates + [got.get('rate') or 0])[-3:]
            if got is None and not silent and not asked:
                asked = True
                add()
            if got and (str(got.get('status') or '').lower() == 'paused' or got.get('code') == 8) and elapsed >= resume_at:
                resume_at = elapsed + RESUME_EVERY      # every time: nothing may leave a version that is being opened paused
                resume_it()
            known = known or detail()
            if known and known.get('missing'):
                raise source_contract.Outcome(source_contract.UNSUPPORTED)
            if known and not known.get('path'):
                raise NotThisWay('its name is not plain')
            if known and got and 0 < got.get('size', known['size']) < known['size']:
                raise NotThisWay('the engine chose another file')
            if known and got and not got.get('size', 1):      # listed with its details, and no file chosen in it
                chosen_since = elapsed if chosen_since is None else chosen_since
                if elapsed - chosen_since >= 5 and not again:
                    again = True
                    add()
            if known and not grown and grow(known, str((got or {}).get('status') or '').lower() == 'downloading'):
                grown = True
                refused.clear()      # what was refused for a short file is taken now
            if known and need is None:
                front, need = opening(known, seconds)
                mark('opening', need_mb=round(len(need) * known['piece'] / 1e6, 1), pieces=len(need), piece_mb=round(known['piece'] / 1e6, 1))
            if known and got and got.get('size', 1):      # only once the file is chosen: choosing again would reset what a read hurries
                wanted = [('front', done_front, front)] if done_front < front else []
                wanted += [(part, part[0], part[1]) for part in parts]
                for key, begin, end in wanted:
                    if key not in pulls and key not in ended and elapsed >= refused.get(key, (0.0, 0))[0]:
                        pulls[key] = Pull(base, known['path'], begin, end)
            for key, pull in list(pulls.items()):
                try:
                    data = pull.get()
                    while data:
                        if key == 'front':
                            done_front += len(data)
                            if len(head) < LOOK:
                                head += data
                        data = pull.get()
                    if data == b'':
                        ended.add(key)
                        del pulls[key]
                        mark('first part there' if key == 'front' else 'end part there', waited_s=round(elapsed, 1))
                except OSError as error:      # the file is made when its first piece is written: until then the engine has none
                    del pulls[key]
                    times = refused.get(key, (0.0, 0))[1] + 1
                    refused[key] = (elapsed + min(AGAIN_MOST, 0.25 * 2 ** times), times)
                    if key != 'front' and not told:
                        told = True
                        mark('the end was refused', why=str(error)[:80], grown=grown)
            if known and not looked and (len(head) >= LOOK or done_front >= front):
                looked = True
                parts = index_parts(bytes(head), known['size'], front, resume=bool(resume))
                for part in parts:
                    need |= pieces(known, part)
                late = bool(parts) and done_front >= front      # it turned out only when all the rest was there
                if parts:
                    mark('the end is needed too', parts=len(parts), need_mb=round(len(need) * known['piece'] / 1e6, 1))
            ready = bool(known) and done_front >= front and looked and all(part in ended for part in parts)
            numbers = {'need': None, 'loaded': None, 'speed': None, 'connected': None, 'known': None}
            if got:
                numbers.update(speed=sum(rates) / len(rates) if len(rates) == 3 else None, connected=int(got.get('seeders') or 0) + int(got.get('peers') or 0), known=got.get('known'), seeds=int(got.get('seeders') or 0),
                               seeds_known=got.get('seeders_known'))
            if need is not None:
                total = len(need) * known['piece']
                first = pieces(known, (0, front))
                fronts = len(first) * known['piece']
                extra = set().union(*[pieces(known, key) for key in ended if key != 'front']) - first
                there = float(got.get('progress') or 0) / 100.0 * known['size'] if got and got.get('size', 1) else 0.0
                there = max(0.0, there - len(extra) * known['piece'])      # the engine's figure counts the end pieces too: they are not the front
                if on_disk is not None and done_front < front <= there:      # the engine's figure can say "there" of a film of which nothing is (Sir's round 9, 2026-12-26)
                    head_bytes = len(first) * known['piece']
                    if on_disk(dict(known, head=head_bytes, need=head_bytes)) < head_bytes:
                        there = float(done_front)
                if there >= front and not ready:
                    ready_since = elapsed if ready_since is None else ready_since
                loaded = (fronts if done_front >= front else min(max(there, done_front), front - 1.0)) + len(extra & need) * known['piece']
                numbers.update(need=total, loaded=total if ready else None if late else min(loaded, total - 1), late=late)      # how much of a single end piece is there nobody can say
            report(elapsed, numbers)
            if ready:
                mark('the opening is there', waited_s=round(elapsed, 1))
                return known
            if ready_since is not None and elapsed - ready_since >= NO_FILE and not done_front:
                raise NotThisWay('the engine does not give the file')
            if elapsed > limit():
                raise source_contract.Outcome(source_contract.TIMEOUT)
            sleep(0.25)
    finally:
        for pull in pulls.values():
            pull.close()


# ---- while it plays -------------------------------------------------------------------------------------------------------------------------------------------------

class Film:
    """The film's own address for Kodi, on this PC only, with a secret in it. go_on(): False ends every waiting read (stopped, or the engine was shut by the VPN watch).
    playing(): Kodi's player. While Back or Stop closes the film Kodi's main thread waits for the read and tells nobody, but its player says "not playing" from the first moment:
    every waiting read looks at that ten times a second and ends;
    once the film was really playing (started) it also calls closing(), once. kodi_answers(): the second look, should that one fail (Pulse). close() ends everything."""
    TYPES = {'.mkv': 'video/x-matroska', '.webm': 'video/webm', '.mp4': 'video/mp4', '.m4v': 'video/mp4', '.avi': 'video/x-msvideo', '.ts': 'video/mp2t', '.m2ts': 'video/mp2t'}

    def __init__(self, base, detail, go_on=lambda: True, playing=lambda: True, closing=lambda: None, kodi_answers=lambda: True,
                 mark=lambda text, **more: None, answer=ANSWER, drip_every=DRIP_EVERY, seconds=0):
        self.base, self.path, self.size, self.at, self.piece = base, detail['path'], detail['size'], detail['at'], detail['piece']
        self.playing, self.closing, self.played, self.told, self.started = playing, closing, False, False, False
        self.go_on, self.kodi_answers, self.mark, self.answer, self.drip_every = go_on, kodi_answers, mark, answer, drip_every
        self.closed, self.lock = threading.Event(), threading.Lock()
        self.pulls, self.parked, self.ahead, self.clients, self.given_at = set(), None, {}, set(), 0.0
        self.spare = max(KEEP, min(SPARE_MOST, int(self.size * SPARE_SECONDS / seconds))) if seconds else KEEP      # seconds: how long the film runs
        self.hungry, self.waits = False, None      # Kodi has played all it was given (p2p_skip looks); since when the read that runs waits for a piece (monotonic)
        self.last, self.skip, self.refused = None, None, None      # the last byte given; the skip that waits (when it began, from where); the part nobody waits for any more
        film = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def do_HEAD(self):
                self.do_GET()

            def do_GET(self):
                try:
                    film._serve(self)
                except OSError:
                    pass      # Kodi went to another place in the film, or closed it
                self.close_connection = True

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, request, client):
                pass
        self.server = Server(('127.0.0.1', 0), Handler)
        self.prefix = 'http://127.0.0.1:%d/%s/' % (self.server.server_address[1], secrets.token_hex(8))
        self.url = self.prefix + urllib.parse.quote(self.path.split('/')[-1], safe='')
        self.local = urllib.parse.urlsplit(self.url).path
        threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.5}, name='p2p-film', daemon=True).start()

    def close(self):
        if self.closed.is_set():
            return
        self.closed.set()
        with self.lock:
            pulls, clients = list(self.pulls) + list(self.ahead.values()), list(self.clients)
            self.ahead = {}
        for pull in pulls:
            pull.close()
        for client in clients:
            try:
                client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        threading.Thread(target=lambda: (self.server.shutdown(), self.server.server_close()), daemon=True).start()

    def busy(self, within=20.0):
        """Kodi was given bytes of the film a moment ago."""
        return time.monotonic() - self.given_at < within

    def _asked(self, begin):
        """Kodi asks for this place. A jump while the film runs is a skip; one that follows before the first was served (the seek table, then the place itself) belongs to it."""
        if self.started and self.last is not None and abs(begin - self.last) > JUMP:
            self.skip = (self.skip[0] if self.skip else time.monotonic(), begin)

    def _given(self, position):
        self.given_at, self.last = time.monotonic(), position
        if self.skip and position - self.skip[1] >= min(JUMP, self.size - self.skip[1]):
            self.skip = None

    def skipping(self):
        """When the skip began that still waits for its part (monotonic), else None."""
        skip = self.skip
        return skip[0] if skip and not self.closed.is_set() and time.monotonic() - self.given_at > 0.5 else None

    def missing(self):
        """Seconds the running film has waited for the next piece, 0.0 when none is missing."""
        waits = self.waits
        return time.monotonic() - waits[1] if waits and not self.closed.is_set() else 0.0

    def give_up(self):
        """The person goes back to where the film was: the read of the skip ends, that place is not waited for again, and nothing further ahead of it is asked for."""
        with self.lock:
            skip, self.skip = self.skip, None
            if skip:
                self.refused = (skip[1] - KEEP, skip[1] + 2 * JUMP, time.monotonic() + 10)
            ahead, self.ahead = list(self.ahead.values()), {}
            kept, self.parked = self.parked, None
        for pull in ahead + ([kept] if kept else []):
            pull.close()

    def _unwanted(self, position):
        refused = self.refused
        return bool(refused) and refused[0] <= position <= refused[1] and time.monotonic() < refused[2]

    def _over(self):
        if self.closed.is_set():
            return True
        if self.playing():
            self.played = True
        elif self.played:
            with self.lock:
                first = self.started and not self.told      # before that, the try itself stops it (p2p_stop.Attempt) or goes the old way
                self.told = self.told or first
            if first:
                threading.Thread(target=self.closing, name='p2p-closing', daemon=True).start()
            return True
        return not self.go_on()

    def _open(self, begin, end):
        with self.lock:
            kept, self.parked = self.parked, None
            if kept and (kept.begin, kept.end) != (begin, end):
                kept.close()
                self.pulls.discard(kept)
                kept = None
            pull = kept or Pull(self.base, self.path, begin, end)
            self.pulls.add(pull)
        return pull

    def _hurry(self, position):
        """A read waits at this byte: the engine hurries its piece and the next two; the ones after them are asked for from here, a byte of every third."""
        here, last = (self.at + position) // self.piece, (self.at + self.size - 1) // self.piece
        steps = min(AHEAD_MOST, -(-AHEAD_BYTES // (3 * self.piece)))
        want = [p for p in range(here + 3, here + 3 * steps + 1, 3) if p <= last]
        with self.lock:
            if self.closed.is_set():
                return
            for piece in [p for p in self.ahead if p < here or p > here + 3 * steps + 3]:      # another place in the film
                self.ahead.pop(piece).close()
            for piece in want:
                if not any(p in self.ahead for p in range(piece - 2, piece + 1)):
                    begin = piece * self.piece - self.at
                    self.ahead[piece] = Pull(self.base, self.path, begin, begin + 1)

    def _begin(self, request):
        asked = re.match(r'bytes=(\d+)-', request.headers.get('Range') or '')
        return int(asked.group(1)) if asked else 0

    def _serve(self, request):
        if request.path.split('?')[0] != self.local or self._over() or self._unwanted(self._begin(request)):
            request.send_response(404)
            request.send_header('Content-Length', '0')
            request.end_headers()
            return
        asked = re.match(r'bytes=(\d*)-(\d*)$', request.headers.get('Range') or '')
        begin, end = 0, self.size
        if asked and asked.group(1):
            begin, end = int(asked.group(1)), min(self.size, int(asked.group(2)) + 1 if asked.group(2) else self.size)
        elif asked and asked.group(2):
            begin = max(0, self.size - int(asked.group(2)))
        if begin >= end:
            request.send_response(416)
            request.send_header('Content-Range', 'bytes */%d' % self.size)
            request.send_header('Content-Length', '0')
            request.end_headers()
            return

        def head():
            request.send_response(206 if asked else 200)
            request.send_header('Content-Type', self.TYPES.get(os.path.splitext(self.path)[1].lower(), 'application/octet-stream'))
            request.send_header('Accept-Ranges', 'bytes')
            request.send_header('Content-Length', str(end - begin))
            if asked:
                request.send_header('Content-Range', 'bytes %d-%d/%d' % (begin, end - 1, self.size))
            request.send_header('Connection', 'close')
            request.end_headers()
        if request.command == 'HEAD':
            head()
            return
        with self.lock:
            self.clients.add(request.connection)
        self._asked(begin)
        pull = self._open(begin, end)
        parked, mine = False, [pull]
        try:
            began, hurried = time.monotonic(), 0.0
            data = None
            while data is None:
                try:
                    data = pull.get(0.1)
                except OSError:
                    if self._over():
                        return
                    time.sleep(0.5)      # the engine is busy, or was started again
                    pull = self._open(begin, end)
                    mine.append(pull)
                waited = time.monotonic() - began
                if data is not None:
                    break
                if self._over() or self._unwanted(begin) or (waited > 2 and not self.kodi_answers()):
                    return
                if waited - hurried > 1:
                    hurried = waited
                    self._hurry(begin)
                if waited >= self.answer:
                    parked = True
                    with self.lock:
                        self.parked = pull
                    request.send_response(302)
                    request.send_header('Location', self.url)
                    request.send_header('Content-Length', '0')
                    request.send_header('Connection', 'close')
                    request.end_headers()
                    self.mark('a read waits for its piece', at_pct=int(100 * begin / self.size))      # after the answer: the log needs Kodi's screen lock, which a closing film holds
                    return
            head()
            self._body(request, mine, data, begin, end)
        finally:
            with self.lock:
                self.clients.discard(request.connection)
                for one in mine:
                    if not (parked and one is pull):
                        self.pulls.discard(one)
                        one.close()

    def _body(self, request, mine, data, begin, end):
        try:
            self._send(request, mine, data, begin, end)
        finally:
            waits = self.waits
            if waits and waits[0] is request:
                self.waits = None

    def _send(self, request, mine, data, begin, end):
        pull, position, held, dripped = mine[-1], begin, bytearray(), time.monotonic()
        came, portion = dripped, 0
        while True:
            if data:
                came, portion = time.monotonic(), 0
                if self.waits and self.waits[0] is request:
                    self.waits = None
                held += data
                position += len(data)
                keep = 0 if position >= end else max(KEEP, min(self.spare, (position - begin) // 8))      # little at first: a start and a skip wait for nothing
                if len(held) > keep + (keep >> 3 if keep > KEEP else 0):
                    request.wfile.write(held[:len(held) - keep])
                    del held[:len(held) - keep]
                    dripped = time.monotonic()
                    self._given(position)
                if position >= end:
                    return
            elif data == b'':
                return
            try:
                data = pull.get(0.1)
            except OSError:      # broken off by the engine: go on from here
                if self._over():
                    return
                time.sleep(0.5)
                pull = Pull(self.base, self.path, position, end)
                mine.append(pull)
                with self.lock:
                    self.pulls.add(pull)
                data = None
            if data is None:
                if self._over() or self._unwanted(position) or (time.monotonic() - came > 2 and not self.kodi_answers()):
                    return
                if time.monotonic() - came >= 1 and not self.waits:
                    self.waits = (request, came)
                if time.monotonic() - dripped >= self.drip_every:
                    dripped = time.monotonic()
                    self._hurry(position)
                    if len(held) <= DRIP:
                        return
                    if self.hungry and not portion:
                        portion = int(len(held) * self.drip_every / PATIENCE)
                    some = min(portion, len(held) - KEEP) if self.hungry and len(held) - KEEP > DRIP else 0      # whole pictures and sounds; the last bytes as before
                    some = max(DRIP, some)
                    request.wfile.write(held[:some])
                    del held[:some]


class Pulse:
    """Does Kodi's main thread still answer? ask() is something that returns once that thread has done it (probe). While a film is closed Kodi waits for its read, and answers nobody."""
    def __init__(self, ask, clock=time.monotonic, stuck=STUCK):
        self.ask, self.clock, self.stuck, self.asked_at, self.lock = ask, clock, stuck, None, threading.Lock()

    def _run(self):
        try:
            self.ask()
        except Exception:
            pass
        self.asked_at = None

    def __call__(self):
        with self.lock:
            if self.asked_at is None:
                self.asked_at = self.clock()
                threading.Thread(target=self._run, name='p2p-pulse', daemon=True).start()
                return True
            asked = self.asked_at
        return asked is None or self.clock() - asked < self.stuck


def watched(playing, home, prefix):
    """playing() for a film's server: False too once a script of ours has said it is leaving the film. Kodi goes on reporting the old film until it has closed it, and closing
    waits for the read: without this a switch with a waiting read took 48 s (measured in the test Kodi, 2026-12-26)."""
    return lambda: home.getProperty(LEAVE) != prefix and playing()


def play(playback, key, film, home, describe, resume, cancel, clock=time.monotonic, tick=None):
    """Kodi opens the film. -> 'playing'. NotThisWay when it did not open it although the pieces are there."""
    import fresh_resolve
    home.clearProperty(LEAVE)
    home.setProperty(FILE, film.prefix)
    film.playing = watched(film.playing, home, film.prefix)
    playback.player.describe = describe
    began = clock()
    try:
        done = playback.start_resolved(key, lambda: fresh_resolve.Resolved(film.url, {'redirect-limit': str(ROUNDS)}, time.time()), cancel=cancel, resume=resume,
                                       wait=lambda: OPEN_WAIT_BUSY if film.busy() and clock() - began < OPEN_WAIT_BUSY else OPEN_WAIT, tick=tick)
        film.started = True
        return done
    except source_contract.Outcome as outcome:
        end(film, home)
        if outcome.kind == source_contract.TIMEOUT:
            raise NotThisWay('Kodi did not open it')
        raise
    except BaseException:
        end(film, home)
        raise
    finally:
        playback.player.describe = None


def end(film, home):
    film.close()
    if home.getProperty(FILE) == film.prefix:
        home.clearProperty(FILE)
