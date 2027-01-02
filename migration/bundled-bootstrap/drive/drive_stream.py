"""Streams a Google Drive file to the phone's own preparation step, so a movie is never downloaded first.

Owner (build 157): "my storage can't handle large scale downloads". KodiAirPlay r14 reads its source from
http://127.0.0.1; this tiny server answers there with byte ranges of one Drive file, fetched from Drive as they are
asked for (the converter reads, seeks to the index, reads on). Nothing is written to the phone.

Only 127.0.0.1, only with a random per-session token in the path, and only for the Drive files preparation registered.
"""
import collections
import http.server
import re
import secrets
import socketserver
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import web_name

import slowdown

API = 'https://www.googleapis.com/drive/v3/files'
CHUNK = 1024 * 1024
# Owner (build 175 log: "our converter is awful"): per 30 s of Inception the video took 37 s on the phone's hardware,
# but each of its two audio tracks took 23 s more, because every track opens the file on its own and reads all of it
# (picture included) and each of the converter's 1 MiB requests went to Drive separately (~1.3 MB/s). Drive is now
# read in BLOCK pieces, each fetched once and kept for KEEP blocks, so the other tracks read it from memory; the next
# block is fetched while one is being read.
BLOCK = 8 * 1024 * 1024
KEEP = 24            # 192 MB (build 181: two video lanes and the audio drift apart; build-176 read 3x the film)
READ_AHEAD = 4       # blocks fetched ahead in parallel (32 MB on its way while one block is read)
# F3 (PR #24 roadmap, build-356 log: a re-package read Drive at 3-7 MB/s while copies moved ~15 MB/s): Drive serves each
# connection at about 1.5 MB/s on that line, so the read rate is about the blocks in flight. A re-package only moves bytes
# (the picture is copied, nothing is encoded), so it keeps twice as many on their way; still inside KEEP.
READ_AHEAD_WIDE = 8
SPAN = re.compile(r'bytes (\d+)-(\d+)/(\d+)')

class RangeRefused(ConnectionError):
    """The upstream answered without a usable byte range (not a mismatched range)."""


def ahead_count(playback, slowed, wide, lanes=1):
    """Blocks fetched ahead of the reader: 2 for Kodi's own playback, 1 while a video or AirPlay plays (work slows),
    READ_AHEAD_WIDE for a re-package at full speed, else READ_AHEAD. F2: with several re-packages reading at once
    they share the KEEP blocks, so each keeps fewer ahead (8, 8, 6 for 1-3 lanes) and none pushes out another's."""
    if playback:
        return 2
    if slowed:
        return 1
    if not wide:
        return READ_AHEAD
    lanes = max(1, int(lanes))
    return max(READ_AHEAD - 1, min(READ_AHEAD_WIDE, (KEEP - 2 * lanes) // lanes))


class _Blocks(object):
    """Blocks of Drive files: one upstream fetch per block however many readers want it at once."""
    def __init__(self, fetch, keep=KEEP, block_size=BLOCK):
        self.block_size=block_size
        self.fetch = fetch          # fetch(item, start, end) -> (bytes, total size)
        self.keep = keep
        self.lock = threading.Lock()
        self.data = collections.OrderedDict()
        self.pending = {}
        self.sizes = {}
        self.hits = self.misses = self.waits = 0

    def get(self, item, index):
        key = (item, index)
        for _ in range(4):
            with self.lock:
                if key in self.data:
                    self.hits += 1
                    self.data.move_to_end(key)
                    return self.data[key]
                waiting = self.pending.get(key)
                if waiting is None:
                    self.misses += 1
                    mine = self.pending[key] = threading.Event()
                    break
                self.waits += 1
            waiting.wait(120)   # another reader is fetching it: use theirs (or fetch it ourselves if that failed)
        else:
            raise TimeoutError('%s block was not read in time' % self.label)
        try:
            body, total = self.fetch(item, index * self.block_size, index * self.block_size + self.block_size - 1)
            with self.lock:
                self.data[key] = body
                self.sizes[item] = total
                while len(self.data) > self.keep:
                    self.data.popitem(last=False)
            return body
        finally:
            with self.lock:
                self.pending.pop(key, None)
            mine.set()

    def size(self, item):
        with self.lock:
            if item in self.sizes:
                return self.sizes[item]
        self.get(item, 0)
        return self.sizes[item]

    def ahead(self, item, index):
        """Fetch a block in the background unless it is here, on its way, or past the end."""
        with self.lock:
            total = self.sizes.get(item)
            if (item, index) in self.data or (item, index) in self.pending or total is None or index * self.block_size >= total:
                return

        def run():
            try:
                self.get(item, index)
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()

    def forget(self, item):
        with self.lock:
            for key in [k for k in self.data if k[0] == item]:
                del self.data[key]
            self.sizes.pop(item, None)


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        # The converter hangs up whenever it seeks (owner, build 169 log: dozens of "Connection reset by peer"
        # tracebacks a minute). That is normal here; anything else is still reported.
        import sys
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, TimeoutError)):
            return
        super().handle_error(request, client_address)


class DriveStream(object):
    label = 'Drive'   # who answers: 'Drive' for the Drive proxy; remote_media.Foreground says 'The stream server' (owner log a048629b: an AllDebrid stream was reported as Drive)
    def __init__(self, token, context=None, open_url=None, block_size=BLOCK, keep=KEEP, playback=False,refresh_token=None):
        """token() -> a Drive access token (driveupload.Drive.token); open_url(request, timeout) for tests."""
        self.token = token
        self.refresh_token=refresh_token
        self.open_url = open_url or (lambda request, timeout: urllib.request.urlopen(request, timeout=timeout, context=context))
        self.secret = secrets.token_urlsafe(18)
        self.allowed = set()
        self.bytes_read=0
        self.last_read=0
        self.last_problem=''
        self.metric_lock=threading.Lock()
        self.metrics={'http_requests':0,'http_retries':0,'http_errors':0,'last_status':0,'request_ms':0,'source_read_ms':0}
        self.hold = lambda: False   # true while the owner paused converting: no read-ahead then (the service sets it)
        self.gate = slowdown.Gate()   # build 193: a video or AirPlay playing slows the reads to a share of the line
        self.block_size=block_size;self.playback=playback
        self.ahead_blocks=None   # a fixed read-ahead (remote_media.Foreground); None keeps the rules below
        self.wide=False          # the local-copy path's re-package (prepare_downloads): READ_AHEAD_WIDE at full speed
        self.wide_items=set()    # F2/F3: Drive files a re-package lane reads now (prepare_cloud widens them per file)
        self.external={}         # F1: files read from another server (an AllDebrid link) through the same block cache
        self.blocks = _Blocks(self._fetch,keep,block_size)
        stream = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def file_id(self):
                parts = urllib.parse.urlsplit(self.path).path.strip('/').split('/')
                if len(parts) != 3 or not secrets.compare_digest(parts[0], stream.secret) or parts[1] not in stream.allowed:
                    return None
                return parts[1]

            def do_HEAD(self):
                self.relay(body=False)

            def do_GET(self):
                self.relay(body=True)

            def relay(self, body):
                item = self.file_id()
                if item is None:
                    self.send_error(404)
                    return
                wanted = self.headers.get('Range')
                try:
                    total = stream.blocks.size(item)
                    start, end = 0, total - 1
                    if wanted:
                        m = re.match(r'bytes=(\d*)-(\d*)$', wanted.strip())
                        if not m or not (m.group(1) or m.group(2)):
                            self.send_error(416)
                            return
                        if m.group(1):
                            start = int(m.group(1))
                            end = min(int(m.group(2)), total - 1) if m.group(2) else total - 1
                        else:
                            start = max(0, total - int(m.group(2)))
                    if start > end or start >= total:
                        self.send_response(416)
                        self.send_header('Content-Range', 'bytes */%d' % total)
                        self.send_header('Content-Length', '0')
                        self.end_headers()
                        return
                except urllib.error.HTTPError as error:
                    stream.last_problem = '%s media request failed: HTTP %d' % (stream.label, error.code)
                    self.send_error(error.code if error.code in (404, 416) else 502)
                    return
                except Exception as error:
                    import preparation_runtime
                    stream.last_problem = preparation_runtime.problem(error)
                    self.send_error(502)
                    return
                self.send_response(206 if wanted else 200)
                self.send_header('Accept-Ranges', 'bytes')
                self.send_header('Content-Type', getattr(stream, 'content_type', None) or 'application/octet-stream')
                self.send_header('Content-Length', str(end - start + 1))
                if wanted:
                    self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, total))
                self.end_headers()
                if not body:
                    return
                # Task 1 (owner log d3c14036): every read a reader makes, how long it waited for blocks, for the open log.
                began, waited, waits, position = time.monotonic(), 0.0, [], start
                hook = getattr(stream, 'on_read', None)
                if hook:
                    try:
                        hook(start, end, None, 0.0, 0.0, [])
                    except Exception:
                        pass
                try:
                    while position <= end:
                        index = position // stream.block_size
                        # A source that is read like Kodi's own player reads a debrid link (one connection, streaming) relays what is not in its cache instead of
                        # fetching it block by block (remote_media.Foreground.relay_tail); the cached opening is still served from memory.
                        tail = getattr(stream, 'relay_tail', None)
                        if tail:
                            sent = tail(item, position, end, self.wfile.write)
                            if sent:
                                stream.served = getattr(stream, 'served', 0) + sent
                                position += sent
                                continue
                        try:
                            asked = time.monotonic()
                            if getattr(stream, 'want', None):
                                stream.want(index)   # ISSUE-317: this reader waits on it: its pieces go first
                            # ISSUE-317 (owner log cf038697): a failed block cut Kodi's read ("Transferred a partial
                            # file"), and Kodi waited 11-14 s before reading again. A stream that allows it tries again.
                            for retry in range(getattr(stream, 'block_retries', 0), -1, -1):
                                try:
                                    block = stream.blocks.get(item, index)
                                    break
                                except Exception:
                                    if not retry or getattr(getattr(stream, 'cancelled', None), 'is_set', lambda: False)():
                                        raise
                                    time.sleep(0.2)
                            took = time.monotonic() - asked
                            if took > 0.01:
                                waited += took
                                waits.append(index)
                        except Exception as error:
                            import preparation_runtime
                            stream.last_problem = preparation_runtime.problem(error)
                            self.close_connection = True
                            return
                        # Build 182 (build-181 log: the upload waited for the Drive read 45% of the time at ~4-5 MB/s):
                        # the next READ_AHEAD blocks are fetched at once, in parallel, not one after another.
                        # Not while a video plays (build-181 log: AirPlay starved while a conversion read and uploaded).
                        # Build 193: while a video or AirPlay plays, one block ahead instead of none (it slows, never stops).
                        for step in range(1, 0 if (stream.hold() or getattr(stream, 'serial', False)) else (stream.ahead_blocks or ahead_count(stream.playback, slowdown.reason(), stream.wide or item in stream.wide_items, len(stream.wide_items))) + 1):
                            stream.blocks.ahead(item, index + step)
                        piece = block[position - index * stream.block_size:end - index * stream.block_size + 1]
                        if not piece:
                            self.close_connection = True
                            return
                        # ISSUE-317: in 1 MiB slices, so a reader closing to seek is counted at the bytes it really took.
                        for cut in range(0, len(piece), CHUNK):
                            part = piece[cut:cut + CHUNK]
                            self.wfile.write(part)    # the converter closing to seek ends this read: that is fine
                            stream.served = getattr(stream, 'served', 0) + len(part)   # ISSUE-306: bytes a reader really took
                            position += len(part)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    self.close_connection = True
                finally:
                    if hook:
                        try:
                            hook(start, end, position - start, time.monotonic() - began, waited, waits)
                        except Exception:
                            pass

        self.handler = Handler
        self.server = _Server(('127.0.0.1', 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def alive(self, timeout=1.0):
        """True while this server answers on its port (iOS closes the sockets of an app it suspends: the owner's build-854 log, `Accept of new connection failed: 9`)."""
        import socket
        try:
            socket.create_connection(('127.0.0.1', self.port), timeout).close()
            return True
        except OSError:
            return False

    def ensure(self):
        """Starts the server again, on a new port, if iOS closed its socket while the app slept. The links handed out before (url) carry the old port, so a
        job asks for its link after calling this. Returns True when it had to restart."""
        if self.alive():
            return False
        try:
            self.server.server_close()
        except Exception:
            pass
        self.server = _Server(('127.0.0.1', 0), self.handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return True

    def _fetch(self, item, start, end, fail_fast_range=False):
        """Bytes start..end of a Drive file, read whole, and the file's size; transient failures retried."""
        renewed=False
        outside=self.external.get(item)   # F1: with_link(action) runs action(link), renewing an expired link once
        for attempt in range(3):
            access='' if outside else self.token()
            request = None if outside else web_name.request(API + '/' + urllib.parse.quote(item, safe='') + '?alt=media',
                                             headers={'Authorization':'Bearer '+access,'Range':'bytes=%d-%d'%(start,end)})
            began = time.monotonic()
            with self.metric_lock:
                self.metrics['http_requests']+=1
                if attempt:self.metrics['http_retries']+=1
            try:
                if outside:
                    upstream = outside(lambda link: self.open_url(web_name.request(link, headers={'Range':'bytes=%d-%d'%(start,end)}), 20))
                else:
                    upstream = self.open_url(request, 20)
                try:
                    status = getattr(upstream, 'status', None) or upstream.getcode()
                    with self.metric_lock:self.metrics.update(last_status=status,range_start=start,range_bytes=end-start+1)
                    span = SPAN.match(upstream.headers.get('Content-Range') or '')
                    if status == 206 and span:
                        total = int(span.group(3))
                        if int(span.group(1))!=start or int(span.group(2))!=min(end,total-1):
                            raise ConnectionError('%s returned the wrong byte range' % self.label)
                    elif status == 200 and start == 0:
                        total = int(upstream.headers.get('Content-Length') or 0)
                    else:
                        raise RangeRefused('%s answered without the asked byte range' % self.label)
                    want = min(end, total - 1) - start + 1
                    parts = []
                    got = 0
                    while got < want:
                        data = upstream.read(min(CHUNK, want - got))
                        if not data:
                            break
                        parts.append(data)
                        got += len(data)
                        self.bytes_read += len(data)
                        self.last_read = time.time()
                    if got < want:
                        raise ConnectionError('%s ended a block early' % self.label)
                finally:
                    try:
                        upstream.close()
                    except Exception:
                        pass
                self.last_problem = ''
                # Build 193: a share of the line while a video plays; build 206: under its download cap.
                self.gate.after(time.monotonic() - began, sum(len(x) for x in parts), download=True)
                return b''.join(parts), total
            except urllib.error.HTTPError as error:
                with self.metric_lock:self.metrics.update(last_status=error.code,http_errors=self.metrics['http_errors']+1)
                error.close()
                if error.code==401 and not outside and self.refresh_token is not None and not renewed and attempt<2:
                    self.refresh_token(access);renewed=True
                elif error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
                with self.metric_lock:self.metrics['http_errors']+=1
                if (fail_fast_range and isinstance(error, RangeRefused)) or 'CERTIFICATE_VERIFY_FAILED' in str(error) or attempt == 2:
                    raise
            finally:
                with self.metric_lock:
                    ms=round((time.monotonic()-began)*1000)
                    self.metrics.update(request_ms=ms,source_read_ms=self.metrics['source_read_ms']+ms)
            time.sleep(.25 * (attempt + 1))

    def stats(self):
        with self.metric_lock:metrics=dict(self.metrics)
        with self.blocks.lock:metrics.update(cache_hits=self.blocks.hits,cache_misses=self.blocks.misses,cache_waits=self.blocks.waits)
        return dict(metrics,read_bytes=self.bytes_read,last_read=self.last_read,read_error=self.last_problem)

    def add_external(self, key, with_link):
        """F1: serve a file that lives on another server under this key (url(key) reads it). with_link(action) calls
        action(link) with a working link (debrid_drive renews an expired AllDebrid link there)."""
        self.external[str(key)] = with_link
        return self.url(key)

    def widen(self, item_id):
        self.wide_items.add(item_id)

    def unwide(self, item_id):
        self.wide_items.discard(item_id)

    def url(self, item_id):
        """The loopback link KodiAirPlay reads for one Drive file."""
        self.allowed.add(str(item_id))
        return 'http://127.0.0.1:%d/%s/%s/source' % (self.port, self.secret, urllib.parse.quote(str(item_id), safe=''))

    def forget(self, item_id):
        self.allowed.discard(str(item_id))
        self.external.pop(str(item_id), None)
        self.blocks.forget(str(item_id))

    def close(self):
        self.server.shutdown()
        self.server.server_close()
