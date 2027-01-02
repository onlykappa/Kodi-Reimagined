"""An MP4 whose index stands at its end, from a free host that sends slowly: the index is fetched while the film is being opened, over two connections (laptop, 2026-12-31: two films took
15 and 18 s to the picture, nearly all of it Kodi reading 3 MB of index over one).

begin(file) starts the reader and gives the address Kodi opens instead of the film's own. That address answers the film's first bytes and its index from memory, as they arrive; for
everything else it sends Kodi on to the film's own server, so the film itself never runs through here. Whoever does not follow such an answer (Play on TV's relay) gets the bytes passed on.
An index at the front (laptop, 2026-12-31: 4 MB over one connection, 21 s of 28) comes over up to PARTS connections. Kodi reads on from it without asking anew, and takes an early end for the end
of the film (21.3, CFileCache::Process, when it has nothing in hand): so the rest is passed on here, over one connection, until Kodi jumps. Only for a file up to PASSED, which costs Python little.
Only for a checked file whose first bytes said where the index is (hosted_length.index_at, index_to). Any trouble means: the film's own server, as without this file. No address goes into the log.
Who begins: the tap on Stream, and since Sir's yes of 2026-12-31 ("Yes, at the sheet") already the open Stream or Download sheet, after Play was pressed (at_the_sheet); it stops when
that is closed or Download is picked. Never an open film page: nothing of a film is read there.
The server lives in the service (run); the play and it meet in a property of the Home window. Python 3.8."""
import http.server
import json
import re
import secrets
import socketserver
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import web_name

PROPERTY = 'KodiIOS.FilmIndex'
MARK = '/film-index/'
LEAST, MOST = 400 * 1024, 24 << 20      # a smaller index is there in a second anyway; a bigger one is not kept in memory
FRONT = 96 * 1024                       # Kodi reads about 30 KB, then jumps to the index
AT_ONCE = 48 * 1024                     # the rest of the front is given slowly: Kodi's jump comes before it runs out
PARTS, PART = 4, 256 * 1024             # an index at the front: connections at most, and the least worth one
BEHIND = 256 * 1024                     # and this much of the film after it, while the rest is asked for
PASSED = 6 << 30                        # a bigger film is too much to pass on, and its host is a quick one
KEEP = 2                                # films
UNUSED = 180                            # seconds until an index nobody reads any more is let go
STILL = 12                              # seconds without a byte: Kodi asks the film's server itself
PLAIN = {'referer', 'user-agent'}       # what Kodi sends on to another server too; a file that needs more is opened as before
GENTLE = ('111477',)                    # allows few requests: nothing is asked there that Kodi does not ask itself


OTHERS = ('4khdhub', 'archive')         # sites of our own: a file of theirs under workers.dev is not 111477's


def few_requests(link, site=''):
    """Is this film on a server whose few requests belong to the film itself? Then no index is fetched ahead (begin), no opening kept (resume_cache) and no picture for the seek bar made
    (thumb_strip). `site`: where the checked file came from, which decides. Only when nobody knows (a link kept earlier, Sootio, which may have it from 111477) the address does: 111477's
    films come from workers.dev, without its name."""
    if site in GENTLE or site in OTHERS:
        return site in GENTLE
    import stream_recovery
    import stremio_111477
    return any(word in str(link or '').lower() for word in GENTLE) or stremio_111477.theirs([stream_recovery.host_of(link)])


class Piece(object):
    def __init__(self, start, end):
        self.start, self.end, self.data, self.over = start, end, bytearray(), False      # over: nothing more comes


class Film(object):
    """One film's front and index. Never more than two connections, for an index at the front (`to`: where it ends) PARTS; `slowly`: the others wait until the first has brought the front."""
    def __init__(self, url, headers, size, at, kind='video/mp4', slowly=False, open_url=None, clock=time.monotonic, to=0):
        self.url, self.headers, self.size, self.at, self.to, self.kind = url, dict(headers or {}), size, at, to or size, kind or 'video/mp4'
        self.open_url, self.clock = open_url or _open, clock
        self.direct, self.used, self.began, self.closed, self.limited, self.took, self.said = url, clock(), clock(), False, False, 0, False
        self.changed = threading.Condition()
        self.leads = bool(to)      # the index stands at the front
        if to:
            whole = min(size, to + BEHIND)
            count = max(1, min(PARTS, whole // PART))
            cuts = [whole * n // count for n in range(count + 1)]
            pieces = [Piece(a, b - 1) for a, b in zip(cuts, cuts[1:])]
            self.front, self.tail, first, others = pieces[0], pieces[1:], pieces[:1], pieces[1:]
        else:
            half = at + (size - at) // 2
            self.front, self.tail = Piece(0, min(FRONT, at) - 1), [Piece(at, half - 1), Piece(half, size - 1)]
            first, others = [self.front, self.tail[0]], self.tail[1:]
        threading.Thread(target=self._read, args=(first,), daemon=True).start()
        for piece in others:
            threading.Thread(target=self._later, args=(piece, slowly), daemon=True).start()

    def _later(self, piece, slowly):
        need = FRONT if slowly else 1 if self.leads else 0      # index at the front: a host that allows one connection gives that one the beginning, without which Kodi would go there itself
        with self.changed:
            while len(self.front.data) < need and not self.front.over and not self.closed:
                self.changed.wait(1)
            if self.leads and not self.front.data:
                piece.over = True      # nothing came: Kodi goes there, and finds no connection of ours in its way
                self.changed.notify_all()
                return
        self._read([piece])

    def ask(self, start, end):
        """An answer that really is this part of this file, or None."""
        reply = self.open_url(web_name.request(self.url, headers=dict(self.headers, Range='bytes=%d-%d' % (start, end))), 20)
        told = re.match(r'bytes (\d+)-\d+/(\d+)$', str(reply.headers.get('Content-Range') or ''))
        if reply.getcode() != 206 or not told or (int(told.group(1)), int(told.group(2))) != (start, self.size):
            reply.close()
            return None
        return reply

    def _read(self, pieces):
        for piece in pieces:
            try:
                reply = None if self.closed or self.limited else self.ask(piece.start, piece.end)
                if reply is not None:
                    try:
                        self.direct = _web(reply.geturl()) or self.url
                        while not self.closed and len(piece.data) <= piece.end - piece.start:
                            more = reply.read1(65536)
                            if not more:
                                break
                            with self.changed:
                                piece.data += more[:piece.end - piece.start + 1 - len(piece.data)]
                                self.changed.notify_all()
                    finally:
                        reply.close()
            except urllib.error.HTTPError as error:
                self.limited = self.limited or error.code in (403, 429, 503)      # it was too much: nothing more is asked from here
                error.close()
            except Exception as error:      # noqa: BLE001 - Kodi asks the film's own server then
                __import__('quiet').note('film index read', error)
            finally:
                with self.changed:
                    piece.over = True
                    if all(one.over for one in [self.front] + self.tail) and not self.took:
                        self.took = max(.001, self.clock() - self.began)
                    self.changed.notify_all()

    def piece(self, place):
        return next((one for one in [self.front] + self.tail if one.start <= place <= one.end), None)

    def next(self, place, most):
        """The bytes from `place` on, at most `most`, waited for while they still come; b'' when they do not come from here."""
        self.used, piece = self.clock(), self.piece(place)
        if piece is None:
            return b''
        end, had = time.monotonic() + STILL, len(piece.data)
        with self.changed:
            while True:
                here = place - piece.start
                if here < len(piece.data):
                    return bytes(piece.data[here:here + most])
                if piece.over or self.closed or time.monotonic() >= end:
                    return b''
                self.changed.wait(1)
                if len(piece.data) > had:
                    end, had = time.monotonic() + STILL, len(piece.data)

    def settled(self, seconds):
        """Waits until no connection of the reader is open any more."""
        end = time.monotonic() + seconds
        with self.changed:
            while not all(one.over for one in [self.front] + self.tail) and time.monotonic() < end and not self.closed:
                self.changed.wait(1)

    def close(self):
        with self.changed:
            self.closed = True
            self.changed.notify_all()
        for piece in [self.front] + self.tail:
            piece.data = bytearray()


def _open(request, timeout):
    return web_name.urlopen(request, timeout=timeout)


def _worth(size, at, to):
    """Is an index from `at` to the end, or with `to` from the front up to there, worth a reader?"""
    return LEAST <= to <= MOST and to < size <= PASSED if to else LEAST <= size - at <= MOST and at >= FRONT


def _web(url):
    return url if str(url).startswith(('http://', 'https://')) else ''


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass      # Kodi hangs up at every jump


class Door(object):
    """The local server: POST /<secret> from the app (begin, origin), GET /film-index/<secret>/<film>/film.mp4 from Kodi."""
    def __init__(self, open_url=None, log=lambda text: None, clock=time.monotonic):
        self.secret, self.films, self.count, self.lock = secrets.token_urlsafe(18), {}, 0, threading.Lock()
        self.open_url, self.log, self.clock = open_url, log, clock
        door = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            timeout = 60

            def log_message(self, *args):
                pass

            def do_POST(self):
                try:
                    size = int(self.headers.get('Content-Length') or 0)
                    if self.path != '/' + door.secret or not 0 < size <= 32768:
                        raise ValueError('not for here')
                    answer = json.dumps(door.told(json.loads(self.rfile.read(size)))).encode()
                except Exception:      # noqa: BLE001
                    self.close_connection = True
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header('Content-Length', str(len(answer)))
                self.end_headers()
                self.wfile.write(answer)

            def do_HEAD(self):
                self.do_GET()

            def do_GET(self):
                self.close_connection = True      # one answer per connection: Kodi opens one per jump anyway
                film = door.film(self.path)
                if film is None:
                    self.send_error(404)
                    return
                door.answer(self, film)
        self.server = _Server(('127.0.0.1', 0), Handler)
        self.url = 'http://127.0.0.1:%d/%s' % (self.server.server_address[1], self.secret)
        threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': 1}, daemon=True).start()

    def told(self, request):
        if request.get('action') == 'origin':
            film = self.film(urllib.parse.urlsplit(str(request.get('url') or '')).path)
            return {'source': film.url if film else ''}
        if request.get('action') == 'stop':
            film = self.film(urllib.parse.urlsplit(str(request.get('url') or '')).path)
            if film:
                film.close()
            return {}
        if request.get('action') != 'begin':
            raise ValueError('unknown')
        url, size, at, to = str(request['url']), int(request['size']), int(request['at']), int(request.get('to') or 0)
        if not _web(url) or not _worth(size, at, to):
            raise ValueError('no such film')
        with self.lock:
            number = next((n for n, film in self.films.items() if film.url == url and not film.closed), None)
            if number is None:
                for old in self.films.values():      # one reader at a time: two connections, never four
                    if not old.took:
                        old.close()
                self.count += 1
                number = str(self.count)
                self.films[number] = Film(url, request.get('headers'), size, at, request.get('type'), bool(request.get('slowly')), self.open_url, self.clock, to)
                for old in list(self.films)[:-KEEP]:
                    self.films.pop(old).close()
        return {'url': 'http://127.0.0.1:%d%s%s/%s/film.mp4' % (self.server.server_address[1], MARK, self.secret, number)}

    def film(self, path):
        parts = re.split(r'\||%7[Cc]', path)[0].strip('/').split('/')
        if len(parts) != 4 or parts[0] != MARK.strip('/') or not secrets.compare_digest(parts[1], self.secret):
            return None
        return self.films.get(parts[2])

    def answer(self, call, film):
        asked = re.match(r'bytes=(\d+)-(\d*)$', call.headers.get('Range') or 'bytes=0-')
        start = int(asked.group(1)) if asked else film.size
        end = min(int(asked.group(2) or film.size - 1), film.size - 1) if asked else 0
        if start > end:
            call.send_response(416)
            call.send_header('Content-Range', 'bytes */%d' % film.size)
            call.send_header('Content-Length', '0')
            call.end_headers()
            return
        first = film.next(start, 16384) if call.command != 'HEAD' else b''
        if not first and call.command != 'HEAD':
            agent = call.headers.get('User-Agent') or ''
            own = next((v for k, v in film.headers.items() if k.lower() == 'user-agent'), None)
            if agent == own or agent.startswith('Kodi/'):
                call.send_response(302)
                call.send_header('Location', film.url)      # not the address it led to: a signed one runs out, and a later jump would stand still
                call.send_header('Content-Length', '0')
                call.end_headers()
                return
            through = self._open_at(film, start, end)
            if through is None:
                call.send_error(502)
                return
        else:
            through = None
        call.send_response(206 if call.headers.get('Range') else 200)
        call.send_header('Content-Type', film.kind)
        call.send_header('Accept-Ranges', 'bytes')
        call.send_header('Content-Length', str(end - start + 1))
        if call.headers.get('Range'):
            call.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, film.size))
        call.end_headers()
        if call.command == 'HEAD':
            return
        try:
            self._send(call, film, start, end, first, through)
        except OSError:
            pass      # Kodi jumped, or closed the film

    def _open_at(self, film, start, end):
        try:
            return film.ask(start, end)
        except Exception as error:      # noqa: BLE001
            __import__('quiet').note('film index pass', error)
            return None

    def _send(self, call, film, place, end, data, through):
        while data and place <= end:
            data = data[:end - place + 1]
            call.wfile.write(data)
            place += len(data)
            if place >= film.to and not film.said:
                self.log('film index: %.1f MB in %.1f s, given to Kodi%s' % ((film.to - film.at) / 1e6, film.took or film.clock() - film.began, ' (it stands at the front)' if film.leads else ''))
                film.said = True
            if AT_ONCE <= place <= film.front.end and not film.leads:
                time.sleep(.05)
                data = film.next(place, 4096)
            else:
                data = film.next(place, 65536)
        if place > end:
            return
        if through is None:
            if place > film.front.end + 1 and not film.leads:
                return      # the index stopped half way: Kodi asks again from there, and is sent on
            film.settled(60)      # somebody reads on from the front: the film is passed on, never one connection more
            through = self._open_at(film, place, end)
        if through is None:
            return
        try:
            while place <= end:
                data = through.read1(65536)
                if not data:
                    return
                call.wfile.write(data)
                place += len(data)
                film.used = self.clock()
        finally:
            through.close()

    def tidy(self):
        with self.lock:
            films = list(self.films.values())
        for film in films:
            if self.clock() - film.used > UNUSED and not film.closed:
                film.close()      # its address still sends on to the film's own server

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        for film in self.films.values():
            film.close()


DOORS = []      # the one of this Python


def beyond(address):
    """The film's own server behind a local address, for stuck_close.py in the same service: from memory, nothing is asked."""
    path = urllib.parse.urlsplit(str(address).split('|', 1)[0]).path
    return next((film.direct for film in (door.film(path) for door in DOORS) if film), '')


def run(monitor, home, log):
    """The service's worker: the server is there until Kodi closes."""
    door = Door(log=log)
    DOORS[:] = [door]
    home.setProperty(PROPERTY, door.url)
    try:
        while not monitor.waitForAbort(30):
            door.tidy()
    finally:
        home.clearProperty(PROPERTY)
        DOORS[:] = []
        door.close()


def _call(home, payload):
    endpoint = home.getProperty(PROPERTY)
    if not str(endpoint).startswith('http://127.0.0.1:'):
        return {}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(web_name.request(endpoint, data=json.dumps(payload).encode(), method='POST'), timeout=2) as reply:
        return json.loads(reply.read())


def begin(file, home=None, slowly=False):
    """file: a checked hosted file (hosted_sources.checked). -> the address Kodi opens for it, with the file's own headers, or '' : open the film's own address. slowly: it is still being
    looked at by somebody else, so the reader begins with one connection. The same film asked for again is the same reader."""
    try:
        file = file or {}
        url, size, at, headers = str(file.get('url') or ''), int(file.get('size') or 0), int(file.get('index_at') or 0), dict(file.get('headers') or {})
        to = 0 if at else int(file.get('index_to') or 0)
        if not (at or to) or not _web(url) or not _worth(size, at, to) or {k.lower() for k in headers} - PLAIN or few_requests(url, file.get('site')):
            return ''
        if home is None:
            import xbmcgui
            home = xbmcgui.Window(10000)
        local = _call(home, {'action': 'begin', 'url': url, 'headers': headers, 'size': size, 'at': at, 'to': to, 'type': file.get('type'), 'slowly': bool(slowly)}).get('url') or ''
        return local + ('|' + '&'.join('%s=%s' % (k, urllib.parse.quote(str(v), safe='')) for k, v in sorted(headers.items())) if headers and local else '')
    except Exception as error:      # noqa: BLE001 - the film opens without it
        __import__('quiet').note('film index', error)
        return ''


def at_the_sheet(file_of, home=None):
    """The sheet opens. file_of() -> the file its Stream would play, or None. In a thread of its own: the sheet does not wait. -> done(streaming), for when it has closed."""
    begun = []

    def work():
        try:
            begun.append(begin(file_of(), home, slowly=True))
        except Exception as error:      # noqa: BLE001
            __import__('quiet').note('film index sheet', error)
    thread = threading.Thread(target=work, daemon=True)
    thread.start()

    def done(streaming):
        if streaming:
            return
        thread.join(3)
        try:
            if begun and begun[0]:
                if home is None:
                    import xbmcgui
                _call(home or xbmcgui.Window(10000), {'action': 'stop', 'url': begun[0].partition('|')[0]})
        except Exception as error:      # noqa: BLE001
            __import__('quiet').note('film index stop', error)
    return done


def original(playing, home):
    """The film's own address behind the one Kodi plays, or ''."""
    if MARK not in str(playing):
        return ''
    try:
        return str(_call(home, {'action': 'origin', 'url': str(playing).split('|', 1)[0]}).get('source') or '')
    except Exception as error:      # noqa: BLE001
        __import__('quiet').note('film index origin', error)
        return ''
