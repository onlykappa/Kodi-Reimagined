"""DEC-103 (c): downloads through TorBox. A season pack and an episode through a TorBox double, the cached service going first, and the delete-after-upload rules."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import alldebrid  # noqa: E402
import debrid_drive  # noqa: E402
import debrid_pick  # noqa: E402
import torbox  # noqa: E402

H = 'a' * 40


class TorClient(object):
    """torbox.TorBox's shape: add, status, files, link, created, delete."""
    def __init__(self, names, created=None):
        self.names, self.made, self.deleted, self.adds = names, created, [], 0

    def add(self, info_hash, only_if_cached=False):
        self.adds += 1
        return '77', info_hash

    def status(self, ident):
        return True, 1.0, 'cached'

    def files(self, ident):
        return [('%s' % n, 3, str(i)) for i, n in enumerate(self.names, 1)]

    def link(self, ident, file_id):
        return 'https://dl/%s/%s' % (ident, file_id)

    def created(self, ident):
        return self.made

    def delete(self, ident):
        self.deleted.append(ident)


def tor_service(client):
    return debrid_pick.Service('torbox', 'TorBox', lambda: debrid_pick.TorBoxApi(client), (torbox.Problem, torbox.Busy), lambda e: 'x', lambda: False)


class AllApi(object):
    def __init__(self, tag='9'):
        self.adds, self.tag = 0, tag

    def add(self, info_hash):
        self.adds += 1
        return self.tag, True


def ad_service(api):
    return debrid_pick.Service('debrid', 'AllDebrid', lambda: api, (alldebrid.Problem, alldebrid.Busy), lambda e: 'x', lambda: False)


class Order(unittest.TestCase):
    def test_the_service_that_said_cached_goes_first(self):
        ad, tb = AllApi(), TorClient(['S/Show.S01E01.mkv'])
        pooled = debrid_pick.Pooled([ad_service(ad), tor_service(tb)])
        pooled.prefer_service('torbox')
        ident, ready = pooled.add(H)
        self.assertEqual((ident, ready, ad.adds, tb.adds), ('tb:77', True, 0, 1))

    def test_no_preference_keeps_the_given_order(self):
        ad, tb = AllApi(), TorClient([])
        ident, _ = debrid_pick.Pooled([ad_service(ad), tor_service(tb)]).add(H)
        self.assertEqual((ident, tb.adds), ('9', 0))

    def test_queue_remembers_the_preference_and_start_magnet_uses_it(self):
        with tempfile.TemporaryDirectory() as p:
            job = debrid_drive.queue(p, {'id': H, 'name': 'Show'}, 'episode', 'Show', '1', '1', prefer='torbox', cleanup=True)
            self.assertEqual((job['prefer'], job['cleanup']), ('torbox', True))
            plain = debrid_drive.queue(p, {'id': 'b' * 40, 'name': 'Other'}, 'movie', 'Other')
            self.assertNotIn('prefer', plain)
            self.assertNotIn('cleanup', plain)
            tb = TorClient([])
            pooled = debrid_pick.Pooled([ad_service(AllApi()), tor_service(tb)])
            debrid_drive.start_magnet(pooled, job)
            self.assertEqual((job['magnet'], tb.adds), ('tb:77', 1))


class Pack(unittest.TestCase):
    def test_a_season_pack_on_torbox_lists_picks_and_unlocks_the_episode(self):
        names = ['Show.S01/Show.S01E01.mkv', 'Show.S01/Show.S01E02.mkv', 'Show.S01/Show.S01E03.mkv']
        pooled = debrid_pick.Pooled([tor_service(TorClient(names))])
        ident, _ = pooled.add(H)
        files = pooled.files(ident)
        self.assertEqual(len(files), 3)
        chosen = alldebrid.pick(files, 'episode', '1', '2', ())
        self.assertEqual(len(chosen), 1)
        url, name, size = pooled.unlock(chosen[0][2] if isinstance(chosen[0], (list, tuple)) else chosen[0])
        self.assertTrue(url.startswith('https://dl/77/'))
        self.assertIn('S01E02', name)


class Cleanup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def state(self, *jobs):
        state = {'jobs': list(jobs)}
        return state

    def job(self, **more):
        return dict({'hash': H, 'magnet': 'tb:77', 'status': 'done', 'cleanup': True, 'added': time.time() - 600}, **more)

    def api(self, made):
        return debrid_pick.Pooled([tor_service(TorClient([], created=made))])

    def test_a_magnet_this_job_added_is_removed_after_the_file_is_on_drive(self):
        tb = TorClient([], created=time.time() - 500)
        state = self.state(self.job())
        debrid_drive.sweep_magnets(self.p, state, debrid_pick.Pooled([tor_service(tb)]))
        self.assertEqual((tb.deleted, state['jobs'][0]['magnet_cleaned']), (['77'], 'removed'))

    def test_a_magnet_that_was_already_in_the_account_is_kept(self):
        tb = TorClient([], created=time.time() - 86400)
        state = self.state(self.job())
        debrid_drive.sweep_magnets(self.p, state, debrid_pick.Pooled([tor_service(tb)]))
        self.assertEqual((tb.deleted, state['jobs'][0]['magnet_cleaned']), ([], 'kept'))

    def test_unknown_time_fails_closed(self):
        tb = TorClient([], created=None)
        state = self.state(self.job())
        debrid_drive.sweep_magnets(self.p, state, debrid_pick.Pooled([tor_service(tb)]))
        self.assertEqual((tb.deleted, state['jobs'][0]['magnet_cleaned']), ([], 'kept'))

    def test_a_pack_shared_with_an_unfinished_episode_stays(self):
        tb = TorClient([], created=time.time() - 500)
        state = self.state(self.job(), self.job(status='copying', episode='2'))
        debrid_drive.sweep_magnets(self.p, state, debrid_pick.Pooled([tor_service(tb)]))
        self.assertEqual(tb.deleted, [])
        self.assertNotIn('magnet_cleaned', state['jobs'][0])

    def test_only_own_route_done_jobs_are_touched(self):
        tb = TorClient([], created=time.time() - 500)
        state = self.state(self.job(cleanup=False), self.job(status='copying', magnet='tb:78'), self.job(magnet=''))
        debrid_drive.sweep_magnets(self.p, state, debrid_pick.Pooled([tor_service(tb)]))
        self.assertEqual(tb.deleted, [])

    def test_a_failing_delete_is_tried_again_later_and_never_raises(self):
        class Bad(TorClient):
            def delete(self, ident):
                raise torbox.Busy('down')
        lines = []
        state = self.state(self.job())
        debrid_drive.sweep_magnets(self.p, state, debrid_pick.Pooled([tor_service(Bad([], created=time.time() - 500))]), log=lines.append)
        self.assertNotIn('magnet_cleaned', state['jobs'][0])
        self.assertTrue(lines)

    def test_an_api_without_the_calls_is_left_alone(self):
        state = self.state(self.job())
        self.assertFalse(debrid_drive.sweep_magnets(self.p, state, object()))

    def test_alldebrid_created_and_delete(self):
        calls = []

        def request(method, url, post=None, headers=None):
            calls.append(url.split('?')[0].rsplit('/v4', 1)[-1])
            import json
            if 'status' in url:
                return json.dumps({'status': 'success', 'data': {'magnets': {'id': 5, 'uploadDate': 1700000000}}}).encode()
            return json.dumps({'status': 'success', 'data': {}}).encode()
        api = alldebrid.AllDebrid('k', request=request)
        self.assertEqual(api.created('5'), 1700000000.0)
        api.delete('5')
        self.assertTrue(calls[-1].endswith('/magnet/delete'))


if __name__ == '__main__':
    unittest.main()
