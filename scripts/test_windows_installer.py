import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('windows_installer', ROOT / 'scripts/windows_installer.py')
inst = importlib.util.module_from_spec(spec);spec.loader.exec_module(inst)


class InstallerScript(unittest.TestCase):
    def setUp(self):
        self.text = inst.script('C:/pkg', 'C:/out')

    def test_installs_for_the_current_user_without_admin(self):
        self.assertIn('PrivilegesRequired=lowest', self.text)
        self.assertIn('{localappdata}\\Programs', self.text)

    def test_shortcuts_start_kodi_in_portable_mode(self):
        for line in self.text.splitlines():
            if line.startswith('Name: "{auto'):
                self.assertIn('Parameters: "-p"', line)
        self.assertIn('Filename: "{app}\\kodi.exe"; Parameters: "-p"', self.text)

    def test_profile_is_never_replaced_or_removed(self):
        profile = [l for l in self.text.splitlines() if 'portable_data\\*"; DestDir' in l and l.startswith('Source:') and 'Excludes' not in l][0]
        self.assertIn('onlyifdoesntexist', profile)
        self.assertIn('uninsneveruninstall', profile)
        program = [l for l in self.text.splitlines() if 'Excludes: "portable_data' in l][0]
        self.assertNotIn('onlyifdoesntexist', program)

    def test_an_uninstall_asks_before_removing_the_profile_and_keeps_it_by_default(self):
        text = self.text
        self.assertIn('CurUninstallStepChanged', text)
        self.assertIn('MB_DEFBUTTON2', text)          # No is the default
        self.assertIn('not UninstallSilent', text)    # a quiet uninstall never deletes data
        self.assertIn('DelTree(ExpandConstant(\'{app}\\portable_data\')', text)

    def test_an_upgrade_deletes_the_named_old_files_and_can_never_reach_the_profile(self):
        section = self.text.split('[InstallDelete]')[1].split('\n[')[0]
        lines = [l for l in section.splitlines() if l.strip()]
        folders = [l for l in lines if l.startswith('Type: filesandordirs')]
        lines = [l for l in lines if l not in folders]
        self.assertEqual(folders, ['Type: filesandordirs; Name: "{app}\\addons\\%s"; Check: %s' % (n, inst.keeps(n)) for n in inst.RETIRED])
        # Retire the replaced source add-ons and context menus, preserving the owner's profile.
        self.assertEqual(sorted(inst.RETIRED), ['context.otaku', 'context.prism', 'plugin.video.jacktook', 'plugin.video.otaku', 'plugin.video.pov', 'plugin.video.prism', 'script.embuary.helper', 'script.embuary.info', 'script.jacktook.radar', 'script.module.magneto',
                                                'script.module.routing'])
        self.assertIn("NobodyNeeds('plugin.video.jacktook')", inst.keeps('script.module.routing'))
        self.assertIn("NobodyNeeds('plugin.video.prism')", inst.keeps('context.prism'))
        self.assertIn("NobodyNeeds('plugin.video.otaku')", inst.keeps('context.otaku'))
        self.assertIn('Type: files; Name: "{app}\\addons\\script.module.clouddrive.common\\resources\\__init__.py"', lines)
        for line in lines:
            self.assertRegex(line, r'^Type: files; Name: "\{app\}\\addons\\[^"*?]+\.[A-Za-z0-9]+"$')      # one named file: no wildcard, no folder
            self.assertNotIn('portable_data', line)
            self.assertNotIn('..', line)

    def test_a_retired_add_on_stays_when_one_of_the_persons_own_names_it(self):
        code = self.text.split('function NobodyNeeds')[1].split('function')[0].split('procedure')[0]
        self.assertIn("ExpandConstant('{app}\\portable_data\\addons\\*')", code)
        self.assertIn('Result := False', code)
        self.assertNotIn('Del', code)

    def test_same_app_id_so_a_newer_setup_upgrades_in_place(self):
        self.assertIn('AppId={{8F3C2D5A-6B1E-4F7A-9C40-2E5B7A1D9C63}', self.text)

    def test_refuses_a_folder_without_kodi(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                inst.build(d, d + '/out', d + '/work')


if __name__ == '__main__':
    unittest.main()
