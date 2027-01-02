"""Play on TV never fills the disk and leaves no film folders behind; and the Advisor's two fixes: Kodi reads its add-ons again after ours is put back, and ends only when it is really closing."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
for folder in ('migration/bundled-bootstrap/resources/lib', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(shared_files.path(folder)))
import cast_space
import kept_addons
import service
import quitter


class Space(unittest.TestCase):
    def test_sweep_removes_only_what_no_running_kodi_uses(self):
        with tempfile.TemporaryDirectory() as temp:
            def make(name, owner=None, age=0):
                folder = os.path.join(temp, cast_space.PREFIX + name)
                os.mkdir(folder)
                if owner is not None:
                    Path(folder, cast_space.OWNER).write_text(str(owner))
                Path(folder, 'video.mp4').write_bytes(b'x')
                when = time.time() - age
                for path in [os.path.join(folder, f) for f in os.listdir(folder)] + [folder]:
                    os.utime(path, (when, when))
                return folder
            mine, other, dead = make('mine', os.getpid()), make('other', 111), make('dead', 222)
            old, new = make('old', age=13 * 3600), make('new', age=3600)
            os.mkdir(os.path.join(temp, 'something-else'))
            self.assertEqual(cast_space.sweep(lambda pid: pid == 111, temp=temp), 2)
            self.assertEqual([os.path.isdir(x) for x in (mine, other, dead, old, new)], [True, True, False, False, True])
            self.assertTrue(os.path.isdir(os.path.join(temp, 'something-else')))

    def test_under_five_gigabytes_is_full(self):
        for free, full in ((cast_space.FLOOR - 1, True), (cast_space.FLOOR, False)):
            self.assertEqual(cast_space.full('.', lambda f: types.SimpleNamespace(free=free)), full)


class Advisor(unittest.TestCase):
    def test_kodi_reads_again_until_our_copy_is_the_one(self):
        root, ran = os.path.abspath('kodi'), []
        paths = [os.path.join(root, 'portable_data', 'addons', 'a'), os.path.join(root, 'addons', 'a')]
        old = kept_addons.data.rpc
        kept_addons.data.rpc = lambda k, m, p: {'addon': {'path': paths.pop(0) if len(paths) > 1 else paths[0]}}
        try:
            left = kept_addons.rescan(types.SimpleNamespace(executebuiltin=ran.append), ['a'], root, lambda t: None, lambda s: False)
        finally:
            kept_addons.data.rpc = old
        self.assertEqual((ran, left), (['UpdateLocalAddons'], []))

    def test_a_stopped_service_does_not_end_kodi(self):
        class Monitor(object):
            def waitForAbort(self, seconds):
                return True
        for pressed, ends in (('', 0), ('quit', 1)):
            done = []
            home = types.SimpleNamespace(getProperty=lambda key: pressed if key == quitter.QUIT else '')
            xbmc = types.SimpleNamespace(Monitor=Monitor, Player=lambda: None, log=lambda *a: None, LOGINFO=1, LOGWARNING=2)
            thread = service.exit_guard(xbmc, Monitor(), home, finish=lambda *a: done.append(1))
            if thread:
                thread.join(5)
                self.assertEqual(len(done), ends, pressed)


if __name__ == '__main__':
    unittest.main()
