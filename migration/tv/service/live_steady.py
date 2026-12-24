"""Live channels froze at an ad break (BOTH-6): the ads come as new tracks, and the official Kodi opens its old ones again, which get nothing any more. The phone
app has its own Kodi with a fix. A TV runs the official one, so this does it in front of Kodi: a small relay on this device passes the channel through as it is,
and gives an ad's picture and sound the track numbers of the show. Tracks the show does not have (a second sound, notes for the player) are left out.

It works on MPEG-TS pieces that are not locked. Everything else (fMP4, raw sound, locked pieces) goes through untouched, as if this were not here.
The service runs the relay; a page asks for an address with through(). No Kodi imports, so it is tested without Kodi."""
import http.client
import http.cookiejar
import re
import secrets
import ssl
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit

PROPERTY = 'KodiTV.Steady'      # Home's window property with the relay's address
OPEN = '/open.m3u8?n='          # in every address that through() gives
PACKET = 188
LOOK = PACKET * 400             # bytes read to find a piece's tracks before it is passed on
KEPT = 4000                     # addresses remembered; a live channel brings a new one every few seconds
TIMEOUT = 15
FIRST = 4                       # seconds for the first answer of a channel; after that Kodi goes to the channel itself
VIDEO = {0x01, 0x02, 0x10, 0x1B, 0x24, 0x33, 0x42, 0xD1, 0xEA}
AUDIO = {0x03, 0x04, 0x0F, 0x11, 0x81, 0x82, 0x83, 0x84, 0x85, 0x87, 0xC1, 0xC2}
PASS_ON = ('User-Agent', 'Referer', 'Origin', 'Cookie', 'Authorization', 'Range', 'Accept')


def through(address, window, live=False):
    """The address to give to Kodi for a live channel, or '' when the relay is not there or the address is not a playlist. live: it is a channel for sure, also when
    its address does not look like a playlist (a short link): the relay sees what answers, and sends Kodi to the address itself when it is something else."""
    base = window.getProperty(PROPERTY)
    plain = str(address or '').partition('|')[0]
    web = re.match(r'https?://', plain, re.I)
    if not base or not (re.search(r'\.m3u8', plain, re.I) or live and web and '.mpd' not in plain.lower()) or plain.lower().startswith('plugin:'):
        return ''
    if (urlsplit(plain).hostname or '') in ('127.0.0.1', 'localhost', '::1'):
        return ''               # already one of the app's own relays
    options = str(address).partition('|')[2]
    return '%s%s%d&u=%s%s' % (base, OPEN, time.time() * 1000, quote(plain, safe=''), '|' + options if options else '')      # n: each start of a channel is new


# --- the tracks in a piece -----------------------------------------------------------------------------------------------------------------------------------

def crc(data):
    value = 0xFFFFFFFF
    for byte in data:
        value ^= byte << 24
        for _ in range(8):
            value = ((value << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if value & 0x80000000 else value << 1
    return value


def pid_of(data, at):
    return (data[at + 1] & 0x1F) << 8 | data[at + 2]


def payload(data, at):
    """Where the payload of the packet at `at` starts, or None when it has none."""
    control = data[at + 3] >> 4 & 3
    start = at + 4 + (data[at + 4] + 1 if control & 2 else 0)
    return start if control & 1 and start < at + PACKET else None


class Sections:
    """Puts the table of one track number together from its packets."""
    def __init__(self):
        self.held = None

    def add(self, data, at):
        start = payload(data, at)
        if start is None:
            return None
        if data[at + 1] & 0x40:
            start += 1 + data[start]
            self.held = b''
        if self.held is None:
            return None
        self.held += bytes(data[start:at + PACKET])
        if len(self.held) < 3:
            return None
        length = 3 + ((self.held[1] & 0x0F) << 8 | self.held[2])
        if len(self.held) < length:
            return None
        whole, self.held = self.held[:length], None
        return whole


class Layout:
    """What a piece says it holds: its tables, and its tracks as [(track number, type, description)]."""
    def __init__(self, pat, table_pid, table):
        self.pat, self.table_pid, self.table = pat, table_pid, table
        self.program = table[3:5]
        self.clock = (table[8] & 0x1F) << 8 | table[9]
        at = 12 + ((table[10] & 0x0F) << 8 | table[11])
        self.info, self.tracks = table[12:at], []
        while at + 5 <= len(table) - 4:
            size = (table[at + 3] & 0x0F) << 8 | table[at + 4]
            self.tracks.append(((table[at + 1] & 0x1F) << 8 | table[at + 2], table[at], table[at + 5:at + 5 + size]))
            at += 5 + size

    def same(self, other):
        return self.table_pid == other.table_pid and [t[:2] for t in self.tracks] == [t[:2] for t in other.tracks]


def kind(track):
    _, code, words = track
    if code in VIDEO:
        return 'picture'
    if code in AUDIO:
        return 'sound'
    if code == 0x06:                    # says what it is in its description: AC-3, E-AC-3, DTS, Opus or text
        tags, at = set(), 0
        while at + 2 <= len(words):
            tags.add(words[at])
            at += 2 + words[at + 1]
        if tags & {0x6A, 0x7A, 0x7B, 0x7C} or b'Opus' in words or b'AC-3' in words or b'EAC3' in words:
            return 'sound'
    return 'other-%d' % code


def is_ts(data):
    return len(data) >= PACKET and data[0] == 0x47 and (len(data) <= PACKET or data[PACKET] == 0x47)


def read_layout(data):
    """The Layout of the piece that starts with `data`, or None when its tables are not in there."""
    if not is_ts(data):
        return None
    pat, tables, table_pid, listing = Sections(), Sections(), None, None
    for at in range(0, len(data) - PACKET + 1, PACKET):
        if data[at] != 0x47:
            return None
        pid = pid_of(data, at)
        if pid == 0 and table_pid is None:
            listing = pat.add(data, at)
            if listing:
                for entry in range(8, len(listing) - 4, 4):
                    if listing[entry] << 8 | listing[entry + 1]:
                        table_pid = (listing[entry + 2] & 0x1F) << 8 | listing[entry + 3]
                        break
        elif pid == table_pid:
            table = tables.add(data, at)
            if table and table[0] == 2:
                return Layout(listing, table_pid, table)
    return None


def packets(section, pid):
    """The packets that carry one table. Their running number (low four bits of byte 3) is set by the caller."""
    data, out = b'\x00' + section, []
    while data:
        part, data = data[:PACKET - 4], data[PACKET - 4:]
        out.append(bytes([0x47, (0x40 if not out else 0) | pid >> 8, pid & 0xFF, 0x10]) + part.ljust(PACKET - 4, b'\xff'))
    return out


def join(show, ad):
    """{track number in the ad: track number of the show} and the table to announce, or None when the ad has nothing the show has."""
    places, waiting = {}, {}
    for track in show.tracks:
        waiting.setdefault(kind(track), []).append(track)
    kept = []
    for track in ad.tracks:
        room = waiting.get(kind(track))
        if room:
            own = room.pop(0)
            places[track[0]] = own[0]
            kept.append((own, track))
    if not any(kind(own) in ('picture', 'sound') for own, _ in kept):
        return None
    if all(own[1] == new[1] for own, new in kept):
        return places, show.table       # nothing new for Kodi to see
    order = {track[0]: number for number, track in enumerate(show.tracks)}
    body = b''
    for own, new in sorted(kept, key=lambda pair: order[pair[0][0]]):
        body += bytes([new[1], 0xE0 | own[0] >> 8, own[0] & 0xFF, 0xF0 | len(new[2]) >> 8, len(new[2]) & 0xFF]) + new[2]
    clock = places.get(ad.clock, 0x1FFF)
    head = show.program + bytes([show.table[5] & 0xC1 | (show.table[5] + 2 & 0x3E), 0, 0, 0xE0 | clock >> 8, clock & 0xFF, 0xF0, 0]) + body
    section = bytes([2, 0xB0 | len(head) + 4 >> 8, len(head) + 4 & 0xFF]) + head
    return places, section + crc(section).to_bytes(4, 'big')


class Renumber:
    """Gives the pieces of one ad the show's track numbers, as they come in."""
    def __init__(self, show, ad):
        self.show, self.ad, self.rest = show, ad, b''
        self.places, self.table = join(show, ad)
        self.listing = packets(show.pat, 0)
        self.tables = packets(self.table, show.table_pid)
        self.count = {0: 0, show.table_pid: 0}

    def _announce(self, out, parts, pid):
        for part in parts:
            part = bytearray(part)
            part[3] |= self.count[pid]
            self.count[pid] = self.count[pid] + 1 & 15
            out += part

    def feed(self, data):
        data = self.rest + data
        whole = len(data) - len(data) % PACKET
        self.rest, out = data[whole:], bytearray()
        places, table_pid = self.places, self.ad.table_pid
        for at in range(0, whole, PACKET):
            pid = (data[at + 1] & 0x1F) << 8 | data[at + 2]
            new = places.get(pid)
            if new is not None:
                start = len(out)
                out += data[at:at + PACKET]
                out[start + 1] = data[at + 1] & 0xE0 | new >> 8
                out[start + 2] = new & 0xFF
            elif data[at + 1] & 0x40:           # the tables, once where each of the ad's own started
                if pid == 0:
                    self._announce(out, self.listing, 0)
                elif pid == table_pid:
                    self._announce(out, self.tables, self.show.table_pid)
        return bytes(out)


class Channel:
    """The tracks of one playlist, as its first piece had them."""
    def __init__(self, start='', only=False):
        self.start, self.only, self.show, self.breaks, self.lock = start, only, None, 0, threading.Lock()
        self.host, self.headers = '', {}        # what the channel was opened with: Kodi forgets it after the first request

    def changer(self, head):
        """What to put a piece through, or None to pass it on as it is."""
        found = read_layout(head)
        if found is None:
            return None
        with self.lock:
            if self.show is None or (not self.only and not {'picture', 'sound'} - {kind(t) for t in found.tracks}
                                     and {'picture', 'sound'} - {kind(t) for t in self.show.tracks}):
                self.show = found           # the first piece; or a first piece had only one of picture and sound, and this one has both
                return None
            if self.show.same(found) or join(self.show, found) is None:
                return None
            self.breaks += 1
        return Renumber(self.show, found)


# --- the relay -----------------------------------------------------------------------------------------------------------------------------------------------

class Answer:
    """A server's answer. Its connection goes back to be used again when it has been read to the end."""
    def __init__(self, lines, key, line, reply, address):
        self.lines, self.key, self.line, self.reply, self.address = lines, key, line, reply, address
        self.status, self.headers, self.read = reply.status, reply.headers, reply.read

    def geturl(self):
        return self.address

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if self.reply.isclosed() and self.line.sock is not None:        # read to the end, and the server keeps the connection open
            self.lines.keep(self.key, self.line)
        else:
            self.line.close()


class NotAPlaylist(OSError):
    pass


class Lines:
    """Open connections to the channels' servers. Kodi keeps its own open too: a new one for each piece costs time on a slow TV, and some servers refuse it."""
    IDLE, MOST = 30, 8          # seconds a connection may wait; connections that wait

    def __init__(self):
        self.jar, self.lock, self.waiting = http.cookiejar.CookieJar(), threading.Lock(), []
        self.safe = ssl.create_default_context()

    def keep(self, key, line):
        with self.lock:
            self.waiting.append((key, time.monotonic(), line))
            old = [w for w in self.waiting[:-self.MOST]] + [w for w in self.waiting[-self.MOST:] if w[1] < time.monotonic() - self.IDLE]
            self.waiting = [w for w in self.waiting if w not in old]
        for _, _, line in old:
            line.close()

    def waits(self, key):
        with self.lock:
            for found in reversed(self.waiting):
                if found[0] == key and found[1] > time.monotonic() - self.IDLE:
                    self.waiting.remove(found)
                    return found[2]
        return None

    def new(self, parts, timeout):
        """(connection, what to ask for): through the network's proxy when there is one."""
        port = parts.port or (443 if parts.scheme == 'https' else 80)
        ask = urlunsplit(('', '', parts.path or '/', parts.query, ''))
        proxy = '' if urllib.request.proxy_bypass(parts.hostname) else urllib.request.getproxies().get(parts.scheme, '')
        proxy = urlsplit(proxy if '://' in proxy else 'http://' + proxy) if proxy else None
        host, door = (proxy.hostname, proxy.port or 80) if proxy else (parts.hostname, port)
        if parts.scheme == 'http':
            return http.client.HTTPConnection(host, door, timeout=timeout), urlunsplit(parts) if proxy else ask
        line = http.client.HTTPSConnection(host, door, timeout=timeout, context=self.safe)
        if proxy:
            line.set_tunnel(parts.hostname, port)
        return line, ask

    def open(self, address, headers, timeout):
        """The Answer to a request; an HTTPError when it is a refusal. Follows a server that points elsewhere."""
        for _ in range(8):
            parts = urlsplit(address)._replace(fragment='')
            if parts.scheme not in ('http', 'https') or not parts.hostname:
                raise ValueError('not a web address')
            asked = urllib.request.Request(address, headers=headers)
            self.jar.add_cookie_header(asked)
            key = parts.scheme, parts.netloc
            line, ask = self.new(parts, timeout)
            for kept in (self.waits(key), None):
                used = kept or line
                try:
                    if kept:
                        kept.sock.settimeout(timeout)
                    used.request('GET', ask, headers={**dict(asked.header_items()), 'Accept-Encoding': 'identity'})
                    reply = used.getresponse()
                    break
                except (OSError, http.client.HTTPException):
                    used.close()
                    if not kept:
                        raise                   # a connection that waited may have been closed by the server: once more on a new one
            self.jar.extract_cookies(_Info(reply), asked)
            answer = Answer(self, key, used, reply, address)
            if reply.status in (301, 302, 303, 307, 308) and reply.headers.get('Location'):
                with answer:
                    reply.read(65536)
                address = urljoin(address, reply.headers['Location'])
                continue
            if reply.status >= 400:
                with answer:
                    reply.read(65536)
                raise urllib.error.HTTPError(address, reply.status, reply.reason, reply.headers, None)
            return answer
        raise OSError('the channel points in circles')


class _Info:
    def __init__(self, reply):
        self.info = lambda: reply.headers


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass                    # Kodi hung up while it waited between two pieces: that is how a channel ends


class Relay:
    def __init__(self, log=lambda text: None, folder=None):
        self.log, self.folder = log, Path(folder).resolve() if folder else None        # playlists the app cut itself lie in this folder
        self.known, self.names, self.channels, self.lock, self.next = OrderedDict(), {}, OrderedDict(), threading.Lock(), 0
        self.lines = Lines()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version, timeout = 'HTTP/1.1', 60

            def log_message(self, *args):
                pass

            def do_GET(self):
                owner.answer(self)

            def do_HEAD(self):
                owner.answer(self, body=False)

        self.server = Server(('127.0.0.1', 0), Handler)
        self.key = secrets.token_hex(12)                    # other apps on the TV can reach the port, not the relay
        self.base = 'http://127.0.0.1:%d/%s' % (self.server.server_port, self.key)
        threading.Thread(target=self.server.serve_forever, name='kodi-tv-live', daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def name(self, address, what, channel):
        """The relay's own address for one of the channel's."""
        key = (address, what, id(channel))
        with self.lock:
            number = self.names.get(key)
            if number is None:
                self.next += 1
                number = self.names[key] = str(self.next)
                self.known[number] = (address, what, channel, key)
                while len(self.known) > KEPT:
                    self.names.pop(self.known.popitem(last=False)[1][3], None)
            else:
                self.known.move_to_end(number)
        ending = re.search(r'\.(ts|m2ts|mp4|m4s|m4a|m4v|aac|ac3|ec3|mp3|vtt|cmfv|cmfa)$', urlsplit(address).path, re.I)
        return '%s/%s.%s' % (self.base, number, 'm3u8' if what == 'list' else ending.group(1).lower() if ending else 'ts')

    def rewrite(self, text, final, channel):
        """A playlist whose addresses lead through the relay. Pieces that are locked are left to Kodi, which has the key."""
        lines = text.replace('\r\n', '\n').split('\n')
        apart = any(l.startswith('#EXT-X-MEDIA:') and 'TYPE=AUDIO' in l and 'URI=' in l for l in lines)        # picture and sound each have a playlist
        out, child, locked = [], False, False
        for line in lines:
            line = line.strip()
            if line.startswith('#'):
                if line.startswith('#EXT-X-STREAM-INF:'):
                    child = True
                elif line.startswith('#EXT-X-KEY:'):
                    locked = 'METHOD=NONE' not in line
                if line.startswith(('#EXT-X-MEDIA:', '#EXT-X-I-FRAME-STREAM-INF:')):
                    line = re.sub(r'URI="([^"]+)"', lambda m: 'URI="%s"' % self.name(urljoin(final, m.group(1)), 'list', self.channel(channel.start, urljoin(final, m.group(1)), apart, channel)), line)
                else:
                    line = re.sub(r'URI="([^"]+)"', lambda m: 'URI="%s"' % urljoin(final, m.group(1)), line)
            elif line:
                line = urljoin(final, line)
                if child:
                    line, child = self.name(line, 'list', self.channel(channel.start, line, apart, channel)), False
                elif not locked:
                    line = self.name(line, 'piece', channel)
            out.append(line)
        return '\n'.join(out)

    def channel(self, start, address, only=False, parent=None):
        """The Channel of a playlist: the same one each time Kodi reads that playlist again, a new one each time the channel is started."""
        with self.lock:
            found = self.channels.get((start, address)) or Channel(start, only)
            if parent and not found.host:
                found.host, found.headers = parent.host, parent.headers
            self.channels[start, address] = found
            self.channels.move_to_end((start, address))
            while len(self.channels) > 200:
                self.channels.popitem(last=False)
        return found

    def answer(self, request, body=True):
        request.begun = False
        path, _, query = request.path.partition('?')
        parts = path.split('/')
        try:
            if len(parts) != 3 or parts[1] != self.key:
                return request.send_error(404)
            if parts[2] == 'open.m3u8' and '&u=' in query:
                start, _, address = query.partition('&u=')
                address = unquote(address)
                channel = self.channel(start, address)
                if not re.match(r'https?://', address, re.I):
                    return self.local(request, address, channel, body)
                channel.host = urlsplit(address).hostname or ''
                channel.headers = {name: request.headers[name] for name in PASS_ON if request.headers.get(name) and name != 'Range'}
                try:
                    return self.fetch(request, address, 'list', channel, body, FIRST)
                except (OSError, http.client.HTTPException) as error:       # also a refusal: Kodi asks in its own way, without the relay
                    if request.begun or isinstance(error, (BrokenPipeError, ConnectionAbortedError)):
                        raise
                    self.log('Kodi TV live: opened without the relay (%s)' % type(error).__name__)
                    request.send_response(302)
                    request.send_header('Location', address)
                    request.send_header('Content-Length', '0')
                    return request.end_headers()
            number = parts[2].partition('.')[0]
            with self.lock:
                known = self.known.get(number)
                if known:
                    self.known.move_to_end(number)      # a playlist that is still read is never forgotten
            if known is None:
                return request.send_error(404)
            self.fetch(request, known[0], known[1], known[2], body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass                        # Kodi has stopped or gone to another channel
        except urllib.error.HTTPError as error:
            request.send_error(error.code if 400 <= error.code < 600 else 502)
        except Exception as error:      # noqa: BLE001 - Kodi asks again, as it does for the channel's own server
            self.log('Kodi TV live: %s' % type(error).__name__)
            if not getattr(request, 'begun', False):
                try:
                    request.send_error(502)
                except OSError:
                    pass

    def local(self, request, path, channel, body):
        path = Path(path).resolve()
        if self.folder is None or self.folder not in path.parents or path.suffix != '.m3u8':
            return request.send_error(404)
        self.send_list(request, path.read_text(encoding='utf-8'), '', channel, body)

    def send_list(self, request, text, final, channel, body):
        data = self.rewrite(text, final, channel).encode()
        request.begun = True
        request.send_response(200)
        request.send_header('Content-Type', 'application/vnd.apple.mpegurl')
        request.send_header('Content-Length', str(len(data)))
        request.end_headers()
        if body:
            request.wfile.write(data)

    def fetch(self, request, address, what, channel, body, timeout=TIMEOUT):
        headers = {name: request.headers[name] for name in PASS_ON if request.headers.get(name)}
        headers.update(channel.headers)
        if urlsplit(address).hostname != channel.host:          # a key to one server is not for another
            headers = {name: value for name, value in headers.items() if name not in ('Cookie', 'Authorization')}
        if what == 'list':
            headers.pop('Range', None)
        with self.lines.open(address, headers, timeout) as answer:
            if what == 'list':
                head = answer.read(64)
                if not head.lstrip(b'\xef\xbb\xbf \r\n').startswith(b'#EXTM3U'):
                    raise NotAPlaylist
                text = (head + answer.read(4 << 20)).decode('utf-8-sig', 'replace')
                answer.read(1)          # the end: the connection can be used again
                return self.send_list(request, text, answer.geturl(), channel, body)
            head = b''
            while len(head) < LOOK:
                more = answer.read(LOOK - len(head))
                if not more:
                    break
                head += more
            changer = channel.changer(head) if answer.status == 200 else None
            request.begun = True
            request.send_response(answer.status)
            size = None if changer else answer.headers.get('Content-Length')
            for name in ('Content-Type',) if changer else ('Content-Type', 'Content-Range', 'Accept-Ranges'):
                if answer.headers.get(name):
                    request.send_header(name, answer.headers[name])
            request.send_header(*(('Content-Length', size) if size else ('Transfer-Encoding', 'chunked')))
            request.end_headers()
            if not body:
                return
            if changer and channel.breaks == 1:
                self.log('Kodi TV live: an ad with its own tracks; it goes on as the show')
            before, request.close_connection = request.close_connection, True       # until the whole piece is out: Kodi must not take half of one for all of it
            while head:
                part = changer.feed(head) if changer else head
                if part:
                    request.wfile.write(part if size else b'%x\r\n%s\r\n' % (len(part), part))
                head = answer.read(65536)
            if not size:
                request.wfile.write(b'0\r\n\r\n')
            request.close_connection = before


EAR = None


def listen(xbmc):
    """Before a channel is started: hear it when Kodi gives up on it. The Live page waited 12 to 16 s for a picture also when Kodi had said no after half a second."""
    global EAR

    class Ear(xbmc.Player):
        wrong, other = False, False

        def onPlayBackStopped(self):        # Kodi says only this to an app, also when it could not open a thing (onPlayBackError never comes)
            self.wrong = not self.other
    try:
        EAR = Ear()
        EAR.other = bool(EAR.isPlaying())           # the end of another video that still plays is no answer: then it waits, as before
    except Exception:       # then it waits, as before
        EAR = None


def gave_up(xbmc):
    """True when Kodi could not open it. Kodi's own "Playback failed" window goes: it lay over the next source for 10 s and took the remote's keys, and the page has a card for this."""
    if not (EAR and EAR.wrong):
        return False
    xbmc.executebuiltin('Dialog.Close(okdialog,true)')
    return True


def run(xbmcgui, log, folder):
    """Start the relay and tell the pages where it is."""
    relay = Relay(log, folder)
    xbmcgui.Window(10000).setProperty(PROPERTY, relay.base)
    return relay
