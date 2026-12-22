"""Real Windows Kodi/Elementum smoke test in a disposable portable profile.

No account sign-ins or media sources. Output is diagnostic CI evidence, not an
application distribution. Production service and rig/backend are not modified.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def download(spec, target):
    with urllib.request.urlopen(spec['url'], timeout=60) as src, open(target, 'wb') as dst:
        shutil.copyfileobj(src, dst)
    if hashlib.sha256(target.read_bytes()).hexdigest() != spec['sha256']:
        raise ValueError('Upstream checksum mismatch')


def rpc(method, params=None):
    data = json.dumps(dict(jsonrpc='2.0', id=1, method=method, params=params or {})).encode()
    request = urllib.request.Request('http://127.0.0.1:18765/jsonrpc', data, {'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=5) as response:
        value = json.load(response)
    if 'error' in value:
        raise RuntimeError(str(value['error']))
    return value['result']


def wait_for(action, process, seconds=90):
    end = time.monotonic() + seconds
    last = None
    while time.monotonic() < end:
        if process.poll() is not None:
            raise RuntimeError('Native process exited: %s' % process.returncode)
        try:
            return action()
        except Exception as error:
            last = error
            time.sleep(1)
    raise RuntimeError('Readiness timeout: %s' % last)


def main():
    if os.name != 'nt':
        raise RuntimeError('Requires actual Windows')
    work = Path(os.environ['RUNNER_TEMP']) / 'kodi-native-probe'
    work.mkdir(exist_ok=False)
    evidence = ROOT / 'windows-runtime-evidence'
    evidence.mkdir(exist_ok=True)
    result = {'platform': sys.platform, 'kodi_launch': False, 'automatic_configuration': False,
              'elementum_engine_http': False, 'elementum_addon_integration': 'not tested',
              'customized_skin': 'not staged; no landscape build exists'}
    kodi = engine = None
    install = work / 'Kodi'
    try:
        spec = json.loads((ROOT / 'migration/windows/foundation.json').read_text())
        installer = work / 'kodi.exe'
        download(spec, installer)
        result['kodi_sha256'] = spec['sha256']
        subprocess.run([str(installer), '/S', '/D=' + str(install)], check=True, timeout=180)
        exe = install / 'kodi.exe'
        if not exe.exists():
            raise RuntimeError('Installer did not create kodi.exe')
        profile = install / 'portable_data/userdata'
        profile.mkdir(parents=True)
        # Test transport only, bound to loopback on a disposable, account-free runner.
        (profile / 'guisettings.xml').write_text('''<settings version="2">
<setting id="services.webserver">true</setting>
<setting id="services.webserverport">18765</setting>
<setting id="services.webserverauthentication">false</setting>
<setting id="services.esallinterfaces">false</setting>
<setting id="videoscreen.screenmode">WINDOW</setting>
</settings>''')
        production = install / 'addons/service.kodi.ios.bootstrap'
        shutil.copytree(ROOT / 'migration/bundled-bootstrap', production, ignore=shutil.ignore_patterns('__pycache__'))
        probe = install / 'addons/service.kodi.windows.probe'
        probe.mkdir()
        (probe / 'addon.xml').write_text('''<addon id="service.kodi.windows.probe" name="Windows runtime probe" version="1.0.0" provider-name="test"><requires><import addon="xbmc.python" version="3.0.1"/></requires><extension point="xbmc.python.script" library="probe.py"/><extension point="xbmc.service" library="probe.py"/></addon>''')
        (probe / 'probe.py').write_text('''import json,os,runpy,sys,traceback,xbmc,xbmcvfs
out={'windows':xbmc.getCondVisibility('System.Platform.Windows'),'python':sys.version}
try:
 import ssl,sqlite3,ctypes,socket
 out['native_python_dependencies']={'ssl':ssl.OPENSSL_VERSION,'sqlite':sqlite3.sqlite_version,'ctypes':True,'socket':True}
 path=xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/service.py')
 runpy.run_path(path,run_name='__main__')
 out['production_service_returned']=True
except Exception:
 out['production_service_error']=traceback.format_exc()
path=xbmcvfs.translatePath('special://profile/windows-probe.json')
with open(path,'w',encoding='utf-8') as f:json.dump(out,f)
''')
        kodi = subprocess.Popen([str(exe), '-p'], cwd=install)
        result['application'] = wait_for(lambda: rpc('Application.GetProperties', {'properties': ['version', 'name']}), kodi)
        result['kodi_launch'] = True
        version = result['application']['version']
        if (version['major'], version['minor']) != (21, 3):
            raise RuntimeError('Wrong Kodi runtime version')
        result['addons'] = rpc('Addons.GetAddons', {'properties': ['enabled', 'version']})
        rpc('Addons.SetAddonEnabled', {'addonid': 'service.kodi.windows.probe', 'enabled': True})
        rpc('Addons.ExecuteAddon', {'addonid': 'service.kodi.windows.probe'})
        result['embedded_python'] = wait_for(lambda: json.loads((profile / 'windows-probe.json').read_text()), kodi, 60)
        state = profile / 'addon_data/service.kodi.ios.bootstrap/status.json'
        result['automatic_configuration'] = state.exists() and json.loads(state.read_text()).get('status') == 'COMPLETE'
        result['bootstrap_seed_present'] = (production / 'seed/seed-manifest.json').exists()
        es = json.loads((ROOT / 'migration/windows/elementum.json').read_text())
        archive = work / 'elementum.zip'
        download(es, archive)
        with zipfile.ZipFile(archive) as z:
            # Extract only the two pinned Windows native files, not add-on services.
            for name in ('elementum.exe', 'elementum.dll'):
                data = z.read('plugin.video.elementum/resources/bin/windows_x64/' + name)
                (work / name).write_bytes(data)
        result['elementum_sha256'] = es['sha256']
        with open(evidence / 'elementum.log', 'w') as log:
            engine = subprocess.Popen([str(work / 'elementum.exe'), '-remotePort=18220', '-localPort=18765', '-localHost=127.0.0.1'], cwd=work, stdout=log, stderr=log)
            def engine_http():
                with urllib.request.urlopen('http://127.0.0.1:18220/', timeout=5) as response:
                    return response.status
            result['elementum_http_status'] = wait_for(engine_http, engine, 90)
            result['elementum_engine_http'] = True
        rpc('Application.Quit')
        kodi.wait(timeout=30)
        result['clean_kodi_exit'] = kodi.returncode
    except Exception as error:
        result['error'] = str(error)
    finally:
        for process in (engine, kodi):
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        for log in install.glob('portable_data/kodi*.log'):
            shutil.copy2(log, evidence / log.name)
        (evidence / 'result.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    for name in ('elementum.log', 'kodi.log'):
        path = evidence / name
        if path.exists():
            print('Native diagnostic tail: ' + name)
            print('\n'.join(path.read_text(encoding='utf-8', errors='replace').splitlines()[-65:]).encode('ascii', 'backslashreplace').decode('ascii'))
    # Automatic production setup is an acceptance condition, not a green fixture.
    return 0 if result['kodi_launch'] and result['automatic_configuration'] and result['elementum_engine_http'] else 1


if __name__ == '__main__':
    sys.exit(main())
