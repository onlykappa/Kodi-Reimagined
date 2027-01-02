"""Before a build Google is asked whether it accepts the app's sign-in (google_client_check.py). Here a stand-in answers; nothing goes to Google."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import http.server
import threading
import unittest
import urllib.parse
from pathlib import Path

import google_client_check as check

ROOT = Path(__file__).resolve().parents[1]
ID, SECRET = 'made-up-id', 'made_up_secret'


class StandIn(http.server.BaseHTTPRequestHandler):
    answer, asked = (400, b'{}'), []

    def log_message(self, *args):
        pass

    def do_POST(self):
        self.asked.append(urllib.parse.parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode()))
        self.send_response(self.answer[0])
        self.send_header('Content-Length', str(len(self.answer[1])))
        self.end_headers()
        self.wfile.write(self.answer[1])


class Check(unittest.TestCase):
    def setUp(self):
        StandIn.asked.clear()
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), StandIn)
        threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .05}, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.address = 'http://127.0.0.1:%d/token' % server.server_address[1]

    def told(self, status, body, client=ID, secret=SECRET):
        StandIn.answer = (status, body)
        code, line = check.check(client, secret, lambda *pair: check.ask(*pair, address=self.address, timeout=5))
        self.assertNotIn(ID, line)
        self.assertNotIn(SECRET, line)
        return code, line

    def test_a_known_app_goes_on(self):
        code, line = self.told(400, b'{"error": "invalid_grant", "error_description": "Malformed auth code."}', client=ID + '\r\n')
        self.assertEqual((code, line), (0, 'Google Drive: Google accepts this app.'))
        self.assertEqual((StandIn.asked[0]['client_id'], StandIn.asked[0]['client_secret']), ([ID], [SECRET]))      # without the line break

    def test_a_wrong_secret_is_red(self):
        code, line = self.told(401, b'{"error": "invalid_client", "error_description": "private words"}')
        self.assertEqual(code, 1)
        self.assertIn("::error::Google does not accept this app's secret", line)
        self.assertNotIn('private words', line)

    def test_anything_else_is_only_a_warning(self):
        for status, body in ((500, b'<html>made-up-id</html>'), (400, b'{"error": "made_up_secret"}'), (200, b'{}'), (400, b'["x"]'), (429, b'{"error": "rate_limit"}')):
            code, line = self.told(status, body)
            self.assertEqual((code, line.startswith('::warning::')), (0, True), body)

    def test_no_answer_is_only_a_warning(self):
        def away(*_):
            raise OSError('no network for made_up_secret')
        code, line = check.check(ID, SECRET, away)
        self.assertEqual((code, line.startswith('::warning::')), (0, True))
        self.assertNotIn(SECRET, line)

    def test_without_both_values_nothing_is_asked(self):
        for pair in ((None, None), ('', SECRET), (ID, ' \r\n')):
            self.assertEqual(self.told(401, b'{"error": "invalid_client"}', *pair)[0], 0)
        self.assertEqual(StandIn.asked, [])

    def test_all_three_builds_ask_before_they_build(self):
        for name, built in (('.github/workflows/import-review.yml', 'build_customized_ipa.py --app'), ('.github/workflows/windows-package.yml', 'windows_package_probe.py\n'),
                            ('migration/android/private-build/android-test-build.yml', 'scripts/android_payload.py --apk')):
            text = (ROOT / name).read_text(encoding='utf-8')
            self.assertEqual(text.count('-B scripts/google_client_check.py'), 1, name)
            self.assertLess(text.index('google_client_check.py'), text.rindex(built), name)


if __name__ == '__main__':
    unittest.main()
