"""A LAN relay in front of the app's loopback Drive proxy, so a TV can fetch a Drive movie (WIN-141). Compatible with Kodi's embedded Python 3.8.

The Drive proxy listens on 127.0.0.1 only. The relay listens on the PC's LAN address, answers only paths that carry a random per-play token (`/<token>/video.mp4`), passes GET and HEAD with Range
to the proxy and streams the body. The TV (and the PC player) scan a big file with many small Range requests, each about 0.5 s through the proxy (WIN-140), so the relay keeps the first and the
last 32 MB and 8 MB blocks of whatever was read last, and fetches the next 4 blocks ahead in parallel while one is sent. Memory is bounded (pinned 64 MB + 16 blocks of 8 MB).
A block is handed on while it still arrives, and is fetched first from the byte the TV asked for (Part): a server that gives 0.3 MB per second and connection made the TV wait
24 s for the first whole block and 26 s for the one with the film's index at the end of the file (web film, 2026-12-31).
Nothing private is logged: no token, no address, no path, no Drive id; only counts and timings.
"""
import hmac
import http.client
import secrets
import threading
import time
from collections import OrderedDict
from urllib.parse import urlsplit

BLOCK = 8 * 1024 * 1024       # one Drive read: the proxy's first byte takes 0.3 to 0.7 s, so big blocks (PC #139: 36 s from Play to picture at one block at a time)
PIN = 32 * 1024 * 1024        # the head and the tail of the file stay in memory
LOOSE_BLOCKS = 16             # other blocks, least recently used go first. Five are the one being sent and the four ahead; a TV reads the picture far ahead and fetches small pieces 24 MB (once 78 MB)
                              # further back. With 8 those blocks were just gone and were read again, 2 to 7 s each: 24 freezes in a two-hour film (2026-12-30)
AHEAD = 4                     # blocks fetched in parallel ahead of the one being sent
WARM_WORKERS = 4
PIECE = 256 * 1024            # what is handed on at once while a block still arrives
STEP = 1536 * 1024            # a block the TV waits for is fetched in segments of this size, HANDS at a time: one slow connection gave less than the film needs, and the index of
HANDS = 4                     # a long film (4.5 MB) took 12 s (2026-12-31). The film's first segment comes alone: the TV asks for the end of the file meanwhile
INDEX = 4                     # the last blocks, where the index may be, always come so
SILENT = 90                   # seconds without one new byte before a request gives up
MINUTE = 60                   # seconds between two lines about what the source gave and what the TV took
DRIVE_PATH = '/drive/'
LOOPBACK = ('127.0.0.1', 'localhost', '::1', '[::1]')


def is_drive_url(url):
    """True for the Drive proxy's own address: loopback host, path /drive/..."""
    try:
        parts = urlsplit(str(url))
        return parts.scheme in ('http', 'https') and (parts.hostname or '').lower() in [h.strip('[]') for h in LOOPBACK] and parts.path.startswith(DRIVE_PATH)
    except ValueError:
        return False


def parse_range(header, size):
    """(start, end) inclusive from 'bytes=a-b', 'bytes=a-' or 'bytes=-n' for `size` bytes; None for no header, 'unsatisfiable' for a start beyond the end, None for garbage."""
    if not header or not header.startswith('bytes=') or size <= 0:
        return None
    first, _, last = header[6:].split(',')[0].strip().partition('-')
    try:
        if first == '':
            start, end = max(0, size - int(last)), size - 1
        else:
            start = int(first)
            end = min(int(last), size - 1) if last else size - 1
    except ValueError:
        return None
    if start >= size:
        return 'unsatisfiable'
    return (start, end) if start <= end else None


LINES = 4                     # connections to the film's server at once, in all: free servers are asked gently


class Lines(object):
    """At most `most` connections at once. What the TV waits for goes first: a fetch for later gives its line up for it and goes on afterwards from where it stood."""

    def __init__(self, most=LINES):
        self.free, self.waiting, self.leaving = most, [], 0
        self.news = threading.Condition()

    def enter(self, rank):
        """rank: () -> number, the smallest goes first; among equals the one that came first."""
        mine = (rank,)
        with self.news:
            self.waiting.append(mine)
            while self.free < 1 or min(self.waiting, key=lambda other: other[0]()) is not mine:
                self.news.wait(0.5)      # a rank can change while it waits
            self.waiting.remove(mine)
            self.free -= 1
            self.news.notify_all()

    def more(self, count):
        with self.news:
            self.free += count
            self.news.notify_all()

    def leave(self, given_up=False):
        with self.news:
            self.free += 1
            self.leaving -= 1 if given_up else 0
            self.news.notify_all()

    def give_up(self, rank):
        """True when a fetch of this rank has to let one in that matters more; leave(True) then."""
        with self.news:
            if self.free > 0 or sum(1 for other in self.waiting if other[0]() < rank()) <= self.leaving:
                return False
            self.leaving += 1
            return True


class Part(object):
    """One block while it arrives, in segments: first from byte `low` of it to its end, then what lies before. Several requests may follow it. `step`: how long a segment is at most."""

    def __init__(self, low, length, step=0):
        self.low, self.length, self.hurried = low, length, bool(step)
        self.level = 1 if step else 2      # 0: before all others, 1: the TV will ask soon, 2: read ahead
        self.takers = {}      # requests that stand in this block -> the byte they are at
        self.segments = []      # [first byte, last byte, what has come], in the order in which they are fetched
        for first, end in ((low, length), (0, low)):
            while first < end:
                last = min(first + step, end) if step and first >= low else end      # what lies before is in no hurry: one piece
                self.segments.append((first, last - 1, bytearray()))
                first = last
        self.begun = False      # every segment from `low` on is being fetched or done: the next blocks may have the line
        self.over, self.error = False, None
        self.news = threading.Condition()

    def rank(self, segment):
        """How much this segment matters now: a request that stands in it or before it goes first, and only as long as that request is there."""
        if any(at <= segment[1] for at in list(self.takers.values())):
            return 0
        return self.level if segment[0] >= self.low else 2

    def add(self, store, chunk):
        with self.news:
            store += chunk
            self.news.notify_all()

    def finish(self, error=None):
        with self.news:
            self.begun = self.over = True
            self.error = error
            self.news.notify_all()

    def whole(self):
        return b''.join(bytes(store) for _, _, store in sorted(self.segments, key=lambda segment: segment[0]))

    def take(self, at, end):
        """The bytes from `at` on that are there (at most PIECE, none past `end`), waiting for the first of them. b'' when the block's fetch ended without them."""
        first, _, store = next(segment for segment in self.segments if segment[0] <= at <= segment[1])
        with self.news:
            while len(store) <= at - first:
                if self.over:
                    return b''
                if not self.news.wait(SILENT):
                    raise OSError('no bytes for %d s' % SILENT)
            return bytes(store[at - first:min(at - first + PIECE, end - first + 1)])


class BlockCache(object):
    """Blocks of the file by number; the head and the tail are pinned. `fetch(start, end)` returns the bytes of that inclusive range; `stream(start, end)`, when given, yields them as
    they arrive and is used instead."""

    def __init__(self, fetch, size, block=BLOCK, pin=PIN, loose=LOOSE_BLOCKS, stream=None):
        self.fetch, self.size, self.block, self.loose, self.stream = fetch, size, block, loose, stream
        self.parts = {}    # block number -> Part of the fetch in progress (only with stream)
        self.step, self.lines, self.closed = STEP, Lines(), False
        self.early = False      # True while no TV is picked yet: only what every TV asks for first
        self.alone = True      # the film's first segment comes by itself
        self.count = (size + block - 1) // block
        pinned = max(1, pin // block)
        self.pinned = set(range(min(pinned, self.count))) | set(range(max(0, self.count - pinned), self.count))
        self.fixed, self.recent = {}, OrderedDict()
        self.lock = threading.Lock()
        self.flying = {}   # block number -> Event of the fetch in progress, so Drive is read once
        self.hits = self.misses = 0

    def _get(self, number):
        with self.lock:
            data = self.fixed.get(number)
            if data is None:
                data = self.recent.get(number)
                if data is not None:
                    self.recent.move_to_end(number)
        return data

    def block_bytes(self, number, low=0):
        """The block's bytes. Each block is read from the source once: a request for a block
        that is already being read waits for that read; after a failed read one waiter retries."""
        while True:
            with self.lock:
                data = self.fixed.get(number)
                if data is None:
                    data = self.recent.get(number)
                    if data is not None:
                        self.recent.move_to_end(number)
                if data is not None:
                    self.hits += 1
                    return data
                waiting = self.flying.get(number)
                if waiting is None:
                    mine = self._claim(number, low, number == 0 or number >= self.count - INDEX)
            if waiting is None:
                break
            if not waiting.wait(120):
                raise OSError('block %d: the read in progress did not finish' % number)
        return self._fly(number, mine)

    def _claim(self, number, low, hurry):
        """This block is being read from now on (with the lock held). hurry: several connections for it."""
        mine = self.flying[number] = threading.Event()
        if self.stream:
            self.parts[number] = Part(low, min(self.block, self.size - number * self.block), self.step if hurry else 0)
        return mine

    def _fly(self, number, mine):
        part, error = self.parts.get(number), None
        try:
            return self._load(number, part)
        except Exception as caught:
            error = caught
            raise
        finally:
            with self.lock:
                if self.flying.get(number) is mine:
                    del self.flying[number]
                    self.parts.pop(number, None)
            mine.set()
            if part is not None:
                part.finish(error)

    def _load(self, number, part=None):
        with self.lock:
            self.misses += 1
        start = number * self.block
        if part is None:
            data = self.fetch(start, min(start + self.block, self.size) - 1)
        else:
            self._segments(number, part)
            data = part.whole()
        with self.lock:
            if number in self.pinned:
                self.fixed[number] = data
            else:
                self.recent[number] = data
                while len(self.recent) > self.loose:
                    self.recent.popitem(last=False)
        return data

    def warm(self):
        """Fill the pinned head and tail, several blocks at a time (run in a thread when the relay starts: the head is what the TV asks for first). With a stream only the first
        block and then the last one: the TV gets what it asks for as it arrives, and other blocks would only take the line away from that."""
        if self.stream:
            end = threading.Thread(target=self._quiet, args=(self.count - 1,), daemon=True)      # beside the beginning, not after it: the TV asks for both at once
            end.start()
            self._quiet(0)
            end.join(SILENT)
            return
        from concurrent.futures import ThreadPoolExecutor

        def one(number):
            try:
                self.block_bytes(number)
            except Exception:
                pass
        with ThreadPoolExecutor(max_workers=WARM_WORKERS) as pool:
            list(pool.map(one, sorted(self.pinned)))

    def read(self, start, end, ahead=True):
        """Yield the bytes of the inclusive range block by block; the next block is fetched while this one is sent."""
        if self.stream:
            for piece in self._flow(start, end, ahead):
                yield piece
            return
        number = start // self.block
        while number * self.block <= end:
            data = self.block_bytes(number)
            for later in range(number + 1, min(number + 1 + AHEAD, self.count)) if ahead else ():
                if self._idle(later):
                    threading.Thread(target=self._quiet, args=(later,), daemon=True).start()
            base = number * self.block
            yield data[max(0, start - base):end - base + 1]
            number += 1

    def _flow(self, start, end, ahead):
        """read() with a stream: the bytes as they arrive."""
        me, places = object(), [None]
        try:
            for piece in self._pieces(start, end, ahead, me, places):
                yield piece
        finally:      # the TV has what it asked for, or gave up: what still comes for it matters no more than the rest
            if places[0] is not None:
                places[0].takers.pop(me, None)

    def _pieces(self, start, end, ahead, me, places):
        at, tries, told = start, 0, None
        while at <= end:
            number = at // self.block
            base = number * self.block
            last = min(end, base + self.block - 1)
            with self.lock:
                data = self.fixed.get(number) or self.recent.get(number)
                if data is not None:
                    self.hits += 1
                    if number in self.recent:
                        self.recent.move_to_end(number)
                    piece = data[at - base:min(at - base + PIECE, last - base + 1)]
                else:
                    part = self.parts.get(number)
                    if part is None:
                        mine = self._claim(number, at - base, True)
                        part = self.parts[number]
                        threading.Thread(target=self._quiet_fly, args=(number, mine), daemon=True).start()
            if ahead and told != number and (data is not None or part.begun):      # the block the TV waits for has the line first
                told = number
                for later in range(number + 1, min(number + 1 + AHEAD, self.count)):
                    if self._idle(later):
                        threading.Thread(target=self._quiet, args=(later,), daemon=True).start()
            if data is None:
                if part is not places[0]:
                    if places[0] is not None:
                        places[0].takers.pop(me, None)
                    places[0] = part
                part.takers[me] = at - base
                piece = part.take(at - base, last - base)
                if not piece:
                    if part.error is not None:      # it goes on from this byte with a new fetch, twice at most without anything coming
                        tries += 1
                        if tries > 2:
                            raise OSError('the source failed: %s' % type(part.error).__name__)
                    continue
            tries = 0
            yield piece
            at += len(piece)

    def _segments(self, number, part):
        """Fetch the part's segments in their order, HANDS at a time when it is hurried."""
        start, lock, wrong = number * self.block, threading.Lock(), []
        left, before = [s for s in part.segments if s[0] >= part.low], [s for s in part.segments if s[0] < part.low]

        def fetch(segment):
            first, last, store = segment
            rank = lambda: part.rank(segment)
            while True:
                self.lines.enter(rank)
                if self.closed:
                    self.lines.leave()
                    raise OSError('stopped')
                given_up = False
                chunks = self.stream(start + first + len(store), start + last)
                try:
                    for chunk in chunks:
                        part.add(store, chunk)
                        if self.closed:
                            raise OSError('stopped')
                        if len(store) <= last - first and self.lines.give_up(rank):
                            given_up = True
                            break
                finally:
                    chunks.close()
                    self.lines.leave(given_up)
                if not given_up:
                    break
            if len(store) != last - first + 1:
                raise OSError('the source ended too early')

        def hand():
            while True:
                with lock:
                    if wrong or not left:
                        return
                    segment = left.pop(0)
                    part.begun = not left
                try:
                    fetch(segment)
                except Exception as error:   # noqa: BLE001
                    wrong.append(error)
        if number == 0 and part.hurried and part.low == 0 and self.alone:
            segment = left.pop(0)
            part.begun = not left
            fetch(segment)
        others = [threading.Thread(target=hand, daemon=True) for _ in range(min(HANDS, len(left)) - 1 if part.hurried else 0)]
        for thread in others:
            thread.start()
        hand()
        for thread in others:
            while thread.is_alive():
                thread.join(1)
        while before and self.early and not self.closed:
            time.sleep(0.1)
        for segment in before:      # nobody waits for these: one connection
            if not wrong:
                fetch(segment)
        if wrong:
            raise wrong[0]

    def soon(self, at):
        """Fetch what lies from byte `at` to the end of the file, INDEX blocks at the most, for a TV that will ask for it."""
        first = at // self.block
        for number in range(first, min(first + INDEX, self.count)):
            with self.lock:
                if number in self.fixed or number in self.recent or number in self.flying:
                    continue
                mine = self._claim(number, at - number * self.block if number == first else 0, True)
                self.parts[number].level = 0      # before the rest of the film's beginning: no TV plays without the index
            threading.Thread(target=self._quiet_fly, args=(number, mine), daemon=True).start()

    def _quiet_fly(self, number, mine):
        try:
            self._fly(number, mine)
        except Exception:
            pass

    def _idle(self, number):
        """True when the block is neither cached nor being read (so a read-ahead thread is worth starting)."""
        with self.lock:
            return number not in self.fixed and number not in self.recent and number not in self.flying

    def _quiet(self, number):
        try:
            self.block_bytes(number)
        except Exception:
            pass


def _connection(parts, timeout):
    """A connection to the host of `parts` (the app's own loopback servers, or a web link's host over https)."""
    host = parts.hostname or '127.0.0.1'
    if parts.scheme == 'https':
        return http.client.HTTPSConnection(host, parts.port or 443, timeout=timeout)
    return http.client.HTTPConnection(host, parts.port or 80, timeout=timeout)


def upstream_fetcher(url):
    parts = urlsplit(url)
    path = parts.path + ('?' + parts.query if parts.query else '')

    def fetch(start, end):
        connection = _connection(parts, 60)
        try:
            connection.request('GET', path, headers={'Range': 'bytes=%d-%d' % (start, end), 'User-Agent': 'KodiReimagined'})
            reply = connection.getresponse()
            if reply.status not in (200, 206):
                raise IOError('upstream %s' % reply.status)
            data = reply.read()
            if reply.status == 200:   # an upstream that ignores Range
                data = data[start:end + 1]
            return data
        finally:
            connection.close()
    return fetch


PATIENT = 5                   # seconds of "loading" after which the bytes decide whether the film runs


class TakenClock(object):
    """Where the film is when the TV says "loading" and nothing more while it plays (2026-12-31: a Roku said "playing", 0.8 s later "loading", and then took 1088 MB in 31 minutes; the page
    stood at 0:00 and the place was lost). The film runs on with the clock, but never further than the bytes the TV has taken reach at the film's average need: a TV that really waits for
    the source stands still here too. A position the TV names itself always counts instead."""

    def __init__(self):
        self.position = self.now = None      # the last answer's position and when it came
        self.taken, self.extra, self.stock, self.waiting, self.runs = 0, 0.0, 0.0, 0.0, False

    def second(self, position, state, now, stats):
        """The second to show for the TV's own (counted) `position`; `runs` says whether the bytes show that it plays although it says "loading"."""
        need, taken = (stats or {}).get('need'), (stats or {}).get('bytes', 0)
        if position is None or not need:
            if self.position is not None:      # sent again: what the TV took before does not count for the new start
                self.taken = taken
            self.position, self.extra, self.stock, self.waiting, self.runs = None, 0.0, 0.0, 0.0, False
            return position
        got, self.taken = (taken - self.taken) / float(need), taken
        passed = now - self.now if self.position is not None else 0.0
        moved = position - self.position if self.position is not None else 0.0
        if moved < -1 or moved > passed + 2:      # the TV named another place
            self.extra = self.stock = self.waiting = moved = 0.0
        self.position, self.now = position, now
        self.stock = max(0.0, self.stock + got - max(0.0, moved))      # seconds of film the TV has taken and not played yet
        if state != 'loading':
            self.waiting, self.runs = 0.0, False
        else:
            self.waiting += max(0.0, passed - max(0.0, moved))
            if self.runs or self.waiting >= PATIENT:
                step = min(self.waiting, self.stock)
                self.extra += step
                self.stock -= step
                self.waiting, self.runs = 0.0, self.runs or step > 0
        return position + self.extra


class Meter(object):
    """What the source gives while it is asked (several fetches at once count together)."""

    def __init__(self, clock=time.monotonic):
        self.clock, self.lock = clock, threading.Lock()
        self.open = self.bytes = 0
        self.busy = self.since = 0.0

    def watch(self, stream):
        """The same stream, counted."""
        def counted(start, end):
            with self.lock:
                if not self.open:
                    self.since = self.clock()
                self.open += 1
            try:
                for chunk in stream(start, end):
                    with self.lock:
                        self.bytes += len(chunk)
                    yield chunk
            finally:
                with self.lock:
                    self.open -= 1
                    if not self.open:
                        self.busy += self.clock() - self.since
        return counted

    def take(self):
        """(bytes, seconds in which the source was asked) since the last call."""
        with self.lock:
            now = self.clock()
            if self.open:
                self.busy += now - self.since
                self.since = now
            out = self.bytes, self.busy
            self.bytes, self.busy = 0, 0.0
        return out


def minute_line(got, busy, taken, seconds, need):
    """One log line: what the TV took, what the source gave while it was asked, and what the film needs on average."""
    megabyte = 1048576.0
    text = 'relay: %d s: the TV took %.1f MB; the source gave %.1f MB' % (seconds, taken / megabyte, got / megabyte)
    if busy >= 1:
        text += ', %.2f MB per second while asked' % (got / megabyte / busy)
    return text + ('; the film needs %.2f' % (need / megabyte) if need else '')


def upstream_streamer(url):
    """The same range, handed out as it arrives."""
    parts = urlsplit(url)
    path = parts.path + ('?' + parts.query if parts.query else '')

    def stream(start, end):
        connection = _connection(parts, 60)
        try:
            connection.request('GET', path, headers={'Range': 'bytes=%d-%d' % (start, end), 'User-Agent': 'KodiReimagined'})
            reply = connection.getresponse()
            if reply.status not in (200, 206):
                raise IOError('upstream %s' % reply.status)
            skip, left = start if reply.status == 200 else 0, end - start + 1      # 200: an upstream that ignores Range
            while left > 0:
                chunk = reply.read1(PIECE)
                if not chunk:
                    return
                if skip:
                    gone = min(skip, len(chunk))
                    skip -= gone
                    chunk = chunk[gone:]
                chunk = chunk[:left]
                if chunk:
                    left -= len(chunk)
                    yield chunk
        finally:
            connection.close()
    return stream


def line_cost():
    """What Windows says about the price of this PC's connection (NLM_CONNECTION_COST of INetworkCostManager), None when it cannot be asked."""
    try:
        import ctypes
        import uuid
        ole = ctypes.OleDLL('ole32')
        ours = ctypes.WinDLL('ole32').CoInitializeEx(None, 0) in (0, 1)      # another mode on this thread is fine too, then it is not ours to end
        try:
            made = lambda text: (ctypes.c_ubyte * 16)(*uuid.UUID(text).bytes_le)
            manager = ctypes.c_void_p()
            ole.CoCreateInstance(made('DCB00C01-570F-4A9B-8D69-199FDBA5723B'), None, 23, made('DCB00008-570F-4A9B-8D69-199FDBA5723B'), ctypes.byref(manager))
            table = ctypes.cast(ctypes.cast(manager, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
            cost = ctypes.c_ulong()
            try:
                ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong), ctypes.c_void_p)(table[3])(manager, ctypes.byref(cost), None)
            finally:
                ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(manager)
            return cost.value
        finally:
            if ours:
                ctypes.WinDLL('ole32').CoUninitialize()
    except Exception:   # noqa: BLE001
        return None


def line_free(cost=line_cost):
    """True only when Windows says that the connection has no limit and no price: never on a metered line, a phone's hotspot marked so, while roaming, or when nobody knows."""
    said = cost()
    return bool(said) and said & 1 == 1 and not said & (2 | 4 | 0x10000 | 0x40000)      # 1 unrestricted; 2 fixed, 4 variable, over the data limit, roaming


def upstream_head(url, timeout=30):
    """(size, content type) of the file behind the proxy or web link, or (None, None)."""
    parts = urlsplit(url)
    path = parts.path + ('?' + parts.query if parts.query else '')
    connection = _connection(parts, timeout)
    try:
        connection.request('GET', path, headers={'Range': 'bytes=0-0', 'User-Agent': 'KodiReimagined'})
        reply = connection.getresponse()
        reply.read()
        kind = reply.getheader('Content-Type') or 'video/mp4'
        total = (reply.getheader('Content-Range') or '').rpartition('/')[2]
        if reply.status == 206 and total.isdigit():
            return int(total), kind
        if reply.status == 200 and (reply.getheader('Content-Length') or '').isdigit():
            return int(reply.getheader('Content-Length')), kind
    except (OSError, http.client.HTTPException):
        pass
    finally:
        connection.close()
    return None, None


def index_at(head, size):
    """Where an MP4's index lies when it comes after the picture (what the film's first bytes `head` say), else None."""
    at = 0
    while at + 16 <= len(head):
        length, name = int.from_bytes(head[at:at + 4], 'big'), head[at + 4:at + 8]
        if length == 1:
            length = int.from_bytes(head[at + 8:at + 16], 'big')
        if not name.isalnum() or length < 8 or name == b'moov':
            return None
        at += length
        if name == b'mdat':
            return at if at < size else None
    return None


class Relay(object):
    """One relay per play: start() returns the address for the TV (or None), stop() ends it."""

    def __init__(self, target, log=None, address=None, fetch=None, head=None, since=None, length=0):
        self.target, self.log, self.length = target, log or (lambda text: None), length      # length: the film's seconds, for the log's measuring only
        self.meter, self.ended, self.need = Meter(), threading.Event(), 0
        self.began = time.monotonic()
        self.since = since or (lambda: time.monotonic() - self.began)   # seconds since Play on TV was pressed (the page passes its clock), else since the relay started
        self.served = self.errors = self.last_start = 0
        self.address, self.fetch, self.head = address, fetch, head
        self.token = secrets.token_urlsafe(18)
        self.server = self.cache = None
        self.requests = 0
        self.free = line_free
        self.first = False
        self.opening, self.early = threading.Lock(), False
        self.deciding, self.serving = threading.Lock(), False      # whether the early start still goes, or a TV was picked: looked at and set in one piece, the two cross otherwise

    def open(self):
        """The film's size, type and cache, asked for once; None when the server does not say."""
        with self.opening:
            if self.cache is None:
                size, self.kind = (self.head or upstream_head)(self.target)
                if not size:
                    return None
                self.cache = BlockCache(self.fetch or upstream_fetcher(self.target), size, stream=None if self.fetch else self.meter.watch(upstream_streamer(self.target)))
            return self.cache

    def prepare(self):
        """While the person still picks a TV: what every TV asks for first, the film's beginning and its index (16 MB at the most), over one connection less than
        later, because this PC still plays the film from the same server. Without it the TV waited 12 s for a web film's picture (2026-12-31)."""
        try:
            if not self.free():
                self.log('relay: a metered line (or Windows does not say): nothing is fetched before a TV is picked')
                return
            cache = self.open()
            if cache is None or not cache.stream or self.ended.is_set():
                return
            with self.deciding:
                if self.serving:
                    return
                self.early = cache.early = True
                cache.lines.more(-1)
            began = time.monotonic()
            at = index_at(b''.join(cache.stream(0, 4095)), cache.size)
            if at is not None and cache.size - at <= cache.block:      # with the first block 16 MB at the most, for a TV that may never be picked
                cache.soon(at)
            cache.alone = False      # the index has its lines already
            cache._quiet(0)
            if not cache.closed:
                self.log('relay: the film\'s beginning is here after %.1f s%s' % (time.monotonic() - began, ', its index has %.1f MB' % ((cache.size - at) / 1048576.0) if at is not None else ''))
        except Exception as error:      # noqa: BLE001  the TV gets it later then
            self.log('relay: nothing prepared (%s)' % type(error).__name__)

    def start(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        cache = self.open()
        if cache is None:
            self.log('relay: the proxy did not say how big the file is')
            return None
        with self.deciding:
            self.serving = True
            if self.early:
                self.early = cache.early = False
                cache.lines.more(1)
        size, kind, relay = cache.size, self.kind, self
        wanted = '/%s/video.mp4' % self.token

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def serve(self, send_body):
                relay.requests += 1
                number = relay.requests
                if not hmac.compare_digest(self.path.encode('utf-8', 'replace'), wanted.encode('utf-8')):
                    self.send_error(404)
                    return
                span = parse_range(self.headers.get('Range'), size)
                if span == 'unsatisfiable':
                    self.send_response(416)
                    self.send_header('Content-Range', 'bytes */%d' % size)
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                start, end = span if span else (0, size - 1)
                self.send_response(206 if span else 200)
                self.send_header('Content-Type', kind)
                self.send_header('Accept-Ranges', 'bytes')
                self.send_header('Content-Length', str(end - start + 1))
                if span:
                    self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, size))
                self.end_headers()
                if send_body:
                    began, sent, first = time.monotonic(), 0, None
                    relay.last_start = start
                    if number == 1:
                        relay.log('timeline +%.1f s: relay: first request' % relay.since())
                    relay.log('relay: request %d start: bytes %d-%d' % (number, start, end))
                    try:
                        for chunk in cache.read(start, end):
                            if first is None:
                                first = time.monotonic() - began
                                if not relay.first:
                                    relay.first = True
                                    relay.log('timeline +%.1f s: relay: first bytes' % relay.since())
                            self.wfile.write(chunk)
                            sent += len(chunk)
                            relay.served += len(chunk)
                    except (ConnectionError, OSError):
                        relay.errors += 1
                        relay.log('relay: request %d reset after %.1f MB in %.1f s' % (number, sent / 1048576.0, time.monotonic() - began))
                        raise
                    relay.log('relay: request %d finished: %.1f MB, first byte %.1f s, total %.1f s' % (number, sent / 1048576.0, first or 0.0, time.monotonic() - began))

            def guarded(self, send_body):
                try:
                    self.serve(send_body)
                except (ConnectionError, OSError):   # the TV abandons requests while it scans the file
                    self.close_connection = True
                except Exception as error:
                    relay.errors += 1
                    relay.log('relay: request failed (%s)' % type(error).__name__)
                    self.close_connection = True

            def do_GET(self):
                self.guarded(True)

            def do_HEAD(self):
                self.guarded(False)

        if self.address is None:
            from airplay_spike import local_address
            self.address = local_address()
        self.server = ThreadingHTTPServer(('0.0.0.0', 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, name='kodi-windows-airplay-relay', daemon=True).start()
        threading.Thread(target=cache.warm, name='kodi-windows-airplay-relay-warm', daemon=True).start()
        self.need = size / float(self.length) if self.length else 0
        threading.Thread(target=self.measure, args=(self.need,), name='kodi-windows-airplay-relay-measure', daemon=True).start()
        self.log('timeline +%.1f s: relay up, a %d MB file' % (self.since(), size // (1024 * 1024)))
        return 'http://%s:%d/%s/video.mp4' % (self.address, self.server.server_address[1], self.token)

    def measure(self, need):
        """Once a minute what the TV took and what the source gave: a TV that plays from its own buffer says nothing by itself, and a slow source shows here."""
        served, began = self.served, time.monotonic()
        while not self.ended.wait(MINUTE):
            now, total = time.monotonic(), self.served
            got, busy = self.meter.take()
            self.log(minute_line(got, busy, total - served, now - began, need))
            served, began = total, now

    def stats(self):
        """Counts for the heartbeat line: bytes served, requests, where the last request started, errors (resets and failures); for TakenClock the film's bytes per second (0: unknown)
        and its seconds."""
        return {'bytes': self.served, 'requests': self.requests, 'last': self.last_start, 'errors': self.errors, 'need': self.need, 'length': self.length}

    def stop(self):
        self.ended.set()
        if self.cache is not None:
            self.cache.closed = True      # nothing more is asked from the film's server
        server, self.server = self.server, None
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
            self.log('relay: stopped after %d requests' % self.requests)
