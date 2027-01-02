"""An installed add-on keeps its own `resources`: no shared library the Windows app ships may claim that name (OneDrive, 2026-12-23)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
for folder in ('scripts', 'migration/bundled-bootstrap/resources/lib', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(shared_files.path(folder)))
import kept_addons
import windows_payload


class OpenResources(unittest.TestCase):
    def make(self, temp):
        ours = Path(temp) / 'addons/script.module.clouddrive.common/resources'
        theirs = Path(temp) / 'portable_data/addons/plugin.x/resources/lib'
        ours.mkdir(parents=True)
        theirs.mkdir(parents=True)
        for f in (ours / '__init__.py', theirs.parent / '__init__.py', theirs / '__init__.py', theirs / 'here.py'):
            f.write_text('')
        return ours.parent, theirs.parent.parent

    def found(self, ours, theirs):
        before, sys.path[:0] = [m for m in sys.modules if m == 'resources' or m.startswith('resources.')], [str(ours), str(theirs)]
        for name in before:
            del sys.modules[name]
        try:
            importlib.invalidate_caches()
            importlib.import_module('resources.lib.here')
            return True
        except ImportError:
            return False
        finally:
            del sys.path[:2]
            for name in [m for m in sys.modules if m == 'resources' or m.startswith('resources.')]:
                del sys.modules[name]

    def test_the_build_and_an_install_over_the_old_one(self):
        for fix in (lambda t: windows_payload.open_resources(Path(t) / 'addons'), lambda t: kept_addons.open_resources(t, lambda text: None)):
            with tempfile.TemporaryDirectory() as temp:
                ours, theirs = self.make(temp)
                self.assertFalse(self.found(ours, theirs))      # ours hides theirs
                fix(temp)
                fix(temp)                                       # twice is fine
                self.assertTrue(self.found(ours, theirs))

    def test_the_build_refuses_a_library_that_claims_a_name_add_ons_use(self):
        with tempfile.TemporaryDirectory() as temp:
            module = Path(temp) / 'script.module.x'
            (module / 'lib/resources').mkdir(parents=True)
            (module / 'lib/resources/__init__.py').write_text('')
            (module / 'addon.xml').write_text('<addon><extension point="xbmc.python.module" library="lib"/></addon>')
            self.assertEqual(windows_payload.claimed_names(Path(temp)), ['script.module.x: resources'])
            (module / 'lib/resources/__init__.py').unlink()
            self.assertEqual(windows_payload.claimed_names(Path(temp)), [])
            (module / 'resources').mkdir()                                  # as script.module.clouddrive.common: library="/"
            (module / 'resources/__init__.py').write_text('')
            (module / 'addon.xml').write_text('<addon><extension point="xbmc.python.module" library="/"/></addon>')
            self.assertEqual(windows_payload.claimed_names(Path(temp)), ['script.module.x: resources'])


if __name__ == '__main__':
    unittest.main()
