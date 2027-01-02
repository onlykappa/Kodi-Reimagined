"""One list of running downloads for every page (owner, 2026-12-22: a This PC download showed in the Notification centre but Transfers said "Nothing is moving right now").
work_state.current() is what Transfers, Library status, the bell and the tools read; it now lists the This PC and Premiumize cloud jobs itself."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json, os, sys, tempfile, unittest
from pathlib import Path
import shared_files
ROOT = Path(__file__).resolve().parents[1]; BOOT = shared_files.BOOT; LIB = BOOT / 'resources/lib'
sys.dont_write_bytecode = True
sys.path[:0] = [str(LIB), str(BOOT)]
import work_state as ws
import library_index as _li
_li._pc = lambda: True
import pc_downloads, premiumize_transfers
import types
if 'xbmcvfs' not in sys.modules:
    _x = types.ModuleType('xbmcvfs'); _x.translatePath = lambda p: _x.root; _x.root = ''
    sys.modules['xbmcvfs'] = _x
import notices


def profile_with(pc=(), pm=()):
    root = tempfile.mkdtemp()
    inner = os.path.join(root, 'addon_data', 'service.kodi.ios.bootstrap')
    os.makedirs(inner)
    with open(os.path.join(inner, pc_downloads.NAME), 'w') as f:
        json.dump({'jobs': list(pc)}, f)
    with open(os.path.join(inner, premiumize_transfers.NAME), 'w') as f:
        json.dump({'jobs': list(pm)}, f)
    return root


PC = {'id': 'a', 'kind': 'movie', 'title': 'Big Film', 'status': 'working', 'percent': 42, 'sent': 420 * 2**20, 'total': 1000 * 2**20, 'rate': 12 * 2**20}
PM = {'id': 'T1', 'kind': 'movie', 'title': 'Cloud Film', 'status': 'running', 'percent': 30}


@unittest.skipUnless(os.name == 'nt', 'the This PC rows are Windows only')
class OneList(unittest.TestCase):
    def jobs(self, profile):
        return [j for j in ws.current(profile, 1_000_000.0)['jobs'] if j.get('kind') == 'down']

    def test_a_this_pc_download_is_in_the_status_model_with_percent_and_destination(self):
        found = self.jobs(profile_with(pc=[PC]))
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['pct'], 42)
        self.assertIn('This PC', found[0]['step'])
        self.assertGreater(found[0]['rate'], 0)

    def test_a_premiumize_cloud_transfer_is_too(self):
        found = self.jobs(profile_with(pm=[PM]))
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['pct'], 30)
        self.assertIn('Premiumize', found[0]['step'])

    def test_every_destination_appears_together(self):
        found = self.jobs(profile_with(pc=[PC], pm=[PM]))
        self.assertEqual(sorted(j['pct'] for j in found), [30, 42])

    def test_transfers_is_no_longer_empty_while_a_download_runs(self):
        model = ws.current(profile_with(pc=[PC]), 1_000_000.0)
        self.assertNotEqual(model['mode'], ws.IDLE)
        self.assertEqual(model['running'] >= 0, True)

    def test_a_finished_job_is_not_listed(self):
        done = dict(PC, status='done')
        self.assertEqual(self.jobs(profile_with(pc=[done])), [])

    def test_the_same_rows_the_bell_uses(self):
        profile = profile_with(pc=[PC], pm=[PM])
        inner = os.path.join(profile, 'addon_data', 'service.kodi.ios.bootstrap')
        bell = pc_downloads.active_rows(inner) + premiumize_transfers.active_rows(inner)
        self.assertEqual(sorted(r['progress'] for r in bell), sorted(j['pct'] for j in self.jobs(profile)))

    def test_the_bell_notification_centre_and_library_status_read_the_same_list_as_transfers(self):
        # notices.downloads() feeds the bell, the Notification centre and Library status; work_state.current() feeds Transfers: both come from download_jobs.local_rows()
        profile = profile_with(pc=[PC], pm=[PM])
        sys.modules['xbmcvfs'].root = profile
        old = notices.torrent_list
        notices.torrent_list = lambda get=None, **k: (_ for _ in ()).throw(OSError('no engine'))
        try:
            rows = [r for r in notices.downloads() if str(r.get('id', '')).startswith(('pc:', 'pm:'))]
        finally:
            notices.torrent_list = old
        self.assertEqual(sorted((r['title'], r['progress']) for r in rows), sorted((j['title'], j['pct']) for j in self.jobs(profile)))

    def test_one_function_feeds_both(self):
        import download_jobs, inspect
        self.assertIn('download_jobs', inspect.getsource(notices.downloads))
        self.assertIn('download_jobs', inspect.getsource(ws.local_downloads))


if __name__ == '__main__':
    unittest.main()
