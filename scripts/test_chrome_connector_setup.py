"""One-time connector setup never reuses another profile's registration."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import contextlib
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import chrome_connector_setup as setup


class Setup(unittest.TestCase):
    def test_extension_identity_is_exact(self):
        self.assertEqual(setup.extension_id('a' * 32), 'a' * 32)
        for value in ('', 'a' * 31, 'q' * 32, 'a' * 32 + '/other'):
            with self.assertRaises(ValueError):
                setup.extension_id(value)

    def registration(self, root, profile):
        executable = root / 'host.exe'
        executable.write_bytes(b'fixture')
        manifest = root / 'manifest.json'
        manifest.write_text(json.dumps({'name': setup.HOST, 'allowed_origins': ['chrome-extension://' + 'a' * 32 + '/'], 'path': str(executable)}))
        (root / 'bridge-config.json').write_text(json.dumps({'profile': str(profile)}))
        return types.SimpleNamespace(HKEY_CURRENT_USER=object(),
            OpenKey=lambda *args: contextlib.nullcontext(object()), QueryValueEx=lambda *args: (str(manifest), 1))

    def test_matching_origin_and_profile_can_be_reused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with mock.patch.dict(sys.modules, {'winreg': self.registration(root, root / 'profile')}):
                self.assertTrue(setup.existing_registration('a' * 32, root / 'profile'))

    def test_another_profile_or_extension_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with mock.patch.dict(sys.modules, {'winreg': self.registration(root, root / 'profile')}):
                for ident, profile in [('b' * 32, root / 'profile'), ('a' * 32, root / 'other')]:
                    with self.assertRaises(ValueError):
                        setup.existing_registration(ident, profile)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows setup route')
    def test_missing_python_reports_setup_without_writing_registry(self):
        with mock.patch.object(setup, 'existing_registration', return_value=False), \
                mock.patch.object(setup, 'registered_python', return_value=''):
            self.assertEqual(setup.install('profile', 'a' * 32, 'resources'),
                             {'registered': False, 'needs_python': True})


if __name__ == '__main__':
    unittest.main()
