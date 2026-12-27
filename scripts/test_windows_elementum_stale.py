import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1] / 'migration/windows'
sys.path.insert(0, str(root / 'service.kodi.windows.bootstrap'))
import elementum_stale  # noqa: E402


class System:
    def __init__(self, image, started, own=100, ends=True):
        self.image, self.started, self.own, self.ends, self.ended = image, started, own, ends, []

    def look(self, pid):
        return (self.image, self.started) if self.image else (None, None)

    def own_started(self):
        return self.own

    def long(self, path):
        return str(path)

    def end(self, pid):
        self.ended.append(pid)
        return self.ends


class ElementumStale(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile = Path(folder.name)
        self.addon = self.profile / 'addon_data' / 'plugin.video.elementum'
        (self.addon / 'bin' / 'windows_x64').mkdir(parents=True)
        (self.addon / '.lockfile').write_text('4242\n', encoding='utf-8')
        self.binary = str(self.addon / 'bin' / 'windows_x64' / 'elementum.exe')

    def clear(self, system):
        logs = []
        return elementum_stale.clear(self.profile, logs.append, system=system), system, logs

    def test_a_daemon_older_than_this_kodi_in_this_profile_is_ended(self):
        result, system, logs = self.clear(System(self.binary, started=50))
        self.assertEqual((result, system.ended), ('ended', [4242]))
        self.assertIn('previous Kodi left running', logs[0])

    def test_the_daemon_this_kodi_started_is_never_ended(self):
        result, system, _ = self.clear(System(self.binary, started=150))
        self.assertEqual((result, system.ended), ('not ours', []))

    def test_another_kodis_elementum_is_never_ended(self):
        other = os.path.join(tempfile.gettempdir(), 'Kodi Test Build', 'elementum.exe')
        result, system, _ = self.clear(System(other, started=50))
        self.assertEqual((result, system.ended), ('not ours', []))

    def test_a_folder_that_only_starts_the_same_is_not_this_one(self):
        twin = str(self.addon / 'bin2' / 'elementum.exe')
        result, system, _ = self.clear(System(twin, started=50))
        self.assertEqual(system.ended, [])

    def test_no_lockfile_or_a_finished_process_does_nothing(self):
        result, system, _ = self.clear(System(None, None))
        self.assertEqual((result, system.ended), ('none', []))
        self.assertFalse((self.addon / '.lockfile').exists())
        result, system, _ = self.clear(System(self.binary, started=50))
        self.assertEqual((result, system.ended), ('none', []))

    def test_a_lock_whose_number_is_now_another_program_is_removed(self):
        result, system, _ = self.clear(System(r'C:\Windows\System32\SearchFilterHost.exe', 200))
        self.assertEqual((result, system.ended), ('not ours', []))
        self.assertFalse((self.addon / '.lockfile').exists())

    def test_a_process_that_cannot_be_ended_is_said(self):
        result, _, logs = self.clear(System(self.binary, started=50, ends=False))
        self.assertEqual(result, 'failed')
        self.assertIn('could not be ended', logs[0])

    @unittest.skipUnless(os.name == 'nt', 'Windows calls')
    def test_the_windows_calls_read_this_process(self):
        system = elementum_stale.Windows()
        image, started = system.look(os.getpid())
        self.assertEqual(os.path.normcase(image), os.path.normcase(sys.executable))
        self.assertEqual(started, system.own_started())

    def test_the_service_clears_before_anything_else_starts(self):
        text = (root / 'service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertLess(text.index('elementum_stale.clear'), text.index('    exit_guard(xbmc, monitor, '))


if __name__ == '__main__':
    unittest.main()
