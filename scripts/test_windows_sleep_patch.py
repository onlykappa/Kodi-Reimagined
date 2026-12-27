import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_sleep_patch as sp  # noqa: E402

CODE = bytes.fromhex('740641bd500000008b8f2c030000c1e902')


class Nap(unittest.TestCase):
    def run_on(self, data):
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / 'kodi.exe'
            exe.write_bytes(data)
            first = sp.patch(exe)
            after = exe.read_bytes()
            return first, sp.patch(exe), after

    def test_the_80_ms_cap_becomes_2_and_nothing_else_changes(self):
        data = b'MZ' + b'x' * 50 + CODE + b'y' * 50
        first, second, after = self.run_on(data)
        self.assertEqual((first, second), ('patched', 'already'))
        self.assertEqual(after, data.replace(CODE, CODE.replace(b'\x50', b'\x02')))

    def test_another_build_stops_the_package(self):
        for data in (b'MZ nothing here', CODE + CODE, CODE.replace(b'\x50', b'\x40')):
            with self.assertRaises(ValueError):
                self.run_on(data)

    def test_the_package_runs_it(self):
        self.assertIn('windows_sleep_patch.patch(', (Path(sp.__file__).parent / 'windows_package.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
