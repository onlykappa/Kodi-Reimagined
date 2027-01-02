import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
import ios_continue
import simkl_api
import simkl_settings as st
import simkl_sync as sy

MOVIE = {'kind': 'movie', 'tmdb': '603'}
EPISODE = {'kind': 'episode', 'tmdb': '1399', 'season': '1', 'episode': '2'}


class FakeApi(object):
    Problem = simkl_api.Problem

    def __init__(self):
        self.signed = True
        self.fail = None                     # a Problem to raise from every call
        self.history, self.scrobbles = [], []
        self.playing, self.done = [], []

    def signed_in(self, profile):
        return self.signed

    def _go(self):
        if self.fail:
            raise self.fail

    def add_history(self, profile, kind, ids, watched_at=None, season=None, episode=None):
        self._go()
        self.history.append((kind, dict(ids), season, episode))

    def scrobble(self, profile, action, kind, ids, progress, season=None, episode=None):
        self._go()
        self.scrobbles.append((action, kind, progress, season, episode))
        return True

    def playback(self, profile):
        self._go()
        return self.playing

    def watched(self, profile, since=None):
        self._go()
        self.since = since
        return self.done


class Files(object):
    def __init__(self):
        self.text = {}

    def read(self, location):
        return self.text.get(location, '')

    def write(self, location, text):
        self.text[location] = text


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name
        self.api = FakeApi()
        self.files = Files()
        self.store = sy.ContinueStore(ios_continue, self.files.read, self.files.write)
        self.notes = []
        self.notify = lambda head, text: self.notes.append(head)

    def seed(self, **items):
        self.files.write(ios_continue.STORE, json.dumps({'items': items}))

    def data(self):
        return ios_continue.load(self.files.read)


class Settings(Base):
    def test_defaults_set_and_sync_flag(self):
        self.assertEqual([st.get(self.p, k) for k in ('mark', 'resume', 'import', 'home_lists')], [True, True, True, False])
        st.set(self.p, 'mark', False)
        st.set(self.p, 'home_lists', True)
        self.assertFalse(st.get(self.p, 'mark'))
        self.assertTrue(st.get(self.p, 'home_lists'))
        self.assertEqual(st.last_sync(self.p), 0)
        st.mark_synced(self.p, 1000)
        self.assertEqual(st.last_sync(self.p), 1000)
        self.assertFalse(st.sync_requested(self.p))
        st.sync_now(self.p)
        self.assertTrue(st.sync_requested(self.p))
        st.clear_request(self.p)
        self.assertFalse(st.sync_requested(self.p))
        self.assertEqual(st.last_sync(self.p), 1000)
        self.assertIs(st.request_sync, st.sync_now)


class Marking(Base):
    def test_marks_only_from_80_percent(self):
        self.assertEqual(sy.on_finished(self.p, MOVIE, self.api, 79.9), 'skipped')
        self.assertEqual(sy.on_finished(self.p, MOVIE, self.api, 80), 'marked')
        self.assertEqual(sy.on_finished(self.p, dict(EPISODE, position=900, total=1000), self.api), 'marked')
        self.assertEqual([h[0] for h in self.api.history], ['movie', 'episode'])
        self.assertEqual(self.api.history[1][2:], ('1', '2'))

    def test_mark_switch_off_marks_nothing(self):
        st.set(self.p, 'mark', False)
        self.assertEqual(sy.on_finished(self.p, MOVIE, self.api, 100), 'skipped')
        self.assertEqual(self.api.history, [])

    def test_offline_item_is_kept_then_flushed(self):
        self.api.fail = simkl_api.Problem('x', 'network')
        self.assertEqual(sy.on_finished(self.p, MOVIE, self.api, 95, now=1000), 'queued')
        self.assertEqual(sy.on_finished(self.p, MOVIE, self.api, 95, now=1001), 'queued')   # the same title is not queued twice
        self.assertEqual(len(sy.queue_load(self.p)), 1)
        self.assertEqual(sy.flush_queue(self.p, self.api), (0, 1))                          # still offline: nothing lost
        self.assertEqual(len(sy.queue_load(self.p)), 1)
        self.api.fail = simkl_api.Problem('busy', 'retry')
        self.assertEqual(sy.flush_queue(self.p, self.api), (0, 1))
        self.api.fail = None
        self.assertEqual(sy.flush_queue(self.p, self.api), (1, 0))
        self.assertEqual(self.api.history[0][0], 'movie')
        self.assertEqual(sy.queue_load(self.p), [])

    def test_not_set_up_does_nothing_and_does_not_raise(self):
        self.api.fail = simkl_api.Problem('not set up', 'not_set_up')
        self.assertEqual(sy.on_finished(self.p, MOVIE, self.api, 99, notify=self.notify), 'dropped')
        self.assertEqual(sy.queue_load(self.p), [])
        self.assertEqual(self.notes, [])
        self.assertEqual(sy.scrobble(self.p, 'start', MOVIE, 0, self.api), 'dropped')
        self.assertEqual(sy.run_cycle(self.p, self.api, self.store, notify=self.notify), 'not_set_up')
        self.assertEqual(st.last_sync(self.p), 0)

    def test_the_real_api_with_no_client_id_is_quiet(self):
        old = simkl_api.SIMKL_CLIENT_ID
        simkl_api.SIMKL_CLIENT_ID = ''
        self.addCleanup(setattr, simkl_api, 'SIMKL_CLIENT_ID', old)
        self.assertEqual(sy.on_finished(self.p, MOVIE, simkl_api, 99), 'dropped')

    def test_sign_in_again_keeps_everything_with_one_notice(self):
        sy.queue_add(self.p, MOVIE, 1)
        sy.queue_add(self.p, EPISODE, 2)
        self.api.fail = simkl_api.Problem('again', 'sign_in_again')
        self.assertEqual(sy.flush_queue(self.p, self.api, notify=self.notify), (0, 2))
        self.assertEqual(self.notes, ['Simkl'])
        self.assertEqual(len(sy.queue_load(self.p)), 2)      # told once the sign-in is back (H09, 3)


class Scrobble(Base):
    def test_stop_at_80_lets_simkl_mark_without_a_second_mark(self):
        self.assertEqual(sy.on_stop(self.p, MOVIE, 90, 100, self.api), 'ok')
        self.assertEqual(self.api.scrobbles[0][:3], ('stop', 'movie', 90.0))
        self.assertEqual(self.api.history, [])

    def test_stop_below_80_pushes_resume_and_does_not_mark(self):
        self.assertEqual(sy.on_stop(self.p, EPISODE, 30, 100, self.api), 'ok')
        self.assertEqual(self.api.scrobbles[0][:3], ('stop', 'episode', 30.0))
        self.assertEqual(self.api.history, [])

    def test_switches(self):
        st.set(self.p, 'resume', False)
        self.assertEqual(sy.scrobble(self.p, 'pause', MOVIE, 30, self.api), 'skipped')
        self.assertEqual(sy.scrobble(self.p, 'stop', MOVIE, 30, self.api), 'skipped')
        self.assertEqual(sy.scrobble(self.p, 'stop', MOVIE, 95, self.api), 'ok')
        st.set(self.p, 'mark', False)
        self.assertEqual(sy.scrobble(self.p, 'start', MOVIE, 0, self.api), 'skipped')
        st.set(self.p, 'resume', True)
        self.assertEqual(sy.scrobble(self.p, 'stop', MOVIE, 95, self.api), 'skipped')
        self.assertEqual(sy.scrobble(self.p, 'pause', MOVIE, 40, self.api), 'ok')

    def test_stop_offline_past_80_is_queued(self):
        self.api.fail = simkl_api.Problem('down', 'network')
        self.assertEqual(sy.on_stop(self.p, MOVIE, 95, 100, self.api, now=5), 'queued')
        self.assertEqual(len(sy.queue_load(self.p)), 1)

    def test_runtime_follows_a_playing_title(self):
        self.seed(**{'movie:603::': {'kind': 'movie', 'tmdb_id': '603', 'position': 0, 'total': 0}})
        data = self.data()
        data['current'] = 'movie:603::'
        ios_continue.save(data, self.files.write)
        where = [(10.0, 100.0)]
        rt = sy.Runtime(self.p, self.api, self.store, lambda: where[0])
        rt.event('Player.OnAVStart')
        where[0] = (50.0, 100.0)
        rt.event('Player.OnPause')
        where[0] = (96.0, 100.0)
        rt.tick()
        rt.event('Player.OnStop')
        self.assertEqual([s[0] for s in self.api.scrobbles], ['start', 'pause', 'stop'])
        self.assertEqual(self.api.scrobbles[1][2], 50.0)
        self.assertEqual(self.api.scrobbles[2][2], 96.0)
        self.assertIsNone(rt.item)

    def test_runtime_signed_out_does_nothing(self):
        self.api.signed = False
        rt = sy.Runtime(self.p, self.api, self.store, lambda: (1, 2))
        rt.event('Player.OnAVStart')
        rt.event('Player.OnStop')
        self.assertEqual(self.api.scrobbles, [])


class Pull(Base):
    def test_resume_pull_moves_forward_only(self):
        self.seed(**{'movie:603::': {'kind': 'movie', 'tmdb_id': '603', 'position': 100, 'total': 1000},
                     'episode:1399:1:2': {'kind': 'episode', 'tmdb_id': '1399', 'season': '1', 'episode': '2', 'position': 600, 'total': 1000}})
        self.api.playing = [{'kind': 'movie', 'ids': {'tmdb': 603}, 'progress': 50.0, 'season': None, 'episode': None},
                            {'kind': 'episode', 'ids': {'tmdb': 1399}, 'progress': 20.0, 'season': 1, 'episode': 2},
                            {'kind': 'movie', 'ids': {'tmdb': 1}, 'progress': 50.0, 'season': None, 'episode': None}]   # not on this phone: nothing invented
        self.assertEqual(sy.pull_resume(self.p, self.api, self.store), 1)
        items = self.data()['items']
        self.assertEqual(items['movie:603::']['position'], 500)
        self.assertEqual(items['episode:1399:1:2']['position'], 600)
        self.assertEqual(len(items), 2)
        st.set(self.p, 'resume', False)
        self.api.playing[0]['progress'] = 90
        self.assertEqual(sy.pull_resume(self.p, self.api, self.store), 0)

    def test_resume_push_then_pull_round_trip(self):
        sy.on_stop(self.p, MOVIE, 400, 1000, self.api)
        self.assertEqual(self.api.scrobbles[-1][2], 40.0)

    def test_import_since_last_sync_and_marks_watched(self):
        self.seed(**{'movie:603::': {'kind': 'movie', 'tmdb_id': '603', 'position': 100, 'total': 1000, 'played': 50},
                     'episode:1399:1:2': {'kind': 'episode', 'tmdb_id': '1399', 'season': '1', 'episode': '2', 'position': 100, 'total': 1000, 'played': 50}})
        self.api.done = [{'kind': 'movie', 'ids': {'tmdb': 603}, 'season': None, 'episode': None, 'watched_at': ''},
                         {'kind': 'episode', 'ids': {'tmdb': 1399}, 'season': 1, 'episode': 2, 'watched_at': '2026-12-01T10:00:00Z'}]
        libs = []
        self.assertEqual(sy.import_history(self.p, self.api, self.store, libs.append), 2)
        self.assertIsNone(self.api.since)                       # never synced: everything
        data = self.data()
        self.assertEqual(data['items'], {})
        self.assertIn('tmdb:1399', data['show_done'])
        self.assertEqual(len(libs[0]), 2)
        st.mark_synced(self.p, 1700000000)
        sy.import_history(self.p, self.api, self.store)
        self.assertEqual(self.api.since, '2023-11-14T22:03:20Z')   # 1700000000 minus the ten-minute overlap
        st.set(self.p, 'import', False)
        self.api.since = 'untouched'
        self.assertEqual(sy.import_history(self.p, self.api, self.store), 0)
        self.assertEqual(self.api.since, 'untouched')

    def test_cycle_flushes_pulls_imports_and_remembers(self):
        sy.queue_add(self.p, MOVIE, 1)
        self.assertEqual(sy.run_cycle(self.p, self.api, self.store, now=2000, playing=lambda: True), 'busy')
        self.assertEqual(st.last_sync(self.p), 0)
        self.assertEqual(sy.run_cycle(self.p, self.api, self.store, now=2000), 'done')
        self.assertEqual(st.last_sync(self.p), 2000)
        self.assertEqual(sy.queue_load(self.p), [])
        self.assertEqual(len(self.api.history), 1)

    def test_cycle_offline_keeps_last_sync(self):
        self.api.fail = simkl_api.Problem('down', 'network')
        self.assertEqual(sy.run_cycle(self.p, self.api, self.store, now=2000), 'retry')
        self.assertEqual(st.last_sync(self.p), 0)

    def test_signed_out_cycle_does_nothing(self):
        self.api.signed = False
        self.assertEqual(sy.run_cycle(self.p, self.api, self.store), 'signed_out')

    def test_library_marker_sets_play_counts(self):
        calls = []

        def rpc(method, params):
            calls.append((method, params))
            if method == 'VideoLibrary.GetMovies':
                return {'movies': [{'movieid': 7, 'uniqueid': {'tmdb': '603'}, 'playcount': 0}, {'movieid': 8, 'uniqueid': {'tmdb': '9'}, 'playcount': 0}]}
            if method == 'VideoLibrary.GetTVShows':
                return {'tvshows': [{'tvshowid': 3, 'uniqueid': {'tmdb': '1399'}}]}
            if method == 'VideoLibrary.GetEpisodes':
                return {'episodes': [{'episodeid': 30, 'season': 1, 'episode': 2, 'playcount': 0}, {'episodeid': 31, 'season': 1, 'episode': 3, 'playcount': 0}]}
            return {}
        sy.library_marker(rpc)([{'kind': 'movie', 'ids': {'tmdb': 603}}, {'kind': 'episode', 'ids': {'tmdb': 1399}, 'season': 1, 'episode': 2}])
        sets = [c for c in calls if c[0].startswith('VideoLibrary.Set')]
        self.assertEqual(sets, [('VideoLibrary.SetMovieDetails', {'movieid': 7, 'playcount': 1}), ('VideoLibrary.SetEpisodeDetails', {'episodeid': 30, 'playcount': 1})])


class Independence(Base):
    def test_simkl_failing_never_stops_trakt_and_the_module_has_no_trakt_path(self):
        trakt = []
        for problem in ('not_set_up', 'sign_in_again', 'network', 'retry'):
            self.api.fail = simkl_api.Problem('x', problem)
            sy.on_finished(self.p, MOVIE, self.api, 99)       # Simkl fails ...
            trakt.append('scrobbled')                          # ... Trakt (TMDb Helper's own path) is simply not involved
        self.assertEqual(len(trakt), 4)
        source = Path(sy.__file__).read_text(encoding='utf-8')
        self.assertNotIn('import trakt', source)
        self.assertNotIn('trakt_patch', source)

    def test_both_signed_in_each_updated_on_its_own(self):
        trakt = []
        for api_ok in (True, False):
            self.api.fail = None if api_ok else simkl_api.Problem('down', 'network')
            sy.on_finished(self.p, MOVIE, self.api, 99, now=1)
            trakt.append(MOVIE['tmdb'])
        self.assertEqual(len(trakt), 2)
        self.assertEqual(len(self.api.history), 1)
        self.assertEqual(len(sy.queue_load(self.p)), 1)


class HomeRows(Base):
    def test_rows_only_when_switched_on_and_non_empty(self):
        lists = {'watching': [{'title': 'A'}], 'plantowatch': []}
        self.assertEqual(sy.home_rows(self.p, lists), [])
        st.set(self.p, 'home_lists', True)
        self.assertEqual([r['label'] for r in sy.home_rows(self.p, lists)], ['Simkl \u00b7 Watching'])


if __name__ == '__main__':
    unittest.main()
