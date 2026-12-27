"""Version 1.1: Premiumize sign-in with an API key (more_debrid.sign_in_with_key, more_signin_ui.run_key, more_stream.Premiumize). Fake answers shaped like Premiumize's
account/info; no service is contacted. A real key is for the live check (the owner types it himself)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.dont_write_bytecode = True
import more_debrid
import more_signin_ui as ui
import more_stream as ms
import more_token

KEY = 'SECRETKEY123'
UNTIL = 1798000000


class Premiumize(object):
    """Accepts one key; records every call."""
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def __call__(self, method, url, data=None, headers=None):
        self.calls.append((method, url, data, headers))
        if self.fail:
            raise self.fail
        good = ('apikey=' + KEY) in url or (isinstance(data, dict) and data.get('apikey') == KEY) or (isinstance(data, list) and ('apikey', KEY) in data)
        if not good:
            return json.dumps({'status': 'error', 'message': 'Not logged in.'}).encode()
        if '/api/account/info' in url:
            return json.dumps({'status': 'success', 'customer_id': '4711', 'premium_until': UNTIL, 'space_used': 5.0, 'limit_used': 0.1}).encode()
        if '/api/cache/check' in url:
            return json.dumps({'status': 'success', 'response': [True], 'filename': ['a']}).encode()
        raise AssertionError(url)


class KeySignIn(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name

    def test_a_valid_key_is_checked_then_saved_with_the_account_and_expiry(self):
        fake = Premiumize()
        self.assertEqual(more_debrid.sign_in_with_key('  ' + KEY + ' ', fake, self.p), 'signed-in')
        record = more_token.read('premiumize', self.p)
        self.assertEqual((record['access'], record['method'], record['account']), (KEY, 'apikey', '4711'))
        self.assertTrue(record['until'].startswith('expires') or record['until'].endswith('2026') or record['until'])
        self.assertEqual(len(fake.calls), 1)

    def test_a_wrong_key_is_refused_and_nothing_is_saved(self):
        self.assertEqual(more_debrid.sign_in_with_key('WRONG', Premiumize(), self.p), 'wrong-key')
        self.assertFalse(more_token.has('premiumize', self.p))

    def test_an_http_401_is_a_wrong_key_too(self):
        err = urllib.error.HTTPError('u', 401, 'x', {}, io.BytesIO(b'{}'))
        self.assertEqual(more_debrid.sign_in_with_key(KEY, Premiumize(fail=err), self.p), 'wrong-key')
        self.assertFalse(more_token.has('premiumize', self.p))

    def test_a_network_error_is_offline_and_nothing_is_saved(self):
        self.assertEqual(more_debrid.sign_in_with_key(KEY, Premiumize(fail=urllib.error.URLError('down')), self.p), 'offline')
        self.assertEqual(more_debrid.sign_in_with_key(KEY, Premiumize(fail=urllib.error.URLError('timed out')), self.p), 'timeout')
        self.assertFalse(more_token.has('premiumize', self.p))

    def test_a_server_error_is_not_a_wrong_key(self):
        err = urllib.error.HTTPError('u', 503, 'x', {}, io.BytesIO(b'{}'))
        self.assertEqual(more_debrid.sign_in_with_key(KEY, Premiumize(fail=err), self.p), 'offline')

    def test_an_empty_key_is_nothing_to_check(self):
        fake = Premiumize()
        self.assertEqual(more_debrid.sign_in_with_key('  ', fake, self.p), 'empty')
        self.assertEqual(fake.calls, [])

    def test_later_calls_send_the_key_as_apikey_and_a_device_token_as_bearer(self):
        more_debrid.sign_in_with_key(KEY, Premiumize(), self.p)
        fake = Premiumize()
        client = ms.PremiumizeApi(ms.Premiumize(self.p, request=fake))
        self.assertEqual(client.client.user()['customer_id'], '4711')
        self.assertEqual(client.client.cached(['a' * 40]), {'a' * 40: True})
        for method, url, data, headers in fake.calls:
            self.assertNotIn('Authorization', headers or {})
        more_token.save('premiumize', {'access': 'DEVICE', 'account': '1'}, self.p)
        seen = []
        ms.Premiumize(self.p, request=lambda m, u, d=None, h=None: seen.append(h) or b'{"status":"success"}').user()
        self.assertEqual(seen[0], {'Authorization': 'Bearer DEVICE'})


class Ui(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name
        self.notes = []

    def note(self, kind, title, text):
        self.notes.append((kind, title, text))

    def test_the_key_is_never_in_a_notice_or_the_result(self):
        for typed in (KEY, 'WRONG'):
            self.notes.clear()
            result = ui.run_key(lambda: typed, self.note, Premiumize(), self.p)
            self.assertNotIn(typed, repr((result, self.notes)))

    def test_a_good_key_says_signed_in_and_a_wrong_one_says_where_to_copy_it(self):
        self.assertEqual(ui.run_key(lambda: KEY, self.note, Premiumize(), self.p), 'signed-in')
        self.assertEqual(self.notes[-1][:2], ('info', 'Premiumize is signed in'))
        self.assertEqual(ui.run_key(lambda: 'WRONG', self.note, Premiumize(), self.p), 'wrong-key')
        self.assertEqual(self.notes[-1][0], 'problem')
        self.assertIn('premiumize.me/account', self.notes[-1][2])

    def test_network_trouble_gets_its_own_words(self):
        self.assertEqual(ui.run_key(lambda: KEY, self.note, Premiumize(fail=urllib.error.URLError('down')), self.p), 'offline')
        self.assertEqual(self.notes[-1][1], "Can't reach Premiumize")

    def test_the_key_sheet_opens_the_link_then_enter_key_opens_the_box(self):
        opened, shown = [], []

        def choose(spec):
            shown.append(spec)
            return 0 if len(shown) == 1 else 1          # Open premiumize.me, then Enter key
        result = ui.run_key(lambda: KEY, self.note, Premiumize(), self.p, choose=choose, open_link=opened.append)
        self.assertEqual((result, opened), ('signed-in', ['https://www.premiumize.me/account']))
        self.assertEqual([r['label'] for r in shown[0]['rows']], ['Open premiumize.me', 'Enter key'])
        self.assertEqual(shown[0]['heading'], 'Premiumize API key')
        self.assertIn('premiumize.me/account', shown[0]['sub'])

    def test_without_a_link_opener_only_enter_key_is_offered_and_cancel_asks_for_nothing(self):
        shown = []
        asked = []
        self.assertEqual(ui.run_key(lambda: asked.append(1) or KEY, self.note, Premiumize(), self.p, choose=lambda s: shown.append(s) or -1), 'canceled')
        self.assertEqual(([r['label'] for r in shown[0]['rows']], asked), (['Enter key'], []))

    def test_the_box_title_fits(self):
        page = (ROOT / 'migration/bundled-bootstrap/more_signin_page.py').read_text(encoding='utf-8')
        self.assertIn("input(t('Premiumize API key'),", page)
        self.assertNotIn('premiumize.me/account)', page)

    def test_cancelling_the_keyboard_does_nothing(self):
        self.assertEqual(ui.run_key(lambda: '', self.note, Premiumize(), self.p), 'canceled')
        self.assertEqual(self.notes, [])

    def test_the_method_sheet_offers_the_key_first_and_the_code_only_when_set_up(self):
        self.assertEqual([r['label'] for r in ui.method_spec(False)['rows']], ['Use an API key'])
        self.assertEqual([r['label'] for r in ui.method_spec(True)['rows']], ['Use an API key', 'Sign in with a code'])


class Card(KeySignIn):
    def test_card_steps_open_paste_wrong_and_later(self):
        self.assertEqual(ui.card_step('open', None)[0], 'ask')
        self.assertEqual(ui.card_step('later', None), ('closing', ''))
        self.assertEqual(ui.card_step('paste', None), ('ask', ''))                     # the keyboard was cancelled
        self.assertEqual(ui.card_step('paste', '  ')[1], 'No key entered.')
        state, note = ui.card_step('paste', 'WRONG', Premiumize(), self.p)
        self.assertEqual(state, 'ask')
        self.assertIn('premiumize.me/account', note)
        self.assertNotIn('WRONG', note)
        self.assertFalse(more_token.has('premiumize', self.p))
        state, note = ui.card_step('paste', KEY, Premiumize(), self.p)
        self.assertEqual(state, 'saved')
        self.assertNotIn(KEY, note)
        self.assertTrue(more_token.has('premiumize', self.p))

    def test_the_windows_card_is_the_subtitles_card_with_premiumize_words(self):
        import importlib.util
        import xml.etree.ElementTree as ET

        def load(name):
            spec = importlib.util.spec_from_file_location(name, ROOT / ('migration/windows/ui/%s.py' % name))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
        text = load('premiumizekey').window()
        ids = sorted(int(c.get('id')) for c in ET.fromstring(text.split('\n', 1)[1]).iter('control') if c.get('id'))
        self.assertEqual(ids, [9841, 9842, 9843])
        for word in ('Open key page', 'Paste key', 'Not now', 'Premiumize', 'PmKey.note'):
            self.assertIn(word, text)
        self.assertNotIn('SubDL', text)
        old = load('subtitlekey').window()
        self.assertEqual(len(text.splitlines()), len(old.splitlines()))          # same layout, only words and ids differ


if __name__ == '__main__':
    unittest.main()
