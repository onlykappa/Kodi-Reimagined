"""The peer engine gets a readable name for the Windows Firewall pop-up (owner 2026-12-20)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import windows_exe_name as name


class Resource(unittest.TestCase):
    def test_the_resource_names_the_program(self):
        data = name.version_resource('Kodi Reimagined (peer engine)')
        self.assertEqual(int.from_bytes(data[:2], 'little'), len(data))
        for text in ('FileDescription', 'Kodi Reimagined (peer engine)', 'OriginalFilename', 'VS_VERSION_INFO'):
            self.assertIn(text.encode('utf-16-le'), data)
        self.assertEqual(data[40:44], bytes.fromhex('bd04effe'))   # VS_FIXEDFILEINFO signature after the 6+32+pad header

    @unittest.skipUnless(os.name == 'nt', 'Windows resource API')
    def test_a_real_exe_reads_back_its_description(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / 'probe.exe'
            shutil.copy(sys.executable, exe)
            self.assertTrue(name.set_description(exe, 'Kodi Reimagined (peer engine)'))
            shown = subprocess.run(['powershell', '-NoProfile', '-Command', "(Get-Item '%s').VersionInfo.FileDescription" % exe], capture_output=True, text=True).stdout.strip()
            self.assertEqual(shown, 'Kodi Reimagined (peer engine)')
            self.assertEqual(subprocess.run([str(exe), '-c', 'print(1)'], capture_output=True, text=True).stdout.strip(), '1')

    @unittest.skipUnless(os.name == 'nt', 'Windows resource API')
    def test_the_checksum_line_at_the_end_of_the_engine_survives(self):
        """Elementum's plugin reads the last 40 bytes of elementum.exe as a checksum; losing it stopped the engine from starting (PC 2026-12-20, build b82471e9)."""
        trailer = b'27742375be570eb2dc5417e988d64f38fd4821c0\n'
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / 'elementum.exe'
            shutil.copy(sys.executable, exe)
            with open(exe, 'ab') as handle:
                handle.write(trailer)
            self.assertEqual(name.read_trailer(exe), trailer)
            self.assertTrue(name.set_description(exe, 'Kodi Reimagined (peer engine)'))
            self.assertTrue(exe.read_bytes().endswith(trailer))
            shown = subprocess.run(['powershell', '-NoProfile', '-Command', "(Get-Item '%s').VersionInfo.FileDescription" % exe], capture_output=True, text=True).stdout.strip()
            self.assertEqual(shown, 'Kodi Reimagined (peer engine)')
            self.assertEqual(subprocess.run([str(exe), '-c', 'print(1)'], capture_output=True, text=True).stdout.strip(), '1')

    @unittest.skipUnless(os.name == 'nt', 'Windows resource API')
    def test_a_file_that_cannot_be_patched_is_left_exactly_as_it_was(self):
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / 'engine.exe'
            bad.write_bytes(b'not a program ' + b'27742375be570eb2dc5417e988d64f38fd4821c0\n')
            before = bad.read_bytes()
            self.assertFalse(name.set_description(bad, 'x'))
            self.assertEqual(bad.read_bytes(), before)

    def test_a_program_without_a_trailer_is_left_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            plain = Path(folder) / 'plain.exe'
            plain.write_bytes(b'MZ' + b'\0' * 200)
            self.assertEqual(name.read_trailer(plain), b'')
            self.assertTrue(name.keep_trailer(plain, b''))
            self.assertEqual(plain.read_bytes(), b'MZ' + b'\0' * 200)

    def test_a_dropped_trailer_is_written_back(self):
        trailer = b'a' * 40 + b'\n'
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / 'x.exe'
            exe.write_bytes(b'MZ' + b'\0' * 100)
            name.keep_trailer(exe, trailer)
            self.assertTrue(exe.read_bytes().endswith(trailer))
            name.keep_trailer(exe, trailer)           # already there: not added twice
            self.assertEqual(exe.read_bytes().count(trailer), 1)

    def test_off_windows_nothing_changes(self):
        if os.name != 'nt':
            self.assertFalse(name.set_description('missing.exe', 'x'))


if __name__ == '__main__':
    unittest.main()
