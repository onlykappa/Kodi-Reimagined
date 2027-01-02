"""The safe update in the installer script (windows_installer_safe.py): off unless asked for, and what it may touch. How it behaves is tried by trial_safe_installer.py (needs Inno Setup)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import tempfile
import unittest
from pathlib import Path
import windows_installer as installer
import windows_installer_safe as safe

ROOT = Path(__file__).resolve().parents[1]


class SafeInstaller(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.package = Path(folder.name)
        for name in ('kodi.exe', 'addons/one/addon.xml', 'system/x', 'portable_data/userdata/guisettings.xml'):
            (cls.package / name).parent.mkdir(parents=True, exist_ok=True)
            (cls.package / name).write_text('1234567890')
        cls.today = installer.script(cls.package, 'C:/out', '1.6', 300)
        cls.text = installer.script(cls.package, 'C:/out', '1.6', 300, safe={})

    def test_today_s_installer_has_none_of_it(self):
        self.assertNotRegex(self.today, 'Update(?!r)|RunOnce|/safe')
        for name in ('windows_package_probe.py', 'windows_installer.py'):      # who builds the real one
            self.assertNotRegex((ROOT / 'scripts' / name).read_text(encoding='utf-8'), r'safe=(\{|True)')

    def test_only_names_of_the_package_are_moved_or_removed(self):
        self.assertEqual(re.findall(r"Names\.Add\('([^']+)'\)", self.text), ['addons', 'kodi.exe', 'system'])      # never portable_data, never the uninstaller
        section = self.text.split('[UninstallDelete]')[1].split('\n[')[0]
        self.assertEqual(re.findall(r'Name: "\{app\}\\([^"]+)"', section), ['addons', 'kodi.exe', 'system', '.update'])
        self.assertEqual({x for x in re.findall(r'DelTree\((.*?), True', safe.CODE)}, {"UpdateAt('old')", "UpdateAt('new')", "UpdateAt('bad')", r"UpdateHome + '\.update'"})

    def test_a_package_that_would_clash_is_refused(self):
        for name in ('unins000.exe', '.update', "it's"):
            (self.package / name).write_text('x')
            try:
                with self.assertRaises(ValueError):
                    safe.names(self.package)
            finally:
                (self.package / name).unlink()
        with self.assertRaises(ValueError):
            installer.script(self.package, 'C:/out', '1.6', 0, safe={})      # Kodi says its build number when it has started

    def test_nothing_is_deleted_from_the_old_version_before_it_is_moved(self):
        lines = self.text.split('[InstallDelete]')[1].split('\n[')[0].strip().splitlines()
        self.assertEqual(len(lines), len(installer.REMOVED) + len(installer.RETIRED))
        for line in lines:
            self.assertTrue(line.endswith('NotSafe'), line)
        self.assertIn('Check: Relaunch and NotSafe', self.text)
        for name in installer.RETIRED:
            self.assertIn("UpdateKeep('%s', %s);" % (name, installer.keeps(name)), self.text)

    def test_the_start_entry_runs_only_this_setup_and_fits(self):
        self.assertIn("UPDATE_ENTRIES = 'Software\\Microsoft\\Windows\\CurrentVersion\\RunOnce'", self.text)
        line = re.search(r"Line := '\"' \+ ExpandConstant\('\{srcexe\}'\) \+ '\"([^']*)'", self.text).group(1)
        self.assertEqual(line, ' /safe=1 /recover=1 /VERYSILENT /SUPPRESSMSGBOXES')
        longest = 'C:\\Users\\' + 'x' * 20 + '\\AppData\\Local\\Programs\\Kodi Reimagined\\portable_data\\userdata\\addon_data\\service.kodi.windows.bootstrap\\Kodi-Reimagined-Setup-x64.exe'
        self.assertLessEqual(len(longest) + 2 + len(line), 260)

    def test_the_points_where_a_trial_stops_are_not_in_a_real_one(self):
        self.assertNotIn('stopat', self.text)
        self.assertIn('stopat', installer.script(self.package, 'C:/out', '1.6', 300, safe={'trial': True}))

    def test_room_for_both_versions(self):
        self.assertIn("Free < StrToInt64('%d')" % (40 + 200 * 1024 * 1024), self.text)

    def test_one_switch_for_the_app_and_its_installer(self):
        """updater.SAFE of the package decides for both; alone, one would leave a person without a way back, or a Setup nobody asks."""
        ours = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/updater.py').read_text(encoding='utf-8')
        self.assertEqual(len(re.findall(r'^SAFE = ', ours, re.M)), 1)
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder, 'package')
            (package / 'one').mkdir(parents=True)
            (package / 'kodi.exe').write_bytes(b'x')
            with self.assertRaisesRegex(ValueError, 'updater.py is missing'):
                installer.build(package, folder + '/out', folder + '/work')
            updater = package / installer.UPDATER
            updater.parent.mkdir(parents=True)
            make = lambda **more: installer.script(package, 'C:/out', '1.6', 300, **more)
            for on in (False, True):
                updater.write_text(re.sub(r'^SAFE = \w+', 'SAFE = %s' % on, ours, flags=re.M), encoding='utf-8')
                self.assertEqual((installer.package_safe(package), 'UpdateGoBack' in make()), (on, on))
            self.assertIn('stopat', make(safe={'trial': True}))
            updater.write_text(ours.replace('SAFE = True', 'SAFE = False'), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'does not use it'):
                make(safe={})
            for wrong in ('', 'SAFE = True\nSAFE = False\n', 'SAFE = maybe\n'):
                updater.write_text(wrong, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'does not say once'):
                    make()

    def test_a_changed_installer_script_is_noticed(self):
        with self.assertRaises(ValueError):
            safe.apply(self.today.replace('Check: Relaunch', 'Check: Other'), self.package, 300, [])


if __name__ == '__main__':
    unittest.main()
