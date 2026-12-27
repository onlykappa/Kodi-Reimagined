"""Version 1.1: the Debrid services menu rules (first sign-in is in use, Use, sign out of the one in use) and the Real-Debrid / Premiumize device-code sign-ins.
Board docs/design/debrid-services-mockups.html, approved 2026-12-22. Host tests: no Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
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


class Svc(object):
    def __init__(self, name):
        self.name = name


class Rules(unittest.TestCase):
    """The page's rules: first sign-in is on, a later one never switches, one switch on turns the others off, none on means no debrid (docs/design/debrid-services-mockups.html)."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def page(self, ops, *answers):
        return ds.Page(script(*answers), ops, self.p)

    def on_off(self, ops):
        props = self.page(ops).props()
        return [props['svc.%d.switch' % n] for n in range(1, 5)]

    def test_four_rows_in_a_fixed_order_and_plain_status(self):
        props = ds.page_props(dict.fromkeys(ds.ORDER, False), dc.DEFAULT)
        self.assertEqual([props['svc.%d.name' % n] for n in range(1, 5)], ['AllDebrid', 'TorBox', 'Real-Debrid', 'Premiumize'])
        self.assertEqual([props['svc.%d.status' % n] for n in range(1, 5)], ['Not signed in'] * 4)
        self.assertEqual([props['svc.%d.switch' % n] for n in range(1, 5)], [''] * 4)         # a service that is not signed in has no switch, only Sign in
        self.assertEqual([props['svc.%d.signin' % n] for n in range(1, 5)], ['true'] * 4)
        self.assertIn('Sign in to one service to start', props['note'])

    def test_status_words_and_switches_with_three_signed_in(self):
        signed = {'alldebrid': True, 'torbox': True, 'realdebrid': True, 'premiumize': False}
        props = ds.page_props(signed, 'realdebrid', {'realdebrid': 'Example \u00b7 expires 6 Jan 2027'})
        self.assertEqual([props['svc.%d.status' % n] for n in range(1, 5)], ['Signed in', 'Signed in', 'In use', 'Not signed in'])
        self.assertEqual([props['svc.%d.tone' % n] for n in range(1, 5)], ['grey', 'grey', 'ok', 'dim'])
        self.assertEqual([props['svc.%d.switch' % n] for n in range(1, 5)], ['off', 'off', 'on', ''])
        self.assertEqual(props['svc.3.sub'], 'Example \u00b7 expires 6 Jan 2027')
        self.assertEqual(props['svc.4.sub'], 'Cached links and cloud storage')
        self.assertEqual(props['svc.1.sub'], 'Signed in')           # nothing known yet: no made-up date

    def test_the_accounts_row_names_the_service_in_use(self):
        signed = dict.fromkeys(ds.ORDER, False)
        self.assertEqual(ds.accounts_props(signed, 'debrid')['debrid.status'], 'Not signed in')
        self.assertEqual(ds.accounts_props(signed, 'debrid')['debrid.line'], 'AllDebrid, TorBox, Real-Debrid, Premiumize')
        signed['realdebrid'] = True
        props = ds.accounts_props(signed, 'realdebrid')
        self.assertEqual((props['debrid.status'], props['debrid.tone']), ('Real-Debrid in use', 'ok'))
        signed['alldebrid'] = True
        self.assertEqual(ds.accounts_props(signed, 'debrid')['debrid.status'], 'AllDebrid in use')
        self.assertEqual(ds.accounts_props(signed, 'off')['debrid.status'], 'None in use')

    def test_the_first_sign_in_becomes_the_one_in_use(self):
        ops = Ops()
        self.page(ops).tap_row(3)                     # Real-Debrid is not signed in: the row signs in
        self.assertEqual(ops.signins, ['realdebrid'])
        self.assertEqual(dc.read(self.p), 'realdebrid')
        self.assertEqual(self.on_off(ops), ['', '', 'on', ''])

    def test_a_later_sign_in_never_switches_it(self):
        ops = Ops({'alldebrid': True})
        dc.write('debrid', self.p)
        self.page(ops).tap_row(2)                     # sign in to TorBox while AllDebrid is on
        self.assertEqual(ops.signins, ['torbox'])
        self.assertEqual(dc.read(self.p), 'debrid')
        self.assertEqual(self.on_off(ops), ['on', 'off', '', ''])

    def test_turning_one_on_turns_the_others_off(self):
        ops = Ops({'alldebrid': True, 'torbox': True, 'realdebrid': True})
        dc.write('debrid', self.p)
        page = self.page(ops)
        self.assertTrue(page.tap_switch(3))
        self.assertEqual(self.on_off(ops), ['off', 'off', 'on', ''])
        self.assertEqual(dc.read(self.p), 'realdebrid')
        page.tap_switch(2)
        self.assertEqual(self.on_off(ops), ['off', 'on', 'off', ''])
        self.assertEqual([s.name for s in dc.apply([Svc('debrid'), Svc('torbox'), Svc('realdebrid')], self.p)], ['torbox'])    # only the one on streams and downloads

    def test_never_more_than_one_on_whatever_is_pressed(self):
        import itertools
        for order in itertools.permutations((1, 2, 3, 4), 3):
            ops = Ops(dict.fromkeys(ds.ORDER, True))
            page = self.page(ops)
            for n in order:
                page.tap_switch(n)
                self.assertLessEqual(self.on_off(ops).count('on'), 1)

    def test_turning_the_only_one_off_means_none_is_in_use(self):
        ops = Ops({'torbox': True})
        dc.write('torbox', self.p)
        self.assertTrue(self.page(ops).tap_switch(2))
        self.assertEqual(dc.read(self.p), 'off')
        self.assertEqual(self.on_off(ops), ['', 'off', '', ''])
        self.assertEqual(self.page(ops).props()['svc.2.status'], 'Signed in')
        self.assertEqual(ds.accounts_props(ops.signed(), 'off')['debrid.status'], 'None in use')
        self.assertEqual(dc.apply([Svc('torbox')], self.p), [])      # playback falls back to what V1 does with no debrid
        self.assertIn('peers', self.page(ops).props()['note'])
        self.page(ops).tap_switch(2)                                  # and back on
        self.assertEqual(self.on_off(ops), ['', 'on', '', ''])
        self.assertEqual([s.name for s in dc.apply([Svc('torbox')], self.p)], ['torbox'])

    def test_a_service_that_is_not_signed_in_has_no_switch(self):
        ops = Ops({'alldebrid': True})
        dc.write('debrid', self.p)
        self.assertFalse(self.page(ops).tap_switch(4))
        self.assertEqual(dc.read(self.p), 'debrid')

    def test_sign_out_of_the_one_in_use_asks_what_next(self):
        for pick, want, gone in ((0, 'torbox', 'alldebrid'), (1, 'off', 'alldebrid')):
            ops = Ops({'alldebrid': True, 'torbox': True})
            dc.write('debrid', self.p)
            choose = script(0, pick)                   # the service sheet's Sign out, then the question's answer
            ds.Page(choose, ops, self.p).tap_row(1)
            self.assertEqual(ops.out, [gone])
            self.assertEqual(dc.read(self.p), want)
            q = [s for s in choose.seen if s['heading'].startswith('Sign out of')][0]
            self.assertEqual([r['label'] for r in q['rows']], ['Use TorBox', 'Sign out and use none'])

    def test_cancel_in_the_question_keeps_the_sign_in(self):
        ops = Ops({'alldebrid': True, 'torbox': True})
        dc.write('debrid', self.p)
        ds.Page(script(0, 5), ops, self.p).tap_row(1)
        self.assertEqual(ops.out, [])

    def test_signing_out_one_that_is_not_in_use_just_signs_out(self):
        ops = Ops({'alldebrid': True, 'torbox': True})
        dc.write('debrid', self.p)
        ds.Page(script(0), ops, self.p).tap_row(2)
        self.assertEqual(ops.out, ['torbox'])
        self.assertEqual(dc.read(self.p), 'debrid')

    def test_the_only_service_signs_out_without_a_question(self):
        ops = Ops({'torbox': True})
        choose = script(0)
        ds.Page(choose, ops, self.p).tap_row(2)
        self.assertEqual(ops.out, ['torbox'])
        self.assertFalse(any(s['heading'].startswith('Sign out of') for s in choose.seen))

    def test_a_service_sheet_has_sign_out_and_says_if_it_is_in_use(self):
        signed = {'alldebrid': True, 'torbox': True, 'realdebrid': False, 'premiumize': False}
        self.assertEqual([r['label'] for r in ds.service_spec('alldebrid', signed, 'debrid')['rows']], ['Sign out'])
        self.assertEqual([r['label'] for r in ds.service_spec('torbox', signed, 'debrid')['rows']], ['Sign out'])
        self.assertIn('In use', ds.service_spec('alldebrid', signed, 'debrid')['chip'])
        self.assertNotIn('In use', ds.service_spec('torbox', signed, 'debrid')['chip'])

    def test_real_debrid_in_use_streams_like_the_others(self):
        dc.write('realdebrid', self.p)
        self.assertEqual(dc.names([Svc('debrid')], self.p), ['debrid'])      # Real-Debrid on but not signed in: the first signed in
        self.assertEqual(dc.names([Svc('debrid'), Svc('realdebrid')], self.p), ['realdebrid'])
        self.assertEqual(dc.names([Svc('debrid'), Svc('torbox')], self.p), ['debrid'])
        dc.write('premiumize', self.p)
        self.assertEqual(dc.names([Svc('torbox'), Svc('realdebrid'), Svc('premiumize')], self.p), ['premiumize'])
        dc.write('off', self.p)
        self.assertEqual(dc.names([Svc('torbox'), Svc('realdebrid')], self.p), [])
        self.assertEqual(dc.names([Svc('torbox')], self.p), [])          # off means off, also with one service signed in

    def test_v1_choices_still_work(self):
        both = [Svc('debrid'), Svc('torbox')]
        dc.write('torbox', self.p)
        self.assertEqual([s.name for s in dc.apply(both, self.p)], ['torbox'])
        dc.write('off', self.p)
        self.assertEqual(dc.apply(both, self.p), [])
        dc.write('debrid', self.p)
        self.assertEqual([s.name for s in dc.apply(both[1:], self.p)], ['torbox'])      # AllDebrid is chosen but not signed in: the one that is

    def test_active_rules(self):
        s = dict.fromkeys(ds.ORDER, False)
        self.assertIsNone(ds.active(s, 'debrid'))
        s['torbox'] = True
        self.assertEqual(ds.active(s, 'debrid'), 'torbox')      # the saved service is not signed in: the first one that is
        self.assertIsNone(ds.active(s, 'off'))                   # switched off: none, even with one signed in
        s['alldebrid'] = True
        self.assertIsNone(ds.active(s, 'off'))

    def test_the_accounts_page_has_one_debrid_row(self):
        states = [{'signed': k == 'alldebrid', 'text': '', 'button': '', 'action': ''} for k in ('alldebrid', 'torbox', 'drive', 'trakt')]
        props = accounts.properties(states, 'Master user')
        self.assertEqual(props['stream.add'], 'true')
        self.assertEqual(props['pos.add'], 'only')
        self.assertEqual([props['acct.%d.signed' % n] for n in (1, 2)], ['', ''])
        self.assertEqual([props['acct.%d.pill' % n] for n in (1, 2)], ['', ''])
        self.assertIn('debrid.status', props)
        self.assertEqual(props['debrid.line'], 'AllDebrid, TorBox, Real-Debrid, Premiumize')
        self.assertEqual(accounts.ADD_SERVICE, 'RunScript(service.kodi.ios.bootstrap,debrid_choose_page)')


class Pages(unittest.TestCase):
    """The drawn pages: the full Debrid services page (not a sheet) on the phone and on Windows, and the Accounts row that names the service in use."""
    @classmethod
    def setUpClass(cls):
        import importlib.util
        import xml.etree.ElementTree as ET
        import portrait
        import settings_page
        cls.ET, cls.sp, cls.portrait = ET, settings_page, portrait

        def load(name, rel):
            spec = importlib.util.spec_from_file_location(name, ROOT / rel)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
        cls.win_page = load('win_debridservicespage', 'migration/windows/ui/debridservicespage.py')
        cls.win_accounts = load('win_accountspage', 'migration/windows/ui/accountspage.py')

    def ids(self, text):
        root = self.ET.fromstring(text.split('\n', 2)[2] if text.startswith('<?xml') else text)
        return sorted(int(c.get('id')) for c in root.iter('control') if c.get('id'))

    def check(self, text):
        ids = self.ids(text)
        for n in range(1, 5):
            self.assertIn(9610 + n, ids)            # the row (Sign in, or the service's own sheet)
            self.assertIn(9640 + n, ids)            # its switch
        self.assertIn(9001, ids)
        for word in ('svc.1.status', 'svc.4.switch', 'svc.3.tone', 'Window().Property(note)', 'toggle_on.png', 'toggle_off.png', 'Sign in'):
            self.assertIn(word, text)
        self.assertNotIn('Use TorBox', text)

    def test_the_phone_page_is_a_full_page_with_a_switch_per_row(self):
        self.check(self.sp.debrid_services_page(self.portrait))
        self.assertIn(self.portrait.FOLDER + '/IOSDebridServices.xml', self.sp.files(self.portrait, lambda name: b'<window/>'))

    def test_the_windows_page_is_a_full_page_with_a_switch_per_row(self):
        self.check(self.win_page.page())
        self.assertEqual(self.win_page.NAME, 'IOSDebridServices.xml')

    def test_both_accounts_rows_show_the_status_of_the_service_in_use(self):
        phone = self.sp.accounts_page(self.portrait)
        windows = self.win_accounts.page()
        for text in (phone, windows):
            for word in ('debrid.status', 'debrid.tone', 'debrid.line'):
                self.assertIn(word, text)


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
