"""Build/register the small current-user Chrome host; no browser or Python bundled.

An explicit existing Python and Kodi profile are required. Only the named HKCU
NativeMessagingHosts key is written when --register is supplied.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HOST = 'com.kodi_reimagined.uindex'


def install(profile, extension, destination, python, register=False, cancel=None):
    if os.name != 'nt' or not re.fullmatch('[a-p]{32}', extension):
        raise ValueError('A Windows Chrome extension ID is required')
    profile, destination, python = Path(profile).resolve(), Path(destination).resolve(), Path(python).resolve()
    if not profile.is_dir() or not python.is_file():
        raise ValueError('Existing profile and Python paths are required')
    root = Path(__file__).resolve().parents[1]
    destination.mkdir(parents=True, exist_ok=True)
    scripts = destination / 'scripts'
    libraries = destination / 'migration/bundled-bootstrap/resources/lib'
    scripts.mkdir(exist_ok=True)
    libraries.mkdir(parents=True, exist_ok=True)
    shutil.copy2(root / 'scripts/chrome_metadata_host.py', scripts / 'chrome_metadata_host.py')
    for name in ('browser_native_bridge', 'browser_page_results', 'browser_catalog', 'shared_link_catalog'):
        shutil.copy2(root / 'migration/bundled-bootstrap/resources/lib' / (name + '.py'), libraries / (name + '.py'))
    origin = 'chrome-extension://' + extension + '/'
    config = destination / 'bridge-config.json'
    config.write_text(json.dumps({'profile': str(profile), 'origin': origin}), encoding='utf-8')
    # JSON string literals for these paths are also valid C# literals.
    launch_args = '-I -S -B "' + str(scripts / 'chrome_metadata_host.py') + '" --config "' + str(config) + '" '
    source = '''using System; using System.Diagnostics; using System.Threading.Tasks;
class NativeHost {
 static int Main(string[] args) {
  try {
   var p = new Process(); p.StartInfo.FileName = PYTHON;
   p.StartInfo.Arguments = PREFIX + String.Join(" ",args);
   p.StartInfo.UseShellExecute=false; p.StartInfo.CreateNoWindow=true;
   p.StartInfo.RedirectStandardInput=true; p.StartInfo.RedirectStandardOutput=true;
   p.StartInfo.RedirectStandardError=true; p.Start();
   var incoming=Console.OpenStandardInput(); var outgoing=Console.OpenStandardOutput();
   var input=Task.Factory.StartNew(()=>{try{incoming.CopyTo(p.StandardInput.BaseStream);p.StandardInput.Close();}catch{}});
   var output=Task.Factory.StartNew(()=>{p.StandardOutput.BaseStream.CopyTo(outgoing);outgoing.Flush();});
   var errors=Task.Factory.StartNew(()=>p.StandardError.ReadToEnd());
   p.WaitForExit(); output.Wait(); return p.ExitCode;
  } catch { return 2; }
 }
}'''.replace('PYTHON', json.dumps(str(python))).replace('PREFIX', json.dumps(launch_args))
    code = destination / 'NativeHost.cs'
    code.write_text(source, encoding='utf-8')
    compiler = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    executable = destination / 'KodiChromeMetadataHost.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', '/out:' + str(executable), str(code)], check=True, capture_output=True,
                   timeout=60, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    manifest = destination / (HOST + '.json')
    manifest.write_text(json.dumps({'name': HOST, 'description': 'Kodi UIndex metadata connector',
        'path': str(executable), 'type': 'stdio', 'allowed_origins': [origin]}), encoding='utf-8')
    if register:
        if cancel and cancel():
            raise InterruptedError('Connector setup stopped')
        import winreg
        key_path = 'Software\\Google\\Chrome\\NativeMessagingHosts\\' + HOST
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                previous = winreg.QueryValueEx(key, '')[0]
            if os.path.normcase(os.path.abspath(previous)) != os.path.normcase(str(manifest)):
                raise ValueError('A different connector already owns this host name')
        except FileNotFoundError:
            pass
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.SetValueEx(key, '', 0, winreg.REG_SZ, str(manifest))
    return {'registered': register, 'host': HOST, 'profile': str(profile), 'launcher_bytes': executable.stat().st_size}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', required=True)
    parser.add_argument('--extension-id', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--python', default=sys.executable)
    parser.add_argument('--register', action='store_true')
    args = parser.parse_args()
    print(json.dumps(install(args.profile, args.extension_id, args.output, args.python, args.register)))
