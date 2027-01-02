"""The shared background job of downloads to this device (pc_downloads_worker.py): fetches what is waiting, survives a fault, ends with Kodi, and the phones' service starts it.
Windows' own service must start it too: that check is an expected failure until the Windows chat has added the call. No internet, made-up title. Python 3.8."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migration')
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import pc_downloads  # noqa: E402
import pc_downloads_worker as worker  # noqa: E402


def text(*path):
    with open(os.path.join(ROOT, *path), encoding='utf-8') as handle:
        return handle.read()


class Worker(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile, self.lines, self.faults, self.asked = folder.name, [], [], []
        self.job = pc_downloads.add(self.profile, {'provider': 'made-up', 'name': 'Example'}, {}, 'movie', 'Example Film')

    def run_worker(self, looks, run_one):
        rounds = iter([False] * looks + [True])

        def wait(seconds):
            self.asked.append(seconds)
            return next(rounds)
        with mock.patch.object(pc_downloads, 'run_one', run_one):
            worker.run(self.profile, wait, self.lines.append, self.faults.append, lambda: False)

    def test_what_is_waiting_is_fetched(self):
        seen = []

        def run_one(profile, job, resolve, notify=None, cancel=None, **more):
            seen.append((job['id'], cancel()))
            pc_downloads.update(profile, job['id'], status='done')
            return 'done'
        self.run_worker(3, run_one)
        self.assertEqual(len(seen), 1)
        self.assertFalse(seen[0][1])
        self.assertEqual(self.faults, [])
        self.assertTrue(any('PC download done' in line for line in self.lines), self.lines)

    def test_a_failure_is_a_problem_in_every_language_and_leads_to_its_try_again(self):
        """HOME PC, 2026-12-30: the notice of a failed download had no way to the page with Try again."""
        import notices
        import reimagined_words
        said = []

        def run_one(profile, job, resolve, notify=None, cancel=None, **more):
            pc_downloads.update(profile, job['id'], status=self.ends)
            notify(self.head, 'Example Film: made-up')
            return self.ends
        with mock.patch.object(notices, 'note', lambda *a, **k: said.append((a[0], k.get('action', a[3] if len(a) > 3 else '')))), mock.patch.object(worker.download_notice, 'ended', lambda *a, **k: 0), \
                mock.patch.object(worker, 'english', lambda text: "Couldn't save to this PC" if text == 'Nicht gespeichert' else text):
            for self.ends, self.head in (('failed', 'Nicht gespeichert'), ('paused', 'Nicht gespeichert'), ('done', 'Saved')):
                pc_downloads.update(self.profile, self.job['id'], status='queued')
                self.run_worker(1, run_one)
        page = 'RunScript(service.kodi.ios.bootstrap,transfers%s)'
        self.assertEqual(said, [('problem', page % (',history,' + self.job['id'])), ('problem', page % ''), ('download', '')])
        import notice_help
        fixes = notice_help.explain({'kind': 'problem', 'title': "Couldn't save to this PC", 'text': 'Example Film: made-up', 'action': said[0][1]})['fixes']
        self.assertEqual([action for _, _, action in fixes], ['notice', 'share_log'])

    def test_a_fault_does_not_end_the_job(self):
        tries = []

        def run_one(profile, job, resolve, notify=None, cancel=None, **more):
            tries.append(1)
            raise ValueError('made-up')
        self.run_worker(3, run_one)
        self.assertEqual((len(tries), len(self.faults)), (3, 3))

    def test_nothing_waiting_asks_nobody(self):
        pc_downloads.cancel(self.profile, pc_downloads.load(self.profile)['jobs'][0]['id'])
        self.run_worker(2, lambda *a, **k: self.fail('nothing was waiting'))
        self.assertEqual(self.faults, [])

    def test_the_phones_service_starts_it(self):
        self.assertIn('pc_downloads_worker.run(', (shared_files.BOOT / 'service.py').read_text(encoding='utf-8'))

    @unittest.expectedFailure
    def test_the_windows_service_starts_it(self):
        """Today: Windows has its own service, and nothing in it fetches "This PC" downloads. The call belongs to the Windows chat's file."""
        self.assertIn('pc_downloads_worker.run(', text('windows', 'service.kodi.windows.bootstrap', 'service.py'))


if __name__ == '__main__':
    unittest.main()
