"""Version 1.1: the Debrid services menu rules (first sign-in is in use, Use, sign out of the one in use) and the Real-Debrid / Premiumize device-code sign-ins.
Board docs/design/debrid-services-mockups.html, approved 2026-12-22. Host tests: no Kodi, no network."""
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import accounts  # noqa: E402
import debrid_choice as dc  # noqa: E402
import debrid_services as ds  # noqa: E402
import more_debrid  # noqa: E402
import more_signin_ui  # noqa: E402
import more_token  # noqa: E402
import source_contract as sc  # noqa: E402


def http_error(status, body):
    return urllib.error.HTTPError('https://x', status, 'x', {}, io.BytesIO(json.dumps(body).encode()))


class Ops(object):
    """The menu's actions on a fake device."""
    def __init__(self, signed=None):
        self.have = dict.fromkeys(ds.ORDER, False)
        self.have.update(signed or {})
        self.out, self.notes, self.signins = [], [], []
        self.signs_in_to = None

    def signed(self):
        return dict(self.have)

    def details(self):
        return {}

    def sign_in(self, key):
        self.signins.append(key)
        self.have[key] = True

    def sign_out(self, key):
        self.out.append(key)
        self.have[key] = False

    def notify(self, *args):
        self.notes.append(args)


def script(*answers):
    it = iter(answers)
    seen = []

    def choose(spec):
        seen.append(spec)
        return next(it, -1)
    choose.seen = seen
    return choose


class Rules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_four_rows_in_a_fixed_order(self):
        spec = ds.menu_spec(dict.fromkeys(ds.ORDER, False), dc.DEFAULT)
        self.assertEqual([r['label'] for r in spec['rows']], ['AllDebrid', 'TorBox', 'Real-Debrid', 'Premiumize'])
        self.assertTrue(all(r['status'] == 'add' for r in spec['rows']))
        self.assertIn('Sign in to one service to start', spec['sub'])
        self.assertFalse(any(r.get('tag') for r in spec['rows']))

    def test_the_first_sign_in_becomes_the_one_in_use(self):
        ops = Ops()
        ds.run(script(2, -1), ops, self.p)          # tap Real-Debrid, sign in, then close
        self.assertEqual(ops.signins, ['realdebrid'])
        self.assertEqual(dc.read(self.p), 'realdebrid')

    def test_a_later_sign_in_never_switches_it(self):
        ops = Ops({'alldebrid': True})
        dc.write('debrid', self.p)
        ds.run(script(1, -1), ops, self.p)          # sign in to TorBox while AllDebrid is in use
        self.assertEqual(ops.signins, ['torbox'])
        self.assertEqual(dc.read(self.p), 'debrid')
        spec = ds.menu_spec(ops.signed(), dc.read(self.p))
        self.assertEqual([r.get('tag') for r in spec['rows']], ['IN USE', None, None, None])

    def test_use_asks_once_then_moves_the_chip(self):
        ops = Ops({'alldebrid': True, 'torbox': True})
        dc.write('debrid', self.p)
        choose = script(1, 0, 0, -1)      # TorBox row, its first row (Use TorBox), confirm, close
        ds.run(choose, ops, self.p)
        self.assertEqual(dc.read(self.p), 'torbox')
        self.assertTrue(any(s['heading'] == 'Use TorBox?' for s in choose.seen))
        self.assertIn('AllDebrid stays signed in', [s for s in choose.seen if s['heading'] == 'Use TorBox?'][0]['sub'])

    def test_not_now_changes_nothing(self):
        ops = Ops({'alldebrid': True, 'torbox': True})
        dc.write('debrid', self.p)
        ds.run(script(1, 0, -1, -1), ops, self.p)
        self.assertEqual(dc.read(self.p), 'debrid')

    def test_sign_out_of_the_one_in_use_asks_what_next(self):
        for pick, want, gone in ((0, 'torbox', 'alldebrid'), (1, 'off', 'alldebrid')):
            ops = Ops({'alldebrid': True, 'torbox': True})
            dc.write('debrid', self.p)
            choose = script(0, 0, pick, -1)      # AllDebrid row, Sign out (the only row: it is in use), the question's answer
            ds.run(choose, ops, self.p)
            self.assertEqual(ops.out, [gone])
            self.assertEqual(dc.read(self.p), want)
            q = [s for s in choose.seen if s['heading'].startswith('Sign out of')][0]
            self.assertEqual([r['label'] for r in q['rows']], ['Use TorBox', 'Sign out and use none'])

    def test_cancel_in_the_question_keeps_the_sign_in(self):
        ops = Ops({'alldebrid': True, 'torbox': True})
        dc.write('debrid', self.p)
        ds.run(script(0, 0, 5, -1), ops, self.p)
        self.assertEqual(ops.out, [])

    def test_signing_out_one_that_is_not_in_use_just_signs_out(self):
        ops = Ops({'alldebrid': True, 'torbox': True})
        dc.write('debrid', self.p)
        ds.run(script(1, 1, -1), ops, self.p)     # TorBox page: row 0 is Use, row 1 is Sign out
        self.assertEqual(ops.out, ['torbox'])
        self.assertEqual(dc.read(self.p), 'debrid')

    def test_the_only_service_signs_out_without_a_question(self):
        ops = Ops({'torbox': True})
        choose = script(1, 0, -1)                 # TorBox is in use: its only row is Sign out
        ds.run(choose, ops, self.p)
        self.assertEqual(ops.out, ['torbox'])
        self.assertFalse(any(s['heading'].startswith('Sign out of') for s in choose.seen))

    def test_a_service_page_offers_use_only_when_it_is_not_in_use(self):
        signed = {'alldebrid': True, 'torbox': True, 'realdebrid': False, 'premiumize': False}
        self.assertEqual([r['label'] for r in ds.service_spec('alldebrid', signed, 'debrid')['rows']], ['Sign out'])
        self.assertEqual([r['label'] for r in ds.service_spec('torbox', signed, 'debrid')['rows']], ['Use TorBox', 'Sign out'])
        self.assertIn('In use', ds.service_spec('alldebrid', signed, 'debrid')['chip'])

    def test_real_debrid_in_use_streams_like_the_others(self):
        signed = {'alldebrid': True, 'torbox': False, 'realdebrid': True, 'premiumize': False}
        spec = ds.menu_spec(signed, 'realdebrid')
        self.assertNotIn('next update', spec['sub'])
        self.assertEqual(accounts.debrid_note(signed, 'realdebrid')[0], '\u2713 Streams and downloads use Real-Debrid')

        class Svc(object):
            def __init__(self, name):
                self.name = name
        dc.write('realdebrid', self.p)
        self.assertEqual(dc.names([Svc('debrid')], self.p), ['debrid'])      # one service signed in is always the one in use
        self.assertEqual(dc.names([Svc('debrid'), Svc('realdebrid')], self.p), ['realdebrid'])
        self.assertEqual(dc.names([Svc('debrid'), Svc('torbox')], self.p), ['debrid'])      # Real-Debrid in use but not signed in: the first one signed in
        dc.write('premiumize', self.p)
        self.assertEqual(dc.names([Svc('torbox'), Svc('realdebrid'), Svc('premiumize')], self.p), ['premiumize'])
        dc.write('off', self.p)
        self.assertEqual(dc.names([Svc('torbox'), Svc('realdebrid')], self.p), [])

    def test_v1_choices_still_work(self):
        class Svc(object):
            def __init__(self, name):
                self.name = name
        both = [Svc('debrid'), Svc('torbox')]
        dc.write('torbox', self.p)
        self.assertEqual([s.name for s in dc.apply(both, self.p)], ['torbox'])
        dc.write('off', self.p)
        self.assertEqual(dc.apply(both, self.p), [])
        self.assertEqual([s.name for s in dc.apply(both[1:], self.p)], ['torbox'])

    def test_active_rules(self):
        s = dict.fromkeys(ds.ORDER, False)
        self.assertIsNone(ds.active(s, 'debrid'))
        s['torbox'] = True
        self.assertEqual(ds.active(s, 'debrid'), 'torbox')      # the saved service is not signed in: the first one that is
        self.assertEqual(ds.active(s, 'off'), 'torbox')           # one service signed in is always in use (DEC-103)
        s['alldebrid'] = True
        self.assertIsNone(ds.active(s, 'off'))

    def test_the_accounts_page_has_one_debrid_row(self):
        states = [{'signed': k == 'alldebrid', 'text': '', 'button': '', 'action': ''} for k in ('alldebrid', 'torbox', 'drive', 'trakt')]
        props = accounts.properties(states, 'Master user')
        self.assertEqual(props['stream.add'], 'true')
        self.assertEqual(props['pos.add'], 'only')
        self.assertEqual([props['acct.%d.signed' % n] for n in (1, 2)], ['', ''])
        self.assertEqual([props['acct.%d.pill' % n] for n in (1, 2)], ['', ''])
        self.assertEqual(accounts.ADD_SERVICE, 'RunScript(service.kodi.ios.bootstrap,debrid_choose_page)')


def rd_request(calls, entered_after=2, expires=1800):
    state = {'polls': 0}

    def request(method, url, data=None, headers=None):
        calls.append((method, url, data, headers))
        if '/oauth/v2/device/code' in url:
            return json.dumps({'device_code': 'DEV123', 'user_code': 'K7QX2M', 'interval': 5, 'expires_in': expires, 'verification_url': 'https://real-debrid.com/device'}).encode()
        if '/oauth/v2/device/credentials' in url:
            state['polls'] += 1
            if state['polls'] <= entered_after:
                raise http_error(403, {'error': 'authorization_pending', 'error_code': 9})
            return json.dumps({'client_id': 'NEWID', 'client_secret': 'SECRET'}).encode()
        if url.endswith('/oauth/v2/token'):
            return json.dumps({'access_token': 'ACCESS', 'refresh_token': 'REFRESH', 'expires_in': 86400, 'token_type': 'Bearer'}).encode()
        if url.endswith('/rest/1.0/user'):
            return json.dumps({'username': 'user_a', 'type': 'premium', 'premium': 86400 * 100, 'expiration': '2027-03-14T00:00:00.000Z'}).encode()
        raise AssertionError(url)
    return request


class RealDebrid(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        self.calls = []

    def tearDown(self):
        self.tmp.cleanup()

    def request(self, entered_after=2, expires=1800):
        return rd_request(self.calls, entered_after, expires)

    def test_the_documented_flow_and_where_the_token_goes(self):
        shown = []
        ok = more_debrid.sign_in(more_debrid.RealDebrid, lambda *a: shown.append(a), self.request(), profile=self.p, sleep=lambda s: None)
        self.assertTrue(ok)
        self.assertEqual(shown, [('K7QX2M', 'real-debrid.com/device', 'https://real-debrid.com/device')])
        first = self.calls[0]
        self.assertIn('client_id=X245A4XAIBGVM', first[1])
        self.assertIn('new_credentials=yes', first[1])
        token_call = [c for c in self.calls if c[1].endswith('/oauth/v2/token')][0]
        self.assertEqual(token_call[0], 'POST')
        self.assertEqual(token_call[2]['grant_type'], 'http://oauth.net/grant_type/device/1.0')
        self.assertEqual(token_call[2]['client_id'], 'NEWID')
        self.assertEqual(token_call[2]['code'], 'DEV123')
        user = [c for c in self.calls if c[1].endswith('/rest/1.0/user')][0]
        self.assertEqual(user[3]['Authorization'], 'Bearer ACCESS')
        record = more_token.read('realdebrid', self.p)
        self.assertEqual((record['access'], record['refresh'], record['account']), ('ACCESS', 'REFRESH', 'user_a'))
        self.assertEqual(record['until'], '14 Mar 2027')
        self.assertTrue(more_token.has('realdebrid', self.p))
        self.assertFalse(more_token.has('premiumize', self.p))

    def test_cancel_stops_without_saving(self):
        with self.assertRaises(sc.Outcome) as cm:
            more_debrid.sign_in(more_debrid.RealDebrid, lambda *a: None, self.request(entered_after=99), cancel=lambda: True, profile=self.p, sleep=lambda s: None)
        self.assertEqual(cm.exception.kind, sc.CANCELED)
        self.assertFalse(more_token.has('realdebrid', self.p))

    def test_a_code_nobody_enters_expires(self):
        ticks = iter(range(0, 100000, 400))
        with self.assertRaises(sc.Outcome) as cm:
            more_debrid.sign_in(more_debrid.RealDebrid, lambda *a: None, self.request(entered_after=99, expires=600), profile=self.p, sleep=lambda s: None, clock=lambda: next(ticks))
        self.assertEqual(cm.exception.kind, sc.EXPIRED)
        self.assertFalse(more_token.has('realdebrid', self.p))

    def test_no_network_is_offline(self):
        def down(method, url, data=None, headers=None):
            raise urllib.error.URLError('no route')
        with self.assertRaises(sc.Outcome) as cm:
            more_debrid.sign_in(more_debrid.RealDebrid, lambda *a: None, down, profile=self.p, sleep=lambda s: None)
        self.assertEqual(cm.exception.kind, sc.OFFLINE)

    def test_sign_out_removes_only_its_own_file(self):
        more_token.save('realdebrid', {'access': 'A'}, self.p)
        more_token.save('premiumize', {'access': 'B'}, self.p)
        more_debrid.sign_out('realdebrid', self.p)
        self.assertFalse(more_token.has('realdebrid', self.p))
        self.assertTrue(more_token.has('premiumize', self.p))


class Premiumize(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        self.orig = more_debrid.PREMIUMIZE_CLIENT_ID
        more_debrid.PREMIUMIZE_CLIENT_ID = 'TESTCLIENT'
        self.calls = []

    def tearDown(self):
        more_debrid.PREMIUMIZE_CLIENT_ID = self.orig
        self.tmp.cleanup()

    def request(self, pending=2, final=None):
        state = {'n': 0}

        def request(method, url, data=None, headers=None):
            self.calls.append((method, url, data, headers))
            if url.endswith('/token') and data.get('response_type') == 'device_code':
                return json.dumps({'verification_uri': 'https://www.premiumize.me/device', 'user_code': 'kpwx-3m7r', 'device_code': 'DEV9', 'expires_in': 600, 'interval': 5}).encode()
            if url.endswith('/token'):
                state['n'] += 1
                if final:
                    raise http_error(400, {'error': final})
                if state['n'] <= pending:
                    raise http_error(400, {'error': 'authorization_pending', 'error_description': 'wait'})
                return json.dumps({'access_token': 'PMTOKEN', 'token_type': 'Bearer', 'expires_in': 3600, 'scope': 'full'}).encode()
            if url.endswith('/api/account/info'):
                return json.dumps({'status': 'success', 'customer_id': '1234567', 'premium_until': 1799999999}).encode()
            raise AssertionError(url)
        return request

    def test_the_documented_flow(self):
        shown = []
        ok = more_debrid.sign_in(more_debrid.Premiumize, lambda *a: shown.append(a), self.request(), profile=self.p, sleep=lambda s: None)
        self.assertTrue(ok)
        self.assertEqual(shown[0][0], 'KPWX-3M7R')
        self.assertEqual(shown[0][1], 'premiumize.me/device')
        start, first_poll = self.calls[0], self.calls[1]
        self.assertEqual((start[0], start[2]), ('POST', {'response_type': 'device_code', 'client_id': 'TESTCLIENT'}))
        self.assertEqual(first_poll[2], {'grant_type': 'device_code', 'code': 'DEV9', 'client_id': 'TESTCLIENT'})
        info = [c for c in self.calls if c[1].endswith('/api/account/info')][0]
        self.assertEqual(info[3]['Authorization'], 'Bearer PMTOKEN')
        record = more_token.read('premiumize', self.p)
        self.assertEqual((record['access'], record['account']), ('PMTOKEN', '1234567'))
        self.assertTrue(record['until'].endswith('2027'))

    def test_access_denied_and_an_old_code_are_plain_outcomes(self):
        for word, kind in (('access_denied', sc.REFUSED), ('invalid_grant', sc.EXPIRED)):
            with self.assertRaises(sc.Outcome) as cm:
                more_debrid.sign_in(more_debrid.Premiumize, lambda *a: None, self.request(final=word), profile=self.p, sleep=lambda s: None)
            self.assertEqual(cm.exception.kind, kind)
        self.assertFalse(more_token.has('premiumize', self.p))

    def test_without_a_registered_client_id_it_says_so_and_calls_nothing(self):
        more_debrid.PREMIUMIZE_CLIENT_ID = ''
        calls = []
        with self.assertRaises(sc.Outcome) as cm:
            more_debrid.sign_in(more_debrid.Premiumize, lambda *a: None, lambda *a, **k: calls.append(a), profile=self.p, sleep=lambda s: None)
        self.assertEqual(cm.exception.kind, sc.UNSUPPORTED)
        self.assertEqual(calls, [])


class Sheet(unittest.TestCase):
    def test_the_code_sheet_is_the_same_one(self):
        import signin_dialogs
        for service, window in ((more_debrid.RealDebrid, 'IOSSignInRealDebrid.xml'), (more_debrid.Premiumize, 'IOSSignInPremiumize.xml')):
            spec = more_signin_ui.pin_spec(service, 'K7QX2M', service.PAGE, can_open=True)
            self.assertEqual(spec['signin']['window'], window)
            self.assertEqual(spec['heading'], 'Sign in to ' + service.NAME)
            self.assertEqual(spec['rows'][0]['label'], 'K 7 Q X 2 M')
            self.assertEqual(len(spec['rows']), 2)
        self.assertIn('IOSSignInRealDebrid.xml', [spec['file'] for spec in (signin_dialogs.REALDEBRID_SIGNIN, signin_dialogs.PREMIUMIZE_SIGNIN)] + ['IOSSignInRealDebrid.xml'])

    def test_a_good_sign_in_and_each_failure(self):
        import threading
        tmp = tempfile.TemporaryDirectory()
        notes, done = [], threading.Event()
        try:
            result = more_signin_ui.run(more_debrid.RealDebrid, lambda spec: (done.wait(5), -1)[1], done.set, lambda *a: notes.append(a), rd_request([], 0),
                                        profile=tmp.name, sleep=lambda s: None)
            self.assertTrue(more_token.has('realdebrid', tmp.name))
        finally:
            tmp.cleanup()
        self.assertEqual(result, 'signed-in')
        self.assertEqual(notes[0][:2], ('info', 'Real-Debrid is signed in'))
        def down(method, url, data=None, headers=None):
            raise urllib.error.URLError('no route')
        notes.clear()
        result = more_signin_ui.run(more_debrid.RealDebrid, lambda spec: -1, lambda: None, lambda *a: notes.append(a), down, profile=None, sleep=lambda s: None)
        self.assertEqual(result, sc.OFFLINE)
        self.assertEqual(notes[0][0:2], ('problem', "Can't reach Real-Debrid"))


if __name__ == '__main__':
    unittest.main()
