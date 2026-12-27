"""A LAN relay in front of the app's loopback Drive proxy, so a TV can fetch a Drive movie (WIN-141). Compatible with Kodi's embedded Python 3.8.

The Drive proxy listens on 127.0.0.1 only. The relay listens on the PC's LAN address, answers only paths that carry a random per-play token (`/<token>/video.mp4`), passes GET and HEAD with Range
to the proxy and streams the body. The TV (and the PC player) scan a big file with many small Range requests, each about 0.5 s through the proxy (WIN-140), so the relay keeps the first and the
last 32 MB and 8 MB blocks of whatever was read last, and fetches the next 4 blocks ahead in parallel while one is sent. Memory is bounded (pinned 64 MB + 8 blocks of 8 MB).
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
LOOSE_BLOCKS = 8              # other blocks, least recently used go first
AHEAD = 4                     # blocks fetched in parallel ahead of the one being sent
WARM_WORKERS = 4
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


class BlockCache(object):
    """Blocks of the file by number; the head and the tail are pinned. `fetch(start, end)` returns the bytes of that inclusive range."""

    def __init__(self, fetch, size, block=BLOCK, pin=PIN, loose=LOOSE_BLOCKS):
        self.fetch, self.size, self.block, self.loose = fetch, size, block, loose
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

    def block_bytes(self, number):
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
                    mine = self.flying[number] = threading.Event()
            if waiting is None:
                break
            if not waiting.wait(120):
                raise OSError('block %d: the read in progress did not finish' % number)
        try:
            return self._load(number)
        finally:
            with self.lock:
                if self.flying.get(number) is mine:
                    del self.flying[number]
            mine.set()

    def _load(self, number):
        with self.lock:
            self.misses += 1
        start = number * self.block
        data = self.fetch(start, min(start + self.block, self.size) - 1)
        with self.lock:
            if number in self.pinned:
                self.fixed[number] = data
            else:
                self.recent[number] = data
                while len(self.recent) > self.loose:
                    self.recent.popitem(last=False)
        return data

    def warm(self):
        """Fill the pinned head and tail, several blocks at a time (run in a thread when the relay starts: the head is what the TV asks for first)."""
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
        number = start // self.block
        while number * self.block <= end:
            data = self.block_bytes(number)
            for later in range(number + 1, min(number + 1 + AHEAD, self.count)) if ahead else ():
                if self._idle(later):
                    threading.Thread(target=self._quiet, args=(later,), daemon=True).start()
            base = number * self.block
            yield data[max(0, start - base):end - base + 1]
            number += 1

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
            connection.request('GET', path, headers={'Range': 'bytes=%d-%d' % (start, end)})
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


def upstream_head(url, timeout=30):
    """(size, content type) of the file behind the proxy or web link, or (None, None)."""
    parts = urlsplit(url)
    path = parts.path + ('?' + parts.query if parts.query else '')
    connection = _connection(parts, timeout)
    try:
        connection.request('GET', path, headers={'Range': 'bytes=0-0'})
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


class Relay(object):
    """One relay per play: start() returns the address for the TV (or None), stop() ends it."""

    def __init__(self, target, log=None, address=None, fetch=None, head=None, since=None):
        self.target, self.log = target, log or (lambda text: None)
        self.began = time.monotonic()
        self.since = since or (lambda: time.monotonic() - self.began)   # seconds since Play on TV was pressed (the page passes its clock), else since the relay started
        self.served = self.errors = self.last_start = 0
        self.address, self.fetch, self.head = address, fetch, head
        self.token = secrets.token_urlsafe(18)
        self.server = None
        self.requests = 0
        self.first = False

    def start(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        size, kind = (self.head or upstream_head)(self.target)
        if not size:
            self.log('relay: the proxy did not say how big the file is')
            return None
        cache = BlockCache(self.fetch or upstream_fetcher(self.target), size)
        relay = self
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
        self.cache = cache
        self.log('timeline +%.1f s: relay up, a %d MB file' % (self.since(), size // (1024 * 1024)))
        return 'http://%s:%d/%s/video.mp4' % (self.address, self.server.server_address[1], self.token)

    def stats(self):
        """Counts for the heartbeat line: bytes served, requests, where the last request started, errors (resets and failures)."""
        return {'bytes': self.served, 'requests': self.requests, 'last': self.last_start, 'errors': self.errors}

    def stop(self):
        server, self.server = self.server, None
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
            self.log('relay: stopped after %d requests' % self.requests)
