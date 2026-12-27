"""Version 1.1: the premium expiry on the Debrid services page comes from each service's own account details (never the sign-in token's lifetime), is kept for a few hours,
and a service that cannot be reached keeps its old line. Host tests: fake answers, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import debrid_expiry as ex  # noqa: E402
import debrid_token  # noqa: E402
import more_token  # noqa: E402
import torbox_token  # noqa: E402

NOW = time.mktime((2026, 12, 22, 12, 0, 0, 0, 0, -1))
DAY = 86400


def answer(body):
    return lambda method, url, data=None, headers=None, timeout=30: json.dumps(body).encode()


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()


class Words(Case):
    def test_the_line_names_the_day(self):
        self.assertEqual(ex.line(True, NOW + 15 * DAY, NOW), 'expires 6 Jan 2027')
        self.assertEqual(ex.line(True, NOW - 3 * DAY, NOW), 'expired 19 Dec 2026')
        self.assertEqual(ex.line(False, 0, NOW), 'free account')
        self.assertEqual(ex.line(None, 0, NOW), '')          # nothing known: nothing made up

    def test_an_iso_date_and_a_unix_time_read_the_same_day(self):
        self.assertEqual(ex.day_text(ex.iso_stamp('2027-01-06T19:40:39.000Z')), '6 Jan 2027')
        self.assertEqual(ex.iso_stamp(None), 0)
        self.assertEqual(ex.iso_stamp('soon'), 0)
        self.assertEqual(ex.day_text(0), '')


class Lookups(Case):
    def test_real_debrid_uses_the_account_expiration_not_the_token_expiry(self):
        # the token below runs out today (expires_at = now); the account runs to 6 Jan 2027: the page must say the latter
        more_token.save('realdebrid', {'access': 'A', 'refresh': 'R', 'client_id': 'C', 'client_secret': 'S', 'expires_at': int(time.time()) + 100, 'until': ex.day_text(NOW)}, self.p)
        body = {'username': 'someone', 'type': 'premium', 'premium': 1294817, 'expiration': '2027-01-06T19:40:39.000Z'}
        name, paid, stamp = ex.realdebrid_user(self.p, request=answer(body))
        self.assertEqual((name, paid, ex.day_text(stamp)), ('someone', True, '6 Jan 2027'))

    def test_real_debrid_falls_back_to_the_seconds_left(self):
        more_token.save('realdebrid', {'access': 'A', 'expires_at': int(time.time()) + 100}, self.p)
        name, paid, stamp = ex.realdebrid_user(self.p, request=answer({'username': 'u', 'type': 'premium', 'premium': 10 * DAY}))
        self.assertAlmostEqual(stamp, time.time() + 10 * DAY, delta=60)

    def test_real_debrid_free_account(self):
        more_token.save('realdebrid', {'access': 'A', 'expires_at': int(time.time()) + 100}, self.p)
        name, paid, stamp = ex.realdebrid_user(self.p, request=answer({'username': 'u', 'type': 'free', 'premium': 0}))
        self.assertEqual((paid, stamp, ex.line(paid, stamp)), (False, 0, 'free account'))

    def test_premiumize_premium_until(self):
        more_token.save('premiumize', {'access': 'K'}, self.p)
        name, paid, stamp = ex.premiumize_user(self.p, request=answer({'status': 'success', 'customer_id': '123', 'premium_until': NOW + 30 * DAY}))
        self.assertEqual((name, paid, ex.day_text(stamp)), ('123', True, '21 Jan 2027'))

    def test_alldebrid_premium_until(self):
        debrid_token.save_own('KEY', self.p)
        body = {'status': 'success', 'data': {'user': {'username': 'ad_user', 'isPremium': True, 'premiumUntil': NOW + 20 * DAY}}}
        name, paid, stamp = ex.alldebrid_user(self.p, request=answer(body))
        self.assertEqual((name, paid, ex.day_text(stamp)), ('ad_user', True, '11 Jan 2027'))

    def test_torbox_premium_expires_at(self):
        torbox_token.save_own('KEY', self.p)
        body = {'success': True, 'data': {'email': 'tb@example.test', 'plan': 2, 'premium_expires_at': '2027-02-02T00:00:00Z'}}
        name, paid, stamp = ex.torbox_user(self.p, request=answer(body))
        self.assertEqual((name, paid, ex.day_text(stamp)), ('tb@example.test', True, '2 Feb 2027'))


class Kept(Case):
    def fake(self, calls, **by_key):
        def make(key):
            def look(profile):
                calls.append(key)
                value = by_key[key]
                if isinstance(value, Exception):
                    raise value
                return value
            return look
        return {k: make(k) for k in ex.LOOKUP}

    def full(self):
        return dict(alldebrid=('ad', True, NOW + 10 * DAY), torbox=('tb', True, NOW + 20 * DAY), realdebrid=('rd', True, NOW + 15 * DAY), premiumize=('pm', False, 0))

    def test_every_service_gets_its_own_line(self):
        calls = []
        self.assertTrue(ex.refresh(list(ex.LOOKUP), self.p, self.fake(calls, **self.full()), clock=lambda: NOW))
        got = ex.details(list(ex.LOOKUP), self.p)
        self.assertEqual(got, {'alldebrid': 'ad \u00b7 expires 1 Jan 2027', 'torbox': 'tb \u00b7 expires 11 Jan 2027', 'realdebrid': 'rd \u00b7 expires 6 Jan 2027',
                               'premiumize': 'pm \u00b7 free account'})

    def test_a_fresh_answer_is_not_asked_again_until_it_is_old(self):
        calls = []
        look = self.fake(calls, **self.full())
        ex.refresh(['realdebrid'], self.p, look, clock=lambda: NOW)
        self.assertFalse(ex.refresh(['realdebrid'], self.p, look, clock=lambda: NOW + 3600))
        self.assertEqual(calls, ['realdebrid'])
        ex.refresh(['realdebrid'], self.p, look, clock=lambda: NOW + ex.KEEP + 1)
        self.assertEqual(calls, ['realdebrid', 'realdebrid'])
        ex.refresh(['realdebrid'], self.p, look, clock=lambda: NOW + 10, force=True)
        self.assertEqual(len(calls), 3)

    def test_an_unreachable_service_keeps_its_old_line(self):
        calls = []
        ex.refresh(['realdebrid'], self.p, self.fake(calls, **self.full()), clock=lambda: NOW)
        down = dict(self.full(), realdebrid=OSError('offline'))
        self.assertFalse(ex.refresh(['realdebrid'], self.p, self.fake(calls, **down), clock=lambda: NOW + ex.KEEP + 5))
        self.assertEqual(ex.details(['realdebrid'], self.p), {'realdebrid': 'rd \u00b7 expires 6 Jan 2027'})

    def test_nothing_is_shown_for_a_service_never_looked_up_and_forget_clears_it(self):
        self.assertEqual(ex.details(['torbox'], self.p), {})
        ex.refresh(['torbox'], self.p, self.fake([], **self.full()), clock=lambda: NOW)
        ex.forget('torbox', self.p)
        self.assertEqual(ex.details(['torbox'], self.p), {})


if __name__ == '__main__':
    unittest.main()
