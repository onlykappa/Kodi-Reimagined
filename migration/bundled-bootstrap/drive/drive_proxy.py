"""Roadmap 1A.1: Drive copies stream through a lean local proxy in the app's own service instead of the Google Drive
add-on's (owner log 396d5d67: the add-on's proxy took 4.8-6.2 s to open a prepared movie and 4.2 s per seek; it runs
its account set-up and metadata calls on every request, and every seek is a new request).

Kodi plays http://127.0.0.1:<port>/drive/<file id>/<name>. Each request goes straight to Drive's media download
(https://www.googleapis.com/drive/v3/files/<id>?alt=media) with Kodi's Range header, over a kept-alive connection per
thread, and the body is passed on in 256 KB pieces. A 401 gets a fresh token and one retry. HEAD (and Kodi's size
probe) is answered from a 1-byte ranged GET, cached per file. Owner logs show Python reading Drive at up to 35 MB/s,
so the interpreter is not the limit here; the add-on's per-request work was."""
import http.client
import http.server
import collections
import json
import mimetypes
import os
import queue
import re
import socketserver
import threading
import struct
import time
import urllib.parse
import urllib.request

HOST = 'www.googleapis.com'
PIECE = 256 * 1024
TIMEOUT = 30
PROPERTY = 'KodiIOS.DriveProxy'   # Home window property: the port while the proxy runs
CURRENT = []                      # roadmap 3.5: the running server, so the one-minute summary can read its stats
WARM_HEAD = 4 * 1024 * 1024       # roadmap 1A.4: bytes from the start kept ready when a title's page opens
WARM_TAIL = (4 if os.name == 'nt' else 1) * 1024 * 1024   # ... and from the end (an MP4's fragment index sits there; WIN-150: the PC reads the whole mfra)
FRAGMENT_BLOCKS = 1024            # was 256 (WIN-154: the first 256 cover only the start of a long film, the far stretch stayed uncached)             # WIN-150 (Windows): most blocks the fragment map prefetches for one file
FRAGMENT_THREADS = 16             # ... read this many at once
WARM_FILES = 2                    # at most this many titles are kept warm (about 10 MB)
WARM_MAX_AGE = 600                # seconds a warmed title stays usable
SPARE_MAX_AGE = 45                # seconds a pre-opened connection is trusted (Drive closes idle ones)
HOLD_MAX = 10                     # roadmap 1G.3: longest one wait is (below Kodi's 20 s low-speed limit), seconds
READ_AHEAD = 96                  # pieces (24 MB) the proxy reads ahead of Kodi after a seek (roadmap 1A.5 had 4 MB; build 615's log: seeks landed 0.6-3.5 s later and
                                 # then stuttered, every request being a new Drive read at 0.3-0.7 s to the first byte)
BLOCK = 1024 * 1024              # the memory cache's block
BLOCK_CAP = 96                   # blocks kept (96 MB); memory only: the Drive index design keeps no movie payload on disk


def media_path(file_id):
    return '/drive/v3/files/%s?alt=media&supportsAllDrives=true' % urllib.parse.quote(file_id, safe='')


def parse_path(path):
    """file id from '/drive/<id>/<name>', or ''."""
    parts = urllib.parse.urlsplit(path).path.split('/')
    return urllib.parse.unquote(parts[2]) if len(parts) >= 3 and parts[1] == 'drive' and parts[2] else ''


def url(port, file_id, name):
    return 'http://127.0.0.1:%d/drive/%s/%s' % (int(port), urllib.parse.quote(file_id, safe=''), urllib.parse.quote(name or 'video'))


def fragment_offsets(tail, tail_start, total):
    """WIN-150: byte offsets of every moof in a fragmented MP4, from the mfra box at the end of the file (mfro in the last 16 bytes, tfra entries
    inside). `tail` is the file's last bytes starting at tail_start. [] when the file has no mfra or it is not all inside the tail."""
    try:
        if len(tail) < 16 or tail[-12:-8] != b'mfro':
            return []
        mfra = struct.unpack('>I', tail[-4:])[0]
        begin = len(tail) - mfra
        if mfra < 16 or begin < 0 or tail[begin + 4:begin + 8] != b'mfra':
            return []
        offsets, pos = set(), begin + 8
        while pos + 8 <= len(tail) - 16:
            size, kind = struct.unpack('>I4s', tail[pos:pos + 8])
            if size < 8:
                break
            if kind == b'tfra':
                version = tail[pos + 8]
                lengths = struct.unpack('>I', tail[pos + 16:pos + 20])[0]
                traf, trun, sample = ((lengths >> 4) & 3) + 1, ((lengths >> 2) & 3) + 1, (lengths & 3) + 1
                count = struct.unpack('>I', tail[pos + 20:pos + 24])[0]
                width = 8 if version == 1 else 4
                step = width * 2 + traf + trun + sample
                at = pos + 24
                for _ in range(count):
                    if at + step > pos + size:
                        break
                    offsets.add(int.from_bytes(tail[at + width:at + width * 2], 'big'))
                    at += step
            pos += size
        return sorted(o for o in offsets if 0 <= o < total)
    except Exception:
        return []


class Warm(object):
    """Roadmap 1A.4: the first and last megabytes of the title whose page is open, read from Drive before Play is tapped,
    so Kodi's first requests (start of the file, the index at its end) are answered locally."""

    def __init__(self, clock=time.time):
        self.clock = clock
        self.lock = threading.Lock()
        self.files = collections.OrderedDict()   # file id -> {'size', 'type', 'at', 'chunks': [(start, bytes)]}
        self.running = set()
        self.blocks = None   # WIN-150: where the fragment map's blocks go (the proxy sets it on Windows)

    def get(self, file_id):
        with self.lock:
            entry = self.files.get(file_id)
            if entry and self.clock() - entry['at'] > WARM_MAX_AGE:
                del self.files[file_id]
                entry = None
            return entry

    def start(self, upstream, sizes, file_id):
        """Begin warming file_id in the background; 'cached', 'running' or 'started'."""
        with self.lock:
            if file_id in self.running:
                return 'running'
            entry = self.files.get(file_id)
            if entry and self.clock() - entry['at'] <= WARM_MAX_AGE:
                return 'cached'
            self.running.add(file_id)
        threading.Thread(target=self._fill, args=(upstream, sizes, file_id), daemon=True).start()
        return 'started'

    def _read(self, upstream, file_id, rng):
        resp = upstream.get(file_id, rng)
        try:
            if resp.status != 206:
                return None, None
            match = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)', resp.getheader('Content-Range') or '')
            if not match:
                return None, None
            first, last, total = (int(v) for v in match.groups())
            data = resp.read(last - first + 1)
            return (first, data, total, resp.getheader('Content-Type') or '') if len(data) == last - first + 1 else (None, None)
        finally:
            resp.close()

    def _fragments(self, upstream, file_id, total, tail_start, tail):
        """WIN-150: Kodi opens a fragmented MP4 by hopping moof to moof (0.2 MB reads, never a whole block, so nothing was cached). Read the block at
        every moof offset in parallel into the disk cache so those hops are answered locally."""
        began = time.monotonic()
        wanted = []
        for offset in fragment_offsets(tail, tail_start, total):
            for index in {offset // BLOCK, (offset + 262143) // BLOCK}:
                if index * BLOCK < total and index not in wanted and not self.blocks.has(file_id, total, index):
                    wanted.append(index)
        left_out = max(0, len(wanted) - FRAGMENT_BLOCKS)
        wanted = wanted[:FRAGMENT_BLOCKS]
        if not wanted:
            return
        todo = collections.deque(wanted)

        def work():
            try:
                while True:
                    try:
                        index = todo.popleft()
                    except IndexError:
                        return
                    first = index * BLOCK
                    last = min(total, first + BLOCK) - 1
                    resp = upstream.get(file_id, 'bytes=%d-%d' % (first, last))
                    try:
                        data = resp.read() if resp.status == 206 else b''
                    finally:
                        resp.close()
                    if len(data) == last - first + 1:
                        self.blocks.put(file_id, total, index, data)
                    while self.blocks.queue.qsize() > 96:   # the disk writer's queue is 128 deep: do not overflow it
                        time.sleep(0.05)
            except Exception:
                pass
            finally:
                upstream.drop()
        workers = [threading.Thread(target=work, daemon=True) for _ in range(FRAGMENT_THREADS)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
        upstream.log('Kodi iOS Drive fragment map: %d fragments, prefetch took %.1f s%s' % (len(wanted), time.monotonic() - began,
                     ' (%d more left out, last offset read %d MB)' % (left_out, max(wanted) * BLOCK >> 20) if left_out else ''))

    def _fill(self, upstream, sizes, file_id):
        try:
            head = self._read(upstream, file_id, 'bytes=0-%d' % (WARM_HEAD - 1))
            if not head or head[0] is None:
                return
            _, data, total, ctype = head
            chunks, mfra = [(0, data)], None
            sizes.setdefault(file_id, (total, ctype))
            if total > len(data):
                tail_start = max(len(data), total - WARM_TAIL)
                tail = self._read(upstream, file_id, 'bytes=%d-%d' % (tail_start, total - 1))
                if tail and tail[0] is not None:
                    chunks.append((tail[0], tail[1]))
                    mfra = (tail[0], tail[1])
            with self.lock:
                self.files[file_id] = {'size': total, 'type': ctype, 'at': self.clock(), 'chunks': chunks}
                self.files.move_to_end(file_id)
                while len(self.files) > WARM_FILES:
                    self.files.popitem(last=False)
            if mfra and os.name == 'nt' and getattr(self.blocks, 'queue', None) is not None:   # after the entry is usable: the map takes a while
                self._fragments(upstream, file_id, total, mfra[0], mfra[1])
        except Exception:
            pass
        finally:
            upstream.drop()
            with self.lock:
                self.running.discard(file_id)


class Stats(object):
    """Roadmap 3.5: what the proxy did since the last summary (read by the service once a minute)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.requests = 0
            self.warm_hits = 0
            self.seeks = []        # seconds from a ranged request that does not start at 0 to its first byte

    def add(self, seek=None, warm=False):
        with self.lock:
            self.requests += 1
            self.warm_hits += 1 if warm else 0
            if seek is not None:
                self.seeks.append(seek)

    def take(self):
        with self.lock:
            out = {'requests': self.requests, 'warm_hits': self.warm_hits, 'seeks': list(self.seeks)}
        self.reset()
        return out


class Blocks(object):
    """The last BLOCK_CAP blocks of movie that went through the proxy, kept in memory only. A seek back to what was just played, or a
    request that starts inside it, is answered without a Drive round trip. Each block is whole and aligned; the cache is keyed by the
    file and its size, so a replaced file (a new size) never serves an old block."""

    def __init__(self, cap=None):
        self.cap = cap or BLOCK_CAP
        self.lock = threading.Lock()
        self.data = collections.OrderedDict()   # (file_id, size, index) -> bytes, least recently used first
        self.size = {}                          # file_id -> the size those blocks belong to

    def put(self, file_id, size, index, block):
        with self.lock:
            if self.size.get(file_id) != size:
                for key in [k for k in self.data if k[0] == file_id]:
                    del self.data[key]
                self.size[file_id] = size
            self.data[(file_id, size, index)] = block
            self.data.move_to_end((file_id, size, index))
            while len(self.data) > self.cap:
                self.data.popitem(last=False)

    def get(self, file_id, size, index):
        with self.lock:
            block = self.data.get((file_id, size, index))
            if block is not None:
                self.data.move_to_end((file_id, size, index))
            return block

    def known_size(self, file_id):
        with self.lock:
            return self.size.get(file_id)


class Tee(object):
    """Collects the pieces of one upstream response into whole aligned blocks for Blocks (a start inside a block waits for the next boundary)."""

    def __init__(self, blocks, file_id, size, start):
        self.blocks, self.file_id, self.size, self.pos, self.buf = blocks, file_id, size, start, bytearray()
        self.generation = getattr(blocks, 'generation', None)

    def _put(self, index, data):
        if self.generation is None:
            self.blocks.put(self.file_id, self.size, index, data)
        else:
            self.blocks.put(self.file_id, self.size, index, data, generation=self.generation)

    def feed(self, piece):
        if not self.blocks or not piece:
            return
        if not self.buf and self.pos % BLOCK:   # not at a boundary yet: skip to the next one
            skip = min(len(piece), BLOCK - self.pos % BLOCK)
            self.pos += skip
            piece = piece[skip:]
        self.buf += piece
        self.pos += len(piece)
        while len(self.buf) >= BLOCK:
            index = (self.pos - len(self.buf)) // BLOCK
            self._put(index, bytes(self.buf[:BLOCK]))
            del self.buf[:BLOCK]
        if self.pos >= self.size and self.buf and (self.pos - len(self.buf)) % BLOCK == 0:
            self._put((self.pos - len(self.buf)) // BLOCK, bytes(self.buf))   # the file's short last block
            self.buf = bytearray()


class ReadStats(object):
    """ISSUE-491: one line a minute about the reads to Drive (AirPlay's and Kodi's source reads share them): how many, how many needed a second try and why, how long
    the first byte took (median, 90th percentile, slowest), so a late segment can be set against the line it was read over. No ids, no addresses."""
    EVERY = 60.0

    def __init__(self):
        self.lock = threading.Lock()
        self.since = None
        self.headers = []
        self.retries = {}
        self.statuses = {}

    def add(self, status, attempt, headers_ms, now):
        with self.lock:
            if self.since is None:
                self.since = now
            self.headers.append(headers_ms)
            self.statuses[status] = self.statuses.get(status, 0) + 1
            del self.headers[:-5000]

    def retried(self, reason, now):
        with self.lock:
            if self.since is None:
                self.since = now
            self.retries[reason] = self.retries.get(reason, 0) + 1

    def line(self, now):
        """The summary text once EVERY seconds have passed (and the counts start again), else None."""
        with self.lock:
            if self.since is None or now - self.since < self.EVERY or not self.headers:
                return None
            ordered = sorted(self.headers)
            text = 'Kodi iOS Drive reads %d s: %d reads, %d second tries (%s), first byte median %d ms, 90th %d ms, slowest %d ms, statuses %s' % (
                int(now - self.since), len(ordered), sum(self.retries.values()),
                ', '.join('%s %d' % kv for kv in sorted(self.retries.items())) or 'none', ordered[len(ordered) // 2],
                ordered[min(len(ordered) - 1, int(len(ordered) * 0.9))], ordered[-1],
                ', '.join('%s %d' % kv for kv in sorted(self.statuses.items())))
            self.since, self.headers, self.retries, self.statuses = now, [], {}, {}
            return text


READS = ReadStats()


class Upstream(object):
    """One kept-alive HTTPS connection per thread to Drive; token(force) gives a bearer token (force: a fresh one)."""

    def __init__(self, token, connect=None, spare=False, log=lambda text: None):
        self.log = log
        self.token = token
        self.connect = connect or (lambda: http.client.HTTPSConnection(HOST, timeout=TIMEOUT))
        self.local = threading.local()
        self.open = set()               # every connection made, so abort_all can cut them (ISSUE-428)
        self.aborted_until = 0.0
        self.keep_spare = spare       # roadmap 1A.5: keep one connected (TLS done) connection ready for the next request
        self.lock = threading.Lock()
        self.spare = None
        self.spare_at = 0.0
        self.preparing = False

    def prepare(self):
        """Open the next connection in the background so a seek's new request skips the TLS handshake."""
        if not self.keep_spare:
            return
        with self.lock:
            if self.spare is not None or self.preparing:
                return
            self.preparing = True

        def run():
            conn = None
            try:
                conn = self.connect()
                if hasattr(conn, 'connect'):
                    conn.connect()
            except Exception:
                conn = None
            with self.lock:
                self.preparing = False
                self.spare, self.spare_at = conn, time.time()
        threading.Thread(target=run, daemon=True).start()

    def _take_spare(self):
        with self.lock:
            conn, self.spare = self.spare, None
            fresh = time.time() - self.spare_at < SPARE_MAX_AGE
        if conn is not None and not fresh:
            try:
                conn.close()
            except Exception:
                pass
            return None
        return conn

    def _conn(self, fresh=False):
        conn = getattr(self.local, 'conn', None)
        if fresh or conn is None:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
            conn = None if fresh else self._take_spare()
            self.local.conn = conn or self.connect()
            conn = self.local.conn
            with self.lock:
                self.open.add(conn)
            self.prepare()
        return conn

    def release(self):
        """End the refusal abort_all started: the old video is closed, so what asks next is the next video (ISSUE-428, build 639 log 9f7b4ab2: the next
        episode's first reads came 0.4 s after the close, inside the 4 s hold, and Kodi got 502 for a file that was fine)."""
        with self.lock:
            self.aborted_until = 0.0

    def abort_all(self, hold=4.0):
        """Cut every upstream connection now and refuse new requests for `hold` seconds (ISSUE-428, owner build 623 log 8c570737: Next Episode waited 40 s for the
        playing Drive video to close, Kodi's cache blocked on reads the proxy could not finish). Readers get an error at once, so Kodi's close does not wait.
        Returns how many connections were cut."""
        with self.lock:
            conns = list(self.open) + ([self.spare] if self.spare is not None else [])
            self.open.clear()
            self.spare = None
            self.aborted_until = time.monotonic() + hold
        cut = 0
        for conn in conns:
            try:
                sock = getattr(conn, 'sock', None)
                if sock is not None:
                    sock.shutdown(2)   # socket.SHUT_RDWR: a blocked read returns at once
                    cut += 1
                conn.close()
            except Exception:
                pass
        return cut

    def drop(self):
        conn = getattr(self.local, 'conn', None)
        if conn is not None:
            conn.close()
            self.local.conn = None

    def get(self, file_id, rng=None):
        return self.request(media_path(file_id),rng)

    def metadata(self,file_id):
        """Fresh small Drive identity, on a separate bounded connection so a live movie read is untouched."""
        def connect():
            conn=self.connect();conn.timeout=3;return conn
        channel=Upstream(self.token,connect,log=self.log)
        response=None
        try:
            path='/drive/v3/files/%s?fields=id,size,md5Checksum,version,modifiedTime,mimeType&supportsAllDrives=true'%urllib.parse.quote(file_id,safe='')
            response=channel.request(path,attempts=1)
            if response.status!=200:return None
            raw=response.read(8193)
            return json.loads(raw) if len(raw)<=8192 else None
        except Exception:return None
        finally:
            try:
                if response is not None:response.close()
            except Exception:pass
            try:channel.drop()
            except Exception:pass

    def request(self,path,rng=None,attempts=3):
        """The open upstream response for file_id (status 200/206/...), retrying once on a stale connection or 401."""
        force = False
        for attempt in range(attempts):
            if time.monotonic() < self.aborted_until:
                raise ConnectionAbortedError('upstream aborted')
            began = time.monotonic()
            access = self.token(force)
            authenticated = time.monotonic()
            headers = {'Authorization': 'Bearer ' + access}
            if rng:
                headers['Range'] = rng
            conn = self._conn(fresh=attempt > 0)
            try:
                conn.request('GET', path, headers=headers)
                resp = conn.getresponse()
            except (http.client.HTTPException, OSError) as error:
                READS.retried(type(error).__name__, time.monotonic())
                if attempt == attempts-1:
                    raise
                continue
            if resp.status == 401 and not force and attempt < attempts-1:
                READS.retried('401', time.monotonic())
                resp.read()
                force = access
                continue
            headers_ms = (time.monotonic() - authenticated) * 1000
            self.log('Kodi iOS Drive read: kind=%s status=%d attempt=%d auth_ms=%.0f headers_ms=%.0f' %
                     ('range' if rng else 'metadata', resp.status, attempt + 1,
                      (authenticated - began) * 1000, headers_ms))
            READS.add(resp.status, attempt + 1, headers_ms, time.monotonic())
            summary = READS.line(time.monotonic())
            if summary:
                self.log(summary)
            return resp
        return resp


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    upstream = None
    sizes = {}
    warm = None
    stats = None
    hold = None
    indices = None
    blocks = None
    filler = None

    def log_message(self, *args):
        pass

    def _size(self, file_id):
        if file_id not in self.sizes:
            resp = self.upstream.get(file_id, 'bytes=0-0')
            consumed = False
            try:
                total = re.fullmatch(r'bytes 0-0/([1-9][0-9]*)', resp.getheader('Content-Range') or '')
                if resp.status == 206 and total:
                    # Read at most the requested byte. Never drain a malformed or ignored range response.
                    if len(resp.read(1)) != 1:
                        return None
                    consumed = resp.getheader('Content-Length') == '1'
                    size = int(total.group(1))
                elif resp.status == 200 and (resp.getheader('Content-Length') or '').isdigit():
                    # Drive may ignore Range. The length already tells us the size; close without reading video.
                    size = int(resp.getheader('Content-Length'))
                else:
                    return None
                self.sizes[file_id] = (size, resp.getheader('Content-Type') or '')
            finally:
                resp.close()
                if not consumed:
                    self.upstream.drop()
        return self.sizes[file_id]

    def _type(self, name, given):
        if given and given != 'application/octet-stream':
            return given
        return mimetypes.guess_type(name)[0] or 'video/mp4'

    def _index_meta(self,file_id,**options):
        try:return self.indices.begin(file_id,self.upstream,**options) if self.indices else None
        except Exception:return None  # Optional acceleration must leave the ordinary stream usable.

    def _index_range(self,file_id,rng,meta):
        try:return self.indices.range(file_id,rng,self.upstream,meta) if self.indices else None
        except Exception:return None

    def do_HEAD(self):
        file_id = parse_path(self.path)
        try:
            if self.indices and file_id:
                meta=self._index_meta(file_id,head=True)
                if meta:self.sizes[file_id]=(meta['size'],meta.get('mimeType') or '')
            info = self._size(file_id) if file_id else None
        except Exception:
            self.upstream.drop()
            self.send_error(502)
            return
        if not info:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Length', str(info[0]))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Type', self._type(self.path, info[1]))
        self.end_headers()

    def _stream(self, resp):
        """Pieces of the upstream body, read ahead by a helper thread (roadmap 1A.5) so Drive keeps flowing at line
        speed from a seek's new position while Kodi is busy; the queue holds at most READ_AHEAD pieces."""
        read = getattr(resp, 'read1', None) or resp.read
        pieces = queue.Queue(READ_AHEAD)
        stop = threading.Event()

        def put(item):
            while not stop.is_set():
                try:
                    pieces.put(item, timeout=0.5)
                    return
                except queue.Full:
                    pass

        def produce():
            try:
                while not stop.is_set():
                    piece = read(PIECE)
                    put(piece)
                    if not piece:
                        return
            except AttributeError:   # http.client's response lost its socket when abort_all cut it (build 639 log 9f7b4ab2: 'NoneType' has no attribute 'close' in a request thread)
                put(ConnectionAbortedError('upstream aborted'))
            except Exception as error:
                put(error)
        threading.Thread(target=produce, daemon=True).start()
        try:
            while True:
                piece = pieces.get()
                if isinstance(piece, Exception):
                    raise piece
                if not piece:
                    return
                self._hold()
                yield piece
        finally:
            stop.set()

    def _hold(self):
        """Roadmap 1G.3: while Play on TV is starting, Kodi's own request (its file cache reading ahead of a paused
        video) waits here, so the converter reading the same file through this proxy has the line. Only requests from
        Kodi (user agent 'Kodi/...') wait, never the AirPlay reader (FFmpeg's), and never longer than HOLD_MAX."""
        hold = self.hold
        if not hold or not (self.headers.get('User-Agent') or '').startswith('Kodi/'):
            return
        waited = 0.0
        while waited < HOLD_MAX and hold():
            time.sleep(0.25)
            waited += 0.25

    def _range(self, rng, size):
        match = re.fullmatch(r'bytes=(\d+)-(\d*)', rng or '')
        if not match:
            return None
        first = int(match.group(1))
        last = min(int(match.group(2)), size - 1) if match.group(2) else size - 1
        return (first, last) if first <= last else None

    def _from_warm(self, file_id, rng, started):
        """Answer a ranged request that starts inside the warmed start or end of the file; the rest comes from Drive."""
        entry = self.warm.get(file_id) if self.warm else None
        span = self._range(rng, entry['size']) if entry else None
        if not span:
            return False
        first, last = span
        chunk = next(((start, data) for start, data in entry['chunks'] if start <= first < start + len(data)), None)
        if not chunk:
            return False
        start, data = chunk
        end = min(last, start + len(data) - 1)
        rest = None
        if last > end:
            try:
                rest = self.upstream.get(file_id, 'bytes=%d-%d' % (end + 1, last))
            except Exception:
                return False
            if rest.status != 206:
                rest.read()
                return False
        self.send_response(206)
        self.send_header('Content-Length', str(last - first + 1))
        self.send_header('Content-Range', 'bytes %d-%d/%d' % (first, last, entry['size']))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Type', self._type(self.path, entry['type']))
        self.end_headers()
        if self.stats:
            self.stats.add(seek=(time.time() - started) if first else None, warm=True)
        try:
            self.wfile.write(data[first - start:end - start + 1])
            if rest is not None:
                for piece in self._stream(rest):
                    self.wfile.write(piece)
        except (BrokenPipeError, ConnectionResetError, OSError):
            self.upstream.drop()
            self.close_connection = True
        return True

    def _from_blocks(self, file_id, rng, started):
        """Answer a ranged request from the memory cache: whole blocks from the start of the range, then (if the range goes on) the rest from
        Drive. False when the first byte is not cached (or the file's size is not known), so the ordinary path runs."""
        size = self.blocks.known_size(file_id) if self.blocks else None
        span = self._range(rng, size) if size else None
        if not span:
            return False
        first, last = span
        pieces, pos = [], first
        while pos <= last:
            block = self.blocks.get(file_id, size, pos // BLOCK)
            if block is None:
                break
            part = block[pos - (pos // BLOCK) * BLOCK:][:last - pos + 1]
            pieces.append(part)
            pos += len(part)
        if not pieces:
            return False
        rest, later = None, pos <= last and os.name == 'nt'   # WIN-150: the PC sends the cached part first and asks Drive only if Kodi is still reading
        if pos <= last and not later:
            try:
                rest = self.upstream.get(file_id, 'bytes=%d-%d' % (pos, last))
            except Exception:
                return False
            if rest.status != 206:
                rest.read()
                return False
        if self.filler:
            self.filler.want(file_id, size, first)
        self.send_response(206)
        self.send_header('Content-Length', str(last - first + 1))
        self.send_header('Content-Range', 'bytes %d-%d/%d' % (first, last, size))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Type', self._type(self.path, (self.sizes.get(file_id) or (0, ''))[1]))
        self.end_headers()
        self.upstream.log('Kodi iOS Drive range: start=%d cached=%d%s%s' % (first, pos - first, ' then Drive' if (rest is not None or later) else '',
                          ' asked=%d' % (last - first + 1) if os.name == 'nt' else ''))   # WIN-154: how much Kodi asked for, to see who reads the far stretch
        if self.stats:
            self.stats.add(seek=(time.time() - started) if first else None, warm=True)
        try:
            for part in pieces:
                self.wfile.write(part)
            if later:
                self.wfile.flush()
                if last - pos < 8 * BLOCK and getattr(self.blocks, 'queue', None) is not None:
                    # WIN-153: Kodi hangs up after the 0.2 MB it wants, so the streamed blocks never completed and every reopen asked Drive again (reads of
                    # 'cached=1 MB then Drive' at 0.15 s each). A short rest is read whole, aligned, stored, then the asked part is sent.
                    finish = min(size, (last // BLOCK + 1) * BLOCK) - 1
                    resp = self.upstream.get(file_id, 'bytes=%d-%d' % (pos, finish))
                    try:
                        data = resp.read() if resp.status == 206 else b''
                    finally:
                        resp.close()
                    if len(data) != finish - pos + 1:
                        self.upstream.drop()
                        self.close_connection = True
                        return True
                    for at in range(0, len(data), BLOCK):
                        self.blocks.put(file_id, size, (pos + at) // BLOCK, data[at:at + BLOCK])
                    self.wfile.write(data[:last - pos + 1])
                    return True
                rest = self.upstream.get(file_id, 'bytes=%d-%d' % (pos, last))
                if rest.status != 206:
                    rest.read()
                    rest = None
                    self.close_connection = True
            if rest is not None:
                tee = Tee(self.blocks, file_id, size, pos)
                for piece in self._stream(rest):
                    tee.feed(piece)
                    self.wfile.write(piece)
        except (BrokenPipeError, ConnectionResetError, OSError):
            self.upstream.drop()
            self.close_connection = True
        return True

    def _small_miss(self, file_id, rng, started):
        """WIN-150 (Windows): a small ranged read nothing has cached (Kodi's moof hops, 0.2 MB) is fetched as its whole aligned blocks, stored, and
        the asked part sent, so the next open of the file is warm."""
        match = re.fullmatch(r'bytes=(\d+)-(\d+)', rng)
        if not match or getattr(self.blocks, 'queue', None) is None:
            return False
        first, last = int(match.group(1)), int(match.group(2))
        try:
            info = self._size(file_id)
            if not info or last < first or last - first >= BLOCK:
                return False
            size = info[0]
            last = min(last, size - 1)
            begin, end = first // BLOCK * BLOCK, min(size, (last // BLOCK + 1) * BLOCK) - 1
            resp = self.upstream.get(file_id, 'bytes=%d-%d' % (begin, end))
            try:
                data = resp.read() if resp.status == 206 else b''
            finally:
                resp.close()
            if len(data) != end - begin + 1:
                self.upstream.drop()
                return False
        except Exception:
            return False
        for at in range(0, len(data), BLOCK):
            self.blocks.put(file_id, size, (begin + at) // BLOCK, data[at:at + BLOCK])
        self.send_response(206)
        self.send_header('Content-Length', str(last - first + 1))
        self.send_header('Content-Range', 'bytes %d-%d/%d' % (first, last, size))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Type', self._type(self.path, info[1]))
        self.end_headers()
        self.upstream.log('Kodi iOS Drive range: start=%d cached=0 block' % first)
        try:
            self.wfile.write(data[first - begin:last - begin + 1])
        except (BrokenPipeError, ConnectionResetError, OSError):
            self.close_connection = True
        return True

    def _prefetch_request(self):
        """GET /prefetch/<file id>/<name>: this video may play next (the next episode, a Continue Watching item): keep its start and end on the phone
        past the current video's stop (drive_cache.Filler.prefetch)."""
        split = urllib.parse.urlsplit(self.path)
        parts = split.path.split('/')
        file_id = urllib.parse.unquote(parts[2]) if len(parts) >= 3 else ''
        ok = False
        try:
            if file_id and self.filler:
                info = self._size(file_id)
                first = ()
                at = urllib.parse.parse_qs(split.query).get('at', [''])[0]   # step 3: a resumed copy's share: its fragment is fetched first
                if at and self.indices and info:
                    block = getattr(self.filler, 'block', BLOCK)
                    first = [(offset, max(1, -(-count // block))) for offset, count in self.indices.resume_plan(file_id, at, info[0])]
                ok = bool(info and self.filler.prefetch(file_id, info[0], first=first))
        except Exception:
            ok = False
        self.send_response(202 if ok else 404)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def _cushion_request(self):
        """GET /cushion/<file id>/<name>?at=<byte>: Play on TV is about to start reading this file from about byte `at`. Starts (or moves) the filler there and
        answers with how many bytes in a row are already on the phone from that point, as JSON {"ahead": bytes, "state": "..."}: the app waits for a
        cushion before it tells the TV to start (owner log f93a3233: the TV began after one segment and starved at 40 s). No ids and no links in the state."""
        split = urllib.parse.urlsplit(self.path)
        parts = split.path.split('/')
        file_id = urllib.parse.unquote(parts[2]) if len(parts) >= 3 else ''
        body, code = {'ahead': 0, 'state': 'no cache'}, 404
        try:
            if file_id and self.filler:
                info = self._size(file_id)
                at = urllib.parse.parse_qs(split.query).get('at', ['0'])[0]
                if info:
                    size = info[0]
                    position = max(0, min(size - 1, int(at))) if at.isdigit() else 0
                    if 'probe' not in urllib.parse.parse_qs(split.query):   # probe=1: only the size is wanted (the filler must not start at byte 0 for it)
                        self.filler.want(file_id, size, position)
                    need = urllib.parse.parse_qs(split.query).get('need', [''])[0]
                    body, code = {'ahead': self.filler.ahead_bytes(file_id), 'state': self.filler.state(), 'size': size}, 200
                    if need.isdigit():
                        body['ready'] = self.filler.cushion_ready(file_id, int(need))   # the picture's cushion AND every other followed stretch's (audio)
        except Exception:
            body, code = {'ahead': 0, 'state': 'error'}, 500
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _warm_request(self):
        """GET /warm/<file id>/<name>: the page of this title opened; read its start and end now (roadmap 1A.4)."""
        parts = urllib.parse.urlsplit(self.path).path.split('/')
        file_id = urllib.parse.unquote(parts[2]) if len(parts) >= 3 else ''
        state = self.warm.start(self.upstream, self.sizes, file_id) if (file_id and self.warm) else 'unavailable'
        self.send_response(202 if state != 'unavailable' else 404)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_GET(self):
        started = time.time()
        if self.path.startswith('/cushion/'):
            return self._cushion_request()
        if self.path.startswith('/warm/'):
            self._warm_request()
            return
        if self.path.startswith('/prefetch/'):
            self._prefetch_request()
            return
        if self.path.startswith('/abort'):   # ISSUE-428: the player is about to be stopped: cut what it is waiting on
            if 'release=1' in self.path:   # the old video is closed: the next one's requests are welcome (build 639 log 9f7b4ab2: Next Episode's first reads got 502)
                if self.upstream:
                    self.upstream.release()
                cut = 0
            else:
                cut = self.upstream.abort_all() if self.upstream else 0
            self.send_response(200)
            self.send_header('Content-Length', '0')
            self.send_header('X-Cut', str(cut))
            self.end_headers()
            return
        file_id = parse_path(self.path)
        if not file_id:
            self.send_error(404)
            return
        rng = self.headers.get('Range')
        if rng and self._from_warm(file_id, rng, started):
            return
        if rng and self.blocks and self._from_blocks(file_id, rng, started):
            return
        if os.name == 'nt' and self.warm:
            self.warm.start(self.upstream, self.sizes, file_id)   # WIN-150: the first request of a file also starts its fragment map
            if rng and self._small_miss(file_id, rng, started):
                return
        try:
            if self.indices:
                meta=self._index_meta(file_id,front=not rng or bool(re.match(r'bytes=0-',rng)))
                hit=self._index_range(file_id,rng,meta)
                if hit:
                    start,end,total,data=hit
                    self.send_response(206);self.send_header('Content-Length',str(len(data)))
                    self.send_header('Content-Range','bytes %d-%d/%d'%(start,end,total));self.send_header('Accept-Ranges','bytes')
                    self.send_header('Content-Type',self._type(self.path,(meta or {}).get('mimeType')));self.end_headers()
                    self.wfile.write(data);return
            resp = self.upstream.get(file_id, rng)
        except Exception:
            self.send_error(502)
            return
        if resp.status not in (200, 206):
            resp.read()
            self.send_error(resp.status if resp.status in (404, 416) else 502)
            return
        self.send_response(resp.status)
        for name in ('Content-Length', 'Content-Range'):
            if resp.getheader(name):
                self.send_header(name, resp.getheader(name))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Type', self._type(self.path, resp.getheader('Content-Type')))
        self.end_headers()
        if self.stats:
            begins = re.match(r'bytes=(\d+)-', rng or '')
            self.stats.add(seek=(time.time() - started) if begins and int(begins.group(1)) else None)
        tee = None
        total = re.fullmatch(r'bytes (\d+)-\d+/(\d+)', resp.getheader('Content-Range') or '')
        if self.blocks and total:
            tee = Tee(self.blocks, file_id, int(total.group(2)), int(total.group(1)))
            if self.filler:
                self.filler.want(file_id, int(total.group(2)), int(total.group(1)))
        elif self.blocks and resp.status == 200 and (resp.getheader('Content-Length') or '').isdigit():
            tee = Tee(self.blocks, file_id, int(resp.getheader('Content-Length')), 0)
        begin = (re.match(r'bytes=(\d+)-', rng or '') or [0, 0])[1]
        self.upstream.log('Kodi iOS Drive range: start=%s cached=0' % begin)
        sent, kind, opened = 0, '', time.monotonic()
        try:
            for piece in self._stream(resp):
                if tee:
                    tee.feed(piece)
                if os.name == 'nt' and not sent and str(begin) == '0':
                    kind = container_kind(piece)
                self.wfile.write(piece)
                sent += len(piece)
        except (BrokenPipeError, ConnectionResetError, OSError):
            # Kodi closed the request (a seek): the upstream response is half read, so its connection is not reused.
            self.upstream.drop()
            self.close_connection = True
        if os.name == 'nt':   # PC #139: 69 hops to open one film; what each hop read, and what the file is, says why Kodi hops
            self.upstream.log('Kodi iOS Drive hop: start=%s sent=%.1f MB in %.1f s%s' % (begin, sent / 1048576.0, time.monotonic() - opened, ' container=' + kind if kind else ''))


def container_kind(head):
    """What the first bytes of a file say it is: 'mp4' (ftyp), 'mkv' (EBML), 'avi', 'ts' or 'other' (no names, no content, only the kind)."""
    head = bytes(head[:12])
    if head[4:8] in (b'ftyp', b'moov', b'mdat', b'free', b'wide'):
        return 'mp4'
    if head[:4] == b'\x1a\x45\xdf\xa3':
        return 'mkv'
    if head[:4] == b'RIFF':
        return 'avi'
    if head[:1] == b'\x47':
        return 'ts'
    return 'other'


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        # ISSUE-327 (owner log ebc9c063, build 486: 165 "Connection reset by peer" tracebacks, 1.1 MB of a 1.1 MB log):
        # Kodi and AirPlay hang up on this server whenever they seek or stop; that is normal, as in drive_stream._Server.
        # Anything else is still reported.
        import sys
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, TimeoutError)):
            return
        super().handle_error(request, client_address)


def filler_state():
    """The fillers' one-line state for the cast diagnostics ('filler idle', 'filler on 1 file(s), 120 MB ahead'); '' with no cache."""
    for server in CURRENT:
        filler = server.RequestHandlerClass.filler
        if filler:
            return filler.state()
    return ''


def clear_cache():
    """Playback stopped: drop the playback cache (the movie blocks on the phone) and stop the fillers."""
    for server in CURRENT:
        handler = server.RequestHandlerClass
        if handler.filler:
            handler.filler.stop_all()
        if hasattr(handler.blocks, 'clear'):
            if os.name == 'nt' and hasattr(handler.blocks, 'pin'):   # WIN-153: a film just played stays on disk for the next open (a PC has the room; the cap still applies)
                with handler.blocks.lock:
                    played = {k[0] for k in handler.blocks.order}
                for fid in played:
                    handler.blocks.pin(fid, time.time() + 3600)
            handler.blocks.clear(keep_pins=True)   # a prefetched next video stays
        elif handler.blocks:
            handler.blocks.data.clear()
            handler.blocks.size.clear()


def start(token, connect=None, port=0, hold=None, state_dir=None, log=lambda text: None, cache_dir=None, wifi_ok=None, pace=None):
    """Start the proxy on 127.0.0.1; returns (server, port). token(force) -> bearer token."""
    stats = Stats()
    indices = None
    if state_dir is not None:
        import drive_index
        indices = drive_index.Cache(state_dir, log, background=True)
    upstream = Upstream(token, connect, spare=connect is None, log=log)
    blocks, filler = Blocks(), None
    if cache_dir:   # the playback cache on the phone's temporary folder (drive_cache): blocks on disk, a Wi-Fi-only filler, wiped when playback stops
        import drive_cache
        blocks = drive_cache.DiskBlocks(cache_dir, BLOCK, log=log)
        filler = drive_cache.Filler(blocks, Upstream(token, connect, log=log), BLOCK, Tee, allowed=wifi_ok or (lambda: True), log=log)
        filler.pace = pace   # cast_cache.Pacing: rests while a TV is fed and its cushion is full
    warm = Warm()
    warm.blocks = blocks
    handler = type('DriveProxyHandler', (Handler,), {'upstream': upstream, 'sizes': {}, 'filler': filler,
                                                     'warm': warm, 'blocks': blocks, 'stats': stats, 'hold': staticmethod(hold) if hold else None,
                                                     'indices': indices})
    server = Server(('127.0.0.1', port), handler)
    server.stats = stats
    CURRENT[:] = [server]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_address[1]


def healthy(port, timeout=1.5):
    """True when the proxy answers on its port (any HTTP answer counts; an unknown path gets a 404)."""
    import http.client
    try:
        connection = http.client.HTTPConnection('127.0.0.1', int(port), timeout=timeout)
        try:
            connection.request('GET', '/ping')
            connection.getresponse().read()
            return True
        finally:
            connection.close()
    except (OSError, http.client.HTTPException, ValueError):
        return False


DEAD = 'KodiIOS.DriveProxyDead'   # Home window property: a play that found the proxy dead puts its port here; the service restarts it at once


def supervise(make, wait, publish, log, interval=4, probe=None, nudge=None):
    """Keep the proxy alive. Owner log 46025e07 (build 545): after the app sat in the background, iOS closed its listening
    sockets ("Accept of new connection failed: 9") and every Library play of a Drive copy failed with "Could not connect to
    server" (port 62654) until the app was restarted. make(port) -> (server, port) starts one (port 0: any); wait(seconds) is
    the monitor's waitForAbort (True when Kodi is closing); publish(port or None) tells the rest of the app where it is;
    nudge(port) is True when a play has just found it dead. A proxy that stops answering (probed every `interval` seconds, or
    at once when nudged) is stopped and started again, on the same port when it can be."""
    probe = probe or healthy
    port = 0
    while True:
        try:
            server, port = make(port)
        except OSError:
            server, port = make(0)
        publish(port)
        log('Kodi iOS Drive proxy: streaming Drive copies on port %d' % port)
        stopped, elapsed = False, 0
        while not wait(1):
            elapsed += 1
            asked = bool(nudge and nudge(port))
            if asked or elapsed >= interval:
                elapsed = 0
                if asked or not probe(port):
                    stopped = True
                    break
        publish(None)
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass
        if not stopped:
            return
        log('Kodi iOS Drive proxy: stopped answering (iOS closes sockets in the background); starting it again')


def live_port(read, ask_restart, sleep, tries=16, probe=None):
    """The proxy's port for a play, checked: the published port when it answers; otherwise the restart is asked for and the
    port is read again for up to tries/2 seconds. None when it never answers (the caller then uses the Drive add-on's stream)."""
    probe = probe or healthy
    port = read()
    if not str(port).isdigit():
        return None
    asked = False
    for _ in range(tries):
        if probe(int(port), 0.5):
            return int(port)
        if not asked:
            asked = True
            ask_restart(port)
        sleep(0.5)
        port = read()
        if not str(port).isdigit():
            continue
    return None


def ask_abort(port, timeout=1.0, release=False):
    """Ask the proxy to cut its upstream connections (see Upstream.abort_all), or with release=True to let new requests in again; True when it answered."""
    import urllib.request
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/abort%s' % (int(port), '?release=1' if release else ''), timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def ask_warm(port, file_id, name='', timeout=0.6):
    """Called from the Library page when a title's page opens: the proxy reads its start and index now (roadmap 1A.4).
    True when the proxy accepted."""
    address = 'http://127.0.0.1:%d/warm/%s/%s' % (int(port), urllib.parse.quote(file_id, safe=''), urllib.parse.quote(name or 'video'))
    try:
        with urllib.request.urlopen(address, timeout=timeout) as resp:
            return resp.status == 202
    except Exception:
        return False


def ask_prefetch(port, file_id, name='', timeout=1.5, at=None):
    """Ask the proxy to keep a video's start and end ready (the next episode, a Continue Watching item); with `at` (a share of the video), the
    fragment where it resumes first. True when it accepted."""
    address = 'http://127.0.0.1:%d/prefetch/%s/%s' % (int(port), urllib.parse.quote(file_id, safe=''), urllib.parse.quote(name or 'video'))
    if isinstance(at, (int, float)) and 0 < at < 1:
        address += '?at=%.6f' % at
    try:
        with urllib.request.urlopen(address, timeout=timeout) as resp:
            return resp.status == 202
    except Exception:
        return False
