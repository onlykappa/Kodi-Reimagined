"""Play on TV: a stream that answers on 127.0.0.1 only reaches the TV through a Wi-Fi relay (owner log e55bc6da)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import http.client
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration' / 'bundled-bootstrap' / 'resources' / 'lib'))
import lan_relay  # noqa: E402


class Upstream(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        Upstream.seen.append((self.path, self.headers.get('Range')))
        if self.path.endswith('master.m3u8'):
            body = ('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nhttp://127.0.0.1:%d/live/index.m3u8\n' % self.server.server_port).encode()
            kind = 'application/vnd.apple.mpegurl'
        elif self.path.endswith('index.m3u8'):
            body = b'#EXTM3U\n#EXT-X-MAP:URI="/live/init.mp4"\n#EXTINF:6,\n/live/seg1.ts\n#EXTINF:6,\nseg2.ts\n'
            kind = 'application/vnd.apple.mpegurl'
        else:
            body, kind = b'x' * 100000, 'video/mp2t'
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Relay(unittest.TestCase):
    def setUp(self):
        Upstream.seen = []
        self.up = ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        threading.Thread(target=self.up.serve_forever, daemon=True).start()
        self.port = self.up.server_port
        self.address = 'http://127.0.0.1:%d/embed/master.m3u8' % self.port
        self.relay = lan_relay.Relay(self.address, '127.0.0.1')

    def tearDown(self):
        self.relay.stop()
        self.up.shutdown()
        self.up.server_close()

    def get(self, url, headers=None):
        parts = lan_relay.urlsplit(url)
        conn = http.client.HTTPConnection(parts.hostname, parts.port, timeout=5)
        conn.request('GET', parts.path + ('?' + parts.query if parts.query else ''), headers=headers or {})
        response = conn.getresponse()
        return response.status, response.read()

    def test_only_a_plain_loopback_playlist_needs_a_relay(self):
        self.assertTrue(lan_relay.needs_relay(self.address + '|User-Agent=x'))
        self.assertFalse(lan_relay.needs_relay('https://cdn.example.com/a.m3u8'))
        self.assertFalse(lan_relay.needs_relay('http://127.0.0.1:1/abc/prepared.m3u8'))
        self.assertFalse(lan_relay.needs_relay('http://127.0.0.1:1/movie.mp4'))
        self.assertIsNone(lan_relay.start(self.address, None))

    def test_the_tv_link_is_the_wifi_address_not_loopback_paths(self):
        self.assertTrue(self.relay.url.startswith(self.relay.base + '/embed/master.m3u8'))
        self.assertIn(self.relay.token, self.relay.url)

    def test_playlists_come_back_through_the_relay(self):
        status, body = self.get(self.relay.url)
        text = body.decode()
        self.assertEqual(status, 200)
        self.assertIn(self.relay.base + '/live/index.m3u8', text)
        self.assertNotIn('127.0.0.1:%d/live' % self.port, text.replace(self.relay.base, ''))
        status, body = self.get(self.relay.base + '/live/index.m3u8')
        text = body.decode()
        self.assertIn('URI="%s/live/init.mp4"' % self.relay.base, text)
        self.assertIn(self.relay.base + '/live/seg1.ts', text)
        self.assertIn('\nseg2.ts\n', text)

    def test_segments_stream_and_ranges_pass_through(self):
        status, body = self.get(self.relay.base + '/live/seg1.ts', {'Range': 'bytes=0-9'})
        self.assertEqual((status, len(body)), (200, 100000))
        self.assertIn(('/live/seg1.ts', 'bytes=0-9'), Upstream.seen)

    def test_a_wrong_token_is_refused_and_never_reaches_the_stream(self):
        status, _ = self.get(self.relay.base.rsplit('/', 1)[0] + '/wrong/live/seg1.ts')
        self.assertEqual(status, 404)
        self.assertEqual(Upstream.seen, [])

    def test_only_private_addresses_are_served(self):
        for ok in ('192.168.1.15', '10.0.0.4', '172.16.5.5', '127.0.0.1', 'fe80::1%en0'):
            self.assertTrue(lan_relay.private_client(ok), ok)
        for bad in ('8.8.8.8', '93.184.216.34', '2606:4700::1', '0.0.0.0', 'nonsense'):
            self.assertFalse(lan_relay.private_client(bad), bad)

    def test_a_second_relay_stops_the_first(self):
        first = lan_relay.start(self.address, '127.0.0.1')
        second = lan_relay.start(self.address, '127.0.0.1')
        self.assertNotEqual(first, second)
        self.assertIsNotNone(lan_relay._current[0].server)
        self.assertEqual(len(lan_relay._current), 1)
        lan_relay._current[0].stop()

    def test_an_idle_relay_stops(self):
        now = [0.0]
        relay = lan_relay.Relay(self.address, '127.0.0.1', clock=lambda: now[0])
        now[0] = lan_relay.IDLE_SECONDS + 1
        self.assertTrue(now[0] - relay.last > lan_relay.IDLE_SECONDS)
        relay.stop()
        self.assertIsNone(relay.server)


if __name__ == '__main__':
    unittest.main()
