"""A Wi-Fi relay for a stream that only answers on this phone (127.0.0.1).

Play on TV hands Apple's player a link. A live HLS stream plays through an add-on's loopback proxy, and a TV that opens
127.0.0.1 opens itself (owner log e55bc6da: the TV connected, asked for nothing, and sat at 0.0 s). The relay listens on the
phone's Wi-Fi address, forwards each request to the loopback stream and rewrites the playlists so every later link comes
back through it. It answers private network addresses only, uses a random path, and stops when nothing has asked for
120 s (a playing TV asks every few seconds) or when the next relay starts.
"""
import ipaddress
import re
import threading
import time
import urllib.request
import web_name
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

LOCAL = ('127.0.0.1', 'localhost', '::1')
IDLE_SECONDS = 120
PLAYLIST_LIMIT = 4 * 1024 * 1024
PASS = ('Content-Type', 'Content-Range', 'Accept-Ranges', 'Cache-Control')
_current = []


def needs_relay(address):
    """A plain HLS link on this phone. The app's own prepared.m3u8 (Drive, Elementum) is read by the converter itself."""
    try:
        parts = urlsplit((address or '').split('|', 1)[0])
    except ValueError:
        return False
    return (parts.scheme == 'http' and (parts.hostname or '').lower() in LOCAL and parts.path.lower().endswith('.m3u8')
            and not parts.path.lower().endswith('prepared.m3u8'))


def private_client(address):
    try:
        ip = ipaddress.ip_address(address.split('%', 1)[0])
    except ValueError:
        return False
    return ip.is_private and not ip.is_unspecified and not ip.is_multicast


def rewrite(text, origin, base):
    """Links to the loopback origin (absolute, or a path from its root) go through the relay; relative ones already do."""
    def fix(link):
        if link.startswith(origin):
            return base + link[len(origin):]
        if link.startswith('/') and not link.startswith('//'):
            return base + link
        return link
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith('#'):
            line = re.sub(r'URI="([^"]+)"', lambda m: 'URI="' + fix(m.group(1)) + '"', line)
        elif stripped:
            line = fix(stripped)
        lines.append(line)
    return '\n'.join(lines) + '\n'


class Relay:
    def __init__(self, address, host, open_url=None, clock=time.monotonic):
        parts = urlsplit(address.split('|', 1)[0])
        if not needs_relay(address) or not host:
            raise ValueError('nothing to relay')
        self.origin = '%s://%s' % (parts.scheme, parts.netloc)
        self.token = uuid.uuid4().hex
        self.open_url = open_url or (lambda url, headers: urllib.request.urlopen(web_name.request(url, headers=headers), timeout=10))
        self.clock, self.last = clock, clock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.0'

            def log_message(self, *args):
                pass

            def do_GET(self):
                owner.serve(self, False)

            def do_HEAD(self):
                owner.serve(self, True)

        self.server = ThreadingHTTPServer((host, 0), Handler)
        self.server.daemon_threads = True
        self.base = 'http://%s:%d/%s' % (host, self.server.server_port, self.token)
        self.url = self.base + (parts.path or '/') + ('?' + parts.query if parts.query else '')
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        while self.server is not None:
            time.sleep(5)
            if self.clock() - self.last > IDLE_SECONDS:
                self.stop()

    def stop(self):
        server, self.server = self.server, None
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except OSError:
                pass

    def serve(self, handler, head):
        self.last = self.clock()
        if not private_client(handler.client_address[0]):
            handler.send_error(403)
            return
        prefix = '/' + self.token
        if not (handler.path == prefix or handler.path.startswith(prefix + '/')):
            handler.send_error(404)
            return
        headers = {'Range': handler.headers['Range']} if handler.headers.get('Range') else {}
        try:
            response = self.open_url(self.origin + handler.path[len(prefix):], headers)
        except Exception:
            handler.send_error(502)
            return
        try:
            kind = (response.headers.get('Content-Type') or '').lower()
            path = urlsplit(handler.path).path.lower()
            if path.endswith('.m3u8') or 'mpegurl' in kind:
                body = rewrite(response.read(PLAYLIST_LIMIT).decode('utf-8', 'replace'), self.origin, self.base).encode('utf-8')
                handler.send_response(200)
                handler.send_header('Content-Type', 'application/vnd.apple.mpegurl')
                handler.send_header('Content-Length', str(len(body)))
                handler.end_headers()
                if not head:
                    handler.wfile.write(body)
                return
            handler.send_response(getattr(response, 'status', 200))
            for name in PASS:
                if response.headers.get(name):
                    handler.send_header(name, response.headers[name])
            if response.headers.get('Content-Length'):
                handler.send_header('Content-Length', response.headers['Content-Length'])
            handler.end_headers()
            while not head:
                chunk = response.read(65536)
                if not chunk:
                    break
                self.last = self.clock()
                handler.wfile.write(chunk)
        except OSError:
            pass
        finally:
            response.close()


def start(address, host):
    """The link to give the TV, or None when this address needs no relay or the phone has no Wi-Fi address."""
    if not host or not needs_relay(address):
        return None
    for old in _current:
        old.stop()
    del _current[:]
    relay = Relay(address, host)
    _current.append(relay)
    return relay.url
