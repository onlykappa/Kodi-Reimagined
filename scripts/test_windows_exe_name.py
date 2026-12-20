"""The peer engine gets a readable name for the Windows Firewall pop-up (owner 2026-12-20)."""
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

    def test_off_windows_nothing_changes(self):
        if os.name != 'nt':
            self.assertFalse(name.set_description('missing.exe', 'x'))


if __name__ == '__main__':
    unittest.main()
