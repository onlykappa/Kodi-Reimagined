"""Local HTTP proxy for own sports sources (owner approved 2026-12-05). Stdlib only, Kodi-free, `fetch` injected. OFF unless own_sources is switched on.

Why: a StreamsCenter edge grant answers only its first 1-3 requests and then 403s for good, and its segments are PNG-wrapped MPEG-TS on a CDN. A player cannot use
that directly. So the player is pointed at 127.0.0.1 and this proxy:
  GET /live/<id>.m3u8      re-walks the embed chain for a FRESH grant (a playlist cached for CACHE seconds is reused so a player's repeat hits burn no grants; one
                           the last good playlist stays until DEAD seconds, then 502), rewrites every segment to /seg/<id>/<n>.ts
  GET /seg/<id>/<n>.ts     fetches that segment's CDN address (only one the proxy itself read from the playlist, by number, never a client-supplied URL), strips the
                           PNG wrapper (own_segment), checks for MPEG-TS sync bytes and the size cap, keeps a small LRU
Only public https addresses are followed (allow(), default sports_independent.public_url + https). Bound handler threads. 127.0.0.1 only, random port.
"""
import re
import secrets
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urljoin, urlsplit

import own_segment
import sports_independent as si

CACHE = 2.0           # seconds a fetched playlist is reused
REFRESH = 3.0         # seconds between background refreshes of a stream a player is pulling (the edge window moves every 4 s)
DEAD = 25.0           # seconds without any new playlist after which the proxy stops serving the old one (502)
FIRST_WAIT = 15.0     # seconds the first playlist request waits for the first walk
IDLE = 40.0           # seconds without a player request after which a stream background refresh stops
WINDOW = 6            # segments in the playlist served (the edge gives about 3; older ones stay while they are still cached)
PREFETCH = 3          # newest segments fetched and unwrapped ahead of the player
PARALLEL = 3          # grant walks started together; the first that gives a playlist wins (about 4 in 10 are refused at random)
ROUNDS = 2
RATE_REST = 30.0        # seconds a stream asks nothing after the site answered 429
BACKOFF_MAX = 4       # failed refreshes in a row after which the refresh interval stops growing (3 s, 6 s ... 15 s)
SEED_TTL = 5.0        # seconds a playlist handed on by the verification walk may be used instead of a new walk
SEGMENT_MAX = 8 * 1024 * 1024
SEGMENT_KEEP = 12     # segments kept (LRU)
NUMBERS_KEEP = 96     # segment addresses remembered per stream
MAX_THREADS = 8
STREAM_MAX = 16
SEG_TIMEOUT = 10
_ID = re.compile(r'^[0-9a-f]{12}$')
_LIVE = re.compile(r'^/live/([0-9a-f]{12})\.m3u8$')
_SEG = re.compile(r'^/seg/([0-9a-f]{12})/(\d{1,9})\.ts$')


def default_allow(url):
    return urlsplit(str(url or '')).scheme == 'https' and si.public_url(url)


def default_fetch_bytes(url, headers, timeout, limit):
    """Public addresses only, redirects checked, at most `limit` bytes (+1 so an oversize answer is seen)."""
    import urllib.request
    request = urllib.request.Request(url, headers=dict({'User-Agent': 'Mozilla/5.0'}, **(headers or {})))
    import own_tls
    with urllib.request.build_opener(si.PublicRedirect(), *own_tls.handlers()).open(request, timeout=timeout) as answer:
        if not si.public_url(answer.geturl()):
            raise ValueError('invalid redirect')
        return answer.read(limit + 1)


def ts_ok(data):
    """MPEG-TS: sync byte at the start and (when long enough) at the next two packet starts."""
    if len(data) < 188 or data[0] != 0x47:
        return False
    return all(len(data) <= 188 * k or data[188 * k] == 0x47 for k in (1, 2))


class Gate:
    """At most `per_second` upstream requests a second for one stream, however many walks run together (the owner's politeness cap, about 2 a second)."""
    def __init__(self, per_second=2.0, clock=time.monotonic, sleep=time.sleep):
        self.step, self.clock, self.sleep = 1.0 / per_second, clock, sleep
        self.lock, self.next = threading.Lock(), 0.0

    def wait(self):
        with self.lock:
            now = self.clock()
            at = max(now, self.next)
            self.next = at + self.step
        if at > now:
            self.sleep(at - now)


class Stream:
    def __init__(self, embed, referer, rate=2.0):
        self.embed, self.referer, self.sid = embed, referer, ''
        self.lock = threading.Condition()
        self.playlist, self.at = None, 0.0     # the playlist served and when it was made
        self.page = None                        # the embed page that minted the last grant: asking it again is one hop, not the whole chain
        self.seed = None                        # (time, final url, body) handed on by the verification walk
        self.numbers = OrderedDict()            # segment address -> number (stable across refreshes)
        self.window = OrderedDict()             # number -> (tags, extinf line, address): the segments known, oldest first
        self.next = 0
        self.last_request = 0.0
        self.worker = None
        self.tick_lock = threading.Lock()
        self.gate = Gate(rate)
        self.fails = 0                          # refreshes failed in a row: the next ones come later
        self.pause_until = 0.0                  # a 429 from the site: nothing is asked before this time

    def number(self, address):
        if address not in self.numbers:
            self.numbers[address] = self.next
            self.next += 1
            while len(self.numbers) > NUMBERS_KEEP:
                self.numbers.popitem(last=False)
        return self.numbers[address]


class Proxy:
    def __init__(self, walk, fetch, fetch_bytes=default_fetch_bytes, allow=default_allow, clock=time.time, note=lambda text: None, workers=True, parallel=PARALLEL, rate=2.0):
        """walk(fetch, embed_url, referer) -> (playlist url, referer, body) or None (own_sources.walk); fetch(url, headers) -> (final, text)."""
        self.walk, self.fetch, self.fetch_bytes, self.allow, self.clock, self.note = walk, fetch, fetch_bytes, allow, clock, note
        self.streams, self.by_key = OrderedDict(), {}
        self.segments = OrderedDict()
        self.lock = threading.Lock()
        self.seg_locks = {}
        self.slots = threading.BoundedSemaphore(MAX_THREADS)
        self.server = self.thread = None
        self.hits = {'walk': 0, 'walk_ok': 0, 'segment': 0, 'refresh_ok': 0, 'refresh_fail': 0, 'stale_served': 0, 'seg_miss': 0, 'prefetched': 0}
        self.workers, self.parallel, self.rate = workers, max(1, parallel), rate
        self.stopping = threading.Event()

    # -- life
    def start(self):
        if self.server:
            return self.port
        self.stopping.clear()
        proxy = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def do_GET(self):
                if not proxy.slots.acquire(blocking=False):
                    return self.reply(503, b'busy')
                try:
                    code, kind, body = proxy.handle(self.path)
                except Exception:
                    code, kind, body = 502, 'text/plain', b'error'
                finally:
                    proxy.slots.release()
                self.reply(code, body, kind)

            def reply(self, code, body, kind='text/plain'):
                self.send_response(code)
                self.send_header('Content-Type', kind)
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Connection', 'close')
                self.end_headers()
                self.wfile.write(body)

        class Quiet(ThreadingHTTPServer):
            def handle_error(self, request, client_address):   # a player or checker that hangs up mid-answer is normal; the default printed a six-line traceback each time (owner log 2a5e5f82)
                import sys
                if not isinstance(sys.exc_info()[1], (ConnectionError, BrokenPipeError, TimeoutError)):
                    super().handle_error(request, client_address)

        self.server = Quiet(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': .2}, daemon=True)
        self.thread.start()
        return self.port

    def stop(self):
        self.stopping.set()
        server, self.server = self.server, None
        if server:
            server.shutdown()
            server.server_close()
        if self.thread:
            self.thread.join(2)
            self.thread = None

    # -- registration
    def open(self, embed, referer):
        """Local playlist address for an embed address (one stream per embed+referer). Starts the server when needed."""
        port = self.start()
        stream = self.open_stream(embed, referer)
        return 'http://127.0.0.1:%d/live/%s.m3u8' % (port, stream.sid)

    def seed(self, embed, referer, final, body):
        """The playlist the verification walk already fetched: the next refresh uses it instead of spending a grant."""
        self.open_stream(embed, referer).seed = (self.clock(), final, body)

    def open_stream(self, embed, referer):
        with self.lock:
            sid = self.by_key.get((embed, referer))
            if sid is None:
                sid = secrets.token_hex(6)
                self.by_key[(embed, referer)] = sid
                self.streams[sid] = Stream(embed, referer, self.rate)
                self.streams[sid].sid = sid
                while len(self.streams) > STREAM_MAX:
                    _, gone = self.streams.popitem(last=False)
                    self.by_key.pop((gone.embed, gone.referer), None)
            return self.streams[sid]

    # -- requests
    def handle(self, path):
        path = path.split('?', 1)[0]
        m = _LIVE.match(path)
        if m:
            return self.live(m.group(1))
        m = _SEG.match(path)
        if m:
            return self.segment(m.group(1), int(m.group(2)))
        return 404, 'text/plain', b'not found'

    def stream_of(self, sid):
        with self.lock:
            return self.streams.get(sid) if _ID.match(sid) else None

    def live(self, sid):
        stream = self.stream_of(sid)
        if stream is None:
            return 404, 'text/plain', b'unknown stream'
        stream.last_request = self.clock()
        if self.workers:
            self.ensure_worker(stream)
            with stream.lock:       # the player never waits on a walk, except for the very first playlist
                end = time.time() + FIRST_WAIT
                while stream.playlist is None and time.time() < end and not self.stopping.is_set():
                    stream.lock.wait(.25)
        elif stream.playlist is None or self.clock() - stream.at >= CACHE:
            self.tick(stream)
        with stream.lock:
            playlist, age = stream.playlist, self.clock() - stream.at
        if playlist is None or age > DEAD:
            return 502, 'text/plain', b'no playlist'
        if age > 2 * REFRESH:
            with self.lock:
                self.hits['stale_served'] += 1
        return 200, 'application/vnd.apple.mpegurl', playlist

    # -- keeping a stream fresh
    def ensure_worker(self, stream):
        with stream.lock:
            if stream.worker is not None and stream.worker.is_alive():
                return
            stream.worker = threading.Thread(target=self.work, args=(stream,), daemon=True)
            stream.worker.start()

    def work(self, stream):
        while not self.stopping.is_set() and self.clock() - stream.last_request < IDLE:
            began = time.time()
            try:
                self.tick(stream)
            except Exception:
                pass
            self.stopping.wait(max(.25, REFRESH * (1 + min(stream.fails, BACKOFF_MAX)) - (time.time() - began)))

    def mint(self, stream, page):
        """A playlist from a fresh grant: several walks together (the edge refuses about 4 in 10 at random, whatever the spacing), the first that answers wins."""
        for _ in range(ROUNDS):
            start = (page, urljoin(page, '/')) if page else (stream.embed, stream.referer)
            pool = ThreadPoolExecutor(max_workers=self.parallel)
            try:
                futures = [pool.submit(self.walk_once, stream, *start) for _ in range(self.parallel)]
                for future in as_completed(futures):
                    found = future.result()
                    if found:
                        return found
            finally:
                try:
                    pool.shutdown(wait=False, cancel_futures=True)
                except TypeError:   # Python 3.8 (Kodi on Windows) has no cancel_futures
                    pool.shutdown(wait=False)
            page = None            # the shortcut page did not give one: the full chain
        return None

    def walk_once(self, stream, embed, referer):
        with self.lock:
            self.hits['walk'] += 1

        def fetch(url, headers=None):
            stream.gate.wait()
            try:
                return self.fetch(url, headers)
            except Exception as error:
                if getattr(error, 'code', None) == 429:
                    stream.pause_until = self.clock() + RATE_REST
                raise
        try:
            found = self.walk(fetch, embed, referer)
        except Exception:
            found = None
        if found:
            with self.lock:
                self.hits['walk_ok'] += 1
        return found

    def tick(self, stream):
        """One refresh: a fresh playlist (or the one the verification walk handed on), merged into the window, newest segments fetched ahead. True when it worked."""
        with stream.tick_lock:
            now = self.clock()
            with stream.lock:
                seed, stream.seed, page = stream.seed, None, stream.page
            if stream.pause_until > now and not (seed and now - seed[0] < SEED_TTL):
                return False                                  # the site said "too many": leave it alone
            found = (seed[1], stream.referer, seed[2]) if seed and now - seed[0] < SEED_TTL else self.mint(stream, page)
            ok = bool(found) and self.ingest(stream, found)
            stream.fails = 0 if ok else stream.fails + 1
            with self.lock:
                self.hits['refresh_ok' if ok else 'refresh_fail'] += 1
            if ok:
                with stream.lock:
                    stream.page = found[1] if found[1] != stream.referer else stream.page
            else:
                self.note('own proxy: refresh failed, the last playlist stays')
            self.prefetch(stream)
            return ok

    def parse(self, stream, found):
        """-> [(tags, extinf line, absolute address)] of a media playlist, or None (refused). A master list is followed to its best picture."""
        final, _, body = found
        lines = body.splitlines()
        if any(l.startswith('#EXT-X-STREAM-INF') for l in lines):
            best, bandwidth = None, -1
            for i, line in enumerate(lines):
                if line.startswith('#EXT-X-STREAM-INF') and i + 1 < len(lines):
                    m = re.search(r'BANDWIDTH=(\d+)', line)
                    if int(m.group(1) if m else 0) > bandwidth:
                        bandwidth, best = int(m.group(1) if m else 0), urljoin(final, lines[i + 1].strip())
            if not best or not self.allow(best):
                return None
            try:
                final, body = self.fetch(best, {'Referer': stream.referer})
            except Exception:
                return None
            lines = body.splitlines()
        if not body.lstrip().startswith('#EXTM3U'):
            return None
        out, tags, extinf = [], [], '#EXTINF:4,'
        for line in lines:
            text = line.strip()
            if text.startswith(('#EXT-X-MAP', '#EXT-X-KEY', '#EXT-X-SESSION-KEY')):
                return None                           # init segments and encryption are not handled: never serve what cannot be played right
            if text.startswith('#EXTINF'):
                extinf = text
            elif text.startswith('#EXT-X-DISCONTINUITY') and not text.startswith('#EXT-X-DISCONTINUITY-SEQUENCE'):
                tags = ['#EXT-X-DISCONTINUITY']
            elif text and not text.startswith('#'):
                address = urljoin(final, text)
                if not self.allow(address):
                    return None                       # one address that is not a public https one: the whole playlist is refused, never partly followed
                out.append((tags, extinf, address))
                tags, extinf = [], '#EXTINF:4,'
        return out or None

    def ingest(self, stream, found):
        entries = self.parse(stream, found)
        if entries is None:
            return False
        with stream.lock:
            latest = set()
            for tags, extinf, address in entries:
                n = stream.number(address)
                latest.add(n)
                stream.window[n] = (tags, extinf, address)
            with self.lock:
                keep = [n for n in stream.window if n in latest or (stream.sid, n) in self.segments]
            keep = sorted(keep)[-WINDOW:]
            stream.window = OrderedDict((n, stream.window[n]) for n in keep)
            if not keep:
                return False
            lengths = [float(m.group(1)) for m in (re.search(r'#EXTINF:([\d.]+)', e[1]) for e in stream.window.values()) if m] or [4.0]
            target = int(max(lengths)) + (1 if max(lengths) % 1 else 0)
            lines = ['#EXTM3U', '#EXT-X-VERSION:3', '#EXT-X-TARGETDURATION:%d' % target, '#EXT-X-MEDIA-SEQUENCE:%d' % keep[0]]
            for n in keep:
                tags, extinf, _ = stream.window[n]
                lines.extend(tags + [extinf, '/seg/%s/%d.ts' % (stream.sid, n)])
            stream.playlist, stream.at = ('\n'.join(lines) + '\n').encode(), self.clock()
            stream.lock.notify_all()
        return True

    def prefetch(self, stream):
        with stream.lock:
            newest = list(stream.window)[-PREFETCH:]
        for n in newest:
            with self.lock:
                have = (stream.sid, n) in self.segments
            if not have:
                code, _, _ = self.fetch_segment(stream, n)
                if code == 200:
                    with self.lock:
                        self.hits['prefetched'] += 1

    # -- segments
    def segment(self, sid, number):
        stream = self.stream_of(sid)
        if stream is None:
            return 404, 'text/plain', b'unknown stream'
        with self.lock:
            if (sid, number) not in self.segments:
                self.hits['seg_miss'] += 1
        return self.fetch_segment(stream, number)

    def fetch_segment(self, stream, number):
        sid = stream.sid
        with stream.lock:
            address = next((a for a, n in stream.numbers.items() if n == number), None)
        if address is None or not self.allow(address):
            return 404, 'text/plain', b'unknown segment'
        key = (sid, number)
        with self.lock:
            if key in self.segments:
                self.segments.move_to_end(key)
                return 200, 'video/mp2t', self.segments[key]
            gate = self.seg_locks.setdefault(key, threading.Lock())
        with gate:                                    # two requests for one segment fetch it once
            with self.lock:
                if key in self.segments:
                    return 200, 'video/mp2t', self.segments[key]
                self.hits['segment'] += 1
            try:
                raw = self.fetch_bytes(address, {}, SEG_TIMEOUT, SEGMENT_MAX)
            except Exception:
                return 502, 'text/plain', b'segment unavailable'
            finally:
                with self.lock:
                    self.seg_locks.pop(key, None)
            if len(raw) > SEGMENT_MAX:
                return 502, 'text/plain', b'segment too large'
            ts = own_segment._strip_png(raw)
            if len(ts) > SEGMENT_MAX or not ts_ok(ts):
                return 502, 'text/plain', b'segment is not video'
            with self.lock:
                self.segments[key] = ts
                while len(self.segments) > SEGMENT_KEEP:
                    self.segments.popitem(last=False)
            return 200, 'video/mp2t', ts


_SHARED = None
_SHARED_LOCK = threading.Lock()


def shared():
    """The one proxy of this Kodi script, made on first use (never at import)."""
    global _SHARED
    with _SHARED_LOCK:
        if _SHARED is None:
            import atexit
            import own_sources
            _SHARED = Proxy(own_sources.walk, own_sources.real_fetch)
            atexit.register(stop_shared)
        return _SHARED


def stop_shared():
    global _SHARED
    with _SHARED_LOCK:
        proxy, _SHARED = _SHARED, None
    if proxy:
        proxy.stop()
