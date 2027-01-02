import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import more_token
import simkl_api as sk

TOKEN = 'tok-SECRET-123'
CID = 'client-SECRET-456'


class Fake(object):
    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, dict(headers or {}), body))
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


class Simkl(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name
        old = sk.SIMKL_CLIENT_ID
        sk.SIMKL_CLIENT_ID = CID
        self.addCleanup(setattr, sk, 'SIMKL_CLIENT_ID', old)
        self.assertTrue(sk.save_token(self.p, TOKEN))

    def test_empty_client_id_makes_no_request(self):
        sk.SIMKL_CLIENT_ID = ''
        fake = Fake((200, {}))
        for call in (lambda: sk.start_device(fake), lambda: sk.poll_device('X', fake), lambda: sk.account(self.p, fake), lambda: sk.refresh(self.p, fake),
                     lambda: sk.scrobble(self.p, 'start', 'movie', {'tmdb': 1}, 5, request=fake)):
            with self.assertRaises(sk.Problem) as ctx:
                call()
            self.assertEqual(ctx.exception.kind, 'not_set_up')
            self.assertIn('not set up', str(ctx.exception))
        self.assertEqual(fake.calls, [])

    def test_device_start_request_shape(self):
        fake = Fake((200, {'device_code': 'DEV', 'user_code': 'ABCD-1234', 'verification_uri': 'https://simkl.com/pin',
                           'verification_uri_complete': 'https://simkl.com/pin/ABCD-1234', 'expires_in': 900, 'interval': 5}))
        started = sk.start_device(fake)
        self.assertEqual(started, {'device_code': 'DEV', 'user_code': 'ABCD-1234', 'verification_url': 'https://simkl.com/pin',
                                   'verification_url_complete': 'https://simkl.com/pin/ABCD-1234', 'expires_in': 900, 'interval': 5})
        method, url, headers, body = fake.calls[0]
        self.assertEqual((method, url.split('?')[0]), ('POST', 'https://api.simkl.com/oauth2/device'))
        self.assertEqual(headers['Content-Type'], 'application/x-www-form-urlencoded')
        self.assertEqual(body, {'client_id': CID, 'scope': 'media:read media:write'})
        for text in (url, repr(headers), repr(body)):
            self.assertNotIn('secret', text.replace(CID, '').lower())
        self.assertNotIn('Authorization', headers)

    def test_default_request_form_encodes_the_body(self):
        seen = []

        class Reply(object):
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{"ok": 1}'

        def fake_open(req, timeout=None):
            seen.append(req)
            return Reply()
        old = sk.urllib.request.urlopen
        sk.urllib.request.urlopen = fake_open
        self.addCleanup(setattr, sk.urllib.request, 'urlopen', old)
        self.assertEqual(sk.default_request('POST', 'https://api.simkl.com/oauth2/device', {'Content-Type': sk.FORM}, {'client_id': 'a b', 'scope': 'media:read media:write'}), (200, {'ok': 1}))
        self.assertEqual(seen[0].data, b'client_id=a+b&scope=media%3Aread+media%3Awrite')
        self.assertEqual(seen[0].get_header('Content-type'), sk.FORM)

    def test_poll_states(self):
        pending = Fake((400, {'error': 'authorization_pending'}))
        self.assertEqual(sk.poll_device('DEV', pending), ('waiting', {}))
        method, url, headers, body = pending.calls[0]
        self.assertEqual((method, url.split('?')[0]), ('POST', 'https://api.simkl.com/oauth2/token'))
        self.assertEqual(body, {'grant_type': 'urn:ietf:params:oauth:grant-type:device_code', 'client_id': CID, 'device_code': 'DEV'})
        self.assertEqual(headers['Content-Type'], sk.FORM)
        self.assertEqual(sk.poll_device('DEV', Fake((400, {'error': 'slow_down'}))), ('slow_down', {}))
        self.assertEqual(sk.poll_device('DEV', Fake((400, {'error': 'expired_token'}))), ('expired', {}))
        self.assertEqual(sk.poll_device('DEV', Fake((401, {'error': 'invalid_client'}))), ('invalid_client', {}))
        self.assertEqual(sk.poll_device('DEV', Fake(OSError('offline'))), ('error', {}))
        self.assertEqual(sk.poll_device('DEV', Fake((503, None))), ('error', {}))
        self.assertEqual(sk.poll_device('DEV', Fake((429, None))), ('error', {}))

    def test_poll_success_returns_access_refresh_and_expiry_and_it_is_saved(self):
        sk._now = lambda: 1000.0
        self.addCleanup(setattr, sk, '_now', time.time)
        state, tokens = sk.poll_device('DEV', Fake((200, {'access_token': 'A2', 'refresh_token': 'R2', 'expires_in': 604800})))
        self.assertEqual((state, tokens), ('signed_in', {'access': 'A2', 'refresh': 'R2', 'expires_at': 1000 + 604800}))
        self.assertTrue(sk.save_token(self.p, tokens['access'], 'Sam', tokens['refresh'], tokens['expires_at']))
        self.assertEqual(more_token.read('simkl', self.p), {'access': 'A2', 'refresh': 'R2', 'expires_at': 605800, 'account': 'Sam', 'sign': mock.ANY})
        # no expires_in: seven days
        self.assertEqual(sk.poll_device('DEV', Fake((200, {'access_token': 'A'})))[1]['expires_at'], 1000 + 7 * 86400)

    def _seed(self, expires_at, refresh='R1', access=TOKEN):
        self.assertTrue(sk.save_token(self.p, access, 'Sam', refresh, expires_at))

    def test_refresh_before_expiry_then_the_call_uses_the_new_token(self):
        sk._now = lambda: 1000.0
        self.addCleanup(setattr, sk, '_now', time.time)
        self._seed(1000 + 3600)          # an hour left: under a day
        fake = Fake((200, {'access_token': 'NEW', 'refresh_token': 'R9', 'expires_in': 604800}), (200, {'user': {'name': 'Sam'}}))
        self.assertEqual(sk.account(self.p, fake), 'Sam')
        refresh_call, user_call = fake.calls
        self.assertEqual((refresh_call[0], refresh_call[1].split('?')[0]), ('POST', 'https://api.simkl.com/oauth2/token'))
        self.assertEqual(refresh_call[3], {'grant_type': 'refresh_token', 'refresh_token': 'R1', 'client_id': CID})
        self.assertEqual(user_call[2]['Authorization'], 'Bearer NEW')
        self.assertEqual(more_token.read('simkl', self.p), {'access': 'NEW', 'refresh': 'R9', 'expires_at': 1000 + 604800, 'account': 'Sam', 'sign': mock.ANY})

    def test_no_refresh_while_the_token_has_days_left(self):
        sk._now = lambda: 1000.0
        self.addCleanup(setattr, sk, '_now', time.time)
        self._seed(1000 + 3 * 86400)
        fake = Fake((200, {'user': {'name': 'Sam'}}))
        sk.account(self.p, fake)
        self.assertEqual(len(fake.calls), 1)

    def test_a_401_refreshes_once_and_retries_once(self):
        sk._now = lambda: 1000.0
        self.addCleanup(setattr, sk, '_now', time.time)
        self._seed(1000 + 5 * 86400)
        fake = Fake((401, None), (200, {'access_token': 'NEW', 'refresh_token': 'R9', 'expires_in': 604800}), (200, {'user': {'name': 'Sam'}}))
        self.assertEqual(sk.account(self.p, fake), 'Sam')
        self.assertEqual([c[1].split('?')[0].replace('https://api.simkl.com', '') for c in fake.calls], ['/users/settings', '/oauth2/token', '/users/settings'])
        self.assertEqual(fake.calls[2][2]['Authorization'], 'Bearer NEW')
        # still 401 after the retry: sign in again, and no third try
        self._seed(1000 + 5 * 86400)
        fake = Fake((401, None), (200, {'access_token': 'N2', 'expires_in': 604800}), (401, None))
        with self.assertRaises(sk.Problem) as ctx:
            sk.account(self.p, fake)
        self.assertEqual((ctx.exception.kind, len(fake.calls)), ('sign_in_again', 3))
        self.assertTrue(sk.needs_sign_in(self.p))

    def test_refresh_failure_marks_sign_in_again_and_stops_asking(self):
        sk._now = lambda: 1000.0
        self.addCleanup(setattr, sk, '_now', time.time)
        self._seed(1000 + 60)
        fake = Fake((400, {'error': 'invalid_grant'}))
        with self.assertRaises(sk.Problem) as ctx:
            sk.account(self.p, fake)
        self.assertEqual(ctx.exception.kind, 'sign_in_again')
        self.assertTrue(sk.needs_sign_in(self.p))
        self.assertTrue(sk.signed_in(self.p))
        n = len(fake.calls)
        with self.assertRaises(sk.Problem) as again:
            sk.scrobble(self.p, 'start', 'movie', {'tmdb': 1}, 1, request=fake)
        self.assertEqual((again.exception.kind, len(fake.calls)), ('sign_in_again', n))      # no request at all
        for text in (str(ctx.exception), str(again.exception)):
            self.assertNotIn(TOKEN, text)
            self.assertNotIn('R1', text)
        # signing in again clears the mark
        self.assertTrue(sk.save_token(self.p, 'T3', '', 'R3', 5000))
        self.assertFalse(sk.needs_sign_in(self.p))

    def test_a_passing_refresh_problem_keeps_the_valid_token(self):
        sk._now = lambda: 1000.0
        self.addCleanup(setattr, sk, '_now', time.time)
        self._seed(1000 + 3600)
        fake = Fake((503, None), (200, {'user': {'name': 'Sam'}}))
        self.assertEqual(sk.account(self.p, fake), 'Sam')
        self.assertEqual(fake.calls[1][2]['Authorization'], 'Bearer ' + TOKEN)
        self.assertFalse(sk.needs_sign_in(self.p))
        # but an already-expired token cannot go on
        self._seed(900)
        with self.assertRaises(sk.Problem) as ctx:
            sk.account(self.p, Fake((503, None)))
        self.assertEqual(ctx.exception.kind, 'retry')

    def test_every_call_carries_params_and_user_agent(self):
        fake = Fake((200, {'user': {'name': 'Sam'}}), (201, {}), (200, []), (200, {'movies': []}))
        sk.account(self.p, fake)
        sk.add_history(self.p, 'movie', {'tmdb': 603}, request=fake)
        sk.playback(self.p, fake)
        sk.watched(self.p, request=Fake((200, {'movies': []}), (200, {'shows': []}), (200, {})))
        start = Fake((200, {'device_code': 'D', 'user_code': 'U'}))
        sk.start_device(start)
        sk.poll_device('D', start)
        for method, url, headers, body in fake.calls + start.calls:
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
            self.assertEqual(query['client_id'], [CID], url)
            self.assertEqual(query['app-name'], ['kodi-reimagined'])
            self.assertTrue(query['app-version'][0])
            self.assertEqual(headers['User-Agent'], 'KodiReimagined/' + query['app-version'][0])
            self.assertNotIn('simkl-api-key', headers)
            if method == 'POST' and 'oauth2' not in url:
                self.assertEqual(headers['Content-Type'], 'application/json')
            if 'oauth2' not in url:
                self.assertEqual(headers['Authorization'], 'Bearer ' + TOKEN)
        self.assertEqual(fake.calls[0][:2][0], 'GET')
        self.assertEqual(fake.calls[0][1].split('?')[0], 'https://api.simkl.com/users/settings')

    def test_errors_never_carry_a_token(self):
        for answer in ((401, None), (429, None), (500, None), (400, None), OSError('boom ' + TOKEN + CID)):
            self._seed(None)
            with self.assertRaises(sk.Problem) as ctx:
                sk.account(self.p, Fake(answer))
            for text in (str(ctx.exception), repr(ctx.exception)):
                self.assertNotIn(TOKEN, text)
                self.assertNotIn(CID, text)
                self.assertNotIn('R1', text)

    def test_status_kinds(self):
        kinds = {}
        for status in (401, 429, 502, 400):
            self._seed(None, refresh='')
            with self.assertRaises(sk.Problem) as ctx:
                sk.account(self.p, Fake((status, None)))
            kinds[status] = ctx.exception.kind
        self.assertEqual(kinds, {401: 'sign_in_again', 429: 'retry', 502: 'retry', 400: 'other'})
        with self.assertRaises(sk.Problem) as ctx:
            sk.account(self.p, Fake(OSError('x')))
        self.assertEqual(ctx.exception.kind, 'network')

    def test_account_name_fallbacks(self):
        self.assertEqual(sk.account(self.p, Fake((200, {'name': 'Top'}))), 'Top')
        self.assertEqual(sk.account(self.p, Fake((200, {'user': {}}))), '')
        self.assertEqual(sk.account(self.p, Fake((200, None))), '')

    def test_signed_out_needs_a_sign_in_and_makes_no_request(self):
        sk.sign_out(self.p)
        fake = Fake((200, {}))
        with self.assertRaises(sk.Problem) as ctx:
            sk.account(self.p, fake)
        self.assertEqual(ctx.exception.kind, 'sign_in_again')
        self.assertEqual(fake.calls, [])

    def test_add_history_bodies(self):
        fake = Fake((201, {'added': {}}))
        sk.add_history(self.p, 'movie', {'tmdb': 603, 'imdb': 'tt0133093'}, '2026-12-22T10:00:00Z', request=fake)
        self.assertEqual((fake.calls[-1][0], fake.calls[-1][1].split('?')[0]), ('POST', 'https://api.simkl.com/sync/history'))
        self.assertEqual(fake.calls[-1][3], {'movies': [{'ids': {'tmdb': 603, 'imdb': 'tt0133093'}, 'watched_at': '2026-12-22T10:00:00Z'}]})
        sk.add_history(self.p, 'episode', {'tmdb': '1399', 'imdb': 'tt0944947'}, season=2, episode=5, request=fake)
        self.assertEqual(fake.calls[-1][3], {'shows': [{'ids': {'tmdb': 1399, 'imdb': 'tt0944947'}, 'use_tmdb_seasons': True, 'seasons': [{'number': 2, 'episodes': [{'number': 5}]}]}]})
        with self.assertRaises(sk.Problem):
            sk.add_history(self.p, 'episode', {'tmdb': 1}, request=fake)

    def test_scrobble_start_pause_stop(self):
        fake = Fake((201, {}))
        for action, progress in (('start', 0), ('pause', 42.26), ('stop', 95)):
            self.assertTrue(sk.scrobble(self.p, action, 'movie', {'tmdb': 603}, progress, request=fake))
        self.assertEqual([c[1].split('?')[0] for c in fake.calls], ['https://api.simkl.com/scrobble/' + a for a in ('start', 'pause', 'stop')])
        self.assertEqual(fake.calls[1][3], {'progress': 42.3, 'movie': {'ids': {'tmdb': 603}}})
        sk.scrobble(self.p, 'stop', 'episode', {'tmdb': 1399}, 90, season=1, episode=3, request=fake)
        self.assertEqual(fake.calls[-1][3], {'progress': 90.0, 'show': {'ids': {'tmdb': 1399}}, 'episode': {'season': 1, 'number': 3}})
        self.assertTrue(sk.is_watched(80) and not sk.is_watched(79.9))
        with self.assertRaises(sk.Problem):
            sk.scrobble(self.p, 'rewind', 'movie', {'tmdb': 1}, 1, request=fake)

    def test_playback_is_normalised(self):
        fake = Fake((200, [{'progress': 33.5, 'type': 'movie', 'movie': {'title': 'M', 'ids': {'simkl': 9, 'imdb': 'tt1'}}},
                           {'progress': 10, 'type': 'episode', 'episode': {'season': 2, 'number': 4}, 'show': {'ids': {'tmdb': 7}}}]))
        rows = sk.playback(self.p, fake)
        self.assertEqual((fake.calls[0][0], fake.calls[0][1].split('?')[0]), ('GET', 'https://api.simkl.com/sync/playback'))
        self.assertEqual(rows, [{'kind': 'movie', 'ids': {'simkl': 9, 'imdb': 'tt1'}, 'progress': 33.5, 'season': None, 'episode': None},
                                {'kind': 'episode', 'ids': {'tmdb': 7}, 'progress': 10.0, 'season': 2, 'episode': 4}])

    def test_watched_is_normalised(self):
        movies = {'movies': [{'status': 'completed', 'last_watched_at': '2026-01-01T00:00:00Z', 'movie': {'ids': {'tmdb': 1}}},
                             {'status': 'plantowatch', 'movie': {'ids': {'tmdb': 2}}}]}
        shows = {'shows': [{'status': 'watching', 'last_watched_at': 'L', 'show': {'ids': {'tmdb': 5}},
                            'seasons': [{'number': 1, 'episodes': [{'number': 1, 'watched_at': 'A'}, {'number': 2}]}]}]}
        fake = Fake((200, movies), (200, shows), (200, {}))
        rows = sk.watched(self.p, since='2026-01-01T00:00:00Z', request=fake)
        first = urllib.parse.urlsplit(fake.calls[0][1])
        self.assertEqual(first.path, '/sync/all-items/movies')      # no trailing slash
        self.assertEqual(urllib.parse.parse_qs(first.query)['date_from'], ['2026-01-01T00:00:00Z'])
        self.assertEqual(urllib.parse.urlsplit(fake.calls[1][1]).path, '/sync/all-items/shows')
        self.assertEqual(rows, [{'kind': 'movie', 'ids': {'tmdb': 1}, 'season': None, 'episode': None, 'watched_at': '2026-01-01T00:00:00Z'},
                                {'kind': 'episode', 'ids': {'tmdb': 5}, 'season': 1, 'episode': 1, 'watched_at': 'A'}])      # episode 2 has no time of its own: not proven watched
        self.assertEqual(urllib.parse.parse_qs(urllib.parse.urlsplit(fake.calls[1][1]).query)['include_all_episodes'], ['original'])      # 'yes' makes up episodes nobody recorded

    def seen(self, group, *rows):
        """(tmdb, season, episode) of the episodes in one list; the other lists are empty, which Simkl answers with {}."""
        order = {'movies': 0, 'shows': 1, 'anime': 2}
        fake = Fake(*[(200, {group: list(rows)} if order[group] == at else {}) for at in range(3)])
        out = sk.watched(self.p, request=fake)
        self.assertEqual([urllib.parse.urlsplit(c[1]).path.rsplit('/', 1)[1] for c in fake.calls], ['movies', 'shows', 'anime'])
        for call in fake.calls[1:]:
            query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(call[1]).query))
            self.assertEqual((query['extended'], query['episode_watched_at'], query['include_all_episodes']), ('full,full_seasons_tmdb', 'yes', 'original'))
        return [(r['ids'].get('tmdb'), r['season'], r['episode']) for r in out]

    @staticmethod
    def row(tmdb, season, *episodes, **more):
        ext = more.pop('ext', None)
        return dict({'status': 'watching', 'show': {'ids': {'tmdb': tmdb}, 'ext_ids': {'tmdb': ext} if ext else None},
                     'seasons': [{'number': season, 'episodes': [dict(one, watched_at='A') for one in episodes]}]}, **more)

    def test_an_anime_season_is_told_in_tmdb_numbers(self):
        """api.simkl.org guides/anime.md: season 2 of Attack on Titan is a title of its own that starts at 1."""
        on = lambda number, season, episode, site='tmdb': {'number': number, site: {'season': season, 'episode': episode}}
        self.assertEqual(self.seen('anime', self.row('1429', 1, on(1, 2, 1), on(2, 2, 2), anime_type='tv')), [(1429, 2, 1), (1429, 2, 2)])
        self.assertEqual(self.seen('anime', self.row('37854', 1, on(199, 10, 4, 'tvdb'))), [(37854, 10, 4)])      # no TMDb numbers: TheTVDB's stand there instead
        self.assertEqual(self.seen('anime', self.row('1429', 1, {'number': 1})), [])      # neither: it could be any season's first
        self.assertEqual(self.seen('anime', self.row('1429', 1, on(1, 2, 1), status='plantowatch')), [])
        self.assertEqual(self.seen('anime', self.row('1333100', 1, on(1, 1, 1), anime_type='movie')), [])      # a film's id is no show's

    def test_a_show_is_told_in_tmdb_numbers_where_simkl_gives_them(self):
        """Simkl's own example, Medium: 3x2 is not on TMDb, 3x3 is TMDb's 3x2."""
        medium = self.row('36', 3, {'number': 1, 'tmdb': {'season': 3, 'episode': 1}}, {'number': 2}, {'number': 3, 'tmdb': {'season': 3, 'episode': 2}})
        self.assertEqual(self.seen('shows', medium), [(36, 3, 1), (36, 3, 2)])
        self.assertEqual(self.seen('shows', self.row('5', 1, {'number': 4})), [(5, 1, 4)])      # none at all: its own

    def test_an_episode_on_another_tmdb_show_is_told_under_that_show(self):
        """Simkl's own example, Will & Grace: seasons 9 to 11 are TMDb show 74321, seasons 1 to 3."""
        ext = [{'ext_id': '74321', 'seasons': [[9, 11]], 'episodes': None, 'ext_seasons': [[1, 3]], 'ext_episodes': None},
               {'ext_id': '74321', 'seasons': [0], 'episodes': [12], 'ext_seasons': [0], 'ext_episodes': [1]}]
        self.assertEqual(self.seen('shows', self.row('4454', 11, {'number': 18, 'tmdb': {'season': 3, 'episode': 18}}, ext=ext)), [(74321, 3, 18)])
        self.assertEqual(self.seen('shows', self.row('4454', 8, {'number': 1, 'tmdb': {'season': 8, 'episode': 1}}, ext=ext)), [(4454, 8, 1)])
        self.assertEqual(self.seen('shows', self.row('4454', 0, {'number': 12, 'tmdb': {'season': 0, 'episode': 1}}, {'number': 3, 'tmdb': {'season': 0, 'episode': 3}}, ext=ext)),
                         [(74321, 0, 1), (4454, 0, 3)])

    def test_a_place_in_an_anime(self):
        place = {'progress': 40, 'type': 'episode', 'anime': {'ids': {'tmdb': '1429'}, 'anime_type': 'tv'}, 'episode': {'season': 1, 'number': 4, 'tvdb_season': 2, 'tvdb_number': 4}}
        bare = dict(place, episode={'season': 1, 'number': 4})      # which season it is nobody says
        rows = sk.playback(self.p, Fake((200, [place, bare])))
        self.assertEqual([(r['ids'], r['season'], r['episode']) for r in rows], [({'tmdb': 1429}, 2, 4)])

    def test_sign_out_removes_only_simkl(self):
        more_token.save('realdebrid', {'access': 'rd-token'}, self.p)
        more_token.save('premiumize', {'access': 'pm-token'}, self.p)
        self.assertTrue(sk.signed_in(self.p))
        self.assertTrue(sk.sign_out(self.p))
        self.assertFalse(sk.signed_in(self.p))
        self.assertEqual(more_token.get('realdebrid', self.p), 'rd-token')
        self.assertEqual(more_token.get('premiumize', self.p), 'pm-token')

    def test_a_sign_in_has_a_mark_of_its_own_until_the_accounts_number_is_known(self):
        with tempfile.TemporaryDirectory() as home:
            sk.save_token(home, 'one', '', 'r', 0)
            mark = sk.whose(home)
            sk.save_token(home, 'one', 'Sam', 'r', 0)      # saved again with the name
            self.assertEqual((sk.whose(home), sk.is_mine(home, mark), sk.is_mine(home, None)), (mark, True, False))
            with mock.patch.object(sk, '_call', return_value={'user': {'name': 'Sam'}, 'account': {'id': 7}}) as call:
                sk.know_account(home)
                sk.know_account(home)
            self.assertEqual((call.call_count, sk.whose(home), sk.is_mine(home, mark)), (1, '7', True))
            sk.save_token(home, 'two', '', 'r', 0)
            self.assertFalse(sk.is_mine(home, mark) or sk.is_mine(home, '7'))
            more_token.save('simkl', {'access': 'old'}, home)      # from before 1.5
            self.assertTrue(sk.whose(home) is None and sk.is_mine(home, None))


if __name__ == '__main__':
    unittest.main()
