import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
from pathlib import Path
import sys
import unittest
import unittest.mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('windows_installer', ROOT / 'scripts/windows_installer.py')
inst = importlib.util.module_from_spec(spec);spec.loader.exec_module(inst)


class InstallerScript(unittest.TestCase):
    def setUp(self):
        self.text = inst.script('C:/pkg', 'C:/out')

    def test_installs_for_the_current_user_without_admin(self):
        self.assertIn('PrivilegesRequired=lowest', self.text)
        self.assertIn('{localappdata}\\Programs', self.text)

    def test_windows_list_of_apps_names_the_version_people_know(self):
        lines = inst.script('C:/pkg', 'C:/out', '1.5', 240).splitlines()
        self.assertIn('AppVersion=1.5', lines)
        self.assertIn('VersionInfoVersion=1.5.0.240', lines)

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
        lines.remove('Type: files; Name: "{app}\\README-TEST.txt"; BeforeInstall: PatientBegin')      # the one file outside addons, by its exact name
        for line in lines:
            self.assertRegex(line, r'^Type: files; Name: "\{app\}\\addons\\[^"*?]+\.[A-Za-z0-9]+"$')      # one named file: no wildcard, no folder
            self.assertNotIn('portable_data', line)
            self.assertNotIn('..', line)

    def test_an_upgrade_deletes_the_files_that_moved_to_the_shared_folder(self):
        root = Path(__file__).resolve().parents[1] / 'migration'
        for name in ('audio_language.py', 'net_wait.py', 'provider_autocheck.py', 'trakt_twice.py'):
            self.assertIn('Type: files; Name: "{app}\\addons\\service.kodi.windows.bootstrap\\%s"' % name, self.text)
            self.assertFalse((root / 'windows/service.kodi.windows.bootstrap' / name).exists())      # never delete a file that is shipped again
            self.assertTrue((shared_files.LIB / name).is_file())

    def test_a_retired_add_on_stays_when_one_of_the_persons_own_names_it(self):
        code = self.text.split('function NobodyNeeds')[1].split('function')[0].split('procedure')[0]
        self.assertIn("ExpandConstant('{app}\\portable_data\\addons\\*')", code)
        self.assertIn('Result := False', code)
        self.assertNotIn('Del', code)

    def test_setup_has_patience_with_a_held_file_and_a_closing_kodi(self):
        """Quiet, Setup gives up at the first file it cannot replace, and 1.4 starts it while Kodi still closes (2027-01-01: ended with 5)."""
        program = [l for l in self.text.splitlines() if 'Excludes: "portable_data' in l][0]
        self.assertTrue(program.endswith('; BeforeInstall: PatientFile'), program)
        for need in ("PatientWait(ExpandConstant(CurrentFileName), Found.Attributes)", "<event('PrepareToInstall')>", "<event('DeinitializeSetup')>", 'PatientUsed < 30 * 5', 'FILE_ATTRIBUTE_READONLY'):
            self.assertIn(need, self.text)
        self.assertLess(self.text.index('function Relaunch'), self.text.index('function PatientPrepare'))      # it is asked there
        self.assertNotIn('portable_data', inst.PATIENT)      # the person's own folder is no business of it
        before = inst.script('C:/pkg', 'C:/out', patient=False)
        self.assertNotIn('Patient', before)
        self.assertEqual(before, self.text.replace(inst.PATIENT, '').replace(' overwritereadonly; BeforeInstall: PatientFile', '').replace(inst.PATIENT_FIRST, ''))

    def test_every_file_is_checked_before_the_first_one_is_deleted(self):
        """Setup deletes files the old version needs before it copies. When it gave up after that, the old version was broken."""
        first = self.text.split('[InstallDelete]\n')[1].splitlines()[0]
        self.assertTrue(first.endswith('; BeforeInstall: PatientBegin'), first)
        self.assertEqual(self.text.count('BeforeInstall: PatientBegin'), 1)
        self.assertNotIn('Check: Patient', self.text)      # asked at other times too, and an error in one did not stop Setup
        part = lambda name: self.text.split(name)[1].split('\nend;')[0]
        step = part('procedure PatientStep')
        self.assertIn("<event('CurStepChanged')>\nprocedure PatientStep", self.text)
        self.assertIn('Step <> ssInstall', step)
        self.assertLess(step.index('while not PatientEvery do'), step.index('Abort;'))
        self.assertRegex(step, r"if WizardSilent then[^\n]*\n +Abort;\n +if MsgBox\(")      # nobody is asked in an update from the app; a person gets a plain sentence
        self.assertIn('Another program is still using a file of Kodi Reimagined. Nothing has been changed yet.', step)
        self.assertIn("PatientOurs('*')", part('function PatientEvery'))

    def test_looking_at_every_file_is_quick_and_refuses_only_what_cannot_be_replaced(self):
        """Opened for writing, each file is read by the virus scanner first: 80 s on a laptop (coder 1, 2027-01-01). Asked with the right to delete: 0.1 ms."""
        free = self.text.split('function PatientFree')[1].split('\nend;')[0]
        self.assertIn('PatientOpen(Name, $00010000, 7, 0, 3, 0, 0)', free)      # DELETE, everything shared, an existing file
        self.assertIn("(Kind = '.exe') or (Kind = '.dll') or (Kind = '.pyd')", self.text)
        program = [l for l in self.text.splitlines() if 'Excludes: "portable_data' in l][0]
        self.assertIn(' overwritereadonly;', program)      # a read-only file: quiet, Setup would give up at it in the middle

    def test_by_hand_what_inno_setup_closes_itself_is_left_to_it(self):
        step = self.text.split('procedure PatientStep')[1].split('\nend;')[0]
        self.assertLess(step.index('WizardForm.PreparingYesRadio.Visible'), step.index('while not PatientEvery do'))

    def test_nothing_was_changed_is_said_only_when_it_is_so(self):
        self.assertEqual(self.text.count('PatientBegun := True'), 1)
        self.assertIn('PatientBegun := True', self.text.split('procedure PatientBegin;')[1].split('\nend;')[0])
        end = self.text.split('procedure PatientEnd')[1].split('\nend;')[0]
        self.assertLess(end.index('or PatientBegun or'), end.index('nothing was changed'))

    def test_only_programs_out_of_what_setup_replaces_are_ended(self):
        finish = self.text.split('procedure PatientFinish')[1].split('\nend;')[0]
        self.assertIn("(Name = Home + 'kodi.exe') or (Pos(Home + 'addons\\', Name) = 1) or (Pos(Home + 'system\\', Name) = 1)", finish)

    def test_the_trial_of_it_is_red_when_nothing_was_proven(self):
        import trial_patient_installer as trial
        fine, gave_up = (0, 'build 2', True, 'mine 1'), (5, 'build 1', False, 'mine 1')
        results = {(kind, case): fine for kind in ('old', 'patient') for case in trial.CASES}
        self.assertEqual(len(trial.verdict(results)), 1 + len(trial.FOR_EVER))
        self.assertIn('the old version is not as it was', trial.verdict(results)[0])
        for case in trial.FOR_EVER:
            results['patient', case] = (3, 'build 1', True, 'mine 1')
        self.assertIn('nothing is proven', trial.verdict(results)[0])
        results['old', trial.MUST_FAIL_OLD] = gave_up
        self.assertEqual(trial.verdict(results), [])
        for bad in (gave_up, (0, 'MIXED', True, 'mine 1'), (0, 'build 2', False, 'mine 1'), (0, 'build 2', True, 'mine 2')):
            self.assertEqual(len(trial.verdict(results | {('patient', 'Kodi ends after 1.5 s'): bad})), 1)
        with unittest.mock.patch.dict(trial.os.environ, {'GITHUB_ACTIONS': ''}):
            self.assertRaises(SystemExit, trial.main, 'x')

    def test_same_app_id_so_a_newer_setup_upgrades_in_place(self):
        self.assertIn('AppId={{8F3C2D5A-6B1E-4F7A-9C40-2E5B7A1D9C63}', self.text)

    def test_refuses_a_folder_without_kodi(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                inst.build(d, d + '/out', d + '/work')


if __name__ == '__main__':
    unittest.main()
