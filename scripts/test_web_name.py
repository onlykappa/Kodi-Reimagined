"""Every request to a server on the internet carries a name (web_name): a file host refuses Python's own with 403 (iPhone log 2026-12-29). Run: python scripts/test_web_name.py"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import http.server
import pathlib
import re
import sys
import threading
import unittest
import urllib.error
import urllib.request
import shared_files

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIB = shared_files.LIB
sys.path.insert(0, str(LIB))
import web_name       # noqa: E402

WHERE = ('migration/bundled-bootstrap', 'migration/windows', 'migration/import-overlays/plugin.video.kodi.ios.watch')

# (file, how many) : requests that never leave the home, or whose name is set a few lines higher
KNOWN = {
    'cast.py': (3, 'the TV at home'),
    'bundled-bootstrap/cast.py': (2, 'our own server on this device'),
    'network_scan.py': (2, 'devices at home'),
    'tracks.py': (2, 'our own server on this device'),
    'elementum_download.py': (3, 'the engine on this device'),
    'notices.py': (2, 'the engine on this device'),
    'peer_download.py': (1, 'the engine on this device'),
    'engine_reload.py': (1, 'the engine on this device'),
    'engine_hold.py': (1, 'the engine on this device'),
    'ios_downloaded.py': (1, 'the engine on this device'),
    'web_name.py': (2, 'the helper itself'),
    'drive_stream.py': (1, 'opens the request it is given'),
    'p2p_direct.py': (1, 'the engine on this device'),
    'ios_search.py': (1, 'the opener below it names it'),
    'drive_proxy.py': (4, 'our own server on this device, and Google Drive with its own sign-in'),
    'remote_media.py': (3, 'our own server on this device; _lead and _relay, whose real request _open_remote names'),
    'ios_watch_dialog.py': (1, 'named a line higher'),
}


def nameless(source):
    """The lines of `source` that send a request without a name."""
    tree = ast.parse(source)
    made = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and ast.unparse(n.value.func).lower().endswith('request')
            for t in n.targets if isinstance(t, ast.Name)}
    out = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        last = getattr(n.func, 'attr', getattr(n.func, 'id', ''))
        if last not in ('urlopen', 'Request', 'request'):
            continue
        name, text = ast.unparse(n.func), ast.unparse(n)
        first = n.args[0] if n.args else None
        if name.startswith('web_name.') or "__import__('web_name')" in name or 'User-Agent' in text or '127.0.0.1' in text or 'web_name.' in text:
            continue
        if last == 'urlopen' and not (isinstance(first, ast.Name) and first.id in made or isinstance(first, ast.Call) and ast.unparse(first.func).endswith('Request')):
            out.append(n.lineno)
        elif last == 'Request' or last == 'request' and isinstance(first, ast.Constant) and first.value in ('GET', 'HEAD', 'POST') and 'conn' in name:
            out.append(n.lineno)
    return sorted(out)


class Sources(unittest.TestCase):
    def test_no_new_nameless_request(self):
        wrong = []
        for where in WHERE:
            for path in sorted(shared_files.path(where).rglob('*.py')):
                source = path.read_text(encoding='utf-8')
                lines = nameless(source) if re.search(r'urlopen\(|equest\(', source) else []
                known = KNOWN.get('/'.join(shared_files.name_of(path).split('/')[1:])) or KNOWN.get(path.name) or (0, '')
                if len(lines) != known[0]:
                    wrong.append('%s: lines %s, known %d' % (shared_files.name_of(path), lines, known[0]))
        self.assertEqual(wrong, [], 'send it with web_name.request / web_name.urlopen (or count it in KNOWN when it stays at home)')

    def test_the_check_sees_one(self):
        self.assertEqual(nameless("import urllib.request\nurllib.request.urlopen(url, timeout=3)\n"), [2])
        self.assertEqual(nameless("r = urllib.request.Request(url, headers={'Range': 'bytes=0-1'})\nurllib.request.urlopen(r)\n"), [1])
        self.assertEqual(nameless("connection.request('GET', path)\n"), [1])
        self.assertEqual(nameless("r = web_name.request(url)\nurllib.request.urlopen(r)\nweb_name.urlopen(url)\n"), [])


class Names(unittest.TestCase):
    def test_ours_only_when_nobody_gave_one(self):
        self.assertEqual(web_name.request('https://files.example.com/a.mkv').get_header('User-agent'), 'KodiReimagined')
        for theirs in ('User-Agent', 'user-agent', 'USER-AGENT'):
            self.assertEqual(web_name.request('https://files.example.com/a.mkv', headers={theirs: 'Theirs/1'}).get_header('User-agent'), 'Theirs/1')
        made = web_name.request('https://files.example.com/a', data=b'x', headers={'Range': 'bytes=0-1'}, method='PUT')
        self.assertEqual((made.get_method(), made.data, made.get_header('Range')), ('PUT', b'x', 'bytes=0-1'))

    def test_the_copied_google_sign_in_writes_the_same_name(self):
        source = (LIB / 'google_direct.py').read_text(encoding='utf-8')      # copied alone into the Drive add-on, so it cannot import web_name
        self.assertIn("'User-Agent': '%s'" % web_name.NAME, source)
        self.assertNotIn('import web_name', source)

    def test_devices_at_home_get_none(self):
        for url in ('http://127.0.0.1:9/a', 'http://localhost/a', 'http://192.168.1.4:8060/', 'http://10.0.0.2/', 'http://tv.local/', 'http://[::1]/', 'http://router/'):
            self.assertFalse(web_name.request(url).has_header('User-agent'), url)
        self.assertEqual(web_name.request('http://8.8.8.8/').get_header('User-agent'), 'KodiReimagined')

    def test_the_first_bytes_of_a_file_are_asked_by_name(self):
        """The host of the log: no file for Python's own name, the film for ours; the link's own name is kept."""
        import remote_media
        seen = []

        def host(request, timeout):
            seen.append(request.get_header('User-agent'))
            if not seen[-1]:
                raise urllib.error.HTTPError(request.full_url, 403, 'error code: 1010', {}, None)
            return Film()

        class Film:
            status = 206

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                return b'x' * n
        self.assertIsNotNone(remote_media.first_byte('https://files.example.com/a.mkv', tries=1, open_url=host))
        self.assertIsNotNone(remote_media.first_byte('https://files.example.com/a.mkv|User-Agent=Theirs', tries=1, open_url=host))
        self.assertEqual(seen, ['KodiReimagined', 'Theirs'])

    def test_a_refusal_stays_one(self):
        class Refuses(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_error(403)

            def log_message(self, *a):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Refuses)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with self.assertRaises(urllib.error.HTTPError) as caught:
                web_name.urlopen('http://127.0.0.1:%d/a' % server.server_port, timeout=5)
            self.assertEqual(caught.exception.code, 403)
            caught.exception.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    unittest.main()
