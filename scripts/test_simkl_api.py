import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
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
        for call in (lambda: sk.start_pin(fake), lambda: sk.poll_pin('X', fake), lambda: sk.account(self.p, fake),
                     lambda: sk.scrobble(self.p, 'start', 'movie', {'tmdb': 1}, 5, request=fake)):
            with self.assertRaises(sk.Problem) as ctx:
                call()
            self.assertEqual(ctx.exception.kind, 'not_set_up')
            self.assertIn('not set up', str(ctx.exception))
        self.assertEqual(fake.calls, [])

    def test_pin_start_and_poll_states(self):
        fake = Fake((200, {'result': 'OK', 'user_code': 'AB12', 'verification_url': 'https://simkl.com/pin', 'expires_in': 900, 'interval': 5}))
        started = sk.start_pin(fake)
        self.assertEqual(started, {'user_code': 'AB12', 'verification_url': 'https://simkl.com/pin', 'expires_in': 900, 'interval': 5})
        self.assertEqual(fake.calls[0][:2], ('GET', 'https://api.simkl.com/oauth/pin?client_id=' + CID))
        self.assertEqual(sk.poll_pin('AB12', Fake((200, {'result': 'KO', 'message': 'Authorization pending'}))), ('waiting', ''))
        self.assertEqual(sk.poll_pin('AB12', Fake((200, {'result': 'OK', 'access_token': TOKEN}))), ('signed_in', TOKEN))
        self.assertEqual(sk.poll_pin('AB12', Fake((404, None))), ('expired', ''))
        self.assertEqual(sk.poll_pin('AB12', Fake(OSError('offline'))), ('error', ''))
        self.assertEqual(sk.poll_pin('AB12', Fake((503, None))), ('error', ''))
        poll = Fake((200, {'result': 'KO'}))
        sk.poll_pin('AB12', poll)
        self.assertEqual(poll.calls[0][1], 'https://api.simkl.com/oauth/pin/AB12?client_id=' + CID)

    def test_headers_carry_the_token_but_errors_never_do(self):
        fake = Fake((200, {'user': {'name': 'Sam'}}))
        self.assertEqual(sk.account(self.p, fake), 'Sam')
        method, url, headers, body = fake.calls[0]
        self.assertEqual((method, url), ('GET', 'https://api.simkl.com/users/settings'))
        self.assertEqual(headers, {'Authorization': 'Bearer ' + TOKEN, 'simkl-api-key': CID, 'Content-Type': 'application/json'})
        for answer in ((401, None), (429, None), (500, None), (400, None), OSError('boom ' + TOKEN + CID)):
            with self.assertRaises(sk.Problem) as ctx:
                sk.account(self.p, Fake(answer))
            self.assertNotIn(TOKEN, str(ctx.exception))
            self.assertNotIn(CID, str(ctx.exception))
            self.assertNotIn(TOKEN, repr(ctx.exception))

    def test_status_kinds(self):
        kinds = {}
        for status in (401, 429, 502, 400):
            with self.assertRaises(sk.Problem) as ctx:
                sk.account(self.p, Fake((status, None)))
            kinds[status] = ctx.exception.kind
        self.assertEqual(kinds, {401: 'sign_in_again', 429: 'retry', 502: 'retry', 400: 'other'})
        with self.assertRaises(sk.Problem) as ctx:
            sk.account(self.p, Fake(OSError('x')))
        self.assertEqual(ctx.exception.kind, 'network')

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
        self.assertEqual(fake.calls[-1][:2], ('POST', 'https://api.simkl.com/sync/history'))
        self.assertEqual(fake.calls[-1][3], {'movies': [{'ids': {'tmdb': 603, 'imdb': 'tt0133093'}, 'watched_at': '2026-12-22T10:00:00Z'}]})
        sk.add_history(self.p, 'episode', {'tmdb': '1399', 'imdb': 'tt0944947'}, season=2, episode=5, request=fake)
        self.assertEqual(fake.calls[-1][3], {'shows': [{'ids': {'tmdb': 1399, 'imdb': 'tt0944947'}, 'seasons': [{'number': 2, 'episodes': [{'number': 5}]}]}]})
        with self.assertRaises(sk.Problem):
            sk.add_history(self.p, 'episode', {'tmdb': 1}, request=fake)

    def test_scrobble_start_pause_stop(self):
        fake = Fake((201, {}))
        for action, progress in (('start', 0), ('pause', 42.26), ('stop', 95)):
            self.assertTrue(sk.scrobble(self.p, action, 'movie', {'tmdb': 603}, progress, request=fake))
        self.assertEqual([c[1] for c in fake.calls], ['https://api.simkl.com/scrobble/' + a for a in ('start', 'pause', 'stop')])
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
        self.assertEqual(fake.calls[0][:2], ('GET', 'https://api.simkl.com/sync/playback'))
        self.assertEqual(rows, [{'kind': 'movie', 'ids': {'simkl': 9, 'imdb': 'tt1'}, 'progress': 33.5, 'season': None, 'episode': None},
                                {'kind': 'episode', 'ids': {'tmdb': 7}, 'progress': 10.0, 'season': 2, 'episode': 4}])

    def test_watched_is_normalised(self):
        movies = {'movies': [{'status': 'completed', 'last_watched_at': '2026-01-01T00:00:00Z', 'movie': {'ids': {'tmdb': 1}}},
                             {'status': 'plantowatch', 'movie': {'ids': {'tmdb': 2}}}]}
        shows = {'shows': [{'status': 'watching', 'last_watched_at': 'L', 'show': {'ids': {'tmdb': 5}},
                            'seasons': [{'number': 1, 'episodes': [{'number': 1, 'watched_at': 'A'}, {'number': 2}]}]}]}
        fake = Fake((200, movies), (200, shows))
        rows = sk.watched(self.p, since='2026-01-01T00:00:00Z', request=fake)
        self.assertEqual(fake.calls[0][1], 'https://api.simkl.com/sync/all-items/movies/?date_from=2026-01-01T00%3A00%3A00Z')
        self.assertEqual(rows, [{'kind': 'movie', 'ids': {'tmdb': 1}, 'season': None, 'episode': None, 'watched_at': '2026-01-01T00:00:00Z'},
                                {'kind': 'episode', 'ids': {'tmdb': 5}, 'season': 1, 'episode': 1, 'watched_at': 'A'},
                                {'kind': 'episode', 'ids': {'tmdb': 5}, 'season': 1, 'episode': 2, 'watched_at': 'L'}])

    def test_sign_out_removes_only_simkl(self):
        more_token.save('realdebrid', {'access': 'rd-token'}, self.p)
        more_token.save('premiumize', {'access': 'pm-token'}, self.p)
        self.assertTrue(sk.signed_in(self.p))
        self.assertTrue(sk.sign_out(self.p))
        self.assertFalse(sk.signed_in(self.p))
        self.assertEqual(more_token.get('realdebrid', self.p), 'rd-token')
        self.assertEqual(more_token.get('premiumize', self.p), 'pm-token')


if __name__ == '__main__':
    unittest.main()
