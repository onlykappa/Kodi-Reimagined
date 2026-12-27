"""The tester's page loop only ever talks to the test copy it was given."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import windows_page_loop as loop  # noqa: E402

LISTING = '''
  Proto  Local Address          Foreign Address        State           PID
  TCP    127.0.0.1:19090        0.0.0.0:0              LISTENING       7
  TCP    127.0.0.1:9090         127.0.0.1:5000         ESTABLISHED     8
  TCP    127.0.0.1:9090         0.0.0.0:0              ABHOEREN        42
'''


class Loop(unittest.TestCase):
    def test_who_listens(self):
        self.assertEqual(loop.owner(listing=LISTING), 42)
        self.assertEqual(loop.owner(listing=''), 0)

    def test_only_the_test_copy_is_allowed(self):
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t) / 'Kodi-Reimagined-Windows-x64-TEST'
            self.assertTrue(loop.allowed(folder, folder / 'Kodi.exe'))
            for running in ('', folder / 'python.exe', Path(t) / 'Kodi.exe', folder / 'other/Kodi.exe'):
                self.assertFalse(loop.allowed(folder, running))
            for wrong in (Path(t) / 'Programs/Kodi Test', Path(t) / 'Kodi Reimagined'):
                self.assertFalse(loop.allowed(wrong, wrong / 'Kodi.exe'))

    def test_nothing_is_sent_to_another_kodi(self):
        with mock.patch.object(loop, 'owner', return_value=42), mock.patch.object(loop, 'program', return_value=r'C:\Programs\Kodi.exe'), \
                mock.patch.object(loop, 'call', side_effect=AssertionError('sent')), mock.patch('builtins.print'):
            self.assertEqual(loop.main([str(ROOT)]), 2)

    def test_a_page_is_opened_and_left(self):
        at, sent = [10004], []

        def ask(method, params=None):
            sent.append(method)
            at[0] = 13001 if method == 'Addons.ExecuteAddon' else 10004
        once = lambda test, seconds: test()
        self.assertTrue(loop.visit(['addons'], 0, ask, lambda: at[0], once))
        self.assertEqual(sent, ['Addons.ExecuteAddon', 'Input.Back'])
        self.assertFalse(loop.visit(['addons'], 0, lambda *a: None, lambda: 1, once))

    def test_every_page_exists(self):
        spec = importlib.util.spec_from_file_location('loop_specs', ROOT / 'migration/windows/service.kodi.windows.bootstrap/set_specs.py')
        specs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(specs)
        self.assertEqual({p[1] for p in loop.PAGES if p[0] == 'setpage'}, set(specs.PAGES))
        service = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        for page in loop.PAGES:
            self.assertIn("argv[1] == '%s'" % page[0], service)


if __name__ == '__main__':
    unittest.main()
