"""The Windows add-on and the shared one are both on Python's path in Kodi, and the shared folder comes first: a module of the same name in both is the shared
one for everybody (2026-12-23: the Windows addon_updates.py was never loaded, and everything the service starts after it did not start)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'migration'
WINDOWS = ROOT / 'windows/service.kodi.windows.bootstrap'
SHARED = (ROOT / 'bundled-bootstrap', ROOT / 'bundled-bootstrap/resources/lib')


class ModuleNames(unittest.TestCase):
    def test_no_windows_module_has_the_name_of_a_shared_one(self):
        shared = {f.stem for folder in SHARED for f in folder.glob('*.py')}
        ours = {f.stem for f in WINDOWS.glob('*.py')}
        self.assertEqual(sorted(ours & shared - {'service'}), [])          # service.py is each add-on's own entry point; neither imports it


if __name__ == '__main__':
    unittest.main()
