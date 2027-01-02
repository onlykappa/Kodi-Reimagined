"""Android: gives Kodi the one-quality copy of a channel's playlist (live.py _trimmed) from this phone's own address.

As a file the copy never opens here: Kodi takes a local .m3u8 for a list of songs (rig run 51484134192). From an http address it is a stream.
Only this phone can reach it and only that one text is served, for LIFE seconds: the player reads the copy once, when it opens, and takes the
pictures from the channel's own servers. Added by scripts/android_payload.py; not in the iPhone app."""
import http.server
import secrets
import threading
import time

LIFE = 20        # live.py gives the one quality 12 s to start


def serve(path):
    with open(path, 'rb') as stream:
        text = stream.read()
    name = '/%s.m3u8' % secrets.token_hex(8)

    class Copy(http.server.BaseHTTPRequestHandler):
        def do_GET(self, body=True):
            if self.path.split('?')[0] != name:
                return self.send_error(404)
            self.send_response(200)
            self.send_header('Content-Type', 'application/vnd.apple.mpegurl')
            self.send_header('Content-Length', str(len(text)))
            self.end_headers()
            if body:
                self.wfile.write(text)

        def do_HEAD(self):
            self.do_GET(False)

        def log_message(self, *_):
            pass
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Copy)
    server.daemon_threads = True
    server.timeout = 0.5

    def work():
        end = time.monotonic() + LIFE
        while time.monotonic() < end:
            server.handle_request()
        server.server_close()
    threading.Thread(target=work, daemon=True).start()
    return 'http://127.0.0.1:%d%s' % (server.server_port, name)
