"""Version 1.1 step 5b: Real-Debrid and Premiumize stream and download like AllDebrid and TorBox (more_stream.py, debrid_pick.py).
Against fake API answers shaped like the services' own documentation (api.real-debrid.com, premiumize.me/api, read 2026-12-22); no service is contacted. What these
tests cannot show (a real account, the phone) is for the live check."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.dont_write_bytecode = True
import alldebrid as ad
import debrid_choice as dc
import debrid_drive
import debrid_pick as dp
import integrated_stream
import more_stream as ms
import more_token
import source_contract as c

HASH = 'a' * 40
MAGNET = 'magnet:?xt=urn:btih:' + HASH


def http(url, code, body):
    return urllib.error.HTTPError(url, code, 'x', {}, io.BytesIO(json.dumps(body).encode()))


class FakeRD(object):
    """A Real-Debrid that answers like its documentation. `states` is the list of torrent infos the next GET /torrents/info calls return."""
    def __init__(self, states=None, fail=None):
        self.calls, self.states, self.fail, self.once = [], list(states or []), fail or {}, set()
        self.token = 'T1'

    def __call__(self, method, url, data=None, headers=None):
        path = url.split('?')[0]
        self.calls.append((method, path.replace(ms.RD_API, ''), dict(data) if isinstance(data, dict) else data, (headers or {}).get('Authorization')))
        for key, error in list(self.fail.items()):
            if path.endswith(key):
                if key in self.once:
                    del self.fail[key]
                raise error
        if path.endswith('/oauth/v2/token'):
            self.token = 'T2'
            return json.dumps({'access_token': 'T2', 'expires_in': 3600, 'token_type': 'Bearer', 'refresh_token': 'R2'}).encode()
        if path.endswith('/torrents/addMagnet'):
            return json.dumps({'id': 'ABC123', 'uri': 'x'}).encode()
        if path.endswith('/torrents/selectFiles/ABC123'):
            return b''
        if '/torrents/info/' in path:
            return json.dumps(self.states.pop(0) if len(self.states) > 1 else self.states[0]).encode()
        if path.endswith('/unrestrict/link'):
            return json.dumps({'id': 'U', 'filename': 'Movie.mkv', 'filesize': 5, 'download': 'https://rd.example/d/Movie.mkv', 'link': data['link']}).encode()
        if '/torrents/delete/' in path:
            return b''
        raise AssertionError(path)


FILES = [{'id': 1, 'path': '/Movie.mkv', 'bytes': 5, 'selected': 1}, {'id': 2, 'path': '/Sample.mkv', 'bytes': 1, 'selected': 0}]
DONE = {'status': 'downloaded', 'progress': 100, 'files': FILES, 'links': ['https://real-debrid.com/d/XYZ'], 'added': '2026-12-22T09:00:00.000Z'}


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name
        more_token.save('realdebrid', {'access': 'T1', 'refresh': 'R1', 'client_id': 'CID', 'client_secret': 'SEC', 'expires_at': 99999999999, 'account': 'sir', 'until': '1 Jan 2028'}, self.p)
        more_token.save('premiumize', {'access': 'P1', 'account': '123'}, self.p)

    def rd(self, fake, **kw):
        return ms.RealDebridApi(ms.RealDebrid(self.p, request=fake, sleep=lambda s: None, **kw))


class RealDebridCases(Case):
    def test_a_stored_torrent_is_added_all_files_chosen_and_it_is_ready(self):
        fake = FakeRD([{'status': 'waiting_files_selection', 'files': FILES, 'links': []}, DONE])
        ident, ready = self.rd(fake).add(MAGNET)
        self.assertEqual((ident, ready), ('ABC123', True))
        sent = [(m, p) for m, p, d, a in fake.calls]
        self.assertEqual(sent[:3], [('POST', '/rest/1.0/torrents/addMagnet'), ('GET', '/rest/1.0/torrents/info/ABC123'), ('POST', '/rest/1.0/torrents/selectFiles/ABC123')])
        self.assertEqual(fake.calls[0][2], {'magnet': MAGNET})
        self.assertEqual(fake.calls[2][2], {'files': 'all'})
        self.assertTrue(all(a == 'Bearer T1' for m, p, d, a in fake.calls))

    def test_a_torrent_it_has_to_fetch_is_not_ready_and_reports_its_progress_then_finishes(self):
        fake = FakeRD([{'status': 'downloading', 'progress': 40, 'files': FILES, 'links': []}])
        api = self.rd(fake)
        self.assertEqual(api.add(HASH), ('ABC123', False))
        self.assertEqual(api.status('ABC123'), (1, 0.4, 'downloading'))
        fake.states[:] = [DONE]
        self.assertEqual(api.status('ABC123'), (ms.READY, 1.0, 'downloaded'))

    def test_a_torrent_real_debrid_gives_up_on_is_a_failure(self):
        for state in ('magnet_error', 'error', 'virus', 'dead'):
            api = self.rd(FakeRD([{'status': state}]))
            self.assertEqual(api.status('ABC123')[0], ms.FAILED, state)
        late = self.rd(FakeRD([{'status': 'waiting_files_selection'}]))
        self.assertEqual(late.status('ABC123')[0], 1)            # chooses the files and carries on

    def test_files_pair_the_selected_files_with_the_links_and_unlock_gives_the_playable_url(self):
        fake = FakeRD([DONE])
        api = self.rd(fake)
        files = api.files('ABC123')
        self.assertEqual(files, [('Movie.mkv', 5, 'rd:https://real-debrid.com/d/XYZ')])
        self.assertEqual(api.unlock(files[0][2]), ('https://rd.example/d/Movie.mkv', 'Movie.mkv', 5))
        self.assertEqual(fake.calls[-1][2], {'link': 'https://real-debrid.com/d/XYZ'})

    def test_an_expired_token_is_refreshed_first_and_saved_with_the_account_kept(self):
        more_token.save('realdebrid', dict(more_token.read('realdebrid', self.p), expires_at=1000), self.p)
        fake = FakeRD([DONE])
        self.rd(fake, clock=lambda: 5000).files('ABC123')
        self.assertEqual(fake.calls[0][1], '/oauth/v2/token')
        self.assertEqual(fake.calls[0][2], {'client_id': 'CID', 'client_secret': 'SEC', 'code': 'R1', 'grant_type': 'http://oauth.net/grant_type/device/1.0'})
        self.assertEqual(fake.calls[1][3], 'Bearer T2')
        saved = more_token.read('realdebrid', self.p)
        self.assertEqual((saved['access'], saved['refresh'], saved['account'], saved['until']), ('T2', 'R2', 'sir', '1 Jan 2028'))

    def test_a_token_refused_mid_call_is_refreshed_once_and_the_call_repeated(self):
        fake = FakeRD([DONE], fail={'/torrents/info/ABC123': http('u', 401, {'error': 'bad_token', 'error_code': 8})})
        fake.once.add('/torrents/info/ABC123')
        api = self.rd(fake)
        self.assertEqual(api.files('ABC123')[0][0], 'Movie.mkv')
        self.assertEqual(more_token.get('realdebrid', self.p), 'T2')
        self.assertEqual([p for m, p, d, a in fake.calls].count('/oauth/v2/token'), 1)

    def test_a_refresh_that_fails_asks_for_a_new_sign_in_in_plain_words(self):
        more_token.save('realdebrid', dict(more_token.read('realdebrid', self.p), expires_at=1000), self.p)
        fake = FakeRD([DONE], fail={'/oauth/v2/token': http('u', 403, {'error': 'access_denied'})})
        with self.assertRaises(ms.Problem) as raised:
            self.rd(fake, clock=lambda: 5000).files('ABC123')
        self.assertEqual(ms.outcome_for(raised.exception), c.ACCOUNT_REQUIRED)
        self.assertIn('Sign in to Real-Debrid again', str(raised.exception))

    def test_errors_come_out_in_plain_words_with_the_right_outcome(self):
        cases = [(403, 20, c.ACCOUNT_REQUIRED, 'premium'), (403, 9, c.ACCOUNT_REQUIRED, 'locked or not premium'), (403, 22, c.REFUSED, 'VPN'),
                 (403, 36, c.REFUSED, 'fair usage'), (403, 23, c.REFUSED, 'traffic'), (503, 25, c.OFFLINE, 'not available'), (404, 7, c.EXPIRED, 'no longer has')]
        for status, code, outcome, word in cases:
            with self.subTest(code=code):
                api = self.rd(FakeRD([DONE], fail={'/torrents/info/ABC123': http('u', status, {'error': 'x', 'error_code': code})}))
                with self.assertRaises(ms.Problem) as raised:
                    api.files('ABC123')
                self.assertEqual(ms.outcome_for(raised.exception), outcome)
                self.assertIn(word, str(raised.exception))

    def test_rate_limit_and_a_down_service_are_busy_not_a_no(self):
        for status, code, kind in ((429, None, 'refused'), (403, 34, 'refused'), (502, None, 'offline')):
            with self.subTest(status=status):
                body = {'error': 'x'} if code is None else {'error': 'x', 'error_code': code}
                api = self.rd(FakeRD([DONE], fail={'/torrents/info/ABC123': http('u', status, body)}))
                with self.assertRaises(ms.Busy) as raised:
                    api.files('ABC123')
                self.assertEqual(raised.exception.kind, kind)
        offline = self.rd(FakeRD([DONE], fail={'/torrents/info/ABC123': urllib.error.URLError('down')}))
        with self.assertRaises(ms.Busy):
            offline.files('ABC123')

    def test_an_unused_torrent_is_removed_and_a_failed_removal_never_raises(self):
        fake = FakeRD([DONE])
        self.rd(fake).discard('ABC123')
        self.assertEqual(fake.calls[-1][:2], ('DELETE', '/rest/1.0/torrents/delete/ABC123'))
        broken = self.rd(FakeRD([DONE], fail={'/torrents/delete/ABC123': http('u', 404, {'error_code': 7})}))
        broken.discard('ABC123')

    def test_not_signed_in_is_the_expired_token_message(self):
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(ms.Problem) as raised:
                ms.RealDebrid(empty)
            self.assertEqual(ms.outcome_for(raised.exception), c.ACCOUNT_REQUIRED)


class FakePM(object):
    def __init__(self, cached=(), transfers=None, fail=None):
        self.calls, self.cached, self.transfers, self.fail = [], set(cached), transfers or [], fail or {}

    def __call__(self, method, url, data=None, headers=None):
        path = url.replace(ms.PM_API, '')
        self.calls.append((method, path, data, (headers or {}).get('Authorization')))
        if path in self.fail:
            error = self.fail[path]
            if isinstance(error, Exception):
                raise error
            return json.dumps(error).encode()
        if path == '/api/cache/check':
            return json.dumps({'status': 'success', 'response': [v.split('btih:')[1] in self.cached for k, v in data if k == 'items[]']}).encode()
        if path == '/api/transfer/directdl':
            return json.dumps({'status': 'success', 'content': [{'path': '/Movie.mkv', 'size': '5', 'link': 'https://pm.example/dl/Movie.mkv'}]}).encode()
        if path == '/api/transfer/create':
            return json.dumps({'status': 'success', 'id': 'T9', 'name': 'x'}).encode()
        if path == '/api/transfer/list':
            return json.dumps({'status': 'success', 'transfers': self.transfers}).encode()
        if path == '/api/transfer/delete':
            return json.dumps({'status': 'success'}).encode()
        raise AssertionError(path)


class PremiumizeCases(Case):
    def pm(self, fake):
        return ms.PremiumizeApi(ms.Premiumize(self.p, request=fake))

    def test_the_cache_check_is_one_batched_call_answering_per_hash(self):
        other = 'b' * 40
        fake = FakePM(cached=[HASH])
        found = ms.Premiumize(self.p, request=fake).cached([HASH, other])
        self.assertEqual(found, {HASH: True})
        self.assertEqual(len(fake.calls), 1)
        self.assertEqual(fake.calls[0][2], [('items[]', 'magnet:?xt=urn:btih:' + HASH), ('items[]', 'magnet:?xt=urn:btih:' + other)])
        self.assertEqual(fake.calls[0][3], 'Bearer P1')

    def test_a_cached_torrent_is_ready_at_once_and_its_direct_link_is_the_playable_url(self):
        api = self.pm(FakePM(cached=[HASH]))
        self.assertEqual(api.add(HASH), (HASH, True))
        self.assertEqual(api.status(HASH), (ms.READY, 1.0, 'cached'))
        files = api.files(HASH)
        self.assertEqual(files, [('Movie.mkv', 5, 'pm:https://pm.example/dl/Movie.mkv')])
        self.assertEqual(api.unlock(files[0][2]), ('https://pm.example/dl/Movie.mkv', 'Movie.mkv', 5))

    def test_a_miss_starts_a_transfer_that_is_followed_until_it_is_finished(self):
        fake = FakePM(transfers=[{'id': 'T9', 'status': 'running', 'progress': 0.5}])
        api = self.pm(fake)
        ident, ready = api.add(HASH)
        self.assertEqual((ident, ready), (HASH + '.T9', False))
        self.assertEqual(api.status(ident), (1, 0.5, 'running'))
        fake.transfers[:] = [{'id': 'T9', 'status': 'finished', 'progress': 1}]
        self.assertEqual(api.status(ident)[0], ms.READY)
        fake.transfers[:] = [{'id': 'T9', 'status': 'error', 'message': 'dead'}]
        self.assertEqual(api.status(ident)[0], ms.FAILED)
        fake.transfers[:] = []
        self.assertEqual(api.status(ident)[0], ms.FAILED)
        api.discard(ident)
        self.assertEqual(fake.calls[-1][:3], ('POST', '/api/transfer/delete', {'id': 'T9'}))

    def test_errors_are_plain_words_with_the_right_outcome(self):
        error = lambda code: {'status': 'error', 'code': code, 'message': 'm'}
        for code, outcome, word in (('authentication_failed', c.ACCOUNT_REQUIRED, 'Sign in to Premiumize again'), ('permission_denied', c.ACCOUNT_REQUIRED, 'premium'),
                                    ('account_limit_reached', c.REFUSED, 'fair use'), ('service_down', c.OFFLINE, 'down'), ('not_found', c.EXPIRED, 'no longer')):
            with self.subTest(code=code):
                api = self.pm(FakePM(fail={'/api/transfer/directdl': error(code)}))
                with self.assertRaises(ms.Problem) as raised:
                    api.files(HASH)
                self.assertEqual(ms.outcome_for(raised.exception), outcome)
                self.assertIn(word, str(raised.exception))

    def test_rate_limit_and_http_failures_are_busy(self):
        api = self.pm(FakePM(fail={'/api/transfer/directdl': {'status': 'error', 'code': 'rate_limit_reached'}}))
        with self.assertRaises(ms.Busy) as raised:
            api.files(HASH)
        self.assertEqual(raised.exception.kind, 'refused')
        api = self.pm(FakePM(fail={'/api/transfer/directdl': http('u', 500, {})}))
        with self.assertRaises(ms.Busy):
            api.files(HASH)
        api = self.pm(FakePM(fail={'/api/transfer/directdl': urllib.error.URLError('x')}))
        with self.assertRaises(ms.Busy):
            api.files(HASH)


class Selection(Case):
    def test_each_service_is_built_with_its_own_key_after_every_switch(self):
        """Regression: the Real-Debrid / Premiumize loop in debrid_pick.services() reused the name `key`, so AllDebrid was built with the key 'premiumize' (AUTH_BAD_APIKEY)."""
        import alldebrid
        import torbox
        seen = {}
        real_ad, real_tb = alldebrid.AllDebrid, torbox.TorBox
        alldebrid.AllDebrid = lambda key, **kw: seen.__setitem__('debrid', key) or object()
        torbox.TorBox = lambda key, **kw: seen.__setitem__('torbox', key) or object()
        self.addCleanup(setattr, alldebrid, 'AllDebrid', real_ad)
        self.addCleanup(setattr, torbox, 'TorBox', real_tb)
        for use in ('realdebrid', 'debrid', 'torbox', 'premiumize', 'realdebrid', 'debrid'):      # sign in all, switch Real-Debrid on, then AllDebrid on, and around
            dc.write(use, self.p)
            seen.clear()
            found = dp.services(self.p, alldebrid_token='AD-KEY', torbox_key='TB-KEY', choose=False)
            for service in found:
                if service.name in ('debrid', 'torbox'):
                    service.make()
            self.assertEqual(seen, {'debrid': 'AD-KEY', 'torbox': 'TB-KEY'}, use)
            chosen = dp.services(self.p, alldebrid_token='AD-KEY', torbox_key='TB-KEY')
            self.assertEqual([s.name for s in chosen], [use])
            if use == 'debrid':
                seen.clear()
                chosen[0].make()
                self.assertEqual(seen, {'debrid': 'AD-KEY'})
        self.assertEqual([s.name for s in found], ['debrid', 'torbox', 'realdebrid', 'premiumize'])

    def test_the_service_in_use_is_the_only_one_asked(self):
        for use, want in (('realdebrid', ['realdebrid']), ('premiumize', ['premiumize']), ('off', []), ('debrid', ['realdebrid'])):
            with self.subTest(use=use):
                dc.write(use, self.p)
                self.assertEqual([s.name for s in dp.services(self.p, alldebrid_token='', torbox_key='')], want)

    def test_a_single_signed_in_service_can_be_switched_off_and_signing_out_removes_it(self):
        more_token.clear('premiumize', self.p)
        dc.write('off', self.p)
        self.assertEqual(dp.services(self.p, alldebrid_token='', torbox_key=''), [])      # the switch is off: no debrid
        dc.write('realdebrid', self.p)
        self.assertEqual([s.name for s in dp.services(self.p, alldebrid_token='', torbox_key='')], ['realdebrid'])
        more_token.clear('realdebrid', self.p)
        self.assertEqual(dp.services(self.p, alldebrid_token='', torbox_key=''), [])
        self.assertFalse(dp.signed_in(self.p))

    def test_alldebrid_and_torbox_still_come_first_and_keep_their_tags(self):
        dc.write('debrid', self.p)
        found = dp.services(self.p, alldebrid_token='K', torbox_key='T', choose=False)
        self.assertEqual([s.name for s in found], ['debrid', 'torbox', 'realdebrid', 'premiumize'])
        self.assertEqual([dp.tag_name(x) for x in ('12', 'tb:1', 'rd:1', 'pm:1')], ['debrid', 'torbox', 'realdebrid', 'premiumize'])
        self.assertEqual(debrid_drive.service_of({'magnet': 'rd:ABC'}), 'Real-Debrid')
        self.assertEqual(debrid_drive.service_of({'magnet': 'pm:abc.T9'}), 'Premiumize')
        self.assertEqual(debrid_drive.service_of({'magnet': '900'}), 'AllDebrid')

    def service(self, api, name):
        errors = (ms.Problem, ms.Busy)
        return dp.Service(name, dp.LABELS[name], lambda: api, errors, ms.outcome_for, lambda: False, lambda health: False)

    def test_the_download_queues_api_tags_ids_and_follows_the_tag(self):
        fake = FakeRD([DONE])
        pool = dp.Pooled([self.service(self.rd(fake), 'realdebrid'), self.service(ms.PremiumizeApi(ms.Premiumize(self.p, request=FakePM(cached=[HASH]))), 'premiumize')], allowed=['realdebrid'])
        ident, ready = pool.add(HASH)
        self.assertEqual((ident, ready), ('rd:ABC123', True))
        self.assertEqual(pool.status(ident)[0], ms.READY)
        link = pool.files(ident)[0][2]
        self.assertEqual(pool.unlock(link)[0], 'https://rd.example/d/Movie.mkv')
        pool.delete(ident)
        self.assertEqual(fake.calls[-1][1], '/rest/1.0/torrents/delete/ABC123')
        self.assertEqual(pool.magnet_info(ident), {})
        with self.assertRaises(ValueError):
            pool.restart(ident)
        other = dp.Pooled([self.service(self.rd(FakeRD([DONE])), 'realdebrid'), self.service(self.pm_api(), 'premiumize')], allowed=['premiumize'])
        self.assertEqual(other.add(HASH), ('pm:' + HASH, True))

    def pm_api(self):
        return ms.PremiumizeApi(ms.Premiumize(self.p, request=FakePM(cached=[HASH])))

    def test_their_errors_become_the_ones_the_queue_knows(self):
        refuse = self.rd(FakeRD([DONE], fail={'/torrents/addMagnet': http('u', 403, {'error_code': 20})}))
        with self.assertRaises(ad.Problem) as raised:
            dp.Pooled([self.service(refuse, 'realdebrid')]).add(HASH)
        self.assertEqual(raised.exception.code, 20)
        slow = self.rd(FakeRD([DONE], fail={'/torrents/addMagnet': http('u', 429, {})}))
        with self.assertRaises(ad.Busy) as busy:
            dp.Pooled([self.service(slow, 'realdebrid')]).add(HASH)
        self.assertTrue(str(busy.exception).startswith('Real-Debrid'))
        self.assertEqual(busy.exception.kind, 'refused')
        with self.assertRaises(ad.Problem) as gone:
            dp.Pooled([self.service(self.pm_api(), 'premiumize')]).status('rd:1')
        self.assertIn('Real-Debrid', str(gone.exception))


class Stream(Case):
    request = {'media_type': 'movie'}

    def resolve(self, pool, **kw):
        import backup_playback
        import provider_fallback
        with patch.object(provider_fallback, 'verified', return_value=[1]), patch.object(backup_playback, 'verify_torrent', return_value=HASH):
            return integrated_stream.resolve({'provider': 'p'}, self.request, '', pool=pool, sleep=lambda s: None, **kw)

    def service(self, api, name):
        return dp.Service(name, dp.LABELS[name], lambda: api, (ms.Problem, ms.Busy), ms.outcome_for, lambda: False, lambda health: False)

    def test_a_stream_resolves_on_real_debrid_and_waits_for_a_fetch(self):
        fake = FakeRD([{'status': 'downloading', 'progress': 10, 'files': FILES, 'links': []}])
        api = self.rd(fake)
        said = []
        steps = [[{'status': 'downloading', 'progress': 50, 'files': FILES, 'links': []}], [DONE]]

        def move(seconds):
            fake.states[:] = steps.pop(0) if steps else [DONE]
        api.client.sleep = move
        original = api.status

        def status(ident):
            move(0)
            return original(ident)
        api.status = status
        url = self.resolve([self.service(api, 'realdebrid')], log=said.append)
        self.assertEqual(url, 'https://rd.example/d/Movie.mkv')
        self.assertTrue(any('Real-Debrid' in line and 'not stored' in line for line in said))

    def test_a_stream_resolves_on_premiumize_when_it_is_cached(self):
        self.assertEqual(self.resolve([self.service(self.pm_api(), 'premiumize')]), 'https://pm.example/dl/Movie.mkv')

    def pm_api(self):
        return ms.PremiumizeApi(ms.Premiumize(self.p, request=FakePM(cached=[HASH])))

    def test_a_torrent_with_no_matching_video_is_removed_from_the_account(self):
        fake = FakeRD([dict(DONE, files=[], links=[])])
        with self.assertRaises(ValueError):
            self.resolve([self.service(self.rd(fake), 'realdebrid')])
        self.assertEqual(fake.calls[-1][:2], ('DELETE', '/rest/1.0/torrents/delete/ABC123'))

    def test_a_torrent_that_could_not_be_fetched_is_removed_and_not_retried_elsewhere(self):
        fake = FakeRD([{'status': 'magnet_conversion'}])
        api = self.rd(fake)
        api.client.sleep = lambda s: fake.states.__setitem__(slice(None), [{'status': 'dead'}])
        other = FakePM(cached=[HASH])
        with self.assertRaises(RuntimeError):
            self.resolve([self.service(api, 'realdebrid'), self.service(ms.PremiumizeApi(ms.Premiumize(self.p, request=other)), 'premiumize')])
        self.assertEqual(other.calls, [])
        self.assertEqual(fake.calls[-1][0], 'DELETE')

    def test_a_probe_removes_what_the_service_did_not_hold_and_keeps_what_it_did(self):
        import backup_playback
        import provider_fallback
        row = {'provider': 'p', 'site': 'zilean', 'quality': '1080p', 'seeders': 2}
        with patch.object(provider_fallback, 'verified', return_value=[1]), patch.object(backup_playback, 'verify_torrent', return_value=HASH):
            miss = FakeRD([{'status': 'downloading', 'progress': 1, 'files': FILES, 'links': []}])
            self.assertIs(integrated_stream.probe(row, self.request, '', pool=[self.service(self.rd(miss), 'realdebrid')]), False)
            self.assertEqual(miss.calls[-1][0], 'DELETE')
            hit = FakeRD([DONE])
            self.assertIs(integrated_stream.probe(row, self.request, '', pool=[self.service(self.rd(hit), 'realdebrid')]), True)
            self.assertNotIn('DELETE', [m for m, *_ in hit.calls])

    def test_the_cache_check_asks_premiumize_and_leaves_real_debrid_unchecked(self):
        import own_pipeline
        items = [{'torrent_hash': HASH}, {'torrent_hash': 'b' * 40}]
        pool = [self.service(self.pm_api(), 'premiumize')]
        own_pipeline.check(items, pool)
        self.assertEqual([(i['cache'], i['cache_service']) for i in items], [(own_pipeline.CACHED, 'premiumize'), (own_pipeline.UNCACHED, '')])
        rows = [{'torrent_hash': HASH}]
        own_pipeline.check(rows, [self.service(self.rd(FakeRD([DONE])), 'realdebrid')])
        self.assertEqual(rows[0]['cache'], own_pipeline.UNCHECKED)


if __name__ == '__main__':
    unittest.main()
