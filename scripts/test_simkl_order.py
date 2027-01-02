"""Started on one device, shown on the others: what must never go wrong between the player, the threads that tell Simkl and the sync (H09, 2026-12-30). Whose it is, what is newer,
what is kept while it cannot be told, and what a finished title does. The whole way over two devices is test_two_devices_simkl.py. Nothing reaches a network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import test_simkl_sync as base
from test_simkl_sync import EPISODE, MOVIE, ios_continue, simkl_api, st, sy

KEY = 'movie:603::'
OTHER = {'kind': 'movie', 'tmdb': '604'}


def iso(when):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(when))


def entry(position=300, total=1000, played=1000, **more):
    return dict({'kind': 'movie', 'tmdb_id': '603', 'title': 'x', 'position': position, 'total': total, 'played': played}, **more)


class Base(base.Base):
    def setUp(self):
        super().setUp()
        rest = mock.patch.object(sy, '_rest', lambda seconds: None, create=True)
        rest.start()
        self.addCleanup(rest.stop)

    def problem(self, kind):
        return simkl_api.Problem('x', kind)

    def seeded(self, **more):
        self.files.write(ios_continue.STORE, json.dumps(dict({'items': {KEY: entry()}, 'current': KEY}, **more)))


class Server(object):
    """Simkl behind the real client: who asks is told by the token."""
    def __init__(self):
        self.asked, self.before, self.answers = [], None, {}

    def __call__(self, method, url, headers, body):
        path = url.split('?')[0][len(simkl_api.API):]
        who = headers.get('Authorization', '')[len('Bearer '):]
        self.asked.append((who, path))
        if self.before:
            act, self.before = self.before, None
            act()
        found = self.answers.get(path, (200, {}))
        return found(who, body) if callable(found) else found


class Whose(Base):
    """1. A stop on its way while somebody else signs in; a token renewed for the one who left."""
    def setUp(self):
        super().setUp()
        self.server = Server()
        for patch in (mock.patch.object(simkl_api, 'default_request', self.server), mock.patch.object(simkl_api, '_ahead', [0.0])):
            patch.start()
            self.addCleanup(patch.stop)
        simkl_api.save_token(self.p, 'token-a', 'A', 'renew-a', time.time() + 6 * 86400)

    def swap(self):
        simkl_api.sign_out(self.p)
        simkl_api.save_token(self.p, 'token-b', 'B', 'renew-b', time.time() + 6 * 86400)

    def runtime(self, waiting):
        self.seeded()
        return sy.Runtime(self.p, simkl_api, self.store, lambda: self.now, waiting.append)

    def watched(self, percent, during=False):
        waiting = []
        rt = self.runtime(waiting)
        self.now = (percent * 10.0, 1000.0)
        rt.event('Player.OnAVStart')
        for work in waiting:
            work()
        del waiting[:]
        rt.tick()
        rt.event('Player.OnStop')
        if during:
            self.server.before = self.swap
        else:
            self.swap()
        for work in waiting:
            work()
        return rt

    def test_a_stop_that_comes_late_is_not_told_to_the_next_person(self):
        self.watched(95)
        self.assertEqual([p for who, p in self.server.asked if who == 'token-b'], [])

    def test_and_it_waits_for_the_person_it_belongs_to(self):
        mine = simkl_api.whose(self.p)
        self.watched(95)
        self.assertEqual([row['whose'] for row in sy.queue_load(self.p)], [mine])
        self.assertFalse(simkl_api.is_mine(self.p, mine))

    def test_a_place_too(self):
        self.watched(40)
        self.assertEqual([p for who, p in self.server.asked if who == 'token-b'], [])
        self.assertEqual(len(sy._rows(self.p)), 1)

    def test_a_renewal_that_ends_after_the_change_does_not_bring_the_first_one_back(self):
        self.server.answers['/oauth2/token'] = (200, {'access_token': 'token-a2', 'refresh_token': 'renew-a', 'expires_in': 9})
        self.server.before = self.swap
        with self.assertRaises(simkl_api.Problem):
            simkl_api.refresh(self.p)
        self.assertEqual(simkl_api.more_token.get('simkl', self.p), 'token-b')

    def test_nor_after_signing_out(self):
        self.server.answers['/oauth2/token'] = (200, {'access_token': 'token-a2', 'expires_in': 9})
        self.server.before = lambda: simkl_api.sign_out(self.p)
        with self.assertRaises(simkl_api.Problem):
            simkl_api.refresh(self.p)
        self.assertFalse(simkl_api.signed_in(self.p))

    def test_a_refused_renewal_does_not_mark_the_next_persons_sign_in(self):
        self.server.answers['/oauth2/token'] = (400, {'error': 'invalid_grant'})
        self.server.before = self.swap
        with self.assertRaises(simkl_api.Problem):
            simkl_api.refresh(self.p)
        self.assertFalse(simkl_api.needs_sign_in(self.p))

    def test_two_at_once_a_token_that_was_just_renewed_is_no_reason_to_sign_in_again(self):
        def renewed():
            record = dict(simkl_api.more_token.read('simkl', self.p), access='token-a2')
            simkl_api.more_token.save('simkl', record, self.p)
        self.server.answers['/x'] = lambda who, body: (200, {'ok': 1}) if who == 'token-a2' else (401, None)
        self.server.answers['/oauth2/token'] = (400, {'error': 'invalid_grant'})
        self.server.before = renewed      # the other thread was first
        self.assertEqual(simkl_api._call(self.p, 'GET', '/x'), {'ok': 1})
        self.assertFalse(simkl_api.needs_sign_in(self.p))
        self.assertEqual([p for _, p in self.server.asked], ['/x', '/x'])      # and it is not renewed again: that would end the other one's

    def test_the_account_number_of_one_is_not_written_on_the_other(self):
        self.server.answers['/users/settings'] = (200, {'user': {'name': 'A'}, 'account': {'id': 7}})
        self.server.before = self.swap
        try:
            simkl_api.account(self.p)
        except simkl_api.Problem:
            pass
        self.assertIsNone(simkl_api.more_token.read('simkl', self.p).get('account_id'))

    def test_a_sync_that_is_under_way_stops(self):
        self.seeded()
        def places(who, body):
            self.swap()
            return 200, [{'progress': 50, 'paused_at': iso(time.time()), 'movie': {'ids': {'tmdb': 603}}}]
        self.server.answers['/sync/playback'] = places
        self.assertNotEqual(sy.run_cycle(self.p, simkl_api, self.store, now=time.time()), 'done')
        self.assertEqual(self.data()['items'][KEY]['position'], 300)
        self.assertEqual(st.last_sync(self.p), 0)
        self.assertEqual([p for who, p in self.server.asked if who == 'token-b'], [])


class Order(Base):
    """5. An older place never beats a newer one."""
    def runtime(self):
        self.seeded()
        self.waiting, self.now, self.clock = [], (0.0, 1000.0), [1000]
        return sy.Runtime(self.p, self.api, self.store, lambda: self.now, self.waiting.append, clock=lambda: self.clock[0])

    def go(self, rt, at, method):
        self.now = (at, 1000.0)
        rt.tick()
        rt.event(method)
        self.clock[0] += 10

    def test_the_threads_may_run_in_any_order(self):
        rt = self.runtime()
        self.go(rt, 100, 'Player.OnAVStart')
        self.go(rt, 200, 'Player.OnPause')
        self.go(rt, 650, 'Player.OnStop')
        for work in reversed(self.waiting):
            work()
        self.assertEqual(self.api.scrobbles[-1][:3], ('stop', 'movie', 65.0))
        self.assertNotIn(20.0, [s[2] for s in self.api.scrobbles[1:]])

    def test_a_kept_place_has_the_time_it_was_made(self):
        rt = self.runtime()
        self.go(rt, 100, 'Player.OnAVStart')
        self.go(rt, 200, 'Player.OnPause')
        self.clock[0] = 9999
        self.api.fail = self.problem('network')
        for work in self.waiting:
            work()
        self.assertEqual([row['at'] for row in sy._rows(self.p)], [1010])

    def test_what_was_finished_is_told_even_when_it_is_started_again_at_once(self):
        rt = self.runtime()
        self.go(rt, 100, 'Player.OnAVStart')
        self.go(rt, 950, 'Player.OnStop')
        self.go(rt, 10, 'Player.OnAVStart')
        for work in self.waiting:
            work()
        self.assertIn(('stop', 95.0), [(s[0], s[2]) for s in self.api.scrobbles])
        self.assertEqual(self.api.scrobbles[-1][0], 'start')

    def test_a_thread_that_would_not_start_or_broke_stops_nothing(self):
        rt = self.runtime()
        good, rt.spawn = rt.spawn, mock.Mock(side_effect=RuntimeError("can't start new thread"))
        with self.assertRaises(RuntimeError):
            self.go(rt, 100, 'Player.OnAVStart')
        rt.spawn = good
        self.go(rt, 650, 'Player.OnStop')
        self.waiting.pop()()
        self.assertEqual(self.api.scrobbles[-1][:3], ('stop', 'movie', 65.0))

    def test_a_kept_place_gives_way_to_a_later_one_made_here(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {KEY: entry(650, played=2000)}}))
        self.assertFalse(self.store.still(MOVIE, 20, 1000))
        self.assertTrue(self.store.still(MOVIE, 65, 1000))      # the same place, saved again while it stood on pause
        self.assertTrue(self.store.still(MOVIE, 20, 1990))      # the player's own save comes a moment after the stop

    def test_a_removed_title_is_not_told_and_so_does_not_come_back(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {KEY: entry(200, played=1000)}, 'hidden': {KEY: 1500}}))
        self.assertFalse(self.store.still(MOVIE, 20, 1000))
        self.assertTrue(self.store.still(MOVIE, 20, 1600))

    def test_simkls_places_are_asked_again_while_a_long_list_is_sent(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {KEY: entry(200), 'movie:604::': entry(200, tmdb_id='604')}}))
        sy.queue_place(self.p, MOVIE, 20, 1000)
        sy.queue_place(self.p, OTHER, 20, 1000)
        clock = [0]
        def slow(*a, **k):
            clock[0] += 60
            self.api.playing = [{'kind': 'movie', 'ids': {'tmdb': 604}, 'progress': 70.0, 'season': None, 'episode': None, 'paused_at': iso(5000)}]
            self.sent.append(a[3]['tmdb'])
        self.sent = []
        with mock.patch.object(sy, '_tick', lambda: clock[0], create=True), mock.patch.object(self.api, 'scrobble', slow):
            sy.send_places(self.p, self.api, self.store)
        self.assertEqual(self.sent, ['603'])


class Clocks(Base):
    """9. Which one is newer."""
    def test_a_time_with_an_offset(self):
        for text in ('2026-12-30T12:00:00+02:00', '2026-12-30T12:00:00.123+0200', '2026-12-30T05:30:00-04:30', '2026-12-30T10:00:00.000Z', '2026-12-30T10:00:00'):
            self.assertEqual(sy._epoch(text), 1798624800, text)
        for text in ('', None, 'x', '2026-12-30'):
            self.assertEqual(sy._epoch(text), 0)

    def test_started_again_from_the_beginning_here_is_newer(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {KEY: entry(0, played=2000)}}))
        row = {'kind': 'movie', 'ids': {'tmdb': 603}, 'progress': 60.0, 'paused_at': iso(1000)}
        self.assertFalse(self.store.raise_resume(row))
        self.assertEqual(self.data()['items'][KEY]['position'], 0)
        self.assertTrue(self.store.raise_resume(dict(row, paused_at=iso(3000))))


class Finished(Base):
    """7. What was finished does not come back; what is watched again counts."""
    def row(self, at, **more):
        return dict({'kind': 'movie', 'ids': {'tmdb': 603}, 'season': None, 'episode': None, 'watched_at': iso(at) if at else ''}, **more)

    def test_finished_once_more_elsewhere_is_remembered_without_a_card(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {}}))
        self.assertTrue(self.store.raise_resume({'kind': 'movie', 'ids': {'tmdb': 603}, 'progress': 100.0, 'paused_at': iso(5000)}))
        self.assertEqual(self.data()['done'][KEY], 5000)
        self.assertFalse(self.store.raise_resume({'kind': 'movie', 'ids': {'tmdb': 603}, 'progress': 100.0, 'paused_at': iso(5000)}))      # known: the row is not loaded again each time
        self.assertEqual(self.store.unknown({'kind': 'movie', 'ids': {'tmdb': 603}, 'progress': 40.0, 'paused_at': iso(4000)}), '')

    def test_started_again_half_a_minute_after_the_end(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {KEY: entry(120, played=1030)}, 'done': {KEY: 1001}}))
        self.store.mark_watched([self.row(1000)], now=1040)
        self.assertIn(KEY, self.data()['items'])

    def test_an_episode_too(self):
        one = {'kind': 'episode', 'tmdb_id': '1399', 'season': '1', 'episode': '2', 'position': 120, 'total': 1000, 'played': 1030}
        self.files.write(ios_continue.STORE, json.dumps({'items': {'episode:1399:1:2': one}, 'show_done': {'tmdb:1399': 1001}}))
        self.store.mark_watched([{'kind': 'episode', 'ids': {'tmdb': 1399}, 'season': 1, 'episode': 2, 'watched_at': iso(1000)}], now=1040)
        self.assertIn('episode:1399:1:2', self.data()['items'])

    def test_a_watched_mark_without_a_time_does_not_take_a_place_away_that_was_played(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {KEY: entry(300)}, 'done': {KEY: 500}}))
        self.store.mark_watched([self.row(0)], now=1040)
        self.assertIn(KEY, self.data()['items'])      # finished here at 500, played again at 1000

    def test_stopped_at_85_percent_goes_with_the_next_sync(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {KEY: entry(850, played=1000)}}))
        self.store.mark_watched([self.row(1000)], now=1040)
        self.assertEqual(self.data()['items'], {})


class Kept(Base):
    """3 and 4. What was not told yet survives an expired sign-in, two writers and a full disk."""
    def test_an_expired_sign_in_keeps_everything(self):
        for kind in ('sign_in_again', 'not_set_up'):
            sy.queue_add(self.p, MOVIE, 1)
            sy.queue_add(self.p, EPISODE, 2)
            self.api.fail = self.problem(kind)
            self.assertEqual(sy.flush_queue(self.p, self.api), (0, 2))
            self.assertEqual(len(sy.queue_load(self.p)), 2)

    def test_finished_and_places_while_it_is_expired_are_kept(self):
        self.api.fail = self.problem('sign_in_again')
        self.assertEqual(sy.on_stop(self.p, MOVIE, 95, 100, self.api, now=5, notify=self.notify), 'queued')
        sy.on_stop(self.p, EPISODE, 40, 100, self.api, now=6)
        rows = sy._rows(self.p)
        self.assertEqual([bool(r.get('item')) for r in rows], [True, False])
        self.assertEqual(self.notes, ['Simkl'])      # said once

    def test_kept_places_wait_too(self):
        self.seeded()
        sy.queue_place(self.p, MOVIE, 30, 1000)
        self.api.scrobble = mock.Mock(side_effect=self.problem('sign_in_again'))
        with self.assertRaises(simkl_api.Problem):
            sy.send_places(self.p, self.api, self.store)
        self.assertEqual(len(sy._rows(self.p)), 1)

    def test_what_comes_in_while_the_list_is_sent_stays(self):
        sy.queue_add(self.p, MOVIE, 1000)
        self.api.add_history = lambda *a, **k: sy.queue_add(self.p, OTHER, 2000)
        self.assertEqual(sy.flush_queue(self.p, self.api)[0], 1)
        self.assertEqual([r['item']['tmdb'] for r in sy.queue_load(self.p)], ['604'])

    def test_many_writers(self):
        def one(n):
            for i in range(6):
                sy.queue_add(self.p, {'kind': 'movie', 'tmdb': str(n * 100 + i)}, 1)
        threads = [threading.Thread(target=one, args=(n,)) for n in range(1, 6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(30)
        self.assertEqual(len(sy.queue_load(self.p)), 30)

    def test_kept_is_only_said_when_it_was_saved(self):
        self.api.fail = self.problem('network')
        with mock.patch.object(sy, '_queue_save', lambda *a: False):
            self.assertEqual(sy.on_finished(self.p, MOVIE, self.api, 99), 'dropped')

    def test_a_broken_list_is_put_aside_not_written_over(self):
        where = Path(self.p) / sy.QUEUE
        where.write_text('[{"item": {"kind"', encoding='utf-8')
        self.assertTrue(sy.queue_add(self.p, MOVIE, 1))
        self.assertEqual(len(sy.queue_load(self.p)), 1)
        self.assertEqual(Path(str(where) + '.broken').read_text(encoding='utf-8'), '[{"item": {"kind"')

    def test_a_full_list_gives_up_places_first_and_nothing_of_another_account(self):
        with mock.patch.object(sy, 'QUEUE_MAX', 3):
            sy.queue_add(self.p, MOVIE, 1, 'other')
            sy.queue_place(self.p, OTHER, 20, 2, 'me')
            for n in (1, 2, 3):
                sy.queue_add(self.p, {'kind': 'movie', 'tmdb': str(n)}, 2 + n, 'me')
            rows = sy._rows(self.p)
        self.assertEqual([(r['whose'], bool(r.get('item'))) for r in rows], [('other', True), ('me', True), ('me', True)])
        self.assertEqual(rows[-1]['item']['tmdb'], '3')


class History(Base):
    """6. The watched list has its own mark of how far it got."""
    def test_switched_off_for_a_while_misses_nothing(self):
        st.set(self.p, 'import', False)
        self.assertEqual(sy.run_cycle(self.p, self.api, self.store, now=100000), 'done')
        st.set(self.p, 'import', True)
        self.api.since = 'not asked'
        sy.run_cycle(self.p, self.api, self.store, now=101000)
        self.assertIsNone(self.api.since)

    def test_off_after_it_was_on_goes_on_from_there(self):
        sy.run_cycle(self.p, self.api, self.store, now=100000)
        st.set(self.p, 'import', False)
        sy.run_cycle(self.p, self.api, self.store, now=900000)
        st.set(self.p, 'import', True)
        sy.run_cycle(self.p, self.api, self.store, now=901000)
        self.assertEqual(self.api.since, iso(100000 - sy.OVERLAP))

    def test_a_library_that_could_not_be_told_is_told_next_time(self):
        self.api.done = [{'kind': 'movie', 'ids': {'tmdb': 603}, 'season': None, 'episode': None, 'watched_at': iso(99000)}]
        told = []
        def library(rows):
            told.append(len(rows))
            if len(told) == 1:
                raise RuntimeError('busy')
        self.assertEqual(sy.run_cycle(self.p, self.api, self.store, library, now=100000), 'done')
        sy.run_cycle(self.p, self.api, self.store, library, now=101000)
        self.assertIsNone(self.api.since)
        self.assertEqual(told, [1, 1])

    def test_an_answer_that_cannot_be_read_is_not_an_empty_list(self):
        page = mock.MagicMock()
        page.__enter__.return_value = mock.Mock(status=200, headers={}, read=lambda: b'<html>please log in</html>')
        with mock.patch.object(simkl_api.urllib.request, 'urlopen', return_value=page), self.assertRaises(ValueError):
            simkl_api.default_request('GET', simkl_api.API + '/sync/all-items/movies')

    def test_a_playback_answer_of_another_shape_is_no_empty_list_either(self):
        for ask, answer in ((simkl_api.watched, 'x'), (simkl_api.watched, [1]), (simkl_api.playback, {'error': 'x'})):
            with mock.patch.object(simkl_api, '_call', return_value=answer), self.assertRaises(simkl_api.Problem):
                ask(self.p)
        for nothing in (None, {}, []):
            with mock.patch.object(simkl_api, '_call', return_value=nothing):
                self.assertEqual((simkl_api.watched(self.p), simkl_api.playback(self.p) if nothing != {} else []), ([], []))


class Quiet(Base):
    """10. Simkl's own limits: one write a second, 500 requests a day for one person on all devices."""
    def test_busy_stops_the_turn(self):
        sy.queue_add(self.p, MOVIE, 1000)
        self.api.add_history = mock.Mock(side_effect=self.problem('retry'))
        self.api.playback = self.api.watched = mock.Mock(side_effect=AssertionError('asked after it said stop'))
        self.assertEqual(sy.run_cycle(self.p, self.api, self.store, now=2000), 'retry')
        self.assertEqual(st.last_sync(self.p), 0)

    def test_the_write_lock_is_no_refusal(self):
        with self.assertRaises(simkl_api.Problem) as caught:
            simkl_api._check(400, {'error': 'RATE_LIMIT'})
        self.assertEqual(caught.exception.kind, 'retry')
        with self.assertRaises(simkl_api.Problem) as caught:
            simkl_api._check(400, {'error': 'empty_field'})
        self.assertEqual(caught.exception.kind, 'other')

    def test_one_write_a_second(self):
        rests = []
        for n in range(3):
            sy.queue_add(self.p, {'kind': 'movie', 'tmdb': str(n)}, n)
        with mock.patch.object(sy, '_rest', rests.append):
            sy.flush_queue(self.p, self.api)
        self.assertEqual([r >= 1 for r in rests], [True, True])

    def test_nothing_new_at_simkl_costs_one_question(self):
        asked = []
        self.api.activities = lambda profile: asked.append('activities') or self.stamp
        self.api.playback = lambda profile: asked.append('playback') or []
        self.api.watched = lambda profile, since=None: asked.append('watched') or []
        self.stamp = '2026-12-30T10:00:00Z'
        sy.run_cycle(self.p, self.api, self.store, now=1000)
        self.assertEqual(asked, ['activities', 'watched', 'playback'])
        del asked[:]
        self.assertEqual(sy.run_cycle(self.p, self.api, self.store, now=2000), 'done')
        self.assertEqual(asked, ['activities'])
        self.assertEqual(st.last_sync(self.p), 2000)
        sy.run_cycle(self.p, self.api, self.store, now=2500, everything=True)      # Sync now
        self.assertEqual(asked[1:], ['activities', 'watched', 'playback'])
        del asked[:]
        st.set(self.p, 'import', False)      # another choice: asked again
        sy.run_cycle(self.p, self.api, self.store, now=3000)
        self.assertEqual(asked, ['activities', 'playback'])
        del asked[:]
        self.stamp = '2026-12-30T11:00:00Z'
        sy.run_cycle(self.p, self.api, self.store, now=4000)
        self.assertEqual(asked, ['activities', 'playback'])

    def test_a_title_whose_name_could_not_be_had_is_asked_for_again(self):
        self.api.activities = lambda profile: 'same'
        self.api.playing = [{'kind': 'movie', 'ids': {'tmdb': 603}, 'progress': 40.0, 'season': None, 'episode': None, 'paused_at': iso(900)}]
        found = [{}, {'title': 'x', 'total': 6000}]
        for now in (1000, 2000):
            sy.run_cycle(self.p, self.api, self.store, now=now, details=lambda row: found.pop(0))
        self.assertIn(KEY, self.data()['items'])


if __name__ == '__main__':
    unittest.main()
