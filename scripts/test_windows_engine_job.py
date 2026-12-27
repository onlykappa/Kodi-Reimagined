"""The peer engine ends with Kodi however Kodi ends (2026-12-25: after a crash it ran on until the next start, without the app's VPN watch). Real Windows processes:
a stand-in Kodi ties a stand-in engine to itself and is then killed. No Kodi, no network beyond ping to this PC."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'

KODI = r'''
import sys, time
sys.path.insert(0, sys.argv[1])
import engine_job
job = engine_job.Job()
print(engine_job.tie(sys.argv[2], job, lambda text: None), flush=True)
time.sleep(60)
'''


@unittest.skipUnless(os.name == 'nt', 'Windows job objects')
class Tied(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.profile = Path(temp.name) / 'userdata'
        self.addon = self.profile / 'addon_data/plugin.video.elementum'
        (self.addon / 'bin').mkdir(parents=True)

    def engine(self, folder):
        program = folder / 'elementum.exe'
        shutil.copy(Path(os.environ['SystemRoot']) / 'System32/ping.exe', program)
        process = subprocess.Popen([str(program), '-n', '60', '127.0.0.1'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        self.addCleanup(process.wait, 10)
        self.addCleanup(process.kill)
        (self.addon / '.lockfile').write_text(str(process.pid))
        time.sleep(0.5)
        return process

    def kodi(self):
        kodi = subprocess.Popen([sys.executable, '-B', '-c', KODI, str(ADDON), str(self.profile)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(kodi.stdout.close)
        self.addCleanup(kodi.wait, 10)
        self.addCleanup(kodi.kill)
        return kodi, kodi.stdout.readline().strip()

    def test_our_engine_dies_with_a_killed_kodi(self):
        engine = self.engine(self.addon / 'bin')
        kodi, said = self.kodi()
        self.assertEqual(said, 'tied')
        self.assertIsNone(engine.poll(), 'tying it must not end it')
        kodi.kill()
        kodi.wait(10)
        engine.wait(10)

    def test_another_programs_engine_is_left_alone(self):
        other = self.profile.parent / 'elsewhere'
        other.mkdir()
        engine = self.engine(other)
        kodi, said = self.kodi()
        self.assertEqual(said, 'not ours')
        kodi.kill()
        kodi.wait(10)
        time.sleep(1)
        self.assertIsNone(engine.poll())

    def test_the_service_starts_the_watch(self):
        source = (ADDON / 'service.py').read_text(encoding='utf-8')
        self.assertIn('engine_job.watch', source)


if __name__ == '__main__':
    unittest.main()
