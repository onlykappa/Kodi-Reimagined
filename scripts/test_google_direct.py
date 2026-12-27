"""Google Drive sign-in straight from the phone (google_direct.py): PKCE, the one-time page on 127.0.0.1, the trade for tokens, refresh, ownership of tokens and direct-only failure handling. No Google, no Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import json
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import google_direct as gd  # noqa: E402

CFG = ('client-id.apps.example', 'client-secret')


class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t


class Flow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.state = str(Path(self.tmp.name) / 'state.json'); self.clock = Clock(); gd.SESSIONS.clear()
        self.addCleanup(lambda: [gd._close(p) for p in list(gd.SESSIONS)])
    def start(self): return gd.create_pin('googledrive', CFG, self.clock, self.state)
    def visit(self, info, **query):
        base = gd.SESSIONS[info['pin']]['redirect']
        try:
            with urllib.request.urlopen(base + '/?' + urllib.parse.urlencode(query), timeout=5) as r: return r.status, r.read().decode()
        except urllib.error.HTTPError as e: return e.code, e.read().decode()

    def test_the_address_for_safari_carries_pkce_state_and_the_phones_own_return_address(self):
        info = self.start(); q = urllib.parse.parse_qs(urllib.parse.urlsplit(info['url']).query)
        self.assertTrue(info['url'].startswith(gd.AUTH + '?'))
        self.assertEqual(q['client_id'], [CFG[0]]); self.assertEqual(q['code_challenge_method'], ['S256']); self.assertEqual(q['access_type'], ['offline'])
        self.assertTrue(q['redirect_uri'][0].startswith('http://127.0.0.1:')); self.assertEqual(q['scope'][0].split(), gd.SCOPE.split())
        verifier = gd.SESSIONS[info['pin']]['verifier']
        self.assertEqual(q['code_challenge'][0], gd.b64url(hashlib.sha256(verifier.encode()).digest())); self.assertGreaterEqual(len(verifier), 43)
        self.assertNotIn(CFG[1], info['url'])   # the secret never goes to the browser

    def test_an_account_says_whether_it_is_a_direct_sign_in_or_an_older_one_without_naming_its_token(self):
        gd.save_state({'tokens': [gd.fingerprint('REF-NEW')]}, self.state)
        self.assertEqual(gd.sign_in_kind({'access_tokens': {'refresh_token': 'REF-NEW'}}, self.state), 'direct')
        self.assertEqual(gd.sign_in_kind({'access_tokens': {'refresh_token': 'REF-OLD'}}, self.state), 'older')
        self.assertEqual(gd.sign_in_kind({'access_tokens': {}}, self.state), 'unknown')
        self.assertEqual(gd.sign_in_kind(None, self.state), 'unknown')
        self.assertNotIn('REF', gd.sign_in_kind({'access_tokens': {'refresh_token': 'REF-OLD'}}, self.state))

    def test_every_sign_in_asks_only_for_the_apps_own_files_and_there_is_no_choice(self):
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.start()['url']).query)
        self.assertEqual(q['scope'][0].split(), ['https://www.googleapis.com/auth/drive.file'])   # never the whole Drive
        self.assertFalse(hasattr(gd, 'choose_scope'))

    def test_waiting_then_the_answer_is_traded_with_the_verifier_and_saved_as_this_phones_token(self):
        info = self.start(); self.assertEqual(gd.fetch(info, CFG, path=self.state), {})
        sent = []
        status, page = self.visit(info, state=gd.SESSIONS[info['pin']]['state'], code='4/abc')
        self.assertEqual(status, 200); self.assertIn('signed in', page)
        def post(url, fields):
            sent.append((url, fields)); return 200, {'access_token': 'A', 'refresh_token': 'R', 'expires_in': 3599, 'token_type': 'Bearer'}
        tokens = gd.fetch(info, CFG, post=post, now=self.clock, path=self.state)
        url, fields = sent[0]
        self.assertEqual(url, gd.TOKEN); self.assertEqual(fields['code'], '4/abc'); self.assertEqual(fields['grant_type'], 'authorization_code')
        self.assertEqual((fields['client_id'], fields['client_secret']), CFG)
        self.assertTrue(fields['redirect_uri'].startswith('http://127.0.0.1:')); self.assertEqual(hashlib.sha256(fields['code_verifier'].encode()).digest(), gd.base64.urlsafe_b64decode(urllib.parse.parse_qs(urllib.parse.urlsplit(info['url']).query)['code_challenge'][0] + '='))
        self.assertEqual((tokens['access_token'], tokens['refresh_token'], tokens['expires_in']), ('A', 'R', 3599))
        self.assertTrue(gd.owns('R', self.state)); self.assertFalse(gd.owns('someone-elses', self.state))
        self.assertNotIn(info['pin'], gd.SESSIONS)   # the one-time page is gone
        self.assertNotIn('R', Path(self.state).read_text())   # only a fingerprint is kept

    def test_a_visit_with_the_wrong_state_or_no_code_is_ignored(self):
        info = self.start()
        self.assertEqual(self.visit(info, state='wrong', code='x')[0], 400)
        self.assertEqual(self.visit(info, state=gd.SESSIONS[info['pin']]['state'])[0], 400)
        self.assertEqual(gd.fetch(info, CFG, path=self.state), {})

    def test_a_refused_or_incomplete_trade_raises_and_nothing_is_saved(self):
        info = self.start(); self.visit(info, state=gd.SESSIONS[info['pin']]['state'], code='c')
        with self.assertRaises(RuntimeError): gd.fetch(info, CFG, post=lambda u, f: (400, {'error': 'invalid_grant'}), path=self.state)
        self.assertEqual(gd.load_state(self.state).get('tokens'), None)
        info = self.start(); self.visit(info, state=gd.SESSIONS[info['pin']]['state'], code='c')
        with self.assertRaises(RuntimeError): gd.fetch(info, CFG, post=lambda u, f: (200, {'access_token': 'A'}), path=self.state)   # no refresh token

    def test_the_person_saying_no_ends_the_sign_in(self):
        info = self.start(); self.visit(info, state=gd.SESSIONS[info['pin']]['state'], error='access_denied')
        with self.assertRaises(RuntimeError) as c: gd.fetch(info, CFG, path=self.state)
        self.assertIn('access_denied', str(c.exception)); self.assertNotIn(info['pin'], gd.SESSIONS)

    def test_refresh_asks_google_and_a_refusal_carries_its_http_code(self):
        sent = []
        gd.save_state({'tokens': [gd.fingerprint('R')]}, self.state)
        out = gd.refresh('R', CFG, path=self.state, post=lambda u, f: sent.append(f) or (200, {'access_token': 'N', 'expires_in': 3000}))
        self.assertEqual(out, {'access_token': 'N', 'expires_in': 3000}); self.assertEqual(sent[0]['grant_type'], 'refresh_token'); self.assertEqual(sent[0]['refresh_token'], 'R')
        for code in (400, 401, 503):
            with self.assertRaises(urllib.error.HTTPError) as c: gd.refresh('R', CFG, path=self.state, post=lambda u, f, code=code: (code, {'error': 'x'}))
            self.assertEqual(c.exception.code, code)

    def test_failed_attempt_state_does_not_change_the_next_direct_sign_in(self):
        gd.save_state({'began': 1, 'finished': 0}, self.state)
        self.clock.t += 200
        self.assertTrue(self.start()['url'].startswith(gd.AUTH + '?'))

    def test_no_client_in_the_build_has_one_clear_configuration_error(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIsNone(gd.config(str(Path(t) / 'none.json')))
            p = Path(t) / 'c.json'; p.write_text(json.dumps({'client_id': 'a', 'client_secret': ''})); self.assertIsNone(gd.config(str(p)))
            p.write_text(json.dumps({'client_id': 'a', 'client_secret': 'b'})); self.assertEqual(gd.config(str(p)), ('a', 'b'))
        from unittest.mock import patch
        with patch.object(gd, 'config', return_value=None), patch.object(gd, '_post') as post:
            with self.assertRaisesRegex(gd.ConfigError, '^Google Drive sign-in is not configured in this build[.]$'):
                gd.create_pin(path=self.state)
            post.assert_not_called()


if __name__ == '__main__':
    unittest.main()
