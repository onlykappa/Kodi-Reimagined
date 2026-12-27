"""The Windows add-on and the shared one are both on Python's path in Kodi, and the shared folder comes first: a module of the same name in both is the shared
one for everybody (2026-12-23: the Windows addon_updates.py was never loaded, and everything the service starts after it did not start)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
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

    def test_one_part_that_fails_at_start_up_takes_no_other_with_it(self):
        tree = ast.parse((WINDOWS / 'service.py').read_text(encoding='utf-8'))
        guarded = [{a.name for s in node.body if isinstance(s, ast.Import) for a in s.names} for node in ast.walk(tree) if isinstance(node, ast.Try)]
        parts = ('store_top', 'episode_start', 'pvr_guard', 'airplay_prewarm', 'show_warm', 'windows_alerts', 'precompile')
        for one in parts:
            self.assertEqual([sorted(set(parts) & names) for names in guarded if one in names], [[one]])


if __name__ == '__main__':
    unittest.main()
