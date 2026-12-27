"""Account persistence on real Windows/POSIX; only synthetic keys are used."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import private_file
import debrid_token
import torbox_token


class PrivateAccounts(unittest.TestCase):
    def test_both_accounts_save_replace_recover_and_sign_out(self):
        for account in (debrid_token, torbox_token):
            with self.subTest(account=account.NAME), tempfile.TemporaryDirectory() as folder:
                self.assertTrue(account.save_own('synthetic-first', folder))
                self.assertEqual(account.get(folder, lambda: 'other'), 'synthetic-first')
                self.assertTrue(account.save_own('synthetic-new', folder))
                self.assertEqual(account.get(folder, lambda: ''), 'synthetic-new')
                self.assertTrue(account.clear(folder))
                self.assertFalse(account.has(folder, lambda: ''))
                self.assertEqual(list(Path(folder).iterdir()), [])

    def test_permission_failure_preserves_previous_value_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'account')
            self.assertTrue(private_file.write(path, 'previous'))
            with patch.object(private_file, '_restrict', side_effect=OSError('permission failure')):
                self.assertFalse(private_file.write(path, 'replacement'))
            self.assertEqual(Path(path).read_text(), 'previous')
            self.assertEqual([p.name for p in Path(folder).iterdir()], ['account'])

    def test_replacement_failure_cleans_temp(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(private_file.os, 'replace', side_effect=OSError('replace failure')):
                self.assertFalse(private_file.write(str(Path(folder) / 'account'), 'synthetic'))
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_private_permissions_survive_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'account'
            for value in ('first', 'replacement'):
                self.assertTrue(private_file.write(str(path), value))
                if os.name != 'nt':
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                else:
                    # Independently inspect the actual Windows ACL through .NET.
                    script = '''$ErrorActionPreference = 'Stop'
$acl = [System.IO.File]::GetAccessControl($env:ACCOUNT_TEST_PATH)
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$rules = @($acl.GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier]))
[string]::Join('|', @($acl.AreAccessRulesProtected,$rules.Count,$rules[0].IdentityReference.Value,$sid,$rules[0].IsInherited,[string]$rules[0].AccessControlType,[string]$rules[0].FileSystemRights))'''
                    env = dict(os.environ, ACCOUNT_TEST_PATH=str(path))
                    # PowerShell 7 CI exports a module path incompatible with 5.1.
                    env.pop('PSModulePath', None)
                    result = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command', script], env=env, text=True)
                    protected, count, sid, current, inherited, kind, rights = result.strip().split('|')
                    self.assertEqual(protected, 'True')
                    self.assertEqual(count, '1')
                    self.assertEqual(sid, current)
                    self.assertEqual(inherited, 'False')
                    self.assertEqual(kind, 'Allow')
                    self.assertIn('FullControl', rights)


if __name__ == '__main__':
    unittest.main()
