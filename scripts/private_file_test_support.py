"""Check actual file privacy on the host, rather than POSIX mode bits on Windows."""
import os
import stat
import subprocess


def assert_private(test, path):
    if os.name != 'nt':
        test.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        return
    script = '''$ErrorActionPreference='Stop'
$acl=[System.IO.File]::GetAccessControl($env:KODI_PRIVATE_FIXTURE_PATH)
$sid=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$rules=@($acl.GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier]))
$ok=$acl.AreAccessRulesProtected -and $rules.Count -eq 1 -and $rules[0].IdentityReference.Value -eq $sid -and -not $rules[0].IsInherited -and [string]$rules[0].AccessControlType -eq 'Allow' -and [string]$rules[0].FileSystemRights -like '*FullControl*'
if(-not $ok){exit 1}'''
    env = dict(os.environ, KODI_PRIVATE_FIXTURE_PATH=str(path))
    env.pop('PSModulePath', None)
    result = subprocess.run(['powershell.exe', '-NoProfile', '-Command', script], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
    test.assertEqual(result.returncode, 0, 'File must have a protected current-user-only DACL')
